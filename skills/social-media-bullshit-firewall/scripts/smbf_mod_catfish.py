"""smbf_mod_catfish - the catfish module: is this profile or chat shaped like a romance scam? Bio and chat only, in this release.

Input comes ONLY from material the user supplied: profile {"bio", "name", "account": {...as for smbf.py signals --account}} and
chat (the pasted words of the other person, or a list of {"from": "them"|"me", "text"}). No search by name, phone, e-mail or
face is ever made, and the photo is not read: finding a reused photo is planned for a later release (a lead is given instead: the
user's own reverse image search). The answer is redacted by default (excerpts hide e-mail addresses, phone numbers, links,
@handles and the profile name; set redact to false to see the words), and says leads, not proof.

Chat families (rules/catfish.json): LOVE_BOMBING, OFF_PLATFORM_PUSH, AVOIDS_LIVE_VIDEO, MILITARY_OR_OVERSEAS_STORY,
FINANCIAL_ASK, INVESTMENT_PIVOT, SECRECY, ISOLATION: 0.2 to 0.6 alone; a money request together with two other families
reaches 0.8. Bio: the templates of the rules file (BIO_TEMPLATE), and BOT_LIKE through smbf_signals.account_signals.
Nothing is fetched or sent; a scammer can avoid every one of these words and a real person can use some of them.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import smbf_signals
from smbf_mod_common import as_text, combine, lead, no_input, quote, result, sig

MODULE = "catfish"
SOURCE_VERSION = "1"
HERE = Path(__file__).resolve().parent
RULES_NAME = "catfish.json"
MAX_MESSAGES = 2000
EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RX = re.compile(r"\+?\d[\d\s().-]{7,}\d")
URL_RX = re.compile(r"(?:https?://|www\.)\S+", re.I)
HANDLE_RX = re.compile(r"(?<![\w@])@\w{2,30}")
_CACHE: dict = {}


def rules_path() -> Path:
    local = HERE / "rules" / RULES_NAME
    return local if local.is_file() else Path(sys.prefix) / "share" / __name__.partition("_")[0] / "rules" / RULES_NAME


def load_rules(path: Path | None = None) -> dict:
    p = path or rules_path()
    if str(p) not in _CACHE:
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("schema") != "bf.rules/1" or r.get("name") != "catfish":
            raise ValueError("catfish rules: unexpected schema or name")
        flags = re.I if "i" in (r.get("flags") or "") else 0
        r["_chat"] = {fam: [re.compile(x, flags) for x in spec["patterns"]] for fam, spec in r["chat_families"].items()}
        r["_bio"] = [(b, re.compile(b["pattern"], flags)) for b in r["bio_templates"]]
        _CACHE[str(p)] = r
    return _CACHE[str(p)]


def redact(text: str, names=()) -> str:
    out = URL_RX.sub("[link]", text or "")
    out = EMAIL_RX.sub("[email]", out)
    out = PHONE_RX.sub("[phone]", out)
    out = HANDLE_RX.sub("[handle]", out)
    for n in names:
        if len(n) >= 3:
            out = re.sub(re.escape(n), "[name]", out, flags=re.I)
    return out


def _messages(chat):
    """[(index, text)] of the other person's words."""
    if isinstance(chat, str):
        return [(i, ln) for i, ln in enumerate((ln for ln in chat.splitlines() if ln.strip()), 1)][:MAX_MESSAGES]
    out = []
    if isinstance(chat, list):
        for i, m in enumerate(chat[:MAX_MESSAGES], 1):
            if isinstance(m, dict) and isinstance(m.get("text"), str) and str(m.get("from") or "them").lower() not in ("me", "user", "you"):
                out.append((i, m["text"]))
    return out


