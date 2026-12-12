# Changelog

## 0.3.0 (2026-12-11, not tagged)

This release is the work first written down as 0.2.0 (media path, stealth, video teardown, influencer rating, double check, install) and as
0.3.0 (research engine, answer gate, account check, readers), now one release, plus the optional modules. Every entry of both is kept below.

Added

- Optional modules (`smbf_modules.py`: the registry `MODULES` and `run_module`), ten in all: **money** (income, return and "I turned $X
  into $Y" claims, a results screenshot read with the optional OCR and exiftool, a history of monthly results), **trend** (is a topic
  pushed: young accounts, synchronised posts, text clones, one link, name clusters, publication hours, labelled paid promotion),
  **career** (viral career posts, ghost and fake job offers, recruiter approaches; LinkedIn is BLOCKED_BY_SITE and never fetched),
  **ads** and **reviews** (thin on purpose: hidden sponsorship, fake urgency, template wording; the full engine is the sister tool SPBF),
  **call_spbf** (the dormant link to SPBF), **catfish** (romance-scam shapes in a bio and a chat the user supplied, redacted by default,
  no search by name, phone, e-mail or face), **youtube** (clickbait patterns, a title promise the transcript does not deliver, a
  sponsor read with no disclosure, FACT claim drafts with timestamps), **guru** (courses and coaches: income claims, results
  screenshots, recycled course content, testimonials, evergreen timers and fake scarcity, the business model, a local block list of
  funnel domains) and **deepfake** (a skeleton: SKIPPED with "not implemented in 0.3.0", plus the provenance the media step already
  read). Every module returns the family module format (status OK, SKIPPED, BLOCKED_BY_SITE, NO_INPUT or FAILED; signals with an id, a
  kind and a confidence; manual leads; limits; data), reads only what it is given, never logs in and never sends anything. docs/modules.md.
- Shared modules: guru (ported read only from the Guru Bullshit Firewall, commit 7f27e308), trend and the deepfake skeleton come from
  the family's shared source and are copied with the prefix `smbf_`; their rule packs are in `scripts/rules/`. `docs/shared-rules.md`
  lists the version and the sha256 of every pack and shared file, and `tests/test_shared_modules.py` fails when a copy no longer
  matches. `pip install .` installs the rule packs under `share/smbf/rules`; the installers copy `scripts/rules/` and check that it arrived.
- Command line: `smbf.py modules` (list), one subcommand per module (`money`, `trend`, `career`, `ads`, `reviews`, `call-spbf`, `catfish`,
  `youtube`, `guru`, `deepfake`; exit 0 for OK, 2 for NO_INPUT, 3 for SKIPPED, BLOCKED_BY_SITE or FAILED), `check --module NAMES`,
  `check --modules auto` (a deterministic choice by what the text contains, with the reason stored in each module result; catfish and
  call_spbf are never added automatically) and `--module-input NAME=FILE`. `doctor` lists the optional tool of every module (a missing
  tool is a note, never a failure). `smbf.py guru --blocklist-format domains|ublock|txt` prints a local block list for the user's own screen.
- Report: the optional key `modules` (schema: `MODULE_NAMES`, `MODULE_KINDS`, validation of every module result), a section "Modules"
  in English and Polish (only when modules exist), and the BULLSHIT LEVEL part `modules` of weight 150 (the strongest module signal
  that no other part counts). AI signals of a module go through the AI text and AI media parts (cap 50 each), the trend module and the
  coordination kinds go into coordination, catfish BOT_LIKE goes into account signals, a signal is counted once by its id. A report
  without `modules` scores exactly as before, and the worked example (861 / 999) is unchanged.
- Family block `bf.verdict/1` (`smbf_schema.family_block`, `smbf.py family <report.json>`, the key `family` of every `report.json` that
  `check` writes): firewall `smbf`, version 0.3.0, level, parts, one finding per judged FACT claim, the signals (module signals as
  `module:KIND`) and the limits; handles, e-mail addresses and IP addresses are scrubbed.
- MCP: `analyze_module(module, input)`, offline, over text the agent passes in; a local file path is refused, nothing is fetched and the
  dormant call_spbf is not exposed.
- The dormant SPBF call: with nothing configured there is no subprocess and no network. When `SMBF_SPBF` (or `spbf` in
  `$SMBF_HOME/integrations.json`) names SPBF, one allowed command runs without a shell, in a minimal environment, with a timeout and a
  cap on the output, and only a whitelist (a level 0 to 999, a label from a fixed list, part keys and points) is taken from its answer.
- BURST is now emitted by the pipeline: at least four near-identical posts from at least two accounts inside thirty minutes, next to
  COORDINATED_TEXT, with a confidence of at most 0.8.
- `examples/modules/`: one fictional input per module, run by the tests and by CI as a smoke check.
- Deep-research engine (`smbf.py research ...`): a run is a folder under `$SMBF_HOME/research`. The host agent plans and searches
  with its own tool; the engine registers the result lists, fetches public pages through the one guarded fetcher, stores each
  with its hash and date, counts syndicated copies as one origin, withholds text that tries to instruct a model, checks every
  quoted passage verbatim against the stored page, reports per sub-question what is missing and says when to stop. A
  self-hosted SearXNG can answer queries (`SMBF_SEARXNG_URL`); a search page is never scraped.
