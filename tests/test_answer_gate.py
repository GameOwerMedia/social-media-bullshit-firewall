"""Tests for smbf_answer and smbf gate CLI (verdicts, claim ids, answer_gate)."""
import json

import pytest

import smbf
import smbf_answer as AN
import smbf_gate as GT
import smbf_schema as S
import smbf_store as SB
from helpers import valid_report


def _make_run(tmp_path):
    store = SB.RunStore.create(tmp_path / "run", "Was the bridge photo from 2019?")
    text = "The Northbridge city archive published the bridge flood photo in 2019."
    sid = store.add_source({"url": "https://archive.example.net/photos/2019/flood-0042", "origin": "engine-fetch",
                            "published": "2019-06-01", "fetched_at": "2026-12-09T10:00:00Z"}, text.encode("utf-8"), text)
    meta = store.source_meta(sid)
    store.put_evidence({"source": sid, "claim": "photo from 2019", "span": text, "text_sha256": meta["sha256_text"]})
    store.set_clusters([{"id": "K1", "members": [sid], "primary": True}])
    return store


def _gateable_report(cid="C1", rationale="The Northbridge city archive published the photo in 2019 [S1:e1]."):
    rep = valid_report()
    rep["claims"] = [rep["claims"][0]]
    rep["claims"][0]["id"] = cid
    rep["claims"][0]["researched"] = True
    rep["claims"][0]["rationale"] = rationale
    return rep


def test_judge_verdicts_never_defaults_missing_sentences_to_supported():
    v, info = AN.judge_verdicts({"s1": "SUPPORTED"}, "claude", {"s2": "NOT"}, "gemini")
    assert v == {}
    assert info["mode"] == "cross-examination"

    v, info = AN.judge_verdicts({"s1": "SUPPORTED", "s2": "NOT"}, "claude", {"s1": "SUPPORTED"}, "gemini")
    assert v == {"s1": {"g9": ["SUPPORTED", "SUPPORTED"]}}
    assert "s2" not in v

    v, info = AN.judge_verdicts({"s1": "SUPPORTED"}, "claude", {"s2": "NOT"}, "claude-opus")
    assert info["mode"] == "single-family"
    assert v == {"s1": {"g8": "SUPPORTED"}}
    assert "s2" not in v


def test_gate_report_rejects_whitespace_claim_ids(tmp_path):
    store = _make_run(tmp_path)
    for bad_id in ("C1\n", "C1 ", "C 1", "C1\r\n"):
        rep = _gateable_report(cid=bad_id, rationale="Unsupported claim with 999 bridges.")
        with pytest.raises(GT.GateError, match="single token"):
            AN.gate_report(rep, store, strict=True)


def test_gate_report_raises_when_section_id_missing(tmp_path, monkeypatch):
    store = _make_run(tmp_path)
    rep = _gateable_report(cid="C1")
    real_run_gate = GT.run_gate

    def corrupted_gate(*args, **kwargs):
        out = real_run_gate(*args, **kwargs)
        import re
        # the section heading is "## <token> <ordinal>": a changed ordinal means a section was lost or moved
        out["gated_report"] = re.sub(r"^(## [a-z]{12}) a$", r"\1 zz", out["gated_report"], count=1, flags=re.M)
        return out

    monkeypatch.setattr(GT, "run_gate", corrupted_gate)
    with pytest.raises(GT.GateError, match="lost a claim section"):
        AN.gate_report(rep, store)


def test_gate_report_refuses_two_claims_with_one_id(tmp_path):
    store = _make_run(tmp_path)
    rep = _gateable_report(cid="C1")
    rep["claims"].append(dict(rep["claims"][0]))
    with pytest.raises(GT.GateError, match="share one id"):
        AN.gate_report(rep, store)


