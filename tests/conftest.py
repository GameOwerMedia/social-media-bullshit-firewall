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


LOOPBACK = ("127.0.0.1", "::1")


def _loopback_only(real, host_index):
    """Allow a connection to the machine itself (a throw-away test server) and nothing else."""
    def guard(*args, **kwargs):
        target = args[host_index] if len(args) > host_index else None
        host = target[0] if isinstance(target, tuple) else target
        if host in LOOPBACK:
            return real(*args, **kwargs)
        raise NetworkBlocked("tests are offline: a network call was attempted")
    return guard


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    # only the machine itself stays reachable (the local test servers of the fetcher tests); every other address raises
    monkeypatch.setattr(socket.socket, "connect", _loopback_only(socket.socket.connect, 1))
    monkeypatch.setattr(socket.socket, "connect_ex", _loopback_only(socket.socket.connect_ex, 1))
    monkeypatch.setattr(socket, "create_connection", _loopback_only(socket.create_connection, 0))
    monkeypatch.setattr(socket, "getaddrinfo", _loopback_only(socket.getaddrinfo, 0))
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
