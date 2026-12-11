"""smbf_signals - evidence about a post and its accounts, never a verdict.

  ai_text_signals(text)     stylometric hints that a text may be machine-written
  media_signals(meta)       C2PA manifests and EXIF/XMP fields (JSON from c2patool or exiftool)
  spam_signals(text)        bait, giveaway, shortener and hashtag-stuffing patterns
  account_signals(account)  bot-like patterns in public profile numbers
  repost_signals(posts)     reposts, copypasta, cross-posts and coordinated posting

Every signal carries a confidence in [0, 1] and its evidence. A detector result is a hypothesis
that a person reads; it is never a verdict, and the absence of a signal proves nothing. Standard
library only, offline.
"""
from __future__ import annotations

import datetime as dt
import math
import re
from urllib.parse import urlsplit

NOTE = "heuristic: evidence with a confidence, not a verdict"
AI_PHRASES = (
    "as an ai language model", "as a large language model", "delve into", "it's important to note",
    "it is important to note", "in today's fast-paced", "a testament to", "navigating the complexities",
    "unlock the power", "rich tapestry", "game-changer", "in conclusion,", "i hope this helps",
    "jako model j\u0119zykowy", "warto zauwa\u017cy\u0107, \u017ce", "w dzisiejszym dynamicznym",
)
BOILERPLATE = ("as an ai language model", "regenerate response", "i cannot fulfill that request", "as of my last knowledge update")
GEN_TOOLS = ("dall-e", "dall\u00b7e", "midjourney", "stable diffusion", "stablediffusion", "firefly", "imagen", "sora",
             "runway", "flux", "ideogram", "leonardo", "gpt-4o", "chatgpt", "gemini", "kling", "veo", "pika", "grok")
SHORTENERS = ("bit.ly", "tinyurl.com", "goo.gl", "ow.ly", "is.gd", "cutt.ly", "shorturl.at", "buff.ly", "rebrand.ly", "t.ly", "tiny.cc")
SPAM_RX = re.compile(r"(giveaway|airdrop|free crypto|double your|send \d+(?:\.\d+)? ?(?:btc|eth)|dm me|link in (?:my )?bio|"
                     r"comment [\"']?\w+[\"']? (?:and|&) i'?ll|napisz w komentarzu|link w bio|wy\u015bl\u0119 ci)", re.I)
URL_RX = re.compile(r"https?://[^\s<>\"')\]]+", re.I)


def _sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if len(s.split()) >= 3]


def _ai_text_signals_raw(text: str) -> list:
    out, low = [], (text or "").lower()
    boiler = [p for p in BOILERPLATE if p in low]
    if boiler:
        out.append({"signal": "leftover chatbot boilerplate", "confidence": 0.8, "evidence": boiler, "tool": "smbf heuristic", "note": NOTE})
    hits = [p for p in AI_PHRASES if p in low and p not in boiler]
    if hits:
        out.append({"signal": "stock LLM phrasing", "confidence": round(min(0.6, 0.2 + 0.1 * len(hits)), 2),
                    "evidence": hits[:6], "tool": "smbf heuristic", "note": NOTE})
    sents = _sentences(text)
    if len(sents) >= 5:
        lens = [len(s.split()) for s in sents]
        mean = sum(lens) / len(lens)
        cv = math.sqrt(sum((x - mean) ** 2 for x in lens) / len(lens)) / mean if mean else 1.0
        if cv < 0.2:
            out.append({"signal": "very uniform sentence length", "confidence": 0.15,
                        "evidence": [f"coefficient of variation {cv:.2f} over {len(sents)} sentences"], "tool": "smbf heuristic", "note": NOTE})
    words = len((text or "").split())
    dashes = (text or "").count("\u2014")
    if words >= 40 and dashes / words > 0.02:
        out.append({"signal": "high em-dash density", "confidence": 0.1,
                    "evidence": [f"{dashes} em dashes in {words} words"], "tool": "smbf heuristic", "note": NOTE})
    return out


