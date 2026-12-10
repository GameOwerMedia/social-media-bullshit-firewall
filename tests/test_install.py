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
FILES = ["install.sh", "install.ps1", "docs/install.md", ".claude/CLAUDE.md", "GEMINI.md", "gemini-extension.json", ".cursor/rules/smbf.mdc",
         ".github/copilot-instructions.md", ".windsurf/rules/smbf.md"]


def test_files_exist():
    assert [f for f in FILES if not (ROOT / f).is_file()] == []


def test_readme_install_section_comes_after_the_trailer_and_points_at_real_things():
    i_video, i_install, i_rest = (README.index(h) for h in ("## Watch the video", "## Install in one click", "## One post, one report"))
    assert i_video < i_install < i_rest
    section = README[i_install:i_rest]
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    repo = plugin["repository"]
    slug = repo.removeprefix("https://github.com/")
    assert f"/plugin marketplace add {slug}" in section
    assert f"/plugin install {plugin['name']}@{market['name']}" in section
    scripts = re.findall(r"raw\.githubusercontent\.com/([\w.-]+/[\w.-]+)/main/(install\.(?:sh|ps1))", section)
    assert {name for _, name in scripts} == {"install.sh", "install.ps1"}
    assert all(owner_repo == slug and (ROOT / name).is_file() for owner_repo, name in scripts)
    assert f"git+{repo}" in section and f"gemini extensions install {repo}" in section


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


def test_documented_judge_settings_and_statuses_match_the_code():
    """The install guide, README and AGENTS.md name exactly the variables, providers and statuses the code knows."""
    import smbf_crossexam as X
    variables = {k for names in X.KEY_ENV.values() for k in names} | set(X.BASE_ENV.values()) | {"SMBF_JUDGE_A", "SMBF_JUDGE_B"}
    for var in variables:
        assert var in INSTALL, var
    for provider in X.PROVIDER_FAMILY:
        assert provider in INSTALL, provider
    for doc in ("README.md", "AGENTS.md", "skills/social-media-bullshit-firewall/SKILL.md", "docs/install.md", "docs/DESIGN.md"):
        text = (ROOT / doc).read_text(encoding="utf-8")
        for status in X.STATUSES:
            assert status in text, (doc, status)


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


# --- --dir is validated before anything is removed ---------------------------------------------------------

def _sh_install(home, clean_env, *args, source=ROOT):
    env = {**clean_env, "HOME": str(home)}
    return subprocess.run(["sh", str(ROOT / "install.sh"), "--source", str(source), "--agent", "claude", *args],
                          capture_output=True, text=True, env=env, timeout=180)


@pytest.fixture
def home_with_canary(tmp_path):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    (home / "projects").mkdir()
    (home / "projects" / "canary.txt").write_text("irreplaceable", encoding="utf-8")
    return home


posix_only = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("sh"), reason="POSIX shell installer")


@posix_only
@pytest.mark.parametrize("make_dir,fragment", [
    (lambda h, t: "", "empty or the root"),
    (lambda h, t: "/", "empty or the root"),
    (lambda h, t: str(h), "your home folder"),
    (lambda h, t: str(h / "projects"), "not an SMBF install"),
    (lambda h, t: str(h / ".." / "elsewhere"), "must not contain"),
    (lambda h, t: "relative/dir", "absolute path"),
    (lambda h, t: str(t / "outside"), "outside your home folder"),
])
def test_install_sh_refuses_a_dangerous_dir_and_removes_nothing(tmp_path, clean_env, home_with_canary, make_dir, fragment):
    """Before the fix --dir ~/projects ran rm -rf on it."""
    r = _sh_install(home_with_canary, clean_env, "--dir", make_dir(home_with_canary, tmp_path))
    assert r.returncode != 0 and fragment in r.stderr, (r.stdout, r.stderr)
    assert (home_with_canary / "projects" / "canary.txt").read_text(encoding="utf-8") == "irreplaceable"


@posix_only
def test_install_sh_refuses_a_link_and_a_source_that_would_be_deleted(tmp_path, clean_env, home_with_canary):
    import os
    os.symlink(home_with_canary / "projects", home_with_canary / "link-to-projects")
    r = _sh_install(home_with_canary, clean_env, "--dir", str(home_with_canary / "link-to-projects"))
    assert r.returncode != 0 and (home_with_canary / "projects" / "canary.txt").exists()
    ok = _sh_install(home_with_canary, clean_env, "--dir", str(home_with_canary / ".smbf" / "app"))
    assert ok.returncode == 0, ok.stderr
    app = home_with_canary / ".smbf" / "app"
    r = _sh_install(home_with_canary, clean_env, "--dir", str(app), source=app)
    assert r.returncode != 0 and "would be deleted" in r.stderr
    assert (app / "skills" / "social-media-bullshit-firewall" / "SKILL.md").is_file()
    r = _sh_install(home_with_canary, clean_env, "--dir", str(app.parent))
    assert r.returncode != 0 and "not an SMBF install" in r.stderr


