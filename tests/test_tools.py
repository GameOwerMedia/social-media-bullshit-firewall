"""Optional tools are found through environment variables and PATH, never through a path of one computer."""
import os
import re
from pathlib import Path

import pytest

import smbf_handles as H
import smbf_media as ME
import smbf_stealth as ST
import smbf_teardown as TD
import smbf_tools as T

ROOT = Path(__file__).resolve().parent.parent
EXE = ".exe" if os.name == "nt" else ""


def _exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n", encoding="utf-8")
    path.chmod(0o755)  # shutil.which only returns files with the executable bit on POSIX
    return path


@pytest.fixture
def env(monkeypatch):
    for k in list(os.environ):
        if k.startswith("SMBF_"):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PATH", "")
    return monkeypatch


def test_own_variable_wins(env, tmp_path):
    own = _exe(tmp_path / "own" / ("exiftool" + EXE))
    tools = tmp_path / "tools"
    _exe(tools / "exiftool" / ("exiftool" + EXE))
    env.setenv("SMBF_EXIFTOOL", str(own))
    env.setenv("SMBF_TOOLS_DIR", str(tools))
    assert ME.find_tool("exiftool") == str(own)


def test_tools_dir_layout_and_versioned_subfolder(env, tmp_path):
    tools = tmp_path / "tools"
    exif = _exe(tools / "exiftool" / "exiftool-1.0_64" / ("exiftool" + EXE))
    c2pa = _exe(tools / "c2patool" / "c2patool" / ("c2patool" + EXE))
    env.setenv("SMBF_TOOLS_DIR", str(tools))
    assert Path(ME.find_tool("exiftool")) == exif
    assert Path(ME.find_tool("c2patool")) == c2pa


def test_path_is_the_last_resort(env, tmp_path):
    bindir = tmp_path / "bin"
    tool = _exe(bindir / ("c2patool" + EXE))
    env.setenv("PATH", str(bindir))
    if os.name == "nt":
        env.setenv("PATHEXT", ".EXE;.CMD")
    assert Path(ME.find_tool("c2patool")).resolve() == tool.resolve()


def test_missing_tool_is_none_not_a_guess(env):
    assert ME.find_tool("exiftool") is None
    assert H.maigret_path() == ""


def test_variable_pointing_nowhere_falls_through(env, tmp_path):
    tools = tmp_path / "tools"
    real = _exe(tools / "maigret" / ("maigret" + (".cmd" if os.name == "nt" else "")))
    env.setenv("SMBF_MAIGRET", str(tmp_path / "does-not-exist.cmd"))
    env.setenv("SMBF_TOOLS_DIR", str(tools))
    assert Path(H.maigret_path()) == real


def test_maigret_missing_is_tool_missing(env):
    res = H.lookup("fictional_handle", opt_in=True, public_confirmed=True)
    assert res["status"] == "TOOL_MISSING"


def test_python_venvs_from_variable_then_tools_dir(env, tmp_path):
    tools = tmp_path / "tools"
    venv = _exe(tools / "smbf-venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
    env.setenv("SMBF_TOOLS_DIR", str(tools))
    assert Path(ST.worker_python()) == venv
    assert Path(TD.python_path()) == venv
    own = _exe(tmp_path / "other" / ("python" + EXE))
    env.setenv("SMBF_TEARDOWN_PYTHON", str(own))
    assert Path(TD.python_path()) == own
    assert Path(ST.worker_python()) == venv


def test_no_python_venv_means_none(env):
    assert ST.worker_python() is None and TD.python_path() is None


def test_folders_variable_tools_dir_then_user_cache(env, tmp_path):
    env.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    env.setenv("HOME", str(tmp_path / "home"))
    env.delenv("XDG_CACHE_HOME", raising=False)
    cache = T.user_cache()
    assert TD.models_dir() == cache / "teardown" / "models"
    assert TD.home_dir() == cache / "teardown" / "home"
    tools = tmp_path / "tools"
    env.setenv("SMBF_TOOLS_DIR", str(tools))
    assert TD.models_dir() == tools / "smbf-teardown" / "models"
    env.setenv("SMBF_TEARDOWN_MODELS", str(tmp_path / "m"))
    assert TD.models_dir() == tmp_path / "m"


DRIVE_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/](?:Users|CACHE|OSINT|REPOS|PUBLIC|SMBF)\b", re.I)


def test_repository_has_no_machine_specific_default_paths():
    bad = []
    for p in ROOT.rglob("*"):
        if not p.is_file() or {".git", "__pycache__", ".pytest_cache"} & set(p.parts) or p.suffix.lower() in {".png", ".gif", ".mp4", ".jpg", ".pyc"}:
            continue
        if "vendor" in p.parts and p.name != "MODIFICATIONS.md":
            continue  # vendored upstream code lists the usual system browser locations
        if p.name == "test_tools.py":
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if DRIVE_PATH.search(line):
                bad.append(f"{p.relative_to(ROOT).as_posix()}:{n}")
    assert not bad, bad
