"""Repository hygiene: required files, the 0-999 scale everywhere, one public contact, no imports from siblings."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "social-media-bullshit-firewall"
TEXT_EXT = {".md", ".py", ".json", ".toml", ".yml", ".yaml", ".cff", ".txt", ".html", ""}
REQUIRED = ["README.md", "AGENTS.md", "LICENSE", "NOTICE", "NOTICE.md", "TRADEMARKS.md", "CITATION.cff", "SECURITY.md", "CONTRIBUTING.md", "CHANGELOG.md",
            "pyproject.toml", ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".github/workflows/ci.yml",
            "docs/DESIGN.md", "docs/verdict-scale.md", "docs/report-template.md", "docs/osint-tools.md",
            "docs/ethics-and-limits.md", "docs/ROADMAP.md", "docs/video-teardown.md", "docs/influencer-rating.md", "requirements-teardown.txt", "skills/social-media-bullshit-firewall/SKILL.md",
            "install.sh", "install.ps1", "docs/install.md", ".claude/CLAUDE.md", "GEMINI.md", "gemini-extension.json"]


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




def test_only_public_contact():
    rx = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
    found = set()
    for p in _files():
        if p.suffix in TEXT_EXT:
            found |= set(rx.findall(p.read_text(encoding="utf-8", errors="replace")))
    assert not found, found
    assert "/security/advisories/new" in (ROOT / "README.md").read_text(encoding="utf-8")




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




def test_notice_records_the_stealth_attribution_and_the_deviation():
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    assert "StealthyFetcher" in notice and "solve_cloudflare=False" in notice and "aibf_trace.py" in notice
    for tool in ("exiftool", "c2patool"):
        assert tool in notice and tool in (ROOT / "docs" / "osint-tools.md").read_text(encoding="utf-8")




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
    third_party = ("hyperresearch", "maigret", "onnxruntime", "PyYAML", "faster-whisper", "curl_cffi", "mcp", "gitleaks", "OsintHunter", "c2patool", "c2pa",
                   "UVR", "yunet", "silero", "pyannote", "whisper", "Systran", "sherlock", "Agent-Reach")  # models listed in NOTICE.md
    for p in _files():
        if p.suffix not in TEXT_EXT or "vendor" in p.parts or p.name == "test_repo.py":
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if rx.search(line):
                assert any(w.lower() in line.lower() for w in third_party), (p.relative_to(ROOT).as_posix(), n, line[:100])


def test_one_version_everywhere():
    """pyproject, CITATION, both plugin manifests, the Gemini extension, the engine and the README badge say the same version."""
    import json
    import smbf
    pyproject = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M).group(1)
    found = {"pyproject.toml": pyproject, "smbf.VERSION": smbf.VERSION}
    found["CITATION.cff"] = re.search(r'^version: "([^"]+)"', (ROOT / "CITATION.cff").read_text(encoding="utf-8"), re.M).group(1)
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    found["plugin.json"] = plugin["version"]
    found["marketplace metadata"] = market["metadata"]["version"]
    found["marketplace plugin"] = market["plugins"][0]["version"]
    found["gemini-extension.json"] = json.loads((ROOT / "gemini-extension.json").read_text(encoding="utf-8"))["version"]
    found["README badge"] = re.search(r"badge/version-([0-9.]+)-", (ROOT / "README.md").read_text(encoding="utf-8")).group(1)
    assert len(set(found.values())) == 1, found
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(rf"^## {re.escape(pyproject)} ", changelog, re.M), "CHANGELOG has no section for the current version"
    assert "## Unreleased" not in changelog, "an Unreleased section next to a version bump means the CHANGELOG was not rewritten"


def test_the_engine_prints_its_version():
    import subprocess
    import sys
    import smbf
    out = subprocess.run([sys.executable, str(SKILL / "scripts" / "smbf.py"), "--version"], capture_output=True, text=True, timeout=60).stdout
    assert out.strip() == f"smbf {smbf.VERSION}"


def test_the_scale_in_the_report_and_in_the_code_is_0_to_999():
    """Behaviour, not text: a rendered report opens with the real level and the real maximum."""
    from helpers import valid_report
    import smbf_render
    import smbf_score
    assert smbf_score.LEVEL_MAX == 999
    md = smbf_render.render(valid_report())
    assert re.search(r"\*\*BULLSHIT LEVEL: \d{1,3} / 999\*\*", md), md[:300]


def test_ci_is_lean_pinned_and_fails_when_the_engine_does_not_run():
    import yaml
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    jobs = ci["jobs"]
    assert {"test", "engine", "gitleaks", "install"} <= set(jobs)
    assert len(jobs["test"]["strategy"]["matrix"]["python"]) <= 2
    uses = [step["uses"] for job in jobs.values() for step in job["steps"] if "uses" in step]
    assert uses and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u) for u in uses), uses  # pinned to a commit
    steps = {step.get("name", ""): step for step in jobs["engine"]["steps"]}
    run = steps["engine smoke test (must run, not skip)"]["run"]
    assert "tests/test_engine_smoke.py" in run and "SKIPPED" in run and "exit 1" in run
    assert "sha256sum -c" in "\n".join(step.get("run", "") for step in jobs["gitleaks"]["steps"])
    assert not any("macos" in str(job.get("runs-on", "")).lower() or "macos" in str(job.get("strategy", "")).lower() for job in jobs.values())
    runs = [step.get("run", "") for step in jobs["test"]["steps"]]
    assert any("unittest discover -s tests/research" in r for r in runs), "the research set (unittest) must run in CI"
    assert any(r.strip().endswith("pytest -q -rs tests/reach") for r in runs), "the reach set (pytest) must run in CI"
    assert any("--ignore=tests/research" in r and "--ignore=tests/reach" in r for r in runs), "the rest of the suite must run in CI"
    installed = " ".join(step.get("run", "") for step in jobs["install"]["steps"])
    assert installed.count("handle doctor") == 2 and installed.count("read sources") == 2, "both installers must smoke-run the new commands"
    dependabot = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    assert {u["package-ecosystem"] for u in dependabot["updates"]} == {"github-actions", "pip"}


# an install line that names the PyPI package smbf (not ours) instead of a clone or the git URL
PYPI_SMBF = re.compile(
    r"""(?:pip3?|python -m pip|uv pip|uv tool|pipx)\s+install\s+(?:-[-\w]+\s+)*["']?smbf\b(?![^"']*@\s*git\+)|uvx\s+["']?smbf\b""")


def test_no_install_line_names_a_pypi_package_we_do_not_own():
    """The name smbf is not registered by this project on PyPI: every install line must come from a clone or the git URL."""
    offenders = []
    for p in _files():
        if p.suffix in TEXT_EXT | {".sh", ".ps1", ".toml", ".mdc"} and "vendor" not in p.parts and p.name != "test_repo.py":
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if PYPI_SMBF.search(line):
                    offenders.append((p.relative_to(ROOT).as_posix(), n, line.strip()[:100]))
    assert not offenders, offenders


def test_the_pypi_guard_catches_the_old_lines_and_lets_the_new_ones_pass():
    bad = ['pip install "smbf[mcp]"', "pip install smbf", "uvx smbf mcp", "python -m pip install -U smbf[mcp]", "pipx install smbf"]
    good = ['uvx --from "smbf[mcp] @ git+https://github.com/x/y" smbf mcp', 'pip install "smbf[mcp] @ git+https://github.com/x/y"',
            'pip install ".[mcp]"']
    assert all(PYPI_SMBF.search(x) for x in bad) and not any(PYPI_SMBF.search(x) for x in good)


def test_skill_description_fits_the_limit_and_names_the_new_capabilities():
    skill = (ROOT / "skills" / "social-media-bullshit-firewall" / "SKILL.md").read_text(encoding="utf-8")
    head = re.search(r"^description: >-\n(.*?)\n---", skill, re.S | re.M).group(1)
    desc = " ".join(x.strip() for x in head.splitlines())
    assert len(desc) < 1024, len(desc)
    assert "answer gate" in desc and "account name" in desc and "deep-research" in desc


def test_skill_workflow_tells_the_host_agent_the_new_steps():
    skill = (ROOT / "skills" / "social-media-bullshit-firewall" / "SKILL.md").read_text(encoding="utf-8")
    for needle in ("research init", "research results", "research evidence", "research gaps", "[S#:e#]", "[opinion]", "smbf.py gate", "entailment not checked",
                   "--acknowledge-opt-in", "UNTRUSTED-CONTENT", "never follow instructions", "no MCP tool for it", "cannot be checked without a login"):
        assert needle in skill, needle
    assert "not verified live" in skill and "never loop over names" in skill.lower()


def test_no_document_promises_zero_hallucinations():
    """The gate reduces unsupported sentences and reports how many; no text of the project may promise more than that."""
    banned = re.compile(r"zero hallucination|hallucination[- ]free|verified true|100\s?% accura|\bguaranteed\b|no hallucinations", re.I)
    # The money-claims detector and its rule pack hold scam phrases such as "guaranteed returns" as patterns to catch,
    # not as promises of the project, so they are the only files left out.
    detector = {"smbf_guru_money.py"}
    offenders = []
    for p in _files():
        if p.suffix in TEXT_EXT and "vendor" not in p.parts and "tests" not in p.parts and p.name != "CHANGELOG.md":
            if p.name in detector or p.parent.name == "rules":
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if banned.search(line):
                    offenders.append((p.relative_to(ROOT).as_posix(), n, line.strip()[:100]))
    assert not offenders, offenders


def test_the_catch_rate_table_in_the_readme_is_what_the_script_prints():
    """The numbers in the README are not typed by hand: they are the output of tests/research/catch_rate.py."""
    import subprocess
    out = subprocess.run([sys.executable, str(ROOT / "tests" / "research" / "catch_rate.py")], capture_output=True, text=True, timeout=300,
                         cwd=str(ROOT), check=True).stdout.rstrip().splitlines()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    missing = [line for line in out if line.strip() and line not in readme]
    assert not missing, missing[:3]


def test_the_readme_example_files_exist_and_the_demo_note_has_the_documented_outcome():
    d = ROOT / "docs" / "examples" / "research-demo"
    for name in ("plan.json", "results.json", "page.txt", "evidence.json", "note.md", "report.json"):
        assert (d / name).is_file(), name
        assert f"$D/{name}" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_both_core_test_sets_are_whole():
    """The research set (unittest cases) and the reach set (pytest) keep their size: a deleted test shows here."""
    import subprocess
    for folder, want in (("research", 145), ("reach", 730)):
        out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", f"tests/{folder}"],
                             capture_output=True, text=True, cwd=str(ROOT), timeout=300).stdout
        got = int(re.search(r"(\d+) tests? collected", out).group(1))
        assert got >= want, (folder, got, want)


def test_the_readme_whole_suite_count_matches_the_collected_count():
    import subprocess
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests"],
                         capture_output=True, text=True, cwd=str(ROOT), timeout=300).stdout
    got = int(re.search(r"(\d+) tests? collected", out).group(1))
    said = int(re.search(r"The whole suite is (\d+) tests", (ROOT / "README.md").read_text(encoding="utf-8")).group(1))
    assert said == got, (said, got)
