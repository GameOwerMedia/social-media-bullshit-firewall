"""The page and feed readers check every redirect hop against the robots.txt of the hop's own scheme and host BEFORE it is
requested, share one deadline between the robots.txt reads and the hops of one page, and hand no URL to a third party that the
guard of the fetcher would refuse. Offline: a fake fetcher that can be told not to follow redirects."""
from __future__ import annotations

import urllib.parse

import pytest

import smbf_reach as cr
from reach_helpers import Clock, FakeNet, Resp, now

ARTICLE = ("<html><head><title>Harbour</title></head><body><p>" + "The harbour council met on a cold morning. " * 40 + "</p></body></html>")
HTML = {"content-type": "text/html"}


class Hopwise:
    """routes: url -> (status, headers, body). A 3xx answer carries a Location header. Records every request and its keywords."""

    def __init__(self, routes):
        self.routes, self.calls, self.kw = dict(routes), [], []

    def __call__(self, url, method="GET", headers=None, *, follow_redirects=True, deadline=None):
        self.calls.append(url)
        self.kw.append({"follow_redirects": follow_redirects, "deadline": deadline})
        status, hdrs, body = self.routes.get(url, (404, {}, ""))
        return Resp(status, body, hdrs, url)


def mk(net, **kw):
    clk = Clock()
    kw.setdefault("env", {})
    return cr.Reach(net, now=now, clock=clk, sleep=clk.sleep, **kw), clk


def test_a_redirect_from_http_to_https_is_checked_against_the_https_robots_txt():
    net = Hopwise({"http://a.example/robots.txt": (404, {}, ""), "http://a.example/private": (301, {"location": "https://a.example/private"}, ""),
                   "https://a.example/robots.txt": (200, {}, "User-agent: *\nDisallow: /private\n"),
                   "https://a.example/private": (200, HTML, ARTICLE)})
    res = mk(net)[0].web("http://a.example/private")
    assert res["status"] == "DISALLOWED_BY_ROBOTS" and res["content"] == []
    assert "https://a.example/private" not in net.calls and "https://a.example/robots.txt" in net.calls


def test_a_redirect_to_another_path_of_the_same_host_is_checked_against_the_same_rules():
    net = Hopwise({"https://a.example/robots.txt": (200, {}, "User-agent: *\nDisallow: /private\n"),
                   "https://a.example/go": (302, {"location": "/private/story"}, ""), "https://a.example/private/story": (200, HTML, ARTICLE)})
    res = mk(net)[0].web("https://a.example/go")
    assert res["status"] == "DISALLOWED_BY_ROBOTS" and net.calls == ["https://a.example/robots.txt", "https://a.example/go"]


def test_a_feed_that_redirects_to_a_disallowed_path_is_not_read():
    net = Hopwise({"https://a.example/robots.txt": (200, {}, "User-agent: *\nDisallow: /private\n"),
                   "https://a.example/feed": (301, {"location": "/private/feed.xml"}, ""),
                   "https://a.example/private/feed.xml": (200, {"content-type": "application/rss+xml"}, "<rss/>")})
    res = mk(net)[0].feed("https://a.example/feed")
    assert res["status"] == "DISALLOWED_BY_ROBOTS" and "https://a.example/private/feed.xml" not in net.calls


class Following(Hopwise):
    """A fetcher that follows redirects itself unless it is told not to (the default of the real one)."""

    def __call__(self, url, method="GET", headers=None, *, follow_redirects=True, deadline=None):
        res = super().__call__(url, method, headers, follow_redirects=follow_redirects, deadline=deadline)
        for _ in range(3):
            if follow_redirects and res.status in (301, 302, 307, 308) and res.headers.get("location"):
                nxt = urllib.parse.urljoin(url, res.headers["location"])
                self.calls.append(nxt)
                status, hdrs, body = self.routes.get(nxt, (404, {}, ""))
                res, url = Resp(status, body, hdrs, nxt), nxt
        return res


@pytest.mark.parametrize("where", ["https://a.example/robots.txt", "https://www.a.example/robots.txt", "http://www.a.example/robots.txt",
                                   "https://b.example/robots.txt", "/rules.txt"])