def _flatten(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _flatten(v, f"{prefix}.{k}" if prefix else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _flatten(v, f"{prefix}[{i}]")
    else:
        yield prefix, str(obj)


def _media_signals_raw(meta) -> list:
    """meta: parsed JSON from c2patool (manifest store) or exiftool -json. Read as data only."""
    out = []
    items = list(_flatten(meta or {}))
    c2pa = [f"{k}={v[:80]}" for k, v in items if "trainedalgorithmicmedia" in v.lower().replace(" ", "")]
    if c2pa:
        out.append({"signal": "C2PA manifest declares AI-generated content (digitalSourceType trainedAlgorithmicMedia)",
                    "confidence": 0.9, "evidence": c2pa[:4], "tool": "c2patool output",
                    "note": "declared by the file's own manifest; manifests can be stripped, and a missing manifest proves nothing"})
    gen = [f"{k}={v[:80]}" for k, v in items
           if re.search(r"(software|creatortool|claim_generator|softwareagent|generator|tool)", k, re.I)
           and any(_has_word(v, t) for t in GEN_TOOLS)]
    if gen:
        out.append({"signal": "metadata names a generative tool", "confidence": 0.6, "evidence": gen[:4],
                    "tool": "c2patool or exiftool output", "note": "metadata is easy to edit; " + NOTE})
    return out


def spam_signals(text: str) -> list:
    t = text or ""
    ev = sorted({m.group(0)[:60] for m in SPAM_RX.finditer(t)})
    hosts = [(urlsplit(u).hostname or "").lower() for u in URL_RX.findall(t)]
    short = sorted({h for h in hosts if h.removeprefix("www.") in SHORTENERS})
    tags = re.findall(r"(?<![\w#])#\w+", t)
    conf = 0.0
    if ev:
        conf += 0.3 + 0.1 * (len(ev) - 1)
        ev = [f"bait: {e}" for e in ev]
    if short:
        conf += 0.2
        ev.append("link shortener: " + ", ".join(short))
    if len(tags) >= 8:
        conf += 0.2
        ev.append(f"{len(tags)} hashtags")
    if not ev:
        return []
    return [{"kind": "SPAM", "confidence": round(min(0.8, conf), 2), "evidence": ev, "note": NOTE}]


def account_signals(acc: dict) -> list:
    """acc: public profile numbers read by the agent or the user (no login)."""
    if not isinstance(acc, dict):
        return []
    parts = []
    ppd = acc.get("posts_per_day")
    if isinstance(ppd, (int, float)) and ppd >= 72:
        parts.append((0.7 if ppd >= 144 else 0.5, f"{ppd} posts per day"))
    age, posts = acc.get("account_age_days"), acc.get("posts")
    if isinstance(age, (int, float)) and isinstance(posts, (int, float)) and age < 30 and posts > 500:
        parts.append((0.4, f"{posts} posts from an account {age} days old"))
    handle = str(acc.get("handle") or "")
    if re.search(r"\d{6,}$", handle):
        parts.append((0.2, "handle ends in a long run of digits (a common default pattern)"))
    if acc.get("default_avatar") is True:
        parts.append((0.15, "default avatar"))
    fol, fing = acc.get("followers"), acc.get("following")
    if isinstance(fol, (int, float)) and isinstance(fing, (int, float)) and fing >= 1000 and fing >= 20 * max(fol, 1):
        parts.append((0.25, f"follows {fing}, followed by {fol}"))
    if not parts:
        return []
    keep = 1.0
    for c, _ in parts:
        keep *= 1 - c
    return [{"kind": "BOT_LIKE", "confidence": round(min(0.9, 1 - keep), 2), "evidence": [e for _, e in parts],
             "handle": handle or None, "note": "bot-like patterns, not proof of automation; many real people match some"}]


def _norm_words(text):
    t = URL_RX.sub(" ", (text or "").lower())
    t = re.sub(r"[@#]\w+", " ", t)
    return re.findall(r"[a-z0-9\u00c0-\u017f]+", t)


def shingles(text, k=4) -> set:
    w = _norm_words(text)
    if len(w) < k:
        return {tuple(w)} if w else set()
    return {tuple(w[i:i + k]) for i in range(len(w) - k + 1)}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _time(p):
    try:
        t = dt.datetime.fromisoformat(str(p.get("time")).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def duplicate_groups(posts, threshold=0.7) -> list:
    sh = [shingles(p.get("text", "")) for p in posts]
    parent = list(range(len(posts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(posts)):
        for j in range(i + 1, len(posts)):
            if jaccard(sh[i], sh[j]) >= threshold:
                parent[find(i)] = find(j)
    groups = {}
    for i in range(len(posts)):
        groups.setdefault(find(i), []).append(i)
    return [g for g in groups.values() if len(g) >= 2]


def _member(p):
    return f"{p.get('platform', '?')}:@{p.get('handle', '?')}:{p.get('id', '?')}"


def _account(p) -> str:
    """The canonical handle of a post: surrounding whitespace stripped, one leading '@' dropped, case folded. Accounts
    are compared by this, so 'Alice', ' alice ' and '@ALICE' are one account."""
    h = p.get("handle")
    h = ("" if h is None else str(h)).strip()
    return (h[1:] if h.startswith("@") else h).casefold()


def _densest_burst(ps, minutes, min_posts):
    """The densest run of timed posts from this near-identical group that fits in `minutes`, with at least `min_posts`
    posts from at least two accounts; None when there is no such run."""
    timed = sorted(((t, p) for t, p in ((_time(p), p) for p in ps) if t), key=lambda tp: tp[0])
    best = None
    for i, (t0, _) in enumerate(timed):
        run = [p for t, p in timed[i:] if (t - t0).total_seconds() <= minutes * 60]
        if len(run) >= min_posts and len({_account(p) for p in run}) >= 2 and (best is None or len(run) > len(best)):
            best = run
    return best


def repost_signals(posts, threshold=0.7, window_hours=6.0, min_coord=3, burst_minutes=30.0, burst_posts=4) -> dict:
    """posts: [{id, platform, handle, time (ISO), text, links?}] collected from public pages.

    BURST: at least `burst_posts` near-identical posts from two or more accounts inside `burst_minutes`. It is a
    coordination lead like COORDINATED_TEXT and is emitted next to it (a burst of three posts stays a plain
    COORDINATED_TEXT or REPOST)."""
    posts = [p for p in posts or [] if isinstance(p, dict)]
    account, coord = [], []
    for g in duplicate_groups(posts, threshold):
        ps = [posts[i] for i in g]
        handles = {_account(p) for p in ps}
        platforms = {p.get("platform") for p in ps}
        times = sorted(t for t in (_time(p) for p in ps) if t)
        members = [_member(p) for p in sorted(ps, key=lambda p: (_time(p) is None, _time(p) or dt.datetime.min.replace(tzinfo=dt.timezone.utc)))]
        if len(handles) == 1 and len(platforms) > 1:
            account.append({"kind": "CROSS_POST", "confidence": 0.9, "members": members,
                            "evidence": [f"same text by @{next(iter(handles))} on {', '.join(sorted(map(str, platforms)))}"],
                            "note": "cross-posting by the same account is normal; it matters for counting reach and origins"})
            continue
        if len(handles) < 2:
            continue
        kind = "COPYPASTA" if len(handles) >= 3 else "REPOST"
        account.append({"kind": kind, "confidence": 0.8, "members": members,
                        "evidence": [f"near-identical text from {len(handles)} accounts", f"earliest seen: {members[0]}"],
                        "note": "earliest seen is not necessarily the origin"})
        if len(handles) >= min_coord and len(times) >= 2:
            span = (times[-1] - times[0]).total_seconds() / 3600
            if span <= window_hours:
                coord.append({"kind": "COORDINATED_TEXT", "members": members,
                              "confidence": round(min(0.9, 0.3 + 0.1 * len(handles)), 2),
                              "evidence": [f"{len(handles)} accounts posted near-identical text within {span:.1f} h"],
                              "note": "a lead for a person to review, not proof of a campaign"})
        burst = _densest_burst(ps, burst_minutes, burst_posts)
        if burst:
            bt = sorted(t for t in (_time(p) for p in burst) if t)
            bh = {_account(p) for p in burst}
            coord.append({"kind": "BURST", "members": [_member(p) for p in sorted(burst, key=lambda p: _time(p))],
                          "confidence": round(min(0.8, 0.3 + 0.1 * len(burst)), 2),
                          "evidence": [f"{len(burst)} near-identical posts from {len(bh)} accounts within "
                                       f"{(bt[-1] - bt[0]).total_seconds() / 60:.0f} min"],
                          "note": "a lead for a person to review, not proof of a campaign; a real event can make many people post at once"})
    by_link = {}
    for p in posts:
        for u in set(p.get("links") or []) | set(URL_RX.findall(p.get("text", ""))):
            key = u.split("?")[0].rstrip("/").lower()
            by_link.setdefault(key, []).append(p)
    for link, ps in sorted(by_link.items()):
        handles = {_account(p) for p in ps}
        times = sorted(t for t in (_time(p) for p in ps) if t)
        if len(handles) >= min_coord and len(times) >= 2 and (times[-1] - times[0]).total_seconds() / 3600 <= window_hours:
            coord.append({"kind": "COORDINATED_LINK", "members": [_member(p) for p in ps],
                          "confidence": round(min(0.7, 0.2 + 0.1 * len(handles)), 2),
                          "evidence": [f"{len(handles)} accounts shared {link} within {window_hours:g} h"],
                          "note": "a lead for a person to review, not proof of a campaign"})
    return {"account_signals": account, "coordination": coord}


def _has_word(value: str, term: str) -> bool:
    """Whole-word match, so 'veo' or 'flux' do not fire inside longer words."""
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", value.lower()) is not None


def ai_text_signals(text: str) -> list:
    """AI-generation signals of the TEXT: evidence with a confidence. Scored apart from media (smbf_score)."""
    return [dict(s, modality="text") for s in _ai_text_signals_raw(text)]


def media_signals(meta) -> list:
    """AI-generation signals of IMAGES, VIDEO or AUDIO from c2patool or exiftool JSON. Scored apart from text."""
    return [dict(s, modality="media") for s in _media_signals_raw(meta)]