def run(inputs: dict | None, ctx: dict | None = None) -> dict:
    inputs = inputs if isinstance(inputs, dict) else {}
    profile = inputs.get("profile") if isinstance(inputs.get("profile"), dict) else {}
    bio = as_text(profile.get("bio") or inputs.get("bio"))
    msgs = _messages(inputs.get("chat"))
    account = profile.get("account") if isinstance(profile.get("account"), dict) else None
    if not (bio or msgs or account):
        return no_input(MODULE, "give the profile (profile: {bio, name, account}) and/or the chat (chat: the other person's words); only what you supply is read",
                        {"source_version": SOURCE_VERSION})
    r = load_rules()
    do_redact = inputs.get("redact") is not False
    names = [w for w in re.findall(r"\w+", str(profile.get("name") or "")) if len(w) >= 3]
    show = (lambda s: redact(s, names)) if do_redact else (lambda s: s)
    signals, limits, leads = [], [], []
    fam_hits: dict = {}
    for idx, text in msgs:
        for fam, rxs in r["_chat"].items():
            for k, rx in enumerate(rxs):
                m = rx.search(text)
                if m:
                    fam_hits.setdefault(fam, {}).setdefault(k, []).append((idx, show(quote(text, m.start(), m.end()))))
    found = {}
    for fam, by_pattern in fam_hits.items():
        spec = r["chat_families"][fam]
        n = len(by_pattern)
        if n < spec.get("min_hits", 1):
            continue
        conf = spec["confidence_many"] if spec.get("many_hits") and n >= spec["many_hits"] else spec["confidence"]
        found[fam] = {"confidence": conf, "patterns": n,
                      "evidence": [f"chat message {i}: {fam}: '{q}'" for hits in by_pattern.values() for i, q in hits[:1]][:5]}
    cb = r["combine"]
    others = [f for f in found if f != cb["anchor_family"]]
    if cb["anchor_family"] in found and len(others) >= cb["min_other_families"]:
        found[cb["anchor_family"]]["confidence"] = cb["anchor_confidence"]
        found[cb["anchor_family"]]["evidence"].append(f"together with {len(others)} other families ({', '.join(sorted(others))}): the classic shape")
    for fam in sorted(found):
        signals.append(sig(fam, found[fam]["confidence"], found[fam]["evidence"], r["chat_families"][fam]["note"] + "; a lead, not proof"))
    bio_hits = []
    for b, rx in r["_bio"]:
        m = rx.search(bio)
        if m:
            bio_hits.append((b, show(quote(bio, m.start(), m.end()))))
    if bio_hits:
        signals.append(sig("BIO_TEMPLATE", min(r["bio_cap"], combine(b["weight"] for b, _ in bio_hits)),
                           [f"bio: {b['id']}: '{q}' ({b['note']})" for b, q in bio_hits],
                           "stock wording that real profiles also use: a lead, not proof"))
    if account:
        for s in smbf_signals.account_signals(account):
            signals.append(sig("BOT_LIKE", s["confidence"], [str(e) for e in s.get("evidence") or []] or ["account numbers"], s.get("note") or ""))
    if inputs.get("photo"):
        limits.append("the photo was not read: finding a reused photo is planned for a later release; use your own reverse image search and look at the result yourself")
        leads.append(lead("reverse image search", "run the photo through a reverse image search yourself (several services); SMBF does not read or upload the photo"))
    if not msgs and not bio_hits and not account:
        limits.append("no chat was given: the families of the chat were not checked")
    limits += ["leads, not proof: a scammer can avoid every one of these words and a real person can use some of them",
               "no search by name, phone, e-mail or face was made; nothing was fetched or sent" + ("; excerpts are redacted" if do_redact else "; excerpts are NOT redacted (redact: false)")]
    leads.append(lead("tell someone you trust", "before you send money or documents, show the chat to a friend, and ask for a live video call"))
    data = {"source_version": SOURCE_VERSION, "redacted": do_redact, "messages_read": len(msgs),
            "families": {f: {"patterns": found[f]["patterns"], "confidence": found[f]["confidence"]} for f in sorted(found)}}
    return result(MODULE, "OK", signals, leads, limits, data)