@pytest.mark.parametrize("status", [301, 302, 307, 308])
def test_a_redirect_of_robots_txt_is_never_followed_and_is_could_not_check(where, status):
    allow = (200, {}, "User-agent: *\nAllow: /\n")
    net = Following({"http://a.example/robots.txt": (status, {"location": where}, ""), "http://a.example/p": (200, HTML, ARTICLE),
                     "https://a.example/robots.txt": allow, "https://www.a.example/robots.txt": allow, "http://www.a.example/robots.txt": allow,
                     "https://b.example/robots.txt": allow, "http://a.example/rules.txt": allow})
    for read in ("web", "feed"):
        net.calls.clear(), net.kw.clear()
        res = getattr(mk(net)[0], read)("http://a.example/p")
        assert res["status"] == "ROBOTS_UNCHECKED", (read, where, res["status"])
        assert net.calls == ["http://a.example/robots.txt"] and net.kw[0]["follow_redirects"] is False, net.calls


def test_a_fetcher_that_followed_the_robots_txt_redirect_itself_gives_no_rules():
    net = (FakeNet().add("http://a.example/robots.txt", 200, "User-agent: *\nAllow: /\n", final_url="https://a.example/robots.txt")
           .add("http://a.example/p", 200, ARTICLE, HTML))                                    # the same host, another scheme
    res = mk(net)[0].web("http://a.example/p")
    assert res["status"] == "ROBOTS_UNCHECKED" and net.urls() == ["http://a.example/robots.txt"]


def test_a_hop_whose_robots_txt_cannot_be_read_is_not_requested():
    net = Hopwise({"https://a.example/robots.txt": (404, {}, ""), "https://a.example/x": (302, {"location": "https://b.example/y"}, ""),
                   "https://b.example/robots.txt": (503, {}, "down"), "https://b.example/y": (200, HTML, ARTICLE)})
    res = mk(net)[0].web("https://a.example/x")
    assert res["status"] == "ROBOTS_UNCHECKED" and "https://b.example/y" not in net.calls


def test_an_allowed_chain_is_read_and_each_origin_asks_for_its_robots_txt_once():
    net = Hopwise({"https://a.example/robots.txt": (404, {}, ""), "https://a.example/one": (302, {"location": "/two"}, ""),
                   "https://a.example/two": (302, {"location": "https://b.example/three"}, ""), "https://b.example/robots.txt": (404, {}, ""),
                   "https://b.example/three": (200, HTML, ARTICLE)})
    res = mk(net)[0].web("https://a.example/one")
    assert res["status"] == "OK" and res["items"][0]["data"]["final_url"] == "https://b.example/three"
    assert net.calls == ["https://a.example/robots.txt", "https://a.example/one", "https://a.example/two", "https://b.example/robots.txt",
                         "https://b.example/three"]
    assert [k["follow_redirects"] for u, k in zip(net.calls, net.kw) if not u.endswith("/robots.txt")] == [False] * 3


def test_ignore_robots_still_walks_the_chain_hop_by_hop_without_asking_for_robots_txt():
    net = Hopwise({"https://a.example/one": (302, {"location": "/two"}, ""), "https://a.example/two": (200, HTML, ARTICLE)})
    res = mk(net, ignore_robots=True)[0].web("https://a.example/one")
    assert res["status"] == "OK" and net.calls == ["https://a.example/one", "https://a.example/two"]


@pytest.mark.parametrize("target", ["http://a.example/x", "ftp://a.example/x", "https://u:p\x40a.example/x"])
def test_a_downgrade_and_an_unusable_target_are_refused_before_a_request(target):
    net = Hopwise({"https://a.example/robots.txt": (404, {}, ""), "https://a.example/go": (302, {"location": target}, "")})
    res = mk(net)[0].web("https://a.example/go")
    want = "REFUSED_BY_GUARD" if target.startswith("http:") else "BAD_INPUT"       # a downgrade is a refusal; another scheme or credentials is bad input
    assert res["status"] == want and net.calls == ["https://a.example/robots.txt", "https://a.example/go"]


def test_a_chain_that_never_ends_stops():
    net = Hopwise({"https://a.example/robots.txt": (404, {}, ""), "https://a.example/loop": (302, {"location": "/loop"}, "")})
    res = mk(net)[0].web("https://a.example/loop")
    assert res["status"] == "UPSTREAM_BROKEN"


def test_the_robots_reads_and_the_hops_of_one_page_share_one_deadline():
    net = Hopwise({"https://a.example/robots.txt": (404, {}, ""), "https://a.example/one": (302, {"location": "/two"}, ""),
                   "https://a.example/two": (200, HTML, ARTICLE)})
    r, clk = mk(net)
    r.web("https://a.example/one")
    asked = [k["deadline"] for k in net.kw]
    assert len(asked) == 3 and all(0 < d <= cr.PAGE_DEADLINE for d in asked)
    assert asked[0] > asked[1] > asked[2]                    # the pacing between requests to one host is part of the same deadline

    class Slow(Hopwise):
        def __call__(self, url, method="GET", headers=None, *, follow_redirects=True, deadline=None):
            clk.t += 40                                    # every request takes 40 s of the 60
            return super().__call__(url, method, headers, follow_redirects=follow_redirects, deadline=deadline)
    net = Slow({"https://a.example/robots.txt": (404, {}, ""), "https://a.example/one": (302, {"location": "/two"}, ""),
                "https://a.example/two": (200, HTML, ARTICLE)})
    r, clk = mk(net)
    res = r.web("https://a.example/one")
    assert res["status"] == "TIMEOUT" and net.calls == ["https://a.example/robots.txt", "https://a.example/one"]


