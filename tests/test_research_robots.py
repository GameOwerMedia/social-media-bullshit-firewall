"""research fetch follows the same robots.txt policy as the readers (smbf_robots): 4xx = no rules, 5xx / unreachable /
off-host redirect = the page is not fetched and the result says it could not check, a file cut at the read limit is could-not-check,
a guard refusal is final. The opt-out is a command-line option; the MCP server never sets it. Offline: a fake fetcher."""
import json
import urllib.parse

import pytest

import smbf_research as cr
import smbf_robots
import smbf_store as cs

PAGE = "https://news.example.com/bridge"
ROBOTS = "https://news.example.com/robots.txt"
BODY = ("<html><head><title>Bridge</title></head><body><p>" + "The Harbor Bridge opened on a day in March and is long. " * 8
        + "</p></body></html>").encode()


class Net:
    def __init__(self, robots):
        self.robots, self.calls = robots, []

    def __call__(self, url):
        self.calls.append(url)
        if url == ROBOTS:
            if isinstance(self.robots, BaseException):
                raise self.robots
            status, body = self.robots[0], self.robots[1]
            extra = self.robots[2] if len(self.robots) > 2 else {}
            return {"status": status, "headers": {"content-type": "text/plain"}, "url": extra.get("url", url),
                    "body": body if isinstance(body, bytes) else body.encode(), "truncated": extra.get("truncated", False)}
        return {"status": 200, "headers": {"content-type": "text/html"}, "url": url, "body": BODY}


def engine(tmp_path, net, **kw):
    st = cs.RunStore.create(tmp_path / "run", "Did the bridge open?")
    return cr.Engine(st, http_get=net, **kw), st


@pytest.mark.parametrize("status", [400, 401, 403, 404, 410])
def test_4xx_robots_means_no_rules_and_the_page_is_fetched(tmp_path, status):
    net = Net((status, b"nothing"))
    eng, st = engine(tmp_path, net)
    assert "source" in eng.fetch(PAGE) and net.calls == [ROBOTS, PAGE]


@pytest.mark.parametrize("status", [500, 502, 503, 429])
def test_5xx_robots_means_could_not_check_and_nothing_is_fetched(tmp_path, status):
    net = Net((status, b"oops"))
    eng, st = engine(tmp_path, net)
    out = eng.fetch(PAGE)
    assert out["robots"] == "ROBOTS_UNCHECKED" and "could not read robots.txt" in out["refused"] and "assumed disallowed" in out["refused"]
    assert "not a statement by the site" in out["refused"] and net.calls == [ROBOTS]
    assert st.source_ids() == [] and st.meta()["counters"]["fetches"] == 0
    assert st.read_json("fetchlog.json")[-1]["outcome"] == "refused"


def test_unreachable_robots_and_an_off_host_answer_are_could_not_check(tmp_path):
    for robots in (TimeoutError("slow"), OSError("reset")):
        net = Net(robots)
        eng, st = engine(tmp_path / str(id(robots)), net)
        assert eng.fetch(PAGE)["robots"] == "ROBOTS_UNCHECKED" and net.calls == [ROBOTS]
    net = Net((200, "User-agent: *\nAllow: /\n", {"url": "https://elsewhere.example/robots.txt"}))
    eng, st = engine(tmp_path / "off", net)
    assert eng.fetch(PAGE)["robots"] == "ROBOTS_UNCHECKED" and net.calls == [ROBOTS]


def test_a_disallow_rule_blocks_with_its_own_code(tmp_path):
    net = Net((200, "User-agent: *\nDisallow: /bridge\n"))
    eng, st = engine(tmp_path, net)
    out = eng.fetch(PAGE)
    assert out["robots"] == "DISALLOWED_BY_ROBOTS" and "disallows this path" in out["refused"] and net.calls == [ROBOTS]


def test_a_robots_file_that_was_cut_at_the_read_limit_is_could_not_check(tmp_path):
    pad = "# padding\n" * 50
    for n, body in enumerate(("User-agent: *\nAllow: /\n" + pad, "User-agent: *\nDisallow: /bridge\n" + pad, "User-agent: *\nDisallow: /brid")):
        net = Net((200, body, {"truncated": True}))               # the rules of the part that was not read are not guessed
        eng, st = engine(tmp_path / str(n), net)
        out = eng.fetch(PAGE)
        assert out["robots"] == "ROBOTS_UNCHECKED" and "longer than the read limit" in out["refused"] and net.calls == [ROBOTS]
    net = Net((200, "User-agent: *\nAllow: /\n"))
    eng, st = engine(tmp_path / "whole", net)
    assert "source" in eng.fetch(PAGE)


class Following:
    """A fetcher that follows redirects itself unless it is told not to (the default of the real one). routes: url -> (status,
    location or None, body)."""

    def __init__(self, routes):
        self.routes, self.calls, self.kw = routes, [], []

    def __call__(self, url, *, follow_redirects=True):
        self.calls.append(url)
        self.kw.append(follow_redirects)
        for _ in range(4):
            status, where, body = self.routes.get(url, (404, None, b""))
            if follow_redirects and where and 300 <= status < 400:
                url = urllib.parse.urljoin(url, where)
                continue
            headers = {"content-type": "text/html" if url == PAGE else "text/plain"}
            return {"status": status, "headers": dict(headers, **({"location": where} if where else {})), "url": url, "body": body}
        raise cr.FetchError("too many redirects", "TOO_MANY_REDIRECTS")


