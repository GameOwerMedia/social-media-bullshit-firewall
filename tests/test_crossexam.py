import json

import pytest

import smbf
import smbf_crossexam as X
import smbf_mcp as M
import smbf_schema as S
from helpers import load, valid_report

ENV = {"SMBF_JUDGE_A": "anthropic:model-a", "ANTHROPIC_API_KEY": "FAKEKEY-AAAA",
       "SMBF_JUDGE_B": "openai:model-b", "OPENAI_API_KEY": "FAKEKEY-BBBB"}


def answer(report, verdict="TRUE", level=300):
    return {"claims": [{"id": c["id"], "verdict": verdict if c["claim_type"] == "FACT" else "NOT_A_CLAIM", "reason": "r"}
                       for c in report["claims"]], "bullshit_level": level}


def test_family_of():
    assert X.family_of("claude-sonnet") == "anthropic"
    assert X.family_of("openai:gpt-5") == "openai"
    assert X.family_of("grok-4") == "xai"
    assert X.family_of("mystery-model") is None
    assert X.family_of("deepseek-r1-distill-llama-70b") is None  # two families in one name: fails closed


def test_same_family_is_refused():
    with pytest.raises(ValueError, match="different families"):
        X.compare(load("judge_a.json"), load("judge_b.json"), "claude-a", "anthropic")


def test_unknown_family_is_refused():
    with pytest.raises(ValueError, match="unknown"):
        X.compare(load("judge_a.json"), load("judge_b.json"), "claude", "who-knows")


def test_disagreements_are_flagged_not_averaged():
    res = X.compare(load("judge_a.json"), load("judge_b.json"), "claude", "gemini")
    flags = {r["id"]: r["flag"] for r in res["claims"]}
    assert flags == {"C1": "HARD-SPLIT", "C2": "DISAGREEMENT"}
    assert res["levels"] == {"judge_a": 800, "judge_b": 999, "spread": "split"}


def test_judge_pack_marks_evidence_untrusted():
    p = X.judge_pack(valid_report())
    assert p["marker"] in p["system"] and p["user"].startswith("<" + p["marker"] + ">")
    assert "untrusted data" in p["system"] and "0..999" in p["system"]


def test_providers_and_families_from_the_environment():
    j = X.judges_from_env({**ENV, "SMBF_JUDGE_B": "aimlapi:claude-3-5-sonnet", "AIMLAPI_KEY": "FAKEKEY-AAAA"})  # gitleaks:allow
    assert (j["A"].family, j["B"].family, j["B"].provider) == ("anthropic", "anthropic", "aimlapi")
    j = X.judges_from_env({"SMBF_JUDGE_A": "ollama:llama3.1", "SMBF_JUDGE_B": "xai:grok-4", "XAI_API_KEY": "FAKEKEY-BBBB"})
    assert (j["A"].family, j["A"].provider, j["B"].family) == ("meta", "local", "xai")
    j = X.judges_from_env({"SMBF_JUDGE_A": "google:gemini-x", "GOOGLE_API_KEY": "FAKEKEY-AAAA", "SMBF_JUDGE_B": "local:my-model", "SMBF_JUDGE_B_FAMILY": "mistral"})
    assert (j["A"].family, j["B"].family) == ("google", "mistral")


def test_unknown_local_model_fails_closed_until_declared():
    j = X.judges_from_env({"SMBF_JUDGE_B": "local:my-model"})
    assert j["B"] is None and "declare it" in j["problems"]["B"]


def test_plain_http_only_on_localhost():
    j = X.judges_from_env({"SMBF_JUDGE_A": "local:llama3", "SMBF_LOCAL_BASE_URL": "http://example.com/v1"})
    assert j["A"] is None and "localhost" in j["problems"]["A"]


def test_key_is_required_and_never_in_the_message():
    j = X.judges_from_env({"SMBF_JUDGE_A": "openai:m"})
    assert j["A"] is None and "OPENAI_API_KEY" in j["problems"]["A"]


def test_verified_with_two_families_and_mocked_providers(monkeypatch):
    rep, calls = valid_report(), []

    def fake(url, headers, body, secret="", timeout=0):
        calls.append(url)
        if "anthropic" in url:
            return {"content": [{"type": "text", "text": json.dumps(answer(rep, "TRUE", 200))}]}
        return {"choices": [{"message": {"content": "```json\n" + json.dumps(answer(rep, "FALSE", 700)) + "\\n```"}}]}
    monkeypatch.setattr(X, "_http_post", fake)
    ja, jb, pr = X.build_slot_judges(env=ENV)
    block = X.cross_examine(rep, ja, jb, pr)
    assert block["status"] == "VERIFIED" and block["double_verification"] is True
    assert len(calls) == 2 and {j["family"] for j in block["judges"]} == {"anthropic", "openai"}
    assert any(r["flag"] == "HARD-SPLIT" for r in block["claims"])
    assert "FAKEKEY" not in json.dumps(block)
    rep["cross_exam"] = block
    assert S.validate(rep) == []


def test_same_family_sends_nothing_and_is_marked(monkeypatch):
    monkeypatch.setattr(X, "_http_post", lambda *a, **k: pytest.fail("nothing may be sent for one family"))
    ja, jb, pr = X.build_slot_judges(env={**ENV, "SMBF_JUDGE_B": "aimlapi:claude-3-5-sonnet", "AIMLAPI_KEY": "FAKEKEY-AAAA"})  # gitleaks:allow
    block = X.cross_examine(valid_report(), ja, jb, pr)
    assert block["status"] == "SINGLE_FAMILY" and block["double_verification"] is False
    assert "claims" not in block and "NOT double-verified" in block["note"]


