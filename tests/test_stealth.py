import sys
import json
from pathlib import Path

import smbf_ingest as I
import smbf_stealth as ST
from helpers import FakeWeb, allow_all

PUBLIC = lambda host, port: [(2, 1, 6, "", ("93.184.216.34", 0))]
FX = Path(__file__).parent / "fixtures"
POST = "https://example.com/post/1"
LOGIN = (FX / "page_login.html").read_text(encoding="utf-8")


class Page:
    def __init__(self, url, html, status=200, headers=None):
        self.url, self.html_content, self.status, self.headers = url, html, status, headers or {}


class FakeContext:
    def __init__(self):
        self.offline = False

    def set_offline(self, value):
        self.offline = bool(value)


class FakePage:
    """What Scrapling hands to page_setup: a Playwright page with route(), context and close()."""

    def __init__(self, route_fails=False):
        self.routes, self.closed, self.context, self.route_fails = [], False, FakeContext(), route_fails

    def route(self, pattern, handler):
        if self.route_fails:
            raise RuntimeError("route is broken")
        self.routes.append((pattern, handler))

    def close(self):
        self.closed = True


class FakeStealthy:
    calls = []
    fail = False
    final = None
    route_fails = False
    call_setup = True
    accepts_page_setup = True
    page = None

    @classmethod
    def fetch(cls, url, **kw):
        cls.calls.append(kw)
        if cls.fail:
            raise RuntimeError("browser missing")
        if "page_setup" in kw and not cls.accepts_page_setup:
            raise TypeError("fetch() got an unexpected keyword argument 'page_setup'")
        cls.page = FakePage(cls.route_fails)
        if cls.call_setup and "page_setup" in kw:
            try:  # like Scrapling: an exception in page_setup is logged and the navigation goes on
                kw["page_setup"](cls.page)
            except Exception:
                pass
        return Page(cls.final or url, "<html><body>Fictional page.</body></html>")


class FakeFetcher:
    pages = {}

    @classmethod
    def get(cls, url, **kw):
        cls.last = kw
        return cls.pages[url]


def setup_function(_):
    FakeStealthy.calls, FakeStealthy.fail, FakeStealthy.final = [], False, None
    FakeStealthy.route_fails, FakeStealthy.call_setup, FakeStealthy.accepts_page_setup, FakeStealthy.page = False, True, True, None


def test_stealth_is_opt_in_only(monkeypatch):
    assert ST.stealth_enabled() is False and ST.stealth_enabled(False) is False
    assert ST.stealth_enabled(True) is True
    monkeypatch.setenv("SMBF_STEALTH", "1")
    assert ST.stealth_enabled() is True
    monkeypatch.setenv("SMBF_STEALTH", "0")
    assert ST.stealth_enabled() is False


def test_browser_tier_never_solves_captcha_or_reuses_cookies():
    r = ST.worker_fetch(POST, stealthy_cls=FakeStealthy, resolver=PUBLIC)
    assert r["ok"] and r["tier"] == "browser" and "StealthyFetcher" in r["backend"]
    kw = FakeStealthy.calls[0]
    assert kw["headless"] is True and kw["solve_cloudflare"] is False
    assert kw["hide_canvas"] is True and kw["block_webrtc"] is True
    assert r["solve_cloudflare"] is False and r["cookies_reused"] is False
    assert not any("cookie" in k.lower() and kw[k] for k in kw)


def test_falls_back_to_the_tls_impersonating_client():
    FakeStealthy.fail = True
    FakeFetcher.pages = {POST: Page(POST, "<html>plain</html>")}
    r = ST.worker_fetch(POST, stealthy_cls=FakeStealthy, fetcher_cls=FakeFetcher, resolver=PUBLIC)
    assert r["ok"] and r["tier"] == "impersonate" and "curl_cffi" in r["backend"]
    assert FakeFetcher.last["impersonate"] == "chrome" and FakeFetcher.last["stealthy_headers"] is True
    assert any("browser tier failed" in n for n in r["notes"])


