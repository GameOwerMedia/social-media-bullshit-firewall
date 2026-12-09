"""Install paths for every agent: files exist, snippets parse, claims in the docs match the code, installers run on this checkout."""
import base64
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "social-media-bullshit-firewall"
INSTALL = (ROOT / "docs" / "install.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
FILES = ["install.sh", "install.ps1", "docs/install.md", "CLAUDE.md", "GEMINI.md", "gemini-extension.json", ".cursor/rules/smbf.mdc",
         ".github/copilot-instructions.md", ".windsurf/rules/smbf.md"]


def test_files_exist():
    assert [f for f in FILES if not (ROOT / f).is_file()] == []


def test_readme_has_one_click_install_under_the_trailer_and_above_the_rest():
    i_video, i_install, i_rest = (README.index(h) for h in ("## Watch the video", "## Install in one click", "## One post, one report"))
    assert i_video < i_install < i_rest
    section = README[i_install:i_rest]
    for needle in ("install.sh | sh", "install.ps1 | iex", "/plugin marketplace add GameOwerMedia/social-media-bullshit-firewall",
                   "/plugin install smbf@social-media-bullshit-firewall", "codex mcp add smbf", "gemini extensions install",
                   "uvx --from", "Cursor", "VS Code", "Windsurf", "Devin", "Copilot", "Claude Desktop"):
        assert needle in section, needle


def test_plugin_and_marketplace_match_the_install_commands():
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert plugin["name"] == "smbf" and market["name"] == "social-media-bullshit-firewall"
    assert [p["name"] for p in market["plugins"]] == ["smbf"] and market["plugins"][0]["source"] == "./"
    assert plugin["version"] == market["plugins"][0]["version"] == market["metadata"]["version"]
    assert json.loads((ROOT / "gemini-extension.json").read_text(encoding="utf-8"))["contextFileName"] == "GEMINI.md"


def test_documented_mcp_tools_are_the_real_tools():
    import smbf_mcp
    para = next(p for p in INSTALL.split("\n\n") if p.startswith("Tools (all read-only):"))
    line = para.split("Through", 1)[0]
    assert set(re.findall(r"\x60(\w+)\x60", line)) == set(smbf_mcp.TOOLS)
    assert all(t in (ROOT / "AGENTS.md").read_text(encoding="utf-8") for t in ("judge_pack", "cross_exam"))


def test_json_snippets_parse_and_the_deeplinks_decode():
    blocks = re.findall(r"\x60\x60\x60json\n(.*?)\n\x60\x60\x60", INSTALL, re.S)
    assert len(blocks) >= 2
    for b in blocks:
        cfg = json.loads(b)
        server = (cfg.get("mcpServers") or cfg["servers"])["smbf"]
        assert server["command"] == "uvx" and server["args"][-2:] == ["smbf", "mcp"]
    cursor = re.search(r"https://cursor\.com/en/install-mcp\?[^)\s]+", README).group(0)
    q = parse_qs(urlsplit(cursor).query)
    assert q["name"] == ["smbf"]
    assert json.loads(base64.b64decode(q["config"][0]))["args"][-2:] == ["smbf", "mcp"]
    vs = re.search(r"https://insiders\.vscode\.dev/redirect\?url=[^)\s]+", README).group(0)
    inner = parse_qs(urlsplit(vs).query)["url"][0]
    assert inner.startswith("vscode:mcp/install?")
    assert json.loads(unquote(inner.split("?", 1)[1]))["name"] == "smbf"


def test_installers_never_touch_secrets_or_agent_config_files():
    for name in ("install.sh", "install.ps1"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "API_KEY" not in text and "AIMLAPI_KEY" not in text, name
        assert not re.search(r"(settings\.json|config\.toml|mcp_config\.json|claude_desktop_config)", text), name


def test_double_check_gate_is_documented_everywhere():
    for doc in ("README.md", "AGENTS.md", "skills/social-media-bullshit-firewall/SKILL.md", "docs/install.md", "docs/DESIGN.md"):
        text = (ROOT / doc).read_text(encoding="utf-8")
        assert "SINGLE_FAMILY" in text and "UNVERIFIED" in text and "VERIFIED" in text, doc
    for provider in ("anthropic", "openai", "google", "xai", "aimlapi", "local"):
        assert provider in INSTALL
    for var in ("SMBF_JUDGE_A", "SMBF_JUDGE_B", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "XAI_API_KEY", "AIMLAPI_KEY"):
        assert var in INSTALL, var


def test_mcp_list_works_without_the_sdk(clean_env):
    r = subprocess.run([sys.executable, str(SKILL / "scripts" / "smbf.py"), "mcp", "--list"], capture_output=True, text=True, env=clean_env, timeout=60)
    assert r.returncode == 0 and "cross_exam" in r.stdout.split()


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("sh"), reason="POSIX shell installer")
def test_install_sh_installs_the_skill_into_a_temp_home(tmp_path, clean_env):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    env = {**clean_env, "HOME": str(home)}
    r = subprocess.run(["sh", str(ROOT / "install.sh"), "--source", str(ROOT), "--agent", "all", "--dry-run"], capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0 and "would copy" in r.stdout and not (home / ".smbf").exists()
    r = subprocess.run(["sh", str(ROOT / "install.sh"), "--source", str(ROOT), "--agent", "claude"], capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    installed = home / ".claude" / "skills" / "social-media-bullshit-firewall"
    assert (installed / "SKILL.md").is_file() and "engine ok" in r.stdout
    assert subprocess.run([sys.executable, str(installed / "scripts" / "smbf.py"), "--version"], capture_output=True, env=env, timeout=60).returncode == 0
    bad = subprocess.run(["sh", str(ROOT / "install.sh"), "--agent", "nonsense"], capture_output=True, text=True, env=env, timeout=60)
    assert bad.returncode != 0 and "unknown agent" in bad.stderr
