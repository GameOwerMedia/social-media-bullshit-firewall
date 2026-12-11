"""Offline tests for the reference fetcher smbf_netfetch: address guard, redirects, size caps, headers. No socket is opened:
a fake resolver and a fake connection stand in for DNS and TCP."""
from __future__ import annotations

import gzip
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import smbf_net
import smbf_netfetch as nf


@pytest.mark.parametrize("addr", [
    "127.0.0.1", "127.255.255.254", "10.0.0.5", "172.16.0.1", "172.31.255.255", "192.168.1.1", "169.254.169.254", "100.64.0.1", "100.127.255.255", "0.0.0.0",
    "224.0.0.1", "255.255.255.255", "240.0.0.1", "192.0.0.1", "198.18.0.1", "::1", "::", "fe80::1", "fc00::1", "fd12:3456::1", "ff02::1",
    "::ffff:127.0.0.1", "::ffff:10.0.0.1", "::ffff:169.254.169.254", "64:ff9b::7f00:1", "64:ff9b::a00:1", "2002:7f00:1::", "2002:a9fe:a9fe::", "not-an-ip", "",
])
def test_non_public_addresses_are_refused(addr):
    assert nf.address_problem(addr), addr


def test_shared_address_space_has_its_own_reason():
    assert "carrier-grade" in nf.address_problem("100.64.0.1") and "carrier-grade" in nf.address_problem("100.127.255.254")
    assert nf.address_problem("100.128.0.1") is None and nf.address_problem("100.63.255.255") is None


@pytest.mark.parametrize("addr", ["8.8.8.8", "1.1.1.1", "93.184.216.34", "2606:4700:4700::1111", "2001:4860:4860::8888", "::ffff:8.8.8.8", "64:ff9b::808:808"])
def test_public_addresses_are_allowed(addr):
    assert nf.address_problem(addr) is None, addr


@pytest.mark.parametrize("url,bad", [
    ("https://example.com/x", False), ("http://example.com:80/", False), ("https://example.com:443/", False),
    ("ftp://example.com/", True), ("file:///etc/passwd", True), ("gopher://x/", True), ("https://u:p\x40example.com/", True), ("https://u\x40example.com/", True),
    ("https://example.com:6379/", True), ("https://example.com:22/", True), ("https:///x", True), ("", True), (None, True), ("https://exa mple.com/", True),
    ("https://example.com/\n", True), ("https://example.com/" + "a" * 3000, True), ("https://[::1]:99999/", True),
])
def test_url_problem(url, bad):
    assert bool(nf.url_problem(url)) is bad, url


class FakeResponse:
    def __init__(self, status, headers, body):
        self.status, self._h, self._b, self._pos = status, headers, body, 0

    def getheaders(self):
        return list(self._h)

    def read(self, n=-1):
        end = len(self._b) if n is None or n < 0 else min(len(self._b), self._pos + n)
        chunk, self._pos = self._b[self._pos:end], end
        return chunk


class FakeConn:
    def __init__(self, script, log, ip, host):
        self.script, self.log, self.ip, self.host = script, log, ip, host
        self.closed = False

    def request(self, method, path, headers=None):
        self.log.append({"method": method, "path": path, "headers": dict(headers or {}), "ip": self.ip, "host": self.host})

    def getresponse(self):
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def close(self):
        self.closed = True


def fetcher(script, hosts=None, **kw):
    log = []
    table = hosts or {}

    def resolver(host, port):
        return table.get(host, ["93.184.216.34"])

    def opener(scheme, host, ip, port, timeout):
        return FakeConn(script, log, ip, host)
    return nf.make_fetcher(resolver=resolver, opener=opener, **kw), log


def test_plain_get_returns_the_final_response():
    f, log = fetcher([FakeResponse(200, [("Content-Type", "text/html"), ("X-A", "1"), ("x-a", "2")], b"hello")])
    r = f("https://example.com/a?b=1", "GET", {"User-Agent": "t/1"})
    assert r.status == 200 and r.body == b"hello" and r.url == "https://example.com/a?b=1" and r.headers["content-type"] == "text/html" and r.headers["x-a"] == "1, 2"
    assert log[0]["path"] == "/a?b=1" and log[0]["ip"] == "93.184.216.34" and log[0]["headers"]["User-Agent"] == "t/1" and r.truncated is False


