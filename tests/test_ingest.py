import time

import pytest

import smbf_ingest as I
from helpers import FakeWeb, allow_all

POST = "https://x.com/acct_one/status/1"


def _page(fx, name):
    return (fx / name).read_text(encoding="utf-8")


def test_ok_page_is_data_with_injection_hints(fx):
    web = FakeWeb({POST: (200, {"Content-Type": "text/html; charset=utf-8"}, _page(fx, "page_ok.html"))})
    r = I.ingest(url=POST, opener=web, host_check=allow_all)
    assert r["status"] == "OK" and r["untrusted"] is True
    assert "Northbridge bridge is flooded" in r["text"]
    assert "never read" not in r["text"]
    assert r["injection_hints"]
    assert r["stealth"] is False
    assert web.calls == [("GET", POST)]


def test_login_wall_is_blocked_by_site(fx):
    web = FakeWeb({POST: (200, {"content-type": "text/html"}, _page(fx, "page_login.html"))})
    r = I.ingest(url=POST, opener=web, host_check=allow_all)
    assert r["status"] == "BLOCKED_BY_SITE"
    assert "--caption" in r["note"] and "--stealth" in r["note"]


@pytest.mark.parametrize("status", [401, 403, 429, 451])
def test_block_statuses(status):
    web = FakeWeb({POST: (status, {"content-type": "text/html"}, "<html>denied</html>")})
    assert I.ingest(url=POST, opener=web, host_check=allow_all)["status"] == "BLOCKED_BY_SITE"


def test_blocked_falls_back_to_pasted_caption(fx):
    web = FakeWeb({POST: (403, {"content-type": "text/html"}, "<html>no</html>")})
    r = I.ingest(url=POST, caption="Pasted post text about the bridge.", opener=web, host_check=allow_all)
    assert r["status"] == "OK" and r["source"] == "pasted caption"
    assert any("BLOCKED_BY_SITE" in n for n in r["notes"])


def test_plain_fetch_says_stealth_off_and_names_the_backend(fx):
    web = FakeWeb({POST: (200, {"content-type": "text/html"}, _page(fx, "page_ok.html"))})
    r = I.ingest(url=POST, opener=web, host_check=allow_all)
    info = I.fetch_info(r)
    assert info["stealth"] is False and info["backend"].startswith("http (urllib") and info["source"] == "fetched"


def test_pasted_text_has_no_fetch_backend():
    info = I.fetch_info(I.ingest(url=POST, text="Pasted.", offline=True))
    assert info["stealth"] is False and info["backend"].startswith("none")


def test_redirects_are_followed_by_hand_and_recorded(fx):
    web = FakeWeb({
        "https://bit.ly/x1": (301, {"Location": "https://example.com/flood"}, ""),
        "https://example.com/flood": (200, {"content-type": "text/plain"}, "Plain text page about the flood."),
    })
    r = I.fetch_page("https://bit.ly/x1", opener=web, host_check=allow_all)
    assert r["status"] == "OK"
    assert [h["status"] for h in r["redirects"]] == [301, 200]
    assert r["final_url"] == "https://example.com/flood"


def test_redirect_loop_stops():
    web = FakeWeb({"https://a.example.com/": (302, {"Location": "https://a.example.com/"}, "")})
    assert I.fetch_page("https://a.example.com/", opener=web, host_check=allow_all)["status"] == "ERROR"


def test_private_hosts_are_refused():
    assert I.host_is_public("127.0.0.1")[0] is False
    assert I.host_is_public("10.0.0.5")[0] is False
    assert I.host_is_public("localhost")[0] is False
    assert I.host_is_public("printer.local")[0] is False
    assert I.host_is_public("8.8.8.8")[0] is True
    fake = lambda host, port: [(2, 1, 6, "", ("192.168.1.20", 0))]
    assert I.host_is_public("intranet.example.com", resolver=fake)[0] is False
    r = I.fetch_page("http://127.0.0.1/admin", opener=FakeWeb({}))
    assert r["status"] == "REFUSED"


