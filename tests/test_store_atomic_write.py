"""atomic_write keeps retrying a Windows PermissionError for about three seconds, and never retries it elsewhere."""
import os
import time

import pytest

import smbf_store as S


def _flaky_replace(fails):
    real = os.replace
    state = {"left": fails, "calls": 0}

    def replace(src, dst):
        state["calls"] += 1
        if state["left"] > 0:
            state["left"] -= 1
            raise PermissionError(13, "the file is in use")
        return real(src, dst)
    return replace, state


@pytest.mark.skipif(os.name != "nt", reason="the retry exists for Windows sharing violations")
def test_a_long_run_of_permission_errors_is_waited_out(tmp_path, monkeypatch):
    replace, state = _flaky_replace(250)                    # far beyond the old 10 attempts, inside the new 300
    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    target = tmp_path / "x" / "file.json"
    S.atomic_write(target, b"{}")
    assert target.read_bytes() == b"{}" and state["calls"] == 251
    assert not [p for p in target.parent.iterdir() if p.name.startswith(".tmp-")]


@pytest.mark.skipif(os.name != "nt", reason="the retry exists for Windows sharing violations")
def test_permission_errors_that_never_stop_raise_after_the_limit_and_leave_no_temp_file(tmp_path, monkeypatch):
    replace, state = _flaky_replace(10_000)
    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        S.atomic_write(tmp_path / "file.json", b"{}")
    assert state["calls"] == S.REPLACE_ATTEMPTS == 300
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tmp-")]


@pytest.mark.skipif(os.name == "nt", reason="elsewhere a PermissionError is a real one and is not retried")
def test_permission_error_is_not_retried_off_windows(tmp_path, monkeypatch):
    replace, state = _flaky_replace(3)
    monkeypatch.setattr(os, "replace", replace)
    with pytest.raises(PermissionError):
        S.atomic_write(tmp_path / "file.json", b"{}")
    assert state["calls"] == 1