def test_a_fetcher_that_follows_redirects_itself_is_checked_after_the_fact_for_scheme_host_and_path():
    robots = "User-agent: *\nDisallow: /private\n"
    for final in ("https://a.example/private", "https://a.example/private/story"):                # another scheme and another path
        net = FakeNet().add("http://a.example/robots.txt", 404, "").add("https://a.example/robots.txt", 200, robots).add(
            "http://a.example/go", 200, ARTICLE, HTML, final_url=final)
        res = mk(net)[0].web("http://a.example/go")
        assert res["status"] == "DISALLOWED_BY_ROBOTS" and res["content"] == [] and res["items"] == [], final


# ---- addresses handed to a third party

class Judged(FakeNet):
    def target_check(self, url):
        return "localtest.me resolves to a non-public address" if "localtest.me" in url else None


def test_a_name_the_guard_refuses_is_not_handed_to_the_archive_or_the_reader_proxy():
    net = Judged()
    r, _ = mk(net, allow_third_party=("jina",))
    res = r.archive_availability("http://localtest.me/")
    assert res["status"] == "REFUSED_BY_GUARD" and net.calls == []
    res = r.archive_snapshot("http://localtest.me/")
    assert res["status"] == "REFUSED_BY_GUARD" and net.calls == []
    run = cr._Run(r, "web", "http://localtest.me/")
    assert r._jina(run, "http://localtest.me/", (cr.UPSTREAM_BROKEN, None)) is False and run.status == "REFUSED_BY_GUARD" and net.calls == []


@pytest.mark.parametrize("url", ["ftp://example.com/x", "file:///etc/passwd", "not a url", "http:///x"])
def test_a_malformed_url_or_an_unsupported_scheme_is_bad_input_not_a_guard_refusal(url):
    net = Judged()
    r, _ = mk(net)
    for res in (r.archive_availability(url), r.archive_snapshot(url), r.web(url)):
        assert res["status"] == "BAD_INPUT" and net.calls == []


# ---- the third-party reader has its own deadline; block pages are judged by what a visitor reads; bad input is bad input

def test_the_third_party_reader_has_a_deadline_of_its_own_after_a_page_that_used_up_its_own():
    box, seen = {}, {}
    jina = "https://r.jina.ai/https://a.example/p"

    def net(url, method="GET", headers=None, *, follow_redirects=True, deadline=None):
        seen[url] = deadline
        if url == "https://a.example/robots.txt":
            return Resp(404, "", {}, url)
        if url == "https://a.example/p":
            box["clk"].advance(70)                         # the page fetch used its whole 60 seconds
            return Resp(503, "down", {}, url)
        return Resp(200, "Title: x\nMarkdown Content:\n" + "Readable text from the proxy about the harbour. " * 8, {"content-type": "text/plain"}, url)
    r, clk = mk(net, allow_third_party=("jina",))
    box["clk"] = clk
    res = r.web("https://a.example/p", third_party="jina")
    assert res["status"] == "OK" and res["backend"] == "third-party:jina", res["error"]
    assert seen[jina] is None                              # no leftover of the page's deadline: the reader's own default applies


def _web(body, status=200):
    net = Hopwise({"https://a.example/robots.txt": (404, {}, ""), "https://a.example/p": (status, HTML, body)})
    return mk(net)[0].web("https://a.example/p")


def test_noscript_text_is_visible_text_for_a_bot_check():
    shell = "<html><head><title>Example</title></head><body><noscript>Enable JavaScript and cookies to continue</noscript><p>Loading</p></body></html>"
    assert _web(shell)["status"] == "PLATFORM_BLOCKED"
    weak = "<html><head><title>Example</title></head><body><noscript>Please complete the captcha</noscript><p>Loading</p></body></html>"
    assert _web(weak)["status"] == "PLATFORM_BLOCKED"
    article = ARTICLE.replace("</body>", "<noscript>captcha</noscript></body>")
    assert _web(article)["status"] == "OK"                 # a long page that mentions the word in a noscript is an article


