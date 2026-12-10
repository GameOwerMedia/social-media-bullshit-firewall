"""`research report-skeleton` prints a report from a run: claims with the stored evidence filled in, judgements left empty.
Filling exactly those fields gives a report that validates and renders; leaving them empty is refused by the validator."""
import copy
import json

import pytest

import smbf_render as R
import smbf_research as cr
import smbf_schema as S
import smbf_store as cs

URL1, URL2 = "https://news-a.example/tower", "https://news-b.example/opening"
TEXT1 = ("The Eiffel Tower is 330 metres tall including its antennas. " + "Visitors climb it all year round and queue for the lifts. " * 4)
TEXT2 = ("The Eiffel Tower opened to the public in 1889 for the World's Fair. " + "It was meant to stand for twenty years only. " * 5)
SPAN1 = "The Eiffel Tower is 330 metres tall including its antennas."
SPAN2 = "The Eiffel Tower opened to the public in 1889 for the World's Fair."


@pytest.fixture()
def run(tmp_path):
    st = cs.RunStore.create(tmp_path / "run", "How tall is the Eiffel Tower and when did it open?")
    st.set_plan({"subquestions": [
        {"question": "The Eiffel Tower is 330 metres tall.", "queries": ["eiffel height"], "primary_type": "operator", "needs_primary": False},
        {"question": "The Eiffel Tower opened in 1889.", "queries": ["eiffel opening"], "primary_type": "operator", "needs_primary": False}]})
    eng = cr.Engine(st, http_get=lambda u: (_ for _ in ()).throw(cr.FetchRefused("offline")))
    s1 = eng.add_text(URL1, TEXT1)["source"]
    s2 = eng.add_text(URL2, TEXT2, kind="primary")["source"]
    out = eng.add_evidence_batch([{"source": s1, "subq": "Q1", "claim": "height", "span": SPAN1},
                                  {"source": s2, "subq": "Q2", "claim": "opening", "span": SPAN2}])
    assert len(out["accepted"]) == 2, out
    return st


def test_the_skeleton_has_one_claim_per_subquestion_with_the_stored_evidence(run):
    rep = cr.report_skeleton(run, "https://social.example/post/1", clock=lambda: 1_765_000_000)
    assert [c["text"] for c in rep["claims"]] == ["The Eiffel Tower is 330 metres tall.", "The Eiffel Tower opened in 1889."]
    c1, c2 = rep["claims"]
    assert c1["evidence"][0]["url"] == URL1 and c1["evidence"][0]["source_type"] == "SECONDARY"
    assert c2["evidence"][0]["url"] == URL2 and c2["evidence"][0]["source_type"] == "PRIMARY"
    assert c1["evidence"][0]["cited"] == ["S1:e1"] and c1["evidence"][0]["quotes"] == [SPAN1]
    assert c1["evidence"][0]["origin"] != c2["evidence"][0]["origin"]
    for c in rep["claims"]:                                    # every judgement is left empty for the agent
        assert c["verdict"] == "" and c["confidence"] == "" and c["rationale"] == "" and c["evidence"][0]["stance"] == ""
    assert rep["subject"]["url"] == "https://social.example/post/1"


def test_an_unfilled_skeleton_is_refused_and_a_filled_one_is_valid_and_renders(run):
    rep = cr.report_skeleton(run)
    errs = S.validate(rep)
    assert any("FACT claim needs one of TRUE, MOSTLY_TRUE" in e for e in errs)
    assert any("confidence must be one of HIGH, MEDIUM, LOW" in e for e in errs)
    assert any("stance must be one of SUPPORTS" in e for e in errs)
    assert not any("url" in e for e in errs), "the URLs come from the store, so no evidence item is missing one"
    filled = copy.deepcopy(rep)
    for c, v, conf in zip(filled["claims"], ("TRUE", "TRUE"), ("MEDIUM", "HIGH")):
        c["verdict"], c["confidence"] = v, conf
        c["evidence"][0]["stance"] = "SUPPORTS"
    filled["claims"][0]["rationale"] = "The Eiffel Tower is 330 metres tall. [S1:e1]"
    filled["claims"][1]["rationale"] = "The Eiffel Tower opened to the public in 1889. [S2:e2]"
    assert S.validate(filled) == []                            # the PRIMARY source carries the HIGH confidence
    assert "BULLSHIT LEVEL" in R.render(filled)


def test_high_confidence_without_a_primary_source_is_still_refused(run):
    rep = cr.report_skeleton(run)
    c = rep["claims"][0]
    c["verdict"], c["confidence"], c["evidence"][0]["stance"] = "TRUE", "HIGH", "SUPPORTS"
    assert any("HIGH confidence needs a PRIMARY source or two independent origins" in e for e in S.validate(rep))


def test_a_run_without_a_plan_still_gives_one_claim(tmp_path):
    st = cs.RunStore.create(tmp_path / "run", "Is it true?")
    rep = cr.report_skeleton(st)
    assert len(rep["claims"]) == 1 and rep["claims"][0]["text"] == "Is it true?" and rep["subject"]["text_excerpt"] == "Is it true?"


def test_the_command_prints_json_and_the_hint_goes_to_stderr(run, capsys):
    assert cr.main(["report-skeleton", "--run", str(run.root)]) == 0
    cap = capsys.readouterr()
    d = json.loads(cap.out)
    assert d["schema_version"] == "smbf.report/1" and len(d["claims"]) == 2
    assert "TRUE, MOSTLY_TRUE, MIXED, MISLEADING, MOSTLY_FALSE, FALSE, UNVERIFIABLE or UNREACHABLE" in cap.err