def test_both_tiers_failing_is_an_error_not_a_crash():
    FakeStealthy.fail = True

    class Boom:
        @classmethod
        def get(cls, url, **kw):
            raise OSError("down")
    r = ST.worker_fetch(POST, stealthy_cls=FakeStealthy, fetcher_cls=Boom, resolver=PUBLIC)
    assert r["ok"] is False and "browser tier failed" in r["error"]


def test_private_targets_and_private_redirects_are_refused():
    private = lambda host, port: [(2, 1, 6, "", ("10.0.0.5", 0))]
    assert ST.worker_fetch("http://127.0.0.1/x", stealthy_cls=FakeStealthy)["ok"] is False
    assert ST.worker_fetch(POST, stealthy_cls=FakeStealthy, resolver=private)["ok"] is False
    FakeStealthy.final = "http://169.254.169.254/latest"
    assert ST.worker_fetch(POST, stealthy_cls=FakeStealthy, resolver=PUBLIC)["ok"] is False
    FakeStealthy.fail = True
    FakeFetcher.pages = {POST: Page(POST, "", 302, {"location": "http://192.168.1.1/admin"})}
    assert ST.worker_fetch(POST, stealthy_cls=FakeStealthy, fetcher_cls=FakeFetcher, resolver=PUBLIC)["ok"] is False


def test_route_guard_aborts_private_and_non_http_requests():
    class Req:
        def __init__(self, url):
            self.url = url

    class Route:
        def __init__(self, url):
            self.request, self.done = Req(url), None

        def continue_(self):
            self.done = "continue"

        def abort(self):
            self.done = "abort"
    guard = ST.make_route_guard(lambda host, port: [(2, 1, 6, "", ("93.184.216.34" if host == "example.com" else "10.1.1.1", 0))])
    for url, want in (("https://example.com/a.js", "continue"), ("http://intranet.example.org/x", "abort"),
                      ("ftp://example.com/x", "abort"), ("http://127.0.0.1/", "abort")):
        r = Route(url)
        guard(r)
        assert r.done == want, url


def test_guard_that_cannot_be_installed_refuses_and_stops_the_page():
    """Scrapling only logs an error when page_setup raises and then navigates anyway; the worker must not return that page."""
    FakeStealthy.route_fails = True
    r = ST.worker_fetch(POST, stealthy_cls=FakeStealthy, resolver=PUBLIC)
    assert r["ok"] is False and "guard was not installed" in r["error"]
    assert FakeStealthy.page.closed is True and FakeStealthy.page.context.offline is True


def test_scrapling_without_page_setup_is_refused_not_retried_unguarded():
    FakeStealthy.accepts_page_setup = False
    r = ST.worker_fetch(POST, stealthy_cls=FakeStealthy, resolver=PUBLIC)
    assert r["ok"] is False and "no page_setup" in r["error"]
    assert all("page_setup" in kw for kw in FakeStealthy.calls)  # never called without the guard


def test_a_page_whose_setup_never_ran_is_discarded():
    FakeStealthy.call_setup = False
    r = ST.worker_fetch(POST, stealthy_cls=FakeStealthy, resolver=PUBLIC)
    assert r["ok"] is False and "guard was not installed" in r["error"]


def test_route_guard_that_raises_aborts_the_request():
    class Req:
        url = "https://example.com/a.js"

    class Route:
        request, done = Req(), None

        def continue_(self):
            self.done = "continue"

        def abort(self):
            self.done = "abort"

    def exploding(host, port):
        raise RuntimeError("resolver crashed")
    r = Route()
    ST.make_route_guard(exploding)(r)
    assert r.done == "abort"

    class BrokenRoute(Route):
        @property
        def request(self):
            raise RuntimeError("no request")
    b = BrokenRoute()
    ST.make_route_guard(PUBLIC)(b)
    assert b.done == "abort"


def test_browser_guard_refuses_nat64_and_shared_address_space_forms():
    for ip in ("100.64.0.1", "64:ff9b::7f00:1", "192.88.99.1", "::ffff:127.0.0.1", "::7f00:1"):
        res = ST.worker_fetch(POST, stealthy_cls=FakeStealthy, resolver=lambda host, port, ip=ip: [(2, 1, 6, "", (ip, 0))])
        assert res["ok"] is False, ip


