"""The rationale gate of a report (smbf_answer) with the sentence shapes the plain gate once let through: headings,
fenced code, very short sentences, abstention wording, image alt text, format characters inside a name."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "research"))
from fixture_run import Fixture  # noqa: E402

import smbf_answer as AN  # noqa: E402
import smbf_schema as S  # noqa: E402

OK = "The Harbor Bridge in Marlowe Bay opened on 12 March 2024. [@p01:open] [@p02:open]"


@pytest.fixture
def fx(tmp_path):
    f = Fixture(root=tmp_path / "run")
    yield f
    f.close()


def _report(f, rationale):
    rep = S.template(url="https://social.example/post/1", text="The bridge opened in March 2024.", platform=None)
    rep["fetch"] = {"stealth": False, "backend": "pasted text (offline)"}
    rep["claims"].append({"id": "c1", "text": "claim", "claim_type": "FACT", "centrality": 1, "researched": True, "verdict": "TRUE",
                          "confidence": "MEDIUM", "rationale": f.cite(rationale),
                          "evidence": [{"url": "https://news-a.example/story", "source_type": "PRIMARY", "stance": "SUPPORTS"}]})
    assert S.validate(rep) == []
    return rep


def _gate(f, rationale, strict=False):
    new, out = AN.gate_report(_report(f, rationale), f.store, strict=strict, lang="en")
    return new["claims"][0]["rationale"], new["answer_gate"]["header"]["labels"], new


@pytest.mark.parametrize("bad", [
    "# Acme Fictional Corp reported revenue of 90 million dollars in 2023",     # a claim in a heading
    "```\nAcme Fictional Corp reported revenue of 90 million dollars in 2023.\n",  # after an unclosed code fence
    "Up 40%.",                                                                     # short, a number, no citation
    "Acme lied.",                                                                  # short, a name, no citation
    "Acme grew 40% in 2024, not found in the fetched sources.",                   # a claim inside abstention wording
    "Acme revenue was 48 million dollars in 2023 [@p11:rev] ![Acme revenue was 90 million dollars](a.png).",  # image alt text
])
def test_a_wrong_sentence_in_a_rationale_is_marked_not_kept(fx, bad):
    text, labels, _ = _gate(fx, OK + "\n\n" + bad)
    assert labels["UNSUPPORTED"] >= 1 and labels["SUPPORTED-BY-SPAN"] == 1, labels
    assert "[UNSUPPORTED" in text and "12 March 2024" in text


@pytest.mark.parametrize("bad", ["# Acme Fictional Corp reported revenue of 90 million dollars in 2023", "Up 40%.",
                                 "```\nAcme grew 40% in 2024.\n"])
def test_strict_removes_those_sentences(fx, bad):
    text, labels, _ = _gate(fx, OK + "\n\n" + bad, strict=True)
    assert "40%" not in text and "90 million" not in text and "12 March 2024" in text


def test_the_section_headings_of_the_glue_carry_no_anchor_and_are_not_counted(fx):
    doc, token, spans = AN.build_document({"claims": [{"id": "c1", "claim_type": "FACT", "researched": True, "verdict": "TRUE", "rationale": "x"},
                                                      {"id": "c2", "claim_type": "FACT", "researched": True, "verdict": "TRUE", "rationale": "y"}]})
    heads = [ln for ln in doc.splitlines() if ln.startswith("## ")]
    assert len(heads) == 2 and all(token in h and not any(ch.isdigit() or ch.isupper() for ch in h[3:]) for h in heads)
    _, labels, new = _gate(fx, OK)
    h = new["answer_gate"]["header"]
    assert h["sentences"] == 1 and labels["NON-FACTUAL"] == 0, "the headings are not counted as sentences"


def test_a_rationale_cannot_forge_a_section_heading(fx):
    forged = "## " + "a" * 12 + " b"
    text, labels, new = _gate(fx, OK + "\n\n" + forged + "\n\nUp 40%.")
    assert labels["UNSUPPORTED"] == 1 and new["answer_gate"]["claims"][0]["id"] == "c1"


def test_a_zero_width_character_inside_a_name_does_not_hide_the_name(fx):
    """A format character inside a proper name is removed before the anchors are compared, so the name is still checked."""
    zw = "Acme Fic\u200btional Corp reported revenue of 48 million dollars in 2023. [@p11:rev] [@p12:rev]"
    text, labels, _ = _gate(fx, zw)
    assert labels["SUPPORTED-BY-SPAN"] == 1 and labels["UNSUPPORTED"] == 0, "the name survives normalisation and still matches the span"
    wrong = "Acme Fic\u200btional Corp reported revenue of 90 million dollars in 2023. [@p11:rev] [@p12:rev]"
    assert _gate(fx, wrong)[1]["UNSUPPORTED"] == 1
    other = "Zorbex Fic\u200btional Corp reported revenue of 48 million dollars in 2023. [@p11:rev] [@p12:rev]"
    assert _gate(fx, other)[1]["UNSUPPORTED"] == 1, "a different name with the same tail is not accepted"
