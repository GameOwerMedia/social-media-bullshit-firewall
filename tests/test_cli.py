import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "social-media-bullshit-firewall" / "scripts" / "smbf.py"
FX = Path(__file__).resolve().parent / "fixtures"


def run(env, *args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=120)


def test_claims(clean_env):
    r = run(clean_env, "claims", "--file", FX / "post_claims.txt")
    assert r.returncode == 0, r.stderr
    assert len(json.loads(r.stdout)["candidates"]) == 7


def test_validate_level_render(clean_env, tmp_path):
    assert run(clean_env, "validate", FX / "report_valid.json").stdout.strip() == "valid"
    assert json.loads(run(clean_env, "level", FX / "report_valid.json").stdout)["level"] == 861
    assert "**BULLSHIT LEVEL: 861 / 999**" in run(clean_env, "render", FX / "report_valid.json", "--lang", "pl").stdout
    bad = json.loads((FX / "report_valid.json").read_text(encoding="utf-8"))
    bad["claims"][2]["verdict"] = "FALSE"
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(bad), encoding="utf-8")
    r = run(clean_env, "validate", p)
    assert r.returncode == 1 and "INVALID" in r.stdout


def test_offline_check_writes_report(clean_env, tmp_path):
    out = tmp_path / "check"
    r = run(clean_env, "check", "--offline", "--file", FX / "post_claims.txt", "--posts", FX / "posts_coordinated.json",
            "--account", FX / "account_botlike.json", "--out", out)
    assert r.returncode == 0, r.stderr
    rep = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert rep["status"] == "DRAFT" and rep["red_flags"]
    md = (out / "report.md").read_text(encoding="utf-8")
    assert "/ 999**" in md and "A meme scale built from named parts, not a verdict." in md
    assert run(clean_env, "validate", out / "report.json").returncode == 0


def test_offline_without_text_asks_for_it(clean_env):
    r = run(clean_env, "check", "https://x.com/acct/status/1", "--offline")
    assert r.returncode == 3 and "OFFLINE_NO_TEXT" in r.stdout


def test_handles_refused_without_opt_in(clean_env):
    r = run(clean_env, "handles", "fictional_handle", "--public")
    assert r.returncode == 2 and "opt-in" in r.stderr


def test_verify_quote_doctor(clean_env, tmp_path):
    v = json.loads(run(clean_env, "verify", "--spec", FX / "verify" / "claim.json").stdout)
    assert v["independent_origins"] == 2
    q = json.loads(run(clean_env, "quote", "--quote", "rose to 12% in November", "--file", FX / "verify" / "office.txt").stdout)
    assert q["match"] == "EXACT"
    d = json.loads(run(clean_env, "doctor").stdout)
    assert d["level_max"] == 999 and d["stealth_default"] is False
    assert d["stealth"]["default"] == "off" and "opt-in" in d["stealth"]["note"]
    assert {"exiftool", "c2patool", "ffmpeg", "yt-dlp", "rapidocr", "faster_whisper"} <= set(d["media_tools"])


def test_cross_exam_cli(clean_env):
    r = run(clean_env, "cross-exam", "--a", FX / "judge_a.json", "--family-a", "claude", "--b", FX / "judge_b.json", "--family-b", "claude")
    assert r.returncode == 2
    r = run(clean_env, "cross-exam", "--a", FX / "judge_a.json", "--family-a", "claude", "--b", FX / "judge_b.json", "--family-b", "grok")
    assert r.returncode == 0 and "HARD-SPLIT" in r.stdout


def test_offline_check_report_says_stealth_off(clean_env, tmp_path):
    out = tmp_path / "c2"
    assert run(clean_env, "check", "--offline", "--file", FX / "post_claims.txt", "--out", out).returncode == 0
    rep = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert rep["fetch"]["stealth"] is False
    assert "stealth: off" in (out / "report.md").read_text(encoding="utf-8")


