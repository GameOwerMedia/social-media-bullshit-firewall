import json

import smbf_verify as V


def _sources(fx):
    spec = json.loads((fx / "verify" / "claim.json").read_text(encoding="utf-8"))
    srcs = []
    for s in spec["sources"]:
        s = dict(s)
        s["text"] = (fx / "verify" / s["text_file"]).read_text(encoding="utf-8")
        srcs.append(s)
    return spec["claim"], srcs


def test_canonical_url():
    assert V.canonical_url("http://www.Example.com/a/?utm_source=x&id=3#top") == "https://example.com/a?id=3"
    assert V.canonical_url("https://m.example.com/story/amp/") == "https://example.com/story"


def test_numbers_are_unit_normalised():
    assert V.numbers("14T") == V.numbers("14 trillion") == {("n", 14e12)}
    assert ("%", 12.0) in V.numbers("rose to 12% in November")
    assert ("n", 1500.0) in V.numbers("1,500 people")


def test_syndicated_copies_are_one_origin(fx):
    claim, srcs = _sources(fx)
    res = V.check(claim, srcs)
    assert res["sources"] == 3
    assert res["independent_origins"] == 2
    assert res["supporting_origins"] == 2


def test_missing_number_goes_to_read_queue():
    res = V.support("Unemployment rose to 15% in November.", "Unemployment rose to 12% in November.")
    assert res["status"] == "READ" and res["numbers_missing"] == ["15%"]


def test_contradiction_cue():
    res = V.support("The bridge collapsed on Monday.", "Officials denied the bridge collapsed on Monday.")
    assert res["status"] == "READ" and "denied" in res["contradiction_cues"]


def test_quote_matches():
    text = "The mayor said: \u201cWe will close every school that fails the audit.\u201d Then he left."
    assert V.quote_match("We will close every school that fails the audit.", text)["match"] == "EXACT"
    assert V.quote_match("we will CLOSE every school that fails the audit", text)["match"] == "NORMALISED"
    assert V.quote_match("We will close every school which fails the audit", text)["match"] == "NEAR"
    assert V.quote_match("We will close every school ... the audit", text)["match"] == "PARTIAL"
    assert V.quote_match("We will open new parks", text)["match"] == "NONE"