def test_parent_runs_the_worker_in_the_scrapling_interpreter(monkeypatch, tmp_path):
    py = tmp_path / "python.exe"
    py.write_text("")
    monkeypatch.setenv("SMBF_STEALTH_PYTHON", str(py))
    seen = {}

    def runner(cmd, timeout, env):
        seen["cmd"] = cmd
        return 0, "noise\n" + (FX / "stealth_worker_ok.json").read_text(encoding="utf-8").replace("\n", " ") + "\n", ""
    r = ST.fetch_stealth(POST, runner=runner)
    assert r["ok"] and seen["cmd"][0] == str(py) and seen["cmd"][-2:] == ["--worker", POST]


def test_unavailable_backend_is_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("SMBF_STEALTH_PYTHON", str(tmp_path / "nope.exe"))
    ok, why = ST.availability()
    assert ok is False and "SMBF_STEALTH_PYTHON" in why
    assert ST.fetch_stealth(POST)["ok"] is False


# --- through the ingest path -------------------------------------------------

def _ok_fetcher(url):
    return {"ok": True, "status": 200, "final_url": url, "html": "<html><body><p>Fictional stealth text.</p></body></html>",
            "backend": ST.BACKEND_BROWSER, "tier": "browser", "notes": []}


def test_ingest_with_stealth_says_on_and_names_the_backend():
    web = FakeWeb({})
    r = I.ingest(url=POST, stealth=True, stealth_fetcher=_ok_fetcher, opener=web, host_check=allow_all)
    assert r["status"] == "OK" and r["stealth"] is True and "Fictional stealth text" in r["text"]
    assert web.calls == []  # the plain request was not needed
    info = I.fetch_info(r)
    assert info["stealth"] is True and info["backend"] == ST.BACKEND_BROWSER and info["tier"] == "browser"
    assert any("stealth: on" in n and "no login" in n for n in r["notes"])


def test_stealth_never_passes_a_wall():
    wall = lambda url: {**_ok_fetcher(url), "html": LOGIN}
    r = I.ingest(url=POST, stealth=True, stealth_fetcher=wall, host_check=allow_all)
    assert r["status"] == "BLOCKED_BY_SITE" and r["stealth"] is True
    assert "never passes a login, paywall or CAPTCHA" in r["note"]


def test_stealth_wall_by_status_is_blocked():
    wall = lambda url: {**_ok_fetcher(url), "status": 403, "html": "<html>denied</html>"}
    assert I.ingest(url=POST, stealth=True, stealth_fetcher=wall, host_check=allow_all)["status"] == "BLOCKED_BY_SITE"


def test_unavailable_stealth_falls_back_to_plain_and_says_so():
    web = FakeWeb({POST: (200, {"content-type": "text/plain"}, "Plain fictional text.")})
    r = I.ingest(url=POST, stealth=True, stealth_fetcher=lambda u: {"ok": False, "error": "no interpreter"}, opener=web, host_check=allow_all)
    assert r["status"] == "OK" and r["stealth"] is False and r["stealth_requested"] is True
    info = I.fetch_info(r)
    assert info["stealth"] is False and "unavailable" in info["fallback"]
    assert any("could not run" in n for n in r["notes"])


def test_stealth_that_ends_on_a_private_host_is_refused():
    r = I.ingest(url=POST, stealth=True, stealth_fetcher=lambda u: {**_ok_fetcher(u), "final_url": "http://10.0.0.1/x"},
                 host_check=lambda h: (False, "private") if h == "10.0.0.1" else (True, ""))
    assert r["status"] == "REFUSED"


def test_without_the_flag_stealth_is_never_touched():
    def boom(url):
        raise AssertionError("stealth backend must not run without opt-in")
    web = FakeWeb({POST: (200, {"content-type": "text/plain"}, "Plain fictional text.")})
    r = I.ingest(url=POST, stealth_fetcher=boom, opener=web, host_check=allow_all)
    assert r["status"] == "OK" and I.fetch_info(r)["stealth"] is False and "http (urllib" in I.fetch_info(r)["backend"]


