"""smbf_tools - find optional external tools without any machine-specific default path.

Nothing in SMBF points at a folder of one computer. A tool is looked up in this order:

1. its own environment variable (SMBF_MAIGRET, SMBF_EXIFTOOL, SMBF_C2PATOOL, SMBF_FFMPEG, SMBF_FFPROBE, SMBF_YTDLP,
   SMBF_STEALTH_PYTHON, SMBF_TEARDOWN_PYTHON, SMBF_TEARDOWN_MODELS, SMBF_TEARDOWN_HOME);
2. SMBF_TOOLS_DIR, a folder that holds optional tools in a fixed layout (see docs/install.md);
3. PATH (executables only);
4. for the teardown models and home folders only: a per-user cache folder (~/.cache/smbf/teardown/...).

If none of these has the tool, the caller reports it as missing and skips that part.
"""
from __future__ import annotations

import glob
import os
import shutil
from pathlib import Path

EXE = (".exe", ".cmd", ".bat") if os.name == "nt" else ("",)

# The only variables a child program (exiftool, yt-dlp, maigret, the stealth worker, the teardown) gets from the caller's
# environment. API keys, proxies and everything else are left out: a helper that parses a hostile file or page never sees them.
SAFE_ENV_KEYS = ("PATH", "SystemRoot", "SYSTEMROOT", "windir", "TEMP", "TMP", "TMPDIR", "COMSPEC", "PATHEXT", "LANG", "LC_ALL",
                 "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "ProgramData", "XDG_CACHE_HOME",
                 "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")


def safe_env(src=None, extra=None) -> dict:
    """A whitelisted copy of the environment for a child program, never the whole of it."""
    src = os.environ if src is None else src
    env = {k: src[k] for k in SAFE_ENV_KEYS if k in src}
    env.update(extra or {})
    return env

# relative places under SMBF_TOOLS_DIR that are tried for each tool
LAYOUT = {
    "maigret": ("maigret/maigret", "maigret"),
    "exiftool": ("exiftool/exiftool", "exiftool", "exiftool/*/exiftool"),
    "c2patool": ("c2patool/c2patool", "c2patool", "c2patool/*/c2patool"),
    "ffmpeg": ("ffmpeg/ffmpeg", "ffmpeg", "ffmpeg/*/bin/ffmpeg"),
    "ffprobe": ("ffprobe/ffprobe", "ffprobe", "ffmpeg/*/bin/ffprobe"),
    "yt-dlp": ("yt-dlp/yt-dlp", "yt-dlp"),
}


def tools_dir(env=None) -> Path | None:
    env = os.environ if env is None else env
    d = (env.get("SMBF_TOOLS_DIR") or "").strip()
    return Path(d) if d else None


def _under(root: Path, rel: str) -> list[Path]:
    out = []
    names = [rel + ext for ext in EXE] + ([rel] if "" not in EXE else [])
    for pattern in names:
        for stem in sorted(glob.glob(str(root / pattern))):
            cand = Path(stem)
            if cand.is_file():
                out.append(cand)
    return out


def find_program(name: str, env_var: str, env=None, use_path: bool = True) -> str | None:
    """An executable: its own variable, then SMBF_TOOLS_DIR/<layout>, then PATH. None when it is not found."""
    env = os.environ if env is None else env
    own = (env.get(env_var) or "").strip()
    if own and Path(own).is_file():
        return own
    root = tools_dir(env)
    if root:
        for rel in LAYOUT.get(name, (name,)):
            hit = _under(root, rel)
            if hit:
                return str(hit[0])
    if use_path:
        found = shutil.which(name, path=env.get("PATH"))
        if found:
            return found
    return None


def venv_python(root: Path) -> Path | None:
    for rel in ("smbf-venv/Scripts/python.exe", "smbf-venv/bin/python", "smbf-venv/bin/python3"):
        cand = root / rel
        if cand.is_file():
            return cand
    return None


def find_python(env_var: str, env=None) -> str | None:
    """A Python interpreter of an optional venv: its own variable, then SMBF_TOOLS_DIR/smbf-venv. None when not found."""
    env = os.environ if env is None else env
    own = (env.get(env_var) or "").strip()
    if own and Path(own).is_file():
        return own
    root = tools_dir(env)
    if root:
        hit = venv_python(root)
        if hit:
            return str(hit)
    return None


def find_dir(env_var: str, rel: str, fallback: str, env=None) -> Path:
    """A folder (models, state, browsers): its own variable, then SMBF_TOOLS_DIR/<rel>, then the per-user cache."""
    env = os.environ if env is None else env
    own = (env.get(env_var) or "").strip()
    if own:
        return Path(own)
    root = tools_dir(env)
    if root:
        return root / rel
    return user_cache(env) / fallback


def user_cache(env=None) -> Path:
    env = os.environ if env is None else env
    if os.name == "nt" and env.get("LOCALAPPDATA"):
        return Path(env["LOCALAPPDATA"]) / "smbf"
    if env.get("XDG_CACHE_HOME"):
        return Path(env["XDG_CACHE_HOME"]) / "smbf"
    home = env.get("HOME") or str(Path.home())
    return Path(home) / ".cache" / "smbf"
