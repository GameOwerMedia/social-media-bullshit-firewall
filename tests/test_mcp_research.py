"""The research steps, the gate and the readers over MCP (called as plain functions; the stdio server has its own smoke test)."""
from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

import pytest

import smbf_mcp as M
import smbf_net
import smbf_research as RS

sys.path.insert(0, str(Path(__file__).resolve().parent / "research"))
from fixture_run import Fixture  # noqa: E402

NEW = {"research_start", "research_plan", "research_results", "research_fetch", "research_read", "research_evidence", "research_gaps",
       "research_next_round", "gate", "gate_judge_pack", "read_public"}
PAGE = ("<html><head><title>Bridge opens</title></head><body><article><p>The Harbor Bridge in Marlowe Bay opened to traffic on "
        "12 March 2024 after three years of construction. It carries four lanes of traffic and a footpath.</p></article></body></html>")


def test_the_new_tools_are_listed_and_documented():
    assert NEW <= set(M.TOOLS)
    for name in NEW:
        assert M.TOOLS[name].__doc__ and len(M.TOOLS[name].__doc__) > 60, name


def test_there_is_no_tool_for_the_one_name_account_check():
    for name in M.TOOLS:
        assert not any(w in name for w in ("handle", "username", "namecheck", "account_check")), name
    assert "smbf_namecheck" not in inspect.getsource(M)


def test_no_tool_takes_a_path_a_reader_proxy_or_a_tool_location():
    banned = {"allow_third_party", "via", "third_party", "ytdlp", "ytdlp_path", "yt_dlp", "proxy", "path", "folder", "dir", "env", "http_get", "file",
              "acknowledge_opt_in", "purpose"}
    for name in NEW:
        params = set(inspect.signature(M.TOOLS[name]).parameters)
        assert not params & banned, (name, params & banned)


@pytest.mark.parametrize("bad", ["../x", "a/b", "a\\b", "", ".hidden", "x" * 80, "C:/x"])
def test_a_run_is_a_name_never_a_path(bad):
    assert "error" in M.research_start("q", name=bad) or bad == ""
    assert "error" in M.research_gaps(bad)
    assert "error" in M.gate(bad, "A sentence of 3 words here.")


def test_research_steps_over_mcp(monkeypatch):
    monkeypatch.setattr(RS, "guarded_get", lambda url, **k: {"status": 200, "headers": {"Content-Type": "text/html"}, "body": PAGE.encode(), "url": url})
    start = M.research_start("When did the Harbor Bridge open?", name="bridge")
    assert start["run"] == "bridge"
    assert "error" in M.research_start("again", name="bridge"), "an existing run is not overwritten"
    assert M.research_plan("bridge", {"subquestions": [{"question": "When did it open?", "queries": ["bridge opening"]}]})
    q = M.research_results("bridge", "bridge opening", [{"url": "https://news-a.example/story", "title": "Bridge opens", "snippet": "x"}], "Q1")
    assert q["query"] == "q1" and not q["duplicate"]
    assert M.research_results("bridge", "  Bridge OPENING ", [])["duplicate"] is True
    got = M.research_fetch("bridge", query="q1", limit=3)
    assert got["fetched"][0].get("source") == "S1"
    blk = M.research_read("bridge", "S1")
    assert "<<<DATA" in blk["block"] and "12 March 2024" in blk["block"]
    ev = M.research_evidence("bridge", [{"source": "S1", "subq": "Q1", "claim": "date", "span": "The Harbor Bridge in Marlowe Bay opened to traffic on 12 March 2024"},
                                        {"source": "S1", "subq": "Q1", "claim": "bad", "span": "opened on 19 March 2024 to traffic"}])
    assert len(ev["accepted"]) == 1 and len(ev["rejected"]) == 1, "a passage that is not verbatim is rejected"
    gaps = M.research_gaps("bridge")
    assert gaps["gaps"]["subquestions"][0]["clusters"] == 1 and "status" in gaps
    g = M.gate("bridge", "The Harbor Bridge in Marlowe Bay opened on 12 March 2024. [S1:e1] The Harbor Bridge in Marlowe Bay opened on 19 March 2024. [S1:e1]")
    assert g["header"]["labels"]["UNSUPPORTED"] == 1 and "[UNSUPPORTED" in g["gated_report"] and g["header"]["entailment"] == "entailment not checked"
    strict = M.gate("bridge", "The Harbor Bridge in Marlowe Bay opened on 12 March 2024. [S1:e1] The Harbor Bridge in Marlowe Bay opened on 19 March 2024. [S1:e1]", strict=True)
    assert "19 March" not in strict["gated_report"]
    pack = M.gate_judge_pack("bridge", "The Harbor Bridge in Marlowe Bay opened on 12 March 2024. [S1:e1]")
    assert pack["items"] and "untrusted" in pack["instructions"]
    assert M.research_next_round("bridge")