def test_the_browser_worker_gets_no_api_keys_and_no_proxy(monkeypatch, tmp_path):
    py = tmp_path / "python.exe"
    py.write_text("")
    monkeypatch.setenv("SMBF_STEALTH_PYTHON", str(py))
    key = "OPENAI_" + "API_KEY"
    monkeypatch.setenv(key, "fictional-value-not-a-key")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example.com:3128")
    monkeypatch.setenv("SMBF_JUDGE_A", "openai:fictional-model")
    seen = {}

    def runner(cmd, timeout, env):
        seen["env"] = env
        return 0, (FX / "stealth_worker_ok.json").read_text(encoding="utf-8").replace("\n", " ") + "\n", ""
    assert ST.fetch_stealth(POST, runner=runner)["ok"]
    env = seen["env"]
    assert key not in env and "HTTP_PROXY" not in env and "SMBF_JUDGE_A" not in env
    assert env["PYTHONUTF8"] == "1" and "PATH" in env or sys.platform == "win32"


def test_route_guard_does_not_cache_allow_decisions():
    class Req:
        def __init__(self, url):
            self.url = url

    class Route:
        def __init__(self, url):
            self.request, self.done = Req(url), None

        def continue_(self):
            self.done = "continue"

        def abort(self):
            self.done = "abort"
    answers = [[(2, 1, 6, "", ("93.184.216.34", 0))], [(2, 1, 6, "", ("127.0.0.1", 0))]]
    calls = []

    def resolver(host, port):
        calls.append(host)
        return answers[min(len(calls) - 1, 1)]
    guard = ST.make_route_guard(resolver)
    r1, r2 = Route("https://rebind.example.com/a"), Route("https://rebind.example.com/b")
    guard(r1)
    guard(r2)
    assert r1.done == "continue" and r2.done == "abort" and len(calls) == 2


def _connect_proxy(proxy_url, target):
    import socket
    host, port = proxy_url.rsplit("//", 1)[1].split(":")
    s = socket.socket()
    s.settimeout(10)
    try:
        s.connect((host, int(port)))
        s.sendall(f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode("ascii"))
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
        return data.split(b"\r\n", 1)[0].decode("latin-1")
    finally:
        s.close()


def test_both_tiers_use_guarded_proxy_and_discard_on_refused_hop():
    rebind = lambda host, port: [(2, 1, 6, "", ("93.184.216.34" if port is None else "127.0.0.1", 0))]
    no_connect = lambda *a: (_ for _ in ()).throw(AssertionError("must not connect"))

    class BrowserViaProxy:
        seen = []

        @classmethod
        def fetch(cls, url, **kw):
            cls.seen.append(kw)
            kw["page_setup"](FakePage())
            status = _connect_proxy(kw["proxy"], "rebind.example.com:443")
            assert " 403 " in status
            return Page(url, "<html><body>should be discarded</body></html>")
    r = ST.worker_fetch("https://rebind.example.com/post", stealthy_cls=BrowserViaProxy, resolver=rebind, connector=no_connect)
    assert BrowserViaProxy.seen[0]["proxy"].startswith("http://127.0.0.1:")
    assert r["ok"] is False and r["tier"] == "browser" and r.get("refused_by_guard")

    class NoProxyStealthy:
        @classmethod
        def fetch(cls, url, **kw):
            if "proxy" in kw:
                raise TypeError("fetch() got an unexpected keyword argument 'proxy'")
            return Page(url, "<html>unguarded</html>")
    r_np = ST.worker_fetch(POST, stealthy_cls=NoProxyStealthy, resolver=PUBLIC)
    assert r_np["ok"] is False and "proxy" in r_np["error"]

    class FetcherViaProxy:
        seen = []

        @classmethod
        def get(cls, url, **kw):
            cls.seen.append(kw)
            status = _connect_proxy(kw["proxy"], "rebind.example.com:443")
            assert " 403 " in status
            return Page(url, "<html><body>should be discarded</body></html>")
    FakeStealthy.fail = True
    r2 = ST.worker_fetch("https://rebind.example.com/post", stealthy_cls=FakeStealthy, fetcher_cls=FetcherViaProxy,
                         resolver=rebind, connector=no_connect)
    assert FetcherViaProxy.seen[0]["proxy"].startswith("http://127.0.0.1:")
    assert r2["ok"] is False and r2["tier"] == "impersonate" and r2.get("refused_by_guard")