def test_the_page_title_is_the_first_title_and_an_svg_title_does_not_join_it():
    page = "<html><head><title>Just a moment...</title></head><body><svg><title>icon</title></svg><p>Loading</p></body></html>"
    assert _web(page)["status"] == "PLATFORM_BLOCKED"
    late = "<html><body><p>Loading</p><title>Just a moment...</title></body></html>"          # a title anywhere in the document is the title
    assert _web(late)["status"] == "PLATFORM_BLOCKED"


def test_the_title_of_an_error_page_is_read_for_a_bot_check():
    challenge = "<html><head><title>Just a moment...</title></head><body></body></html>"          # nothing else on the page
    for status in (404, 410, 503):
        assert _web(challenge, status)["status"] == "PLATFORM_BLOCKED", status
    for title in ("Page not found", "Access Denied", "Captcha"):               # a weak word in the title is not a strong bot-check sentence
        assert _web(f"<html><head><title>{title}</title></head><body></body></html>", 404)["status"] == "NOT_FOUND", title
    assert _web("<html><head><title>Verify you are human</title></head><body><p>Not found</p></body></html>", 410)["status"] == "PLATFORM_BLOCKED"


def test_an_unclosed_title_is_cut_and_does_not_swallow_the_page():
    page = cr.html_to_text("<html><head><title>" + "x " * 300 + "<body><p>Verify you are human</p></body></html>")
    assert len(page["title"]) <= cr.UNCLOSED_TITLE_MAX and "Verify you are human" in page["text"]
    page = cr.html_to_text("<html><head><title>Example site<body><p>Hello there</p></body></html>")
    assert page["title"] == "Example site" and page["text"] == "Hello there"
    many = cr.html_to_text("<title>one<p>first text</p>" + "<title>two<p>second text</p>" * 3)          # more than one title that is never closed
    assert many["title"] == "one" and many["text"].count("text") == 4
    closed = cr.html_to_text("<html><head><title>" + "y" * 250 + "</title></head><body><p>Hello there</p></body></html>")
    assert closed["title"] == "y" * 250 and closed["text"] == "Hello there"        # a title that is closed is read whole
    assert _web("<html><head><title>Not found<body><p>Verify you are human</p></body></html>", 404)["status"] == "PLATFORM_BLOCKED"
    assert _web(ARTICLE.replace("</title>", ""))["status"] == "OK"                 # an article whose title tag was never closed is still read


def test_a_script_file_name_is_not_a_bot_check_and_a_404_stays_a_missing_page():
    unavailable = '<html><head><link rel="preload" href="/static/captcha.js" as="script"></head><body><p>Gateway unavailable</p></body></html>'
    assert _web(unavailable, 503)["status"] == "UPSTREAM_BROKEN"
    assert _web("<html><body><p>Page not found. Captcha. Access denied. Please sign in to continue.</p></body></html>", 404)["status"] == "NOT_FOUND"
    assert _web("<html><body><p>Verify you are human</p></body></html>", 404)["status"] == "PLATFORM_BLOCKED"       # a plain bot-check sentence still is


def test_an_unusable_host_name_and_an_upper_case_downgrade_are_judged_before_any_request():
    net = Hopwise({})
    for call in (lambda r: r.web("https://" + "\u00e9" + "..example/x"), lambda r: r.archive_availability("https://" + "\u00e9" + "..example/x")):
        assert call(mk(net)[0])["status"] == "BAD_INPUT"
    assert net.calls == []
    down = Hopwise({"https://a.example/robots.txt": (404, {}, ""), "https://a.example/go": (302, {"location": "HTTP://a.example/x"}, "")})
    assert mk(down)[0].web("https://a.example/go")["status"] == "REFUSED_BY_GUARD" and "http://a.example/x" not in [c.lower() for c in down.calls]


def test_a_robots_read_that_ran_out_of_time_is_not_kept_for_the_origin():
    calls = []

    def net(url, method="GET", headers=None, *, follow_redirects=True, deadline=None):
        calls.append(url)
        if url == "https://a.example/robots.txt":
            raise TimeoutError("the overall deadline of this page fetch has passed")
        return Resp(200, ARTICLE, HTML, url)
    r = mk(net)[0]
    run = cr._Run(r, "web", "https://a.example/p")
    assert r._robots_allows(run, "https://a.example/p") is False
    assert "https://a.example" not in run.robots


