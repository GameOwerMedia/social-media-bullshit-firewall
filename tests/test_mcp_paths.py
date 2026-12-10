"""The two MCP tools that take a local path (analyze_media, teardown_video) validate it before anything runs: one regular
file, readable, under a size cap, no link followed, and a clean error instead of a traceback. compare_with gets the same."""
import os

import pytest

import smbf_mcp as M


def _file(tmp_path, name="clip.mp4", data=b"x" * 64):
    p = tmp_path / name
    p.write_bytes(data)
    return str(p)


def test_a_regular_small_file_passes_the_door(tmp_path):
    path = _file(tmp_path)
    assert M._local_file(path, 1024) == (path, None)


@pytest.mark.parametrize("bad", [None, 5, "", "   ", "a\x00b", "x" * 5000, ["a"]])
def test_odd_values_are_refused_with_a_note(bad):
    got, err = M._local_file(bad, 1024)
    assert got is None and err["status"] == "ERROR" and err["note"]


def test_directory_missing_file_and_oversize_are_refused(tmp_path):
    assert M._local_file(str(tmp_path), 1024)[1]["note"].endswith("not a regular file (a folder, a device or a pipe)")
    assert M._local_file(str(tmp_path / "nope.mp4"), 1024)[1]["note"].endswith("no such file")
    big = _file(tmp_path, "big.mp4", b"x" * 5000)
    assert "larger than the limit of 4096 bytes" in M._local_file(big, 4096)[1]["note"]


def test_a_symbolic_link_is_not_followed(tmp_path):
    target = _file(tmp_path)
    link = tmp_path / "link.mp4"
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        pytest.skip("this account cannot create a symbolic link")
    got, err = M._local_file(str(link), 1024)
    assert got is None and "link is not followed" in err["note"]
    assert M.analyze_media(str(link))["status"] == "ERROR"


def test_analyze_media_errors_are_clean(tmp_path, monkeypatch):
    assert M.analyze_media(str(tmp_path))["status"] == "ERROR"
    assert M.analyze_media(None)["status"] == "ERROR"
    monkeypatch.setattr(M, "MAX_MEDIA_BYTES", 10)
    r = M.analyze_media(_file(tmp_path, "pic.jpg", b"x" * 100))
    assert r["status"] == "ERROR" and "larger than" in r["note"]
    monkeypatch.setattr(M, "MAX_MEDIA_BYTES", 1024)
    import smbf_media as ME

    def boom(*a, **k):
        raise RuntimeError("secret detail that must not leak")
    monkeypatch.setattr(ME, "analyze", boom)
    r = M.analyze_media(_file(tmp_path, "pic.jpg"))
    assert r == {"status": "ERROR", "note": "the analysis failed (RuntimeError)"}


def test_teardown_validates_both_paths_before_it_starts_a_job(tmp_path, monkeypatch):
    import smbf_teardown as TD

    def started(*a, **k):
        raise AssertionError("the teardown must not start for a bad path")
    monkeypatch.setattr(TD, "teardown", started)
    video = _file(tmp_path)
    assert M.teardown_video(str(tmp_path))["status"] == "ERROR"
    r = M.teardown_video(video, compare_with=str(tmp_path))                 # a folder as compare_with
    assert r["status"] == "ERROR" and r["note"].startswith("compare_with:")
    r = M.teardown_video(video, compare_with=str(tmp_path / "missing.json"))
    assert r["status"] == "ERROR" and "no such file" in r["note"]
    monkeypatch.setattr(M, "MAX_FINGERPRINT_BYTES", 10)
    fp = _file(tmp_path, "fp.json", b"{" + b" " * 100 + b"}")
    r = M.teardown_video(video, compare_with=fp)
    assert r["status"] == "ERROR" and "compare_with" in r["note"] and "larger than" in r["note"]
