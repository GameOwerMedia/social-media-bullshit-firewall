"""A real stdio smoke test of the MCP server: start it, list the tools, call one offline tool. Needs the optional MCP SDK."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SMBF = Path(__file__).resolve().parent.parent / "skills" / "social-media-bullshit-firewall" / "scripts" / "smbf.py"
EXPECTED = {"extract_claims", "analyze_signals", "validate_report", "render_report", "check_post", "analyze_media", "teardown_video", "influencer_rating",
            "judge_pack", "cross_exam",
            "research_start", "research_plan", "research_results", "research_fetch", "research_read", "research_evidence", "research_gaps", "research_next_round", "gate", "gate_judge_pack", "read_public", "analyze_module"}

pytestmark = pytest.mark.skipif(importlib.util.find_spec("mcp") is None, reason="optional MCP SDK not installed")


def rpc(proc, msg):
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    if "id" not in msg:
        return None
    while True:
        line = proc.stdout.readline()
        assert line, "the server closed stdout: " + proc.stderr.read()[-500:]
        reply = json.loads(line)
        if reply.get("id") == msg["id"]:
            return reply


def test_server_lists_tools_and_answers_over_stdio(clean_env):
    # the profile variables only let the child find user-level site-packages; no other variable of the real environment is passed
    env = {**clean_env, **{k: os.environ[k] for k in ("USERPROFILE", "APPDATA", "LOCALAPPDATA", "HOME") if k in os.environ}}
    proc = subprocess.Popen([sys.executable, str(SMBF), "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", env=env)
    try:
        init = rpc(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                          "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "smoke", "version": "0"}}})
        assert init["result"]["serverInfo"]["name"] == "smbf"
        rpc(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools = rpc(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
        assert {t["name"] for t in tools} == EXPECTED
        call = rpc(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                          "params": {"name": "extract_claims", "arguments": {"text": "Who did this?"}}})
        assert "QUESTION" in json.dumps(call["result"])
    finally:
        proc.kill()
        proc.wait(timeout=10)
        proc.stdin.close()
        proc.stdout.close()
        proc.stderr.close()
