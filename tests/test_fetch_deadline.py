"""The fetcher's overall deadline: connect time, socket timeouts cut to the time left, a peer that sends one byte at a time, name
lookups that never answer, and the address check of a URL that is handed to a third party. Offline: fake clocks and fake
connections, plus a throw-away server on 127.0.0.1 for the slow-peer tests (the fetcher is pointed at it by its opener)."""
from __future__ import annotations

import http.client
import socket
import threading
import time

import pytest

import smbf_netfetch as nf


class Tick:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeSock:
    def __init__(self, clk=None, step=0.0):
        self.timeouts, self.clk, self.step = [], clk, step

    def settimeout(self, value):
        self.timeouts.append(value)

    def shutdown(self, how):
        pass


class FakeResponse:
    def __init__(self, sock, clk, step, chunks):
        self.status, self.sock, self.clk, self.step, self.chunks = 200, sock, clk, step, list(chunks)

    def getheaders(self):
        return []

    def read1(self, n=-1):
        self.clk.t += self.step
        return self.chunks.pop(0) if self.chunks else b""


class FakeConn:
    def __init__(self, sock, response, clk, step):
        self.sock, self.response, self.clk, self.step = sock, response, clk, step

    def request(self, method, path, headers=None):
        pass

    def getresponse(self):
        self.clk.t += self.step
        return self.response

    def close(self):
        pass


def resolver(host, port):
    return ["93.184.216.34"]


def test_a_connect_never_gets_more_time_than_is_left():
    clk, seen = Tick(), []

    def opener(scheme, host, ip, port, timeout):
        seen.append(timeout)
        raise socket.timeout("black hole")
    f = nf.make_fetcher(resolver=resolver, opener=opener, clock=clk, timeout=20, deadline=0.2)
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/")
    assert e.value.code == "TIMEOUT" and seen == [0.2]            # not a floor of one second


def test_the_socket_timeout_is_cut_to_the_time_left_before_the_answer_and_before_every_read():
    clk = Tick()
    sock = FakeSock()
    resp = FakeResponse(sock, clk, 2.0, [b"a", b"b", b"c"])
    f = nf.make_fetcher(resolver=resolver, opener=lambda *a: FakeConn(sock, resp, clk, 3.0), clock=clk, timeout=20, deadline=10)
    r = f("https://example.com/")
    assert r.body == b"abc"
    assert sock.timeouts == [10, 7.0, 5.0, 3.0, 1.0]            # smaller every time: the deadline is being used up


def test_a_read_that_starts_after_the_deadline_is_not_made():
    clk = Tick()
    sock = FakeSock()
    resp = FakeResponse(sock, clk, 5.0, [b"a"] * 100)
    f = nf.make_fetcher(resolver=resolver, opener=lambda *a: FakeConn(sock, resp, clk, 0.0), clock=clk, timeout=20, deadline=12)
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/")
    assert e.value.code == "TIMEOUT" and len(resp.chunks) == 100 - 3


def test_a_per_call_deadline_replaces_the_default_but_never_extends_it():
    clk, seen = Tick(), []

    def opener(scheme, host, ip, port, timeout):
        seen.append(timeout)
        raise socket.timeout("black hole")
    f = nf.make_fetcher(resolver=resolver, opener=opener, clock=clk, timeout=20, deadline=60)
    for ask in (5, 500):
        with pytest.raises(nf.FetchError):
            f("https://example.com/", deadline=ask)
    assert seen == [5, 20]                                         # 500 is cut to the default 60, and the connect to its own 20


def test_a_per_call_switch_decides_whether_redirects_are_followed():
    clk = Tick()
    sock = FakeSock()

    class Redirect(FakeResponse):
        status = 302

        def getheaders(self):
            return [("Location", "/next")]
    resp = Redirect(sock, clk, 0.0, [])
    f = nf.make_fetcher(resolver=resolver, opener=lambda *a: FakeConn(sock, resp, clk, 0.0), clock=clk)
    assert f("https://example.com/a", follow_redirects=False).url == "https://example.com/a"


# ---- a peer that sends one byte at a time

def _drip_server(head: bytes, body: bytes, every: float):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    stop = threading.Event()

    def serve():
        srv.settimeout(5)
        try:
            conn, _ = srv.accept()
        except OSError:
            return
        conn.recv(65536)
        try:
            for part in (head, body):
                for i in range(len(part)):
                    if stop.is_set():
                        return
                    conn.sendall(part[i:i + 1])
                    time.sleep(every)
        except OSError:
            pass
        finally:
            conn.close()
    threading.Thread(target=serve, daemon=True).start()
    return srv, srv.getsockname()[1], stop


