"""smbf_mod_money - the money module: income, return and "I turned $X into $Y" claims in a post, a screenshot or a history.

It applies the shared money-claims pack (rules/money-claims.json, byte for byte the family's pack, algorithm and golden
vectors in docs/shared-rules.md) to the text of a post, reads a screenshot of results with the shared screenshot checks
(smbf_guru_shot: metadata, editor traces, arithmetic, demo accounts, reuse; OCR through ``ctx`` or the text the agent read),
and looks at a history of stated monthly results the user pasted. A hard fact (numbers that do not reconcile, a screenshot
used before, a regulator warning the user found) lifts the confidence to 0.85 or more, exactly as the pack says; without one
the pack caps the confidence at 0.40 for one category and 0.70 for several.

Inputs: text, screenshots [{"file", "ocr_text", "claimed_date", "compare": [files]}] (or screenshot: "file"),
history [{"period": "YYYY-MM", "return_pct": number}], regulator_warning (true, or {"source": url}), location.
The answer is evidence and leads, never financial advice and never a statement that a person is a fraud.
"""
from __future__ import annotations

import smbf_guru_money as M
import smbf_guru_shot as SH
from smbf_mod_common import as_list, as_text, lead, no_input, result, sig

MODULE = "money"
SOURCE_VERSION = "1"
NOT_ADVICE = "Evidence and leads about a claim, never financial advice and never a statement about a person."
SHOT_HARD = {"SHOT_ARITHMETIC_MISMATCH": "ARITHMETIC_MISMATCH", "SHOT_REUSED": "REUSED_SCREENSHOT"}
MIN_HISTORY = 3
NO_LOSS_MONTHS = 6


def _history(rows, location):
    """Signals from a history of stated monthly results; the pack thresholds are the ones of the text check."""
    vals = []
    for r in rows:
        try:
            vals.append((str(r.get("period") or "?"), float(r.get("return_pct"))))
        except (TypeError, ValueError):
            continue
    if len(vals) < MIN_HISTORY:
        return [], {"months": len(vals)}, [f"a history needs at least {MIN_HISTORY} months with a number; {len(vals)} were usable"]
    th = M.load_pack()["thresholds"]
    mean = sum(v for _, v in vals) / len(vals) / 100.0
    out = []
    if mean > th["monthly_return_extreme"]:
        out.append(sig("MONEY_RETURN_EXTREME", 0.80, [f"{location}: {len(vals)} stated months average {mean:.0%} a month"], "the claim is flagged, not the person"))
    elif mean > th["monthly_return_implausible"]:
        out.append(sig("MONEY_RETURN_IMPLAUSIBLE", 0.60, [f"{location}: {len(vals)} stated months average {mean:.0%} a month"], "the claim is flagged, not the person"))
    if len(vals) >= NO_LOSS_MONTHS and all(v >= 0 for _, v in vals):
        out.append(sig("MONEY_NO_LOSING_MONTH", 0.35, [f"{location}: {len(vals)} stated months ({vals[0][0]} to {vals[-1][0]}), none with a loss"],
                       "real results have losing months; a clean run is a lead to ask for a statement, not proof"))
    return out, {"months": len(vals), "mean_monthly_return": round(mean, 4)}, []


def run(inputs: dict | None, ctx: dict | None = None) -> dict:
    inputs = inputs if isinstance(inputs, dict) else {}
    ctx = ctx or {}
    loc = str(inputs.get("location") or "post")
    text = as_text(inputs.get("text"))
    shots = as_list(inputs.get("screenshots"))
    if isinstance(inputs.get("screenshot"), str) and inputs["screenshot"]:
        shots = shots + [{"file": inputs["screenshot"]}]
    history = as_list(inputs.get("history"))
    if not (text or shots or history):
        return no_input(MODULE, "give the text of the post, a screenshot of the results or a history of monthly results",
                        {"source_version": SOURCE_VERSION, "not_advice": NOT_ADVICE})
    signals, leads, limits, data = [], [], [], {"source_version": SOURCE_VERSION, "not_advice": NOT_ADVICE}
    hard = []
    shot_rows = []
    for sh in shots:
        res = SH.analyze(str(sh.get("file") or ""), ocr_text=sh.get("ocr_text"), claimed_date=sh.get("claimed_date"),
                         compare=sh.get("compare") or (), ctx=ctx, use_exiftool=bool(ctx.get("exiftool")))
        signals += [sig(s["kind"], s["confidence"], s["evidence"], s.get("note") or "") for s in res.get("signals") or []]
        limits += res.get("limits") or []
        leads += [lead("reverse image search", p) for p in res.get("reverse_image_plan") or []]
        hard += [SHOT_HARD[s["kind"]] for s in res.get("signals") or [] if s["kind"] in SHOT_HARD]
        shot_rows.append({k: res.get(k) for k in ("file", "status", "sha256", "format", "checks")})
        if res.get("money"):
            data["money_from_screenshot"] = res["money"]
    if shot_rows:
        data["screenshots"] = shot_rows
    warn = inputs.get("regulator_warning")
    if warn:
        hard.append("REGULATOR_WARNING")
        src = warn.get("source") if isinstance(warn, dict) else None
        signals.append(sig("MONEY_REGULATOR_WARNING", 0.85, [f"{loc}: the user found the seller on a regulator warning list" + (f" ({src})" if src else "")],
                           "a hard fact supplied by the user, with its source"))
    pack_note = {"name": None, "version": None}
    if text:
        a = M.analyze(text, hard_facts=hard, location=loc)
        signals += [sig(s["kind"], s["confidence"], s["evidence"], s.get("note") or "") for s in a["signals"]]
        pack_note = a["pack"]
        data["money"] = {"ids": a["ids"], "categories": a["categories"], "confidence": a["confidence"], "absence": a["absence"],
                         "returns": [r["flag"] for r in a["returns"] if r["flag"]], "hard_facts": a["hard_facts"]}
        data["claim_drafts"] = [{"text": c["text"], "location": c["location"], "category": c["category"]} for c in M.draft_promises(text, location=loc)]
        data["verifiability_ladder"] = a["verifiability_ladder"]
        if a["hard_facts"]:
            signals.append(sig("MONEY_HARD_FACT", a["confidence"], [f"{loc}: {', '.join(a['hard_facts'])} with the claim: confidence {a['confidence']:.2f}"],
                               "a hard fact about the image or the seller lifts the confidence to 0.85 or more (the pack rule)"))
        if a["hits"] or a["returns"]:
            leads.append(lead("regulator and consumer-protection notices", str(a["regulator_leads"])))
    elif hard:
        pack = M.load_pack()
        pack_note = {"name": pack["name"], "version": pack["version"]}
    if history:
        hs, hd, hl = _history(history, loc)
        signals += hs
        data["history"] = hd
        limits += hl
    data["pack"] = {**pack_note, "sha256": M.pack_sha256()}
    leads.append(lead("ask for a third-party record", "; ".join(M.load_pack()["verifiability_ladder"][:3])))
    limits.append("pattern hits are leads, not a verdict about a person; this is not financial advice and nothing was bought, signed up for or clicked")
    return result(MODULE, "OK", signals, leads, limits, data)
