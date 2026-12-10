"""smbf_domains - public infrastructure of domains linked in a post.

Covers only: registration data through RDAP over HTTPS (rdap.org bootstrap, the modern WHOIS; a plain
port-43 WHOIS query is the fallback for TLDs without RDAP, for example many ccTLDs),
DNS addresses, the hosting network of those addresses (RDAP for IP networks: network name,
organisation, country and, where the registry gives it, the origin AS), and the redirect chain of
a linked URL. It never touches accounts or people.

A poster's IP address is not public. SMBF does not try to obtain it: no tracking links, no pixels,
no "click here" lures, no requests to platforms for account data. The addresses in this module are
the web servers of linked domains, which every visitor's browser contacts anyway.

Every request goes through smbf_ingest.follow: http(s) only, non-public hosts refused,
redirects checked hop by hop, connections pinned to the checked address (smbf_net); the WHOIS socket is pinned the same way. Responses are data. Standard library only (dnspython is not needed).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import socket
import urllib.parse

import smbf_net
from smbf_ingest import follow, host_is_public
from smbf_schema import host_of, is_http_url

RDAP = "https://rdap.org"
POSTER_IP_NOTE = ("A poster's IP address is not public, and SMBF does not try to obtain it. This section covers only "
                  "the public infrastructure of domains linked in the post: RDAP registration, DNS, hosting network and redirects.")
SOCIAL = {"x.com", "twitter.com", "t.co", "facebook.com", "fb.watch", "instagram.com", "tiktok.com", "youtube.com", "youtu.be",
          "linkedin.com", "threads.net", "threads.com", "reddit.com", "bsky.app", "t.me", "mastodon.social"}
SHORTENERS = {"bit.ly", "tinyurl.com", "goo.gl", "ow.ly", "is.gd", "cutt.ly", "shorturl.at", "buff.ly", "rebrand.ly", "t.ly", "tiny.cc", "lnkd.in"}
SECOND_LEVEL = {"co.uk", "org.uk", "ac.uk", "gov.uk", "com.pl", "org.pl", "net.pl", "gov.pl", "edu.pl", "com.au", "net.au",
                "co.jp", "com.br", "com.ua", "co.nz", "com.tr", "co.in"}
URL_RX = re.compile(r"https?://[^\s<>\"')\]]+", re.I)


def registrable(host: str) -> str:
    parts = (host or "").lower().strip(".").split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in SECOND_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else (host or "")


def links_in(text: str) -> list:
    """External links in the post, in order, without the social platforms themselves."""
    out, seen = [], set()
    for u in URL_RX.findall(text or ""):
        u = u.rstrip(".,;:!?")
        d = registrable(host_of(u))
        if d and d not in SOCIAL and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _get_json(url, fetch, check):
    chain, status, headers, body, final = follow(url, fetch, check)
    if status != 200:
        raise ValueError(f"HTTP {status} from {host_of(final)}")
    return json.loads(body.decode("utf-8", "replace")), final


def _vcard_fn(entity):
    arr = entity.get("vcardArray") if isinstance(entity, dict) else None
    for item in (arr[1] if isinstance(arr, list) and len(arr) > 1 else []):
        if isinstance(item, list) and len(item) >= 4 and item[0] == "fn":
            return item[3]
    return None


def parse_rdap_domain(d: dict) -> dict:
    events = {e.get("eventAction"): e.get("eventDate") for e in d.get("events") or [] if isinstance(e, dict)}
    registrar = None
    for ent in d.get("entities") or []:
        if isinstance(ent, dict) and "registrar" in (ent.get("roles") or []):
            registrar = _vcard_fn(ent) or ent.get("handle")
    return {"domain": (d.get("ldhName") or "").lower() or None, "registrar": registrar,
            "registered": events.get("registration"), "expires": events.get("expiration"),
            "last_changed": events.get("last changed"),
            "nameservers": sorted((n.get("ldhName") or "").lower() for n in d.get("nameservers") or [] if isinstance(n, dict)),
            "status": d.get("status") or []}


def parse_rdap_ip(d: dict) -> dict:
    asn = None
    if d.get("arin_originas0_originautnums"):
        asn = f"AS{d['arin_originas0_originautnums'][0]}"
    org = None
    for ent in d.get("entities") or []:
        if isinstance(ent, dict) and set(ent.get("roles") or []) & {"registrant", "administrative"}:
            org = org or _vcard_fn(ent)
    rng = f"{d.get('startAddress')} - {d.get('endAddress')}" if d.get("startAddress") else None
    return {"network": d.get("name"), "handle": d.get("handle"), "range": rng, "country": d.get("country"), "asn": asn, "org": org}


def dns_lookup(host: str, resolver=None) -> dict:
    try:
        infos = (resolver or socket.getaddrinfo)(host, None)
    except (OSError, UnicodeError) as e:
        return {"error": type(e).__name__}
    a, aaaa = set(), set()
    for info in infos:
        ip = str(info[4][0])
        (aaaa if ":" in ip else a).add(ip)
    return {"a": sorted(a), "aaaa": sorted(aaaa)}


def _age_days(date_str, today=None):
    try:
        d = dt.datetime.fromisoformat(str(date_str).replace("Z", "+00:00")).date()
    except ValueError:
        return None
    return ((today or dt.date.today()) - d).days


WHOIS_FIELDS = (
    ("registrar", re.compile(r"^\s*(?:registrar|REGISTRAR)\s*:\s*(.+)$", re.I | re.M)),
    ("registered", re.compile(r"^\s*(?:creation date|created|registered|domain registration date)\s*:\s*(.+)$", re.I | re.M)),
    ("expires", re.compile(r"^\s*(?:registry expiry date|expiry date|expires|renewal date|paid-till)\s*:\s*(.+)$", re.I | re.M)),
)
WHOIS_NS = re.compile(r"^\s*(?:name server|nserver|nameserver)\s*:\s*(\S+)", re.I | re.M)


def _connect_checked(address, timeout):
    """Port-43 connection to a host that is resolved once and checked at connect time (no DNS rebinding window)."""
    return smbf_net.connect_public(address[0], address[1], timeout)


def whois_query(server: str, query: str, connect=None, timeout=15, max_bytes=100_000) -> str:
    conn = connect or _connect_checked
    with conn((server, 43), timeout) as s:
        s.sendall((query + "\r\n").encode("ascii", "ignore"))
        chunks, size = [], 0
        while size < max_bytes:
            b = s.recv(4096)
            if not b:
                break
            chunks.append(b)
            size += len(b)
    return b"".join(chunks).decode("utf-8", "replace")


def _norm_date(s: str) -> str:
    m = re.match(r"\s*(\d{4})[-./](\d{2})[-./](\d{2})(?:[T ](\d{2}:\d{2}:\d{2}))?", s or "")
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" + (f"T{m.group(4)}Z" if m.group(4) else "") if m else (s or "").strip()[:40]


def parse_whois(text: str) -> dict:
    """Only registration facts; personal contact data in a WHOIS answer is never copied."""
    out = {}
    for key, rx in WHOIS_FIELDS:
        m = rx.search(text or "")
        if m:
            out[key] = _norm_date(m.group(1)) if key in ("registered", "expires") else m.group(1).strip()[:120]
    ns = sorted({n.lower().rstrip(".") for n in WHOIS_NS.findall(text or "")})
    if ns:
        out["nameservers"] = ns
    return out


def whois_lookup(domain: str, connect=None, host_check=None) -> dict:
    """Port-43 WHOIS fallback: ask IANA which server answers for the TLD, then ask that server."""
    check = host_check or host_is_public
    try:
        tld = domain.rsplit(".", 1)[-1]
        iana = whois_query("whois.iana.org", tld, connect)
        m = re.search(r"^\s*(?:refer|whois)\s*:\s*(\S+)", iana, re.I | re.M)
        if not m:
            return {"error": "IANA names no WHOIS server for this TLD"}
        server = m.group(1).strip().lower()
        ok, why = check(server)
        if not ok:
            return {"error": f"refused WHOIS server: {why}"}
        data = parse_whois(whois_query(server, domain, connect))
        if not data:
            return {"error": f"{server} returned no registration fields"}
        return {**data, "source": f"whois {server}"}
    except (OSError, UnicodeError, ValueError) as e:
        return {"error": f"whois failed: {type(e).__name__}"}


def analyze(target: str, *, fetch=None, resolver=None, host_check=None, today=None, max_ips=2, whois_connect=None) -> dict:
    url = target if is_http_url(target) else None
    host = host_of(target) if url else target.lower().strip().strip(".")
    out = {"target": target, "domain": registrable(host), "host": host, "flags": [], "note": POSTER_IP_NOTE}
    check = host_check or (lambda h: host_is_public(h, resolver))
    ok, why = check(host)
    if not ok:
        out["error"] = f"refused: {why}"
        return out
    errors = (PermissionError, ValueError, RuntimeError, OSError)
    if url:
        try:
            chain, _status, _headers, _body, final = follow(url, fetch, check, method="HEAD")
            out["redirects"], out["final_url"] = chain, final
            fd = registrable(host_of(final))
            if fd != out["domain"]:
                out["flags"].append(f"redirects to another domain: {fd}")
        except errors as e:
            out["redirects_error"] = str(e)[:200]
    if out["domain"] in SHORTENERS:
        out["flags"].append("link shortener: the real target is only known after the redirect")
    try:
        d, src = _get_json(f"{RDAP}/domain/{urllib.parse.quote(out['domain'])}", fetch, check)
        out["rdap"] = {**parse_rdap_domain(d), "source": src}
        age = _age_days(out["rdap"].get("registered") or "", today)
        if age is not None:
            out["rdap"]["age_days"] = age
            if age < 30:
                out["flags"].append(f"domain registered {age} days ago")
    except errors as e:
        out["rdap"] = {"error": str(e)[:200]}
    except json.JSONDecodeError:
        out["rdap"] = {"error": "RDAP answer was not JSON"}
    if isinstance(out.get("rdap"), dict) and out["rdap"].get("error"):
        wh = whois_lookup(out["domain"], whois_connect, check)
        out["whois"] = wh
        age = _age_days(wh.get("registered") or "", today)
        if age is not None:
            wh["age_days"] = age
            if age < 30:
                out["flags"].append(f"domain registered {age} days ago")
    out["dns"] = dns_lookup(host, resolver)
    hosting = []
    for ip in (out["dns"].get("a") or [])[:max_ips] + (out["dns"].get("aaaa") or [])[:1]:
        try:
            d, src = _get_json(f"{RDAP}/ip/{ip}", fetch, check)
            hosting.append({"ip": ip, **parse_rdap_ip(d), "source": src})
        except errors as e:
            hosting.append({"ip": ip, "error": str(e)[:200]})
        except json.JSONDecodeError:
            hosting.append({"ip": ip, "error": "RDAP answer was not JSON"})
    out["hosting"] = hosting
    return out
