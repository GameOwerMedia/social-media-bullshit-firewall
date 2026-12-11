"""smbf_proc - run an external tool as a subprocess: hidden window, below-normal priority, hard timeout.

Tools are only ever started as separate programs from an argument list (never through a shell), so a
GPL tool such as exiftool is called, not linked. On timeout the whole process tree is ended, so a headless browser
cannot outlive its worker: taskkill /T on Windows; on Linux and macOS each tool starts in its own session (and so its
own process group, start_new_session) and the whole group is ended with one signal.
"""
from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import tempfile
import time

import smbf_tools

CREATE_NO_WINDOW = 0x08000000
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def _flags() -> int:
    return (CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS) if sys.platform == "win32" else 0


def _spawn_kwargs() -> dict:
    """Windows: hidden window and low priority. POSIX: a new session, so the child leads its own process group."""
    return {"creationflags": _flags()} if sys.platform == "win32" else {"start_new_session": True}


def _taskkill() -> str:
    root = os.environ.get("SystemRoot") or os.environ.get("WINDIR") or r"C:\Windows"
    return os.path.join(root, "System32", "taskkill.exe")


def kill_tree(pid: int) -> bool:
    """End the process and everything it started. Returns True when the kill succeeded. Never raises."""
    try:
        if sys.platform == "win32":
            r = subprocess.run([_taskkill(), "/PID", str(pid), "/T", "/F"], capture_output=True,
                               creationflags=CREATE_NO_WINDOW, timeout=20)
            return r.returncode == 0
        # the child leads its own group (see _spawn_kwargs), so the group id is its pid
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            os.kill(pid, signal.SIGKILL)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def run(cmd, timeout=60, env=None, cwd=None):
    """Return (code, stdout, stderr). 127 = cannot start, 124 = timed out (the process tree was ended).
    The child gets a whitelisted environment (smbf_tools.safe_env) unless the caller passes its own: no API keys, no proxies."""
    if env is None:
        env = smbf_tools.safe_env()
    with (tempfile.TemporaryDirectory(prefix="smbf-cwd-", ignore_cleanup_errors=True)
          if cwd is None else contextlib.nullcontext(cwd)) as workdir:
        try:
            p = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 encoding="utf-8", errors="replace", env=env, cwd=workdir, **_spawn_kwargs())
        except OSError as e:
            return 127, "", f"cannot start {cmd[0]}: {type(e).__name__}"
        try:
            out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            killed = kill_tree(p.pid)
            if not killed or p.poll() is None:
                try:
                    p.kill()
                except OSError:
                    pass
                try:
                    p.wait(timeout=10)
                except subprocess.SubprocessError:
                    pass
            try:
                out, err = p.communicate(timeout=10)
            except subprocess.SubprocessError:
                try:
                    p.kill()
                except OSError:
                    pass
                try:
                    p.wait(timeout=10)
                except subprocess.SubprocessError:
                    pass
                out, err = "", ""
            return 124, out or "", (err or "") + f"timed out after {timeout}s"
        return p.returncode, out, err


class OutputTooLarge(Exception):
    """The child wrote more than its cap to stdout or stderr; it was ended and none of its output is to be used."""


def run_capped(argv, env, cwd, timeout, max_out, max_err=1_000_000, read_err=20_000):
    """Run a program with its output going to two files in ``cwd`` and return (code, stdout bytes, first ``read_err`` bytes of
    stderr). The files are watched while the child runs: when stdout passes ``max_out`` or stderr passes ``max_err`` bytes the
    whole process tree is ended and OutputTooLarge is raised, so a runaway child cannot fill the disk; after ``timeout``
    seconds it is ended and subprocess.TimeoutExpired is raised. Never through a shell, stdin closed."""
    out_path, err_path = os.path.join(cwd, ".smbf-stdout"), os.path.join(cwd, ".smbf-stderr")
    too_large, timed_out = None, False
    with open(out_path, "wb") as fo, open(err_path, "wb") as fe:
        p = subprocess.Popen([str(a) for a in argv], stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, cwd=cwd, env=env, shell=False,
                             **_spawn_kwargs())
        end = time.monotonic() + timeout
        while True:
            try:
                p.wait(timeout=0.05)
                break
            except subprocess.TimeoutExpired:
                pass
            if os.path.getsize(out_path) > max_out:
                too_large = "stdout"
            elif os.path.getsize(err_path) > max_err:
                too_large = "stderr"
            timed_out = time.monotonic() > end
            if too_large or timed_out:
                if not kill_tree(p.pid) or p.poll() is None:
                    try:
                        p.kill()
                    except OSError:
                        pass
                try:
                    p.wait(timeout=10)
                except subprocess.SubprocessError:
                    pass
                break
    if too_large is None and os.path.getsize(out_path) > max_out:
        too_large = "stdout"
    if too_large is None and os.path.getsize(err_path) > max_err:      # a child that wrote it all and exited inside one poll
        too_large = "stderr"
    if too_large:
        raise OutputTooLarge(too_large)
    if timed_out:
        raise subprocess.TimeoutExpired(list(argv), timeout)
    with open(out_path, "rb") as f:
        out = f.read(max_out + 1)
    with open(err_path, "rb") as f:
        return p.returncode, out, f.read(read_err)
