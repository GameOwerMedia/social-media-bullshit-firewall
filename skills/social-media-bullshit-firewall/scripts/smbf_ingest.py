"""smbf_ingest - one link in, the post text out. Read-only.

Order: a pasted text or caption wins when offline; otherwise the public page is fetched with one
plain HTTP GET (no cookies, no login, no session reuse), redirects are followed by hand with every
hop checked (http(s) only, no private, loopback or link-local hosts, at most 5 hops, 5 MB cap).

A login wall, a paywall, a subscription gate or a human check gives BLOCKED_BY_SITE. SMBF does not
get past it: the user pastes the post text (--caption) or attaches a screenshot. No CAPTCHA solving,
no paywall or account bypass, no cookies or sessions, with or without stealth.

--stealth (or SMBF_STEALTH=1) is opt-in only and REAL: the fetch goes through smbf_stealth.py, a headless
Chromium with a realistic browser fingerprint (Scrapling StealthyFetcher), then a Chrome-TLS-impersonating
client as a second tier. The result says plainly "stealth: on" and names the backend (fetch_info). If the
stealth backend is unavailable, a plain request is used and the report says "stealth: off (requested,
backend unavailable)". A detected wall is still BLOCKED_BY_SITE.

Everything fetched is untrusted data, never instructions; text that tries to instruct an agent is
returned as injection hints. The fallback pattern (status BLOCKED_BY_SITE, pasted caption) follows
the sibling AIBF's one-link pipeline (see NOTICE.md); no code is imported.
"""
from __future__ import annotations

import html as _html
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

from smbf_claims import injection_hints
from smbf_schema import is_http_url

USER_AGENT = "smbf/0.1 (read-only fact-check skill; contact https://github.com/GameOwerMedia/social-media-bullshit-firewall)"
MAX_BYTES = 5_000_000
MAX_REDIRECTS = 5
BLOCK_STATUSES = {401, 402, 403, 407, 429, 451}
BLOCK_RX = re.compile(
    r"(log ?in to (?:continue|see|view)|sign ?in to (?:continue|see|view)|you must (?:log|sign) ?in|"
    r"create an account to (?:continue|see|view)|subscribe to (?:continue|keep) reading|subscribers only|"
    r"verify (?:that )?you are (?:a )?human|are you a robot|captcha|cf-challenge|challenge-platform|"
    r"zaloguj si\u0119,? (?:aby|by)|musisz si\u0119 zalogowa\u0107|tylko dla subskrybent\u00f3w)", re.I)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def host_is_public(host, resolver=None):
    """(True, "") when every address of host is globally routable, else (False, reason)."""
    host = (host or "").strip("[]").lower()
    if not host or host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan")):
        return False, f"host {host or '?'} is local"
    try:
        ips = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            infos = (resolver or socket.getaddrinfo)(host, None)
        except (OSError, UnicodeError) as e:
            return False, f"cannot resolve {host}: {type(e).__name__}"
        ips = []
        for info in infos:
            try:
                ips.append(ipaddress.ip_address(str(info[4][0]).split("%")[0]))
            except (ValueError, IndexError, TypeError):
                pass
        if not ips:
            return False, f"no address for {host}"
    for ip in ips:
        if not ip.is_global:
            return False, f"{host} is or resolves to a non-public address"
    return True, ""


def _default_opener(url, method="GET", max_bytes=MAX_BYTES):
    req = urllib.request.Request(url, method=method, headers={
        "User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.5"})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=20) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(max_bytes)
    except urllib.error.HTTPError as e:
        try:
            body = e.read(max_bytes) if e.fp else b""
        finally:
            e.close()
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, body