- Answer gate (`smbf.py gate`, `smbf_gate.py`, `smbf_answer.py`): every factual sentence of the rationale of a researched FACT
  claim must cite stored evidence and carry its numbers, dates, names and negations; failing sentences are marked UNSUPPORTED in
  place (removed with `--strict`); a verdict is never changed by the gate. The report gets an `answer_gate` block and an "Answer
  gate" section. Entailment is checked only when judges answered: two families make a cross-examination, one judge or one
  family counts as one, none says "entailment not checked". Measured catch rate in the README, with its upper-bound caveat.
- One-name account check (`smbf.py handle check|sites|doctor`, `smbf_namecheck.py`): one exact name on up to eight named public
  sites, opt-in and purpose required, no batch, no schedule, no CI, one request per site, stops at the first block; 17 sites
  checkable and 14 listed as not checkable without a login, all observed on 2026-12-10. No MCP tool for it, on purpose.
- Public readers (`smbf.py read ...`, `smbf_reach.py`): web, feed, GitHub, YouTube (with yt-dlp), Wikipedia, Wikidata, Internet
  Archive (unverified live), Mastodon, ActivityPub, Bluesky, Hacker News, DOI, in delimited untrusted blocks with one envelope.
  The third-party reader proxy is opt-in per call and command line only.
- MCP: `research_start`, `research_plan`, `research_results`, `research_fetch`, `research_read`, `research_evidence`,
  `research_gaps`, `research_next_round`, `gate`, `gate_judge_pack`, `read_public`. Runs are named, never addressed by a path; no
  tool takes a path, a proxy flag or a tool location.
- SKILL.md workflow for the research loop, the readers, the name check and the gate; README example in
  `docs/examples/research-demo` that a test runs as written; "What leaves the machine" per command in SECURITY.md.
- CI runs the research set (145 unittest-style tests) and the reach set (pytest) as their own steps, then everything else.
- Media path (`smbf.py media`, `check --media/--clip/--frames/--ocr/--speech`): exiftool, c2patool, yt-dlp, ffmpeg, rapidocr,
  faster-whisper, all optional, all subprocesses.
- Real, opt-in stealth fetch (`--stealth`, `SMBF_STEALTH=1`): headless Chromium with a realistic fingerprint, a Chrome-TLS
  impersonating second tier, a route guard, no cookies, no CAPTCHA solving; reports say "stealth: on" and the backend.
- BULLSHIT LEVEL: AI text and AI media are separate named parts, up to 50 points each, strong signals only (combined
  confidence >= 0.60). Signals carry a `modality`.
- WHOIS port-43 fallback when RDAP has no answer. MCP server supports mcp 2.x (`MCPServer`) and has an `analyze_media` tool.
- Video teardown: rea-video (JuneYaooo, Apache-2.0, commit 70a0d5e) vendored in `vendor/rea-video` with its LICENSE, NOTICE and a
  list of our changes; offline by default, no ChatCut, no installer, no remake or capsule commands; online options behind
  `--teardown-allow-online` and the user's yes. `smbf.py teardown`, `rea`, `check --teardown`, MCP `teardown_video`, report
  section "Video teardown (rea-video)", docs/video-teardown.md, requirements-teardown.txt.
