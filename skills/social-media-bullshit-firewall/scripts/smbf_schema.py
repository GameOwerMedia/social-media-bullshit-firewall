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

# Modules (smbf_modules.py, docs/modules.md): optional top-level "modules" of a report; no "modules" means the old behaviour.
RELEASE = "0.3.0"
MODULE_NAMES = ("money", "trend", "career", "ads", "reviews", "call_spbf", "catfish", "youtube", "guru", "deepfake")
MODULE_STATUS = ("OK", "SKIPPED", "BLOCKED_BY_SITE", "NO_INPUT", "FAILED")
_MONEY_KINDS = ("MONEY_INCOME_CLAIM", "MONEY_GUARANTEE", "MONEY_SIGNAL_SELLING", "MONEY_GAIN_SCREENSHOT", "MONEY_PRESSURE", "MONEY_AFFILIATE",
                "MONEY_ADVANCE_FEE", "MONEY_RECRUITMENT", "MONEY_RETURN_IMPLAUSIBLE", "MONEY_RETURN_EXTREME", "MONEY_UNVERIFIABLE")
_SHOT_KINDS = ("SHOT_ARITHMETIC_MISMATCH", "SHOT_DEMO_ACCOUNT", "SHOT_NO_ACCOUNT_ID", "SHOT_NO_DATE", "SHOT_MIXED_CURRENCY",
               "SHOT_OCR_CONFIDENCE_JUMP", "SHOT_EDITOR_METADATA", "SHOT_DATE_MISMATCH", "SHOT_REUSED")
MODULE_KINDS = {
    "money": _MONEY_KINDS + _SHOT_KINDS + ("MONEY_REGULATOR_WARNING", "MONEY_HARD_FACT", "MONEY_NO_LOSING_MONTH"),
    "trend": ("TREND_YOUNG_ACCOUNTS", "TREND_SYNCHRONISED", "TREND_TEXT_CLONES", "TREND_LINK_CONCENTRATION", "TREND_NICK_CLUSTER",
              "TREND_LOW_TIME_ENTROPY", "TREND_PAID_PROMOTION"),
    "career": ("CAREER_VIRAL_TEMPLATE", "CAREER_STORY_MARKERS", "CAREER_GENERIC_COMMENTS", "CAREER_GHOST_JOB", "CAREER_FAKE_JOB",
               "CAREER_OFF_PLATFORM_MOVE", "CAREER_FREE_EMAIL", "CAREER_FEE_REQUEST", "CAREER_CHECK_OR_PAYMENT", "CAREER_DOCUMENT_REQUEST",
               "CAREER_URGENCY", "CAREER_LOOKALIKE_DOMAIN", "AI_TEXT"),
    "ads": ("HIDDEN_SPONSORSHIP", "AD_FAKE_URGENCY"),
    "reviews": ("REVIEW_TEMPLATE_TEXT",),
    "call_spbf": ("SPBF_REPORTED",),
    "catfish": ("LOVE_BOMBING", "OFF_PLATFORM_PUSH", "AVOIDS_LIVE_VIDEO", "MILITARY_OR_OVERSEAS_STORY", "FINANCIAL_ASK", "INVESTMENT_PIVOT",
                "SECRECY", "ISOLATION", "BIO_TEMPLATE", "BOT_LIKE"),
    "youtube": ("CLICKBAIT_PATTERN", "CLICKBAIT_GAP", "HIDDEN_SPONSOR_READ"),
    "guru": _MONEY_KINDS + _SHOT_KINDS + ("STATIC_SCARCITY", "EVERGREEN_TIMER", "ORDER_BUMP", "TRIAL_TO_SUBSCRIPTION", "CANCELLATION_FRICTION",
                                           "REFUND_IMPOSSIBLE_CONDITION", "GUARANTEE_FINE_PRINT", "NO_REFUND", "UPSELL_CHAIN", "SCARCITY_CLAIM",
                                           "PRICE_ANCHOR_UNSUPPORTED", "PERMANENT_DISCOUNT", "TESTIMONIAL_DUPLICATE", "TESTIMONIAL_TEMPLATE",
                                           "TESTIMONIAL_BURST", "TESTIMONIAL_UNVERIFIABLE", "TESTIMONIAL_SAME_STUDENT", "TESTIMONIAL_PHOTO_REUSE",
                                           "AI_HEADSHOT", "SELLS_THE_DREAM", "AFFILIATE_FREE_RESOURCE", "TITLE_MATCH", "RECYCLED_CONTENT"),
    "deepfake": (),
}
MODULE_KINDS_ALL = frozenset(k for ks in MODULE_KINDS.values() for k in ks)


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