def _local_opener(port):
    def opener(scheme, host, ip, port_, timeout):
        return http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    return opener


def test_a_peer_that_drips_its_headers_cannot_keep_the_call_alive_past_the_deadline():
    srv, port, stop = _drip_server(b"HTTP/1.1 200 OK\r\nX-Slow: " + b"a" * 400 + b"\r\n\r\n", b"", 0.05)
    try:
        f = nf.make_fetcher(resolver=resolver, opener=_local_opener(port), timeout=1.0, deadline=0.8)
        t0 = time.monotonic()
        with pytest.raises(nf.FetchError) as e:
            f("http://example.com/")
        assert e.value.code == "TIMEOUT" and time.monotonic() - t0 < 4
    finally:
        stop.set()
        srv.close()


def test_a_peer_that_drips_its_body_cannot_keep_the_call_alive_past_the_deadline():
    head = b"HTTP/1.1 200 OK\r\nContent-Length: 5000\r\nConnection: close\r\n\r\n"
    srv, port, stop = _drip_server(head, b"x" * 5000, 0.05)
    try:
        f = nf.make_fetcher(resolver=resolver, opener=_local_opener(port), timeout=1.0, deadline=0.8)
        t0 = time.monotonic()
        with pytest.raises(nf.FetchError) as e:
            f("http://example.com/")
        assert e.value.code == "TIMEOUT" and time.monotonic() - t0 < 4
    finally:
        stop.set()
        srv.close()


# ---- name lookups that never answer

def test_a_lookup_that_does_not_answer_ends_at_the_deadline_and_the_number_of_waiting_lookups_is_capped(monkeypatch):
    monkeypatch.setattr(nf, "_LOOKUP_SLOTS", threading.BoundedSemaphore(2))
    gate = threading.Event()

    def stuck(host, port):
        gate.wait(10)
        return ["93.184.216.34"]
    try:
        for _ in range(2):
            t0 = time.monotonic()
            with pytest.raises(nf.FetchError) as e:
                nf._lookup(stuck, "slow.example", 80, 0.1)
            assert e.value.code == "TIMEOUT" and time.monotonic() - t0 < 2
        with pytest.raises(nf.FetchError) as e:                               # both slots are still held by lookups that never came back
            nf._lookup(stuck, "slow.example", 80, 0.1)
        assert e.value.code == "TIMEOUT" and "too many" in str(e.value)
    finally:
        gate.set()
    for _ in range(100):                                                      # the lookups end: the slots come back
        if nf._LOOKUP_SLOTS.acquire(blocking=False):
            nf._LOOKUP_SLOTS.release()
            break
        time.sleep(0.02)
    assert nf._lookup(lambda h, p: ["93.184.216.34"], "fast.example", 80, 1.0) == ["93.184.216.34"]


def test_the_fetcher_asks_for_a_name_only_while_time_is_left():
    f = nf.make_fetcher(resolver=lambda h, p: pytest.fail("a name was looked up after the deadline"), clock=Tick(), deadline=0)
    with pytest.raises(nf.FetchError) as e:
        f("https://example.com/")
    assert e.value.code == "TIMEOUT"


# ---- a URL that is handed to a third party

@pytest.mark.parametrize("url", ["http://169.254.169.254.nip.io/", "http://localtest.me/", "https://rebind.example/path"])
def test_a_name_that_points_at_a_private_address_is_not_handed_on(url):
    hosts = {"169.254.169.254.nip.io": ["169.254.169.254"], "localtest.me": ["127.0.0.1"], "rebind.example": ["93.184.216.34", "10.0.0.7"]}
    f = nf.make_fetcher(resolver=lambda h, p: hosts[h])
    assert "non-public" in f.target_check(url)


def test_a_public_name_and_a_name_that_does_not_resolve_are_handed_on():
    def resolve(host, port):
        if host == "gone.example":
            raise nf.FetchError("no such host", "DNS")
        return ["93.184.216.34"]
    f = nf.make_fetcher(resolver=resolve)
    assert f.target_check("https://news.example/story") is None
    assert f.target_check("https://gone.example/story") is None
    assert f.target_check("http://10.0.0.1/") and f.target_check("http://127.0.0.1:80/") and f.target_check("http://example.com:8080/")


def test_a_lookup_that_does_not_answer_is_not_judged_public():
    gate = threading.Event()
    f = nf.make_fetcher(resolver=lambda h, p: gate.wait(5) or ["93.184.216.34"], deadline=0.1)
    try:
        assert "deadline" in f.target_check("https://slow.example/")
    finally:
        gate.set()
