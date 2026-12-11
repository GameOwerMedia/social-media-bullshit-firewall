"""research fetch follows the same robots.txt policy as the readers (smbf_robots): 4xx = no rules, 5xx / unreachable /
off-host redirect = the page is not fetched and the result says it could not check, a file cut at the read limit is could-not-check,
a guard refusal is final. The opt-out is a command-line option; the MCP server never sets it. Offline: a fake fetcher."""
import json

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
