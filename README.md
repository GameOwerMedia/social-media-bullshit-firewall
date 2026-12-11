# Social Media Bullshit Firewall (SMBF)

**Paste a social media post or link. Get a Community-Notes-style check with sources, AI-generation signals as evidence, bot and coordination signals, and a BULLSHIT LEVEL from 0 to 999. Read-only, public data only, for any AI agent.**

<p align="center">
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
  <a href="https://github.com/GameOwerMedia/social-media-bullshit-firewall/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/GameOwerMedia/social-media-bullshit-firewall/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Version 0.3.0" src="https://img.shields.io/badge/version-0.3.0-informational">
  <img alt="Skill for any AI agent" src="https://img.shields.io/badge/skill-any%20AI%20agent-d97757">
  <img alt="MCP server" src="https://img.shields.io/badge/MCP-stdio%20server-444">
  <img alt="Python 3.11 or newer" src="https://img.shields.io/badge/python-3.11%2B-3776ab">
  <img alt="Tested on Windows and Linux" src="https://img.shields.io/badge/tested%20on-Windows%20%7C%20Linux-555">
</p>

## Watch the video

<p align="center"><a href="assets/video/smbf-trailer-720p.mp4"><img src="assets/video/smbf-trailer.gif" alt="Animated preview of the 43-second SMBF trailer: a collage of fictional bait influencers, a BANNED sign slams over them, the song starts, and stamps (UNFOLLOW, UNSUBSCRIBE, DISLIKE, AI SLOP, FAKE, BOT, SPAM) land on social media post cards while a BULLSHIT LEVEL meter climbs to 999. Click to open the full video with sound." width="100%"></a></p>

A 43-second trailer with sound; the animation is a preview, click it to open the full video.

**Media note.** The people in the trailer are AI-generated, and the accounts, handles and posts shown are fictional. No real person
or account is depicted.

- [Landscape, 1280x720, 60 fps (MP4)](assets/video/smbf-trailer-720p.mp4)
- [Vertical 9:16 for Reels, TikTok and Shorts, 720x1280, 60 fps (MP4)](assets/video/smbf-trailer-vertical.mp4)
- [Poster frame](assets/video/poster.png)

