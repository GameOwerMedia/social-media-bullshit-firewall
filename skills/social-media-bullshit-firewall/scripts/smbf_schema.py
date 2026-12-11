"""smbf_schema - the SMBF report format (smbf.report/1) and its validator.

One report is one checked social media item (a post, thread, video or image) split into atomic
claims, plus evidence about the post and its accounts: AI-generation signals, bot, spam, repost and
cross-post signals, coordination, linked-domain infrastructure and opt-in public handle lookups.

Rules the validator enforces (docs/verdict-scale.md):
  - only FACT claims get a truth verdict; OPINION, PREDICTION, SATIRE and QUESTION get NOT_A_CLAIM,
    so an opinion is labelled as an opinion and never called false;
  - a decisive verdict needs at least one evidence link; HIGH confidence needs a PRIMARY source or
    two independent origins;
  - AI-generation signals are evidence with a confidence in [0, 1], never a verdict or a label; each one is
    marked modality 'text' or 'media' because the score treats AI text and AI media as separate parts;
  - no field may hold a poster's IP address: it is not public and SMBF never tries to get it;
  - a handle lookup must be opt-in and about a public handle;
  - a video teardown (rea-video, see smbf_teardown.py) is evidence: its signals carry a confidence in [0, 1] and never a
    verdict, and an online run must carry the warning that it needs the user's yes for that job;
  - an influencer rating (smbf_rating.py, smbf.rating/1, its own 0-100 risk scale) is about a public account only, every
    part with data names its source and retrieval date, a part without data is UNKNOWN (never zero), and an interpretive
    part is VERIFIED only by two judges of different model families.

The claim and verdict layout is adapted from the sibling Fake News Bullshit Firewall (FNBF), the
report.json next to report.md pattern from the AI Influencer Bullshit Firewall (AIBF); see NOTICE.md.
No code is imported from either. Standard library only.
"""
from __future__ import annotations

import datetime as dt
from urllib.parse import urlsplit

SCHEMA_VERSION = "smbf.report/1"
CLAIM_TYPES = ("FACT", "OPINION", "PREDICTION", "SATIRE", "QUESTION")
NOT_A_CLAIM = "NOT_A_CLAIM"
FACT_VERDICTS = ("TRUE", "MOSTLY_TRUE", "MIXED", "MISLEADING", "MOSTLY_FALSE", "FALSE", "UNVERIFIABLE", "UNREACHABLE")
DECISIVE = {"TRUE", "MOSTLY_TRUE", "MIXED", "MISLEADING", "MOSTLY_FALSE", "FALSE"}
CONFIDENCE = ("HIGH", "MEDIUM", "LOW")
SOURCE_TYPES = ("PRIMARY", "SECONDARY", "FACT_CHECK", "TERTIARY", "SOCIAL")
STANCES = ("SUPPORTS", "REFUTES", "CONTEXT", "NEUTRAL")
SUBJECT_TYPES = ("post", "thread", "video", "image", "article", "statement", "other")
MANIPULATION = {
    "OUT_OF_CONTEXT_QUOTE": "a real quote whose meaning changes without its context",
    "FABRICATED_QUOTE": "words the person never said",
    "FALSE_ATTRIBUTION": "a real statement or image credited to the wrong person or source",
    "RECYCLED_MEDIA": "an old photo or video presented as new",
    "FALSE_DATE": "a real event with a wrong date",
    "FALSE_PLACE": "a real event with a wrong place",
    "MANIPULATED_MEDIA": "edited, cropped or synthetic media presented as authentic",
    "CHERRY_PICKED_DATA": "a selected slice of data that reverses the overall picture",
    "MISLEADING_BASELINE": "a number without the base, period or comparison that gives it meaning",
    "IMPOSTER_ACCOUNT": "an account that imitates a person or organisation",
    "SATIRE_AS_NEWS": "satire spread as if it were a report",
}
ACCOUNT_KINDS = ("BOT_LIKE", "SPAM", "REPOST", "COPYPASTA", "CROSS_POST")
MODALITIES = ("text", "media")
COORD_KINDS = ("COORDINATED_TEXT", "COORDINATED_LINK", "BURST")
TEARDOWN_STATUS = ("OK", "SKIPPED", "FAILED", "NO_FILE")
CROSS_EXAM_STATUS = ("VERIFIED", "SINGLE_FAMILY", "UNVERIFIED")
SECRET_KEY_NAMES = {"api_key", "apikey", "key", "token", "secret", "authorization", "password"}
TEARDOWN_KINDS = ("AI_MEDIA", "TEMPLATE_MONTAGE", "REPEATED_SHOTS", "HOOK_ORDER", "REUSED_FOOTAGE")
FORBIDDEN_AI_KEYS = {"verdict", "label", "is_ai", "ai_generated", "is_fake"}
FORBIDDEN_KEYS = {"poster_ip", "author_ip", "user_ip", "account_ip", "ip_of_author", "poster_ip_address"}