@pytest.mark.parametrize("where", ["https://news.example.com/other-robots.txt", "https://www.news.example.com/robots.txt",
                                   "http://news.example.com/robots.txt", "https://elsewhere.example/robots.txt", "/rules.txt"])
@pytest.mark.parametrize("status", [301, 302, 307, 308])
def test_a_redirect_of_robots_txt_is_never_followed_and_is_could_not_check(tmp_path, where, status):
    allow = (200, None, b"User-agent: *\nAllow: /\n")
    net = Following({ROBOTS: (status, where, b""), PAGE: (200, None, BODY), "https://news.example.com/other-robots.txt": allow,
                     "https://www.news.example.com/robots.txt": allow, "http://news.example.com/robots.txt": allow,
                     "https://elsewhere.example/robots.txt": allow, "https://news.example.com/rules.txt": allow})
    eng, st = engine(tmp_path, net)
    out = eng.fetch(PAGE)
    assert out["robots"] == "ROBOTS_UNCHECKED" and net.calls == [ROBOTS] and net.kw == [False], (out, net.calls)
    assert st.source_ids() == []


def test_a_redirect_of_robots_txt_is_judged_every_time_and_never_kept(tmp_path):
    net = Following({ROBOTS: (301, "https://news.example.com/other-robots.txt", b""), PAGE: (200, None, BODY)})
    eng, st = engine(tmp_path, net)
    for _ in range(2):
        assert eng.fetch(PAGE)["robots"] == "ROBOTS_UNCHECKED"
    assert net.calls == [ROBOTS, ROBOTS]


def test_a_fetcher_that_followed_the_robots_txt_redirect_itself_gives_no_rules(tmp_path):
    for final in ("http://news.example.com/robots.txt", "https://news.example.com/other.txt", "https://www.news.example.com/robots.txt"):
        net = Net((200, "User-agent: *\nAllow: /\n", {"url": final}))                    # no keyword for it: it follows redirects on its own
        eng, st = engine(tmp_path / str(abs(hash(final))), net)
        assert eng.fetch(PAGE)["robots"] == "ROBOTS_UNCHECKED" and net.calls == [ROBOTS], final


def test_a_guard_refusal_on_robots_is_final(tmp_path):
    net = Net(cr.FetchRefused("10.0.0.1 is private"))
    eng, st = engine(tmp_path, net)
    out = eng.fetch(PAGE)
    assert out["robots"] == "REFUSED_BY_GUARD" and net.calls == [ROBOTS]


def test_robots_is_asked_once_per_host(tmp_path):
    net = Net((404, b""))
    eng, st = engine(tmp_path, net)
    eng.fetch(PAGE)
    eng.fetch("https://news.example.com/other")
    assert net.calls.count(ROBOTS) == 1


def test_ignore_robots_skips_the_request(tmp_path):
    net = Net((503, b""))
    eng, st = engine(tmp_path, net, ignore_robots=True)
    assert "source" in eng.fetch(PAGE) and net.calls == [PAGE]


def test_cli_ignore_robots_is_an_option_of_fetch_only(tmp_path, capsys):
    run = str(tmp_path / "run")
    assert cr.main(["init", "--run", run, "--question", "q?"]) == 0
    capsys.readouterr()
    assert cr.main(["fetch", "--run", run, "--url", PAGE], http_get=Net((503, b""))) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["fetched"][0]["robots"] == "ROBOTS_UNCHECKED"
    net = Net((503, b""))
    assert cr.main(["fetch", "--run", run, "--url", PAGE, "--ignore-robots"], http_get=net) == 0
    cap = capsys.readouterr()
    assert "robots.txt is not read or obeyed" in cap.err and net.calls == [PAGE]


def test_the_mcp_server_never_ignores_robots():
    import inspect

    import smbf_mcp as M
    src = inspect.getsource(M)
    assert "ignore_robots" not in src and "ignore-robots" not in src
    assert "ignore_robots" not in inspect.signature(M.research_fetch).parameters


def test_the_shared_policy_has_the_documented_limit():
    assert smbf_robots.READ_LIMIT >= 512_000
    assert smbf_robots.judge(404, "", False, PAGE, "x")[0] == smbf_robots.ALLOWED
    assert smbf_robots.judge(503, "", False, PAGE, "x")[0] == smbf_robots.UNCHECKED
    assert smbf_robots.judge(None, None, False, PAGE, "x")[0] == smbf_robots.UNCHECKED


@pytest.mark.parametrize("final", ["https://elsewhere.example/robots.txt", "http://news.example.com/robots.txt",
                                   "https://news.example.com:8443/robots.txt", "https://news.example.com/other.txt",
                                   "https://news.example.com/robots.txt?x=1"])
@pytest.mark.parametrize("status", [400, 401, 403, 404, 410, 451])
def test_a_4xx_robots_answer_from_another_address_is_could_not_check(tmp_path, final, status):
    net = Net((status, b"nothing", {"url": final}))
    eng, st = engine(tmp_path, net)
    out = eng.fetch(PAGE)
    assert out["robots"] == "ROBOTS_UNCHECKED" and net.calls == [ROBOTS], (final, status)
