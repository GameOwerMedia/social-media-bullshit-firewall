"""smbf_mod_youtube - the youtube module: does the video deliver what its title promises, and is a sponsor read hidden?

Inputs: title, transcript (text, or a list of {"start": seconds, "text"}), description, channel, url, and optionally the answer of
a fetch function in ``ctx["youtube_fetch"](url)``. The module itself opens no connection and starts no program. When only a URL
is given and the host passes a fetch function (smbf.py does: smbf_reach, which runs yt-dlp with --skip-download and
--ignore-config, no cookies, no login, no proxy, a capped output, found by absolute path and never installed), the title,
description and captions come from it; without yt-dlp the answer is SKIPPED, with a sign-in wall or a bot check BLOCKED_BY_SITE
(paste the title and the transcript). Thumbnail text (OCR) is planned for a later release.

Signals: CLICKBAIT_PATTERN (patterns in the title, up to 0.4), CLICKBAIT_GAP (a concrete promise in the title that the
transcript does not deliver, at most 0.7 from the same evidence), HIDDEN_SPONSOR_READ (commercial cues in the voice-over or the
description with no disclosure). It also drafts FACT claims from the transcript with their timestamps for the claims pipeline
(researched: false). Leads, never a verdict about a channel or a person.
"""
from __future__ import annotations

import re

import smbf_claims
from smbf_mod_common import as_list, as_text, combine, find, lead, no_input, quote, result, sig

MODULE = "youtube"
SOURCE_VERSION = "1"
MIN_TRANSCRIPT_WORDS = 120
GAP_MAX = 0.70
BLOCKED_CODES = ("LOGIN_REQUIRED", "PLATFORM_BLOCKED")
STOP = set("this that with from your have what when will they them then than into about over just like more most some very much make made does only also been were here there their would could should after before".split())
TITLE_PATTERNS = (
    ("ALL-CAPS words", re.compile(r"(?:\b[A-Z]{4,}\b.*){2,}"), 0.15),
    ("stacked punctuation", re.compile(r"[!?]{2,}|\?!|!\?"), 0.15),
    ("a curiosity-gap phrase", re.compile(r"\b(?:you won(?:'|’)t believe|shocking|what happens next|gone wrong|they don(?:'|’)t want you to know|"
                                          r"nobody(?: is)? talking about|this one (?:trick|thing)|blow your mind|doctors hate|the truth about)\b", re.I), 0.25),
    ("a bait claim about the video itself", re.compile(r"\(not clickbait\)|before it(?:'|’)s (?:deleted|banned)|watch before|\bbanned\b|\bexposed\b", re.I), 0.20),
)
COUNT_PROMISE = re.compile(r"\b(\d{1,2})\s+(?:ways|tips|things|reasons|secrets|steps|mistakes|rules|tricks|hacks|lessons|ideas)\b", re.I)
ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth")
NUMBERED = re.compile(r"\b(?:number|tip|step|reason|secret|mistake|rule|trick|hack|lesson|idea)\s+(\d{1,2})\b|#(\d{1,2})\b", re.I)
DISCLOSURE = re.compile(r"\bsponsor(?:ed|ship)?\b|\bpaid (?:promotion|partnership)\b|\bincludes paid promotion\b|\b#ad\b|\bin partnership with\b|\bthanks to .{0,40} for (?:sponsoring|supporting)\b|"
                        r"\baffiliate (?:link|disclosure)s?\b|\bi (?:may |will )?(?:earn|get) a (?:small )?commission\b|\bmaterial sponsorowany\b|\bwspółpraca reklamowa\b|\breklama\b", re.I)
COMMERCIAL = (
    ("a discount or promo code", re.compile(r"\b(?:use|with|my) (?:the )?(?:code|promo code|discount code)\b|\b\d{1,2}% off\b", re.I), 0.25),
    ("'link in the description'", re.compile(r"\blink (?:is )?(?:in|below in) the (?:description|comments)\b|\b(?:click|tap) the link\b|\blink below\b", re.I), 0.20),
    ("a push to sign up or try a product", re.compile(r"\b(?:sign up|get started|try it|download it|grab (?:it|yours)) (?:for free|today|now|here)\b", re.I), 0.15),
    ("a product named as 'my favourite'", re.compile(r"\bmy (?:favou?rite|go-to) (?:app|tool|brand|product|service|platform)\b|\bi(?:'|’)ve been using\b", re.I), 0.15),
)


