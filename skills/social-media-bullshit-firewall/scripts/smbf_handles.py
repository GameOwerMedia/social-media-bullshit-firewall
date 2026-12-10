r"""smbf_handles - opt-in lookup of a PUBLIC handle through a maigret you installed yourself.

The adapter runs the maigret program found through SMBF_MAIGRET, SMBF_TOOLS_DIR or PATH (tested with maigret 0.6.7, MIT;
you may point SMBF_MAIGRET at a wrapper script of your own). It never imports maigret and never installs anything.

Rules (docs/ethics-and-limits.md):
  - opt-in only: --opt-in or SMBF_HANDLES=1, per run;
  - public handles only: the caller confirms (--public) that the handle belongs to a public account,
    such as the post's author speaking in public, a public figure or an organisation;
  - handles only: emails, phone numbers and personal names are refused. Email-based checks
    (holehe-style tools, OsintHunter's email_accounts module) are excluded from SMBF;
  - no doxxing of private persons: the report keeps only the site name and the public profile URL,
    not the names, bios, links or other fields maigret extracts;
  - a same-named profile elsewhere is a lead, not proof that it is the same person.
SMBF itself never passes --ai, --web, cookies, --db, --force-update, a cloudflare bypass or neo4j to maigret (build_command
refuses them, with a real exception, not an assert); a wrapper of your own is optional and not shipped here.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import smbf_proc
import smbf_tools as T

HANDLE_RX = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]{1,39}$")
SITE_RX = re.compile(r"^[A-Za-z0-9 ._\-]{1,40}$")
REFUSED_ARGS = {"--ai", "--ai-model", "--web", "--cookies-jar-file", "--force-update", "--db", "--cloudflare-bypass",
                "--neo4j", "-a", "--all-sites"}


class Refused(Exception):
    pass


def maigret_path() -> str:
    """SMBF_MAIGRET, else SMBF_TOOLS_DIR/maigret/..., else PATH; "" when maigret is nowhere (the caller reports TOOL_MISSING)."""
    return T.find_program("maigret", "SMBF_MAIGRET") or ""


def opt_in_enabled(flag: bool) -> bool:
    return bool(flag) or os.environ.get("SMBF_HANDLES") == "1"


def check_handle(handle: str) -> str:
    h = (handle or "").strip()
    if h.startswith("@"):
        h = h[1:]
    if "@" in h:
        raise Refused("this looks like an email address: SMBF looks up public handles only; email checks are excluded")
    if re.fullmatch(r"\+?[\d\s\-().]{7,}", h):
        raise Refused("this looks like a phone number: SMBF looks up public handles only")
    if " " in h:
        raise Refused("this looks like a personal name: SMBF does not search people by name")
    if not HANDLE_RX.fullmatch(h):
        raise Refused("not a valid handle (letters, digits, _ . - ; 2 to 40 characters)")
    return h


def build_command(handle: str, outdir, sites=None, top_sites=100, maigret=None) -> list:
    cmd = [maigret or maigret_path(), handle, "--json", "simple", "--folderoutput", str(outdir), "--no-color", "--no-progressbar"]
    if sites:
        for s in sites:
            cmd += ["--site", s]
    else:
        cmd += ["--top-sites", str(top_sites)]
    bad = set(cmd) & REFUSED_ARGS
    if bad:  # a real check: an assert vanishes under python -O
        raise Refused(f"refused maigret option(s): {', '.join(sorted(bad))}")
    return cmd


def parse_results(outdir) -> list:
    """Keep only the site and the public profile URL of claimed accounts."""
    found = {}
    for f in sorted(Path(outdir).glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        for site, info in data.items():
            if not isinstance(info, dict):
                continue
            st = info.get("status")
            status = st.get("status") if isinstance(st, dict) else st
            url = info.get("url_user") or (st.get("url") if isinstance(st, dict) else None)
            if str(status).lower() == "claimed" and isinstance(url, str) and url.startswith(("http://", "https://")):
                found[site] = url
    return [{"site": s, "url": u} for s, u in sorted(found.items())]


def _run(cmd, timeout):
    code, out, err = smbf_proc.run(cmd, timeout)  # own process group, whole tree ended on timeout
    if code == 124:
        raise subprocess.TimeoutExpired(cmd, timeout)
    return subprocess.CompletedProcess(cmd, code, out, err)


def lookup(handle, *, opt_in=False, public_confirmed=False, sites=None, top_sites=100, runner=None,
           maigret=None, workdir=None, timeout=900) -> dict:
    if not opt_in_enabled(opt_in):
        raise Refused("handle lookup is opt-in: pass --opt-in (or set SMBF_HANDLES=1) for this run")
    if not public_confirmed:
        raise Refused("confirm with --public that this is a public account (the post's author, a public figure or an "
                      "organisation); SMBF does not look up private persons")
    h = check_handle(handle)
    for s in sites or []:
        if not SITE_RX.fullmatch(s):
            raise Refused(f"invalid site name: {s[:40]}")
    top_sites = max(1, min(500, int(top_sites)))
    tool = maigret or maigret_path()
    base = {"handle": h, "tool": "maigret (see docs/osint-tools.md)", "opt_in": True, "public": True,
            "note": "A profile with the same handle on another site is a lead, not proof it is the same person."}
    if runner is None and (not tool or not Path(tool).exists()):
        return {**base, "status": "TOOL_MISSING", "sites_found": [], "detail": "maigret not found; set SMBF_MAIGRET, SMBF_TOOLS_DIR or put it on PATH"}
    outdir = Path(workdir or tempfile.mkdtemp(prefix="smbf-maigret-"))
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = build_command(h, outdir, sites, top_sites, tool)
    try:
        r = (runner or _run)(cmd, timeout)
        code = getattr(r, "returncode", 1)
    except subprocess.TimeoutExpired:
        return {**base, "status": "TIMEOUT", "sites_found": parse_results(outdir)}
    return {**base, "status": "OK" if code == 0 else "TOOL_ERROR", "sites_found": parse_results(outdir)}