def test_only_get_and_head():
    f, log = fetcher([])
    for m in ("POST", "PUT", "DELETE", "CONNECT"):
        with pytest.raises(nf.Refused):
            f("https://example.com/", m, {})
    assert log == []


def test_credentials_and_host_headers_from_the_caller_are_dropped():
    f, log = fetcher([FakeResponse(200, [], b"x")])
    f("https://example.com/", "GET", {"Cookie": "a=b", "Authorization": "Bearer x", "Proxy-Authorization": "y", "Host": "evil", "Content-Length": "9", "User-Agent": "t"})
    assert set(log[0]["headers"]) == {"User-Agent", "Accept-Encoding", "Connection"}


def test_private_resolution_is_refused_before_any_connection():
    for ip in ("127.0.0.1", "10.1.2.3", "169.254.169.254", "100.64.1.1", "::1", "::ffff:192.168.0.1"):
        f, log = fetcher([FakeResponse(200, [], b"x")], hosts={"example.com": [ip]})
        with pytest.raises(nf.Refused):
            f("https://example.com/", "GET", {})
        assert log == []


def test_one_private_address_among_public_ones_refuses_the_host():
    f, log = fetcher([FakeResponse(200, [], b"x")], hosts={"example.com": ["93.184.216.34", "10.0.0.1"]})
    with pytest.raises(nf.Refused):
        f("https://example.com/", "GET", {})


def test_redirect_to_a_private_address_is_refused_at_the_hop():
    f, log = fetcher([FakeResponse(302, [("Location", "http://internal.example.net/admin")], b"")], hosts={"internal.example.net": ["192.168.0.10"]})
    with pytest.raises(nf.Refused):
        f("https://example.com/", "GET", {})
    assert len(log) == 1


@pytest.mark.parametrize("location", ["http://127.0.0.1/", "http://[::1]/", "http://2130706433/", "http://0x7f.1/", "http://017700000001/", "http://localhost:80/",
                                      "file:///etc/passwd", "ftp://example.com/x", "http://u:p\x40example.com/", "http://example.com:6379/"])
def test_redirect_targets_are_checked(location):
    hosts = {"127.0.0.1": ["127.0.0.1"], "2130706433": ["127.0.0.1"], "0x7f.1": ["127.0.0.1"], "017700000001": ["127.0.0.1"], "localhost": ["127.0.0.1"]}
    f, log = fetcher([FakeResponse(301, [("Location", location)], b""), FakeResponse(200, [], b"leak")], hosts=hosts)
    with pytest.raises(nf.Refused):
        f("https://example.com/", "GET", {})
    assert len(log) == 1


def test_https_to_http_redirect_downgrade_is_refused():
    f, log = fetcher([FakeResponse(302, [("Location", "http://example.com/x")], b""), FakeResponse(200, [], b"forged")])
    with pytest.raises(nf.Refused):
        f("https://example.com/x", "GET", {})
    assert len(log) == 1


def test_a_default_user_agent_is_sent_when_the_caller_passes_none():
    for hdrs in (None, {}, {"Accept": "text/html"}, {"user-agent": ""}):
        f, log = fetcher([FakeResponse(200, [], b"ok")])
        f("https://example.com/", "GET", hdrs)
        sent = {k.lower(): v for k, v in log[0]["headers"].items()}
        assert sent["user-agent"] == nf.DEFAULT_USER_AGENT and "smbf" in sent["user-agent"], hdrs
        assert sum(1 for k in log[0]["headers"] if k.lower() == "user-agent") == 1
    f, log = fetcher([FakeResponse(200, [], b"ok")])
    f("https://example.com/", "GET", {"User-Agent": "tool/9"})
    assert log[0]["headers"]["User-Agent"] == "tool/9"                           # the caller's own value is never replaced