def test_https_to_http_redirect_downgrade_is_refused():
    web = FakeWeb({"https://example.com/go": (302, {"Location": "http://example.com/go"}, ""),
                   "http://example.com/go": (200, {"content-type": "text/plain"}, "forged page")})
    r = I.fetch_page("https://example.com/go", opener=web, host_check=allow_all)
    assert r["status"] == "REFUSED"
    assert web.calls == [("GET", "https://example.com/go")]


def test_redirect_to_private_host_is_refused():
    web = FakeWeb({"https://example.com/go": (302, {"Location": "http://169.254.169.254/latest"}, "")})

    def check(host):
        return I.host_is_public(host, resolver=lambda h, p: [(2, 1, 6, "", ("93.184.216.34", 0))])
    r = I.fetch_page("https://example.com/go", opener=web, host_check=check)
    assert r["status"] == "REFUSED"


def test_non_http_is_refused():
    assert I.fetch_page("file:///etc/passwd", opener=FakeWeb({}), host_check=allow_all)["status"] == "ERROR"


def test_offline_uses_pasted_text_only():
    r = I.ingest(url=POST, text="Pasted.", offline=True)
    assert r["status"] == "OK" and r["source"] == "pasted"
    assert I.ingest(url=POST, offline=True)["status"] == "OFFLINE_NO_TEXT"
    assert I.ingest()["status"] == "NO_INPUT"


# --- hostile pages: linear time, a size cap, no hidden text -------------------

_N = 256 * 1024
HOSTILE = {
    "open-script-tags": "<script " * (_N // 8),
    "open-style-tags": "<style x" * (_N // 8),
    "open-meta-tags": "<meta " * (_N // 6),
    "open-title-tags": "<title>" * (_N // 7),
    "open-comments": "<!--" * (_N // 4),
    "bare-angle-brackets": "<" * _N,
    "unclosed-anchors": "<a " * (_N // 3),
    "deep-nesting": "<div>" * (_N // 5),
    "line-breaks": "x<br>y</p>" * (_N // 10),
    "closed-scripts": "<script>a</script>" * (_N // 18),
}


@pytest.mark.parametrize("name", sorted(HOSTILE))
def test_a_256_kb_hostile_page_is_parsed_in_well_under_a_second(name):
    """Before the fix the regexes were quadratic: 128 KB of '<script ' took 14 s and 256 KB of '<meta ' took 25 s."""
    doc = HOSTILE[name]
    t = time.perf_counter()
    web = FakeWeb({POST: (200, {"content-type": "text/html"}, doc)})
    r = I.fetch_page(POST, opener=web, host_check=allow_all)
    elapsed = time.perf_counter() - t
    assert r["status"] in ("OK", "ERROR") and elapsed < 1.0, f"{name}: {elapsed:.2f}s"


def test_a_page_over_the_size_cap_is_cut_and_the_report_says_so():
    big = "<p>" + ("word " * 600_000) + "</p>"
    web = FakeWeb({POST: (200, {"content-type": "text/html"}, big)})
    r = I.fetch_page(POST, opener=web, host_check=allow_all)
    assert r["status"] == "OK" and any("only the first" in n for n in r["notes"])
    assert len(r["text"]) <= 200_000


def test_html_to_text_keeps_the_parts_that_matter_and_drops_scripts():
    doc = ("<html><head><title> Flood news </title><meta property='og:description' content='Bridge &amp; road closed'>"
           "<style>p{x:y}</style></head><body><script>var secret = 1;</script><!-- hidden comment -->"
           "<p>First line.</p><p>Second <b>line</b>.<br>Third.</p><svg><text>icon</text></svg></body></html>")
    page = I.html_to_text(doc)
    assert page["title"] == "Flood news" and page["description"] == "Bridge & road closed"
    assert page["text"].splitlines() == ["First line.", "Second line .", "Third."]
    assert "secret" not in page["text"] and "hidden" not in page["text"] and "icon" not in page["text"]


def test_an_unclosed_script_hides_the_rest_like_a_browser_does():
    page = I.html_to_text("<p>Visible.</p><script>alert(1); more text that a browser would run, not show")
    assert page["text"] == "Visible."