class Stubborn:
    """A fetcher that takes ``follow_redirects`` but follows redirects anyway, and reports the address it ended on."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url, method="GET", headers=None, *, follow_redirects=True, deadline=None):
        self.calls.append(url)
        return self.routes[url]


ROBOTS_MOVED = ["https://b.example/robots.txt", "http://a.example/robots.txt", "https://a.example:8443/robots.txt",
                "https://a.example/other.txt", "https://a.example/robots.txt?x=1", "https://www.a.example/robots.txt"]


@pytest.mark.parametrize("final", ROBOTS_MOVED)
@pytest.mark.parametrize("status", [400, 401, 403, 404, 410, 451, 200])
def test_a_robots_txt_answer_from_another_address_is_could_not_check_whatever_its_status(final, status):
    start = "https://a.example/robots.txt"
    for read, target in (("web", "https://a.example/p"), ("feed", "https://a.example/p")):
        plain = (FakeNet().add(start, status, "User-agent: *\nAllow: /\n" if status == 200 else "nothing", final_url=final)
                 .add(target, 200, ARTICLE, HTML))
        stubborn = Stubborn({start: Resp(status, "nothing", {}, final), target: Resp(200, ARTICLE, HTML, target)})
        for net, calls in ((plain, plain.urls), (stubborn, lambda: stubborn.calls)):
            reach = mk(net)[0]
            res = getattr(reach, read)(target)
            assert res["status"] == "ROBOTS_UNCHECKED" and res["error"]["code"] == "ROBOTS_UNCHECKED", (read, final, status, res["status"])
            assert res["error"]["final"] is True and calls() == [start], (read, final, status, calls())


def test_a_4xx_answer_from_the_robots_txt_address_itself_is_still_no_rules():
    start = "https://a.example/robots.txt"
    for status in (400, 401, 403, 404, 410, 451):
        stubborn = Stubborn({start: Resp(status, "nothing", {}, start), "https://a.example/p": Resp(200, ARTICLE, HTML, "https://a.example/p")})
        assert mk(stubborn)[0].web("https://a.example/p")["status"] == "OK", status
        assert stubborn.calls == [start, "https://a.example/p"], status


def test_a_robots_txt_answer_from_another_address_is_not_kept_for_the_origin():
    start = "https://a.example/robots.txt"
    net = Stubborn({start: Resp(404, "nothing", {}, "https://b.example/robots.txt"), "https://a.example/p": Resp(200, ARTICLE, HTML, "https://a.example/p")})
    reach, _ = mk(net)
    assert reach.web("https://a.example/p")["status"] == "ROBOTS_UNCHECKED"
    assert reach.web("https://a.example/p")["status"] == "ROBOTS_UNCHECKED" and net.calls == [start, start]       # asked again, never cached


def test_a_title_closed_without_its_greater_than_sign_does_not_swallow_the_page():
    body = "<p>Revenue rose 12 percent in the quarter according to the filing, and the board met on a cold morning.</p></body></html>"
    for closer in ("</title", "</title2>", "</titlefoo>", "</title <p>"):
        page = cr.html_to_text(f"<html><title>Quarterly results{closer}{body}")
        assert "Revenue rose 12 percent" in page["text"], closer
        assert page["title"].startswith("Quarterly results"), closer
        assert _web(f"<html><title>Quarterly results{closer}{body}")["status"] == "OK", closer
    for closer in ("</title", "</titlefoo>"):
        blocked = f"<html><title>Page{closer}<p>" + "Plain filler words. " * 40 + "Verify you are human</p></body></html>"
        assert _web(blocked, 404)["status"] == "PLATFORM_BLOCKED", closer
    closed = cr.html_to_text("<html><title>Quarterly results</title >" + body)
    assert closed["title"] == "Quarterly results" and closed["doc_text"] == closed["text"]


def test_the_text_of_a_title_that_was_cut_is_checked_like_the_text_of_a_closed_title():
    filler = "<p>" + "The harbour council met on a cold morning. " * 20 + "</p>"
    split = "a " * 95                                                    # 190 characters: the cut after 200 falls inside the phrase
    bot = f"<html><title>{split}verify you are human{filler}</html>"
    assert cr.html_to_text(bot)["title"] == ("a " * 95 + "verify you")[:200].strip()
    page = cr.html_to_text(bot)
    assert "verify you are human" in page["doc_text"] and "verify you are human" not in page["text"]
    assert _web(bot)["status"] == "PLATFORM_BLOCKED"
    login = f'<html><title>{split}please sign in to continue<input type="password">{filler}</html>'
    assert _web(login)["status"] == "LOGIN_REQUIRED"
    plain = f"<html><title>{split}and then some<input>{filler}</html>"
    assert _web(plain)["status"] == "OK"
