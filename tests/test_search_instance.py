"""The user's own search instance: guarded by default, a localhost exception only on an explicit opt-in."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import smbf_net
import smbf_netfetch
import smbf_research as RS


class _Handler(BaseHTTPRequestHandler):
    seen: list = []

    def do_GET(self):  # noqa: N802
        _Handler.seen.append((self.path, self.headers.get("Host")))
        if self.path.startswith("/redirect-meta"):
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data")
            self.end_headers()
            return
        if self.path.startswith("/redirect-loopback"):
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:1/search")
            self.end_headers()
            return
        body = json.dumps({"results": [{"url": "https://news-a.example/story", "title": "A story", "content": "Text."}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # silence
        pass


@pytest.fixture()
def instance():
    _Handler.seen = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def test_without_the_opt_in_a_loopback_instance_is_refused_and_never_contacted(instance):
    sx = RS.SearxngSearch(base_url=instance, environ={})
    with pytest.raises(RS.FetchRefused):
        sx("anything")
    assert _Handler.seen == []


def test_the_opt_in_variable_is_read_from_the_environment(instance):
    sx = RS.SearxngSearch(base_url=instance, environ={RS.ENV_SEARXNG_LOCALHOST: "1"})
    got = sx("harbor bridge")
    assert got and got[0]["url"].startswith("https://news-a.example/") and _Handler.seen[0][0].startswith("/search?q=harbor+bridge")
    assert RS.SearxngSearch(base_url=instance, environ={RS.ENV_SEARXNG_LOCALHOST: "yes"}).allow_localhost is False


def test_the_name_localhost_is_pinned_to_the_checked_loopback_address(instance, monkeypatch):
    port = instance.rsplit(":", 1)[1]
    monkeypatch.setattr(smbf_net, "RESOLVER", lambda h, p: [(2, 1, 6, "", ("127.0.0.1", int(p or 0)))])
    r = RS._plain_get(f"http://localhost:{port}/search?q=x", allow_localhost=True)
    assert r.status == 200 and _Handler.seen[0][1] == f"localhost:{port}"


@pytest.mark.parametrize("host", ["10.0.0.5", "192.168.1.20", "172.16.0.9", "100.64.0.1", "169.254.169.254", "instance.local", "searx.lan"])
def test_a_home_network_instance_is_not_supported_even_with_the_opt_in(host, monkeypatch):
    monkeypatch.setattr(smbf_net, "CONNECTOR", lambda *a, **k: pytest.fail("a connection was opened"))
    monkeypatch.setattr(smbf_netfetch, "user_instance_get", lambda *a, **k: pytest.fail("the unguarded GET was used"))
    with pytest.raises(RS.FetchRefused):
        RS._plain_get(f"http://{host}:8080/search?q=x", allow_localhost=True)


def test_a_name_that_also_answers_with_a_private_address_is_not_loopback(monkeypatch):
    monkeypatch.setattr(smbf_net, "RESOLVER", lambda h, p: [(2, 1, 6, "", ("127.0.0.1", 0)), (2, 1, 6, "", ("10.0.0.7", 0))])
    monkeypatch.setattr(smbf_netfetch, "user_instance_get", lambda *a, **k: pytest.fail("the unguarded GET was used"))
    assert smbf_net.loopback_addresses("localhost", 80) == []
    with pytest.raises(RS.FetchRefused):
        RS._plain_get("http://localhost:8080/search?q=x", allow_localhost=True)


@pytest.mark.parametrize("path", ["/redirect-meta", "/redirect-loopback"])
def test_a_redirect_from_the_local_instance_is_never_followed_to_a_non_public_address(instance, monkeypatch, path):
    opened = []
    monkeypatch.setattr(smbf_net, "CONNECTOR", lambda *a, **k: opened.append(a) or pytest.fail("a connection was opened to a redirect target"))
    with pytest.raises(RS.FetchRefused):
        RS._plain_get(instance + path, allow_localhost=True)
    assert not opened
