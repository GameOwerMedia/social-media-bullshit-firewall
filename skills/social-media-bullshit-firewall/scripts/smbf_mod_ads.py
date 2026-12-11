"""smbf_mod_ads - the ads module, THIN: two plain rules about advertising in a post, nothing more.

  HIDDEN_SPONSORSHIP  the post is about a product and carries the marks of a commercial deal (an affiliate code or link, a
                      brand tag, "link in bio", tracking parameters) but no disclosure (#ad, #sponsored, #gifted,
                      "paid partnership", "post sponsorowany", "wspolpraca reklamowa", or the platform's own label)
  AD_FAKE_URGENCY     a countdown, "only two left", or a timer that resets between two looks at the same page

Inputs: text, links [url], disclosed (true when the platform's paid-partnership label was seen), timer_observations
[{"captured": ISO time, "remaining_seconds": number}] (two or more looks at the same countdown).
The full advertising engine (celebrity deepfake ads, review rings, health promises) is SPBF: see the call_spbf module, which
stays asleep until SPBF is configured. This module reads text only and never opens a link.
"""
from __future__ import annotations

import datetime as dt
import re

from smbf_mod_common import as_list, as_text, combine, find, lead, no_input, quote, result, sig

MODULE = "ads"
SOURCE_VERSION = "1"
DISCLOSURE = re.compile(r"#ad\b|#sponsored|#gifted|#paidpartnership|#reklama\b|#współpraca|paid partnership|sponsored (?:post|by|content)|"
                        r"post sponsorowany|współpraca (?:reklamowa|płatna|z marka)|in partnership with|\bad\b:|\bgifted\b", re.I)
# a disclosure word that follows a negation ("not #ad", "no #ad", "not gifted", "isn't sponsored by", "not a paid partnership") is the opposite of a disclosure
NEGATED = re.compile(r"(?:\b(?:not|no|never|without)|n['\u2019]t)(?:\s+(?:an?|the|really|actually|even|just|being|been|is|was))*\s*$", re.I)
COMMERCIAL = (
    ("an affiliate or discount code", re.compile(r"\b(?:use|with|my) (?:the )?(?:code|promo|coupon)\b.{0,30}|\bcode:?\s?[A-Z0-9]{4,12}\b|\b\d{1,2}% off\b|kod rabatowy", re.I), 0.25),
    ("'link in bio' or 'link in comments'", re.compile(r"\blink in (?:my )?(?:bio|comments|profile)\b|\bswipe up\b|\bshop (?:now|the link)\b", re.I), 0.20),
    ("a brand tag next to praise", re.compile(r"@\w{3,30}.{0,60}\b(?:love|obsessed|game[- ]changer|can(?:'|’)t live without|best)\b|\b(?:love|obsessed with|game[- ]changer).{0,60}@\w{3,30}", re.I | re.S), 0.25),
)
AFFILIATE_PARAM = re.compile(r"[?&](?:ref|aff|affiliate|tag|subid|utm_[a-z]+|irclickid|clickid)=", re.I)
URGENCY = (
    ("a countdown clock", re.compile(r"\b\d{1,2}:\d{2}:\d{2}\b|\bends in \d+ ?(?:hours?|hrs?|minutes?|mins?)\b|\b(?:hurry|offer) ends (?:tonight|today|soon)\b", re.I), 0.30),
    ("'only N left'", re.compile(r"\bonly (?:\d+|one|two|three|four|five) (?:left|remaining|spots?|pieces?|units?)\b|\blast (?:\d+|few) (?:left|spots?|units?)\b|\bselling out fast\b", re.I), 0.30),
    ("'today only'", re.compile(r"\btoday only\b|\bflash sale\b|\blimited[- ]time (?:offer|deal)\b", re.I), 0.20),
)


def _disclosed(text: str) -> bool:
    """True when the text holds a disclosure word that no negation stands right in front of."""
    return any(not NEGATED.search(text[max(0, m.start() - 40):m.start()]) for m in DISCLOSURE.finditer(text))


def _time(x):
    try:
        t = dt.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def _timer_reset(obs):
    """True with the evidence when a later look shows MORE time left than an earlier one: the clock restarts."""
    rows = sorted(((_time(o.get("captured")), o.get("remaining_seconds")) for o in obs), key=lambda r: (r[0] is None, r[0]))
    rows = [(t, float(s)) for t, s in rows if t is not None and isinstance(s, (int, float)) and not isinstance(s, bool)]
    for (t0, s0), (t1, s1) in zip(rows, rows[1:]):
        elapsed = (t1 - t0).total_seconds()
        if elapsed >= 60 and s1 > s0 - elapsed + max(60.0, elapsed * 0.1):
            return f"timer: {int(s0)} s left at {t0.isoformat()}, {int(s1)} s left at {t1.isoformat()} ({int(elapsed)} s later): the clock restarted"
    return None


def run(inputs: dict | None, ctx: dict | None = None) -> dict:
    inputs = inputs if isinstance(inputs, dict) else {}
    text = as_text(inputs.get("text"))
    links = [x for x in (inputs.get("links") or []) if isinstance(x, str)]
    obs = as_list(inputs.get("timer_observations"))
    if not (text or links or obs):
        return no_input(MODULE, "give the text of the post, its links, or two looks at a countdown (timer_observations)", {"source_version": SOURCE_VERSION})
    signals = []
    disclosed = bool(inputs.get("disclosed")) or _disclosed(text)
    marks = []
    for name, rx, w in COMMERCIAL:
        h = find(rx, text, 1)
        if h:
            marks.append((f"{name}: '{quote(text, h[0][0], h[0][0] + len(h[0][1]))}'", w))
    tracked = [u for u in links + re.findall(r"https?://\S+", text) if AFFILIATE_PARAM.search(u)]
    if tracked:
        marks.append((f"{len(tracked)} link(s) with an affiliate or tracking parameter", 0.25))
    if marks and not disclosed:
        conf = max(0.3, min(0.7, 0.2 + combine(w for _, w in marks) * 0.9)) if len(marks) >= 2 else 0.3
        signals.append(sig("HIDDEN_SPONSORSHIP", conf, ["post: " + m for m, _ in marks] + ["post: no disclosure found (#ad, #sponsored, #gifted, paid partnership, post sponsorowany)"],
                           "a deal can be real without being paid; look for the platform's paid-partnership label before you conclude"))
    ug = []
    for name, rx, w in URGENCY:
        h = find(rx, text, 1)
        if h:
            ug.append((f"{name}: '{quote(text, h[0][0], h[0][0] + len(h[0][1]))}'", w))
    reset = _timer_reset(obs) if len(obs) >= 2 else None
    if reset:
        signals.append(sig("AD_FAKE_URGENCY", 0.70, [reset], "a clock that restarts is not counting down to anything"))
    elif ug:
        signals.append(sig("AD_FAKE_URGENCY", min(0.6, max(0.3, combine(w for _, w in ug))), ["post: " + m for m, _ in ug],
                           "urgency is normal in real sales too; one look cannot show that the deadline is fake: look again later"))
    leads = [lead("look at the page again", "open the page twice a few hours apart and note the clock (timer_observations)")] if ug and not reset else []
    limits = ["thin rules on purpose: the full analysis of ads (celebrity deepfake ads, fake reviews, health promises) is in SPBF, which SMBF only calls when it is configured",
              "nothing was fetched, clicked or bought"]
    return result(MODULE, "OK", signals, leads, limits, {"source_version": SOURCE_VERSION, "disclosure_found": disclosed})
