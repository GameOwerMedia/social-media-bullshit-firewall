"""smbf_modules - the registry of the optional modules of SMBF: what they are, how to run one, which ones a check should add.

    MODULES = {name: Module(...)}     the ten modules, in a fixed order
    run_module(name, inputs, ctx)     one module; never raises, never opens a connection itself; the result is validated

Modules (docs/modules.md): money, trend, career, ads, reviews, call_spbf (asleep until SPBF is configured), catfish, youtube, guru
and deepfake (a skeleton). Three of them come from the shared source of the Bullshit Firewall family (guru, trend, deepfake:
smbf_guru*.py, smbf_trend.py, smbf_deepfake.py, copied with a repo prefix, see docs/shared-rules.md); the others are written for
SMBF (smbf_mod_*.py). Every module returns the family module format (smbf_mod_common.py): status, signals with a stable id and a
confidence, leads that are manual, limits. A module reads what it is given; what needs a tool (OCR, exiftool, yt-dlp) or the
network comes in through ``ctx`` as functions (build_ctx), so a test or an agent can run every module offline.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

import smbf_deepfake
import smbf_guru
import smbf_guru_money
import smbf_mod_ads
import smbf_mod_career
import smbf_mod_catfish
import smbf_mod_money
import smbf_mod_reviews
import smbf_mod_spbf
import smbf_mod_youtube
import smbf_schema as S
import smbf_trend
from smbf_mod_common import RELEASE, result

__all__ = ["Module", "MODULES", "run_module", "build_ctx", "select_modules", "doctor_info", "RELEASE"]


@dataclass(frozen=True)
class Module:
    name: str
    title: str
    summary: str
    run: Callable
    source: str                  # "shared" (family source, copied with a prefix) or "smbf"
    inputs: str                  # the keys of the input object, one line
    tools: tuple = ()            # optional tools that help (never required)
    dormant: bool = False        # asleep until something outside is configured
    auto: bool = True            # may --modules auto add it


def _call_spbf(inputs, ctx):
    return smbf_mod_spbf.run(inputs, ctx)


MODULES = {m.name: m for m in (
    Module("money", "Money claims", "income, return and 'I turned $X into $Y' claims: the shared money-claims pack, a results screenshot, a history of monthly results",
           smbf_mod_money.run, "smbf", "text, screenshots [{file, ocr_text, claimed_date, compare}], history [{period, return_pct}], regulator_warning", ("exiftool", "rapidocr")),
    Module("trend", "Trend (TBF)", "is a topic or a post being pushed: young accounts, synchronised posts, text clones, one link, name clusters, hours, paid promotion",
           smbf_trend.run, "shared", "posts [{id, platform, handle, time, text, links, account_age_days, paid}], accounts [{handle, age_days}], now"),
    Module("career", "Career (LinkedIn and jobs)", "viral career posts, ghost and fake job offers, recruiter approaches (LinkedIn is BLOCKED_BY_SITE: paste the text)",
           smbf_mod_career.run, "smbf", "post, job, recruiter, company, company_domain, sender_email, engagement {sample_comments}, url"),
    Module("ads", "Ads (thin)", "hidden sponsorship and fake urgency in a post, two plain rules; the full engine is SPBF",
           smbf_mod_ads.run, "smbf", "text, links, disclosed, timer_observations [{captured, remaining_seconds}]"),
    Module("reviews", "Reviews (thin)", "the text of a review reads like a template (low confidence); rings and reviewers are SPBF",
           smbf_mod_reviews.run, "smbf", "text, reviews [{id, text}]"),
    Module("call_spbf", "SPBF call (dormant)", "asks the sister tool SPBF about an ad or a review, only when SPBF is configured; no subprocess and no network otherwise",
           _call_spbf, "smbf", "text, kind (ads|reviews)", ("spbf",), dormant=True, auto=False),
    Module("catfish", "Catfish (bio and chat)", "romance-scam shapes in a profile bio and a chat the user supplied; redacted by default; no name, phone, e-mail or face search",
           smbf_mod_catfish.run, "smbf", "profile {bio, name, account}, chat (text or [{from, text}]), redact", auto=False),
    Module("youtube", "YouTube (title and transcript)", "clickbait patterns, a title promise the transcript does not deliver, a sponsor read with no disclosure, FACT claim drafts with timestamps",
           smbf_mod_youtube.run, "smbf", "title, transcript (text or [{start, text}]), description, url", ("yt-dlp",)),
    Module("guru", "Guru (courses and coaches)", "income claims, results screenshots, recycled course content, testimonials, evergreen timers and fake scarcity, the business model; a local block list of domains",
           smbf_guru.run, "shared", "text, html, pages, archive, screenshots, content_items, content_sources, testimonials, bio, products, links", ("exiftool", "rapidocr")),
    Module("deepfake", "Deepfake (skeleton)", "registered and honest: SKIPPED with 'not implemented in " + RELEASE + "', plus the provenance the media step already read",
           smbf_deepfake.run, "shared", "provenance {file, c2pa, exif_status, notes}", ("c2patool", "exiftool")),
)}
assert tuple(MODULES) == S.MODULE_NAMES, "the registry and smbf_schema.MODULE_NAMES must list the same modules in the same order"


def build_ctx(*, ocr: bool = False, exiftool: bool = False, youtube: bool = False, env=None) -> dict:
    """The functions a module may use: OCR and exiftool through smbf_media (optional tools), the YouTube reader through smbf_reach
    (yt-dlp with --skip-download, found by absolute path). Nothing is called until a module asks. Without any flag the context only
    names the release, so a module runs offline and with the standard library alone."""
    ctx = {"release": RELEASE}
    if exiftool or ocr:
        import smbf_media as ME
    if exiftool:
        def _exif(path):
            r = ME.read_exif(path)
            return {"status": r.get("status", "FAILED"), **(r.get("tags") or {}), **({"note": r["note"]} if r.get("note") else {})}
        ctx["exiftool"] = _exif
    if ocr:
        def _ocr(path):
            r = ME.ocr_images([path])
            return {"status": r.get("status", "FAILED"), "backend": r.get("tool"), "text": r.get("text") or "", "words": [], **({"note": r["note"]} if r.get("note") else {})}
        ctx["ocr"] = _ocr
    if youtube:
        import smbf_reach as RC

        def _yt(url):
            return RC.Reach(RC.default_fetcher(), env=env).youtube(url, captions=True)
        ctx["youtube_fetch"] = _yt
    return ctx


def run_module(name: str, inputs: dict | None, ctx: dict | None = None) -> dict:
    """Run one module and return its validated result. An unknown name is a ValueError. A module that crashes or returns a result that
    does not validate gives status FAILED with the reason, never an exception and never a half result."""
    if name not in MODULES:
        raise ValueError(f"unknown module {name!r}; the modules are: {', '.join(MODULES)}")
    ctx = {"release": RELEASE, **(ctx or {})}
    try:
        res = MODULES[name].run(inputs if isinstance(inputs, dict) else {}, ctx)
    except Exception as e:  # noqa: BLE001 - one module's failure must not stop a check
        return result(name, "FAILED", limits=[f"the {name} module stopped ({type(e).__name__}); nothing from it was used"])
    errs = S.check_module_result(res)
    if errs:
        return result(name, "FAILED", limits=[f"the {name} module returned a result that does not validate ({errs[0]}); nothing from it was used"])
    return res


_MONEY_CUE = re.compile(r"\$\s?\d|\d\s?%\s?(?:a|per|/)\s?(?:day|week|month)|\b(?:income|profit|revenue|passive income|guarantee[ds]?|returns?|roi)\b|\bmake money\b", re.I)
_COURSE_CUE = re.compile(r"\b(?:course|coaching|coach|mentorship|masterclass|cohort|bootcamp|academy|my (?:program|system|method)|community access|agency)\b", re.I)
_CAREER_CUE = re.compile(r"\b(?:we(?:'|’)re hiring|we are hiring|job opening|open position|apply now|recruiter|i(?:'|’)m (?:happy|thrilled) to (?:share|announce)|new role|job offer|vacancy)\b", re.I)
_AD_CUE = re.compile(r"\b(?:use (?:the )?code|link in (?:my )?bio|discount|#ad|#sponsored|paid partnership|swipe up|shop now|\d{1,2}% off)\b", re.I)
_REVIEW_CUE = re.compile(r"\b(?:\d(?:\.\d)?\s?(?:/|out of)\s?5|five stars?|5 stars?|my review|i bought|verified purchase|would recommend)\b", re.I)


def select_modules(*, text: str = "", url: str = "", platform: str | None = None, posts=None, media=None) -> list:
    """The modules a check adds under --modules auto, with the reason for each. Deterministic: the same input gives the same list.
    catfish and call_spbf are never added automatically (catfish needs a chat or a profile the user names; call_spbf is opt-in by
    configuration); deepfake, only a skeleton, is added when a media file was given."""
    text = text or ""
    chosen = []

    def add(name, why):
        if MODULES[name].auto:
            chosen.append({"module": name, "reason": why})
    if isinstance(posts, list) and len([p for p in posts if isinstance(p, dict)]) >= 2:
        add("trend", f"{len(posts)} posts were given (--posts): the trend module looks at how they are spread")
    if smbf_guru_money.scan(text) or _MONEY_CUE.search(text):
        add("money", "the text states money, income or returns")
    if _MONEY_CUE.search(text) and _COURSE_CUE.search(text):
        add("guru", "the text sells money-making with a course, coaching or a programme")
    if platform == "linkedin" or _CAREER_CUE.search(text):
        add("career", "a LinkedIn post or a text about a job or a recruiter")
    if _AD_CUE.search(text):
        add("ads", "the text has the marks of an advertisement (a code, 'link in bio', a discount)")
    if _REVIEW_CUE.search(text):
        add("reviews", "the text looks like a product review")
    if platform == "youtube":
        add("youtube", "a YouTube address: the title and the transcript can be read")
    if media:
        add("deepfake", "a media file was given: the skeleton reports the provenance already read and says what it does not do")
    order = {n: i for i, n in enumerate(MODULES)}
    return sorted(chosen, key=lambda c: order[c["module"]])


def doctor_info(tool_status: dict | None = None, env=None) -> dict:
    """For smbf.py doctor: per module, whether its optional tools are there. A missing tool is a note, never a failure."""
    ts = tool_status or {}
    spbf = smbf_mod_spbf.status(env=env)
    out = {}
    for name, m in MODULES.items():
        tools = {}
        for t in m.tools:
            if t == "spbf":
                tools[t] = spbf["configured"]
            else:
                tools[t] = bool((ts.get(t.replace("-", "_")) or ts.get(t) or {}).get("present"))
        if m.dormant:
            note = spbf["note"]
        elif not m.tools:
            note = "needs no tool"
        elif any(tools.values()):
            note = "optional tools found: " + ", ".join(t for t, ok in tools.items() if ok)
        else:
            note = "works without its optional tools (" + ", ".join(m.tools) + " not found)"
        out[name] = {"title": m.title, "source": m.source, "dormant": m.dormant, "tools": tools, "note": note}
    return out