def test_offline_stealth_request_is_recorded_not_run(clean_env, tmp_path):
    out = tmp_path / "c3"
    r = run(clean_env, "check", "--offline", "--stealth", "--file", FX / "post_claims.txt", "--out", out)
    assert r.returncode == 0, r.stderr
    rep = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert rep["fetch"]["stealth"] is False and "fallback" in rep["fetch"]


def test_media_command_without_tools_degrades(clean_env, tmp_path):
    f = tmp_path / "pic.jpg"
    f.write_bytes(b"not really a jpeg")
    env = dict(clean_env, SMBF_EXIFTOOL=str(tmp_path / "nope"), SMBF_C2PATOOL=str(tmp_path / "nope"))
    r = run(env, "media", f)
    assert r.returncode == 0, r.stderr
    res = json.loads(r.stdout)
    assert res["kind"] == "image" and res["untrusted"] is True and "ai_signals" in res
    assert run(env, "media", tmp_path / "missing.jpg").returncode == 2


def test_check_with_media_adds_media_part_and_separate_ai_signals(monkeypatch, capsys, tmp_path):
    import smbf
    import smbf_media as ME

    def fake(path, **kw):
        return {"file": "flood-photo.jpg", "kind": "image", "status": "OK", "exif_status": "OK", "untrusted": True,
                "c2pa": {"c2pa": "no manifest"}, "notes": [], "injection_hints": [],
                "ai_signals": [{"signal": "visual artifacts", "modality": "media", "confidence": 0.7, "evidence": ["e"], "tool": "t"}]}
    monkeypatch.setattr(ME, "analyze", fake)
    monkeypatch.setenv("SMBF_HOME", str(tmp_path / "h"))
    f = tmp_path / "flood-photo.jpg"
    f.write_bytes(b"x")
    out = tmp_path / "o"
    code = smbf.main(["check", "--offline", "--file", str(FX / "post_claims.txt"), "--media", str(f), "--out", str(out)])
    assert code == 0
    rep = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert rep["media"][0]["file"] == "flood-photo.jpg"
    assert [s["modality"] for s in rep["ai_signals"] if s["signal"] == "visual artifacts"] == ["media"]
    md = (out / "report.md").read_text(encoding="utf-8")
    assert "## AI media signals" in md and "| AI media | 35 |" in md


def test_doctor_exit_code_follows_what_is_required(clean_env, tmp_path):
    env = {**clean_env, "PATH": str(tmp_path / "empty-path")}  # no optional tool can be found
    ok = run(env, "doctor")
    d = json.loads(ok.stdout)
    assert ok.returncode == 0 and d["ok"] is True and d["required"] == ["python", "engine"] and d["missing_required"] == []
    bad = run(env, "doctor", "--require", "exiftool,ffmpeg")
    assert bad.returncode == 1 and "MISSING (required): exiftool, ffmpeg" in bad.stderr
    assert json.loads(bad.stdout)["ok"] is False
    assert run(env, "doctor", "--require", "not-a-tool").returncode == 1  # a typo must not pass as "nothing required"


def test_doctor_never_reports_a_tool_as_present_with_an_empty_path(monkeypatch):
    """Before the fix Path("").exists() is True, so a missing maigret was reported as present."""
    import smbf
    monkeypatch.setattr(smbf.H, "maigret_path", lambda: "")
    rep = smbf.doctor_report(["maigret"])
    assert rep["maigret"] == {"path": "", "present": False}
    assert rep["missing_required"] == ["maigret"] and rep["ok"] is False
    monkeypatch.setattr(smbf.ME, "tool_status", lambda: {"exiftool": {"present": True, "path": ""}, "c2patool": {"present": False, "path": None},
                                                         "ffmpeg": {"present": False, "path": None}, "ffprobe": {"present": False, "path": None},
                                                         "yt-dlp": {"present": False, "path": None}})
    assert "exiftool" in smbf.doctor_report(["exiftool"])["missing_required"]
