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
    """A headless browser is a grandchild of its worker: ending the parent alone leaves it running (POSIX before the fix).
    The worker is started with the arguments run() uses and ended with the function run() calls on a timeout."""
    import subprocess
    pidfile = tmp_path / "grandchild.pid"
    p = subprocess.Popen([sys.executable, "-c", _PARENT, str(pidfile)], **smbf_proc._spawn_kwargs())
    try:
        deadline = time.time() + 60
        while time.time() < deadline and not (pidfile.exists() and pidfile.read_text().strip().isdigit()):
            time.sleep(0.1)  # the file is created before the pid is written into it
        assert pidfile.exists() and pidfile.read_text().strip().isdigit(), "the parent never started its child"
        pid = int(pidfile.read_text())
        assert _alive(pid)
        smbf_proc.kill_tree(p.pid)
        deadline = time.time() + 20
        while _alive(pid) and time.time() < deadline:
            time.sleep(0.1)
        assert not _alive(pid), f"grandchild {pid} outlived its worker"
    finally:
        smbf_proc.kill_tree(p.pid)
        p.wait(timeout=20)


def test_run_calls_the_tree_ending_function_on_timeout(monkeypatch):
    real, called = smbf_proc.kill_tree, []
    monkeypatch.setattr(smbf_proc, "kill_tree", lambda pid: (called.append(pid), real(pid)))
    code, out, err = smbf_proc.run([sys.executable, "-c", "import time; time.sleep(30)"], 1)
    assert code == 124 and len(called) == 1


def test_posix_tools_start_in_their_own_process_group(monkeypatch):
    monkeypatch.setattr(smbf_proc.sys, "platform", "linux")
    assert smbf_proc._spawn_kwargs() == {"start_new_session": True}
    monkeypatch.setattr(smbf_proc.sys, "platform", "win32")
    assert "start_new_session" not in smbf_proc._spawn_kwargs()


def test_child_programs_get_a_whitelisted_environment_without_keys(monkeypatch):
    """exiftool, yt-dlp, maigret and friends parse hostile files and pages: they must not see API keys or proxies."""
    name = "ANTHROPIC_" + "API_KEY"
    monkeypatch.setenv(name, "fictional-value-not-a-key")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example.com:3128")
    code, out, err = smbf_proc.run([sys.executable, "-c", f"import os; print(os.environ.get('{name}'), os.environ.get('HTTPS_PROXY'))"], 30)
    assert code == 0 and out.strip() == "None None", (out, err)