@posix_only
def test_install_sh_replaces_an_existing_install_and_accepts_force_for_another_place(tmp_path, clean_env, home_with_canary):
    app = home_with_canary / ".smbf" / "app"
    assert _sh_install(home_with_canary, clean_env, "--dir", str(app)).returncode == 0
    (app / "stale.txt").write_text("old", encoding="utf-8")
    assert _sh_install(home_with_canary, clean_env, "--dir", str(app)).returncode == 0
    assert not (app / "stale.txt").exists()
    outside = tmp_path / "elsewhere" / "smbf"
    assert _sh_install(home_with_canary, clean_env, "--dir", str(outside), "--dry-run").returncode != 0
    assert _sh_install(home_with_canary, clean_env, "--dir", str(outside), "--force", "--dry-run").returncode == 0
    bad = _sh_install(home_with_canary, clean_env, "--ref", "--evil")
    assert bad.returncode != 0 and "--ref" in bad.stderr


def _squash(text):
    """PowerShell wraps long error lines in the middle of a word: compare without any white space."""
    return "".join(text.split())


def _powershell():
    return shutil.which("pwsh") or shutil.which("powershell")


windows_only = pytest.mark.skipif(sys.platform != "win32" or not _powershell(), reason="PowerShell installer is for Windows")


def _ps_install(home, clean_env, *args, source=ROOT):
    # PowerShell writes its module cache under LOCALAPPDATA; with that variable missing it writes a
    # Microsoft/ folder into the current folder. Both point into the temporary home, never at the repository.
    env = {**clean_env, "USERPROFILE": str(home), "HOME": str(home),
           "LOCALAPPDATA": str(home / "AppData" / "Local"), "APPDATA": str(home / "AppData" / "Roaming")}
    return subprocess.run([_powershell(), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "install.ps1"),
                           "-Source", str(source), "-Agent", "claude", *args], capture_output=True, text=True, env=env,
                           timeout=240, cwd=str(home))


@windows_only
@pytest.mark.parametrize("make_dir,fragment", [
    (lambda h, t: " ", "empty"),
    (lambda h, t: "C:\\", "root of a drive"),
    (lambda h, t: str(h), "your home folder"),
    (lambda h, t: str(h / "projects"), "not an SMBF install"),
    (lambda h, t: str(h) + "\\..\\elsewhere", "must not contain"),
    (lambda h, t: "relative\\dir", "full path"),
    (lambda h, t: str(t / "outside"), "outside your home folder"),
])
def test_install_ps1_refuses_a_dangerous_dir_and_removes_nothing(tmp_path, clean_env, home_with_canary, make_dir, fragment):
    r = _ps_install(home_with_canary, clean_env, "-Dir", make_dir(home_with_canary, tmp_path))
    assert r.returncode != 0 and _squash(fragment) in _squash(r.stderr + r.stdout), (r.stdout, r.stderr)
    assert (home_with_canary / "projects" / "canary.txt").read_text(encoding="utf-8") == "irreplaceable"


@windows_only
def test_install_ps1_replaces_an_existing_install_and_refuses_to_delete_its_source(tmp_path, clean_env, home_with_canary):
    app = home_with_canary / ".smbf" / "app"
    assert _ps_install(home_with_canary, clean_env, "-Dir", str(app)).returncode == 0
    (app / "stale.txt").write_text("old", encoding="utf-8")
    assert _ps_install(home_with_canary, clean_env, "-Dir", str(app)).returncode == 0
    assert not (app / "stale.txt").exists()
    r = _ps_install(home_with_canary, clean_env, "-Dir", str(app), source=app)
    assert r.returncode != 0 and _squash("would be deleted") in _squash(r.stderr + r.stdout)
    assert (app / "skills" / "social-media-bullshit-firewall" / "SKILL.md").is_file()


