"""smbf_mod_career - the career module: LinkedIn-style posts, job offers and recruiter approaches. One module, three inputs.

  post       viral career-post templates, markers of an invented story, AI-text signals, how the comments under it look
  job        ghost jobs (an offer that is not meant to be filled) and fake offers (a scam dressed as a job)
  recruiter  a message from a "recruiter": move to a chat app, a free mail address, a fee, a cheque, a request for documents
             or bank details, pressure, and a sender domain that looks like the company's own

Inputs (all optional, at least one): post (text), job (text), recruiter (text), company, company_domain, sender_email,
engagement {"likes", "comments", "sample_comments": [text]}, url.
LinkedIn is BLOCKED_BY_SITE: a LinkedIn address is never fetched and the answer asks for the text, pasted. Nothing here opens
a connection. Every hit is a lead with a confidence; an honest recruiter can match a hint, so a hit never makes an accusation.
"""
from __future__ import annotations

import re

import smbf_domains
import smbf_signals
from smbf_mod_common import as_text, combine, find, lead, no_input, quote, result, sig

MODULE = "career"
SOURCE_VERSION = "1"
FREE_MAIL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "ymail.com", "proton.me",
             "protonmail.com", "icloud.com", "aol.com", "gmx.com", "mail.com", "wp.pl", "o2.pl", "interia.pl", "onet.pl"}


def _rx(p):
    return re.compile(p, re.I)


POST_TEMPLATES = (
    ("viral template: a fired, laid-off or rejected person who then wins", _rx(r"\b(?:i was (?:just )?(?:fired|laid off|rejected)|got fired|laid me off)\b.{0,200}?\b(?:best thing|changed my life|now i|today i)\b"), 0.25),
    ("viral template: one short line per paragraph that ends on 'agree?'", _rx(r"\b(?:agree\??|thoughts\??|repost if you agree|follow me for more)\s*$"), 0.20),
    ("viral template: 'I'm humbled' / 'thrilled to announce' with a lesson list", _rx(r"\b(?:i(?:'|’)m humbled|humbled and honou?red|here(?:'|’)s what i learned|\d+ lessons?\b)"), 0.20),
    ("viral template: a stranger, a child or a taxi driver who teaches the lesson", _rx(r"\b(?:a (?:homeless|old|poor) (?:man|woman)|my (?:\d-year-old|son|daughter|uber driver)|the (?:janitor|cleaner|cab driver)) (?:asked|told|said|looked)"), 0.30),
)
STORY_MARKERS = (
    ("story marker: the boss, the CEO or the interviewer cried", _rx(r"\b(?:ceo|boss|interviewer|manager|room) (?:cried|wept|burst into tears|went silent|stood up and clapped)\b"), 0.35),
    ("story marker: a round number the story needs (10 years, 100 applications, 0 replies)", _rx(r"\b(?:100|200|500|1000) (?:applications|rejections|interviews)\b"), 0.20),
    ("story marker: 'I never told anyone' / 'this really happened'", _rx(r"\b(?:this (?:really |actually )?happened|true story|i never told anyone)\b"), 0.30),
)
GENERIC_COMMENT = _rx(r"^\W*(?:great|nice|good|awesome|amazing|love|congrat\w*|thanks|thank you|so true|well said|agree\w*|insightful|inspiring|interested|cfbr|❤|\U0001f44f|\U0001f525)[\w\s!.,❤\U0001f44f\U0001f525]{0,40}$")
GHOST = (
    ("a talent pool or an evergreen opening, not a role", _rx(r"\b(?:talent (?:pool|community|network)|always (?:hiring|looking)|evergreen|pipeline of candidates|future opportunities)\b"), 0.30),
    ("many openings under one title", _rx(r"\b(?:multiple|several|numerous) (?:openings|positions|vacancies)\b|\bhiring (?:\d+|many) \w+"), 0.20),
    ("the requirements contradict each other (entry level with years of experience)", _rx(r"entry[- ]level.{0,120}?\b(?:[3-9]|1\d)\+? years|\b(?:[3-9]|1\d)\+? years.{0,120}?entry[- ]level"), 0.35),
    ("no pay range and no named team", _rx(r"\bcompetitive (?:salary|compensation|pay)\b"), 0.15),
    ("reposted or open for a long time", _rx(r"\b(?:reposted|posted (?:[6-9]\d|\d{3,}) days ago|\d+ months? ago)\b"), 0.30),
)
FAKE_JOB = (
    ("pay far above the work described", _rx(r"\$\s?\d{3,5}\s?(?:/|per |a )(?:day|week)\b|\b\d{3,5}\s?(?:usd|eur|pln)\s?(?:/|per |a )(?:day|week)\b"), 0.45),
    ("no experience, no interview, start today", _rx(r"\bno (?:experience|interview|skills?) (?:needed|required)\b|\bstart (?:today|immediately|right away)\b|\bhired on the spot\b"), 0.45),
    ("work from home with 'easy' tasks (rating, liking, order boosting)", _rx(r"\b(?:rate|like|review|boost) (?:products|videos|apps|orders|hotels)\b|\bsimple tasks?\b|\bearn (?:money )?(?:online|from home)\b"), 0.55),
    ("the applicant must buy equipment or software first", _rx(r"\b(?:buy|purchase|order) (?:your own )?(?:equipment|laptop|software|a starter kit)\b|\bwe will reimburse\b"), 0.65),
)
RECRUITER = (
    ("OFF_PLATFORM", "moves the talk to a chat app", _rx(r"\b(?:whats\s?app|telegram|signal|viber|wechat|text me|my (?:phone|number|whatsapp) is|add me on)\b"), 0.40),
    ("FEE", "asks for a fee, a deposit or a purchase", _rx(r"\b(?:training|registration|processing|background[- ]check|admin|onboarding) fee\b|\brefundable deposit\b|\bpay (?:for )?(?:your )?(?:own )?(?:training|equipment|kit|visa)\b"), 0.80),
    ("CHEQUE", "sends a cheque or money to be passed on", _rx(r"\b(?:cashier(?:'|’)?s? check|cheque|check will be (?:mailed|sent)|send back the (?:difference|balance|rest)|gift cards?|crypto(?:currency)? (?:wallet|payment)|wire (?:the )?(?:funds|money))\b"), 0.80),
    ("DOCUMENTS", "asks for documents, an ID scan or bank details before an offer", _rx(r"\b(?:social security|ssn|passport (?:scan|copy|photo)|scan of your (?:id|passport)|photo of your id|bank (?:account|details|login)|routing number|iban|card number)\b"), 0.70),
    ("URGENCY", "pushes you to answer at once", _rx(r"\b(?:respond|reply|answer) (?:within|in) (?:\d+|24|48) ?(?:hours?|hrs?)\b|\bpositions? (?:are )?filling (?:up )?fast\b|\burgent(?:ly)? (?:hiring|need)\b|\bmust (?:start|reply) today\b"), 0.30),
)
RECRUITER_KINDS = {"OFF_PLATFORM": "CAREER_OFF_PLATFORM_MOVE", "FEE": "CAREER_FEE_REQUEST", "CHEQUE": "CAREER_CHECK_OR_PAYMENT",
                   "DOCUMENTS": "CAREER_DOCUMENT_REQUEST", "URGENCY": "CAREER_URGENCY"}


