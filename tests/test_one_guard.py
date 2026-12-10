"""One network guard for the whole repository: smbf_net decides which addresses are public, smbf_netfetch is the one
fetcher built on it, and the research engine, the readers, the name check and the page fetch of `check` all go through it.
A second, weaker copy of the address rules would be a hole."""
from __future__ import annotations

import ast
import time
from pathlib import Path

import pytest

import smbf_ingest
import smbf_net
import smbf_netfetch as nf
import smbf_research

SCRIPTS = Path(smbf_net.__file__).resolve().parent


class FakeResponse:
    def __init__(self, status=200, headers=(), body=b"ok", pace=None):
        self.status, self._h, self._b, self._pos, self._pace = status, list(headers), body, 0, pace

    def getheaders(self):
        return self._h

    def read(self, n=-1):
        if self._pace:
            self._pace()
        end = len(self._b) if n is None or n < 0 else min(len(self._b), self._pos + n)
        chunk, self._pos = self._b[self._pos:end], end
        return chunk


class FakeConn:
    def __init__(self, response, log, ip, host, port):
        self.response, self.log, self.ip, self.host, self.port = response, log, ip, host, port

    def request(self, method, path, headers=None):
        self.log.append({"method": method, "path": path, "headers": dict(headers or {}), "ip": self.ip, "host": self.host, "port": self.port})

    def getresponse(self):
        return self.response

    def close(self):
        pass


def fetcher(response, hosts=None, **kw):
    log = []
    table = hosts or {}

    def resolver(host, port):
        return table.get(host, ["93.184.216.34"])

    def opener(scheme, host, ip, port, timeout):
        return FakeConn(response, log, ip, host, port)
    return nf.make_fetcher(resolver=resolver, opener=opener, **kw), log


def test_the_fetcher_asks_the_one_guard(monkeypatch):
    asked = []

    def deny(ip):
        asked.append(str(ip))
        return False
    monkeypatch.setattr(smbf_net, "ip_is_public", deny)
    f, log = fetcher(FakeResponse())
    with pytest.raises(nf.Refused):
        f("https://example.com/")
    assert asked == ["93.184.216.34"] and log == []


@pytest.mark.parametrize("addr", ["192.88.99.1", "192.0.0.9", "fec0::1", "2002:0808:0808::1", "::ffff:0:8.8.8.8"])
def test_addresses_only_the_one_guard_blocks_are_refused(addr):
    f, log = fetcher(FakeResponse(), hosts={"example.com": [addr]})
    with pytest.raises(nf.Refused):
        f("https://example.com/")
    assert log == []


def test_local_names_are_refused_before_a_lookup():
    asked = []
    f = nf.make_fetcher(resolver=lambda h, p: asked.append(h) or ["93.184.216.34"], opener=lambda *a: None)
    for host in ("printer.local", "db.internal", "nas.lan", "app.localhost", "localhost"):
        with pytest.raises(nf.Refused):
            f(f"https://{host}/")
    assert asked == []


def test_the_default_resolver_and_connector_are_the_hooks_of_the_one_guard(monkeypatch):
    """No hook set: the real lookup is smbf_net's. With RESOLVER set, the fetcher uses that answer."""
    seen = []
    monkeypatch.setattr(smbf_net, "RESOLVER", lambda host, port: seen.append(host) or [(2, 1, 6, "", ("10.0.0.7", port))])
    with pytest.raises(nf.Refused):
        nf.make_fetcher()("https://example.com/")
    assert seen == ["example.com"]


def test_a_body_that_never_ends_is_cut_by_the_overall_deadline():
    now = [0.0]

    def pace():
        now[0] += 30.0          # every read takes 30 s on this fake clock
    f, _ = fetcher(FakeResponse(body=b"x" * 10_000_000, pace=pace), deadline=60.0, clock=lambda: now[0])
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/")
    assert e.value.code == "TIMEOUT"


@pytest.fixture
def public_dns(monkeypatch):
    """Every host name resolves to one public address; the connection itself is a fake that must never be reached."""
    monkeypatch.setattr(smbf_net, "RESOLVER", lambda host, port: [(2, 1, 6, "", ("93.184.216.34", port or 80))])

    def no_connect(*a, **k):
        raise AssertionError("a connection was opened for a URL the fetcher must refuse")
    monkeypatch.setattr(smbf_net, "CONNECTOR", no_connect)


def test_a_page_on_an_odd_port_is_not_fetched_by_check(public_dns):
    """The page fetch of `check` uses the one fetcher: ports other than 80 and 443 are refused (it used to connect)."""
    page = smbf_ingest.fetch_page("http://example.com:8080/post")
    assert page["status"] == "REFUSED" and "port" in page["note"]


def test_the_page_fetch_of_check_cannot_carry_credentials_in_the_url(public_dns):
    page = smbf_ingest.fetch_page("https://user:secret\x40example.com/post")
    assert page["status"] == "REFUSED" and "secret" not in page["note"]


def test_the_rating_fetch_uses_the_same_pinned_fetcher(monkeypatch):
    """The public-API fetch of the influencer rating used a plain urllib opener (environment proxy, no pinned connection)."""
    import smbf_rating
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setattr(smbf_net, "RESOLVER", lambda host, port: [(2, 1, 6, "", ("10.0.0.8", port or 443))])
    with pytest.raises(PermissionError):
        smbf_rating._get_json("https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=x")


def test_a_non_ascii_path_does_not_crash_the_request_line():
    f, log = fetcher(FakeResponse())
    f("https://pl.example.org/wiki/Żółw?q=ą")
    assert log[0]["path"].isascii() and log[0]["path"].startswith("/wiki/%C5%BB")


def test_research_fetches_through_the_one_fetcher(monkeypatch):
    calls = []

    def fake_make(**kw):
        calls.append(kw)
        return lambda url, method="GET", headers=None: nf.Response(200, {"content-type": "text/html"}, b"<p>x</p>", url)
    monkeypatch.setattr(nf, "make_fetcher", fake_make)
    r = smbf_research.guarded_get("https://example.com/a", max_bytes=1234)
    assert r.status == 200 and calls and calls[0]["max_bytes"] == 1234


def test_a_refusal_keeps_its_type_through_research():
    assert smbf_research.FetchRefused is nf.Refused and smbf_research.FetchError is nf.FetchError


# --- source scans: no second address guard anywhere -------------------------------------------------------------

NEW_MODULES = ("smbf_store", "smbf_research", "smbf_gate", "smbf_namecheck", "smbf_reach", "smbf_robots")


def _calls(path):
    out = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Call):
            f = n.func
            out.add(f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", ""))
    return out


@pytest.mark.parametrize("mod", NEW_MODULES)
def test_the_new_modules_open_no_sockets_and_resolve_no_names(mod):
    calls = _calls(SCRIPTS / f"{mod}.py")
    assert not ({"getaddrinfo", "create_connection", "gethostbyname", "socket", "wrap_socket", "urlopen", "HTTPConnection",
                 "HTTPSConnection"} & calls), (mod, calls & {"getaddrinfo", "create_connection", "socket", "urlopen"})


def test_only_smbf_net_decides_what_a_public_address_is():
    for name in ("smbf_netfetch", "smbf_research", "smbf_reach", "smbf_namecheck"):
        src = (SCRIPTS / f"{name}.py").read_text(encoding="utf-8")
        assert "is_global" not in src and "ip_network(" not in src and "is_private" not in src, name
