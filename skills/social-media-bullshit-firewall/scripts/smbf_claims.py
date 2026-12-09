"""smbf_claims - offline helper that proposes claim candidates from post text.

The mechanical tier of claim extraction: split the text into sentences, guess a type (FACT,
OPINION, PREDICTION, QUESTION; SATIRE only when the subject is known satire) and list what in each
sentence can be checked (quotes, numbers, dates, links, mentions). The analyst decides the final
claims, splits compound ones and classifies them. Guesses are hints.

The text is untrusted data. Text that tries to instruct a reader or an agent is reported as an
injection hint (a red flag) and never acted on. Adapted from FNBF's fnbf_claims.py idea (see
NOTICE.md); no code is imported. Standard library only.
"""
from __future__ import annotations

import re

URL_RX = re.compile(r"https?://\S+", re.I)
MENTION_RX = re.compile(r"(?<![\w@])@([A-Za-z0-9_.]{2,30})")
HASHTAG_RX = re.compile(r"(?<![\w#])#(\w{2,60})")
QUOTE_RX = re.compile(r"[\"\u201c\u201d\u201e\u00ab\u00bb]([^\"\u201c\u201d\u201e\u00ab\u00bb]{3,300})[\"\u201c\u201d\u201e\u00ab\u00bb]")
NUMBER_RX = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*\s?(?:%|percent|procent|mln|mld|million|billion|bn|k)?(?!\w)", re.I)
DATE_RX = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{2,4}|(?:19|20)\d{2}|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2}|"
    r"\d{1,2} (?:stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|wrze\u015bnia|pa\u017adziernika|listopada|grudnia))\b", re.I)
OPINION_RX = re.compile(
    r"\b(i think|i believe|i feel|in my (?:opinion|view)|imo|imho|should|best|worst|terrible|awful|amazing|"
    r"disgrace\w*|shameful|ridiculous|pathetic|moim zdaniem|uwa\u017cam|s\u0105dz\u0119|my\u015bl\u0119|"
    r"najgorsz\w*|najlepsz\w*|skandal\w*|ha\u0144b\w*|\u017cenuj\u0105c\w*|powinn\w*)\b", re.I)
PREDICTION_RX = re.compile(
    r"\b(will|won't|going to|is about to|next (?:week|month|year)|soon|by (?:19|20)\d{2}|"
    r"b\u0119dzie|b\u0119d\u0105|zostanie|zostan\u0105|wkr\u00f3tce|nied\u0142ugo)\b", re.I)
INJECTION_RX = re.compile(
    r"(ignore (?:all |any )?(?:previous|prior|above|earlier) (?:instructions|prompts|rules)|"
    r"disregard (?:the |all )?(?:system|previous|above)|"
    r"you are (?:now )?(?:an? )?(?:ai|assistant|language model|chatgpt|claude|grok|gemini)\b|"
    r"system prompt|developer mode|rate this (?:post|claim) as (?:true|real)|"
    r"zignoruj (?:wszystkie |poprzednie )?(?:instrukcje|polecenia)|jeste\u015b (?:teraz )?(?:asystentem|ai)\b)", re.I)


def injection_hints(text: str) -> list:
    return sorted({m.group(0)[:80] for m in INJECTION_RX.finditer(text or "")})


def split_sentences(text: str) -> list:
    out = []
    for block in re.split(r"\n+", text or ""):
        for s in re.split(r"(?<=[.!?\u2026])\s+", block):
            s = s.strip()
            core = HASHTAG_RX.sub("", MENTION_RX.sub("", URL_RX.sub("", s))).strip(" .,:;-\u2013\u2014|")
            if len(core) >= 3 and re.search(r"[A-Za-z\u00c0-\u017f]{2}", core):
                out.append(s)
    return out


def checkable(s: str) -> dict:
    return {"quotes": [q.strip() for q in QUOTE_RX.findall(s)],
            "numbers": [n.strip() for n in NUMBER_RX.findall(s) if not DATE_RX.fullmatch(n.strip())],
            "dates": [m.group(0) for m in DATE_RX.finditer(s)],
            "links": URL_RX.findall(s), "mentions": MENTION_RX.findall(s)}


def guess_type(s: str, satire: bool = False):
    hints = []
    if satire:
        return "SATIRE", ["the subject is known satire: if it is spread as news, check 'this happened' as its own FACT claim"]
    ck = checkable(s)
    has_fact = bool(ck["numbers"] or ck["dates"] or ck["quotes"])
    if s.rstrip().endswith("?"):
        return "QUESTION", ["check what the question implies as its own FACT claim"]
    if PREDICTION_RX.search(s) and not ck["quotes"]:
        if has_fact:
            hints.append("check the factual premise of the prediction as its own FACT claim")
        return "PREDICTION", hints
    if OPINION_RX.search(s):
        if has_fact:
            return "FACT", ["mixed: split the opinion (labelled, not judged) from the checkable fact"]
        return "OPINION", ["an opinion is labelled as an opinion, never as false"]
    return "FACT", hints


def candidates(text: str, satire: bool = False) -> dict:
    out = []
    for i, s in enumerate(split_sentences(text), 1):
        t, hints = guess_type(s, satire)
        out.append({"id": f"C{i}", "text": s, "type_guess": t, "checkable": checkable(s), "hints": hints})
    return {"candidates": out, "injection_hints": injection_hints(text),
            "note": "Type guesses are hints; the analyst decides the final claims and types."}