@windows_only
def test_install_ps1_refuses_a_parent_junction_and_removes_nothing(tmp_path, clean_env, home_with_canary):
    import os
    outside = tmp_path / "outside_target"
    app = outside / "app"
    (app / "skills" / "social-media-bullshit-firewall").mkdir(parents=True)
    (app / "skills" / "social-media-bullshit-firewall" / "SKILL.md").write_text("fake", encoding="utf-8")
    (app / "canary.txt").write_text("irreplaceable", encoding="utf-8")
    link = home_with_canary / "link"
    mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True, text=True)
    assert mk.returncode == 0, mk.stderr
    try:
        r = _ps_install(home_with_canary, clean_env, "-Dir", str(link / "app"))
        assert r.returncode != 0 and _squash("link") in _squash(r.stderr + r.stdout), (r.stdout, r.stderr)
        assert (app / "canary.txt").read_text(encoding="utf-8") == "irreplaceable"
        r2 = _ps_install(home_with_canary, clean_env, "-Dir", str(link))
        assert r2.returncode != 0 and _squash("link") in _squash(r2.stderr + r2.stdout), (r2.stdout, r2.stderr)
        assert (app / "canary.txt").read_text(encoding="utf-8") == "irreplaceable"
    finally:
        if link.exists():
            os.rmdir(link)


@windows_only
def test_install_ps1_handles_wildcard_characters_in_dir(tmp_path, clean_env, home_with_canary):
    sibling = home_with_canary / ".smbf" / "app1"
    sibling.mkdir(parents=True)
    (sibling / "canary.txt").write_text("untouched", encoding="utf-8")
    app = home_with_canary / ".smbf" / "app[1]"
    r = _ps_install(home_with_canary, clean_env, "-Dir", str(app))
    assert r.returncode == 0, (r.stdout, r.stderr)
    assert (app / "skills" / "social-media-bullshit-firewall" / "SKILL.md").is_file()
    assert (home_with_canary / ".claude" / "skills" / "social-media-bullshit-firewall" / "SKILL.md").is_file()
    assert sorted(p.name for p in sibling.iterdir()) == ["canary.txt"]
    assert (sibling / "canary.txt").read_text(encoding="utf-8") == "untouched"
    r2 = _ps_install(home_with_canary, clean_env, "-Dir", str(app))
    assert r2.returncode == 0, (r2.stdout, r2.stderr)
    assert sorted(p.name for p in sibling.iterdir()) == ["canary.txt"]


@windows_only
def test_install_ps1_refuses_source_alias_junction_and_short_name(tmp_path, clean_env, home_with_canary):
    import ctypes
    import os
    app = home_with_canary / ".smbf" / "app"
    (app / "skills" / "social-media-bullshit-firewall").mkdir(parents=True)
    (app / "skills" / "social-media-bullshit-firewall" / "SKILL.md").write_text("existing", encoding="utf-8")
    (app / "canary.txt").write_text("irreplaceable", encoding="utf-8")
    alias = home_with_canary / "alias"
    parent_alias = home_with_canary / "parent_alias"
    other_alias = home_with_canary / "other_alias"
    links = [(alias, app), (parent_alias, app.parent), (other_alias, ROOT)]
    for lnk, tgt in links:
        mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(lnk), str(tgt)], capture_output=True, text=True)
        assert mk.returncode == 0, mk.stderr
    try:
        r = _ps_install(home_with_canary, clean_env, "-Dir", str(app), source=alias)
        assert r.returncode != 0 and _squash("would be deleted") in _squash(r.stderr + r.stdout), (r.stdout, r.stderr)
        assert (app / "canary.txt").read_text(encoding="utf-8") == "irreplaceable"

        r2 = _ps_install(home_with_canary, clean_env, "-Dir", str(app), source=parent_alias / "app")
        assert r2.returncode != 0 and _squash("would be deleted") in _squash(r2.stderr + r2.stdout), (r2.stdout, r2.stderr)
        assert (app / "canary.txt").read_text(encoding="utf-8") == "irreplaceable"

        r3 = _ps_install(home_with_canary, clean_env, "-Dir", str(home_with_canary / ".smbf" / "fresh"), source=other_alias)
        assert r3.returncode != 0 and _squash("link") in _squash(r3.stderr + r3.stdout), (r3.stdout, r3.stderr)

        buf = ctypes.create_unicode_buffer(1024)
        n = ctypes.windll.kernel32.GetShortPathNameW(str(app), buf, len(buf))
        if n and buf.value.lower() != str(app).lower():
            r4 = _ps_install(home_with_canary, clean_env, "-Dir", str(app), source=buf.value)
            assert r4.returncode != 0 and _squash("would be deleted") in _squash(r4.stderr + r4.stdout), (r4.stdout, r4.stderr)
            assert (app / "canary.txt").read_text(encoding="utf-8") == "irreplaceable"
    finally:
        for lnk, _ in links:
            if lnk.exists():
                os.rmdir(lnk)
