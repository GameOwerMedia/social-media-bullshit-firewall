"""Text from posts and fetched pages is data. Rendered as Markdown it must not load an image, run HTML or open a link."""
import json
import re
from pathlib import Path

import pytest

import smbf
import smbf_md
import smbf_render as R
from helpers import FakeWeb, allow_all, valid_report

INJECT = Path(__file__).parent / "fixtures" / "inject"
FIXTURES = sorted(p.name for p in INJECT.glob("*.txt"))
MarkdownIt = pytest.importorskip("markdown_it").MarkdownIt  # in requirements-dev.txt, so CI never skips it


def to_html(md: str) -> str:
    """What a Markdown preview shows: CommonMark with raw HTML switched ON, the worst case for the reader."""
    return MarkdownIt("commonmark", {"html": True}).enable("table").render(md)


PLAIN_TAGS = re.compile(r"</?(?:p|h[1-6]|ul|ol|li|strong|em|code|table|thead|tbody|tr|th|td|blockquote|hr|br)\s*/?>")


def assert_inert(md: str, html: str):
    """The rendered HTML may contain only plain structure tags with no attributes: no img, a, script, iframe, style, handler."""
    tags = re.findall(r"<[^>]+>", html)
    odd = [t for t in tags if not PLAIN_TAGS.fullmatch(t)]
    assert not odd, f"unexpected tags in the rendered report: {odd[:5]}"
    assert not any(ord(c) < 9 or 11 <= ord(c) <= 31 or ord(c) == 127 for c in md), "terminal escape sequences must not reach the report"


def test_the_three_fixtures_exist():
    assert FIXTURES == ["image_beacon.txt", "javascript_link.txt", "raw_html.txt"]


@pytest.mark.parametrize("name", FIXTURES)
def test_check_report_from_hostile_post_text_is_inert(name, tmp_path, capsys):
    """Before the fix the post text went into the claim table and heading verbatim: ![x](https://...) loaded an image."""
    code = smbf.main(["check", "--offline", "--file", str(INJECT / name), "--out", str(tmp_path)])
    assert code == 0
    md = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert_inert(md, to_html(md))
    # markdown-it already refuses javascript: targets, other renderers may not: the Markdown itself must hold no link target
    assert not re.search(r"(?<!\\)\]\((?:javascript|data):", md) and not re.search(r"(?i)^\[\w+\]:\s*(?:javascript|data):", md, re.M)
    assert "Northbridge bridge flooded" in md  # the text is still there, only inert
    if "attacker.example" in (INJECT / name).read_text(encoding="utf-8"):
        assert "attacker.example" in md and "`https://attacker.example" in md  # shown as text, URL in a code span
    assert capsys.readouterr().out.strip().startswith("# SMBF report")


def test_a_hostile_page_title_and_text_are_inert():
    page = ('<html><head><title>![t](https://attacker.example/t.png) <img src="https://attacker.example/t2.png"></title></head>'
            "<body><p>The bridge was flooded yesterday. [x](javascript:alert(1)) <script>alert(2)</script></p></body></html>")
    web = FakeWeb({"https://example.com/post": (200, {"content-type": "text/html"}, page)})
    import smbf_ingest as I
    ing = I.ingest(url="https://example.com/post", opener=web, host_check=allow_all)
    rep = smbf.build_draft(ing, url="https://example.com/post")
    md = R.render(rep)
    assert_inert(md, to_html(md))
    assert md.splitlines()[0].startswith("# SMBF report: ")


def test_hostile_values_in_every_section_are_inert():
    rep = valid_report()
    bad = "x ![i](https://attacker.example/i.png) <img src=https://attacker.example/j.png> [l](javascript:alert(1)) \x1b[2J"
    rep["subject"]["title"] = bad
    rep["subject"]["author_handle"] = bad
    rep["claims"][0]["rationale"] = bad
    rep["claims"][0]["quote"] = bad
    rep["claims"][0]["evidence"][0]["publisher"] = bad
    rep["claims"][0]["evidence"][0]["url"] = "https://example.com/a)![x](https://attacker.example/e.png)"
    rep["red_flags"] = [bad]
    rep["limitations"] = [bad]
    rep["account_signals"] = [{"kind": "BOT_LIKE", "confidence": 0.5, "evidence": [bad], "note": bad}]
    md = R.render(rep)
    assert_inert(md, to_html(md))


def test_cell_neutralises_markdown_html_links_and_controls():
    out = smbf_md.cell('![a](https://x.example/i.png) <b>bold</b> [c](javascript:alert(1)) <https://x.example/> \x1b[31mred\x1b[0m | pipe')
    assert "![" not in out.replace("!\\[", "") and "<b" not in out.replace("\\<b", "") and "\x1b" not in out
    assert "`https://x.example/i.png`" in out and "\\|" in out
    html = to_html(out)
    assert "<img" not in html and "<a " not in html and "<b>" not in html


def test_ordinary_text_stays_readable():
    assert smbf_md.cell("The NOT_A_CLAIM label, fictional_account and 3 < 5 cost $5 & more.") == \
        "The NOT_A_CLAIM label, fictional_account and 3 \\< 5 cost $5 & more."
    assert smbf_md.url("https://example.com/a|b") == "`https://example.com/a%7Cb`"


def test_sample_report_md_is_marked_as_a_hand_written_illustration():
    root = Path(__file__).resolve().parent.parent
    rep = json.loads((root / "examples" / "sample-report.json").read_text(encoding="utf-8"))
    assert "hand-written illustration" in R.render(rep).splitlines()[0]
