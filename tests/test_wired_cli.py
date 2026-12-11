"""The four new commands (research, gate, handle, read) as the user and the host agent call them: through smbf.main,
offline. The engines have their own suites (tests/research, tests/reach); these tests cover the wiring."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

import smbf
import smbf_net
import smbf_schema as S

sys.path.insert(0, str(Path(__file__).resolve().parent / "research"))
from fixture_run import Fixture  # noqa: E402


def run(capsys, *argv):
    code = smbf.main([str(a) for a in argv])
    out = capsys.readouterr()
    return code, out.out, out.err


def jrun(capsys, *argv):
    code, out, err = run(capsys, *argv)
    return code, (json.loads(out) if out.strip().startswith(("{", "[")) else out), err


@pytest.fixture
def fixture_run(tmp_path):
    f = Fixture(root=tmp_path / "run")
    yield f
    f.close()


SUPPORTED = "The Harbor Bridge in Marlowe Bay opened on 12 March 2024. [@p01:open] [@p02:open]"
SWAPPED = "The Harbor Bridge in Marlowe Bay opened on 19 March 2024. [@p01:open] [@p02:open]"


def make_report(f, rationales):
    rep = S.template(url="https://social.example/post/1", text="The bridge opened in March 2024.", platform=None)
    rep["fetch"] = {"stealth": False, "backend": "http (urllib, one plain GET, no cookies)"}
    for i, (verdict, text) in enumerate(rationales, 1):
        rep["claims"].append({"id": f"c{i}", "text": f"claim {i}", "claim_type": "FACT", "centrality": 1, "researched": True,
                              "verdict": verdict, "confidence": "MEDIUM", "rationale": f.cite(text),
                              "evidence": [{"url": "https://news-a.example/story", "source_type": "PRIMARY", "stance": "SUPPORTS"}]})
    assert S.validate(rep) == []
    return rep


# --- research -------------------------------------------------------------------------------------------------------

def test_research_runs_offline_from_agent_supplied_results(capsys, tmp_path):
    runf = tmp_path / "r1"
    page = tmp_path / "page.txt"
    page.write_text("The Harbor Bridge in Marlowe Bay opened to traffic on 12 March 2024 after three years of construction. "
                    "It carries four lanes of traffic and a footpath along the harbour wall for walkers.", encoding="utf-8")
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"subquestions": [{"question": "When did the bridge open?", "queries": ["bridge opening"]}]}), encoding="utf-8")
    results = tmp_path / "results.json"
    results.write_text(json.dumps([{"url": "https://news-a.example/story", "title": "Bridge opens", "snippet": "opened"}]), encoding="utf-8")
    ev = tmp_path / "ev.json"
    ev.write_text(json.dumps([{"source": "S1", "subq": "Q1", "claim": "opening date",
                               "span": "The Harbor Bridge in Marlowe Bay opened to traffic on 12 March 2024"}]), encoding="utf-8")
    assert run(capsys, "research", "init", "--run", runf, "--question", "When did the Harbor Bridge open?")[0] == 0
    assert run(capsys, "research", "plan", "--run", runf, "--plan", plan)[0] == 0
    assert run(capsys, "research", "results", "--run", runf, "--query", "bridge opening", "--subq", "Q1", "--results", results)[0] == 0
    assert run(capsys, "research", "add-text", "--run", runf, "--url", "https://news-a.example/story", "--text-file", page)[0] == 0
    code, out, _ = jrun(capsys, "research", "evidence", "--run", runf, "--items", ev)
    assert code == 0 and out["accepted"]
    code, out, _ = jrun(capsys, "research", "read", "--run", runf, "--source", "S1")
    assert "<<<DATA" in out["block"] and "12 March 2024" in out["block"]
    code, out, _ = jrun(capsys, "research", "gaps", "--run", runf)
    assert code == 0 and out["subquestions"][0]["clusters"] == 1


def test_a_research_fetch_the_guard_refuses_makes_no_connection(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(smbf_net, "CONNECTOR", lambda *a, **k: pytest.fail("a connection was opened"))
    runf = tmp_path / "r2"
    assert run(capsys, "research", "init", "--run", runf, "--question", "q")[0] == 0
    for url in ("http://127.0.0.1/admin", "http://10.0.0.5/x", "http://example.com:8080/x", "file:///etc/hosts", "http://169.254.169.254/"):
        code, out, _ = jrun(capsys, "research", "fetch", "--run", runf, "--url", url)
        assert code == (2 if url.startswith("file:") else 1) and "refused" in json.dumps(out), url      # another scheme is bad input (2), a policy refusal is 1


def test_research_errors_are_one_clean_line(capsys, tmp_path):
    code, out, err = run(capsys, "research", "status", "--run", tmp_path / "nowhere")
    assert code == 2 and err.startswith("error:") and "Traceback" not in err


# --- gate -----------------------------------------------------------------------------------------------------------

def test_gate_marks_a_failing_sentence_and_strict_removes_it(capsys, fixture_run, tmp_path):
    note = tmp_path / "note.md"
    note.write_text(fixture_run.cite(SUPPORTED) + " " + fixture_run.cite(SWAPPED) + "\n", encoding="utf-8")
    code, out, err = jrun(capsys, "gate", "--run", fixture_run.store.root, "--report", note)
    assert code == 0 and out["header"]["labels"]["UNSUPPORTED"] == 1 and "[UNSUPPORTED" in out["gated_report"]
    assert "19 March" in out["gated_report"] and "entailment not checked" in out["header"]["entailment"] and "answer gate:" in err
    code, out, _ = jrun(capsys, "gate", "--run", fixture_run.store.root, "--report", note, "--strict")
    assert code == 0 and "19 March" not in out["gated_report"] and out["header"]["removed"] == 1
    code, out, _ = jrun(capsys, "gate", "--run", fixture_run.store.root, "--report", note, "--fail-on-unsupported")
    assert code == 1


def test_gate_on_a_report_json_gates_the_rationales_and_adds_the_block(capsys, fixture_run, tmp_path):
    rep = make_report(fixture_run, [("TRUE", SUPPORTED + " " + SWAPPED), ("MOSTLY_FALSE", SWAPPED)])
    src, dst = tmp_path / "report.json", tmp_path / "gated.json"
    src.write_text(json.dumps(rep), encoding="utf-8")
    code, out, _ = run(capsys, "gate", "--run", fixture_run.store.root, "--report-json", src, "--out", dst)
    assert code == 0
    new = json.loads(dst.read_text(encoding="utf-8"))
    assert S.validate(new) == []
    ag = new["answer_gate"]
    assert ag["header"]["labels"]["UNSUPPORTED"] == 2 and ag["header"]["labels"]["SUPPORTED-BY-SPAN"] == 1 and ag["mode"] == "mark"
    assert ag["unbacked_verdicts"] == ["c2"] and ag["judges"]["mode"] == "none" and ag["header"]["entailment"] == "entailment not checked"
    c1, c2 = new["claims"]
    assert "[UNSUPPORTED" in c1["rationale"] and "12 March 2024" in c1["rationale"] and "[UNSUPPORTED" in c2["rationale"]
    assert (c1["verdict"], c2["verdict"]) == ("TRUE", "MOSTLY_FALSE"), "the gate never changes a verdict"
    assert {s["id"] for s in ag["sources"]} <= {"S1", "S2"} and ag["sources"]
    md = smbf.R.render(new)
    assert "## Answer gate" in md and "Unsupported: 2 (marked in place)" in md and "c2" in md
    assert "[UNSUPPORTED" not in md or "\\[UNSUPPORTED" in md          # the marked text is rendered inert
    assert "Answer gate" in smbf.R.render(new, lang="pl") or "Bramka odpowiedzi" in smbf.R.render(new, lang="pl")


def test_gate_strict_on_a_report_removes_the_sentence_and_says_so_when_nothing_is_left(capsys, fixture_run, tmp_path):
    rep = make_report(fixture_run, [("TRUE", SUPPORTED + " " + SWAPPED), ("MOSTLY_FALSE", SWAPPED)])
    src, dst = tmp_path / "report.json", tmp_path / "gated.json"
    src.write_text(json.dumps(rep), encoding="utf-8")
    assert run(capsys, "gate", "--run", fixture_run.store.root, "--report-json", src, "--out", dst, "--strict")[0] == 0
    new = json.loads(dst.read_text(encoding="utf-8"))
    assert "19 March" not in json.dumps(new["claims"]) and "no sentence of this rationale survived" in new["claims"][1]["rationale"]
    assert new["answer_gate"]["mode"] == "remove" and new["answer_gate"]["header"]["removed"] == 2


def test_gate_refuses_a_report_with_nothing_to_gate_and_a_bad_run(capsys, fixture_run, tmp_path):
    rep = S.template(url="https://social.example/p", text="x")
    src = tmp_path / "r.json"
    src.write_text(json.dumps(rep), encoding="utf-8")
    code, _, err = run(capsys, "gate", "--run", fixture_run.store.root, "--report-json", src)
    assert code == 2 and "nothing to gate" in err
    code, _, err = run(capsys, "gate", "--run", tmp_path / "nowhere", "--report-json", src)
    assert code == 2 and err.startswith("error:")


def test_judges_of_two_families_make_a_pair_one_family_counts_as_one(capsys, fixture_run, tmp_path):
    rep = make_report(fixture_run, [("TRUE", SUPPORTED)])
    src = tmp_path / "report.json"
    src.write_text(json.dumps(rep), encoding="utf-8")
    code, pack, _ = jrun(capsys, "gate", "--run", fixture_run.store.root, "--report-json", src, "--judge-pack")
    assert code == 0 and pack["items"] and "untrusted" in pack["instructions"]
    sid = pack["items"][0]["id"]
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps({sid: "SUPPORTED"}), encoding="utf-8")
    b.write_text(json.dumps({sid: "NOT"}), encoding="utf-8")

    def gated(*extra):
        dst = tmp_path / "g.json"
        assert run(capsys, "gate", "--run", fixture_run.store.root, "--report-json", src, "--out", dst, *extra)[0] == 0
        return json.loads(dst.read_text(encoding="utf-8"))["answer_gate"]
    ag = gated("--judge-a", a, "--family-a", "anthropic", "--judge-b", b, "--family-b", "openai")
    assert ag["judges"]["mode"] == "cross-examination" and ag["header"]["labels"]["CONTESTED"] == 1
    ag = gated("--judge-a", a, "--family-a", "anthropic", "--judge-b", b, "--family-b", "anthropic")
    assert ag["judges"]["mode"] == "single-family" and ag["header"]["labels"]["UNSUPPORTED"] == 0 and "not a cross-examination" in ag["judges"]["note"]
    ag = gated("--judge-a", b, "--family-a", "anthropic")
    assert ag["judges"]["mode"] == "single-judge" and ag["header"]["labels"]["UNSUPPORTED"] == 1
    assert gated()["judges"]["mode"] == "none"


def test_the_schema_refuses_a_block_that_pretends_to_be_a_cross_examination():
    rep = S.template(url="https://social.example/p", text="x")
    rep["answer_gate"] = {"schema": "smbf.answer_gate/1", "mode": "mark", "claims": [], "unbacked_verdicts": [],
                          "header": {"labels": {k: 0 for k in S.ANSWER_GATE_LABELS}, "entailment": "checked"},
                          "judges": {"mode": "cross-examination", "judges": 2, "families": ["openai", "openai"]}}
    assert any("two different model families" in e for e in S.validate(rep))
    rep["answer_gate"]["judges"] = {"mode": "none"}
    rep["answer_gate"]["header"]["entailment"] = ""
    assert any("entailment" in e for e in S.validate(rep))


# --- handle and read ------------------------------------------------------------------------------------------------

def test_handle_runs_only_with_the_acknowledgement_and_one_name(capsys):
    base = ["handle", "check", "--site", "github", "--purpose", "verify the account named in post 123"]
    code, _, err = run(capsys, *base, "--name", "fixtureowl")
    assert code == 2 and "refused" in err
    code, _, err = run(capsys, *base, "--name", "fixtureowl,otherowl", "--acknowledge-opt-in")
    assert code == 2 and "refused" in err
    code, _, err = run(capsys, "handle", "check", "--name", "fixtureowl", "--site", "github", "--acknowledge-opt-in",
                       "--purpose", "find out who is behind this person and where they live")
    assert code == 2 and "refused" in err


def test_handle_has_no_batch_proxy_or_schedule_option(capsys):
    for flag in ("--names", "--file", "--proxy", "--tor", "--schedule", "--all-sites", "--user-agent"):
        code, _, _ = run(capsys, "handle", "check", "--name", "x", "--site", "github", flag, "y")
        assert code == 2, flag


def test_handle_lists_the_pinned_rules_offline(capsys):
    code, out, _ = jrun(capsys, "handle", "sites")
    kinds = [r["availability"] for r in out["sites"]]
    assert code == 0 and kinds.count("checkable") == 17 and kinds.count("cannot_check_without_login") == 14


def test_read_goes_through_the_guard_and_reports_a_refusal(capsys, monkeypatch):
    monkeypatch.setattr(smbf_net, "CONNECTOR", lambda *a, **k: pytest.fail("a connection was opened"))
    code, out, _ = jrun(capsys, "read", "web", "http://127.0.0.1/secret")
    assert code == 1 and out["status"] in ("REFUSED_BY_GUARD", "BAD_INPUT") and out["completeness_verified"] is False
    code, out, _ = jrun(capsys, "read", "sources")
    assert code == 0 and out["readers"]["archive"]["state"] == "unverified_live" and out["readers"]["reddit"]["state"] == "not_available_without_login"


def test_the_third_party_reader_needs_its_own_flag_on_the_command_line(capsys):
    code, _, err = run(capsys, "read", "web", "https://example.com/", "--via", "jina")
    assert code == 2 and "--allow-third-party" in err


def test_doctor_reports_the_new_parts(capsys):
    code, out, _ = jrun(capsys, "doctor")
    assert code == 0 and out["research"]["default_search"] and out["research"]["self_hosted_search"]["configured"] is False
    assert out["handle_check"]["ok"] is True and out["handle_check"]["counts"]["checkable"] == 17
    assert out["readers"]["web"] == "ready" and out["readers"]["archive"] == "unverified_live"