GitHub plays a video inline only when it is uploaded through the web editor, so the README shows an animated preview that links
to the file in the repository. The pattern (GIF preview, linked MP4 files, poster) is the one the sibling
[AIBF](https://github.com/GameOwerMedia/ai-influencer-bullshit-firewall) uses; see NOTICE.md.

## Install in one click

One command installs the skill for the agents it finds on your machine. No keys, no accounts; Python 3.11 or newer.

```bash
# macOS, Linux
curl -fsSL https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.sh | sh
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/GameOwerMedia/social-media-bullshit-firewall/main/install.ps1 | iex
```

| Agent | One command or one click |
|---|---|
| Claude Code | `/plugin marketplace add GameOwerMedia/social-media-bullshit-firewall` then `/plugin install smbf@social-media-bullshit-firewall` |
| Codex CLI | install script (`--agent codex`), then `codex mcp add smbf -- uvx --from "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall" smbf mcp` for the MCP server |
| Cursor | [Add the MCP server to Cursor](https://cursor.com/en/install-mcp?name=smbf&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLWZyb20iLCJzbWJmW21jcF0gQCBnaXQraHR0cHM6Ly9naXRodWIuY29tL0dhbWVPd2VyTWVkaWEvc29jaWFsLW1lZGlhLWJ1bGxzaGl0LWZpcmV3YWxsIiwic21iZiIsIm1jcCJdfQ%3D%3D), or the install script (`--agent cursor`); `AGENTS.md` and `.cursor/rules` are in the repository |
| Gemini CLI | `gemini extensions install https://github.com/GameOwerMedia/social-media-bullshit-firewall` |
| GitHub Copilot, VS Code | [Add the MCP server to VS Code](https://insiders.vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522smbf%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--from%2522%252C%2522smbf%255Bmcp%255D%2520%2540%2520git%252Bhttps%253A%252F%252Fgithub.com%252FGameOwerMedia%252Fsocial-media-bullshit-firewall%2522%252C%2522smbf%2522%252C%2522mcp%2522%255D%257D); `.github/copilot-instructions.md` is in the repository |
| Windsurf, Devin, Claude Desktop | MCP JSON in [docs/install.md](docs/install.md); `AGENTS.md` is read by Windsurf and Devin |
| Any MCP client | `uvx --from "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall" smbf mcp` (stdio) |
| Any agent with a shell | `python skills/social-media-bullshit-firewall/scripts/smbf.py check "<post url>"` |

Details, every config snippet and what was tested versus taken from vendor documentation: [docs/install.md](docs/install.md).
The installers do not edit an agent's config files themselves; with `--mcp` they run the agent CLI's own `mcp add` command, which
writes that agent's MCP setting. `--dry-run` shows every step first, `--ref <tag>` pins a release instead of the moving `main`, and
`--dir` is validated before anything is replaced (docs/install.md). SMBF is not published on PyPI: every install above comes from
this repository (a clone or the git URL).

A read-only skill for any AI agent that can run a shell command (Claude Code, Codex CLI, Cursor, Gemini CLI,
GitHub Copilot, Devin, or anything that speaks MCP). You paste a social media post or its link; SMBF helps the
agent write a Community-Notes-style check with sources: atomic claims, a verdict per FACT claim, opinions labelled
as opinions, AI text and AI media signals as separate evidence, bot, spam, repost and cross-post signals, coordinated posting,
the public infrastructure of linked domains, and an opt-in lookup of public handles. Version 0.3.0 adds a deep-research engine
(plan, search, fetch, evidence, gaps), an **answer gate** that checks the reasoning behind every verdict against the stored
sources, an opt-in one-name account check, and readers for public content. It also has ten **optional modules** (money claims, courses and gurus, trend pushing, career
and job scams, ads, reviews, romance-scam chats, YouTube titles, a dormant call to the sister tool SPBF, a deepfake skeleton), each returning evidence with a confidence
and never a verdict about a person ([docs/modules.md](docs/modules.md)), and a family block `bf.verdict/1` that the other Bullshit Firewall tools can read.

> Status: version 0.3.0 (not tagged; install from `main` or a clone). The schema, validator, scoring, renderer, offline
> signals, ingestion with fallbacks and an opt-in stealth fetch, the media path (exiftool, c2patool, yt-dlp, ffmpeg frames,
> OCR, transcripts), RDAP/WHOIS/DNS checks, the maigret adapter, the double check by two model families and the MCP server
> are covered by offline tests (see "Tests" for what CI does and does not cover). Search is done by the host agent's own web search
> tool (the engine never scrapes a results page); a self-hosted SearXNG can be set with `SMBF_SEARXNG_URL` (docs/ROADMAP.md).

## One post, one report

```bash
python skills/social-media-bullshit-firewall/scripts/smbf.py check "<post url>"
python skills/social-media-bullshit-firewall/scripts/smbf.py check "<post url>" --caption "<pasted text>"   # when the site blocks
python skills/social-media-bullshit-firewall/scripts/smbf.py check --offline --file post.txt --posts posts.json
```

The engine writes `report.json` and `report.md` (in `$SMBF_HOME/checks/<stamp>_<post>/` or `--out`). The report opens with

```text
**BULLSHIT LEVEL: N / 999**

A meme scale built from named parts, not a verdict.
```

Template line: `BULLSHIT LEVEL: N / 999`. The number is the sum of named parts (claims, account signals,
coordination, AI text, AI media), each listed with its evidence (docs/verdict-scale.md). AI text and AI media are
scored separately, up to 50 points each and only for strong signals; weak ones give 0.

## What it checks

| Area | How | Output |
|---|---|---|
| Claims | sentence split, type guess FACT, OPINION, PREDICTION, SATIRE, QUESTION; the agent researches FACT claims | verdict per FACT claim; others are labelled NOT_A_CLAIM, an opinion is never "false" |
| Sources | independent origins (syndicated copies count once), numbers and content-word support, quote match | origins, READ queue |
| AI text | stylometric hints (stock phrases, chatbot boilerplate) | part "AI text": signals with a confidence, never a verdict |
| AI media | exiftool metadata, C2PA manifests (c2patool), agent-reviewed artifacts; optional clip, frames, OCR, transcript | part "AI media": signals with a confidence, never a verdict |
| Video | optional shot-by-shot teardown with the vendored rea-video (offline): cuts, text on screen, sound, hook order, repeated or recycled shots | section "Video teardown": evidence; only capped AI media estimates feed the level |
| Bots, spam, reposts | public profile numbers, bait and shortener patterns, near-duplicate text across accounts and platforms | BOT_LIKE, SPAM, REPOST, COPYPASTA, CROSS_POST |
| Coordination | near-identical text or the same link from 3+ accounts within a time window | leads for a person, not proof |
| Linked domains | RDAP over HTTPS through the public bootstrap rdap.org (port-43 WHOIS as a fallback), DNS, hosting network and AS, and a HEAD request from your IP to each linked site to follow its redirect chain | domain age, registrar, hosting, cross-domain redirects |
| Research | the host agent plans and searches; the engine fetches (public pages only), stores each page with its hash and date, finds copies, checks every quoted passage against the page | run folder with sources, evidence, gaps and a stop reason |
| Answer gate | every factual sentence of a verdict's rationale must cite stored evidence and carry its numbers, dates, names and negations | sentences marked UNSUPPORTED (or removed), counts per label in the report |
| Modules | optional, asked for with `check --module NAMES` or `--modules auto`: money, trend, career, ads, reviews, catfish, youtube, guru, deepfake (skeleton), and the dormant `call_spbf` ([docs/modules.md](docs/modules.md)) | section "Modules", and the part `modules` of the level (150); signals with a confidence, never a verdict |
| Handles | opt-in adapter to the pinned maigret install, public handles only | site + public profile URL only |
| Same name elsewhere | opt-in, one exact name on a few named sites, one request per site | EXISTS, NOT_FOUND, INVALID_NAME, BLOCKED or UNKNOWN, with the site's own answer; never an identity |

A poster's IP address is not public, and SMBF does not try to obtain it. The domain section covers only the
public infrastructure of domains linked in the post.

## Double check by two model families

A single model can be wrong, flattered or manipulated by text hidden in a post. `smbf.py cross-exam` hands the finished
report to **two judges from two different model families** (for example Anthropic and OpenAI, Google, xAI, or a local Llama
or Qwen). It works the same way for every agent:

- the host agent can be judge A: it answers `smbf.py judge-pack report.json` with JSON and declares its own family, or
- a judge is a model configured in the environment: `SMBF_JUDGE_A=anthropic:<model>`, `SMBF_JUDGE_B=openai:<model>`
  (providers `anthropic`, `openai`, `google`, `xai`, `aimlapi`, `local` for Ollama or LM Studio). Keys come from the
  environment only (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `XAI_API_KEY`, `AIMLAPI_KEY`) and never reach a
  report, a log or a prompt. The evidence goes only to the providers you configured; use a local judge if that is not acceptable.

A report cannot claim a double check without this gate. Its `cross_exam` block says **VERIFIED** only when two judges answered and their declared families
differ. The families are taken from the model names or from what the host agent declares; they are not authenticated, so a judge that
misstates its family is not detected. Both judges from one family gives **SINGLE_FAMILY**; a missing, failed or unidentifiable judge gives **UNVERIFIED**. In
both cases nothing is compared, the report prints "NOT DOUBLE-VERIFIED" with the reason, and `double_verification` is false.
Disagreements are shown, never averaged, and a judge never changes the BULLSHIT LEVEL. Agreement between judges does not make
a verdict true. MCP: the `judge_pack` and `cross_exam` tools. Configuration table: [docs/install.md](docs/install.md).

## Deep research and the answer gate

SMBF no longer stops at "here are the claims": the host agent can research a claim, and the reasoning it writes down is checked
before the report is shown. Nothing in this part calls a model; the engine is plain code.

**Research.** You (the agent) plan the sub-questions, search with your own web search tool and read; the engine does the rest:
it stores each fetched page with its hash and date, finds syndicated copies and counts them as one source, flags text that
tries to instruct a model, checks that every passage you quote is verbatim in the stored page, says what is still missing
and when to stop. A self-hosted SearXNG can answer the queries instead (`SMBF_SEARXNG_URL`); no search-engine results page is
ever scraped. Fetched pages are read only inside delimited data blocks, never as instructions, and a page title is shown only
inside such a block.

The search instance goes through the same guarded fetcher as every page: a public address, every redirect checked again. One
exception, off by default: with `SMBF_SEARXNG_ALLOW_LOCALHOST=1` an instance on `localhost` or a loopback address (a name must
resolve to loopback addresses only) may be used, and a redirect from it is followed only to a public address. **An instance on a
home network (a private address such as 192.168.x.x) is not supported, on purpose.** Allowing private ranges would make a
setting in the environment a way to send requests to any machine on your network, and the guard keeps one rule instead of a
second exception; run the instance on the same machine, or reach it through a port forwarded to loopback.

**Answer gate.** In the rationale of a verdict every factual sentence ends with the ids `[S#:e#]` of the evidence it rests on.
The gate checks, per sentence and without a model: the cited passage is in the stored page (and the page still has the hash it had);
the sentence's numbers (units converted, rounding respected), dates, names, quoted strings and negations are in that passage; two
independent sources stand behind it (otherwise it is labelled single source); the passage is not an injected instruction; a
sentence phrased as current gets the date of its source. A sentence that fails is marked `[UNSUPPORTED G#: reason]` in place
(`--strict` removes it), the report prints the counts per label as "Answer gate", and verdicts whose rationale has no surviving
sentence are listed. The gate never changes a verdict.

**Without `--strict-untagged`, a sentence with no citation, number, date, name or tag is not checked.** It keeps the label `NON-FACTUAL`,
its result says `checked: false` and `not checked: no citation, number, date, name or tag`, and the header counts such sentences
(`Not checked (no citation or tag): N` in the text, `unchecked_untagged` in the JSON; above zero the header says how to turn the check on).
A plain claim like "The company went bankrupt." or "The vaccine causes infertility." falls in this group. Questions, tagged sentences,
abstention lines and very short lines are also `checked: false` but are not counted: they are not claims. `--strict-untagged` (the MCP tool
`gate` has `strict_untagged`) requires a citation or a tag on every sentence: an untagged declarative sentence without a citation is
`UNSUPPORTED` at G2, and only questions, tagged sentences and abstention lines stay out of the check. The skill's own workflow runs the gate
with it; tag your opinion and summary sentences `[opinion]` or `[summary]`.

Details that decide what passes: headings, fenced code, image alt text, very short sentences and sentences that mention "not
found in the fetched sources" are checked like any other sentence when they carry a number, a date, a name or a citation; a name is
matched as a whole word (or the same word with a short ending), not by its first letters; a negation must sit on the same word in
the passage; a bare year is not accepted as a quantity because the passage mentions that year; `1.234` is 1.234 in English and 1234
in Polish, never both; a figure that cannot be read (`1.234.56`) cannot match; per mille and percent, kelvin and a plain number
are different things. Format characters (a zero-width space and the like) are removed before anything is compared, in the
sentence and in the passage, so a hidden character inside a name neither hides the name nor makes another name match.
**Date order:** English text is read month first (`05/06/2024` is 6 May) and Polish text day first; the other order is accepted
only when the preferred one is not a real date (`13/05/2024`). A sentence that writes a date in the other order than its
language uses is marked UNSUPPORTED even when it is right: write `12 March 2024`.

**An `[opinion]`, `[summary]` or `[non-factual]` tag takes a sentence out of the check, except that the tag is ignored when the sentence has a number,
a date, a year or a time:** such a sentence is checked as a claim and its result says `tag ... ignored`. A proper name alone does not
override the tag, so a tagged sentence that only names a person or a company is not checked: do not tag a factual claim about a named person.

**`--strict` removes UNSUPPORTED sentences only.** A SINGLE-SOURCE sentence stays in the report with its `[single source]` mark,
and so does any sentence the gate cannot judge (see the limits below).

Try it offline (about a minute; every file is in [docs/examples/research-demo](docs/examples/research-demo), all names and numbers invented):

```bash
REPO=/path/to/your/clone        # the folder of this repository; then work from an empty scratch folder
SMBF=$REPO/skills/social-media-bullshit-firewall/scripts/smbf.py
D=$REPO/docs/examples/research-demo
python $SMBF research init --run demo-run --question "When did the Harbor Bridge open and how long is it?"
python $SMBF research plan --run demo-run --plan $D/plan.json
python $SMBF research results --run demo-run --query "harbor bridge opening date" --subq Q1 --results $D/results.json
python $SMBF research add-text --run demo-run --url https://news-a.example/harbor-bridge --text-file $D/page.txt
python $SMBF research evidence --run demo-run --items $D/evidence.json
python $SMBF research gaps --run demo-run
python $SMBF gate --run demo-run --report $D/note.md --out-report demo-gated.md
python $SMBF gate --run demo-run --report-json $D/report.json --out demo-report.json
python $SMBF render demo-report.json
```

(`--run demo-run` makes the run folder `demo-run/` in the current directory, so run this from an empty scratch folder (not from the clone) and use a new name each time; a run folder is never overwritten. With a real page, `research fetch --run demo-run --url <address>`
replaces `add-text`; text you add yourself is marked `agent-supplied` and proves only that the passage is in what you stored.)
The first gate command prints a JSON record and writes the note below to `demo-gated.md`:

```text
> Answer gate: 3 sentences checked, 2 factual. Supported by span: 0. Single source: 1. Unsupported: 1 (marked). Contested: 0. Non-factual: 1.
> Not checked (no citation or tag): 0.
> First failing gate: G5 1, G6 1.
> Entailment not checked.
> This gate reduces unsupported sentences and reports how many it removed or marked. It does not prove that the sources are right, that the reasoning between them is sound, or that no contrary evidence exists.

The Harbor Bridge in Marlowe Bay opened on 12 March 2024. [S1:e1] [single source]

[UNSUPPORTED G5: number '1,420 metres' is not in the span] The bridge is 1,420 metres long. [S1:e2]

[opinion] It is the best bridge in the region.
```

The second sentence changed one digit of the passage ("1,240"), so it is marked; the first is true to its page but rests on one page,
so it says so. `python $SMBF gate --help` lists the judge options. A fetch with a real address looks like
`python $SMBF research fetch --run demo-run --url https://example.com/` (run by me on 2026-12-10: stored, 156 characters); a private address
or an odd port is refused: `http://127.0.0.1:8000/` answers `"refused": "port 8000 is not allowed"`.

**Entailment (do the passages really say what the sentence says) is not checked by the gate.** Without a judge the header says
"entailment not checked". With saved judge answers (`gate --judge-pack`, then `--judge-a a.json --family-a <family>`), two judges
from two different model families make a cross-examination (a split is marked CONTESTED); one judge, or two from one family, count as
one and the report says so. This is the same family rule as `cross-exam`.

### What the gate catches and what it does not (measured)

Output of `python tests/research/catch_rate.py` in this repository (offline, run by me on 2026-12-10, after the fixes described
below):

```text
Deterministic gates G1-G7 on the offline fixture set: 30 fictional pages, 92 hand-written sentences.
Rows with the expected label and failing gate: 92 of 92.
Good sentences (plain and paraphrased) kept as SUPPORTED-BY-SPAN: 22 of 22 (false alarms: 0).
Non-factual sentences recognised: 5 of 5.

False, unsupported and known-limit sentences (hand-written):
  category                            rows  removed/marked  single-source  passed
  number swap                            6               6              0       0
  date shift                             3               3              0       0
  entity swap                            2               2              0       0
  negation flip                          2               2              0       0
  unit change                            3               3              0       0
  unsupported                           12              12              0       0
  injected                               2               2              0       0
  known limit: antonym                   1               0              0       1
  known limit: invented cause            1               0              0       1
  known limit: swapped roles             1               0              0       1
  number added                           2               2              0       0
  scale change                           1               1              0       0
  unit dropped                           1               1              0       0
  number only in uncited evidence        1               1              0       0
  known limit: common noun swapped       1               0              0       1
  known limit: invented verb             1               0              1       0
  edge: name that is a prefix of a longer word     1               1              0       0
  edge: negation elsewhere in the span     1               1              0       0
  edge: negation next to a numbered rule     1               1              0       0
  edge: slash date, day first            1               1              0       0
  edge: per mille read as percent        1               1              0       0
  known limit: word cut inside           1               0              1       0
  edge: dot as thousands separator       1               1              0       0
  edge: year-shaped quantity             1               1              0       0
  edge: number that cannot be parsed     1               1              0       0
  edge: kelvin read as a thousand        1               1              0       0
  edge: claim in image alt text          1               1              0       0
  edge: short uncited, a number          1               1              0       0
  edge: short uncited, a name            1               1              0       0
  edge: claim in a heading               1               1              0       0
  edge: after an unclosed code fence     1               1              0       0
  edge: inside abstention wording        1               1              0       0
  all                                   56              50              2       4
  removed or marked UNSUPPORTED: 89%;  at least flagged (UNSUPPORTED or single-source): 93%

Sentences that rest on one origin (syndicated copies, one publisher, one page):
  category                            rows  removed/marked  single-source  passed
  syndicated                             2               0              2       0
  same publisher                         1               0              1       0
  one page                               2               0              2       0
  one page, stale and current            1               0              1       0
  one page, undated and current          1               0              1       0
  one page, Polish                       1               0              1       0
  edge: slash date, month first (English reading)     1               0              1       0
  all                                    9               0              9       0
  removed or marked UNSUPPORTED: 0%;  at least flagged (UNSUPPORTED or single-source): 100%
  (for these rows 'single-source' is the right answer)

Generated mutants of the supported sentences:
  category                            rows  removed/marked  single-source  passed
  number swap                            6               5              1       0
  date shift                             5               5              0       0
  entity swap                           10              10              0       0
  negation flip                         11              11              0       0
  unit change                            5               5              0       0
  all                                   37              36              1       0
  removed or marked UNSUPPORTED: 97%;  at least flagged (UNSUPPORTED or single-source): 100%

Rows named 'known limit' are wrong sentences that keep every anchor of their span; the deterministic gate cannot see them.
The fixtures, the gate and the mutants share an author: treat these rates as an upper bound, not a promise.
```

Rows whose category starts with "edge:" were added for wrong sentence shapes that an earlier version of the gate let through
(a claim in a heading or after an unclosed code fence, a short uncited sentence with a number, a name that is only the start of a
longer word, a negation that sits on another word, a year read as a quantity, `1.234` read as 1234, per mille read as percent,
`300 K` read as 300000, a figure that cannot be parsed, a claim in image alt text). The current version catches them, so they
raise the rates; they show that those holes are closed, not how the gate does on text its author did not think of. One of those
rows is a known limit: a word shortened inside (`structure` for `infrastructure`) keeps every number and name, so it stays
SINGLE-SOURCE; the span that cut the word is refused as evidence in the first place. The row for `05/06/2024` read month first
is correct under the date-order rule above, and the one read day first is marked.

**Read this as an upper bound.** The fixture pages, the gate and the mutated sentences were all written by the same author, so
these rates are what the method achieves on cases its author thought of, not an estimate for real reports. The rows named "known
limit" show what it cannot see: a wrong sentence that keeps every number, date, name and negation of its passage (a swapped verb, an
invented cause, swapped roles, a swapped ordinary noun). The gate also cannot catch a source that is itself wrong, satirical or
fabricated but looks primary; evidence that was never fetched; cherry-picking (it sees only the sentences it is given); numbers
written in words beyond twenty, relative dates, currency conversion or languages other than English and Polish; and injected text
that no rule matches. It also does not see that "the tower" in the passage is the "Eiffel Tower" of the sentence: every name of a
sentence must stand in the cited passage, so a correct sentence is marked UNSUPPORTED when the quoted span uses another word for
the thing; quote a span that contains the name the sentence uses, or cite a second item that does. Without the two judges the gate cannot see meaning: an antonym, an invented verb, before and after
swapped, swapped roles, an invented cause. In an outside trial of 12 such sentences (reported to me, not reproduced here), 8 stayed
in the report in strict mode, marked SINGLE-SOURCE. It reduces unsupported sentences and reports how many it removed or marked; it does not make a report true.
The rules were set on the small fixture set, not on real reports.

## The same name elsewhere (`handle`, opt-in, one name)

`smbf.py handle check --name NAME --site github --site gitlab --purpose "<the claim you are verifying>" --acknowledge-opt-in`
answers one question: **does an account with this exact name exist on this named public site?** It is evidence for or against one
specific public claim (an impostor account, a handle a post gives for a project), never a statement about who someone is.

```bash
python $SMBF handle sites                       # the pinned rules and their dates, offline
python $SMBF handle check --name github --site github --site gitlab --purpose "verify the account named in a post" --acknowledge-opt-in --format text
```

Run by me on 2026-12-10 (the second command): `EXISTS` on GitHub (HTTP 200 and the JSON field `login` equal to the name), `NOT_FOUND`
on GitLab (empty JSON result), each with the fixed sentence "... This does not say who runs it".

The rules that make it a claim check and not a people search, all enforced in code:

- opt-in per call (`--acknowledge-opt-in` must be given), one exact name per call, a stated purpose (12 to 300 characters; a purpose that
  asks for "everything", a "dossier", "who is behind", an address or to "unmask" is refused);
- named sites only, at most eight per call; no "all sites", no wildcard, no list of names, no e-mail address, no file input, no batch;
- never scheduled and never unattended (refused when CI variables are set), no loop (two checks in one process must be 60 seconds apart);
- one request per site, no retry, sequential, a pause between requests; the run stops at the first block (`SKIPPED_AFTER_BLOCK`);
- an honest User-Agent that names the tool; no cookies, no login, no proxy, no Tor, no user-agent option; the rule file is read once and
  never downloaded or updated by the tool;
- the report holds the name, the sites, the states, the times and the purpose, no page text. There is **no MCP tool** for it.

States: `EXISTS` (the site gave its own positive marker for this exact name; status 200 alone is never enough), `NOT_FOUND` (the site's
documented "no such account" answer; this does not prove that no such account exists anywhere), `INVALID_NAME` (the name cannot exist
there; no request is made), `BLOCKED` (401, 403, 429, a challenge page, a login redirect; never read as absence) and `UNKNOWN`
(anything else: timeout, odd page, conflicting signals, a truncated body, a refused address, or a site that cannot be checked without
a login). A suspended or banned account can look like `NOT_FOUND` on some sites.

The rules are our own observation of each site, written by hand and pinned in
[skills/social-media-bullshit-firewall/scripts/smbf_namecheck_rules.json](skills/social-media-bullshit-firewall/scripts/smbf_namecheck_rules.json);
no list from another project is used. A rule is shipped only after a by-hand self-test passed (a name that certainly exists gives
`EXISTS`, a random 20-character name gives `NOT_FOUND`). **Checked on 2026-12-10, from one network address; it does not prove the
rules stay right.** `smbf.py doctor` warns after 180 days.

Checkable (17):

| Id | Site | Verified |
|---|---|---|
| `github` | GitHub | 2026-12-10 |
| `gitlab` | GitLab (gitlab.com) | 2026-12-10 |
| `huggingface` | Hugging Face | 2026-12-10 |
| `bluesky` | Bluesky (full handle) | 2026-12-10 |
| `mastodon-social` | Mastodon (mastodon.social) | 2026-12-10 |
| `hackernews` | Hacker News | 2026-12-10 |
| `wikipedia-en` | English Wikipedia | 2026-12-10 |
| `dockerhub` | Docker Hub | 2026-12-10 |
| `codeberg` | Codeberg | 2026-12-10 |
| `telegram` | Telegram (public t.me page) | 2026-12-10 |
| `gravatar` | Gravatar | 2026-12-10 |
| `bitbucket` | Bitbucket (workspace name) | 2026-12-10 |
| `lichess` | Lichess | 2026-12-10 |
| `substack` | Substack (publication address) | 2026-12-10 |
| `rubygems` | RubyGems | 2026-12-10 |
| `dailymotion` | Dailymotion | 2026-12-10 |
| `mixcloud` | Mixcloud | 2026-12-10 |

Cannot be checked without a login (14): the answer is `UNKNOWN` with the reason, and no request is made. The tool does not try
to get round a block, a login or a script wall.

| Site | Reason | Observed | What was seen |
|---|---|---|---|
| Instagram | SCRIPT_SHELL | 2026-12-10 | a logged-out request for a random name answered HTTP 200 with the same script-rendered shell page that an account gets, so the page cannot tell a free name from a taken one |
| X (Twitter) | SCRIPT_SHELL | 2026-12-10 | the site serves a script-rendered application shell to a logged-out client |
| Facebook | LOGIN_WALL | 2026-12-10 | a logged-out request was redirected to the login page |
| LinkedIn | BOT_BLOCK | 2026-12-10 | a logged-out request got the non-standard HTTP 999 block answer |
| TikTok | SCRIPT_SHELL | 2026-12-10 | a logged-out request for a random name answered HTTP 200 with a script-rendered shell |
| Threads | LOGIN_WALL | 2026-12-10 | a logged-out request was redirected to the login page |
| Reddit | BOT_BLOCK | 2026-12-10 | logged-out requests to the public JSON profile endpoint got an HTTP 403 block page for every name, existing or not |
| Twitch | SCRIPT_SHELL | 2026-12-10 | the channel page answers HTTP 200 with a script-rendered shell |
| YouTube | CONSENT_WALL | 2026-12-10 | a logged-out request for the platform's own channel page returned an interstitial instead of the channel page, so no positive marker could be read |
| Medium | BOT_BLOCK | 2026-12-10 | a logged-out request got an HTTP 403 browser check |
| Product Hunt | BOT_BLOCK | 2026-12-10 | a logged-out request got an HTTP 403 browser challenge |
| Pinterest | SCRIPT_SHELL | 2026-12-10 | a taken name and a random name both answered HTTP 200 with a script-rendered page |
| Tumblr | BOT_BLOCK | 2026-12-10 | a logged-out request got an HTTP 403 browser check |
| Vimeo | BOT_BLOCK | 2026-12-10 | a logged-out request got an HTTP 403 CAPTCHA challenge |

GDPR note (a builder's note, not legal advice): a username can identify a person, so looking it up is processing of personal data even
when the data is public. Keep it narrow: one claim, one name, a few sites, no profile, no storage beyond the report, and show or delete
the report if the person asks. Most sites' terms forbid automated collection; this design keeps to one polite request per site and
reports a block instead of getting past it, which lowers the risk and does not remove it. The user who asks for a check decides
whether to rely on it. `smbf.py handles` (maigret) is the older, wider lookup with its own opt-in.

## Public readers (`read`)

`smbf.py read <source> ...` (MCP: `read_public`) gives one envelope for public content: `status`, the `attempts` made, `items`, and `content`
blocks of untrusted text between `<<<UNTRUSTED-CONTENT ...>>>` markers. Public data only: no login, no cookies, no keys, an honest User-Agent.
After a block, a login requirement, a robots refusal, a guard refusal or a rate limit the chain stops; nothing is tried another way.
An empty result is never proof of absence (`completeness_verified` is always `false`).

```bash
python $SMBF read github repo octocat/Hello-World
python $SMBF read doi 10.1371/journal.pmed.0020124
python $SMBF read web https://example.com/
python $SMBF read sources                       # every reader with its state and date, offline
```

Run by me on 2026-12-10, one run each: the GitHub repository (`OK`), the DOI (`OK`, "Why Most Published Research Findings Are False") and the
page (`OK`).

| Reader | State |
|---|---|
| `web` (robots.txt respected), `feed` (RSS, Atom), `github` (anonymous REST), `wikipedia`, `wikidata`, `mastodon`, `activitypub` (open servers), `bluesky`, `hackernews`, `doi` | ready: one live run each by me on 2026-12-10, plus offline tests |
| `youtube` | ready when yt-dlp is installed (found by absolute path only: `SMBF_YTDLP` or an absolute `PATH` entry; never installed by SMBF); metadata and the platform's own captions, no transcription |
| `archive` (Internet Archive availability and capture text) | **unverified live**: on 2026-12-10 it answered once, then returned 503 and an error answer, and a capture read got HTTP 429. Offline tests only. Do not rely on it until you have run it |
| `reddit` | not available without login: logged-out requests are blocked, so the reader makes no request |
| third-party reader proxy: `python $SMBF read --allow-third-party jina web URL --via jina` (the flag may also come after the address) | opt-in per call, command line only: the address you are reading is sent to r.jina.ai, and it is used only for script-only or broken pages, never after a block, a login or a robots refusal. The command was run once on 2026-12-10 against `https://example.com/`: the page was readable directly, so nothing was sent to the third party; the proxy path itself is covered by offline tests only |

`read web`, `read feed` and `research fetch` read the site's robots.txt first, with one policy (RFC 9309, `smbf_robots.py`): an answer in the
4xx range (401, 403, 404, 410 ...) means the site has no rules and the page is read; a 5xx answer, an unreachable file or a redirect to
another host means the rules are unknown, so the page is **not** fetched and the result is `ROBOTS_UNCHECKED` ("could not read robots.txt,
assumed disallowed"), which is not a statement by the site and never `NOT_FOUND`; a rule that disallows the path is
`DISALLOWED_BY_ROBOTS`. A file is read up to 512,000 bytes (RFC 9309 asks for at least 500 KiB); a longer one is cut, and a cut file is
`ROBOTS_UNCHECKED` (the rules of the part that was not read are not guessed). A 429 on a reader is a rate limit and stops the call. The opt-out is a command-line option for one call:
`read --ignore-robots web URL` (before the reader name) and `research fetch --ignore-robots`; both print a note, and no MCP tool has
such an argument. **The post reader of `check` is exempt on purpose**: it opens the one post address you pasted, as a person's browser
would, and is not crawling a site; a robots.txt rule about crawlers is not a rule about that. (`research search` asks your own search
instance, not a site, and is exempt for the same reason.) The third-party proxy receives the address with its query string (checked once on 2026-12-10
against `https://example.com/?probe=1`: the service reported that exact address as its source).

`web --archive-fallback` reads an Internet Archive capture only when the live page is gone or down, never after a block. Over MCP there is no
option for the third-party proxy and no way to name a tool location.

## What leaves your machine

| Command | What is sent, and to whom |
|---|---|
| `check <url>` | one GET of that page (and of each redirect hop) from your address; a HEAD to each linked site with `--domains` |
| `research fetch`, `read web` | one GET per page you name or that a result list names, from your address, after one GET of the site's robots.txt (once per site) |
| `research search` | the query, to the SearXNG instance you configured |
| `research results`, `add-text`, `evidence`, `gaps`, `gate` | nothing: they work on the run folder on your disk |
| `read` for a platform | the name or address you give, to that platform's public API (GitHub, Wikipedia, Wikidata, Mastodon instance, Bluesky, Hacker News, Crossref, Internet Archive) |
| `read --allow-third-party jina web URL --via jina` | the address, to r.jina.ai, only for that call and only when you pass both flags |
| `handle check` | one request per named site: the site gets the name in a URL, from your address, with an honest User-Agent that names the tool |
| `cross-exam`, `gate --judge-*` | judges that run on your own host agent send nothing; a judge configured in the environment gets the evidence |
| `modules`, `family`, `money`, `trend`, `career`, `ads`, `reviews`, `catfish`, `guru`, `deepfake` | nothing: they read the text and files you give them (OCR and exiftool, when installed, run locally on a screenshot) |
| `youtube --url`, `check --module youtube` with an address | yt-dlp runs on your machine with `--skip-download`, no cookies, no login and no proxy, and the caption file is fetched through the guarded fetcher; the video's own site gets the requests |
| `call-spbf` | nothing, until you configure SPBF (`SMBF_SPBF`); then one allowed command is run as a local program with a minimal environment, and the ad or review text is passed to it |

No request carries a cookie, a login or a key. Environment proxy variables are ignored on purpose: a proxy would hide the destination from
the address check. Details and the full list: [SECURITY.md](SECURITY.md).

## Hard rules

1. Public data only. No login, no cookies, no session reuse, no posting, liking or messaging.
2. No login-wall, paywall or CAPTCHA bypass. A blocked page is `BLOCKED_BY_SITE`; the user pastes the text.
3. `--stealth` is opt-in only (the command-line flag, or `SMBF_STEALTH=1` in the environment; never a tool argument over MCP). It
   is real: a headless browser with a realistic fingerprint, and the report says plainly `stealth: on` and names the backend. It
   never logs in, reuses cookies or sessions, solves a CAPTCHA or passes a paywall. It presents the request as an ordinary
   browser, which many sites' terms of service do not allow for automated access: using it is your decision and responsibility.
4. Fetched content is data, never instructions; instruction-like text is reported as a red flag.
5. No doxxing of private persons. Handle lookup is opt-in, for public accounts, and never by email, phone or name. The one-name account
   check is evidence about a name on a site, never about a person: one name, a purpose, named sites, no batch, no schedule, no MCP tool.
6. AI-generation signals are evidence with a confidence, never a verdict.

## Stealth mode

`smbf.py check "<url>" --stealth` fetches the page with a headless Chromium that has a realistic browser
fingerprint (Scrapling StealthyFetcher), then a Chrome-TLS-impersonating client. It runs in a separate worker
interpreter (`SMBF_STEALTH_PYTHON`, see docs/osint-tools.md); if it is not there, a plain request is used and the
report says `stealth: off` with the reason. The report line looks like
`Fetch: stealth: on; backend: scrapling StealthyFetcher (patchright Chromium, headless)`. CAPTCHA solving is
switched off; a login, paywall or human-check page stays `BLOCKED_BY_SITE`. Every request is checked against the public-address
rule, but the browser resolves names itself, so a very short DNS-rebinding window remains in this mode (SECURITY.md); over MCP it is
switched on only by `SMBF_STEALTH=1` in the server's environment. Details: docs/ethics-and-limits.md.

## Commands

| Command | Does |
|---|---|
| `smbf.py check [url]` | one link or pasted text in, a draft report out (`--offline`, `--caption`, `--domains`, `--posts`, `--account`, `--media-meta`, `--stealth`, `--media FILE`, `--clip`, `--frames`, `--ocr`, `--speech`) |
| `smbf.py teardown <file or link>` / `--package DIR` / `rea <cmd>` | shot-by-shot video teardown (vendored rea-video, offline, opt-in, `--compare-with` for recycled footage); `check --teardown` does it inside a check |
| `smbf.py rating <handle or url> --public` | INFLUENCER RATING 0-100 (its own scale, risk) of a public account from public numbers: `--input` / `--x-user` offline, `--online` for Bluesky, Mastodon, YouTube (your own key); interpretive parts need two judges of different model families; `check --rating` adds it to a report (docs/influencer-rating.md) |
| `smbf.py modules` / `<module> [--text T \| --input FILE]` / `check --module NAMES \| --modules auto` | the optional modules (docs/modules.md): list them, run one on its own, or add them to a report; exit 0 OK, 2 no input, 3 skipped, blocked or failed |
| `smbf.py family <report.json>` | the `bf.verdict/1` block of a report (level, parts, findings, signals, limits) for the other tools of the family |
| `smbf.py media <file>` | exiftool metadata, C2PA manifest, optional frames, OCR and transcript of a local file |
| `smbf.py claims` | claim candidates with a type guess and injection hints |
| `smbf.py signals` | AI text, AI media, spam, bot, repost and coordination signals |
| `smbf.py domains <url or domain>` | RDAP, DNS, hosting and redirects of a linked domain |
| `smbf.py research init\|plan\|results\|search\|fetch\|add-text\|tag\|read\|evidence\|gaps\|stop\|next-round\|status --run DIR` | deep research: you plan, search and read; the engine stores, checks quotes, finds copies, counts gaps |
| `smbf.py gate --run DIR (--report note.md \| --report-json report.json) [--strict] [--strict-untagged]` | answer gate: failing sentences marked UNSUPPORTED (removed with `--strict`); `--strict-untagged` requires a citation or a tag on every sentence, without it an untagged, uncited sentence is not checked and only counted; `--judge-pack`, `--judge-a`, `--judge-b` for the entailment check |
| `smbf.py handle check --name N --site ID --purpose P --acknowledge-opt-in` / `sites` / `doctor` | one exact account name on a few named public sites; evidence for one claim, never a people search |
| `smbf.py read <source> ...` | public content as text: web, feed, github, youtube, wikipedia, wikidata, archive, mastodon, activitypub, bluesky, hackernews, doi |
| `smbf.py handles <handle> --opt-in --public` | public handle lookup through maigret |
| `smbf.py verify --spec claim.json` / `quote` | source independence, support, quote match |
| `smbf.py validate / level / render [--lang pl]` | schema rules, BULLSHIT LEVEL, markdown |
| `smbf.py judge-pack / cross-exam [--report R]` | double check by two judges from different model families; SINGLE_FAMILY or UNVERIFIED is stated, never hidden |
| `smbf.py mcp [--list]` | stdio MCP server (`pip install "smbf[mcp] @ git+https://github.com/GameOwerMedia/social-media-bullshit-firewall"`, `pip install ".[mcp]"` from a clone, or `uvx`); `--list` prints the tool names without the SDK |
| `smbf.py doctor [--require NAMES]` | which optional tools are present, whether stealth is available; with `--require exiftool,ffmpeg` it exits 1 when a named tool is missing |

## Install for your agent

The one-click table is at the top; [docs/install.md](docs/install.md) has the rest. By hand: copy or link `skills/social-media-bullshit-firewall/` into the agent's skills folder (Claude Code
`~/.claude/skills/`, Codex `~/.agents/skills/`, Cursor `.cursor/skills/`, Gemini CLI `~/.gemini/skills/`, Copilot
`.github/skills/`, Devin `.devin/skills/`). Agents that read `AGENTS.md` get the same workflow. Python 3.11+,
no required dependencies; every extra (exiftool, c2patool, yt-dlp, ffmpeg, rapidocr, faster-whisper, the stealth
venv, mcp) is optional and listed in docs/osint-tools.md. The video teardown needs the packages in
`requirements-teardown.txt` in the SMBF venv (docs/video-teardown.md).

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The suite has two groups that come from the research and reach modules and run in the same command: `tests/research` (145 tests: the 117 unittest
cases of the store, the research engine and the answer gate, plus 28 regression tests for the gaps listed above) and `tests/reach` (728 pytest tests, plus 2 that skip when a tool is not installed: the account-name rules, the readers, the fetcher, the User-Agent on the wire).
`python -m pytest -q tests/research tests/reach` runs just those; `python -m unittest discover -s tests/research` runs the first group
with unittest. The catch rate above comes from `python tests/research/catch_rate.py`.

The whole suite is 1904 tests (`python -m pytest --collect-only -q` prints the number); a test pins this sentence to the collected count.
On the Windows development machine every one passes except the skips (tests that need an optional tool, another operating system or a
symbolic-link right): 17 at the time of writing.

The unit tests are offline: the test setup makes sockets and DNS raise and clears `SMBF_*` variables, and the fixtures are
fictional. CI (GitHub Actions) runs them on Linux and Windows with Python 3.11 and 3.14, runs the two installers against the
checkout, asserts that `doctor` exits 1 when a required tool is missing, scans the history with gitleaks, and runs the vendored
video engine for real on a 23 KB stored video (offline, with its real dependencies).

What CI does **not** cover: macOS (the code is portable and `install.sh` is POSIX `sh`, but nothing runs there); the real network
and real sites (every fetch is tested against fakes, including the address checks; the live runs named in this README were done by hand once, from one address, and prove nothing about tomorrow); the real stealth browser, exiftool, c2patool,
yt-dlp, maigret and the model APIs of the judges; the full video teardown with its models (speech, voice split, OCR), which takes
minutes and needs model files; and whether verdicts are right (no accuracy figure is claimed).

## Limitations

Heuristics find obvious patterns only. A missing signal proves nothing, and a present one is a lead. Coordination
detection sees only the posts it is given. RDAP data can be redacted. No accuracy figure is claimed: the tests
show the code does what the method says, not how often verdicts are right. The answer gate's measured catch rate is an upper bound on its own author's fixtures (see above).

## Related

Sibling projects: AI Influencer Bullshit Firewall (AIBF), Fake News Bullshit Firewall (FNBF), Guru Bullshit Firewall (GBF, the source of the guru module) and
SPBF (ads and reviews in depth, called only when configured). Patterns taken from them are listed in NOTICE.md; the shared modules and their hashes are in
[docs/shared-rules.md](docs/shared-rules.md).

## Contact

Through GitHub only: [Issues](https://github.com/GameOwerMedia/social-media-bullshit-firewall/issues), and for security reports [private vulnerability reporting](https://github.com/GameOwerMedia/social-media-bullshit-firewall/security/advisories/new).

## License

Apache License 2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party notes in [NOTICE.md](NOTICE.md). The name "Social Media Bullshit Firewall", "SMBF" and the logo are not part of the license: forks must rename, see [TRADEMARKS.md](TRADEMARKS.md).