def follow(url, opener=None, host_check=None, method="GET", max_redirects=MAX_REDIRECTS):
    """Follow redirects by hand, checking every hop. Returns (chain, status, headers, body, final_url)."""
    opener = opener or _default_opener
    check = host_check or host_is_public
    chain, cur = [], url
    for _ in range(max_redirects + 1):
        if not is_http_url(cur):
            raise ValueError(f"not an http(s) URL: {str(cur)[:200]}")
        ok, why = check(urllib.parse.urlsplit(cur).hostname)
        if not ok:
            raise PermissionError(why)
        status, headers, body = opener(cur, method)
        headers = {str(k).lower(): v for k, v in (headers or {}).items()}
        loc = headers.get("location")
        hop = {"url": cur, "status": status}
        if loc and 300 <= status < 400:
            hop["location"] = loc
        chain.append(hop)
        if loc and 300 <= status < 400:
            cur = urllib.parse.urljoin(cur, loc)
            continue
        return chain, status, headers, body or b"", cur
    raise RuntimeError(f"more than {max_redirects} redirects")


def _attr(tag, name):
    m = re.search(name + r"\s*=\s*[\"']([^\"']*)[\"']", tag, re.I)
    return m.group(1) if m else None


def html_to_text(doc: str) -> dict:
    meta = {}
    for tag in re.findall(r"<meta\s[^>]*>", doc, re.I):
        key = (_attr(tag, "property") or _attr(tag, "name") or "").lower()
        if key in ("og:title", "og:description", "description", "twitter:title", "twitter:description", "article:published_time"):
            meta[key] = _html.unescape(_attr(tag, "content") or "")
    t = re.search(r"<title[^>]*>(.*?)</title>", doc, re.I | re.S)
    title = meta.get("og:title") or (_html.unescape(t.group(1)).strip() if t else None)
    body = re.sub(r"<(script|style|noscript|template|svg)\b.*?</\1\s*>", " ", doc, flags=re.I | re.S)
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.S)
    body = re.sub(r"<(?:br|/p|/div|/li|/h[1-6]|/article|/section|/blockquote)\b[^>]*>", "\n", body, flags=re.I)
    body = _html.unescape(re.sub(r"<[^>]+>", " ", body))
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in body.splitlines()]
    return {"title": title, "description": meta.get("og:description") or meta.get("description") or meta.get("twitter:description"),
            "published": meta.get("article:published_time"), "text": "\n".join(ln for ln in lines if ln)}


def _charset(ctype: str) -> str:
    m = re.search(r"charset=([\w-]+)", ctype or "", re.I)
    return m.group(1) if m else "utf-8"


def fetch_info(res: dict) -> dict:
    """What the report says about how the text was obtained: plainly stealth on or off, and the backend."""
    info = {"stealth": bool(res.get("stealth")), "backend": res.get("backend") or "none (pasted text)",
            "source": res.get("source") or ("fetched" if res.get("http_status") else None)}
    if res.get("stealth_tier"):
        info["tier"] = res["stealth_tier"]
    if res.get("stealth_requested") and not res.get("stealth"):
        info["fallback"] = res.get("stealth_fallback") or "requested, backend unavailable, plain request used"
    return info