def test_a_refusal_raised_while_reading_keeps_its_type_and_message():
    f, log = fetcher([FakeResponse(302, [("Location", "http://example.com/x")], b""), FakeResponse(200, [], b"forged")])
    with pytest.raises(nf.Refused) as e:
        f("https://example.com/x", "GET", {})
    assert type(e.value) is nf.Refused and str(e.value) == "refusing https-to-http redirect downgrade" and e.value.code == "REFUSED_BY_GUARD"

    class OddRefusal(nf.Refused, OSError):                 # a failure that is also an OSError must not become a generic CONNECT error
        pass

    class Exploding(FakeResponse):
        def read(self, n=-1):
            raise OddRefusal("refused while reading")
    f, log = fetcher([Exploding(200, [], b"x")])
    with pytest.raises(OddRefusal) as e:
        f("https://example.com/", "GET", {})
    assert str(e.value) == "refused while reading" and e.value.code == "REFUSED_BY_GUARD"


def test_redirect_chain_is_followed_and_reported():
    f, log = fetcher([FakeResponse(301, [("Location", "/b")], b""), FakeResponse(302, [("Location", "https://other.example.org/c")], b""), FakeResponse(200, [], b"end")])
    r = f("https://example.com/a", "GET", {})
    assert r.url == "https://other.example.org/c" and r.body == b"end" and r.redirects == ["https://example.com/a", "https://example.com/b"]
    assert [e["host"] for e in log] == ["example.com", "example.com", "other.example.org"]


def test_redirect_loop_and_cap():
    f, _ = fetcher([FakeResponse(302, [("Location", "/again")], b"")] * 20)
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/", "GET", {})
    assert e.value.code == "TOO_MANY_REDIRECTS"


def test_body_cap_truncates_and_flags():
    f, _ = fetcher([FakeResponse(200, [], b"x" * 5000)], max_bytes=1000)
    r = f("https://example.com/", "GET", {})
    assert len(r.body) == 1000 and r.truncated is True


def test_compressed_bomb_is_capped():
    bomb = gzip.compress(b"\x00" * 50_000_000)
    f, _ = fetcher([FakeResponse(200, [("Content-Encoding", "gzip")], bomb)], max_bytes=100_000)
    r = f("https://example.com/", "GET", {})
    assert len(r.body) == 100_000 and r.truncated is True


def test_bad_compressed_data_and_unknown_encoding():
    f, _ = fetcher([FakeResponse(200, [("Content-Encoding", "gzip")], b"not gzip")])
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/", "GET", {})
    assert e.value.code == "BAD_RESPONSE"
    f, _ = fetcher([FakeResponse(200, [("Content-Encoding", "br")], b"x")])
    with pytest.raises(nf.FetchError):
        f("https://example.com/", "GET", {})


def test_head_has_no_body():
    f, log = fetcher([FakeResponse(200, [("X-Y", "z")], b"ignored")])
    r = f("https://example.com/", "HEAD", {})
    assert r.body == b"" and log[0]["method"] == "HEAD"


def test_transport_errors_become_fetch_errors_with_codes():
    for exc, code in ((socket.timeout("t"), "TIMEOUT"), (ConnectionResetError("r"), "CONNECT")):
        f, _ = fetcher([exc])
        with pytest.raises(nf.FetchError) as e:
            f("https://example.com/", "GET", {})
        assert e.value.code == code and not isinstance(e.value, nf.Refused)


def test_dns_failure_is_a_fetch_error():
    def bad_resolver(host, port):
        raise nf.FetchError("no such host", "DNS")
    f = nf.make_fetcher(resolver=bad_resolver)
    with pytest.raises(nf.FetchError) as e:
        f("https://nonexistent.example/", "GET", {})
    assert e.value.code == "DNS"


def test_refused_is_a_fetch_error_with_its_own_code():
    assert issubclass(nf.Refused, nf.FetchError) and nf.Refused("x").code == "REFUSED_BY_GUARD"


