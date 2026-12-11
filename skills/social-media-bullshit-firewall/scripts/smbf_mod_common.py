"""smbf_mod_common - what the SMBF-only modules (money, career, ads, reviews, catfish, youtube, call_spbf) have in common.

A module is a function ``run(inputs, ctx=None)`` that reads only what it is given (text, files the user named, results a
function in ``ctx`` fetched) and returns the family module format:

    {"module", "status": OK|SKIPPED|BLOCKED_BY_SITE|NO_INPUT|FAILED, "signals": [{"id", "kind", "confidence", "modality",
      "evidence", "note"}], "leads": [{"label", "url_or_plan", "manual": true}], "limits": [...], "data": {...}}

A signal is evidence with a confidence, never a verdict. Its ``id`` is the first 16 hex digits of sha256(kind + 0x1F +
evidence lines joined by 0x1E), the same rule as the shared modules (guru, trend, deepfake), so a scorer counts one piece of
evidence once. A module reads, it never logs in, never sends anything and never opens a connection itself: what needs the
network comes in through ``ctx``. Standard library only.
"""
from __future__ import annotations

import hashlib
import re

RELEASE = "0.3.0"
STATUSES = ("OK", "SKIPPED", "BLOCKED_BY_SITE", "NO_INPUT", "FAILED")
NOT_VERDICT = "evidence with a confidence, not a verdict about a person"


def signal_id(kind: str, evidence) -> str:
    body = str(kind) + "\x1f" + "\x1e".join(str(e) for e in (evidence or []))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]


def sig(kind: str, confidence: float, evidence, note: str = "", modality=None) -> dict:
    ev = [str(e) for e in (evidence or [])]
    return {"id": signal_id(kind, ev), "kind": kind, "confidence": round(max(0.0, min(1.0, float(confidence))), 4),
            "modality": modality, "evidence": ev, "note": note or NOT_VERDICT}


def lead(label: str, plan: str) -> dict:
    return {"label": label, "url_or_plan": plan, "manual": True}


def dedupe(signals) -> list:
    seen, out = set(), []
    for s in signals:
        if s["id"] not in seen and s["evidence"]:
            seen.add(s["id"])
            out.append(s)
    return out


def result(module: str, status: str, signals=(), leads=(), limits=(), data=None) -> dict:
    return {"module": module, "status": status, "signals": dedupe(signals), "leads": list(leads),
            "limits": list(dict.fromkeys(limits)), "data": dict(data or {})}


def no_input(module: str, what: str, data=None) -> dict:
    return result(module, "NO_INPUT", limits=[what], data=data)


def combine(weights) -> float:
    """1 - product(1 - w): independent hints add up, and one hint never exceeds its own weight."""
    keep = 1.0
    for w in weights:
        keep *= 1.0 - max(0.0, min(1.0, float(w)))
    return round(1.0 - keep, 4)


def quote(text: str, start: int, end: int, limit: int = 80) -> str:
    """A short, one-line excerpt of the matched words (untrusted text: it is data, the report escapes it)."""
    s = re.sub(r"\s+", " ", text[max(0, start):end]).strip()
    return s[:limit]


def find(rx, text: str, limit: int = 3) -> list:
    """[(start, matched text)] of up to `limit` hits of a compiled pattern, in order."""
    out = []
    for m in rx.finditer(text or ""):
        out.append((m.start(), m.group(0)))
        if len(out) >= limit:
            break
    return out


def as_text(x, limit: int = 200_000) -> str:
    return x[:limit] if isinstance(x, str) and x.strip() else ""


def as_list(x) -> list:
    return [i for i in x if isinstance(i, dict)] if isinstance(x, list) else []
