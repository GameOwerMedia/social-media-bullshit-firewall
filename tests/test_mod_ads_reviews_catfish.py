"""The ads and reviews modules (thin on purpose) and the catfish module. Every input is fictional."""
import json
from pathlib import Path

import smbf_modules as MD
import smbf_schema as S

EX = Path(__file__).resolve().parent.parent / "examples" / "modules"


def run(name, inputs):
    res = MD.run_module(name, inputs, MD.build_ctx(ocr=False, exiftool=False, youtube=False))
    assert S.check_module_result(res) == [], S.check_module_result(res)
    return res


def kinds(res):
    return [s["kind"] for s in res["signals"]]


def conf(res, kind):
    return max(s["confidence"] for s in res["signals"] if s["kind"] == kind)


# ---- ads ----

def test_ads_hidden_sponsorship_when_there_is_a_code_and_no_disclosure():
    res = run("ads", {"text": "Obsessed with this serum! Use code SAM10 for 10% off. Link in bio."})
    assert "HIDDEN_SPONSORSHIP" in kinds(res) and conf(res, "HIDDEN_SPONSORSHIP") <= 0.75


def test_ads_a_disclosed_post_is_not_hidden_sponsorship():
    res = run("ads", {"text": "Thanks to the brand for the gift! #ad Use code X10."})
    assert "HIDDEN_SPONSORSHIP" not in kinds(res) and res["data"]["disclosure_found"]


NEGATED_DISCLOSURES = ["Not #ad, not gifted: obsessed with @glowbrand. Use code SAM10, link in bio.",
                       "Obsessed with @glowbrand serum, not an ad. Use code SAM10, link in bio.",
                       "This is no #ad. Obsessed with @glowbrand. Use code SAM10.",
                       "Love @glowbrand, it is not sponsored by anyone. Use code SAM10, link in bio.",
                       "Love @glowbrand, it isn't sponsored by them. Use code SAM10, link in bio.",
                       "Love @glowbrand, it isn\u2019t sponsored by them. Use code SAM10, link in bio.",
                       "Love @glowbrand, this was not gifted. Use code SAM10, link in bio.",
                       "Love @glowbrand, I was not paid. Use code SAM10, link in bio.",
                       "Love @glowbrand, not a paid partnership. Use code SAM10, link in bio.",
                       "Love @glowbrand #notanad. Use code SAM10, link in bio."]


def test_ads_a_negated_disclosure_is_not_a_disclosure():
    for text in NEGATED_DISCLOSURES:
        res = run("ads", {"text": text})
        assert res["data"]["disclosure_found"] is False, text
        assert "HIDDEN_SPONSORSHIP" in kinds(res), text


def test_ads_a_real_disclosure_next_to_a_negation_still_counts():
    for text in ["Not an ad? Well, #ad. Obsessed with @glowbrand. Use code SAM10, link in bio.",
                 "No problem, #ad. Obsessed with @glowbrand. Use code SAM10, link in bio.",
                 "Not only gifted but #sponsored. Obsessed with @glowbrand. Use code SAM10, link in bio.",
                 "Obsessed with @glowbrand. Use code SAM10, link in bio. #ad"]:
        res = run("ads", {"text": text})
        assert res["data"]["disclosure_found"] is True and "HIDDEN_SPONSORSHIP" not in kinds(res), text
    assert run("ads", {"text": NEGATED_DISCLOSURES[0], "disclosed": True})["data"]["disclosure_found"] is True


def test_ads_a_plain_sentence_is_left_alone():
    assert run("ads", {"text": "Our shop opens at 9 on Monday. Welcome."})["signals"] == []


def test_ads_a_countdown_that_resets_is_fake_urgency_and_one_that_runs_down_is_not():
    reset = [{"captured": "2026-12-01T10:00:00Z", "remaining_seconds": 3600}, {"captured": "2026-12-01T11:00:00Z", "remaining_seconds": 3600}]
    assert "AD_FAKE_URGENCY" in kinds(run("ads", {"timer_observations": reset}))
    honest = [{"captured": "2026-12-01T10:00:00Z", "remaining_seconds": 3600}, {"captured": "2026-12-01T11:00:00Z", "remaining_seconds": 0}]
    assert "AD_FAKE_URGENCY" not in kinds(run("ads", {"timer_observations": honest}))


