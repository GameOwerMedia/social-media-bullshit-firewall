import smbf_mcp as M
from helpers import valid_report


def test_tools_are_listed():
    assert set(M.TOOLS) == {"extract_claims", "analyze_signals", "validate_report", "render_report", "check_post", "analyze_media", "teardown_video", "influencer_rating", "judge_pack", "cross_exam",
                              "research_start", "research_plan", "research_results", "research_fetch", "research_read", "research_evidence", "research_gaps", "research_next_round", "gate", "gate_judge_pack", "read_public", "analyze_module"}
    for fn in M.TOOLS.values():
        assert fn.__doc__


def test_offline_tools():
    assert M.validate_report(valid_report()) == {"ok": True, "errors": []}
    r = M.render_report(valid_report(), lang="en")
    assert r["level"]["level"] == 861 and "/ 999**" in r["markdown"]
    bad = valid_report()
    bad["claims"][2]["verdict"] = "FALSE"
    assert M.render_report(bad)["error"] == "invalid report"
    assert M.extract_claims("Who did this?")["candidates"][0]["type_guess"] == "QUESTION"


def test_check_post_offline_text():
    r = M.check_post(text="Unemployment rose to 12% in November. I think it is a disgrace.", offline=True)
    assert r["report"]["status"] == "DRAFT"
    assert [c["claim_type"] for c in r["report"]["claims"]] == ["FACT", "OPINION"]


def test_instructions_say_meme_scale():
    assert "0 to 999" in M.INSTRUCTIONS and "not a verdict" in M.INSTRUCTIONS


def test_analyze_media_tool_handles_a_missing_file():
    assert M.analyze_media("/no/such/file.jpg")["status"] == "ERROR"


def test_check_post_report_says_stealth_off_by_default():
    r = M.check_post(text="Unemployment rose to 12% in November.", offline=True)
    assert r["report"]["fetch"]["stealth"] is False
    assert "stealth: off" in r["markdown"]


def test_check_post_has_no_stealth_argument_a_model_could_set():
    """Stealth is a human decision. Before the fix a model (or a page talking to it) could pass stealth=True."""
    import inspect
    assert "stealth" not in inspect.signature(M.check_post).parameters
    try:
        M.check_post(text="x", offline=True, stealth=True)
        raise AssertionError("stealth=True must be rejected")
    except TypeError:
        pass


def test_mcp_stealth_only_from_the_servers_environment(monkeypatch):
    seen = {}

    def fake_ingest(url=None, text=None, offline=False, stealth=False, **kw):
        seen["stealth"] = stealth
        return {"status": "OK", "text": "Unemployment rose to 12% in November.", "source": "pasted", "untrusted": True,
                "stealth": False, "stealth_requested": bool(stealth), "backend": None, "injection_hints": [], "notes": []}
    monkeypatch.setattr(M.I, "ingest", fake_ingest)
    M.check_post(text="x", offline=True)
    assert seen["stealth"] is False
    monkeypatch.setenv("SMBF_STEALTH", "1")
    M.check_post(text="x", offline=True)
    assert seen["stealth"] is True


def test_mcp_tool_list_does_not_widen_what_leaves_the_machine():
    import inspect
    for name, fn in M.TOOLS.items():
        params = set(inspect.signature(fn).parameters)
        assert not params & {"stealth", "allow_online", "teardown_allow_online", "api_key", "key"}, name
