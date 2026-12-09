"""Every test is offline: sockets and DNS raise, SMBF_* variables are cleared, state goes to a temp dir."""
import os
import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "social-media-bullshit-firewall" / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))


class NetworkBlocked(RuntimeError):
    pass


def _blocked(*args, **kwargs):
    raise NetworkBlocked("tests are offline: a network call was attempted")


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setattr(socket.socket, "connect", _blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", _blocked)
    monkeypatch.setattr(socket, "create_connection", _blocked)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked)
    for k in list(os.environ):
        if k.startswith("SMBF_"):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("SMBF_HOME", str(tmp_path / "smbf-home"))
    # a test must never start the real teardown (a Python venv with opencv and onnxruntime, minutes of CPU)
    monkeypatch.setenv("SMBF_TEARDOWN_PYTHON", str(tmp_path / "no-teardown-python"))
    # a test must never start the real headless browser, whatever is installed on this machine
    monkeypatch.setenv("SMBF_STEALTH_PYTHON", str(tmp_path / "no-stealth-python"))
    yield


@pytest.fixture
def fx():
    return FIXTURES


@pytest.fixture
def clean_env(tmp_path):
    # a minimal environment on purpose: never a copy of the real one, so a failing test cannot print secrets
    keep = ("PATH", "SystemRoot", "SYSTEMROOT", "windir", "TEMP", "TMP", "COMSPEC", "PATHEXT", "LANG", "LC_ALL")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update({"SMBF_HOME": str(tmp_path / "smbf-home"), "PYTHONUTF8": "1", "SMBF_STEALTH_PYTHON": str(tmp_path / "no-stealth-python"),
                "SMBF_TEARDOWN_PYTHON": str(tmp_path / "no-teardown-python")})
    return env