def test_ads_say_that_the_full_analysis_is_spbf():
    res = run("ads", json.loads((EX / "ads.json").read_text(encoding="utf-8")))
    assert any("SPBF" in x for x in res["limits"])


def test_ads_no_input():
    assert run("ads", {})["status"] == "NO_INPUT"


# ---- reviews ----

def test_reviews_a_template_text_is_low_confidence_and_capped():
    res = run("reviews", {"text": "Best purchase ever! Amazing, perfect, highly recommend, five stars!"})
    assert "REVIEW_TEMPLATE_TEXT" in kinds(res) and conf(res, "REVIEW_TEMPLATE_TEXT") <= 0.40


def test_reviews_a_specific_review_is_left_alone():
    assert run("reviews", {"text": "The strap broke after two weeks, but support sent a new one in 3 days. The battery lasts about 9 hours."})["signals"] == []


def test_reviews_a_batch_reports_how_many_looked_like_a_template():
    res = run("reviews", json.loads((EX / "reviews.json").read_text(encoding="utf-8")))
    assert res["data"]["template_like"] >= 3 and conf(res, "REVIEW_TEMPLATE_TEXT") <= 0.40


def test_reviews_never_claim_a_ring_or_a_reviewer_identity():
    res = run("reviews", json.loads((EX / "reviews.json").read_text(encoding="utf-8")))
    assert not any(k in kinds(res) for k in ("REVIEW_RING", "FAKE_REVIEWER"))
    assert any("SPBF" in x for x in res["limits"])


def test_reviews_no_input_and_one_review_in_a_list():
    assert run("reviews", {})["status"] == "NO_INPUT"
    assert run("reviews", {"reviews": [{"id": "r1", "text": "Great, perfect, amazing, five stars, highly recommend!"}]})["status"] == "OK"


def test_reviews_signal_ids_are_stable():
    a = run("reviews", {"text": "Amazing, perfect, five stars, highly recommend, best ever!"})
    b = run("reviews", {"text": "Amazing, perfect, five stars, highly recommend, best ever!"})
    assert [s["id"] for s in a["signals"]] == [s["id"] for s in b["signals"]]


# ---- catfish ----

def test_catfish_a_money_request_with_secrecy_and_a_move_off_the_platform():
    res = run("catfish", {"chat": "I need money for customs, send gift cards. Do not tell your family. Let us move to WhatsApp."})
    assert {"FINANCIAL_ASK", "SECRECY", "OFF_PLATFORM_PUSH"} <= set(kinds(res))
    assert conf(res, "FINANCIAL_ASK") >= 0.7


def test_catfish_an_ordinary_chat_is_left_alone():
    res = run("catfish", {"chat": [{"from": "them", "text": "See you at the cinema on Friday at 7?"}]})
    assert res["signals"] == []


def test_catfish_reads_only_the_other_persons_lines():
    chat = [{"from": "me", "text": "Should I send you money? Gift cards?"}, {"from": "them", "text": "Hi, how was your day?"}]
    assert "FINANCIAL_ASK" not in kinds(run("catfish", {"chat": chat}))


def test_catfish_the_example_gives_several_families_and_a_bio_template():
    res = run("catfish", json.loads((EX / "catfish.json").read_text(encoding="utf-8")))
    assert {"FINANCIAL_ASK", "LOVE_BOMBING", "AVOIDS_LIVE_VIDEO"} <= set(kinds(res)) and "BIO_TEMPLATE" in kinds(res)


def test_catfish_matched_words_are_redacted_by_default():
    res = run("catfish", json.loads((EX / "catfish.json").read_text(encoding="utf-8")))
    assert res["data"]["redacted"] is True
    shown = " ".join(e for s in res["signals"] for e in s["evidence"]).lower()
    assert "+1 555 0100" not in shown and "jordan" not in shown and "jordan_example_77" not in shown


def test_catfish_no_input_and_no_verdict_about_the_person():
    assert run("catfish", {})["status"] == "NO_INPUT"
    res = run("catfish", json.loads((EX / "catfish.json").read_text(encoding="utf-8")))
    assert any("not proof" in x or "leads" in x for x in res["limits"])
    assert not any(w in " ".join(s["note"] for s in res["signals"]).lower() for w in ("is a catfish", "is a scammer"))