def test_a_fetch_the_guard_refuses_is_reported_and_opens_no_connection(monkeypatch):
    monkeypatch.setattr(smbf_net, "CONNECTOR", lambda *a, **k: pytest.fail("a connection was opened"))
    M.research_start("q", name="guarded")
    out = M.research_fetch("guarded", urls=["http://127.0.0.1/admin", "http://example.com:8080/", "http://169.254.169.254/latest/meta-data"])
    assert len(out["fetched"]) == 3 and all("refused" in json.dumps(o) for o in out["fetched"])
    assert "error" in M.research_fetch("guarded")


def test_the_gate_over_mcp_reads_the_same_run_as_the_command_line(tmp_path, monkeypatch):
    f = Fixture(root=Path(M._run_dir("fixture")))
    try:
        out = M.gate("fixture", f.cite("The Harbor Bridge in Marlowe Bay opened on 12 March 2024. [@p01:open] [@p02:open]"))
        assert out["header"]["labels"]["SUPPORTED-BY-SPAN"] == 1
    finally:
        f.close()


def test_read_public_refuses_a_private_address_and_an_unknown_source(monkeypatch):
    monkeypatch.setattr(smbf_net, "CONNECTOR", lambda *a, **k: pytest.fail("a connection was opened"))
    out = M.read_public("web", "http://127.0.0.1/secret")
    assert out["status"] in ("REFUSED_BY_GUARD", "BAD_INPUT") and out["completeness_verified"] is False and out["access"] == "public"
    assert "error" in M.read_public("reddit", "x") and "error" in M.read_public("jina", "x")
    assert M.read_public("github", "not a name!")["status"] == "BAD_INPUT"


def _fake_net(disallow_all=False):
    """A fake network for guarded_get: robots.txt per host (everything disallowed or no file), the same page for every URL."""
    calls = []

    def get(url, **k):
        calls.append(url)
        if url.endswith("/robots.txt"):
            if disallow_all:
                return {"status": 200, "headers": {"content-type": "text/plain"}, "url": url, "body": b"User-agent: *\nDisallow: /\n"}
            return {"status": 404, "headers": {}, "url": url, "body": b""}
        return {"status": 200, "headers": {"content-type": "text/html"}, "url": url, "body": PAGE.encode()}
    get.calls = calls
    return get


def test_research_fetch_over_mcp_stops_at_the_fetch_budget(monkeypatch):
    net = _fake_net(disallow_all=True)
    monkeypatch.setattr(RS, "guarded_get", net)
    assert "error" not in M.research_start("q", name="longlist")
    out = M.research_fetch("longlist", urls=[f"https://h{i}.example/p" for i in range(300)])
    assert len(net.calls) <= 30, "robots.txt requests count against the fetch budget"
    assert len(out["fetched"]) <= 31 and out["fetched"][-1].get("skipped")


def test_research_fetch_over_mcp_keeps_the_kind_of_a_query_fetch(monkeypatch):
    monkeypatch.setattr(RS, "guarded_get", _fake_net())
    M.research_start("q", name="kinds")
    M.research_plan("kinds", {"subquestions": [{"question": "when?", "queries": ["x"]}]})
    M.research_results("kinds", "bridge opening", [{"url": "https://a.example/1", "title": "t", "snippet": "s"}], "Q1")
    got = M.research_fetch("kinds", query="q1", kind="primary")
    assert got["fetched"][0].get("source") == "S1"
    ev = M.research_evidence("kinds", [{"source": "S1", "subq": "Q1", "claim": "c", "span": "The Harbor Bridge in Marlowe Bay opened"}])
    assert len(ev["accepted"]) == 1
    assert M.research_gaps("kinds")["gaps"]["subquestions"][0]["primary"] is True
