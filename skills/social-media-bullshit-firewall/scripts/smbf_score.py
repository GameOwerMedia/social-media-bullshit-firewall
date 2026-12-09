"""smbf_score - the BULLSHIT LEVEL, from 0 to 999 (LEVEL_MAX = 999).

A meme scale built from named parts, never the verdict itself: every point in the number can be
traced to a part and its evidence, and the same report always gives the same number. The scale
0..999 is the owner's decision for SMBF (the sibling AIBF uses 0..9999, FNBF uses 0..999).

Parts:
  claims        researched FACT claims: verdict points weighted by centrality, plus manipulation flags (up to 700)
  account       bot, spam, repost, copypasta and cross-post signals, strongest confidence (up to 150)
  coordination  coordinated text, links or bursts, strongest confidence (up to 150)
  AI text       AI-generation signals of the text, scored on their own (up to 50, strong signals only)
  AI media      AI-generation signals of images, video and audio, scored on their own (up to 50, strong signals only)

AI parts (owner's decision): text and media are separate named parts, each with its own evidence list
and combined confidence. Each adds at most 50 points and only when the combined confidence of its
independent signals reaches AI_STRONG (0.60), for example media without a C2PA manifest plus visual
artifacts, or several independent text signals. A weaker part is still listed with its evidence and
confidence, and adds 0. The combined confidence is 1 - product(1 - c) over the part's signals. The total
is capped at LEVEL_MAX. AI signals are evidence, never a verdict.

Per-verdict points are taken from FNBF's verdict scale (see NOTICE.md). Opinions, predictions,
satire and questions add nothing. Unresearched draft claims and UNREACHABLE claims add nothing.
"""
from __future__ import annotations

LEVEL_MAX = 999
VERDICT_POINTS = {"TRUE": 0, "MOSTLY_TRUE": 100, "UNREACHABLE": 0, "UNVERIFIABLE": 250, "MIXED": 450,
                  "MISLEADING": 650, "MOSTLY_FALSE": 750, "FALSE": 1000}
MANIPULATION_POINTS = 100
MANIPULATION_CAP = 300
CLAIM_CAP = 1000
# Starting values; claims, account and coordination are an open calibration for the owner (docs/verdict-scale.md).
WEIGHTS = {"claims": 700, "account": 150, "coordination": 150}
AI_MAX = {"ai_text": 50, "ai_media": 50}
AI_STRONG = 0.60
AI_LABEL = {"ai_text": "AI text", "ai_media": "AI media"}
AI_MODALITY = {"ai_text": "text", "ai_media": "media"}


def claim_points(c: dict):
    if c.get("claim_type") != "FACT":
        return None
    flags = sorted(set(c.get("manipulation") or []))
    return min(CLAIM_CAP, VERDICT_POINTS.get(c.get("verdict"), 0) + min(MANIPULATION_CAP, MANIPULATION_POINTS * len(flags)))


def _max_conf(items):
    vals = [float(s.get("confidence", 0)) for s in items if isinstance(s, dict)]
    return max(vals) if vals else 0.0


def combined_confidence(items) -> float:
    """1 - product(1 - c): independent signals add up, one signal never exceeds its own confidence."""
    keep = 1.0
    for s in items:
        keep *= 1.0 - max(0.0, min(1.0, float(s.get("confidence", 0))))
    return round(1.0 - keep, 4)


def ai_part(key: str, items: list) -> dict:
    conf = combined_confidence(items)
    strong = conf >= AI_STRONG
    points = round(AI_MAX[key] * conf) if strong else 0
    head = (f"combined confidence {conf:.2f}, strong (at least {AI_STRONG:.2f}): {points} of {AI_MAX[key]} points" if strong
            else f"combined confidence {conf:.2f}, weak (below {AI_STRONG:.2f}): 0 points")
    ev = [head] + [f"{s.get('signal')} {float(s.get('confidence', 0)):.2f}" for s in items]
    return {"part": AI_LABEL[key], "key": key, "points": points, "confidence": conf, "strong": strong, "evidence": ev}


def level(report: dict) -> dict:
    claims = [c for c in report.get("claims") or [] if isinstance(c, dict)]
    facts = [c for c in claims if c.get("claim_type") == "FACT"]
    judged = [c for c in facts if c.get("researched", True) and c.get("verdict") != "UNREACHABLE"]
    parts, notes = [], []
    if judged:
        weight = sum(int(c.get("centrality", 1)) for c in judged)
        raw = sum(claim_points(c) * int(c.get("centrality", 1)) for c in judged) / (CLAIM_CAP * weight)
        ev = []
        for c in judged:
            flags = sorted(set(c.get("manipulation") or []))
            ev.append(f"{c.get('id')}: {c.get('verdict')} x{c.get('centrality', 1)}" + (f" +{'+'.join(flags)}" if flags else ""))
        parts.append({"part": "FACT claims (verdicts weighted by centrality, plus manipulation flags)",
                      "key": "claims", "points": round(WEIGHTS["claims"] * raw), "evidence": ev})
    else:
        notes.append("No researched FACT claims: the claims part is 0.")
    unresearched = [c for c in facts if not c.get("researched", True)]
    if unresearched:
        notes.append(f"{len(unresearched)} FACT claim(s) not researched yet, left out of the level.")
    unreachable = [c for c in facts if c.get("researched", True) and c.get("verdict") == "UNREACHABLE"]
    if unreachable:
        notes.append(f"{len(unreachable)} FACT claim(s) UNREACHABLE, counted separately, not in the level.")
    labelled = [c for c in claims if c.get("claim_type") != "FACT"]
    if labelled:
        notes.append(f"{len(labelled)} claim(s) labelled (opinion, prediction, satire or question), not judged, 0 points.")
    acc = [s for s in report.get("account_signals") or [] if isinstance(s, dict)]
    if acc:
        parts.append({"part": "account signals (bots, spam, reposts, cross-posts)", "key": "account",
                      "points": round(WEIGHTS["account"] * _max_conf(acc)),
                      "evidence": [f"{s.get('kind')} {float(s.get('confidence', 0)):.2f}" for s in acc]})
    co = [s for s in report.get("coordination") or [] if isinstance(s, dict)]
    if co:
        parts.append({"part": "coordination (leads, not proof)", "key": "coordination",
                      "points": round(WEIGHTS["coordination"] * _max_conf(co)),
                      "evidence": [f"{s.get('kind')} {float(s.get('confidence', 0)):.2f}, {len(s.get('members') or [])} members" for s in co]})
    ai_all = [s for s in report.get("ai_signals") or [] if isinstance(s, dict)]
    for key in ("ai_text", "ai_media"):
        items = [s for s in ai_all if s.get("modality") == AI_MODALITY[key]]
        if items:
            parts.append(ai_part(key, items))
    total = min(LEVEL_MAX, max(0, sum(p["points"] for p in parts)))
    return {"level": total, "max": LEVEL_MAX, "parts": parts, "notes": notes,
            "weights": {**WEIGHTS, **AI_MAX}, "ai_strong": AI_STRONG}
