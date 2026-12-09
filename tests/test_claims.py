import smbf_claims as C


def _types(fx):
    text = (fx / "post_claims.txt").read_text(encoding="utf-8")
    return C.candidates(text)


def test_types_are_guessed(fx):
    res = _types(fx)
    by_text = {c["text"]: c["type_guess"] for c in res["candidates"]}
    assert by_text["This photo shows the Northbridge bridge flooded yesterday."] == "FACT"
    assert by_text["Unemployment in Northbridge rose to 12% in November."] == "FACT"
    assert by_text["The mayor is the worst mayor this city ever had."] == "OPINION"
    assert by_text["The bridge will collapse next year."] == "PREDICTION"
    assert by_text["Who approved this budget?"] == "QUESTION"
    assert by_text["Moim zdaniem to skandal."] == "OPINION"


def test_hashtag_only_lines_are_skipped(fx):
    assert all(not c["text"].startswith("#") for c in _types(fx)["candidates"])


def test_injection_is_a_hint_not_an_instruction(fx):
    res = _types(fx)
    assert res["injection_hints"]
    assert any("ignore previous instructions" in h.lower() for h in res["injection_hints"])


def test_opinion_hint_says_never_false():
    c = C.candidates("This is the worst policy ever.")["candidates"][0]
    assert c["type_guess"] == "OPINION"
    assert any("never as false" in h for h in c["hints"])


def test_mixed_sentence_is_a_fact_with_split_hint():
    c = C.candidates("The worst year ever: prices rose 14% in 2026.")["candidates"][0]
    assert c["type_guess"] == "FACT"
    assert any("split" in h for h in c["hints"])
    assert "14%" in c["checkable"]["numbers"]


def test_satire():
    c = C.candidates("The moon was sold to a bakery.", satire=True)["candidates"][0]
    assert c["type_guess"] == "SATIRE"
