"""smbf_md - turn untrusted text into inert Markdown.

Everything that reaches report.md from a post, a fetched page, a linked site, OCR or a transcript is data written by a
stranger. Opened in a Markdown preview, raw text could load a remote image (an image beacon tells the poster that the
check happened and from which address), pass raw HTML, or become a clickable javascript: or data: link. `cell` and
`url` make text that cannot do any of that:

* control characters (ANSI escapes, bell, bidi overrides, zero-width marks) are removed, so printing a report to a
  terminal cannot move the cursor or rewrite earlier lines;
* the characters that start Markdown or HTML (backslash, backtick, star, square brackets, angle bracket, pipe, tilde, an
  underscore at a word edge, an ampersand that starts an entity) are backslash-escaped, so `![x](u)`, `[x](u)`,
  `<img ...>`, `<script>` and autolinks `<https://...>` come out as plain text;
* anything that looks like a link (http, https, ftp, mailto, javascript, data, vbscript, file, blob, about, tel, www.) is
  shown as text with its URL inside a code span, never as a clickable link and never as an image.

A reader still sees what the poster wrote, character for character, only without the power to act.
"""
from __future__ import annotations

import re

# C0 and C1 controls (tab and newline are handled below), soft hyphen, zero-width and bidi marks, line and paragraph
# separators, invisible operators, byte-order mark. Built from code points so the file stays readable.
_CTRL_RANGES = ((0x00, 0x08), (0x0B, 0x1F), (0x7F, 0x9F), (0xAD, 0xAD), (0x200B, 0x200F), (0x2028, 0x202E),
                (0x2060, 0x2064), (0x2066, 0x206F), (0xFEFF, 0xFEFF))
_CTRL = re.compile("[" + "".join(f"{re.escape(chr(a))}-{re.escape(chr(b))}" for a, b in _CTRL_RANGES) + "]")
# one match per character to escape; "_" inside a word and a bare "&" are left alone (they are harmless and readable)
_SPECIAL = re.compile(r"[\\`*\[\]<|~]|(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])|&(?=#?[A-Za-z0-9]+;)")
_LINKISH = re.compile(
    r"(?i)(?:\b(?:https?|ftps?|mailto|javascript|data|vbscript|file|blob|about|tel|sms):|\bwww\.)[^\s<>\"'`\[\]()|\\]*")
_CODE_UNSAFE = {"`": "%60", "|": "%7C", "<": "%3C", ">": "%3E", "\\": "%5C"}


def _plain(text) -> str:
    text = _CTRL.sub("", str(text if text is not None else ""))
    return text.replace("\r", "").replace("\n", " ").replace("\t", " ")


def _escape(s: str) -> str:
    return _SPECIAL.sub(lambda m: "\\" + m.group(0), s)


def url(x) -> str:
    """A URL (or anything link-like) shown as text: a code span, which no Markdown renderer turns into a link or an image."""
    s = _plain(x).strip()
    s = "".join(_CODE_UNSAFE.get(ch, ch) for ch in s)
    return f"`{s}`" if s else ""


def cell(x, limit: int | None = None) -> str:
    """Inert text for a table cell, a list item or a heading. `limit` cuts the raw text first (never inside an escape)."""
    s = _plain(x)
    if limit is not None and len(s) > limit:
        s = s[:limit]
    out, pos = [], 0
    for m in _LINKISH.finditer(s):
        out.append(_escape(s[pos:m.start()]))
        out.append(url(m.group(0)))
        pos = m.end()
    out.append(_escape(s[pos:]))
    return "".join(out)  # always used after a prefix ("| ", "- ", "### "), never at the start of a line
