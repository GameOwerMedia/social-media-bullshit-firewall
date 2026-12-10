import sys
import time

import smbf_proc


def test_run_returns_output_and_code():
    code, out, err = smbf_proc.run([sys.executable, "-c", "print('hi')"], 30)
    assert code == 0 and out.strip() == "hi"


def test_missing_program_is_127_not_an_exception():
    code, out, err = smbf_proc.run(["definitely-not-a-real-program-smbf"], 5)
    assert code == 127 and "cannot start" in err


def test_timeout_kills_the_process_and_returns_124():
    code, out, err = smbf_proc.run([sys.executable, "-c", "import time; time.sleep(30)"], 1)
    assert code == 124 and "timed out" in err


def _alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(handle)
        return code.value == 259  # STILL_ACTIVE
    import os
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:  # a zombie that nobody waits for is gone for our purpose
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return True


_PARENT = ("import subprocess, sys, time; "
           "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)']); "
           "open(sys.argv[1], 'w').write(str(p.pid)); time.sleep(120)")


def test_timeout_ends_the_whole_process_tree_not_only_the_parent(tmp_path):
    """A headless browser is a grandchild of its worker: ending the parent alone leaves it running (POSIX before the fix)."""
    pidfile = tmp_path / "grandchild.pid"
    code, out, err = smbf_proc.run([sys.executable, "-c", _PARENT, str(pidfile)], 8)
    assert code == 124, (code, err)
    assert pidfile.exists(), "the parent never started its child"
    pid = int(pidfile.read_text())
    deadline = time.time() + 15
    while _alive(pid) and time.time() < deadline:
        time.sleep(0.1)
    assert not _alive(pid), f"grandchild {pid} outlived its worker"


def test_posix_tools_start_in_their_own_process_group(monkeypatch):
    monkeypatch.setattr(smbf_proc.sys, "platform", "linux")
    assert smbf_proc._spawn_kwargs() == {"start_new_session": True}
    monkeypatch.setattr(smbf_proc.sys, "platform", "win32")
    assert "start_new_session" not in smbf_proc._spawn_kwargs()