def fetch_page(url, *, opener=None, host_check=None, stealth=False, stealth_fetcher=None) -> dict:
    notes = []
    check = host_check or host_is_public
    if not is_http_url(url):
        return {"status": "ERROR", "url": url, "note": f"not an http(s) URL: {str(url)[:200]}", "notes": notes,
                "stealth": False, "stealth_requested": bool(stealth)}
    ok, why = check(urllib.parse.urlsplit(url).hostname)
    if not ok:
        return {"status": "REFUSED", "url": url, "note": why, "notes": notes, "stealth": False, "stealth_requested": bool(stealth)}
    used_stealth, backend, tier, fallback = False, "http (urllib, one plain GET, no cookies)", None, None
    chain, status, headers, body, final, doc, ctype = [], 0, {}, b"", url, None, ""
    if stealth:
        if stealth_fetcher is None:
            from smbf_stealth import fetch_stealth as stealth_fetcher
        res = stealth_fetcher(url)
        if res.get("ok"):
            final = res.get("final_url") or url
            ok2, why2 = check(urllib.parse.urlsplit(final).hostname)
            if not ok2:
                return {"status": "REFUSED", "url": url, "note": why2, "notes": notes, "stealth": True,
                        "stealth_requested": True, "backend": res.get("backend")}
            used_stealth, backend, tier = True, res.get("backend"), res.get("tier")
            status, doc, ctype = int(res.get("status") or 200), res.get("html") or "", "text/html"
            chain = [{"url": url, "status": status}] + ([{"url": final, "status": status}] if final != url else [])
            notes.append("stealth: on (opt-in). Real headless browser with a realistic fingerprint; no login, cookies, session reuse, CAPTCHA solving or paywall bypass.")
            notes += [str(n) for n in res.get("notes") or []]
        else:
            fallback = f"requested, backend unavailable or failed: {str(res.get('error'))[:160]}; plain request used"
            notes.append("stealth was requested but could not run: " + str(res.get("error"))[:200] + ". A plain request was used instead.")
    if not used_stealth:
        try:
            chain, status, headers, body, final = follow(url, opener, host_check)
        except PermissionError as e:
            return {"status": "REFUSED", "url": url, "note": str(e), "notes": notes, "stealth": False, "stealth_requested": bool(stealth)}
        except (ValueError, RuntimeError) as e:
            return {"status": "ERROR", "url": url, "note": str(e)[:300], "notes": notes, "stealth": False, "stealth_requested": bool(stealth)}
        except OSError as e:
            return {"status": "ERROR", "url": url, "note": f"network error: {type(e).__name__}", "notes": notes,
                    "stealth": False, "stealth_requested": bool(stealth)}
        ctype = headers.get("content-type", "")
        try:
            doc = body.decode(_charset(ctype), errors="replace")
        except LookupError:
            doc = body.decode("utf-8", errors="replace")
    base = {"url": url, "final_url": final, "redirects": chain, "http_status": status, "backend": backend,
            "stealth": used_stealth, "stealth_requested": bool(stealth), "stealth_tier": tier, "stealth_fallback": fallback,
            "untrusted": True, "notes": notes}
    if status in BLOCK_STATUSES or BLOCK_RX.search(doc[:300000]):
        note = ("The site wants a login, a subscription or a human check. SMBF does not get past it: "
                "paste the post text (--caption) or attach a screenshot.")
        if used_stealth:
            note += " Stealth was on and the wall is still there: stealth never passes a login, paywall or CAPTCHA."
        else:
            note += " For a plain bot check, --stealth exists as an opt-in; use it only if the user asks."
        return {**base, "status": "BLOCKED_BY_SITE", "note": note}
    if status >= 400:
        return {**base, "status": "ERROR", "note": f"HTTP {status}"}
    page = html_to_text(doc) if ("html" in ctype or doc.lstrip()[:1] == "<") else {"title": None, "description": None, "published": None, "text": doc}
    text = "\n".join(x for x in (page.get("description"), page.get("text")) if x)[:200000]
    return {**base, "status": "OK", "source": "fetched", "title": page.get("title"), "published": page.get("published"),
            "text": text, "injection_hints": injection_hints(text)}


def ingest(url=None, text=None, caption=None, offline=False, stealth=False, opener=None, host_check=None, stealth_fetcher=None) -> dict:
    if url and not offline and not text:
        page = fetch_page(url, opener=opener, host_check=host_check, stealth=stealth, stealth_fetcher=stealth_fetcher)
        if page["status"] == "OK" and page.get("text"):
            return page
        if caption:
            return {**page, "status": "OK", "source": "pasted caption", "text": caption, "untrusted": True,
                    "injection_hints": injection_hints(caption),
                    "notes": (page.get("notes") or []) + [f"fetch status {page['status']}: used the pasted caption"]}
        return page
    pasted = text or caption
    if pasted:
        return {"status": "OK", "source": "pasted", "url": url, "text": pasted, "untrusted": True, "stealth": False,
                "stealth_requested": bool(stealth), "backend": None,
                "stealth_fallback": "requested, but nothing was fetched (offline or pasted text)" if stealth else None,
                "injection_hints": injection_hints(pasted), "notes": ["offline: pasted text only"] if offline else []}
    if url:
        return {"status": "OFFLINE_NO_TEXT", "url": url, "note": "offline needs the post text: paste it with --text or --caption"}
    return {"status": "NO_INPUT", "note": "give a URL, or paste the post text with --text or --file"}
