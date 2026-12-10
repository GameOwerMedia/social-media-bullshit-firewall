"""The one network guard: which addresses are public, and a connection that is pinned to the address that was checked."""
import socket
import threading
import urllib.error

import pytest

import smbf_ingest as I
import smbf_net as N

REAL_CONNECT = socket.socket.connect  # conftest blocks connect for every test; a few tests here need loopback


@pytest.mark.parametrize("ip", [
    "100.64.0.1", "100.127.255.254",            # shared address space (CGNAT)
    "64:ff9b::7f00:1", "64:ff9b::a00:1",         # NAT64 wrapping 127.0.0.1 and 10.0.0.1
    "::ffff:127.0.0.1", "::ffff:169.254.169.254",  # IPv4-mapped
    "::7f00:1",                                  # IPv4-compatible
    "192.88.99.1", "192.0.0.9", "198.18.0.1",    # forms that is_global lets through or that are never routed publicly
    "ff02::1", "fec0::1", "2002:7f00:1::1", "2001:0:4136:e378:8000:63bf:3fff:fdd2",
    "127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "fe80::1", "0.0.0.0", "224.0.0.1", "255.255.255.255",
])
def test_non_public_forms_are_refused(ip):
    assert N.ip_is_public(ip) is False, ip
    assert N.host_is_public(ip)[0] is False


@pytest.mark.parametrize("ip", ["8.8.8.8", "93.184.216.34", "2606:4700:4700::1111", "::ffff:8.8.8.8", "64:ff9b::808:808"])
def test_public_addresses_pass(ip):
    assert N.ip_is_public(ip) is True, ip


def test_the_host_guard_of_the_plain_fetch_uses_the_same_policy():
    for ip in ("100.64.0.1", "64:ff9b::7f00:1", "192.88.99.1"):
        assert I.host_is_public(ip)[0] is False, ip
    fake = lambda host, port: [(2, 1, 6, "", ("100.64.1.1", 0))]
    assert I.host_is_public("cgnat.example.com", resolver=fake)[0] is False


def test_connect_resolves_once_and_connects_to_the_checked_address():
    """DNS rebinding: the second answer would be internal. The connection must use the first (checked) answer only."""
    answers = [[(2, 1, 6, "", ("93.184.216.34", 0))], [(2, 1, 6, "", ("127.0.0.1", 0))]]
    calls = []

    def resolver(host, port):
        calls.append(host)
        return answers[min(len(calls) - 1, 1)]
    connected = []

    def connector(addr, timeout, source):
        connected.append(addr)
        return "socket"
    assert N.connect_public("rebind.example.com", 443, 5, resolver=resolver, connector=connector) == "socket"
    assert connected == [("93.184.216.34", 443)] and len(calls) == 1


def test_connect_refuses_when_any_answer_is_internal():
    mixed = lambda host, port: [(2, 1, 6, "", ("93.184.216.34", 0)), (2, 1, 6, "", ("10.0.0.7", 0))]
    with pytest.raises(PermissionError):
        N.connect_public("mixed.example.com", 80, 5, resolver=mixed, connector=lambda *a: "never")
    for host in ("localhost", "127.0.0.1", "100.64.0.1", "printer.local"):
        with pytest.raises(PermissionError):
            N.connect_public(host, 80, 5, resolver=lambda h, p: [(2, 1, 6, "", ("8.8.8.8", 0))], connector=lambda *a: "never")


def _serve_one_response(sock, body=b"hello"):
    def run():
        try:
            data = b""
            while b"\r\n\r\n" not in data:
                data += sock.recv(4096)
            sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body)
        finally:
            sock.close()
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


def test_default_opener_connects_to_the_checked_ip_only(monkeypatch):
    """The plain fetch: one DNS lookup, then a connection to that address. Before the fix urllib resolved the name again."""
    monkeypatch.setattr(socket.socket, "connect", REAL_CONNECT)  # socketpair needs loopback on Windows
    answers = [[(2, 1, 6, "", ("93.184.216.34", 0))], [(2, 1, 6, "", ("127.0.0.1", 0))]]
    calls, connected = [], []

    def resolver(host, port):
        calls.append(host)
        return answers[min(len(calls) - 1, 1)]
    a, b = socket.socketpair()
    threads = []

    def connector(addr, timeout, source):
        connected.append(addr)
        threads.append(_serve_one_response(b))
        return a
    monkeypatch.setattr(N, "RESOLVER", resolver)
    monkeypatch.setattr(N, "CONNECTOR", connector)
    status, headers, body = I._default_opener("http://rebind.example.com/page")
    assert (status, body) == (200, b"hello")
    assert connected == [("93.184.216.34", 80)] and len(calls) == 1
    threads[0].join(5)
    a.close()


def test_default_opener_refuses_an_internal_answer_as_permission_error(monkeypatch):
    monkeypatch.setattr(N, "RESOLVER", lambda host, port: [(2, 1, 6, "", ("10.1.2.3", 0))])
    monkeypatch.setattr(N, "CONNECTOR", lambda *a: pytest.fail("must not connect"))
    with pytest.raises(PermissionError):
        I._default_opener("https://internal-name.example.com/")
    # and through the page fetch the status is REFUSED, not a generic network error
    r = I.fetch_page("https://internal-name.example.com/", host_check=lambda h: (True, ""))
    assert r["status"] == "REFUSED"


def test_environment_proxies_are_not_used(monkeypatch):
    """A proxy would resolve the host itself, so the guard could not see the connection."""
    import urllib.request
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example.com:3128")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example.com:3128")
    stock = urllib.request.build_opener()
    assert any(type(h).__name__ == "ProxyHandler" and h.proxies for h in stock.handlers)  # the stock opener would use it
    assert not any(type(h).__name__ == "ProxyHandler" and h.proxies for h in N.pinned_opener().handlers)


def test_whois_socket_is_pinned_like_the_fetch(monkeypatch):
    import smbf_domains as D
    seen = []
    monkeypatch.setattr(N, "RESOLVER", lambda host, port: [(2, 1, 6, "", ("10.9.9.9", 0))])
    monkeypatch.setattr(N, "CONNECTOR", lambda *a: seen.append(a))
    with pytest.raises(PermissionError):
        D.whois_query("whois.rebind.example.com", "example.com")
    assert seen == []
    assert isinstance(urllib.error.URLError("x"), OSError)  # a refused address inside urllib is an OSError too
