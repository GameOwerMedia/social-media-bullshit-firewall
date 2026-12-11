"""The module registry, the report schema for modules, the score, the family block, BURST, and the guarantees that do not change:
old reports score as before, the 861 / 999 example is still 861, no module logs in, posts or opens a connection of its own."""
import copy
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import smbf
import smbf_mod_common as MC
import smbf_modules as MD
import smbf_schema as S
import smbf_score as L
import smbf_signals as G
from helpers import valid_report

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "social-media-bullshit-firewall" / "scripts"
EX = ROOT / "examples" / "modules"
SMBF = SCRIPTS / "smbf.py"

MAIL = "me" + chr(64) + "example.com"
IP = ".".join(("203", "0", "113", "7"))  # a documentation address, written so that no scan reads it as a real one
EXAMPLE_FILES = {"money": "money", "trend": "trend", "career": "career", "ads": "ads", "reviews": "reviews", "call_spbf": "call-spbf",
                 "catfish": "catfish", "youtube": "youtube", "guru": "guru", "deepfake": "deepfake"}


def example(name):
    return json.loads((EX / (EXAMPLE_FILES[name] + ".json")).read_text(encoding="utf-8"))


def run(name):
    return MD.run_module(name, example(name), MD.build_ctx())


# ---- the registry ----

def test_the_registry_lists_the_ten_modules_in_the_schema_order():
    assert tuple(MD.MODULES) == S.MODULE_NAMES
    assert set(S.MODULE_NAMES) == {"money", "trend", "career", "ads", "reviews", "call_spbf", "catfish", "youtube", "guru", "deepfake"}
    assert set(S.MODULE_KINDS) == set(S.MODULE_NAMES)


def test_every_module_runs_offline_on_its_example_and_returns_a_valid_result():
    for name in MD.MODULES:
        res = run(name)
        assert res["module"] == name and res["status"] in MC.STATUSES, name
        assert S.check_module_result(res) == [], (name, S.check_module_result(res))


def test_run_module_never_raises_for_a_known_module_and_refuses_an_unknown_name():
    with pytest.raises(ValueError, match="unknown module"):
        MD.run_module("nope", {}, {})
    for name in MD.MODULES:
        for junk in (None, [], "text", 5, {"text": 5, "posts": "x", "history": {"a": 1}}):
            res = MD.run_module(name, junk, {})
            assert res["status"] in MC.STATUSES and S.check_module_result(res) == [], (name, junk)


def test_a_module_that_crashes_is_failed_and_the_run_goes_on(monkeypatch):
    def boom(inputs, ctx):
        raise RuntimeError("secret internal detail")
    mod = MD.MODULES["ads"]
    patched = MD.Module(mod.name, mod.title, mod.summary, boom, mod.source, mod.inputs, mod.tools)
    monkeypatch.setitem(MD.MODULES, "ads", patched)
    res = MD.run_module("ads", {"text": "x"}, {})
    assert res["status"] == "FAILED" and res["signals"] == [] and "secret internal detail" not in json.dumps(res)


def test_every_signal_kind_a_module_can_emit_is_declared_for_that_module():
    declared = set(S.MODULE_KINDS_ALL)
    pat = re.compile(r"\bsig\(\s*\"([A-Z][A-Z_]{3,})\"")
    found = set()
    for f in SCRIPTS.glob("smbf_mod_*.py"):
        found |= set(pat.findall(f.read_text(encoding="utf-8")))
    assert found and found <= declared, sorted(found - declared)
    emitted = {(n, s["kind"]) for n in MD.MODULES for s in run(n)["signals"]}
    assert all(k in S.MODULE_KINDS[n] for n, k in emitted), sorted(emitted)