def host_of(url: str) -> str:
    try:
        h = (urlsplit(url or "").hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def is_http_url(url) -> bool:
    if not isinstance(url, str):
        return False
    try:
        p = urlsplit(url)
        return p.scheme in ("http", "https") and bool(p.hostname)
    except ValueError:
        return False


def independent_origins(evidence) -> set:
    """Origins, not links: an explicit 'origin' wins, else the host of the URL."""
    out = set()
    for e in evidence or []:
        if isinstance(e, dict):
            o = e.get("origin") or host_of(e.get("url", ""))
            if o:
                out.add(str(o).lower())
    return out


def is_confidence(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and 0.0 <= float(x) <= 1.0


def _iter_keys(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield f"{path}.{k}", k
            yield from _iter_keys(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _iter_keys(v, f"{path}[{i}]")


def template(url=None, text=None, platform=None) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "subject": {"url": url, "platform": platform, "type": "post", "author_handle": None,
                    "published": None, "retrieved": dt.date.today().isoformat(), "language": None,
                    "text_excerpt": (text or "")[:500] or None},
        "claims": [], "ai_signals": [], "account_signals": [], "coordination": [],
        "domains": [], "handles": [], "media": [], "fetch": None, "red_flags": [], "limitations": [], "needs_human": True,
    }


def _check_ai(s, where, errs, require_modality=False):
    if not isinstance(s, dict) or not s.get("signal"):
        errs.append(f"{where}: each AI signal needs a 'signal'")
        return
    if not is_confidence(s.get("confidence")):
        errs.append(f"{where}: AI signal '{s.get('signal')}' needs a confidence between 0 and 1")
    mod = s.get("modality")
    if mod is None and require_modality:
        errs.append(f"{where}: AI signal '{s.get('signal')}' needs modality 'text' or 'media' (they are scored as separate parts)")
    elif mod is not None and mod not in MODALITIES:
        errs.append(f"{where}: modality must be one of {', '.join(MODALITIES)}")
    bad = FORBIDDEN_AI_KEYS & {str(k).lower() for k in s}
    if bad:
        errs.append(f"{where}: AI signals are evidence, never a verdict (remove {', '.join(sorted(bad))})")


ANSWER_GATE_SCHEMA = "smbf.answer_gate/1"
ANSWER_GATE_LABELS = ("SUPPORTED-BY-SPAN", "SINGLE-SOURCE", "UNSUPPORTED", "NON-FACTUAL", "CONTESTED")
ANSWER_GATE_JUDGES = ("none", "single-judge", "single-family", "cross-examination")


def _is_nonneg_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _check_answer_gate(ag) -> list:
    """The answer-gate block must say what was checked and must never pretend to be a cross-examination."""
    if not isinstance(ag, dict) or ag.get("schema") != ANSWER_GATE_SCHEMA:
        return [f"answer_gate.schema must be {ANSWER_GATE_SCHEMA}"]
    errs = []
    if ag.get("mode") not in ("mark", "remove"):
        errs.append("answer_gate.mode must be mark or remove")
    h = ag.get("header")
    if not isinstance(h, dict):
        errs.append("answer_gate.header must be an object")
    else:
        if not isinstance(h.get("labels"), dict) or any(not _is_nonneg_int(h["labels"].get(k)) for k in ANSWER_GATE_LABELS):
            errs.append("answer_gate.header.labels needs a count for each label: " + ", ".join(ANSWER_GATE_LABELS))
        if not str(h.get("entailment") or "").strip():
            errs.append("answer_gate.header.entailment is required: say whether entailment was checked")
        for k in ("sentences", "factual"):
            if not _is_nonneg_int(h.get(k)):
                errs.append(f"answer_gate.header.{k} must be a non-negative integer")
        if "unchecked_untagged" in h and not _is_nonneg_int(h["unchecked_untagged"]):
            errs.append("answer_gate.header.unchecked_untagged must be a non-negative integer")
        ffg = h.get("first_failing_gate")
        if not isinstance(ffg, dict) or any(not _is_nonneg_int(v) for v in ffg.values()):
            errs.append("answer_gate.header.first_failing_gate must be an object of non-negative integers")
    j = ag.get("judges")
    if not isinstance(j, dict) or j.get("mode") not in ANSWER_GATE_JUDGES:
        errs.append("answer_gate.judges.mode must be one of " + ", ".join(ANSWER_GATE_JUDGES))
    elif j["mode"] == "cross-examination" and (j.get("judges") != 2 or len(set(j.get("families") or [])) != 2):
        errs.append("answer_gate: a cross-examination needs two judges from two different model families")
    if not isinstance(ag.get("claims"), list) or not isinstance(ag.get("unbacked_verdicts"), list):
        errs.append("answer_gate needs claims and unbacked_verdicts lists")
    for path, key in _iter_keys(ag):
        if str(key).lower() in SECRET_KEY_NAMES:
            errs.append(f"answer_gate: {path} looks like a secret; keys never go into a report")
    return errs


def _check_cross_exam(ce) -> list:
    """The cross-examination block must never pretend to be a double verification."""
    if not isinstance(ce, dict) or ce.get("status") not in CROSS_EXAM_STATUS:
        return [f"cross_exam.status must be one of {', '.join(CROSS_EXAM_STATUS)}"]
    errs = []
    ok = ce["status"] == "VERIFIED"
    if ce.get("double_verification") is not ok:
        errs.append("cross_exam.double_verification must be true only for VERIFIED")
    if not str(ce.get("reason") or "").strip():
        errs.append("cross_exam.reason is required: say why the check is or is not a double verification")
    judges = ce.get("judges") if isinstance(ce.get("judges"), list) else []
    if ok:
        fams = {j.get("family") for j in judges if isinstance(j, dict) and j.get("family")}
        if len(judges) != 2 or len(fams) != 2 or not all(isinstance(j, dict) and j.get("answered") is True for j in judges):
            errs.append("cross_exam: VERIFIED needs two judges that both answered, from two different families")
    elif ce.get("claims"):
        errs.append("cross_exam: a check that is not VERIFIED must not show a comparison of claims")
    for path, key in _iter_keys(ce):
        if str(key).lower() in SECRET_KEY_NAMES:
            errs.append(f"cross_exam: {path} looks like a secret; keys never go into a report")
    return errs


def validate(report) -> list:
    """Return a list of human-readable errors; an empty list means the report is valid."""
    errs = []
    if not isinstance(report, dict):
        return ["report must be a JSON object"]
    if report.get("schema_version") != SCHEMA_VERSION:
        errs.append(f"schema_version must be {SCHEMA_VERSION}")
    subj = report.get("subject")
    if not isinstance(subj, dict) or not (subj.get("url") or subj.get("title") or subj.get("text_excerpt")):
        errs.append("subject needs url, title or text_excerpt")
    elif subj.get("type") and subj["type"] not in SUBJECT_TYPES:
        errs.append(f"subject.type must be one of {', '.join(SUBJECT_TYPES)}")
    claims = report.get("claims")
    if not isinstance(claims, list):
        errs.append("claims must be a list")
        claims = []
    seen = set()
    for i, c in enumerate(claims):
        where = f"claims[{i}]"
        if not isinstance(c, dict):
            errs.append(f"{where}: must be an object")
            continue
        cid = c.get("id")
        if not isinstance(cid, str) or not cid:
            errs.append(f"{where}: id missing")
        elif cid in seen:
            errs.append(f"{where}: duplicate id {cid}")
        else:
            seen.add(cid)
            where = f"claim {cid}"
        if not isinstance(c.get("text"), str) or not c["text"].strip():
            errs.append(f"{where}: text missing")
        ct, v = c.get("claim_type"), c.get("verdict")
        if ct not in CLAIM_TYPES:
            errs.append(f"{where}: claim_type must be one of {', '.join(CLAIM_TYPES)}")
            continue
        if ct != "FACT":
            if v != NOT_A_CLAIM:
                errs.append(f"{where}: a {ct} claim is labelled, not judged: verdict must be {NOT_A_CLAIM}")
        elif v not in FACT_VERDICTS:
            errs.append(f"{where}: a FACT claim needs one of {', '.join(FACT_VERDICTS)}")
        if c.get("centrality", 1) not in (1, 2, 3):
            errs.append(f"{where}: centrality must be 1, 2 or 3")
        conf = c.get("confidence")
        if ct == "FACT" and conf not in CONFIDENCE:
            errs.append(f"{where}: confidence must be one of {', '.join(CONFIDENCE)}")
        ev = c.get("evidence") or []
        if not isinstance(ev, list):
            errs.append(f"{where}: evidence must be a list")
            ev = []
        for j, e in enumerate(ev):
            if not isinstance(e, dict) or not is_http_url(e.get("url")):
                errs.append(f"{where}: evidence[{j}] needs an http(s) url")
                continue
            if e.get("source_type") not in SOURCE_TYPES:
                errs.append(f"{where}: evidence[{j}].source_type must be one of {', '.join(SOURCE_TYPES)}")
            if e.get("stance") not in STANCES:
                errs.append(f"{where}: evidence[{j}].stance must be one of {', '.join(STANCES)}")
        if ct == "FACT" and v in DECISIVE and not ev:
            errs.append(f"{where}: verdict {v} needs at least one evidence link")
        if ct == "FACT" and conf == "HIGH":
            primary = any(isinstance(e, dict) and e.get("source_type") == "PRIMARY" for e in ev)
            if not primary and len(independent_origins(ev)) < 2:
                errs.append(f"{where}: HIGH confidence needs a PRIMARY source or two independent origins")
        for code in c.get("manipulation") or []:
            if code not in MANIPULATION:
                errs.append(f"{where}: unknown manipulation code {code}")
        for k, s in enumerate(c.get("ai_signals") or []):
            _check_ai(s, f"{where} ai_signals[{k}]", errs)
    for k, s in enumerate(report.get("ai_signals") or []):
        _check_ai(s, f"ai_signals[{k}]", errs, True)
    for k, s in enumerate(report.get("account_signals") or []):
        if not isinstance(s, dict) or s.get("kind") not in ACCOUNT_KINDS:
            errs.append(f"account_signals[{k}]: kind must be one of {', '.join(ACCOUNT_KINDS)}")
        elif not is_confidence(s.get("confidence")):
            errs.append(f"account_signals[{k}]: confidence must be between 0 and 1")
    for k, s in enumerate(report.get("coordination") or []):
        if not isinstance(s, dict) or s.get("kind") not in COORD_KINDS:
            errs.append(f"coordination[{k}]: kind must be one of {', '.join(COORD_KINDS)}")
            continue
        if not is_confidence(s.get("confidence")):
            errs.append(f"coordination[{k}]: confidence must be between 0 and 1")
        if not isinstance(s.get("members"), list) or len(s["members"]) < 2:
            errs.append(f"coordination[{k}]: needs at least two members")
    for k, h in enumerate(report.get("handles") or []):
        if not isinstance(h, dict) or not h.get("handle"):
            errs.append(f"handles[{k}]: handle missing")
        elif h.get("opt_in") is not True or h.get("public") is not True:
            errs.append(f"handles[{k}]: a handle lookup must be opt_in: true and public: true")
    fetch = report.get("fetch")
    if fetch is not None and (not isinstance(fetch, dict) or not isinstance(fetch.get("stealth"), bool) or not fetch.get("backend")):
        errs.append("fetch needs stealth (true or false) and backend: the report must say plainly whether stealth was on")
    media = report.get("media")
    if media is not None and (not isinstance(media, list) or any(not isinstance(x, dict) or not x.get("file") for x in media)):
        errs.append("media must be a list of objects with a file name")
    vt = report.get("video_teardown")
    if vt is not None:
        if not isinstance(vt, dict) or vt.get("status") not in TEARDOWN_STATUS:
            errs.append(f"video_teardown.status must be one of {', '.join(TEARDOWN_STATUS)}")
        else:
            if not isinstance(vt.get("online"), bool):
                errs.append("video_teardown.online must be true or false: the report must say plainly whether the teardown ran online")
            elif vt["online"] and not vt.get("warnings"):
                errs.append("video_teardown ran online: it needs a warning that this requires the user's yes for that job")
            for k, s in enumerate(vt.get("signals") or []):
                where = f"video_teardown.signals[{k}]"
                if not isinstance(s, dict) or not s.get("signal"):
                    errs.append(f"{where}: needs a 'signal'")
                    continue
                if not is_confidence(s.get("confidence")):
                    errs.append(f"{where}: confidence must be between 0 and 1")
                if s.get("kind") not in TEARDOWN_KINDS:
                    errs.append(f"{where}: kind must be one of {', '.join(TEARDOWN_KINDS)}")
                bad = FORBIDDEN_AI_KEYS & {str(x).lower() for x in s}
                if bad:
                    errs.append(f"{where}: teardown signals are evidence, never a verdict (remove {', '.join(sorted(bad))})")
    ir = report.get("influencer_rating")
    if ir is not None:
        import smbf_rating  # lazy: smbf_rating imports this module
        errs += smbf_rating.validate(ir)
    ce = report.get("cross_exam")
    if ce is not None:
        errs += _check_cross_exam(ce)
    ag = report.get("answer_gate")
    if ag is not None:
        errs += _check_answer_gate(ag)
    for path, key in _iter_keys(report):
        if str(key).lower() in FORBIDDEN_KEYS:
            errs.append(f"{path}: SMBF never stores a poster's IP address (it is not public and is not collected)")
    return errs
