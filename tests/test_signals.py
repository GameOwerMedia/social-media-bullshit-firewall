import smbf_signals as G
from helpers import load

TEXT_AI = ("In today's fast-paced world, it is important to note that we must delve into the details. "
           "This is a testament to our community. I hope this helps.")


def _no_verdict(items):
    for s in items:
        assert 0 <= s["confidence"] <= 1
        assert not {"verdict", "label", "is_ai"} & set(s)


def test_ai_text_signals_are_evidence():
    sig = G.ai_text_signals(TEXT_AI)
    assert sig and sig[0]["signal"] == "stock LLM phrasing"
    _no_verdict(sig)


def test_boilerplate_is_stronger():
    sig = G.ai_text_signals("As an AI language model, I cannot share opinions about the election.")
    assert sig[0]["signal"] == "leftover chatbot boilerplate"
    assert sig[0]["confidence"] == 0.8


def test_plain_text_gives_no_ai_signal():
    assert G.ai_text_signals("Council meeting moved to Thursday. Bring an umbrella.") == []


def test_media_c2pa_and_exif():
    c2pa = G.media_signals(load("media_c2pa.json"))
    assert c2pa and "C2PA" in c2pa[0]["signal"] and c2pa[0]["confidence"] == 0.9
    exif = G.media_signals(load("media_exif.json"))
    assert exif and exif[0]["signal"] == "metadata names a generative tool"
    assert G.media_signals(load("media_none.json")) == []
    _no_verdict(c2pa + exif)


def test_spam_signals():
    s = G.spam_signals('Huge GIVEAWAY! Comment "WIN" and I\'ll DM you https://bit.ly/x1 ' + " ".join(f"#t{i}" for i in range(9)))
    assert s and s[0]["kind"] == "SPAM"
    assert any("shortener" in e for e in s[0]["evidence"])
    assert G.spam_signals("Council meeting moved to Thursday.") == []


def test_account_signals():
    bot = G.account_signals(load("account_botlike.json"))
    assert bot and bot[0]["kind"] == "BOT_LIKE" and 0.5 < bot[0]["confidence"] <= 0.9
    assert G.account_signals(load("account_normal.json")) == []


def test_reposts_crossposts_and_coordination():
    res = G.repost_signals(load("posts_coordinated.json"))
    kinds = sorted(s["kind"] for s in res["account_signals"])
    assert kinds == ["COPYPASTA", "CROSS_POST"]
    co = {c["kind"]: c for c in res["coordination"]}
    assert set(co) == {"COORDINATED_TEXT", "COORDINATED_LINK"}
    assert len(co["COORDINATED_TEXT"]["members"]) == 3
    assert "not proof" in co["COORDINATED_TEXT"]["note"]
    copypasta = [s for s in res["account_signals"] if s["kind"] == "COPYPASTA"][0]
    assert copypasta["members"][0].startswith("x:@acct_one")


def test_unrelated_posts_do_not_group():
    posts = [{"id": "1", "platform": "x", "handle": "a", "text": "Rain in the north today."},
             {"id": "2", "platform": "x", "handle": "b", "text": "New bakery opened downtown."}]
    assert G.repost_signals(posts) == {"account_signals": [], "coordination": []}


def test_modality_is_set_so_the_score_can_keep_text_and_media_apart():
    assert all(s["modality"] == "text" for s in G.ai_text_signals(TEXT_AI))
    assert all(s["modality"] == "media" for s in G.media_signals(load("media_c2pa.json")))
    assert all(s["modality"] == "media" for s in G.media_signals(load("media_exif.json")))


def test_generator_names_match_whole_words_only():
    assert G.media_signals({"Software": "Aveoline photo editor"}) == []
