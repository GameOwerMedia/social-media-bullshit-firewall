"""Repository hygiene: required files, the 0-999 scale everywhere, one public contact, no imports from siblings."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "social-media-bullshit-firewall"
TEXT_EXT = {".md", ".py", ".json", ".toml", ".yml", ".yaml", ".cff", ".txt", ".html", ""}
REQUIRED = ["README.md", "AGENTS.md", "LICENSE", "NOTICE", "NOTICE.md", "TRADEMARKS.md", "CITATION.cff", "SECURITY.md", "CONTRIBUTING.md", "CHANGELOG.md",
            "pyproject.toml", ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".github/workflows/ci.yml",
            "docs/DESIGN.md", "docs/verdict-scale.md", "docs/report-template.md", "docs/osint-tools.md",
            "docs/ethics-and-limits.md", "docs/ROADMAP.md", "docs/video-teardown.md", "docs/influencer-rating.md", "requirements-teardown.txt", "skills/social-media-bullshit-firewall/SKILL.md",
            "install.sh", "install.ps1", "docs/install.md", "CLAUDE.md", "GEMINI.md", "gemini-extension.json"]


def _files():
    for p in ROOT.rglob("*"):
        if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts:
            yield p


def test_required_files():
    missing = [f for f in REQUIRED if not (ROOT / f).is_file()]
    assert not missing


def test_skill_frontmatter():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: social-media-bullshit-firewall\n")
    head = text.split("---", 2)[1]
    for trig in ("smbf", "is this post legit", "fact check this post"):
        assert trig in head


def test_no_imports_from_sibling_projects():
    for p in (SKILL / "scripts").glob("*.py"):
        src = p.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(import|from)\s+(aibf|fnbf)\w*", src, re.M), p.name


def test_scale_is_999_everywhere():
    from smbf_score import LEVEL_MAX
    assert LEVEL_MAX == 999
    for doc in ("README.md", "AGENTS.md", "docs/verdict-scale.md", "docs/report-template.md", "skills/social-media-bullshit-firewall/SKILL.md"):
        assert "BULLSHIT LEVEL: N / 999" in (ROOT / doc).read_text(encoding="utf-8"), doc


def test_only_public_contact():
    rx = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
    found = set()
    for p in _files():
        if p.suffix in TEXT_EXT:
            found |= set(rx.findall(p.read_text(encoding="utf-8", errors="replace")))
    assert not found, found
    assert "/security/advisories/new" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_poster_ip_is_documented_as_not_collected():
    for doc in ("README.md", "docs/DESIGN.md", "docs/ethics-and-limits.md"):
        text = (ROOT / doc).read_text(encoding="utf-8").lower()
        assert "ip address is not public" in text, doc


def test_no_secret_files_and_attribution():
    names = {p.name.lower() for p in _files()}
    assert "private-terms.txt" not in names and ".env" not in names
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    assert "AI Influencer Bullshit Firewall" in notice and "Fake News Bullshit Firewall" in notice and "maigret" in notice


def test_notice_records_the_vendored_rea_video():
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    for needle in ("JuneYaooo/rea-video", "Apache License 2.0", "70a0d5e", "vendor/rea-video", "ChatCut", "MODIFICATIONS.md"):
        assert needle in notice, needle
    assert "rea-video" in (ROOT / "docs" / "video-teardown.md").read_text(encoding="utf-8")


def test_ci_runs_tests_and_gitleaks():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "pytest" in ci and "gitleaks" in ci


def test_stealth_is_documented_as_real_and_never_as_a_placeholder():
    for doc in ("README.md", "AGENTS.md", "docs/DESIGN.md", "docs/ethics-and-limits.md", "skills/social-media-bullshit-firewall/SKILL.md"):
        text = (ROOT / doc).read_text(encoding="utf-8")
        low = text.lower()
        assert "stealth" in low and "real" in low, doc
        assert "changes nothing" not in low and "does not change the request" not in low, doc
        assert "captcha" in low and "paywall" in low, doc
    for doc in ("README.md", "docs/ethics-and-limits.md"):
        assert "stealth: on" in (ROOT / doc).read_text(encoding="utf-8"), doc


def test_notice_records_the_stealth_attribution_and_the_deviation():
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    assert "StealthyFetcher" in notice and "solve_cloudflare=False" in notice and "aibf_trace.py" in notice
    for tool in ("exiftool", "c2patool"):
        assert tool in notice and tool in (ROOT / "docs" / "osint-tools.md").read_text(encoding="utf-8")


def test_ai_text_and_ai_media_are_documented_as_separate_parts():
    for doc in ("docs/verdict-scale.md", "docs/DESIGN.md", "docs/report-template.md", "README.md", "AGENTS.md"):
        text = (ROOT / doc).read_text(encoding="utf-8")
        assert "AI text" in text and "AI media" in text, doc
    assert "861 / 999" in (ROOT / "docs" / "verdict-scale.md").read_text(encoding="utf-8")


def test_pyproject_lists_every_module():
    import re as _re
    mods = {p.stem for p in (SKILL / "scripts").glob("*.py")}
    listed = set(_re.findall(r'"(smbf[a-z_]*)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8")))
    assert mods <= listed, mods - listed


def test_license_is_apache_2_everywhere():
    lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in lic and "Version 2.0, January 2004" in lic and "Copyright 2026 OverJK" in lic
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "Apache License, Version 2.0" in notice and "JuneYaooo" in notice and "70a0d5e" in notice and "TRADEMARKS.md" in notice
    tm = (ROOT / "TRADEMARKS.md").read_text(encoding="utf-8")
    assert "change the name and the logo" in tm and "/issues" in tm
    assert 'license = "Apache-2.0"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "license: Apache-2.0" in (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    for manifest in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
        assert '"license": "Apache-2.0"' in (ROOT / manifest).read_text(encoding="utf-8"), manifest
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "license-Apache--2.0" in readme and "TRADEMARKS.md" in readme


def test_smbf_itself_is_never_called_mit():
    rx = re.compile(r"\bMIT\b[ -]?(licen[sc]e)?", re.I)
    third_party = ("hyperresearch", "maigret", "onnxruntime", "PyYAML", "faster-whisper", "curl_cffi", "mcp", "gitleaks", "OsintHunter", "c2patool", "c2pa")
    for p in _files():
        if p.suffix not in TEXT_EXT or "vendor" in p.parts or p.name == "test_repo.py":
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if rx.search(line):
                assert any(w.lower() in line.lower() for w in third_party), (p.relative_to(ROOT).as_posix(), n, line[:100])
