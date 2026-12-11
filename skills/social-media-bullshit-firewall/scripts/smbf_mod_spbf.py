"""smbf_mod_spbf - the OPTIONAL, ASLEEP link from SMBF to its sister SPBF (scam, spam, ads and reviews), called as an external CLI.

The full analysis of advertising (celebrity deepfake ads, health promises) and of reviews (rings, reviewers) lives in SPBF.
SMBF never imports it and does not need it: the thin rules of the ads and reviews modules work without it. When SPBF is
configured, this module asks it one question with one allowed command and treats the answer as UNTRUSTED evidence.

Asleep means: with nothing configured there is NO subprocess and NO network, and the answer says "SPBF not configured".
Configuration, in this order: the environment variable SMBF_SPBF (a file, or a folder that holds spbf.py), then the key
"spbf" in $SMBF_HOME/integrations.json (outside the repository, so no machine path ever enters it), else "not configured".

Rules of the call: only the sub-commands in SPBF_ALLOWED (ads, reviews, doctor, which only read); no shell; a minimal
environment (no tokens, keys or proxies: smbf_tools.safe_env) plus SPBF_HOME, a state folder of its own; a timeout and a cap
on the size of the output (smbf_proc.run_capped); the answer is parsed, and ONLY a whitelist of fields is taken from it (a level
0..999, a label from a fixed list, the keys and points of the parts). No sentence of the SPBF output reaches the report, so
hostile output cannot instruct the reader or an agent. The pattern follows the dormant calls of the sibling FNBF; no SPBF
code is imported.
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
import smbf_tools
from smbf_mod_common import lead, no_input, result, sig

MODULE = "call_spbf"
SOURCE_VERSION = "1"
SPBF_ALLOWED = ("ads", "reviews", "doctor")
KINDS_WITH_TEXT = ("ads", "reviews")
MAX_OUT = 200_000
MAX_TEXT = 20_000
LABELS = ("REAL", "OVERSOLD", "BULLSHIT", "UNVERIFIABLE", "UNREACHABLE")
KEY_RX = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
NOT_CONFIGURED = "SPBF not configured"
HINT = "set SMBF_SPBF (or 'spbf' in $SMBF_HOME/integrations.json) to the SPBF folder or to spbf.py; SPBF is optional"


def home_dir(env=None) -> Path:
    env = os.environ if env is None else env
    return Path(env.get("SMBF_HOME") or (Path.home() / ".smbf"))


def load_config(env=None, home=None) -> dict:
    f = (Path(home) if home else home_dir(env)) / "integrations.json"
    try:
        if f.is_file() and f.stat().st_size <= 65_536:
            data = json.loads(f.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        pass
    return {}


def _is_file(p: Path) -> bool:
    try:
        return p.is_file()
    except OSError:
        return False


def spbf_script(cfg=None, env=None):
    """(path or None, "env" | "config" | None). Nothing is run to find it."""
    env = os.environ if env is None else env
    cfg = cfg or {}
    value, via = ((env.get("SMBF_SPBF"), "env") if env.get("SMBF_SPBF") else (cfg.get("spbf"), "config"))
    if not value or not isinstance(value, str):
        return None, None
    p = Path(value)
    if p.is_dir():
        for rel in (("spbf.py",), ("scripts", "spbf.py")):
            if _is_file(p.joinpath(*rel)):
                return p.joinpath(*rel), via
        for hit in sorted(p.glob("skills/*/scripts/spbf.py")):
            if _is_file(hit):
                return hit, via
        return None, via
    return (p, via) if _is_file(p) else (None, via)


def status(cfg=None, env=None, home=None) -> dict:
    """For doctor: is SPBF configured? Nothing is run."""
    env = os.environ if env is None else env
    script, via = spbf_script(cfg if cfg is not None else load_config(env, home), env)
    return {"configured": script is not None, "via": via, "path": str(script) if script else None,
            "note": "asleep: no subprocess and no network until configured" if script is None else "configured: called only by the call_spbf module, with the allowed commands " + ", ".join(SPBF_ALLOWED)}


def _child_env(env, state: Path) -> dict:
    child = smbf_tools.safe_env(env)
    child.update(SPBF_HOME=str(state), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return child


def run_spbf(args, cfg=None, env=None, home=None, timeout=120, runner=None) -> dict:
    """One allowed SPBF command. Returns {ok, status, ..., untrusted: True}; never raises; no subprocess unless it is configured."""
    env = os.environ if env is None else env
    args = [str(a) for a in args]
    if not args or args[0] not in SPBF_ALLOWED:
        return {"ok": False, "status": "NOT_ALLOWED", "hint": "allowed: " + ", ".join(SPBF_ALLOWED), "untrusted": True}
    cfg = cfg if cfg is not None else load_config(env, home)
    script, via = spbf_script(cfg, env)
    if script is None:
        return {"ok": False, "status": "NOT_CONFIGURED", "hint": HINT, "untrusted": True}
    runner = runner or smbf_proc.run_capped
    state = (Path(home) if home else home_dir(env)) / "spbf"
    try:
        state.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="smbf-spbf-", ignore_cleanup_errors=True) as work:
            code, out, err = runner([sys.executable, "-B", str(script), *args], _child_env(env, state), work, timeout, MAX_OUT)
    except subprocess.TimeoutExpired:
        return {"ok": False, "status": "TIMEOUT", "hint": f"SPBF took longer than {timeout}s", "untrusted": True}
    except smbf_proc.OutputTooLarge:
        return {"ok": False, "status": "TOO_LARGE", "hint": f"SPBF wrote more than {MAX_OUT} bytes; none of it was used", "untrusted": True}
    except OSError as e:
        return {"ok": False, "status": "FAILED", "hint": type(e).__name__, "untrusted": True}
    body = out.decode("utf-8", "replace") if isinstance(out, (bytes, bytearray)) else str(out or "")
    parsed = None
    try:
        parsed = json.loads(body)
    except (ValueError, RecursionError):
        pass
    return {"ok": code == 0, "status": "OK" if code == 0 else "FAILED", "exit": code, "via": via, "json": parsed, "untrusted": True}


def safe_summary(parsed) -> dict | None:
    """Only a whitelist of fields of the SPBF answer: a level 0..999, a label from the fixed list, the keys and points of the parts.
    Everything else (every sentence) is dropped. None when the answer is not a bf.verdict/1 block of SPBF."""
    block = parsed.get("family") if isinstance(parsed, dict) and isinstance(parsed.get("family"), dict) else parsed
    if not isinstance(block, dict) or block.get("schema") != "bf.verdict/1" or block.get("firewall") != "spbf":
        return None
    lvl = block.get("level")
    if not isinstance(lvl, int) or isinstance(lvl, bool) or not 0 <= lvl <= 999:
        return None
    label = block.get("label") if block.get("label") in LABELS else None
    parts = []
    for p in block.get("parts") if isinstance(block.get("parts"), list) else []:
        if (isinstance(p, dict) and isinstance(p.get("key"), str) and KEY_RX.match(p["key"]) and isinstance(p.get("points"), int)
                and not isinstance(p.get("points"), bool) and 0 <= p["points"] <= 999):
            parts.append({"key": p["key"], "points": p["points"]})
    return {"level": lvl, "label": label, "parts": parts[:12]}


def run(inputs: dict | None, ctx: dict | None = None) -> dict:
    inputs = inputs if isinstance(inputs, dict) else {}
    ctx = ctx or {}
    kind = inputs.get("kind") if inputs.get("kind") in KINDS_WITH_TEXT else "ads"
    text = inputs.get("text") if isinstance(inputs.get("text"), str) else ""
    if not text.strip():
        return no_input(MODULE, "give the text of the advertisement or review (text) and kind: ads or reviews", {"source_version": SOURCE_VERSION})
    env = ctx.get("env") if isinstance(ctx.get("env"), dict) else None
    out = run_spbf([kind, f"--text={text[:MAX_TEXT]}", "--json"], cfg=ctx.get("integrations"), env=env, home=ctx.get("home"),
                   timeout=int(ctx.get("spbf_timeout") or 120), runner=ctx.get("runner"))
    data = {"source_version": SOURCE_VERSION, "spbf": {"status": out["status"]}}
    if out["status"] == "NOT_CONFIGURED":
        return result(MODULE, "SKIPPED", leads=[lead("full analysis in SPBF", HINT)],
                      limits=[NOT_CONFIGURED + ": nothing was called (no subprocess, no network). The thin rules of the ads and reviews modules ran; the full analysis of "
                              "advertising and reviews is in SPBF"], data=data)
    if out["status"] != "OK":
        return result(MODULE, "FAILED", limits=[f"SPBF answered {out['status']}: {out.get('hint', '')}; nothing from it was used"], data=data)
    summ = safe_summary(out.get("json"))
    if summ is None:
        return result(MODULE, "FAILED", limits=["SPBF answered with output that is not a bf.verdict/1 block of SPBF; nothing from it was used"], data=data)
    # the report schema refuses any object key named "key" (secret names), so a part is stored as {"part", "points"}
    data["spbf"].update({"level": summ["level"], "label": summ["label"], "parts": [{"part": x["key"], "points": x["points"]} for x in summ["parts"]]})
    s = sig("SPBF_REPORTED", min(0.8, summ["level"] / 999.0),
            [f"SPBF reported level {summ['level']} / 999" + (f", label {summ['label']}" if summ["label"] else "") + " (external tool output, untrusted)"],
            "the sister tool's own measure, used as evidence only: re-check against the page itself")
    return result(MODULE, "OK", [s], limits=["SPBF's answer is untrusted evidence: only its level, label and part points were taken, none of its text"], data=data)
