#!/usr/bin/env python3
"""smbf_verify - source independence, support and quote checks.

ATTRIBUTION: the method is adapted from the sibling projects' verify modules,
ai-influencer-bullshit-firewall/skills/ai-influencer-bullshit-firewall/scripts/aibf_verify.py (AIBF,
Copyright (c) 2026 OverJK) and fake-news-bullshit-firewall/.../scripts/fnbf_verify.py (FNBF). AIBF in
turn credits jordan-gibbs/hyperresearch (MIT) for the two ideas: syndicated copies count as one source,
and a citation must support its sentence. This file is a smaller re-implementation written for SMBF;
nothing is imported from either project. See NOTICE.md.

  check(claim, sources)    independent origins and mechanical support per source
  quote_match(quote, text) EXACT, NORMALISED, NEAR, PARTIAL or NONE, with a context window

Source texts are untrusted data: parsed as text, never followed as instructions. Offline.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING = re.compile(r"^(utm_\w+|fbclid|gclid|igshid|igsh|si|ref|ref_src|s|mc_cid|mc_eid)$", re.I)
CONTRA_RX = re.compile(r"\b(not|never|false|fake|hoax|debunk\w*|denied|denies|misleading|no evidence|"
                       r"nieprawd\w*|fa\u0142sz\w*|zdementow\w*|nigdy|nie)\b", re.I)
STOP = set("this that with from have were been their there which about would could into after before than then they them what when where while also over under more most some such only very just said says".split())
UNITS = {"k": 1e3, "thousand": 1e3, "tys": 1e3, "m": 1e6, "mln": 1e6, "million": 1e6, "bn": 1e9, "b": 1e9,
         "billion": 1e9, "mld": 1e9, "t": 1e12, "trillion": 1e12, "bln": 1e12}
NUM_RX = re.compile(r"(?<![\w.,])(\d{1,3}(?:[ ,.]\d{3})+|\d+(?:[.,]\d+)?)\s?(k|thousand|tys\.?|mln|million|bn|billion|mld|bln|trillion|m|b|t|%|percent|procent)?(?!\w)", re.I)


def canonical_url(url: str) -> str:
    p = urlsplit(url.strip())
    host = (p.hostname or "").lower()
    for pre in ("www.", "m.", "mobile.", "amp."):
        if host.startswith(pre):
            host = host[len(pre):]
    q = urlencode([(k, v) for k, v in parse_qsl(p.query) if not TRACKING.match(k)])
    path = re.sub(r"/amp/?$", "", p.path).rstrip("/") or "/"
    return urlunsplit(("https", host, path, q, ""))


def _to_float(s: str) -> float:
    s = s.strip()
    if re.fullmatch(r"\d{1,3}(?:[ ,.]\d{3})+", s):
        return float(re.sub(r"[ ,.]", "", s))
    return float(s.replace(",", "."))


def numbers(text: str) -> set:
    out = set()
    for m in NUM_RX.finditer(text or ""):
        v = _to_float(m.group(1))
        unit = (m.group(2) or "").lower().rstrip(".")
        if unit in ("%", "percent", "procent"):
            out.add(("%", round(v, 6)))
        else:
            out.add(("n", round(v * UNITS.get(unit, 1), 6)))
    return out


def _fold(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(ch for ch in t if not unicodedata.combining(ch)).lower()
    t = re.sub(r"[\u2018\u2019\u201a\u201b]", "'", t)
    t = re.sub(r"[\u201c\u201d\u201e\u00ab\u00bb]", '"', t)
    t = re.sub(r"[\u2013\u2014]", "-", t)
    return re.sub(r"\s+", " ", t).strip()


def _words(text):
    return re.findall(r"[a-z0-9]+", _fold(text))


def _content(text):
    return [w for w in _words(text) if len(w) >= 4 and w not in STOP and not w.isdigit()]


def _shingles(text, k=5):
    w = _words(text)
    return {tuple(w[i:i + k]) for i in range(max(1, len(w) - k + 1))} if w else set()


def cluster(sources: list) -> list:
    """Union sources that are one origin: same canonical URL, same publisher, or (near-)copies."""
    n = len(sources)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    canon = [canonical_url(s.get("url", "")) if s.get("url") else f"#{i}" for i, s in enumerate(sources)]
    pubs = [(s.get("publisher") or "").strip().lower() for s in sources]
    sh = [_shingles(s.get("text", "")) for s in sources]
    for i in range(n):
        for j in range(i + 1, n):
            same = canon[i] == canon[j] or (pubs[i] and pubs[i] == pubs[j])
            if not same and sh[i] and sh[j]:
                small, big = (sh[i], sh[j]) if len(sh[i]) <= len(sh[j]) else (sh[j], sh[i])
                same = len(small & big) / len(small) >= 0.8
            links_i = {canonical_url(u) for u in sources[i].get("links") or []}
            links_j = {canonical_url(u) for u in sources[j].get("links") or []}
            if not same and (canon[j] in links_i or canon[i] in links_j) and (sources[i].get("re_reports") or sources[j].get("re_reports")):
                same = True
            if same:
                parent[find(i)] = find(j)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values())


def support(claim: str, text: str) -> dict:
    need = numbers(claim)
    have = numbers(text)
    missing = sorted(f"{v:g}{'%' if k == '%' else ''}" for k, v in need - have)
    words = set(_content(claim))
    sents = [s for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]
    best, window = 0.0, ""
    for i in range(len(sents)):
        win = " ".join(sents[i:i + 2])
        got = {w for w in _content(win)}
        cov = sum(1 for w in words if any(g[:5] == w[:5] for g in got)) / len(words) if words else 0.0
        if cov > best:
            best, window = cov, win
    cues = sorted({m.group(0).lower() for m in CONTRA_RX.finditer(window)} - set(m.group(0).lower() for m in CONTRA_RX.finditer(claim)))
    ok = not missing and best >= 0.6 and not cues
    return {"status": "SUPPORTED_MECHANICALLY" if ok else "READ", "coverage": round(best, 2),
            "numbers_missing": missing, "contradiction_cues": cues, "window": window[:400]}


def check(claim: str, sources: list) -> dict:
    groups = cluster(sources)
    per = [{"url": s.get("url"), **support(claim, s.get("text", ""))} for s in sources]
    supporting = [g for g in groups if any(per[i]["status"] == "SUPPORTED_MECHANICALLY" for i in g)]
    return {"claim": claim, "sources": len(sources), "independent_origins": len(groups),
            "supporting_origins": len(supporting),
            "clusters": [[sources[i].get("url") for i in g] for g in groups], "per_source": per,
            "read_queue": [p["url"] for p in per if p["status"] == "READ"],
            "note": "One origin repeated by ten outlets is one source. READ means a person or the analyst reads the window."}


def quote_match(quote: str, text: str) -> dict:
    def ctx(i, n):
        return text[max(0, i - 150): i + n + 150]
    i = (text or "").find(quote)
    if quote and i >= 0:
        return {"match": "EXACT", "ratio": 1.0, "context": ctx(i, len(quote))}
    fq, ft = _fold(quote), _fold(text)
    j = ft.find(fq)
    if fq and j >= 0:
        return {"match": "NORMALISED", "ratio": 1.0, "context": ft[max(0, j - 150): j + len(fq) + 150]}
    qw, tw = _words(quote), _words(text)
    if qw and len(tw) >= len(qw):
        best, at = 0.0, 0
        for k in range(len(tw) - len(qw) + 1):
            r = difflib.SequenceMatcher(None, qw, tw[k:k + len(qw)]).ratio()
            if r > best:
                best, at = r, k
        if best >= 0.85:
            return {"match": "NEAR", "ratio": round(best, 2), "context": " ".join(tw[max(0, at - 25): at + len(qw) + 25])}
    frags = [f.strip() for f in re.split(r"\.\.\.|\u2026|\[\.\.\.\]", fq) if f.strip()]
    if len(frags) >= 2:
        pos = 0
        for f in frags:
            pos = ft.find(f, pos)
            if pos < 0:
                break
            pos += len(f)
        else:
            return {"match": "PARTIAL", "ratio": None, "context": "",
                    "note": "every fragment appears in order; read what the cuts removed (OUT_OF_CONTEXT_QUOTE?)"}
    return {"match": "NONE", "ratio": 0.0, "context": ""}