def check_module_result(m, where="module") -> list:
    """One module result (smbf_modules.py): status, signals with a stable id, leads that are manual, limits. Evidence, never a verdict."""
    if not isinstance(m, dict):
        return [f"{where}: must be an object"]
    errs = []
    name = m.get("module")
    if name not in MODULE_NAMES:
        return [f"{where}: module must be one of {', '.join(MODULE_NAMES)}"]
    where = f"module {name}"
    if m.get("status") not in MODULE_STATUS:
        errs.append(f"{where}: status must be one of {', '.join(MODULE_STATUS)}")
    sigs = m.get("signals")
    if not isinstance(sigs, list):
        errs.append(f"{where}: signals must be a list")
        sigs = []
    if sigs and m.get("status") != "OK":
        errs.append(f"{where}: a result with status {m.get('status')} must not carry signals")
    seen = set()
    for k, s in enumerate(sigs):
        w = f"{where} signals[{k}]"
        if not isinstance(s, dict):
            errs.append(f"{w}: must be an object")
            continue
        sid = s.get("id")
        if not isinstance(sid, str) or not (8 <= len(sid) <= 64) or any(c not in "0123456789abcdef" for c in sid):
            errs.append(f"{w}: id must be a stable hex id (smbf_mod_common.signal_id)")
        elif sid in seen:
            errs.append(f"{w}: duplicate id {sid}")
        else:
            seen.add(sid)
        if s.get("kind") not in MODULE_KINDS[name]:
            errs.append(f"{w}: kind {s.get('kind')!r} is not a kind of the {name} module")
        if not is_confidence(s.get("confidence")):
            errs.append(f"{w}: confidence must be between 0 and 1")
        mod = s.get("modality")
        if mod not in (None,) + MODALITIES:
            errs.append(f"{w}: modality must be null, text or media")
        if (mod is not None) != str(s.get("kind") or "").startswith("AI_"):
            errs.append(f"{w}: only AI signals (kind AI_...) carry a modality, and every AI signal needs one")
        ev = s.get("evidence")
        if not isinstance(ev, list) or not ev or any(not isinstance(e, str) for e in ev):
            errs.append(f"{w}: evidence must be a non-empty list of strings")
        if not isinstance(s.get("note", ""), str):
            errs.append(f"{w}: note must be a string")
        bad = FORBIDDEN_AI_KEYS & {str(x).lower() for x in s}
        if bad:
            errs.append(f"{w}: module signals are evidence, never a verdict (remove {', '.join(sorted(bad))})")
    for k, ld in enumerate(m.get("leads") or []):
        if not isinstance(ld, dict) or not ld.get("label") or not isinstance(ld.get("url_or_plan"), str) or ld.get("manual") is not True:
            errs.append(f"{where} leads[{k}]: needs a label, a url_or_plan and manual: true (a lead is something a person does)")
    lim = m.get("limits")
    if not isinstance(lim, list) or any(not isinstance(x, str) for x in lim):
        errs.append(f"{where}: limits must be a list of strings")
    if m.get("data") is not None and not isinstance(m["data"], dict):
        errs.append(f"{where}: data must be an object")
    for path, key in _iter_keys(m):
        if str(key).lower() in SECRET_KEY_NAMES:
            errs.append(f"{where}: {path} looks like a secret; keys never go into a report")
        if str(key).lower() in FORBIDDEN_KEYS:
            errs.append(f"{where}: {path}: SMBF never stores a poster's IP address")
    return errs


def _check_modules(mods) -> list:
    if not isinstance(mods, list):
        return ["modules must be a list of module results"]
    errs, seen = [], set()
    for i, m in enumerate(mods):
        errs += check_module_result(m, f"modules[{i}]")
        name = m.get("module") if isinstance(m, dict) else None
        if name in seen:
            errs.append(f"modules[{i}]: module {name} appears twice (one result per module)")
        seen.add(name)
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
    if report.get("modules") is not None:
        errs += _check_modules(report["modules"])
    for path, key in _iter_keys(report):
        if str(key).lower() in FORBIDDEN_KEYS:
            errs.append(f"{path}: SMBF never stores a poster's IP address (it is not public and is not collected)")
    return errs


# ---- the family block (bf.verdict/1) -------------------------------------------------------------------------------------------

FAMILY_SCHEMA = "bf.verdict/1"
FAMILY_PART_MAX = {"claims": 700, "account": 150, "coordination": 150, "ai_text": 50, "ai_media": 50, "modules": 150}
_SUBJECT_TO_FAMILY = {"post": "post", "thread": "post", "video": "video", "image": "other", "article": "other", "statement": "claim", "other": "other"}
_HANDLE = None


