"""smbf_proc - run an external tool as a subprocess: hidden window, below-normal priority, hard timeout.

Tools are only ever started as separate programs from an argument list (never through a shell), so a
GPL tool such as exiftool is called, not linked. On timeout the whole process tree is killed by PID
(taskkill /T on Windows), so a headless browser cannot outlive its worker.
"""
from __future__ import annotations

import os
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def _flags() -> int:
    return (CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS) if sys.platform == "win32" else 0


def kill_tree(pid: int) -> None:
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=CREATE_NO_WINDOW, timeout=20)
        else:
            os.kill(pid, 9)
    except (OSError, subprocess.SubprocessError):
        pass


def run(cmd, timeout=60, env=None, cwd=None):
    """Return (code, stdout, stderr). 127 = cannot start, 124 = timed out (the process tree was killed)."""
    try:
        p = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             encoding="utf-8", errors="replace", env=env, cwd=cwd, creationflags=_flags())
    except OSError as e:
        return 127, "", f"cannot start {cmd[0]}: {type(e).__name__}"
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(p.pid)
        try:
            out, err = p.communicate(timeout=10)
        except subprocess.SubprocessError:
            out, err = "", ""
        return 124, out or "", (err or "") + f"timed out after {timeout}s"
    return p.returncode, out, err