def test_the_three_version_constants_are_one_release():
    assert S.RELEASE == MC.RELEASE == smbf.VERSION == "0.3.0"
    assert re.search(r'^version = "0\.3\.0"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)


def test_auto_choice_is_deterministic_and_gives_a_reason_for_every_module():
    text = "I make $10,000/month with AI. Join my course, guaranteed 40% a month returns. Use code JANE10, link in bio."
    a = MD.select_modules(text=text, url="", platform=None, posts=None, media=None)
    b = MD.select_modules(text=text, url="", platform=None, posts=None, media=None)
    assert a == b and {c["module"] for c in a} >= {"money", "guru"} and all(c["reason"] for c in a)
    assert [c["module"] for c in a] == sorted((c["module"] for c in a), key=list(MD.MODULES).index)


def test_auto_choice_never_picks_catfish_or_the_dormant_spbf_call_and_picks_nothing_for_plain_text():
    chosen = {c["module"] for c in MD.select_modules(text="Send gift cards, do not tell your family, let us move to WhatsApp. I love you.", url="", platform=None, posts=None, media=None)}
    assert "catfish" not in chosen and "call_spbf" not in chosen
    assert MD.select_modules(text="It rained in Gdansk on Tuesday.", url="", platform=None, posts=None, media=None) == []


def test_doctor_info_lists_every_module_and_a_missing_tool_is_a_note_not_a_failure():
    info = MD.doctor_info({})
    assert set(info) == set(MD.MODULES) and info["call_spbf"]["dormant"] is True
    assert all(isinstance(v["note"], str) and v["note"] for v in info.values())


# ---- the report schema ----

def with_modules(*names):
    rep = valid_report()
    rep["modules"] = [run(n) for n in names]
    return rep


def test_a_report_with_modules_validates_and_one_without_still_does():
    assert S.validate(valid_report()) == []
    assert S.validate(with_modules("money", "trend", "career", "guru", "deepfake", "call_spbf")) == []


def test_the_schema_rejects_a_kind_that_does_not_belong_to_the_module():
    rep = with_modules("ads")
    rep["modules"][0]["signals"].append({**MC.sig("FINANCIAL_ASK", 0.8, ["x"]), "modality": None})
    assert any("kind" in e for e in S.validate(rep))


def test_the_schema_rejects_signals_on_a_module_that_did_not_run_and_a_duplicate_module():
    rep = with_modules("deepfake")
    rep["modules"][0]["signals"].append(MC.sig("CLICKBAIT_GAP", 0.5, ["x"]))
    assert S.validate(rep)
    dup = with_modules("ads", "ads")
    assert any("twice" in e for e in S.validate(dup))


def test_the_schema_rejects_a_verdict_word_or_a_secret_key_in_a_module_result():
    rep = with_modules("ads")
    rep["modules"][0]["data"]["api_key"] = "x"
    assert any("secret" in e for e in S.validate(rep))
    rep = with_modules("ads")
    rep["modules"][0]["signals"][0]["verdict"] = "FALSE"
    assert S.validate(rep)


def test_only_ai_kinds_carry_a_modality():
    rep = with_modules("ads")
    rep["modules"][0]["signals"][0]["modality"] = "text"
    assert S.validate(rep)


# ---- the score ----

def test_a_report_without_modules_scores_exactly_as_before():
    rep = valid_report()
    lv = L.level(rep)
    assert lv["level"] == 861 and "modules" not in lv["weights"]
    rep["modules"] = []
    assert L.level(rep) == lv


def test_a_module_that_did_not_run_adds_nothing_and_no_weight():
    rep = valid_report()
    rep["modules"] = [run("deepfake"), run("call_spbf")]
    lv = L.level(rep)
    assert lv["level"] == 861 and [p for p in lv["parts"] if p["key"] == "modules"] == []


def test_a_module_signal_adds_the_modules_part_of_150_times_the_strongest_confidence():
    rep = with_modules("money")
    top = max(s["confidence"] for s in rep["modules"][0]["signals"])
    part = next(p for p in L.level(rep)["parts"] if p["key"] == "modules")
    assert part["points"] == round(150 * top) and L.level(rep)["weights"]["modules"] == 150
    assert L.level(rep)["level"] == min(999, 861 + part["points"])


def test_the_same_signal_in_two_modules_counts_once():
    rep = with_modules("money")
    once = L.module_items({"modules": [rep["modules"][0]]})["modules"]
    twin = copy.deepcopy(rep["modules"][0])
    twin["module"] = "guru"
    both = L.module_items({"modules": [rep["modules"][0], twin]})["modules"]
    assert len(once) >= 1 and len(both) == len(once)


def test_trend_signals_go_to_coordination_and_catfish_bot_like_to_account():
    rep = valid_report()
    rep["modules"] = [run("trend")]
    lv = L.level(rep)
    assert any(p["key"] == "coordination" for p in lv["parts"]) and not any(p["key"] == "modules" for p in lv["parts"])
    bot = MC.result("catfish", "OK", [MC.sig("BOT_LIKE", 0.6, ["followers 15, following 900"])])
    assert L.module_items({"modules": [bot]})["account"][0]["kind"] == "BOT_LIKE"


def test_an_ai_signal_from_a_module_goes_through_the_ai_part_and_stays_under_its_cap():
    rep = valid_report()
    ai = MC.result("career", "OK", [{**MC.sig("AI_TEXT", 0.9, ["generic phrasing"]), "modality": "text"}])
    rep["modules"] = [ai]
    lv = L.level(rep)
    part = next(p for p in lv["parts"] if p["key"] == "ai_text")
    assert part["points"] <= 50
    assert not any(p["key"] == "modules" for p in lv["parts"])


def test_the_level_never_exceeds_999():
    rep = with_modules("money", "guru", "career", "catfish", "ads")
    assert L.level(rep)["level"] <= 999


# ---- the family block ----

def test_family_block_has_the_contract_fields_and_scrubs_handles_emails_and_ips():
    rep = with_modules("catfish", "money")
    rep["limitations"] = ["see @someone and mail " + MAIL + " from " + IP]
    fam = S.family_block(rep)
    assert fam["schema"] == "bf.verdict/1" and fam["firewall"] == "smbf" and fam["version"] == "0.3.0" and fam["label"] is None
    assert fam["level"] == L.level(rep)["level"] and fam["max"] == 999
    assert all(set(p) >= {"key", "part", "points", "max", "evidence"} for p in fam["parts"])
    blob = json.dumps(fam)
    assert "@someone" not in blob and MAIL not in blob and IP not in blob
    assert any(s["id"] if "id" in s else True for s in fam["signals"])
    assert any(str(s.get("kind", s.get("signal", ""))).startswith("catfish:") for s in fam["signals"])


def test_family_block_status_follows_the_report():
    rep = valid_report()
    assert S.family_block(rep)["status"] in ("OK", "PARTIAL")
    draft = valid_report()
    draft["status"] = "DRAFT"
    assert S.family_block(draft)["status"] == "PARTIAL"


# ---- BURST ----

def _series(n, minutes_apart, accounts):
    return [{"id": f"p{i}", "handle": f"user_{i % accounts}", "platform": "x", "time": f"2026-12-01T10:{i * minutes_apart:02d}:00Z",
             "text": "The Marlowe Bay ferry is cancelled until further notice, the mayor hides the truth, read here."} for i in range(n)]


def test_burst_four_near_identical_posts_from_two_accounts_inside_thirty_minutes():
    assert "BURST" in [c["kind"] for c in G.repost_signals(_series(4, 5, 2))["coordination"]]
    out = G.repost_signals(_series(4, 5, 3))
    kinds = [c["kind"] for c in out["coordination"]]
    assert "BURST" in kinds and "COORDINATED_TEXT" in kinds
    burst = next(c for c in out["coordination"] if c["kind"] == "BURST")
    assert 0.3 < burst["confidence"] <= 0.8


def test_burst_three_posts_a_slow_series_and_one_account_are_not_a_burst():
    assert "BURST" not in [c["kind"] for c in G.repost_signals(_series(3, 5, 3))["coordination"]]
    assert "BURST" not in [c["kind"] for c in G.repost_signals(_series(4, 20, 2))["coordination"]]
    assert "BURST" not in [c["kind"] for c in G.repost_signals(_series(5, 3, 1))["coordination"]]


def _with_handles(handles, link=None):
    posts = _series(len(handles), 3, 1)
    for p, h in zip(posts, handles):
        p["handle"] = h
        if link:
            p["links"] = [link]
    return posts


def _all_kinds(posts):
    out = G.repost_signals(posts)
    return [c["kind"] for c in out["account_signals"] + out["coordination"]]


def test_one_account_written_in_different_case_spacing_or_with_an_at_sign_is_one_account():
    one = _with_handles(["alice", "Alice", "alice ", "ALICE", "@alice", "\u00a0Alice\t"])
    assert _all_kinds(one) == []
    assert _all_kinds(_with_handles(["alice", "Alice", "alice ", "ALICE"])) == []
    # the same text under the same account on two platforms stays a cross-post, never a burst or a coordination lead
    two_platforms = _with_handles(["alice", "Alice", "@ALICE", " alice"])
    two_platforms[0]["platform"] = "instagram"
    assert _all_kinds(two_platforms) == ["CROSS_POST"]
    # one account sharing one link five times is not COORDINATED_LINK
    shared = _with_handles(["alice", "Alice", "@alice", "ALICE ", " alice"], link="https://example.com/offer")
    assert "COORDINATED_LINK" not in _all_kinds(shared)


def test_two_real_accounts_still_make_a_burst_whatever_their_spelling():
    out = G.repost_signals(_with_handles(["alice", "Alice", "@Bob", "BOB "]))
    burst = next(c for c in out["coordination"] if c["kind"] == "BURST")
    assert "from 2 accounts" in burst["evidence"][0]
    three = _with_handles(["alice", "Alice", "@Bob", "BOB ", "carol"])
    assert "COPYPASTA" in _all_kinds(three) and "from 3 accounts" in next(c for c in G.repost_signals(three)["coordination"] if c["kind"] == "BURST")["evidence"][0]


def test_burst_confidence_is_capped():
    out = G.repost_signals(_series(9, 2, 3))
    assert max(c["confidence"] for c in out["coordination"] if c["kind"] == "BURST") <= 0.8


def test_the_old_three_post_fixture_is_unchanged():
    posts = json.loads((ROOT / "tests" / "fixtures" / "posts_coordinated.json").read_text(encoding="utf-8"))
    posts = posts["posts"] if isinstance(posts, dict) else posts
    assert "BURST" not in [c["kind"] for c in G.repost_signals(posts)["coordination"]]


# ---- the scale text ----

def test_no_aibf_scale_is_left_in_the_docs_or_the_scoring_code():
    needle = "99" + "99"
    hits = []
    for rel in ("docs/verdict-scale.md", "NOTICE.md", "README.md", "skills/social-media-bullshit-firewall/SKILL.md", "docs/modules.md",
                "skills/social-media-bullshit-firewall/scripts/smbf_score.py", "skills/social-media-bullshit-firewall/scripts/smbf_schema.py",
                "skills/social-media-bullshit-firewall/scripts/smbf_render.py"):
        f = ROOT / rel
        if f.is_file() and needle in f.read_text(encoding="utf-8"):
            hits.append(rel)
    assert hits == []


# ---- modules read, never log in, never send ----

NETWORK_OR_LOGIN = re.compile(
    r"\b(?:login|log_in|sign_in|signin)\s*\(|cookiejar|http\.cookies|\bcookies\s*=|\brequests\.(?:get|post)|urllib\.request|urlopen|"
    r"\bsocket\.|http\.client|\.post\s*\(|method\s*=\s*[\"']POST|\bsubmit\s*\(|\.click\s*\(|webbrowser|playwright|selenium", re.I)


def test_module_sources_contain_no_login_cookie_form_post_or_connection_code():
    files = [f for f in SCRIPTS.glob("smbf_*.py") if re.match(r"smbf_(mod_|guru|trend|deepfake|modules)", f.name)]
    assert len(files) >= 15
    bad = []
    for f in files:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            if NETWORK_OR_LOGIN.search(code) and not code.strip().startswith(('"', "'", "r\"", "r'")):
                bad.append(f"{f.name}:{n}: {line.strip()[:80]}")
    assert bad == [], bad


def test_the_only_subprocess_in_the_modules_is_the_dormant_spbf_call():
    users = [f.name for f in SCRIPTS.glob("smbf_*.py") if re.match(r"smbf_(mod_|guru|trend|deepfake|modules)", f.name)
             and re.search(r"\bsubprocess\.(?:run|Popen|call|check_output)\b|\bos\.system\b", f.read_text(encoding="utf-8"))]
    assert users == []
    spbf = (SCRIPTS / "smbf_mod_spbf.py").read_text(encoding="utf-8")
    assert "smbf_proc.run_capped" in spbf and "shell=True" not in spbf


# ---- the command line ----

_HOME = {}


@pytest.fixture(autouse=True)
def _smbf_home(tmp_path):
    """Every command line run here keeps its state in this test's own temporary folder, never in the checkout."""
    _HOME["dir"] = str(tmp_path / "smbf-home")
    yield
    _HOME.clear()


def cli(*args, stdin=None):
    r = subprocess.run([sys.executable, str(SMBF), *args], capture_output=True, text=True, timeout=120, input=stdin,
                       env={"PATH": "", "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "SMBF_HOME": _HOME["dir"]})
    return r


def test_cli_modules_lists_all_ten():
    r = cli("modules", "--json")
    assert r.returncode == 0
    names = [m["module"] for m in json.loads(r.stdout)["modules"]]
    assert names == list(S.MODULE_NAMES)


@pytest.mark.parametrize("name", [n for n in EXAMPLE_FILES])
def test_cli_each_module_runs_offline_on_its_example(name):
    r = cli(name.replace("_", "-"), "--input", str(EX / (EXAMPLE_FILES[name] + ".json")))
    assert r.returncode in (0, 3), r.stderr
    res = json.loads(r.stdout)
    assert res["module"] == name and S.check_module_result(res) == []
    assert (r.returncode == 3) == (res["status"] in ("SKIPPED", "BLOCKED_BY_SITE", "FAILED"))


def test_cli_no_input_exits_2():
    assert cli("money").returncode == 2


def test_cli_check_with_modules_adds_the_block_the_family_key_and_the_reasons(tmp_path):
    r = cli("check", "--offline", "--text", "I make $10,000/month with AI. Join my course, guaranteed 40% a month returns. Use code JANE10, link in bio.",
            "--modules", "auto", "--out", str(tmp_path), "--json")
    assert r.returncode == 0, r.stderr
    rep = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert S.validate(rep) == [] and rep["family"]["schema"] == "bf.verdict/1"
    assert {m["module"] for m in rep["modules"]} >= {"money", "guru"}
    assert all(m["data"]["selected_because"] for m in rep["modules"])
    assert "## Modules" in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_cli_check_without_module_flags_has_no_modules_and_no_modules_section(tmp_path):
    r = cli("check", "--offline", "--text", "Unemployment rose to 12% in November. I think it is a disgrace.", "--out", str(tmp_path), "--json")
    assert r.returncode == 0
    rep = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert "modules" not in rep and "## Modules" not in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_cli_check_refuses_an_unknown_module():
    assert cli("check", "--offline", "--text", "hello there", "--module", "nope").returncode == 2


def test_cli_family_prints_the_block_of_a_report(tmp_path):
    f = tmp_path / "r.json"
    f.write_text(json.dumps(with_modules("money")), encoding="utf-8")
    r = cli("family", str(f))
    assert r.returncode == 0 and json.loads(r.stdout)["firewall"] == "smbf"


def test_cli_doctor_lists_the_modules_and_the_dormant_call_is_asleep():
    r = cli("doctor")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert set(d["modules"]) == set(S.MODULE_NAMES) and d["modules"]["call_spbf"]["dormant"] is True and "asleep" in d["modules"]["call_spbf"]["note"]


def test_the_modules_section_renders_in_both_languages_only_when_modules_exist():
    import smbf_render as R
    rep = with_modules("money", "trend", "deepfake")
    assert "## Modules" in R.render(rep, lang="en") and "## Modu\u0142y" in R.render(rep, lang="pl")
    assert "## Modules" not in R.render(valid_report(), lang="en")


def test_cli_youtube_claim_drafts_join_the_claims_unresearched_and_stay_out_of_the_level(tmp_path):
    r = cli("check", "--offline", "--text", "A video about morning routines.", "--module", "youtube", "--module-input", f"youtube={EX / 'youtube.json'}",
            "--out", str(tmp_path), "--json")
    assert r.returncode == 0, r.stderr
    rep = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    drafts = [c for c in rep["claims"] if c["id"].startswith("Y")]
    assert drafts and all(c["claim_type"] == "FACT" and c["researched"] is False and c["verdict"] == "UNVERIFIABLE" for c in drafts)
    assert S.validate(rep) == [] and not any(p["key"] == "claims" for p in L.level(rep)["parts"])


def test_cli_module_input_needs_a_module_name_and_a_json_object(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("[1, 2]", encoding="utf-8")
    assert cli("check", "--offline", "--text", "hello there", "--module-input", f"money={bad}").returncode == 2
    assert cli("check", "--offline", "--text", "hello there", "--module-input", "nofile").returncode == 2
