"""The money and career modules: what they flag, what they leave alone, and what they never do. Every input is fictional."""
import json
from pathlib import Path

import pytest

import smbf_modules as MD
import smbf_schema as S

EX = Path(__file__).resolve().parent.parent / "examples" / "modules"


def run(name, inputs, ctx=None):
    res = MD.run_module(name, inputs, ctx or MD.build_ctx(ocr=False, exiftool=False, youtube=False))
    assert S.check_module_result(res) == [], S.check_module_result(res)
    return res


def kinds(res):
    return [s["kind"] for s in res["signals"]]


def by_kind(res, kind):
    return [s for s in res["signals"] if s["kind"] == kind]


# ---- money ----

def test_money_flags_an_extreme_monthly_return_and_quotes_it():
    res = run("money", {"text": "Guaranteed 40% a month, no risk, join today."})
    hit = by_kind(res, "MONEY_RETURN_EXTREME")
    assert hit and hit[0]["confidence"] >= 0.7
    assert any("40% a month" in e for e in hit[0]["evidence"])


def test_money_leaves_an_ordinary_sentence_alone():
    res = run("money", {"text": "I had a nice walk with my dog and bought bread for 3 dollars."})
    assert res["status"] == "OK" and res["signals"] == []


def test_money_no_input_is_no_input_not_a_clean_result():
    assert run("money", {})["status"] == "NO_INPUT"
    assert run("money", {"text": "   "})["status"] == "NO_INPUT"


def test_money_history_with_no_losing_month_is_a_signal_and_a_real_history_is_not():
    smooth = json.loads((EX / "money.json").read_text(encoding="utf-8"))["history"]
    assert "MONEY_NO_LOSING_MONTH" in kinds(run("money", {"history": smooth}))
    real = [{"period": "2026-01", "return_pct": 2}, {"period": "2026-02", "return_pct": -3}, {"period": "2026-03", "return_pct": 4}]
    assert "MONEY_NO_LOSING_MONTH" not in kinds(run("money", {"history": real}))


def test_money_never_gives_advice_or_a_person_verdict():
    res = run("money", {"text": "Guaranteed 40% a month, no risk."})
    assert res["data"]["not_advice"]
    assert all("scammer" not in s["note"].lower() and "fraud" not in s["evidence"][0].lower() for s in res["signals"])
    assert any("not financial advice" in x for x in res["limits"])


def test_money_a_screenshot_needs_a_real_file_and_reports_what_it_could_not_read(tmp_path):
    res = run("money", {"screenshots": [{"file": str(tmp_path / "missing.png")}]})
    assert res["status"] in ("OK", "NO_INPUT", "SKIPPED")
    assert not any(k.startswith("MONEY_") and k != "MONEY_UNVERIFIABLE" for k in kinds(res))


def test_money_the_example_input_runs_offline():
    res = run("money", json.loads((EX / "money.json").read_text(encoding="utf-8")))
    assert "MONEY_RETURN_EXTREME" in kinds(res)


# ---- career ----

def test_career_flags_a_fee_request_and_a_move_off_the_platform():
    res = run("career", {"recruiter": "Text me on WhatsApp. A refundable deposit and a training fee of $99 secure your place."})
    assert "CAREER_FEE_REQUEST" in kinds(res) and "CAREER_OFF_PLATFORM_MOVE" in kinds(res)
    assert max(s["confidence"] for s in by_kind(res, "CAREER_FEE_REQUEST")) >= 0.7


def test_career_an_ordinary_job_post_is_left_alone():
    res = run("career", {"post": "We are hiring a backend engineer in Gdansk. Salary 12-16k PLN, apply on our careers page."})
    assert res["status"] == "OK" and res["signals"] == []


def test_career_linkedin_is_never_fetched():
    res = run("career", {"url": "https://www.linkedin.com/posts/some-post"})
    assert res["status"] == "BLOCKED_BY_SITE" and res["signals"] == []
    assert any("paste" in x for x in res["limits"])


def test_career_lookalike_domain_is_flagged_only_when_both_domains_are_given():
    ex = json.loads((EX / "career.json").read_text(encoding="utf-8"))
    assert "CAREER_LOOKALIKE_DOMAIN" in kinds(run("career", ex))
    assert "CAREER_LOOKALIKE_DOMAIN" not in kinds(run("career", {**ex, "company_domain": None}))
    assert "CAREER_LOOKALIKE_DOMAIN" not in kinds(run("career", {**ex, "sender_email": "hr" + chr(64) + "acme.test"}))


def test_career_a_viral_story_template_is_a_low_confidence_hint():
    res = run("career", {"post": "I was fired last year. It was the best thing that ever happened to me. My CEO cried when I told him. Agree?"})
    got = by_kind(res, "CAREER_VIRAL_TEMPLATE") + by_kind(res, "CAREER_STORY_MARKERS")
    assert got and max(s["confidence"] for s in got) <= 0.5


def test_career_no_input_and_fake_job():
    assert run("career", {})["status"] == "NO_INPUT"
    res = run("career", {"job": "Work from home, earn $500 a day, no experience, pay a $50 registration fee."})
    assert "CAREER_FAKE_JOB" in kinds(res)


def test_career_hints_are_leads_and_the_limits_say_so():
    res = run("career", json.loads((EX / "career.json").read_text(encoding="utf-8")))
    assert any("lead" in x for x in res["limits"])
