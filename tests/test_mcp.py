import smbf_mcp as M
from helpers import valid_report


def test_tools_are_listed():
    assert set(M.TOOLS) == {"extract_claims", "analyze_signals", "validate_report", "render_report", "check_post", "analyze_media", "teardown_video", "influencer_rating", "judge_pack", "cross_exam"}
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
