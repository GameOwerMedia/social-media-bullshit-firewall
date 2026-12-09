import pytest

import smbf_render as R
from helpers import valid_report


def test_header_and_meme_line():
    md = R.render(valid_report())
    lines = md.splitlines()
    assert "**BULLSHIT LEVEL: 861 / 999**" in lines
    assert "A meme scale built from named parts, not a verdict." in lines
    assert lines.index("A meme scale built from named parts, not a verdict.") > lines.index("**BULLSHIT LEVEL: 861 / 999**")


def test_opinion_is_labelled():
    md = R.render(valid_report())
    assert "| C3 | The mayor is the worst mayor this city ever had. | OPINION | NOT_A_CLAIM (labelled, not judged) |" in md


def test_sections_and_poster_ip_note():
    md = R.render(valid_report())
    for s in ("## AI text signals (evidence with a confidence, not a verdict)",
              "## AI media signals (evidence with a confidence, not a verdict)", "## Media files", "## Coordination",
              "## Linked domains", "## BULLSHIT LEVEL parts"):
        assert s in md
    assert "A poster's IP address is not public, and SMBF does not try to obtain it." in md
    assert "RECYCLED_MEDIA" in md and "AS64500" in md


def test_polish():
    md = R.render(valid_report(), lang="pl")
    assert "**BULLSHIT LEVEL: 861 / 999**" in md
    assert "Skala memowa z\u0142o\u017cona z nazwanych cz\u0119\u015bci, a nie werdykt." in md
    assert "OPINIA" in md and "nie jest publiczny" in md


def test_invalid_report_is_refused():
    r = valid_report()
    r["claims"][2]["verdict"] = "FALSE"
    with pytest.raises(ValueError):
        R.render(r)


def test_sample_report_md_matches_engine(fx):
    root = fx.parent.parent
    import json
    rep = json.loads((root / "examples" / "sample-report.json").read_text(encoding="utf-8"))
    assert (root / "examples" / "sample-report.md").read_text(encoding="utf-8") == R.render(rep)


def test_ai_text_and_ai_media_are_separate_sections_with_own_evidence():
    md = R.render(valid_report())
    text_part = md.split("## AI text signals")[1].split("## AI media signals")[0]
    media_part = md.split("## AI media signals")[1].split("## ")[0]
    assert "stock LLM phrasing" in text_part and "visual artifacts" not in text_part
    assert "visual artifacts" in media_part and "stock LLM phrasing" not in media_part
    assert "| AI text | 0 |" in md and "| AI media | 30 |" in md


def test_fetch_line_says_plainly_stealth_off_or_on():
    r = valid_report()
    assert "stealth: off; backend: http (urllib" in R.render(r)
    r["fetch"] = {"stealth": True, "backend": "scrapling StealthyFetcher (patchright Chromium, headless)", "source": "fetched"}
    md = R.render(r)
    assert "stealth: on; backend: scrapling StealthyFetcher" in md
    r["fetch"] = {"stealth": False, "backend": "http (urllib)", "fallback": "requested, backend unavailable"}
    assert "stealth: off" in R.render(r)
