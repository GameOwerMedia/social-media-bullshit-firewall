"""The shared modules (guru, trend, deepfake): this repository's copies against docs/shared-rules.md, against the shared source when it is
next to this checkout (the GBF domains export is compared in test_guru_domains.py). Packaging: every module file is listed."""
import hashlib
import importlib.util
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "social-media-bullshit-firewall" / "scripts"
TESTS = Path(__file__).resolve().parent
DOC = (ROOT / "docs" / "shared-rules.md").read_text(encoding="utf-8")
SHARED = Path(os.environ.get("BF_SHARED_MODULES") or (ROOT.parent.parent / "_bullshit-firewall-family" / "shared" / "modules"))
ROW = re.compile(r"^\| (\w+) \| (\w+) \| `([^`]+)` \| `([^`]+)` \| `([0-9a-f]{64})` \| `([0-9a-f]{64})` \|$", re.M)
PACK_ROW = re.compile(r"^\| `rules/([\w.-]+)` \| `([\w./]+)` \| (\d+) \| `([0-9a-f]{64})` \| ([^|]+) \|$", re.M)


def sha_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def test_the_page_lists_every_copy_with_the_hash_of_the_file_that_is_here():
    rows = ROW.findall(DOC)
    assert len(rows) >= 28
    for kind, module, src, dst, src_hash, copy_hash in rows:
        f = ROOT / dst
        assert f.is_file(), f"{dst} is listed in docs/shared-rules.md but missing"
        assert sha_lf(f) == copy_hash, f"{dst} differs from the hash in docs/shared-rules.md: update it from the shared source, do not edit the copy"
        if kind in ("rules", "fixture", "support"):
            assert src_hash == copy_hash, f"{dst}: a rule, fixture or support file must be the source byte for byte"


def test_every_shared_file_in_the_repository_is_on_the_page():
    listed = {r[3] for r in ROW.findall(DOC)}
    here = {p.relative_to(ROOT).as_posix() for p in SCRIPTS.glob("smbf_guru*.py")}
    here |= {(SCRIPTS / "smbf_trend.py").relative_to(ROOT).as_posix(), (SCRIPTS / "smbf_deepfake.py").relative_to(ROOT).as_posix()}
    here |= {p.relative_to(ROOT).as_posix() for p in TESTS.glob("test_guru*.py")} | {(TESTS / "test_trend.py").relative_to(ROOT).as_posix(), (TESTS / "test_deepfake.py").relative_to(ROOT).as_posix()}
    assert here <= listed, sorted(here - listed)


def test_the_rule_pack_table_matches_the_packs_and_their_declared_versions():
    import json
    packs = {m[0]: m for m in PACK_ROW.findall(DOC)}
    files = sorted((SCRIPTS / "rules").glob("*.json"))
    assert {f.name for f in files} == set(packs)
    for f in files:
        name, schema, version, digest, _origin = packs[f.name]
        d = json.loads(f.read_text(encoding="utf-8"))
        assert d["schema"] == schema and str(d["version"]) == version and sha_lf(f) == digest, f.name


def test_the_money_claims_pack_is_the_family_pack():
    assert sha_lf(SCRIPTS / "rules" / "money-claims.json") == "2a5148c54ca9394432a94ac9ff3ab2b253b4b4a99366b9c95622bad364b8026f"


@pytest.mark.skipif(not (SHARED / "copy_to_repo.py").is_file(), reason="the family's shared source is not next to this checkout (set BF_SHARED_MODULES)")
def test_the_copies_conform_to_the_shared_source():
    r = subprocess.run([sys.executable, str(SHARED / "copy_to_repo.py"), "--prefix", "smbf", "--scripts", str(SCRIPTS), "--tests", str(TESTS), "--check"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    for _kind, _module, src, _dst, src_hash, _copy in ROW.findall(DOC):
        assert sha_lf(SHARED / src) == src_hash, f"{src}: the shared source changed after this page was written"


def test_a_copy_that_was_edited_here_would_be_caught():
    text = (SCRIPTS / "smbf_trend.py").read_text(encoding="utf-8")
    assert hashlib.sha256((text + "\n# local edit\n").encode()).hexdigest() != next(r[5] for r in ROW.findall(DOC) if r[3].endswith("smbf_trend.py"))


def test_the_rules_are_found_next_to_the_code_and_the_fallback_is_the_installed_share_folder():
    import smbf_guru_money as GM
    import smbf_trend as TR
    for mod in (GM, TR):
        src = Path(mod.__file__).read_text(encoding="utf-8")
        assert "share" in src and "rules" in src, mod.__name__


# ---- packaging ----

def _pyproject():
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_every_module_file_is_listed_in_py_modules():
    listed = set(_pyproject()["tool"]["setuptools"]["py-modules"])
    here = {p.stem for p in SCRIPTS.glob("smbf*.py")}
    assert here <= listed, sorted(here - listed)
    assert listed <= here, sorted(listed - here)


def test_every_rule_pack_is_installed_as_data():
    data = _pyproject()["tool"]["setuptools"]["data-files"]["share/smbf/rules"]
    assert {Path(x).name for x in data} == {p.name for p in (SCRIPTS / "rules").glob("*.json")}
    assert all((ROOT / x).is_file() for x in data)


def _setuptools_ok():
    spec = importlib.util.find_spec("setuptools")
    if not spec:
        return False
    import setuptools
    return int(setuptools.__version__.split(".")[0]) >= 77


@pytest.mark.skipif(not _setuptools_ok(), reason="needs setuptools >= 77 installed (the build runs without network)")
def test_pip_install_puts_the_modules_and_the_rules_where_they_are_found(tmp_path):
    import shutil
    prefix = tmp_path / "prefix"
    src = tmp_path / "src"  # the build runs in a copy: it writes build/ and *.egg-info, which must never land in the checkout
    for name in ("pyproject.toml", "README.md", "LICENSE", "NOTICE"):
        (src).mkdir(exist_ok=True)
        shutil.copy2(ROOT / name, src / name)
    shutil.copytree(SCRIPTS, src / "skills" / "social-media-bullshit-firewall" / "scripts", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--no-build-isolation", "--no-deps", "--no-index", "--disable-pip-version-check",
                        "--prefix", str(prefix), str(src)], capture_output=True, text=True, timeout=600)
    if r.returncode != 0 and "No module named" in (r.stdout + r.stderr):
        pytest.skip("the build tools are not installed here: " + (r.stdout + r.stderr)[-200:])
    assert r.returncode == 0, (r.stdout + r.stderr)[-800:]
    rules = sorted(p.name for p in (prefix / "share" / "smbf" / "rules").glob("*.json"))
    assert rules == sorted(p.name for p in (SCRIPTS / "rules").glob("*.json"))
    mods = list(prefix.rglob("smbf_modules.py")) + list(prefix.rglob("smbf_mod_spbf.py")) + list(prefix.rglob("smbf_guru_money.py"))
    assert len(mods) == 3