- Influencer rating (`smbf_rating.py`, schema `smbf.rating/1`): INFLUENCER RATING 0-100 (risk) of a public account, its own scale,
  never part of the BULLSHIT LEVEL; no data is UNKNOWN, never zero; interpretive parts count only after two judges of different
  model families (VERIFIED, else SINGLE_FAMILY, UNVERIFIED or SPLIT). Online only through official public APIs (Bluesky AppView,
  Mastodon, YouTube Data API with the user's own key). `smbf.py rating`, `check --rating`, MCP `influencer_rating`,
  docs/influencer-rating.md.
- Double check for every agent: `smbf_crossexam` calls two judges from two different model families (anthropic, openai, google,
  xai, aimlapi, local) or takes the host agent's own answer; SINGLE_FAMILY and UNVERIFIED are stated, never hidden. MCP tools
  `judge_pack` and `cross_exam`.
- Install in one command: `install.sh`, `install.ps1`, `uvx` from the git URL, Claude Code plugin and marketplace,
  `gemini-extension.json`, `GEMINI.md`, `.claude/CLAUDE.md`, Cursor and Windsurf rules, Copilot instructions, MCP snippets
  (docs/install.md), `smbf.py mcp --list`, a real stdio MCP smoke test. Optional tools are found through environment variables,
  `SMBF_TOOLS_DIR` or PATH; no machine-specific default path remains.
- License: Apache License 2.0 (LICENSE, a short NOTICE, TRADEMARKS.md). Public README with trailer and a media note.
- `smbf.py doctor --require NAMES` exits 1 when a named tool is missing. Plugin icon, issue and pull-request templates,
  Dependabot for GitHub Actions and pip, `.gitattributes` and a longer `.gitignore`.

Changed

- The scale text: the whole family uses 0 to 999, and the leftover mention of another scale in `docs/verdict-scale.md` and `NOTICE.md` is
  corrected.
- `docs/verdict-scale.md`, `docs/ethics-and-limits.md`, `docs/install.md`, README, AGENTS.md, GEMINI.md, the editor rules and SKILL.md describe
  the modules (SKILL.md triggers now include "guru", "is this course legit" and "czy ten kurs to scam"; the description stays under
  1,024 characters); `docs/ROADMAP.md` lists what is later.
- `tests/test_mcp.py` and `tests/test_mcp_stdio.py`: the expected set of MCP tools now includes `analyze_module` (the only edit of an
  existing test besides the one named in the report).
- The answer gate says what it did not check. A sentence with no citation, number, date, name or tag keeps the label NON-FACTUAL, but its
  result now has `checked: false` and the flag "not checked: no citation, number, date, name or tag"; the header and the JSON summary count
  such sentences (`unchecked_untagged`), the text header prints "Not checked (no citation or tag): N." (with a hint to use
  `--strict-untagged` when N is above zero), a gated report adds the counts of its claims, and `render` shows the line in English and Polish.
  Questions, tagged sentences, abstention lines and short lines are `checked: false` but are not counted. `--strict-untagged` is now on the
  command line (`smbf.py gate`) with a help text, and the MCP tool `gate` takes it as a boolean `strict_untagged` (default false); with it
  every untagged declarative sentence without a citation is UNSUPPORTED at G2. The skill's own workflow (SKILL.md) runs the gate with it and
  tags opinion and summary sentences; the README and the limits document state that without it such a sentence is not checked.
- One fetcher, one address guard: `check`, the research engine, the readers, the name check and the rating's public APIs all
  go through `smbf_netfetch.py` on `smbf_net.py` (ports 80 and 443 only, no URL credentials, GET and HEAD, an overall deadline,
  every redirect hop checked). The core modules' own second guard was removed. Plain http clips, odd ports and environment
  proxies stay refused or ignored.

Security (from the independent audit of 2026-12-10)

- Report text is inert: everything that comes from a post, a page, OCR or a transcript is escaped before it reaches `report.md`
  (no remote image, no raw HTML, no clickable or javascript: link, no terminal control characters). New `smbf_md.py`.
- The page-text parser is linear: the two quadratic regular expressions are gone, input is capped at 2 MB for parsing with a
  clear note, and a hostile 256 KB page is parsed in milliseconds instead of many seconds.
- One network guard (`smbf_net.py`): a host is resolved once, every answer is checked, and the connection goes to a checked
  address (DNS rebinding closed for the page fetch and the WHOIS socket). Carrier-grade NAT (100.64.0.0/10), IPv4-mapped,
  IPv4-compatible and NAT64 IPv6 forms, 6to4, Teredo and other reserved ranges are refused. Environment proxies are ignored.
- `--clip` runs yt-dlp through a local guard proxy (`smbf_clipguard.py`) that applies the same rule to every hop, redirects
  included. Plain `http://` clips and unusual ports are refused (reported as `REFUSED`).
- The stealth guard fails closed on any error, and a page that was not put offline after a failed guard setup is discarded.
- A timeout now ends the whole process group on Linux and macOS (each tool starts in its own session), as it already did on
  Windows. Child programs and the stealth worker get a whitelisted environment: no API keys, no proxies.
- MCP `check_post` no longer takes a stealth argument; stealth over MCP needs `SMBF_STEALTH=1` in the server's environment.
  AGENTS.md, README, SECURITY.md and the code agree.
- RapidOCR no longer downloads a model unless `SMBF_OCR_ALLOW_DOWNLOAD=1`.
- The installers validate `--dir` before replacing anything (they used to delete whatever it pointed at), accept `--ref`, and
  no longer claim they never touch agent config.
- SECURITY.md lists every environment variable the code reads and why.

Fixed

- BURST and the repost and coordination signals (REPOST, COPYPASTA, COORDINATED_TEXT, COORDINATED_LINK, CROSS_POST) count accounts by their canonical handle (surrounding
  whitespace stripped, one leading `@` dropped, case folded), so one account written as `alice`, `Alice ` and `@ALICE` is one account and cannot make a burst or a coordination lead.
- The ads module: a negated disclosure ("not #ad", "no #ad", "not gifted", "isn't sponsored by", "not a paid partnership") is no longer read as a disclosure, so the hidden
  sponsorship rule still applies to such a post.
- The guru `domains` block list (shared source, change 2) holds only valid public domain names: no IP literals, empty labels, underscores or single-label hosts; non-ASCII names are written in IDNA.
- The help of `research evidence --items` (and of `research plan --plan`, `research results --results`, `gate --verdicts`, `--judge-a`, `--judge-b`
  and the other options that read a JSON file) says it takes a path to a JSON file; passing the JSON inline gave "cannot read".
- A fetch of a URL with non-ASCII characters in the path or query no longer crashes (percent-encoded before the request).
- The sentence count of a gated report no longer includes the headings the report glue adds around each rationale.
- Answer gate, sentences that used to pass: a claim in a heading or after an unclosed code fence; a short sentence with a number
  or a name and no citation; a claim inside "not found in the fetched sources" wording; a claim in image alt text; a name that is
  only the start of a longer word (`Mark` for `market`); a negation that sits on another word, a comma between `not` and its verb,
  and the `no.` numbering rule hiding a real `No`; a bare year accepted as a quantity because the passage mentions that year;
  `1.234` read as both 1.234 and 1234; a figure that cannot be parsed being dropped; `300 K` read as 300000; per mille read as
  percent; a date written `05/06/2024` accepted for either order (English is now month first, Polish day first); `two hundred`
  not matching `200`; a temperature compared with the wrong tolerance. The section headings of the report glue no longer
  carry numbers or names, so the gate can check headings.
- Evidence and store: a quoted passage must start and end on word boundaries of the stored text; a source folder that was not
  completed is ignored; concurrent writers to one run no longer lose an item or reuse an id; two unrelated pages of one
  publisher are no longer one source, two IP-address hosts are not one publisher, a page that names a primary page as its
  canonical address is not itself primary, and freshness is judged from the published date, not from a cache header.
- Research engine: text after a very deep nesting of tags is no longer stored as article text; the escaping of the data-block
  markers survives the removal of format characters; a flagged result title is withheld and a page title is shown only inside a
  data block; an ordinary sentence with "you should" no longer flags a paragraph; the judge pack shows passages only inside data
  blocks.
- The search instance (`SMBF_SEARXNG_URL`) goes through the one guarded fetcher, redirects included. An instance on localhost
  needs `SMBF_SEARXNG_ALLOW_LOCALHOST=1`; one on a home network (a private address) is not supported.
- Account check (`handle`): a block, challenge or access-denied phrase is looked for in the raw page before a positive marker or an
  absence signal is applied (the name is no longer cut out of the page first, and the weak phrases apply at any size), so a block
  page is never EXISTS or NOT_FOUND; a response that was cut never proves absence (UNKNOWN, BODY_TRUNCATED); the names `.` and
  `..` are refused before any request; the dailymotion rule compares the username instead of accepting any non-empty id.
- Readers (`read`): a 404 or 410 that is a challenge or login page is reported as such, not as NOT_FOUND; an API reader refuses an
  answer that came from another host and a response without a final address; a Bluesky 400 is NOT_FOUND only for its own
  "not found" message and a Mastodon 404 only for its own JSON "Record not found" (any other 404, 410 or 400 is UPSTREAM_BROKEN);
  a Wayback availability 404 is not "no capture" and a capture must come from web.archive.org; a long page reached through a
  redirect to the home page is no longer a successful read; a DOI with a `.` or `..` segment is refused.
- One fetcher: a redirect from https to http is refused (the post reader of `check` refuses it too).
- yt-dlp: a file that is a symlink into the current folder is never run; `--proxy ""` is always passed; the caption track is
  fetched through the guarded fetcher instead of letting yt-dlp open its own connection; "429" counts as a rate limit only as
  "HTTP Error 429" or "too many requests", not as part of a video id.
- robots.txt, one policy (RFC 9309, `smbf_robots.py`) for `read web`, `read feed` and `research fetch`: a 4xx answer is "no rules";
  a 5xx answer, an unreachable file or a redirect of robots.txt itself means the page is not fetched and the result is the new status
  `ROBOTS_UNCHECKED` ("could not read robots.txt, assumed disallowed"), never "the site disallows" and never NOT_FOUND; a file
  longer than 512,000 bytes is cut and read as "could not check". `read --ignore-robots` and `research fetch
  --ignore-robots` skip the check for one call; they exist on the command line only, not over MCP. The post reader of `check`
  opens the one pasted address like a browser and does not read robots.txt, by decision.
- `handle check` refuses a repeated `--name` (BAD_NAME) and a repeated `--purpose` (PURPOSE_REFUSED) with exit 2 before any request instead of checking the last one.
- `research fetch --query ... --kind primary` now stores the kind on every page fetched from the query results; before, only
  `--url` fetches kept it, so `research gaps` could not count those pages as primary.
- `research_fetch` over MCP stores the `kind` it was given on pages fetched from a query id, as the command line does.
- robots.txt is judged for every URL, not once per host: a path the file disallows is no longer fetched because another path of the
  same host was allowed. `research fetch` follows redirects hop by hop itself (the default fetcher is asked not to follow): before
  each hop the target gets the address checks and the robots.txt gate (a new host is asked for its own robots.txt), and a target
  that is disallowed or whose robots.txt cannot be read is never requested. The hop limit of 5 and the refusal of an https to http
  hop stay. A custom fetcher that follows redirects itself is checked after the fact and the page is discarded.
- robots.txt requests are counted and capped: they count on their own counter, with the fetch budget as its ceiling, and every
  further redirect hop counts as a fetch. One `research_fetch` call tries at most as many addresses as the run has fetches left, so a
  long list of disallowed or non-public addresses cannot keep making requests.
- `read web` and `read feed` check every redirect hop against the robots.txt of the hop's own scheme and host before they request it
  (http and https are different origins; a path change on the same host is judged by the same file), and a hop that is disallowed
  or whose robots.txt cannot be read is never requested. A fetcher that follows redirects itself is checked after the fact on the
  final address and the body is dropped.
- A block page is recognised by its own content, not by a redirect: a sign-in wall is a password field together with a sign-in
  sentence, a bot check is a strong bot-check sentence at the start of the visible text or a page whose title is the check ("Just a
  moment...", "Access Denied - Example"), and a word in a script name or an article whose title merely contains "Access Denied" is
  not one. A redirect to a sign-in looking address with nothing like that on the page is read, with a note saying so. The account
  check also treats `wp-login.php` and an encoded login path (`login%2Ephp`) as a login page. A rule file whose positive marker
  only tests that a JSON field exists (without comparing it with the queried name) is refused when the rules are loaded, unless
  the field sits in a group with one that is compared.
- A fetch has one overall deadline: the connect gets no more than the time left, the socket timeout is cut to the time left before
  the answer and before every read, a server that sends one byte at a time is cut off at the deadline, and a name lookup that does
  not answer ends at the deadline. At most eight lookups wait at once; one more is refused as a timeout. The robots.txt reads and the
  redirect hops of one page share that page's deadline.
- A URL is handed to the archive service or the reader proxy only after the fetcher's own guard has resolved its name once and found
  every address public; a name that points at a private address is REFUSED_BY_GUARD, a malformed URL or another scheme stays BAD_INPUT.
- yt-dlp is ended when its output passes the cap while it runs (stdout 6,000,000 bytes, stderr 1,000,000), so a runaway child cannot
  fill the disk; the runner lives in `smbf_proc.py`.
- A query slot is taken in the same locked step that checks the query budget and the text is marked as running there, so two
  processes cannot both take the last slot and the same text asked twice at once is run and recorded once (the second call is told
  to ask again when the first has finished). A failed search keeps its slot.
- A quoted passage cannot end before an apostrophe or a hyphen that joins two letters (`the observers don` in `don't dispute`), and
  every look-alike of an apostrophe or hyphen (left quote, backtick, fullwidth hyphen, non-breaking hyphen) joins letters on both
  sides; the en dash and the em dash stay word separators.
- The injection scan keeps its own limit of 200 listed passages per rule and per reading; past it, the rest of the text is flagged,
  so a hidden instruction placed after a flood of plain ones cannot be cited.
- A file given on the command line that is replaced between the check and the open (a link put in its place) is refused.
- Answer gate: a sentence with a number written as a fraction or another number character (a half sign, a superscript) is factual like
  any number, and with `--strict-untagged` a short declarative sentence ("Inflation fell.") is UNSUPPORTED like a longer one; questions,
  tagged sentences and abstention lines keep their treatment.
- The answer gate counts independence over origins the same way as the coverage report (a cluster or a publisher chains), so a
  publisher and a copy of its story on another site are one source and a sentence that cites only them is SINGLE-SOURCE.
- Reading `run.json` and the other run files waits a moment (as the write side does) when another process is replacing the file on
  Windows, then gives a clean error instead of a PermissionError.
- `run.json` is only changed under the run lock from a fresh read, so a second process can no longer roll back the id counters, clear
  a recorded stop or drop a budget count. A run folder is created with a mkdir that fails when the folder exists and a `run.json`
  that is created exclusively, so two creators of one name cannot both succeed or replace a run that already has evidence.
- A query's results file is written before the query is recorded; a record whose results file is missing is filled in again by the
  next identical query instead of raising.
- The injection scan also reads the text the way the quote check does (NFKC, zero-width characters removed), so an instruction
  written with a zero-width character or fullwidth letters is flagged, withheld and cannot be cited.
- The independence of the sources behind a sub-question is counted over origins (a cluster or a publisher chains), so a copy on
  another site of a page of a publisher does not make that publisher's other page a second origin. Two pages that declare the same
  `rel=canonical` address are one source.
- A quoted passage no longer matches across a superscript, subscript, circled or fraction number turned into a plain digit, and it
  cannot start or end inside a word across an apostrophe or a hyphen (`t panic` in `don't panic`, `infra-` in `infra-structure`).
- `research plan`, `evidence` and `add-text` read only a regular file (no folder, device, pipe or link) and no more than the cap, so a
  pipe cannot block the command and a huge file is not loaded whole.
- The two MCP tools that take a local file path, `analyze_media` and `teardown_video` (and its `compare_with`), validate it first:
  one regular, readable file under a size cap, no symbolic link or junction, a plain error instead of a traceback; SECURITY.md
  says exactly which tools take a path.
- `smbf.py research report-skeleton --run RUN` prints a report skeleton from a run (claims with the stored evidence filled in,
  judgements empty), and SKILL.md gives the exact verdict words, the evidence shape with a filled example, the confidence rule,
  the rule that the agent splits compound claims before research, and the rule to quote a span that names the thing the sentence
  names (README lists it under what the gate does not see).
- The fetcher sends its own User-Agent when a caller passes none; a refusal or failure raised while a response is read keeps its
  type and message. A replace that fails with a Windows sharing violation is retried for about three seconds, not 0.1 s, so a
  concurrent writer under load no longer loses the write.
- `read --allow-third-party jina web URL --via jina` is the documented form; the flag is also accepted after the address.
  The README research example now runs from a scratch folder as printed.
- The unguarded fetch of the user's own search instance refuses every target that is not localhost or a loopback address by itself,
  connects to the checked address, and drops Cookie, Authorization and Proxy-Authorization like the guarded fetcher.
- The fetcher checks its overall deadline before every redirect hop and every address, gives a connection only the time that is
  left, and tries at most three addresses of one host.
- Account check (`handle`): a request is sent only inside a checked run (`check_username`, or the rule self-test), so calling
  `check_site` in a loop can no longer skip the opt-in, the purpose, the single name or the 60 second gate; the pause gate is read
  and written under one lock, so two overlapping checks cannot both pass.
- Account check rules: GitLab absence is exactly an empty list (not `{}` or `null`), Codeberg absence is the JSON message of a 404
  (not any 404 with those words), the English Wikipedia rule needs the returned user name to equal the name asked for, and a
  redirect to `login.php` (or another login page with a file extension) is a login wall.
- Readers: a source URL taken from a feed, a feed link or an API answer is one safe token in the delimiter header and in records, so
  it cannot close the block it labels; record fields that should be numbers or flags are dropped when they hold text, and other
  text in records is cleaned of control characters and capped.
- Readers: a page that redirects to another host is used only after that host's robots.txt allows it (`ROBOTS_UNCHECKED` or
  `DISALLOWED_BY_ROBOTS` otherwise); the archive lookup and the reader proxy refuse an address the fetcher would refuse instead of
  passing it on; a caption file that is blocked, rate-limited or timed out keeps that status instead of reporting OK.
- Readers: a long page whose title is a bot check is `PLATFORM_BLOCKED`, a redirect to `login.php` is `LOGIN_REQUIRED`, a rate-limit
  reset header that is not a date no longer ends the call with an internal error, and the yt-dlp output is read back with a size
  limit from a file in the private folder, not held whole in memory (more than the limit is `UPSTREAM_BROKEN`).
- A name that cannot be judged is never handed to the archive service or the reader proxy: a lookup that timed out, was refused because
  too many were waiting, failed for any reason other than "this name does not exist", returned no address, or a host name that cannot be
  encoded is refused (REFUSED_BY_GUARD, or BAD_INPUT for the unusable name). Only a name that definitely does not exist may still go to the
  archive (a dead site is what an archive is for); it is never fetched directly. A redirect to another scheme or to an address with
  credentials is BAD_INPUT, a downgrade from https to http stays a refusal.
- A body that ends because the deadline shut the connection is a timeout, not a short but finished body, so a robots.txt that was
  cut by the deadline can no longer be read as "allow everything".
- A robots.txt cut at the read limit is read as "could not check" (`ROBOTS_UNCHECKED`) instead of guessing the rules of the part that
  was not read. A robots.txt read that ran out of the page's deadline is not kept for the origin, so the next page asks again.
- A running mark of a query is removed only by the call that set it, so a call that ran too long cannot clear the mark of the one that
  took the text over. `research fetch` exits with 2 when every address was bad input.
- Account check: a field compared with the queried name (`equals_name`) is compared before any other test, and a positive marker (a field
  or a text) that never looks for the queried name is refused when the rules are loaded, also inside `any_of` and `all_of` groups, unless
  another member of the same `all_of` group compares it. A sign-in message anywhere in a JSON answer (any key, nested lists included) is
  LOGIN_REQUIRED, never EXISTS or NOT_FOUND. The Telegram rule now also requires the queried name in the page.
- Readers: text inside `noscript` counts as visible text for a bot check, the first title of a page is its title (an `svg` title does not
  join it), a 404 or 410 stays a missing page unless it says a plain bot-check sentence, a script file name never makes a bot check, the
  third-party reader proxy gets a deadline of its own after a direct fetch that used up its own, and a redirect to an address that is not
  an http or https address is BAD_INPUT.
- A child's stderr is measured again after it exits, so a child that wrote too much and ended inside one poll is not a success.
- A run file is read only when it opens as a regular file (checked on the opened handle), and a look-alike that Unicode compatibility
  turns into an apostrophe (the fullwidth apostrophe) joins two letters like the ASCII one.
- Answer gate: any Unicode digit or number character (also a roman numeral) makes a sentence factual, and a number written with such a
  character must stand in the cited span as a whole token written the same way (a superscript eight after 10 is not 108, a half sign is
  not 1/2); a short declarative sentence in quotes or brackets is still a claim under `--strict-untagged`.
- Answer gate: a sentence and the span it cites are read in one view, both through the same normaliser with the invisible format
  characters removed, so a number written the same way on both sides always matches (also with a zero-width character or a full-width
  comma inside it), and an invisible character can no longer split a number or glue a lone subscript to the digits before it. The
  injection scan reads a fully folded view of the text (a roman numeral reads as its letters there).
- Answer gate: a sentence is a question only when its own last character, after the closing quotes and brackets of every kind are taken
  off, is a question mark that does not stand inside a quotation the sentence reports; a sentence with a name, a number or a date is
  never exempt as a question. Under `--strict-untagged` the same brackets (corner brackets included) are taken off a short sentence.
- Account check: a sign-in message is looked for in the keys and in the values of the parsed JSON answer (so an escaped phrase counts),
  with a limit on nodes and on depth; an answer the walk could not read to the end is no answer (`ANSWER_TOO_LARGE`), never EXISTS
  or NOT_FOUND. A field signal that names several tests holds only when all of them hold, the comparison with the name first, so a
  field that merely exists can no longer answer for a name comparison.
- robots.txt is asked for without following redirects, in the readers and in the research engine: a redirect of robots.txt of any kind
  (to another host, another scheme, a www. name, or another path) means the rules could not be checked (`ROBOTS_UNCHECKED`).
- Readers: the page title is part of the text read for a bot check on an error page (a 404 or 410 whose title says "Just a moment..."
  is `PLATFORM_BLOCKED`), and a title that is never closed ends after 200 characters instead of swallowing the page.
- Answer gate: before numbers are read, and before the injection scan, every format character, every control character except tab and
  newline (NUL included) and the combining grapheme joiner are removed from the sentence and from the span, so none of them can split a
  number (`10` plus a joiner plus a subscript is one number) or hide an instruction. Digits that run into a number character (`10` in
  `10` plus a superscript, `1` in `1` plus a half sign) are part of a longer number and are never a number of their own.
- Answer gate: a question that carries any citation marker, a malformed one included, is judged like any cited sentence (UNSUPPORTED at G3
  when the marker is malformed); only a question with no marker, name, number or date is still NON-FACTUAL.
- robots.txt, readers: an answer to the robots.txt request that came from any other address than the one asked (another host, scheme,
  port, path or query) means the rules could not be checked (`ROBOTS_UNCHECKED`) whatever its status, 4xx included, and is not kept for
  the origin; only a 4xx from the robots.txt address itself is "no rules".
- Readers: a title is taken as closed only by an end tag a parser honours (`</title>`, not `</title` or `</titlefoo>`), and the text of a
  title that was never closed is read with the text of the page for every bot-check and sign-in check, though it is shown as the title.
- Account check: a sign-in message under a key that the JSON answer repeats is found whichever of the repeated values holds it.
- The research store refuses a folder in the place of a stored file with its own error ("not a regular file") on every system; on Linux and
  macOS a folder opens for reading, and the file was opened and wrapped before it was looked at.
- A file argument of the research commands that is named like a Windows device (`NUL`, `AUX`, `con.txt`, `COM1:`, a path in the device
  namespace) is refused as "not a regular file" by its name, before the system is asked about it; some Windows versions answer such a stat
  with "no such file".

Tests

- The User-Agent is asserted on the wire for the research engine's page and search fetches, the readers, the account check and
  the post reader, using the real fetcher with only DNS and the connection replaced.
- The test that shows the store a pipe in the place of a file changes `fstat` only in the store's own view of `os`; it changed the shared
  module, and newer pytest releases call `os.fstat` after the test body to read the captured output.
- The test of the workflow files reads them without PyYAML (the project uses the standard library only), with a small reader that
  has its own test.
- A new test checks that the Windows installer step of the CI workflow ends with an explicit `exit 0`: the runner ends a PowerShell step with
  `exit $LASTEXITCODE`, and the last smoke command exits 3 on purpose (a skipped module), so a step whose every check had passed failed.

Credits: ideas from sherlock-project/sherlock and Panniantong/Agent-Reach (both MIT), no code or data copied (NOTICE.md).

## 0.2.0 (2026-12-10, not tagged)

Added

- Media path (`smbf.py media`, `check --media/--clip/--frames/--ocr/--speech`): exiftool, c2patool, yt-dlp, ffmpeg, rapidocr,
  faster-whisper, all optional, all subprocesses.
- Real, opt-in stealth fetch (`--stealth`, `SMBF_STEALTH=1`): headless Chromium with a realistic fingerprint, a Chrome-TLS
  impersonating second tier, a route guard, no cookies, no CAPTCHA solving; reports say "stealth: on" and the backend.
- BULLSHIT LEVEL: AI text and AI media are separate named parts, up to 50 points each, strong signals only (combined
  confidence >= 0.60). Signals carry a `modality`.
- WHOIS port-43 fallback when RDAP has no answer. MCP server supports mcp 2.x (`MCPServer`) and has an `analyze_media` tool.
- Video teardown: rea-video (JuneYaooo, Apache-2.0, commit 70a0d5e) vendored in `vendor/rea-video` with its LICENSE, NOTICE and a
  list of our changes; offline by default, no ChatCut, no installer, no remake or capsule commands; online options behind
  `--teardown-allow-online` and the user's yes. `smbf.py teardown`, `rea`, `check --teardown`, MCP `teardown_video`, report
  section "Video teardown (rea-video)", docs/video-teardown.md, requirements-teardown.txt.
- Influencer rating (`smbf_rating.py`, schema `smbf.rating/1`): INFLUENCER RATING 0-100 (risk) of a public account, its own scale,
  never part of the BULLSHIT LEVEL; no data is UNKNOWN, never zero; interpretive parts count only after two judges of different
  model families (VERIFIED, else SINGLE_FAMILY, UNVERIFIED or SPLIT). Online only through official public APIs (Bluesky AppView,
  Mastodon, YouTube Data API with the user's own key). `smbf.py rating`, `check --rating`, MCP `influencer_rating`,
  docs/influencer-rating.md.
- Double check for every agent: `smbf_crossexam` calls two judges from two different model families (anthropic, openai, google,
  xai, aimlapi, local) or takes the host agent's own answer; SINGLE_FAMILY and UNVERIFIED are stated, never hidden. MCP tools
  `judge_pack` and `cross_exam`.
- Install in one command: `install.sh`, `install.ps1`, `uvx` from the git URL, Claude Code plugin and marketplace,
  `gemini-extension.json`, `GEMINI.md`, `.claude/CLAUDE.md`, Cursor and Windsurf rules, Copilot instructions, MCP snippets
  (docs/install.md), `smbf.py mcp --list`, a real stdio MCP smoke test. Optional tools are found through environment variables,
  `SMBF_TOOLS_DIR` or PATH; no machine-specific default path remains.
- License: Apache License 2.0 (LICENSE, a short NOTICE, TRADEMARKS.md). Public README with trailer and a media note.
- `smbf.py doctor --require NAMES` exits 1 when a named tool is missing. Plugin icon, issue and pull-request templates,
  Dependabot for GitHub Actions and pip, `.gitattributes` and a longer `.gitignore`.

Security (from the independent audit of 2026-12-10)

- Report text is inert: everything that comes from a post, a page, OCR or a transcript is escaped before it reaches `report.md`
  (no remote image, no raw HTML, no clickable or javascript: link, no terminal control characters). New `smbf_md.py`.
- The page-text parser is linear: the two quadratic regular expressions are gone, input is capped at 2 MB for parsing with a
  clear note, and a hostile 256 KB page is parsed in milliseconds instead of many seconds.
- One network guard (`smbf_net.py`): a host is resolved once, every answer is checked, and the connection goes to a checked
  address (DNS rebinding closed for the page fetch and the WHOIS socket). Carrier-grade NAT (100.64.0.0/10), IPv4-mapped,
  IPv4-compatible and NAT64 IPv6 forms, 6to4, Teredo and other reserved ranges are refused. Environment proxies are ignored.
- `--clip` runs yt-dlp through a local guard proxy (`smbf_clipguard.py`) that applies the same rule to every hop, redirects
  included. Plain `http://` clips and unusual ports are refused (reported as `REFUSED`).
- The stealth guard fails closed on any error, and a page that was not put offline after a failed guard setup is discarded.
- A timeout now ends the whole process group on Linux and macOS (each tool starts in its own session), as it already did on
  Windows. Child programs and the stealth worker get a whitelisted environment: no API keys, no proxies.
- MCP `check_post` no longer takes a stealth argument; stealth over MCP needs `SMBF_STEALTH=1` in the server's environment.
  AGENTS.md, README, SECURITY.md and the code agree.
- RapidOCR no longer downloads a model unless `SMBF_OCR_ALLOW_DOWNLOAD=1`.
- The installers validate `--dir` before replacing anything (they used to delete whatever it pointed at), accept `--ref`, and
  no longer claim they never touch agent config.
- SECURITY.md lists every environment variable the code reads and why.

Fixed

- `doctor` no longer reports a tool as present with an empty path, and exits non-zero when a required tool is missing.
- A refused handle-lookup option raises an error instead of an `assert` (which `python -O` removes).
- The sample report is marked as a hand-written illustration; the rating shows an "uncalibrated heuristic" line.
- Install and MCP lines that named a PyPI package we do not own (`smbf`) now use the git URL or a clone.
- One version (0.2.0) everywhere; README, install docs and NOTICE corrected (FNBF is public; model licences listed in NOTICE.md;
  "owner" wording removed; a private product name removed from the roadmap; fictional handles in tests).
- SKILL.md description under 1,024 characters; `claude plugin validate` passes without warnings.
- CI fails when the product is broken (see the "Tests" section of the README for what it covers and what it does not), and tests
  that only searched documents were replaced by tests that run the code where there is behaviour.

Tests

- At least six tests per module (the two that need no model: money and career; the thin ads and reviews; catfish; youtube; the SPBF adapter
  with a fake runner for OK, error, timeout and hostile output, and proof that nothing starts while it is not configured; the shared
  guru, trend and deepfake tests), registry, schema, score, family block, BURST on a fictional series, a source test that no module
  contains login, cookie, form, POST or connection code, a copy-hash test against `docs/shared-rules.md`, a packaging test, and
  installer tests in a temporary home.
- The User-Agent is asserted on the wire for the research engine's page and search fetches, the readers, the account check and
  the post reader, using the real fetcher with only DNS and the connection replaced.

Credits: ideas from sherlock-project/sherlock and Panniantong/Agent-Reach (both MIT), no code or data copied (NOTICE.md). The guru module is a read-only port of the Guru Bullshit Firewall (GBF, commit 7f27e308) of the same family: no outside code.

## 0.1.0 (2026-12-09, local)

- Skeleton: report schema `smbf.report/1` and validator, BULLSHIT LEVEL 0-999 (`LEVEL_MAX = 999`) with named
  parts, markdown renderer (en, pl), claim candidates, signals (AI-generation evidence, spam, bot-like, repost,
  copypasta, cross-post, coordination), one-link ingestion with BLOCKED_BY_SITE and pasted-caption fallback,
  RDAP/DNS/hosting/redirect checks for linked domains, opt-in maigret adapter for public handles, source
  independence and quote checks, judge pack and two-family comparison, stdio MCP server.
- Offline test suite on fictional fixtures.
