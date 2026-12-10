"""The User-Agent reaches the wire on every outgoing request: the research engine's page and search fetches, the readers,
the account check and the post reader. The real fetcher (smbf_netfetch.make_fetcher) is used end to end; only DNS and
the connection are replaced, and the headers that the connection receives are what is asserted. No socket is opened."""
from __future__ import annotations

import json

import pytest

import smbf_ingest
import smbf_namecheck as h
import smbf_netfetch as nf
import smbf_reach as cr
import smbf_research as rs
import smbf_store as cs
from reach_helpers import FIXTURES, Clock, now

PAGE = ("<html><head><title>Fixture page</title></head><body><p>" + "A short fictional paragraph about a bridge. " * 12
        + "</p></body></html>").encode()


class WireResponse:
    def __init__(self, status, headers, body):
        self.status, self._h, self._b, self._pos = status, headers, body, 0

    def getheaders(self):
        return list(self._h)

    def read(self, n=-1):
        end = len(self._b) if n is None or n < 0 else min(len(self._b), self._pos + n)
        chunk, self._pos = self._b[self._pos:end], end
        return chunk


class WireConn:
    def __init__(self, log, host, answer):
        self.log, self.host, self.answer = log, host, answer

    def request(self, method, path, headers=None):
        self.log.append({"host": self.host, "method": method, "path": path, "headers": dict(headers or {})})

    def getresponse(self):
        status, headers, body = self.answer(self.log[-1])
        return WireResponse(status, headers, body)

    def close(self):
        pass


@pytest.fixture()
def wire(monkeypatch):
    """Replace DNS and the connection of the one fetcher; return the log of what would have been sent."""
    log: list[dict] = []

    def answer(req):
        if req["path"].startswith("/robots.txt"):
            return 404, [("Content-Type", "text/plain")], b""
        if req["host"] == "api.github.com":
            return 200, [("Content-Type", "application/json")], (FIXTURES / "github_user.json").read_bytes()
        if "json" in req["headers"].get("Accept", "") and "html" not in req["headers"].get("Accept", ""):
            return 200, [("Content-Type", "application/json")], json.dumps({"results": []}).encode()
        return 200, [("Content-Type", "text/html; charset=utf-8")], PAGE

    monkeypatch.setattr(nf, "_resolve", lambda host, port: ["93.184.216.34"])
    monkeypatch.setattr(nf, "_open", lambda scheme, host, ip, port, timeout: WireConn(log, host, answer))
    return log


def assert_ua(log, prefix):
    assert log, "no request reached the wire"
    for req in log:
        ua = req["headers"].get("User-Agent")
        assert ua and ua.startswith(prefix), (req["host"], req["path"], ua)


def test_engine_page_fetch_sends_the_user_agent(wire, tmp_path):
    st = cs.RunStore.create(tmp_path / "run", "Did the bridge flood?")
    eng = rs.Engine(st, http_get=rs.guarded_get)
    out = eng.fetch("https://news.example.com/bridge")
    assert "source" in out, out
    assert_ua(wire, "Mozilla/5.0 (compatible; smbf-research")


def test_search_instance_fetch_sends_the_user_agent(wire):
    r = rs._plain_get("https://search.example.org/search?q=bridge&format=json")
    assert r.status == 200
    assert_ua(wire, "Mozilla/5.0 (compatible; smbf-research")


def test_reader_fetches_send_the_user_agent(wire):
    clk = Clock()
    reach = cr.Reach(cr.default_fetcher(), now=now, clock=clk, sleep=clk.sleep, env={})
    assert reach.web("https://news.example.com/bridge")["status"] == "OK"
    assert reach.github("user", "acme-fictional")["status"] == "OK"
    assert {r["host"] for r in wire} == {"news.example.com", "api.github.com"}      # the page, its robots.txt and the API
    assert_ua(wire, "smbf-reach/")


def test_account_check_sends_the_user_agent(wire):
    rule = h.load_rules()["by_id"]["github"]
    clk = Clock()
    res = h.check_site(rule, "alice", http_get=nf.make_fetcher(), pacer=h._granted_pacer(names=("alice",), requests=1, clock=clk, sleep=clk.sleep), now=now)
    assert res["attempts"][0]["http_status"] == 200
    assert_ua(wire, "smbf-handle-check/")


def test_post_reader_sends_the_user_agent(wire):
    status, _headers, _body = smbf_ingest._default_opener("https://example.com/post")
    assert status == 200
    assert_ua(wire, smbf_ingest.USER_AGENT[:10])
