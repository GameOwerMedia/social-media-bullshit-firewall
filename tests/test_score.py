import smbf_score as L
from helpers import valid_report


def _pts(lv):
    return {p["key"]: p["points"] for p in lv["parts"]}


def _ai(modality, *confs):
    return [{"signal": f"{modality} signal {i}", "modality": modality, "confidence": c, "evidence": ["e"], "tool": "t"}
            for i, c in enumerate(confs)]


def test_scale_is_0_to_999():
    assert L.LEVEL_MAX == 999
    assert sum(L.WEIGHTS.values()) == 1000
    assert L.WEIGHTS == {"claims": 700, "account": 150, "coordination": 150}
    assert L.AI_MAX == {"ai_text": 50, "ai_media": 50}


def test_fixture_level_is_explained_by_parts():
    lv = L.level(valid_report())
    # claims: (1000 x 3 + (450 + 100) x 1) / 4000 x 700 = 621.25
    # AI text: one weak signal (0.30) -> 0. AI media: 1 - 0.8 x 0.5 = 0.60, strong -> 30 of 50.
    assert _pts(lv) == {"claims": 621, "account": 120, "coordination": 90, "ai_text": 0, "ai_media": 30}
    assert lv["level"] == 861
    assert lv["max"] == 999


def test_ai_parts_are_named_and_carry_their_own_evidence_and_confidence():
    lv = L.level(valid_report())
    parts = {p["key"]: p for p in lv["parts"]}
    assert parts["ai_text"]["part"] == "AI text" and parts["ai_media"]["part"] == "AI media"
    assert parts["ai_text"]["confidence"] == 0.3 and parts["ai_text"]["strong"] is False
    assert parts["ai_media"]["confidence"] == 0.6 and parts["ai_media"]["strong"] is True
    assert any("weak" in e for e in parts["ai_text"]["evidence"])
    assert any("visual artifacts" in e for e in parts["ai_media"]["evidence"])
    assert not any("visual artifacts" in e for e in parts["ai_text"]["evidence"])


def test_weak_ai_signals_give_zero():
    r = valid_report()
    r["ai_signals"] = _ai("text", 0.5) + _ai("media", 0.59)
    lv = L.level(r)
    assert _pts(lv)["ai_text"] == 0 and _pts(lv)["ai_media"] == 0
    assert lv["level"] == 831


def test_several_independent_text_signals_are_strong():
    r = valid_report()
    r["ai_signals"] = _ai("text", 0.4, 0.4, 0.4)  # 1 - 0.6^3 = 0.784
    lv = L.level(r)
    assert _pts(lv)["ai_text"] == 39 and "ai_media" not in _pts(lv)
    assert lv["level"] == 831 + 39


def test_each_ai_part_is_capped_at_50_and_they_do_not_mix():
    r = valid_report()
    r["ai_signals"] = _ai("text", 1.0) + _ai("media", 1.0)
    lv = L.level(r)
    assert _pts(lv)["ai_text"] == 50 and _pts(lv)["ai_media"] == 50
    assert lv["level"] == 831 + 100
    r["ai_signals"] = _ai("text", 1.0) + _ai("media", 0.2)  # strong text must not lift weak media
    assert _pts(L.level(r))["ai_media"] == 0


def test_signals_without_modality_are_not_scored():
    r = valid_report()
    r["ai_signals"] = [{"signal": "x", "confidence": 1.0, "evidence": ["e"], "tool": "t"}]
    assert L.level(r)["level"] == 831


def test_capped_at_999():
    r = valid_report()
    for c in r["claims"][:2]:
        c["verdict"] = "FALSE"
    r["account_signals"][0]["confidence"] = 1.0
    r["coordination"][0]["confidence"] = 1.0
    r["ai_signals"] = _ai("text", 1.0) + _ai("media", 1.0)
    assert L.level(r)["level"] == 999


def test_opinions_only_give_zero():
    r = valid_report()
    r["claims"] = r["claims"][2:]
    r["account_signals"], r["coordination"], r["ai_signals"] = [], [], []
    lv = L.level(r)
    assert lv["level"] == 0
    assert any("No researched FACT claims" in n for n in lv["notes"])
    assert any("labelled" in n for n in lv["notes"])


def test_unresearched_and_unreachable_are_left_out():
    r = valid_report()
    r["account_signals"], r["coordination"], r["ai_signals"] = [], [], []
    r["claims"][0]["researched"] = False
    r["claims"][1]["verdict"] = "UNREACHABLE"
    lv = L.level(r)
    assert lv["level"] == 0
    assert any("not researched" in n for n in lv["notes"])
    assert any("UNREACHABLE" in n for n in lv["notes"])


def test_deterministic():
    assert L.level(valid_report()) == L.level(valid_report())
