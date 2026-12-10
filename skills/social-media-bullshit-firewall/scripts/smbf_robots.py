"""smbf_robots - the one robots.txt policy for every reader that asks it (RFC 9309). No network here: the caller fetches
robots.txt through the guarded fetcher and hands the answer to ``judge``.

  * an answer in the 4xx range (401, 403, 404, 410 ...) means the site has no rules: ALLOWED;
  * a 5xx answer, an unreachable file, an off-host redirect or any other unusable answer means the rules are unknown:
    UNCHECKED, so the page is not fetched, and it is said as "could not read robots.txt, assumed disallowed", never as "the
    site disallows" and never as a missing page;
  * a file that was read is parsed as far as it goes (the read limit is at least the 500 KiB that RFC 9309 asks for); a rule
    that was cut in the middle of a line is dropped; a rule that disallows the path is DISALLOWED, otherwise ALLOWED.

The opt-out (ignore robots for one call) is a command-line option of the readers and of ``research fetch``; no MCP tool has it.
"""
from __future__ import annotations

import urllib.parse
import urllib.robotparser

ALLOWED = "ALLOWED"
DISALLOWED = "DISALLOWED"
UNCHECKED = "UNCHECKED"
READ_LIMIT = 512_000          # bytes of robots.txt that are read: RFC 9309 asks a crawler to parse at least 500 KiB

UNCHECKED_TEXT = ("could not read robots.txt of {host} ({why}), assumed disallowed; the page was not fetched. "
                  "This is not a statement by the site")
DISALLOWED_TEXT = "robots.txt of {host} disallows this path for {agent}; nothing was fetched"


def robots_url(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    return f"{p.scheme}://{p.netloc}/robots.txt"


def judge(status, text: str | None, truncated: bool, url: str, agent: str) -> tuple[str, str]:
    """Return (verdict, message). ``status`` is the HTTP status of the robots.txt answer, or None when there was no usable
    answer (a transport failure, a redirect off the host, a refusal); ``text`` is the body that was read."""
    host = urllib.parse.urlsplit(url).netloc
    if not isinstance(status, int):
        return UNCHECKED, UNCHECKED_TEXT.format(host=host, why="no usable answer")
    if 400 <= status < 500 and status != 429:
        return ALLOWED, f"robots.txt answered HTTP {status}: no rules, the page fetch decided"
    if not 200 <= status < 300:
        return UNCHECKED, UNCHECKED_TEXT.format(host=host, why=f"HTTP {status}")
    lines = (text or "").splitlines()
    if truncated and lines:
        lines = lines[:-1]                       # the last line may be cut in the middle: never read half a rule
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(lines)
    if not rp.can_fetch(agent, url):
        return DISALLOWED, DISALLOWED_TEXT.format(host=host, agent=agent)
    if truncated:
        return ALLOWED, "robots.txt is longer than the read limit: its rules were read as far as the limit, the rest was not read"
    return ALLOWED, "robots.txt allows this path"