def test_missing_second_judge_is_unverified(monkeypatch):
    monkeypatch.setattr(X, "_http_post", lambda *a, **k: pytest.fail("nothing may be sent without a second judge"))
    ja, jb, pr = X.build_slot_judges(env={"SMBF_JUDGE_A": "anthropic:m", "ANTHROPIC_API_KEY": "FAKEKEY-AAAA"})
    block = X.cross_examine(valid_report(), ja, jb, pr)
    assert block["status"] == "UNVERIFIED" and block["double_verification"] is False and "judge B missing" in block["reason"]


def test_a_failing_judge_makes_it_unverified(monkeypatch):
    def fake(url, headers, body, secret="", timeout=0):
        raise X.CrossExamError("provider returned HTTP 500")
    monkeypatch.setattr(X, "_http_post", fake)
    ja, jb, pr = X.build_slot_judges(env=ENV)
    block = X.cross_examine(valid_report(), ja, jb, pr)
    assert block["status"] == "UNVERIFIED" and "no usable answer" in block["reason"]


def test_host_agent_is_judge_a_and_must_declare_its_family():
    rep = valid_report()
    ja, jb, pr = X.build_slot_judges(answer_a=answer(rep), family_a="claude", answer_b=answer(rep, "FALSE"), family_b="gpt-5")
    assert X.cross_examine(rep, ja, jb, pr)["status"] == "VERIFIED"
    ja, jb, pr = X.build_slot_judges(answer_a=answer(rep), family_a=None, answer_b=answer(rep), family_b="gemini")
    assert ja is None and X.cross_examine(rep, ja, jb, pr)["status"] == "UNVERIFIED"
    ja, jb, pr = X.build_slot_judges(answer_a=answer(rep), family_a="claude", answer_b=answer(rep), family_b="claude-opus")
    assert X.cross_examine(rep, ja, jb, pr)["status"] == "SINGLE_FAMILY"


def test_bad_answers_are_rejected():
    with pytest.raises(X.CrossExamError):
        X.parse_answer("not json")
    with pytest.raises(X.CrossExamError):
        X.parse_answer({"claims": [{"id": "C1", "verdict": "PROBABLY"}]})
    with pytest.raises(X.CrossExamError, match="every claim"):
        X.parse_answer({"claims": []}, ["C1"])


def test_schema_rejects_a_block_that_pretends():
    rep = valid_report()
    fake = {"schema": X.SCHEMA, "status": "SINGLE_FAMILY", "double_verification": True, "reason": "x", "judges": []}
    rep["cross_exam"] = fake
    assert any("double_verification" in e for e in S.validate(rep))
    rep["cross_exam"] = {"schema": X.SCHEMA, "status": "VERIFIED", "double_verification": True, "reason": "x",
                         "judges": [{"slot": "A", "family": "openai", "answered": True}, {"slot": "B", "family": "openai", "answered": True}]}
    assert any("two different families" in e for e in S.validate(rep))
    rep["cross_exam"] = {"schema": X.SCHEMA, "status": "UNVERIFIED", "double_verification": False, "reason": "x", "judges": [], "api_key": "x"}
    assert any("secret" in e for e in S.validate(rep))


def test_render_says_plainly_when_not_double_verified():
    from smbf_render import render
    rep = valid_report()
    ja, jb, pr = X.build_slot_judges(env={"SMBF_JUDGE_A": "anthropic:m", "ANTHROPIC_API_KEY": "FAKEKEY-AAAA"})
    rep["cross_exam"] = X.cross_examine(rep, ja, jb, pr)
    md = render(rep)
    assert "## Cross-examination (two model families)" in md and "UNVERIFIED: NOT DOUBLE-VERIFIED" in md
    assert "VERIFIED**." not in md


def test_cli_report_mode_exit_codes(tmp_path, monkeypatch, capsys):
    rep = valid_report()
    rp = tmp_path / "r.json"
    rp.write_text(json.dumps(rep), encoding="utf-8")
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(answer(rep, "TRUE")), encoding="utf-8")
    b.write_text(json.dumps(answer(rep, "TRUE")), encoding="utf-8")
    out = tmp_path / "out.json"
    assert smbf.main(["cross-exam", "--report", str(rp), "--a", str(a), "--family-a", "claude", "--b", str(b), "--family-b", "gemini", "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["cross_exam"]["status"] == "VERIFIED"
    assert smbf.main(["cross-exam", "--report", str(rp), "--a", str(a), "--family-a", "claude", "--b", str(b), "--family-b", "claude"]) == 3
    assert "NOT DOUBLE-VERIFIED (SINGLE_FAMILY)" in capsys.readouterr().err
    assert smbf.main(["cross-exam", "--report", str(rp)]) == 3  # no judges configured at all: UNVERIFIED, never a silent pass


def test_doctor_lists_judges_without_keys(capsys, monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    smbf.main(["doctor"])
    out = capsys.readouterr().out
    assert '"ready": true' in out and "FAKEKEY" not in out


def test_mcp_tools_exist_and_gate_works():
    assert {"judge_pack", "cross_exam"} <= set(M.TOOLS)
    rep = valid_report()
    assert M.judge_pack(rep)["marker"]
    r = M.cross_exam(rep, answer_a=answer(rep), family_a="claude")
    assert r["double_verification"] is False and r["cross_exam"]["status"] == "UNVERIFIED"
    r = M.cross_exam(rep, answer_a=answer(rep), family_a="claude", answer_b=answer(rep, "FALSE"), family_b="grok")
    assert r["double_verification"] is True and "VERIFIED" in r["markdown"] and "HARD-SPLIT" in r["markdown"]
    assert M.cross_exam({"x": 1})["error"] == "invalid report"
