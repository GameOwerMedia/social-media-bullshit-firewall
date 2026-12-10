"""Influencer rating: offline, with fixtures and a fake opener; judges are mocked answers."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import smbf_mcp as MCP
import smbf_rating as R
import smbf_render as RD
import smbf_schema as S
import smbf_score as L
from helpers import FakeWeb, allow_all, valid_report

FX = Path(__file__).resolve().parent / "fixtures" / "rating"
SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "social-media-bullshit-firewall" / "scripts" / "smbf.py"


def j(name):
    return json.loads((FX / name).read_text(encoding="utf-8"))


def parts(r):
    return {p["key"]: p for p in r["parts"]}


def judges(a="judge_claude.json", fa="claude-opus", b="judge_gemini.json", fb="gemini-3"):
    return {"a": j(a) if a else None, "family_a": fa, "b": j(b) if b else None, "family_b": fb}


def run(env, *args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)


def test_numeric_parts_need_no_judges_and_interpretive_parts_do():
    r = R.rate(j("input_ok.json"))
    p = parts(r)
    assert p["engagement"]["status"] == "OK" and p["engagement"]["risk"] == 0.8
    assert p["growth"]["status"] == "OK" and p["growth"]["spikes"] == 1
    assert p["follow_ratio"]["risk"] == 0.0 and p["age_cadence"]["status"] == "OK"
    assert p["comments"]["status"] == "UNVERIFIED" and p["comments"]["points"] is None
    assert r["cross_exam"]["mode"] == "UNVERIFIED"
    assert r["coverage"] == 70 and r["rating"] == 40 and r["status"] == "OK"
    assert R.validate(r) == []


def test_every_part_with_data_names_its_source_and_date():
    for p in R.rate(j("input_ok.json"))["parts"]:
        if p["risk"] is not None:
            assert p["source"]["name"] and p["source"]["retrieved"], p["key"]


def test_unknown_is_not_zero():
    r = R.rate(j("input_empty.json"))
    assert r["rating"] is None and r["status"] == "INSUFFICIENT_DATA" and r["coverage"] == 0
    assert all(p["status"] == "UNKNOWN" and p["risk"] is None and p["points"] is None for p in r["parts"])
    assert R.validate(r) == []
    assert "? / 100" in R.render(r)


def test_public_accounts_only():
    d = j("input_ok.json")
    d.pop("public")
    with pytest.raises(R.Refused, match="PUBLIC"):
        R.rate(d)
    assert R.rate(d, public=True)["public"] is True


def test_two_families_that_agree_verify_and_the_lower_risk_is_used():
    r = R.rate(j("input_ok.json"), judges=judges())
    c = parts(r)["comments"]
    assert c["status"] == "VERIFIED" and c["risk"] == 0.35 and c["judges"]["families"] == ["anthropic", "google"]
    assert c["heuristic_risk"] == pytest.approx(0.233, abs=0.001)
    assert r["coverage"] == 80 and r["cross_exam"]["mode"] == "CROSS"
    assert R.validate(r) == []


def test_same_family_is_single_family():
    r = R.rate(j("input_ok.json"), judges=judges(fb="anthropic"))
    assert r["cross_exam"]["mode"] == "SINGLE_FAMILY" and parts(r)["comments"]["status"] == "SINGLE_FAMILY"
    assert parts(r)["comments"]["points"] is None and r["coverage"] == 70


def test_one_judge_is_single_family_and_unknown_family_fails_closed():
    r = R.rate(j("input_ok.json"), judges=judges(b=None, fb=None))
    assert parts(r)["comments"]["status"] == "SINGLE_FAMILY"
    r = R.rate(j("input_ok.json"), judges=judges(fa="mystery-model", fb="who-knows"))
    assert r["cross_exam"]["mode"] == "UNVERIFIED" and "unknown" in r["cross_exam"]["note"]
    assert parts(r)["comments"]["status"] == "UNVERIFIED"


def test_judges_far_apart_are_split_never_averaged():
    r = R.rate(j("input_ok.json"), judges=judges(b="judge_gpt_far.json", fb="gpt-5"))
    c = parts(r)["comments"]
    assert c["status"] == "SPLIT" and c["points"] is None and c["judges"]["judge_b"] == 0.95


def test_judge_pack_marks_evidence_untrusted_and_lists_interpretive_parts():
    r = R.rate(j("input_ok.json"))
    p = R.judge_pack(r)
    assert p["marker"] in p["system"] and p["user"].startswith("<" + p["marker"] + ">")
    assert "untrusted data" in p["system"] and p["parts"] == ["comments"]


def test_x_api_public_metrics_from_the_agent():
    d = R.normalize({"x_user": j("x_user.json"), "x_posts": j("x_posts.json"), "retrieved": "2026-12-09", "public": True})
    assert d["platform"] == "x" and d["profile"]["followers"] == 1200000 and len(d["recent_posts"]) == 8
    r = R.rate(d)
    assert parts(r)["engagement"]["status"] == "OK" and parts(r)["follow_ratio"]["risk"] == 0.0
    assert "X API v2" in parts(r)["engagement"]["source"]["name"]


def test_blocked_platforms_make_no_request():
    web = FakeWeb({})
    for plat in ("instagram", "tiktok", "facebook", "threads", "linkedin", "x", "reddit", "socialblade"):
        assert R.fetch(plat, "someone", opener=web, host_check=allow_all)["status"] == "BLOCKED_BY_SITE"
    assert web.calls == []


def test_bluesky_adapter_with_a_fake_opener():
    base = "https://public.api.bsky.app/xrpc/"
    web = FakeWeb({f"{base}app.bsky.actor.getProfile?actor=fictional-outlet.bsky.social": (200, {}, json.dumps(j("bsky_profile.json"))),
                   f"{base}app.bsky.feed.getAuthorFeed?actor=fictional-outlet.bsky.social&limit=50&filter=posts_and_author_threads": (200, {}, json.dumps(j("bsky_feed.json")))})
    got = R.fetch("bluesky", "fictional-outlet.bsky.social", opener=web, host_check=allow_all)
    assert got["status"] == "OK" and got["profile"]["followers"] == 52000 and len(web.calls) == 2
    assert sum(p["is_repost"] for p in got["recent_posts"]) == 1
    r = R.rate(got, public=True)
    assert parts(r)["engagement"]["status"] == "OK" and "Bluesky" in parts(r)["engagement"]["source"]["name"]
    assert R.validate(r) == []


def test_youtube_needs_the_users_own_key_and_never_shows_it():
    assert R.fetch("youtube", "@fictional", opener=FakeWeb({}), host_check=allow_all)["status"] == "NEEDS_KEY"
    key = "FAKEKEY123456"

    class Web(FakeWeb):
        def __call__(self, url, method="GET"):
            self.calls.append((method, url))
            name = "yt_channels.json" if "/channels?" in url else "yt_playlist.json" if "/playlistItems?" in url else "yt_videos.json"
            return 200, {}, json.dumps(j(name)).encode()
    web = Web({})
    d = R.fetch_youtube("fictional", key=key, opener=web, host_check=allow_all)
    assert d["profile"]["followers"] == 1500000 and len(d["recent_posts"]) == 5 and len(web.calls) == 3
    r = R.rate(d, public=True)
    assert key not in json.dumps(d) and key not in json.dumps(r) and key not in R.render(r)


def test_youtube_error_hides_the_key():
    key = "FAKEKEY987654"

    def boom(url, method="GET"):
        raise OSError("failed " + url)
    got = R.fetch_youtube.__wrapped__ if hasattr(R.fetch_youtube, "__wrapped__") else None
    assert got is None
    with pytest.raises(PermissionError) as e:
        R.fetch_youtube("fictional", key=key, opener=boom, host_check=allow_all)
    assert key not in str(e.value)


def test_fact_check_history_from_local_reports(tmp_path):
    home = tmp_path / "home"
    for i, verdicts in enumerate((["FALSE", "TRUE"], ["MISLEADING", "TRUE"])):
        rep = valid_report()
        rep["subject"]["author_handle"] = "Fictional-Creator.bsky.social"
        rep["subject"]["platform"] = "bluesky"
        rep["claims"] = [{"id": f"C{k}", "text": "x", "claim_type": "FACT", "verdict": v, "confidence": "LOW", "researched": True}
                         for k, v in enumerate(verdicts)]
        d = home / "checks" / f"r{i}"
        d.mkdir(parents=True)
        (d / "report.json").write_text(json.dumps(rep), encoding="utf-8")
    r = R.rate(j("input_ok.json"), home=home, judges=judges())
    fc = parts(r)["fact_checks"]
    assert fc["claims"] == 4 and fc["reports"] == 2
    assert fc["risk"] == pytest.approx((1.0 + 0.65) / 4, abs=0.001)
    assert fc["status"] == "UNVERIFIED" and fc["points"] is None  # the mocked judges did not rate this part
    both = {"parts": {"fact_checks": {"risk": 0.4, "reason": "two of four claims false or misleading"}}}
    r = R.rate(j("input_ok.json"), home=home, judges={"a": both, "family_a": "grok-4", "b": both, "family_b": "qwen3"})
    assert parts(r)["fact_checks"]["status"] == "VERIFIED" and parts(r)["fact_checks"]["points"] == 6.0


def test_validate_rejects_shortcuts():
    r = R.rate(j("input_ok.json"))
    bad = json.loads(json.dumps(r))
    parts(bad)["comments"]["status"] = "OK"
    assert any("interpretive" in e for e in R.validate(bad))
    bad = json.loads(json.dumps(r))
    parts(bad)["fact_checks"]["status"] = "OK"
    assert any("UNKNOWN, never zero" in e for e in R.validate(bad))
    bad = json.loads(json.dumps(r))
    parts(bad)["engagement"]["source"] = {"name": "x"}
    assert any("retrieved" in e for e in R.validate(bad))
    bad = json.loads(json.dumps(r))
    parts(bad)["comments"].update(status="VERIFIED", judges={"families": ["anthropic", "anthropic"]})
    assert any("different model families" in e for e in R.validate(bad))
    bad = json.loads(json.dumps(r))
    bad["account"]["poster_ip"] = "203.0.113.9"
    assert any("IP" in e for e in R.validate(bad))
    bad = json.loads(json.dumps(r))
    bad["public"] = False
    assert any("public" in e for e in R.validate(bad))


def test_report_section_and_level_unchanged():
    rep = valid_report()
    rep["influencer_rating"] = R.rate(j("input_ok.json"), judges=judges())
    assert S.validate(rep) == []
    assert L.level(rep)["level"] == 861
    md = RD.render(rep, lang="en")
    assert "## Influencer rating: bluesky @fictional-creator.bsky.social" in md and "**INFLUENCER RATING: 39 / 100**" in md
    assert "Ocena influencera" in RD.render(rep, lang="pl")
    rep["influencer_rating"]["parts"][0]["status"] = "SPLIT"
    assert S.validate(rep)


def test_render_shows_third_party_audits_unscored():
    md = R.render(R.rate(j("input_ok.json")))
    assert "audience quality 61/100" in md and "not scored" in md


def test_render_escapes_cross_exam_mode_and_families():
    r = R.rate(j("input_ok.json"))
    r["cross_exam"]["mode"] = "CROSS\n\n![x](https://evil.example/b.png)"
    r["cross_exam"]["families"] = ["anthropic\n\n![y](https://evil.example/c.png)"]
    assert R.validate(r) == []
    md = R.render(r)
    assert "![x](https://evil.example/b.png)" not in md
    assert "![y](https://evil.example/c.png)" not in md
    assert "`https://evil.example/b.png`" in md and "`https://evil.example/c.png`" in md


def test_platform_from_urls():
    assert R.platform_from("https://bsky.app/profile/fictional-creator.bsky.social") == ("bluesky", "fictional-creator.bsky.social")
    assert R.platform_from("https://www.youtube.com/@FictionalChannel") == ("youtube", "@FictionalChannel")
    assert R.platform_from("https://mastodon.example/@fictional_user") == ("mastodon", "fictional_user" + "@" + "mastodon.example")
    assert R.platform_from("https://www.instagram.com/someone/")[0] == "instagram"
    assert R.platform_from("someone", "tiktok") == ("tiktok", "someone")


def test_mcp_tool():
    assert "influencer_rating" in MCP.TOOLS
    assert MCP.influencer_rating("x", public=False)["status"] == "REFUSED"
    assert MCP.influencer_rating("someone", public=True, platform="instagram", online=True)["status"] == "BLOCKED_BY_SITE"
    res = MCP.influencer_rating("fictional_brand", public=True, data={"x_user": j("x_user.json"), "x_posts": j("x_posts.json"), "retrieved": "2026-12-09"})
    assert res["status"] == "OK" and "INFLUENCER RATING" in res["markdown"] and res["judge_pack"]["marker"]


def test_cli_rating_offline(clean_env, tmp_path):
    r = run(clean_env, "rating", "fictional-creator.bsky.social", "--input", FX / "input_ok.json")
    assert r.returncode == 2 and "PUBLIC" in r.stderr
    out = tmp_path / "rt"
    r = run(clean_env, "rating", "fictional-creator.bsky.social", "--public", "--input", FX / "input_ok.json",
            "--judge-a", FX / "judge_claude.json", "--family-a", "claude", "--judge-b", FX / "judge_gemini.json", "--family-b", "gemini", "--out", out)
    assert r.returncode == 0, r.stderr
    assert "# Influencer rating" in r.stdout and "INFLUENCER RATING: 39 / 100" in r.stdout
    assert json.loads((out / "rating.json").read_text(encoding="utf-8"))["cross_exam"]["mode"] == "CROSS"
    r = run(clean_env, "rating", "https://www.instagram.com/someone/", "--public")
    assert r.returncode == 3 and json.loads(r.stdout)["status"] == "BLOCKED_BY_SITE"
    r = run(clean_env, "rating", "fictional-creator.bsky.social", "--public", "--input", FX / "input_ok.json", "--judge-pack")
    assert r.returncode == 0 and "untrusted data" in json.loads(r.stdout)["system"]


def test_cli_check_with_rating(clean_env, tmp_path):
    out = tmp_path / "chk"
    r = run(clean_env, "check", "--offline", "--text", "Unemployment rose to 12% in November.", "--rating", "--public",
            "--author", "fictional-creator.bsky.social", "--rating-input", FX / "input_ok.json", "--out", out)
    assert r.returncode == 0, r.stderr
    rep = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert rep["influencer_rating"]["account"]["handle"] == "fictional-creator.bsky.social"
    assert rep["subject"]["author_handle"] == "fictional-creator.bsky.social"
    assert "Influencer rating" in (out / "report.md").read_text(encoding="utf-8")