def _hits(table, text):
    out = []
    for name, rx, w in table:
        h = find(rx, text, 1)
        if h:
            out.append((name, w, h[0]))
    return out


def _post(text, eng):
    sigs = []
    hits = _hits(POST_TEMPLATES, text)
    if hits:
        sigs.append(sig("CAREER_VIRAL_TEMPLATE", min(0.4, combine(w for _, w, _ in hits)),
                        [f"post@{h[0]}: {n}: '{quote(text, h[0], h[0] + len(h[1]))}'" for n, _, h in hits],
                        "a template used by many honest and invented posts alike: a lead, not proof"))
    hits = _hits(STORY_MARKERS, text)
    if hits:
        sigs.append(sig("CAREER_STORY_MARKERS", min(0.4, combine(w for _, w, _ in hits)),
                        [f"post@{h[0]}: {n}: '{quote(text, h[0], h[0] + len(h[1]))}'" for n, _, h in hits],
                        "markers that often sit in invented stories; a true story can contain them"))
    for a in smbf_signals.ai_text_signals(text):
        sigs.append(sig("AI_TEXT", a["confidence"], [str(e) for e in a.get("evidence") or []] or [a["signal"]], a["signal"], modality="text"))
    comments = [c for c in (eng.get("sample_comments") or []) if isinstance(c, str) and c.strip()]
    if len(comments) >= 10:
        generic = [c for c in comments if len(c.split()) <= 6 and GENERIC_COMMENT.match(c.strip())]
        share = len(generic) / len(comments)
        if share >= 0.6:
            sigs.append(sig("CAREER_GENERIC_COMMENTS", 0.30 if share < 0.8 else 0.40,
                            [f"comments: {len(generic)} of {len(comments)} sampled comments are one-line praise or 'interested'"],
                            "engagement pods and bait threads look like this; so do cheerful real threads"))
    return sigs