def test_cli_gate_verdicts_file_validates_and_never_claims_crossexam(tmp_path, capsys):
    store = _make_run(tmp_path)
    rep = _gateable_report()
    rp = tmp_path / "report.json"
    rp.write_text(json.dumps(rep), encoding="utf-8")

    vf = tmp_path / "verdicts.json"
    vf.write_text(json.dumps({"s2": {"g9": ["SUPPORTED", "SUPPORTED"]}}), encoding="utf-8")
    out_file = tmp_path / "gated.json"
    code = smbf.main(["gate", "--run", str(store.root), "--report-json", str(rp), "--verdicts", str(vf), "--out", str(out_file)])
    assert code == 0, capsys.readouterr().err
    gated = json.loads(out_file.read_text(encoding="utf-8"))
    assert S.validate(gated) == []
    assert gated["answer_gate"]["judges"]["mode"] == "single-judge"
    assert gated["answer_gate"]["judges"]["judges"] == 1
    assert "not checked" in gated["answer_gate"]["judges"]["note"]

    empty_vf = tmp_path / "empty.json"
    empty_vf.write_text("{}", encoding="utf-8")
    out_empty = tmp_path / "gated_empty.json"
    code = smbf.main(["gate", "--run", str(store.root), "--report-json", str(rp), "--verdicts", str(empty_vf), "--out", str(out_empty)])
    assert code == 0, capsys.readouterr().err
    gated_empty = json.loads(out_empty.read_text(encoding="utf-8"))
    assert S.validate(gated_empty) == []
    assert gated_empty["answer_gate"]["judges"]["mode"] == "none"
    assert gated_empty["answer_gate"]["judges"]["judges"] == 0
    assert gated_empty["answer_gate"]["header"]["entailment"] == "entailment not checked"

    note = tmp_path / "note.md"
    note.write_text("The Northbridge city archive published the photo in 2019 [S1:e1].\n", encoding="utf-8")
    capsys.readouterr()
    code = smbf.main(["gate", "--run", str(store.root), "--report", str(note), "--verdicts", str(vf)])
    assert code == 0
    md_out = json.loads(capsys.readouterr().out)
    assert md_out["header"]["judges"]["mode"] == "single-judge"
    assert md_out["header"]["judges"]["judges"] == 1

    bad_vf = tmp_path / "bad.json"
    bad_vf.write_text("[]", encoding="utf-8")
    assert smbf.main(["gate", "--run", str(store.root), "--report-json", str(rp), "--verdicts", str(bad_vf)]) == 2


def test_partial_or_unmatched_judge_coverage_is_reported_in_header(tmp_path):
    store = _make_run(tmp_path)
    rationale = ("The Northbridge city archive published the photo in 2019 [S1:e1]. "
                 "The bridge flood photo from 2019 was published by the Northbridge archive [S1:e1].")
    rep = _gateable_report(rationale=rationale)

    v, info = AN.judge_verdicts({"s2": "SUPPORTED", "s3": "SUPPORTED"}, "claude", {"s2": "SUPPORTED"}, "gemini")
    gated, out = AN.gate_report(rep, store, verdicts=v, judges=info)
    assert S.validate(gated) == []
    ent = gated["answer_gate"]["header"]["entailment"]
    assert "partially checked" in ent and "1 of 2" in ent and "1 not checked" in ent
    by_id = {s["id"]: s for s in out["sentences"]}
    assert by_id["s2"]["entailment"] == "G9 SUPPORTED/SUPPORTED"
    assert by_id["s3"]["entailment"] == "not checked"

    gated_none, _ = AN.gate_report(rep, store, verdicts={"s99": {"g8": "SUPPORTED"}}, judges=info)
    assert gated_none["answer_gate"]["header"]["entailment"] == "entailment not checked"

    v_all, info_all = AN.judge_verdicts({"s2": "SUPPORTED", "s3": "SUPPORTED"}, "claude",
                                        {"s2": "SUPPORTED", "s3": "SUPPORTED"}, "gemini")
    gated_all, _ = AN.gate_report(rep, store, verdicts=v_all, judges=info_all)
    assert gated_all["answer_gate"]["header"]["entailment"] == "checked by the supplied judges (G8/G9)"
