import smbf_schema as S
from helpers import valid_report


def test_fixture_is_valid():
    assert S.validate(valid_report()) == []


def test_opinion_is_never_false():
    r = valid_report()
    r["claims"][2]["verdict"] = "FALSE"
    errs = S.validate(r)
    assert any("labelled, not judged" in e for e in errs)


def test_fact_needs_a_fact_verdict():
    r = valid_report()
    r["claims"][0]["verdict"] = "NOT_A_CLAIM"
    assert any("FACT claim needs" in e for e in S.validate(r))


def test_decisive_verdict_needs_evidence():
    r = valid_report()
    r["claims"][1]["evidence"] = []
    assert any("needs at least one evidence link" in e for e in S.validate(r))


def test_high_confidence_needs_primary_or_two_origins():
    r = valid_report()
    r["claims"][0]["evidence"][0]["source_type"] = "SECONDARY"
    assert any("HIGH confidence" in e for e in S.validate(r))
    r["claims"][0]["evidence"].append({"url": "https://other.example.org/a", "source_type": "SECONDARY", "stance": "REFUTES"})
    assert S.validate(r) == []


def test_ai_signal_is_evidence_not_verdict():
    r = valid_report()
    r["ai_signals"][0]["verdict"] = "AI_GENERATED"
    assert any("never a verdict" in e for e in S.validate(r))
    r = valid_report()
    del r["ai_signals"][0]["confidence"]
    assert any("needs a confidence" in e for e in S.validate(r))
    r = valid_report()
    r["ai_signals"][0]["confidence"] = 1.5
    assert S.validate(r)


def test_poster_ip_field_is_rejected_anywhere():
    r = valid_report()
    r["domains"][0]["poster_ip"] = "198.51.100.1"
    assert any("poster's IP" in e for e in S.validate(r))


def test_handle_lookup_must_be_opt_in_and_public():
    r = valid_report()
    r["handles"] = [{"handle": "fictional_handle", "opt_in": True}]
    assert any("opt_in: true and public: true" in e for e in S.validate(r))
    r["handles"][0]["public"] = True
    assert S.validate(r) == []


def test_unknown_codes_and_duplicates():
    r = valid_report()
    r["claims"][0]["manipulation"] = ["MADE_UP"]
    r["claims"][1]["id"] = "C1"
    errs = S.validate(r)
    assert any("unknown manipulation code" in e for e in errs)
    assert any("duplicate id" in e for e in errs)


def test_template_with_url_is_valid():
    assert S.validate(S.template(url="https://x.com/fictional_account/status/1")) == []
    assert S.validate(S.template()) != []


def test_independent_origins():
    ev = [{"url": "https://www.a.example.com/1"}, {"url": "https://a.example.com/2"}, {"url": "https://b.example.org/", "origin": "wire"}]
    assert S.independent_origins(ev) == {"a.example.com", "wire"}


def test_ai_signal_needs_a_modality_so_text_and_media_stay_separate():
    r = valid_report()
    del r["ai_signals"][0]["modality"]
    assert any("modality" in e for e in S.validate(r))
    r = valid_report()
    r["ai_signals"][0]["modality"] = "audio-ish"
    assert any("modality must be one of" in e for e in S.validate(r))


def test_fetch_must_say_stealth_on_or_off():
    r = valid_report()
    r["fetch"] = {"backend": "http"}
    assert any("stealth" in e for e in S.validate(r))
    r["fetch"] = {"stealth": True, "backend": "scrapling StealthyFetcher"}
    assert S.validate(r) == []
    r["fetch"] = {"stealth": "yes", "backend": "x"}
    assert S.validate(r)


def test_media_entries_need_a_file_name():
    r = valid_report()
    r["media"] = [{"kind": "image"}]
    assert any("media must be a list" in e for e in S.validate(r))


def _valid_answer_gate():
    return {
        "schema": S.ANSWER_GATE_SCHEMA,
        "mode": "mark",
        "header": {
            "sentences": 1,
            "factual": 1,
            "labels": {k: (1 if k == "SUPPORTED-BY-SPAN" else 0) for k in S.ANSWER_GATE_LABELS},
            "first_failing_gate": {"G2": 0},
            "entailment": "entailment not checked",
            "notice": "notice",
        },
        "judges": {"judges": 0, "mode": "none", "note": "entailment not checked"},
        "claims": [],
        "unbacked_verdicts": [],
    }


def test_answer_gate_requires_sentences_factual_and_first_failing_gate_dict():
    import pytest
    import smbf_render as R

    r = valid_report()
    r["answer_gate"] = _valid_answer_gate()
    assert S.validate(r) == []
    assert "Answer gate" in R.render(r)

    for bad_hdr in (
        {"sentences": None},
        {"factual": -1},
        {"sentences": True},
        {"first_failing_gate": ["G2"]},
        {"first_failing_gate": {"G2": -1}},
        {"first_failing_gate": {"G2": "1"}},
    ):
        r2 = valid_report()
        r2["answer_gate"] = _valid_answer_gate()
        r2["answer_gate"]["header"].update(bad_hdr)
        assert S.validate(r2)
        with pytest.raises(ValueError):
            R.render(r2)

    r3 = valid_report()
    r3["answer_gate"] = _valid_answer_gate()
    del r3["answer_gate"]["header"]["sentences"]
    assert any("sentences" in e for e in S.validate(r3))
    with pytest.raises(ValueError):
        R.render(r3)