def _job(text):
    sigs = []
    g = _hits(GHOST, text)
    if g:
        sigs.append(sig("CAREER_GHOST_JOB", min(0.5, combine(w for _, w, _ in g)), [f"job@{h[0]}: {n}: '{quote(text, h[0], h[0] + len(h[1]))}'" for n, _, h in g],
                        "an offer that may not be meant to be filled; companies also keep real pipelines open"))
    f = _hits(FAKE_JOB, text)
    if f:
        sigs.append(sig("CAREER_FAKE_JOB", min(0.8, combine(w for _, w, _ in f)), [f"job@{h[0]}: {n}: '{quote(text, h[0], h[0] + len(h[1]))}'" for n, _, h in f],
                        "the shape of a job scam; confirm the offer on the company's own site before you reply"))
    return sigs


def _domain_of(email):
    return email.rsplit("@", 1)[1].lower().strip(". ") if isinstance(email, str) and "@" in email else ""


def _edit_distance_le(a, b, k=2):
    if abs(len(a) - len(b)) > k:
        return False
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] <= k


def _lookalike(sender_dom, company_dom, company):
    """True when the sender's domain imitates the company's own: a small edit, or the company name with extra words."""
    s, c = smbf_domains.registrable(sender_dom), smbf_domains.registrable(company_dom)
    if not s or not c or s == c:
        return False
    sl, cl = s.split(".")[0], c.split(".")[0]
    if _edit_distance_le(sl, cl, 2) and sl != cl:
        return True
    return len(cl) >= 4 and cl in sl and sl != cl and any(w in sl for w in ("career", "jobs", "hr", "talent", "recruit", "hiring", "work"))


def _recruiter(text, sender_email, company, company_domain):
    sigs = []
    for key, what, rx, w in RECRUITER:
        h = find(rx, text, 1)
        if h:
            sigs.append(sig(RECRUITER_KINDS[key], w, [f"recruiter@{h[0][0]}: {what}: '{quote(text, h[0][0], h[0][0] + len(h[0][1]))}'"],
                            "common in recruiting scams; a real recruiter may also ask to move to a call or to send a form"))
    sd = _domain_of(sender_email)
    if sd:
        if sd in FREE_MAIL and company:
            sigs.append(sig("CAREER_FREE_EMAIL", 0.30, [f"sender: a free mail domain ({sd}) writes on behalf of {company}"],
                            "small firms and agents do use free mail; a company recruiter usually writes from the company's domain"))
        if company_domain and _lookalike(sd, company_domain.lower(), company):
            sigs.append(sig("CAREER_LOOKALIKE_DOMAIN", 0.60, [f"sender: {sd} looks like {company_domain.lower()} (the registrable names differ by a small edit or an added word)"],
                            "a look-alike domain is a classic of phishing; confirm on the company's own site"))
    return sigs


def run(inputs: dict | None, ctx: dict | None = None) -> dict:
    inputs = inputs if isinstance(inputs, dict) else {}
    post, job, rec = as_text(inputs.get("post")), as_text(inputs.get("job")), as_text(inputs.get("recruiter"))
    url = inputs.get("url") if isinstance(inputs.get("url"), str) else ""
    if not (post or job or rec):
        if url and "linkedin.com" in url.lower():
            return result(MODULE, "BLOCKED_BY_SITE", leads=[lead("paste the text", "open the post or offer yourself and paste its text; SMBF never fetches LinkedIn")],
                          limits=["LinkedIn is BLOCKED_BY_SITE (it asks for a login): nothing was fetched; paste the text of the post, the offer or the message"],
                          data={"source_version": SOURCE_VERSION})
        return no_input(MODULE, "give the text of a post (post), a job offer (job) or a recruiter message (recruiter); paste it, nothing is fetched",
                        {"source_version": SOURCE_VERSION})
    eng = inputs.get("engagement") if isinstance(inputs.get("engagement"), dict) else {}
    signals, limits = [], []
    if post:
        signals += _post(post, eng)
    if job:
        signals += _job(job)
    if rec:
        signals += _recruiter(rec, inputs.get("sender_email"), str(inputs.get("company") or ""), str(inputs.get("company_domain") or ""))
    leads = [lead("check the company on its own site", "find the careers page yourself (not through a link in the message) and look for the same role")]
    if rec or job:
        leads.append(lead("check the sender", "search the company name and the word scam or reviews; ask for a call from the company's own number"))
    limits += ["hints are leads; an honest recruiter can match one, and a scam can match none", "nothing was fetched, clicked or sent; LinkedIn pages are never read by SMBF"]
    data = {"source_version": SOURCE_VERSION, "inputs": [k for k, v in (("post", post), ("job", job), ("recruiter", rec)) if v]}
    return result(MODULE, "OK", signals, leads, limits, data)
