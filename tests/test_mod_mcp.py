"""MCP analyze_module: offline, text only, no file path, the dormant SPBF call is not exposed."""
import json
import subprocess
from pathlib import Path

import smbf_mcp as M
import smbf_schema as S

EX = Path(__file__).resolve().parent.parent / "examples" / "modules"


def test_analyze_module_runs_a_module_on_text_and_returns_a_valid_result():
    res = M.analyze_module("money", {"text": "A steady 40% a month, risk-free."})
    assert res["module"] == "money" and res["status"] == "OK" and S.check_module_result(res) == []
    assert any(s["kind"] == "MONEY_RETURN_EXTREME" for s in res["signals"])


def test_analyze_module_takes_the_example_inputs_of_every_module_but_the_dormant_one():
    for name, fname in (("trend", "trend"), ("career", "career"), ("ads", "ads"), ("reviews", "reviews"), ("catfish", "catfish"),
                        ("youtube", "youtube"), ("guru", "guru"), ("deepfake", "deepfake")):
        res = M.analyze_module(name, json.loads((EX / (fname + ".json")).read_text(encoding="utf-8")))
        assert res["module"] == name and S.check_module_result(res) == [], name


def test_analyze_module_refuses_an_unknown_module_and_the_dormant_spbf_call():
    assert "error" in M.analyze_module("nope", {})
    assert "error" in M.analyze_module("call_spbf", {"text": "x"})
    assert "command line" in M.analyze_module("call_spbf", {"text": "x"})["error"]


def test_analyze_module_refuses_a_local_file_path_anywhere_in_the_input():
    for bad in ({"screenshots": [{"file": "C:/x.png"}]}, {"file": "x"}, {"a": {"b": [{"path": "/etc/passwd"}]}}, {"compare": "x.png"}):
        res = M.analyze_module("money", bad)
        assert "error" in res and "file path" in res["error"], bad


def test_analyze_module_refuses_a_wrong_input_type_and_an_oversized_input():
    assert "error" in M.analyze_module("money", ["not", "an", "object"])
    assert "error" in M.analyze_module("money", {"text": "x" * (M.MAX_MODULE_INPUT + 10)})


def test_analyze_module_starts_no_process_and_opens_no_connection(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a process or a connection was started")
    monkeypatch.setattr(subprocess, "run", boom)
    monkeypatch.setattr(subprocess, "Popen", boom)
    assert M.analyze_module("youtube", {"url": "https://www.youtube.com/watch?v=abc"})["status"] == "SKIPPED"
    assert M.analyze_module("career", {"url": "https://www.linkedin.com/posts/x"})["status"] == "BLOCKED_BY_SITE"


def test_analyze_module_is_documented_and_listed():
    assert "analyze_module" in M.TOOLS and len(M.TOOLS["analyze_module"].__doc__) > 200
    assert "analyze_module" in M.__doc__ and "no local file path" in M.TOOLS["analyze_module"].__doc__.lower()