def test_proxy_environment_is_ignored(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    f, log = fetcher([FakeResponse(200, [], b"x")])
    f("https://example.com/", "GET", {})
    assert log[0]["ip"] == "93.184.216.34"


class _Tick:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def _slow_fetcher(clk, script, *, step, hosts, **kw):
    tried = []

    def opener(scheme, host, ip, port, timeout):
        tried.append((ip, timeout))
        clk.t += step
        if script is None:
            raise socket.timeout("black hole")
        return FakeConn(script, [], ip, host)
    return nf.make_fetcher(resolver=lambda h, p: hosts, opener=opener, clock=clk, **kw), tried


def test_many_unreachable_addresses_cannot_run_past_the_deadline():
    hosts = [f"93.184.216.{i}" for i in range(20, 40)]
    clk = _Tick()
    f, tried = _slow_fetcher(clk, None, step=25, hosts=hosts, deadline=40)
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/", "GET", {})
    assert e.value.code == "TIMEOUT" and "deadline" in str(e.value) and len(tried) == 2
    assert tried[0][1] == 20 and tried[1][1] == 15            # a later attempt never gets more time than the deadline has left
    f, tried = _slow_fetcher(_Tick(), None, step=0, hosts=hosts, deadline=1000)
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/", "GET", {})
    assert e.value.code == "TIMEOUT" and len(tried) == nf.MAX_ADDRESSES_TRIED


def test_the_deadline_is_checked_before_every_redirect_hop():
    clk = _Tick()
    f, tried = _slow_fetcher(clk, [FakeResponse(302, [("Location", "/b")], b""), FakeResponse(200, [], b"late")], step=70, hosts=["93.184.216.34"], deadline=60)
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/a", "GET", {})
    assert e.value.code == "TIMEOUT" and len(tried) == 1


class _Seen(BaseHTTPRequestHandler):
    seen: list = []

    def do_GET(self):  # noqa: N802
        _Seen.seen.append({k.lower(): v for k, v in self.headers.items()})
        body = b"{}"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture()
def loopback_server():
    _Seen.seen = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Seen)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


@pytest.mark.parametrize("url", ["http://169.254.169.254/latest/meta-data/", "http://10.0.0.1/", "http://192.168.1.20:80/", "http://100.64.0.1/",
                                 "https://example.com/", "http://93.184.216.34/", "http://instance.local/", "http://searx.lan/", "http://2130706433/",
                                 "http://[fe80::1]/", "ftp://127.0.0.1/", "file:///etc/passwd", "http://u:p@127.0.0.1/", "http://127.0.0.1:99999/"])
def test_the_instance_fetch_refuses_every_target_that_is_not_loopback(url, monkeypatch):
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("a connection was opened"))
    with pytest.raises(nf.Refused):
        nf.user_instance_get(url, {"Authorization": "Bearer x"})


def test_the_instance_fetch_drops_credential_headers_and_reaches_loopback(loopback_server):
    r = nf.user_instance_get(f"http://127.0.0.1:{loopback_server}/search?q=x", {"Cookie": "a=b", "Authorization": "Bearer x", "Proxy-Authorization": "y",
                                                                                "Accept": "application/json", "User-Agent": "t/1"})
    assert r.status == 200 and r.body == b"{}"
    sent = _Seen.seen[0]
    assert "cookie" not in sent and "authorization" not in sent and "proxy-authorization" not in sent
    assert sent["accept"] == "application/json" and sent["user-agent"] == "t/1"


def test_the_instance_fetch_connects_to_the_checked_loopback_address_of_a_name(loopback_server, monkeypatch):
    answers = []

    def resolver(host, port):
        answers.append(host)
        return [(2, 1, 6, "", ("127.0.0.1", int(port or 0)))]
    monkeypatch.setattr(smbf_net, "RESOLVER", resolver)
    r = nf.user_instance_get(f"http://localhost:{loopback_server}/search", {})
    assert r.status == 200 and answers == ["localhost"]            # the name was resolved once, for the check, and not again by the connection