def _clock(sec):
    sec = max(0, int(sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def _segments(transcript):
    """[(start seconds or None, text)] from a string or a list of segments."""
    if isinstance(transcript, str):
        return [(None, ln.strip()) for ln in transcript.splitlines() if ln.strip()]
    out = []
    for s in as_list(transcript):
        t = as_text(s.get("text")).strip()
        st = s.get("start")
        if t:
            out.append((float(st) if isinstance(st, (int, float)) and not isinstance(st, bool) else None, t))
    return out


def _unwrap(block: str) -> str:
    """The text inside a delimited untrusted block of smbf_reach (the tag is a hash, so the text cannot close it)."""
    m = re.match(r"<<<UNTRUSTED-CONTENT (\w+) [^>\n]*>>>\n(.*)\n<<<END-UNTRUSTED-CONTENT \1>>>\s*$", block or "", re.S)
    return m.group(2) if m else ""


def from_reach(env: dict) -> dict:
    """Title, description and captions from a smbf_reach youtube envelope, or the reason there are none."""
    st = env.get("status")
    if st == "OK":
        item = next((i for i in env.get("items") or [] if i.get("kind") == "youtube_video"), {})
        d = item.get("data") or {}
        body = {c.get("kind"): _unwrap(c.get("block")) for c in env.get("content") or [] if isinstance(c, dict)}
        return {"status": "OK", "title": str(d.get("title") or ""), "channel": str(d.get("channel") or d.get("uploader") or ""),
                "description": body.get("youtube_description", ""), "transcript": body.get("youtube_captions", ""),
                "captions": bool(body.get("youtube_captions")), "notes": [str(n) for n in env.get("notes") or []]}
    if st in BLOCKED_CODES:
        return {"status": "BLOCKED_BY_SITE", "reason": (env.get("error") or {}).get("message") or "the video is not public"}
    if st == "TOOL_MISSING":
        return {"status": "SKIPPED", "reason": "yt-dlp was not found; install it yourself or paste the title and the transcript"}
    return {"status": "FAILED", "reason": f"the reader answered {st}: " + str((env.get("error") or {}).get("message") or "")[:200]}


def _clickbait(title):
    hits = [(n, w) for n, rx, w in TITLE_PATTERNS if rx.search(title)]
    if not hits:
        return None
    return sig("CLICKBAIT_PATTERN", min(0.4, max(0.2, combine(w for _, w in hits))), [f"title: {n}: '{title[:100]}'" for n, _ in hits],
               "a title style, not a lie: many honest videos use it")


def _gap(title, text):
    words = text.split()
    if len(words) < MIN_TRANSCRIPT_WORDS:
        return None, f"the transcript has {len(words)} words (under {MIN_TRANSCRIPT_WORDS}): the delivery of the title's promise was not checked"
    low = text.lower()
    terms = sorted({w for w in re.findall(r"[a-z]{4,}", title.lower()) if w not in STOP})
    present = [t for t in terms if t[:5] in low]
    coverage = len(present) / len(terms) if terms else 1.0
    conf, ev = 0.0, []
    if len(terms) >= 2 and coverage < 0.35:
        conf += 0.5
        ev.append(f"title words found in the transcript: {len(present)} of {len(terms)} ({coverage:.0%})")
    m = COUNT_PROMISE.search(title)
    if m:
        n = int(m.group(1))
        ords = {o for o in ORDINALS if re.search(r"\b" + o + r"\b", low)}
        nums = {int(a or b) for a, b in NUMBERED.findall(text)}
        delivered = max(len(ords), len(nums))
        if n >= 3 and delivered < max(2, int(n * 0.6)):
            conf += 0.2
            ev.append(f"the title promises {n} items; the transcript marks {delivered} (ordinals or numbers)")
    if not ev:
        return None, None
    return sig("CLICKBAIT_GAP", min(GAP_MAX, conf), ["title: '" + title[:100] + "'"] + ev,
               "the transcript may be partial or auto-generated: check the video before you conclude"), None


def _sponsor(segments, description):
    pool = [(st, t) for st, t in segments] + [(None, ln) for ln in as_text(description).splitlines() if ln.strip()]
    whole = "\n".join(t for _, t in pool)
    if DISCLOSURE.search(whole):
        return None
    cues = []
    for name, rx, w in COMMERCIAL:
        for st, t in pool:
            h = find(rx, t, 1)
            if h:
                where = _clock(st) if st is not None else "text"
                cues.append((f"{where}: {name}: '{quote(t, h[0][0], h[0][0] + len(h[0][1]))}'", w))
                break
    if len(cues) < 2:
        return None
    return sig("HIDDEN_SPONSOR_READ", 0.5 if len(cues) >= 3 else 0.3, [c for c, _ in cues] + ["no disclosure (sponsored, paid promotion, #ad, affiliate commission) found in the voice-over or the description"],
               "a sponsor read can be unpaid; check the platform's paid-promotion label before you conclude")


def _drafts(segments):
    if not segments:
        return []
    text = "\n".join(t for _, t in segments)
    out = []
    for c in smbf_claims.candidates(text)["candidates"]:
        if c.get("type_guess") != "FACT":
            continue
        probe = c["text"][:30]
        st = next((s for s, t in segments if probe in t), None)
        out.append({"text": c["text"], "claim_type": "FACT", "researched": False, "timestamp": _clock(st) if st is not None else None,
                    "start_s": st, "hints": c.get("hints") or []})
        if len(out) >= 20:
            break
    return out


def run(inputs: dict | None, ctx: dict | None = None) -> dict:
    inputs = inputs if isinstance(inputs, dict) else {}
    ctx = ctx or {}
    url = as_text(inputs.get("url"), 2048)
    title, desc = as_text(inputs.get("title"), 500), as_text(inputs.get("description"), 20000)
    transcript = inputs.get("transcript")
    notes = []
    if url and not (title or transcript):
        fn = ctx.get("youtube_fetch")
        if not callable(fn):
            return result(MODULE, "SKIPPED", leads=[lead("paste the title and the transcript", "open the video yourself, copy the title and the transcript, and give them to this module")],
                          limits=["no reader was given: nothing was fetched (the module opens no connection itself). Run smbf.py youtube --url, which uses yt-dlp with --skip-download, or paste the title and the transcript"],
                          data={"source_version": SOURCE_VERSION})
        got = from_reach(fn(url))
        if got["status"] != "OK":
            return result(MODULE, got["status"], leads=[lead("paste the title and the transcript", "the video could not be read here; paste its title and transcript")],
                          limits=[got["reason"]], data={"source_version": SOURCE_VERSION})
        title, desc, transcript = got["title"], got["description"], got["transcript"]
        notes += got["notes"]
        if not got["captions"]:
            notes.append("the video has no caption file in the requested language: the transcript checks were skipped")
    segments = _segments(transcript)
    if not (title or segments or desc):
        return no_input(MODULE, "give the title and the transcript of the video (or a URL when the host can read it)", {"source_version": SOURCE_VERSION})
    signals, limits = [], list(notes)
    if title:
        s = _clickbait(title)
        if s:
            signals.append(s)
    text = "\n".join(t for _, t in segments)
    if title and segments:
        s, why = _gap(title, text)
        if s:
            signals.append(s)
        if why:
            limits.append(why)
    elif title and not segments:
        limits.append("no transcript: the delivery of the title's promise was not checked")
    if segments or desc:
        s = _sponsor(segments, desc)
        if s:
            signals.append(s)
    drafts = _drafts(segments)
    limits += ["thumbnail text (OCR) is planned for a later release and was not read",
               "leads, not a verdict about the channel: nothing was downloaded except, with a reader, the public metadata and captions"]
    data = {"source_version": SOURCE_VERSION, "title": title[:200] or None, "transcript_words": len(text.split()), "claim_drafts": drafts}
    return result(MODULE, "OK", signals, [], limits, data)
