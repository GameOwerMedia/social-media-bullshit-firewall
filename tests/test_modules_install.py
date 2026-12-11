"""After an install into a temporary home the modules and their rule packs are there and start: the shell installer on POSIX, the PowerShell
installer on Windows. Nothing is written outside the temporary home."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL = "social-media-bullshit-firewall"
RULES = sorted(p.name for p in (ROOT / "skills" / SKILL / "scripts" / "rules").glob("*.json"))
posix_only = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("sh"), reason="POSIX shell installer")


def _powershell():
    return shutil.which("pwsh") or shutil.which("powershell")


windows_only = pytest.mark.skipif(sys.platform != "win32" or not _powershell(), reason="PowerShell installer is for Windows")


def _check_installed(installed: Path, env):
    assert sorted(p.name for p in (installed / "scripts" / "rules").glob("*.json")) == RULES
    r = subprocess.run([sys.executable, str(installed / "scripts" / "smbf.py"), "modules", "--json"], capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    assert len(json.loads(r.stdout)["modules"]) == 10
    r = subprocess.run([sys.executable, str(installed / "scripts" / "smbf.py"), "money", "--text", "Guaranteed 40% a month, no risk."], capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0 and "MONEY_RETURN_EXTREME" in r.stdout, r.stderr


@posix_only
def test_install_sh_copies_the_rule_packs_and_the_modules_start(tmp_path, clean_env):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    env = {**clean_env, "HOME": str(home)}
    r = subprocess.run(["sh", str(ROOT / "install.sh"), "--source", str(ROOT), "--agent", "claude"], capture_output=True, text=True, env=env, timeout=180)
    assert r.returncode == 0, r.stderr
    assert "modules ok" in r.stdout
    _check_installed(home / ".claude" / "skills" / SKILL, env)


@windows_only
def test_install_ps1_copies_the_rule_packs_and_the_modules_start(tmp_path, clean_env):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    env = {**clean_env, "USERPROFILE": str(home), "HOME": str(home), "LOCALAPPDATA": str(home / "AppData" / "Local"), "APPDATA": str(home / "AppData" / "Roaming")}
    r = subprocess.run([_powershell(), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "install.ps1"), "-Source", str(ROOT), "-Agent", "claude"],
                       capture_output=True, text=True, env=env, timeout=240, cwd=str(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "modules ok" in r.stdout
    _check_installed(home / ".claude" / "skills" / SKILL, env)