def _scrub(x) -> str:
    """Text for the family block: no @handle, e-mail address or IP address leaves SMBF in it (the block is shared between tools)."""
    import re
    global _HANDLE
    if _HANDLE is None:
        _HANDLE = (re.compile(r"(?<![\w@])@\w{2,30}"), re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"))
    out = str(x)
    out = _HANDLE[1].sub("[email]", out)
    out = _HANDLE[0].sub("@[handle]", out)
    return _HANDLE[2].sub("[ip]", out)[:400]


def _family_signal(kind, confidence, evidence, note="", modality=None) -> dict:
    return {"kind": str(kind), "confidence": round(float(confidence), 4), "modality": modality, "evidence": [_scrub(e) for e in evidence or []][:6],
            "note": _scrub(note)}


def family_block(report: dict, version: str | None = None) -> dict:
    """The bf.verdict/1 projection of a report (docs/shared-rules.md and the family contract): firewall smbf, label null (SMBF has no
    bands), the parts of the BULLSHIT LEVEL, one finding per judged FACT claim, the signals and the limits. No secret, no @handle,
    no e-mail address and no IP address is copied into it."""
    import hashlib
    import smbf_score
    lv = smbf_score.level(report)
    s = report.get("subject") or {}
    ref = s.get("url") or hashlib.sha256((s.get("title") or s.get("text_excerpt") or "").encode("utf-8")).hexdigest()
    claims = [c for c in report.get("claims") or [] if isinstance(c, dict)]
    facts = [c for c in claims if c.get("claim_type") == "FACT"]
    fetch = report.get("fetch") or {}
    blocked = "BLOCKED_BY_SITE" in str(fetch.get("source") or "") + str(fetch.get("backend") or "")
    if blocked:
        status = "BLOCKED_BY_SITE"
    elif facts and all(c.get("verdict") == "UNREACHABLE" for c in facts):
        status = "UNREACHABLE"
    elif report.get("status") == "DRAFT" or any(not c.get("researched", True) for c in facts):
        status = "PARTIAL"
    else:
        status = "OK"
    parts = [{"key": p["key"], "part": _scrub(p["part"]), "points": int(p["points"]), "max": FAMILY_PART_MAX.get(p["key"], int(p["points"])),
              "evidence": [_scrub(e) for e in p.get("evidence") or []][:8]} for p in lv["parts"]]
    findings = []
    for n, c in enumerate([c for c in facts if c.get("researched", True)], 1):
        findings.append({"id": f"F{n}", "kind": "CLAIM", "verdict": c.get("verdict"), "confidence": c.get("confidence"),
                         "rationale": _scrub(c.get("rationale") or c.get("text") or ""),
                         "evidence": [{"url": e.get("url"), "source_type": e.get("source_type"), "stance": e.get("stance"),
                                       "accessed": e.get("accessed") or s.get("retrieved"), "excerpt": _scrub(e.get("excerpt") or "")}
                                      for e in c.get("evidence") or [] if isinstance(e, dict) and is_http_url(e.get("url"))]})
    signals = [_family_signal(x.get("signal"), x.get("confidence", 0), x.get("evidence"), x.get("note", ""), x.get("modality"))
               for x in report.get("ai_signals") or [] if isinstance(x, dict)]
    signals += [_family_signal(x.get("kind"), x.get("confidence", 0), x.get("evidence"), x.get("note", ""))
                for k in ("account_signals", "coordination") for x in report.get(k) or [] if isinstance(x, dict)]
    limits = [_scrub(x) for x in report.get("limitations") or []]
    for m in report.get("modules") or []:
        if not isinstance(m, dict):
            continue
        signals += [_family_signal(f"{m['module']}:{x['kind']}", x["confidence"], x.get("evidence"), x.get("note", ""), x.get("modality"))
                    for x in m.get("signals") or []]
        limits += [_scrub(f"{m['module']}: {x}") for x in m.get("limits") or []]
    limits += [_scrub(n) for n in lv.get("notes") or []]
    return {"schema": FAMILY_SCHEMA, "firewall": "smbf", "version": version or RELEASE,
            "subject": {"type": _SUBJECT_TO_FAMILY.get(s.get("type") or "post", "other"), "ref": ref, "retrieved": s.get("retrieved")},
            "level": lv["level"], "max": lv["max"], "label": None, "status": status, "parts": parts, "findings": findings,
            "signals": signals, "limits": list(dict.fromkeys(limits))}
