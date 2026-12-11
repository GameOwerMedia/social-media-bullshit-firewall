"""smbf_mod_reviews - the reviews module, THIN: one text signal, with a low confidence, and nothing about who wrote the review.

REVIEW_TEMPLATE_TEXT: a review that is all superlatives and no detail, names no flaw, and uses stock phrases. It is a hint:
many honest reviews are short and happy. The confidence never goes above 0.40.

Inputs: text (one review) or reviews [{"id", "text", "rating"}] (several, from one product page the user pasted).
Review rings, reviewers, celebrity endorsements and the match of a review against a seller are NOT here: they are the job of
SPBF (call_spbf, asleep until configured). This module reads pasted text only; it never opens a page.
"""
from __future__ import annotations

import re

from smbf_mod_common import as_list, as_text, lead, no_input, result, sig

MODULE = "reviews"
SOURCE_VERSION = "1"
MAX_CONF = 0.40
SUPERLATIVE = re.compile(r"\b(?:best|amazing|awesome|perfect|incredible|fantastic|excellent|outstanding|flawless|life[- ]changing|game[- ]changer|"
                         r"unbelievable|wonderful|superb|love(?:d)? it|a\+{1,3}|five stars?|5 stars?|10/10)\b", re.I)
STOCK = re.compile(r"\b(?:highly recommend(?:ed)?|best purchase ever|exceeded my expectations|worth every penny|must[- ]have|"
                   r"you won(?:'|’)t regret|changed my life|buy it now|do not hesitate|couldn(?:'|’)t be happier)\b", re.I)
FLAW = re.compile(r"\b(?:but|however|although|downside|drawback|con|cons|wish|only issue|only problem|disappointed|broke|broken|returned|too (?:small|big|loud|slow)|"
                  r"not (?:great|good|perfect)|could be better|expensive)\b", re.I)
DETAIL = re.compile(r"\d|\b(?:after (?:a|\d+) (?:day|week|month|year)s?|battery|size|colou?r|fit|shipping|delivery|arrived|packaging|instructions|setup|width|weight)\b", re.I)


def _one(text):
    """(is_template, why) for one review."""
    sup, stock = len(SUPERLATIVE.findall(text)), len(STOCK.findall(text))
    words = len(text.split())
    detail, flaw = bool(DETAIL.search(text)), bool(FLAW.search(text))
    why = []
    if sup + stock >= 2:
        why.append(f"{sup + stock} superlatives or stock phrases")
    if not detail and words < 60:
        why.append("no concrete detail")
    if not flaw:
        why.append("no flaw named")
    return (sup + stock >= 2 and not detail and not flaw), why


def run(inputs: dict | None, ctx: dict | None = None) -> dict:
    inputs = inputs if isinstance(inputs, dict) else {}
    rows = [{"id": r.get("id", i + 1), "text": as_text(r.get("text"))} for i, r in enumerate(as_list(inputs.get("reviews")))]
    if not rows and as_text(inputs.get("text")):
        rows = [{"id": 1, "text": as_text(inputs.get("text"))}]
    rows = [r for r in rows if r["text"].strip()]
    if not rows:
        return no_input(MODULE, "give the text of a review (text) or several (reviews: [{id, text}]); paste it, nothing is fetched", {"source_version": SOURCE_VERSION})
    flagged = []
    for r in rows:
        tpl, why = _one(r["text"])
        if tpl:
            flagged.append((r["id"], why))
    share = len(flagged) / len(rows)
    signals = []
    if flagged:
        conf = 0.20 if len(rows) < 3 else 0.30 if len(rows) < 5 or share < 0.7 else MAX_CONF
        ev = [f"review {i}: " + "; ".join(why) for i, why in flagged[:5]]
        ev.append(f"{len(flagged)} of {len(rows)} reviews read like a template")
        signals.append(sig("REVIEW_TEMPLATE_TEXT", min(conf, MAX_CONF), ev,
                           "low confidence: honest reviews can be short and happy; this says nothing about who wrote them"))
    leads = [lead("full review analysis", "SPBF handles review rings and celebrity reviews; configure it (SMBF_SPBF) to ask it")] if flagged else []
    limits = ["thin on purpose: only the wording of the text was read; who wrote the reviews, when and in what pattern is SPBF's job",
              "nothing was fetched, clicked or bought"]
    return result(MODULE, "OK", signals, leads, limits, {"source_version": SOURCE_VERSION, "reviews": len(rows), "template_like": len(flagged)})
