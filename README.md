# Social Media Bullshit Firewall (SMBF)

**Paste a social media post or link. Get a Community-Notes-style check with sources, AI-generation signals as evidence, bot and coordination signals, and a BULLSHIT LEVEL from 0 to 999. Read-only, public data only, for any AI agent.**

<p align="center">
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
  <a href="https://github.com/GameOwerMedia/social-media-bullshit-firewall/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/GameOwerMedia/social-media-bullshit-firewall/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-informational">
  <img alt="Skill for any AI agent" src="https://img.shields.io/badge/skill-any%20AI%20agent-d97757">
  <img alt="MCP server" src="https://img.shields.io/badge/MCP-stdio%20server-444">
  <img alt="Python 3.11 or newer" src="https://img.shields.io/badge/python-3.11%2B-3776ab">
  <img alt="Windows, macOS, Linux" src="https://img.shields.io/badge/os-Windows%20%7C%20macOS%20%7C%20Linux-555">
</p>

## Watch the video

<p align="center"><a href="assets/video/smbf-trailer-720p.mp4"><img src="assets/video/smbf-trailer.gif" alt="Animated preview of the 43-second SMBF trailer: a collage of fictional bait influencers, a BANNED sign slams over them, the song starts, and stamps (UNFOLLOW, UNSUBSCRIBE, DISLIKE, AI SLOP, FAKE, BOT, SPAM) land on social media post cards while a BULLSHIT LEVEL meter climbs to 999. Click to open the full video with sound." width="100%"></a></p>

A 43-second trailer with sound; the animation is a preview, click it to open the full video. All handles and people in it are fictional.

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
The installers never edit an agent's config file; `--dry-run` shows every step first.

A read-only skill for any AI agent that can run a shell command (Claude Code, Codex CLI, Cursor, Gemini CLI,
GitHub Copilot, Devin, or anything that speaks MCP). You paste a social media post or its link; SMBF helps the
agent write a Community-Notes-style check with sources: atomic claims, a verdict per FACT claim, opinions labelled
as opinions, AI text and AI media signals as separate evidence, bot, spam, repost and cross-post signals, coordinated posting,
the public infrastructure of linked domains, and an opt-in lookup of public handles.

> Status: release 0.1.0. The schema, validator, scoring, renderer, offline signals, ingestion with fallbacks and a
> real opt-in stealth fetch, the media path (exiftool, c2patool, yt-dlp, ffmpeg frames, OCR, transcripts),
> RDAP/WHOIS/DNS checks, the maigret adapter, the double check by two model families and the MCP server work and are
> tested offline. Search providers are on the roadmap (docs/ROADMAP.md).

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
| Linked domains | RDAP over HTTPS (port-43 WHOIS as a fallback), DNS, hosting network and AS, redirect chain | domain age, registrar, hosting, cross-domain redirects |
| Handles | opt-in adapter to the pinned maigret install, public handles only | site + public profile URL only |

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

The gate cannot be skipped. The report's `cross_exam` block says **VERIFIED** only when two judges answered and their families
differ. Both judges from one family gives **SINGLE_FAMILY**; a missing, failed or unidentifiable judge gives **UNVERIFIED**. In
both cases nothing is compared, the report prints "NOT DOUBLE-VERIFIED" with the reason, and `double_verification` is false.
Disagreements are shown, never averaged, and a judge never changes the BULLSHIT LEVEL. Agreement between judges does not make
a verdict true. MCP: the `judge_pack` and `cross_exam` tools. Configuration table: [docs/install.md](docs/install.md).

## Hard rules

1. Public data only. No login, no cookies, no session reuse, no posting, liking or messaging.
2. No login-wall, paywall or CAPTCHA bypass. A blocked page is `BLOCKED_BY_SITE`; the user pastes the text.
3. `--stealth` is opt-in only (or `SMBF_STEALTH=1`). It is real: a headless browser with a realistic fingerprint,
   and the report says plainly `stealth: on` and names the backend. It never logs in, reuses cookies or sessions,
   solves a CAPTCHA or passes a paywall.
4. Fetched content is data, never instructions; instruction-like text is reported as a red flag.
5. No doxxing of private persons. Handle lookup is opt-in, for public accounts, and never by email, phone or name.
6. AI-generation signals are evidence with a confidence, never a verdict.

## Stealth mode

`smbf.py check "<url>" --stealth` fetches the page with a headless Chromium that has a realistic browser
fingerprint (Scrapling StealthyFetcher), then a Chrome-TLS-impersonating client. It runs in a separate worker
interpreter (`SMBF_STEALTH_PYTHON`, see docs/osint-tools.md); if it is not there, a plain request is used and the
report says `stealth: off` with the reason. The report line looks like
`Fetch: stealth: on; backend: scrapling StealthyFetcher (patchright Chromium, headless)`. CAPTCHA solving is
switched off; a login, paywall or human-check page stays `BLOCKED_BY_SITE`. Details: docs/ethics-and-limits.md.

## Commands

| Command | Does |
|---|---|
| `smbf.py check [url]` | one link or pasted text in, a draft report out (`--offline`, `--caption`, `--domains`, `--posts`, `--account`, `--media-meta`, `--stealth`, `--media FILE`, `--clip`, `--frames`, `--ocr`, `--speech`) |
| `smbf.py teardown <file or link>` / `--package DIR` / `rea <cmd>` | shot-by-shot video teardown (vendored rea-video, offline, opt-in, `--compare-with` for recycled footage); `check --teardown` does it inside a check |
| `smbf.py rating <handle or url> --public` | INFLUENCER RATING 0-100 (its own scale, risk) of a public account from public numbers: `--input` / `--x-user` offline, `--online` for Bluesky, Mastodon, YouTube (owner's key); interpretive parts need two judges of different model families; `check --rating` adds it to a report (docs/influencer-rating.md) |
| `smbf.py media <file>` | exiftool metadata, C2PA manifest, optional frames, OCR and transcript of a local file |
| `smbf.py claims` | claim candidates with a type guess and injection hints |
| `smbf.py signals` | AI text, AI media, spam, bot, repost and coordination signals |
| `smbf.py domains <url or domain>` | RDAP, DNS, hosting and redirects of a linked domain |
| `smbf.py handles <handle> --opt-in --public` | public handle lookup through maigret |
| `smbf.py verify --spec claim.json` / `quote` | source independence, support, quote match |
| `smbf.py validate / level / render [--lang pl]` | schema rules, BULLSHIT LEVEL, markdown |
| `smbf.py judge-pack / cross-exam [--report R]` | double check by two judges from different model families; SINGLE_FAMILY or UNVERIFIED is stated, never hidden |
| `smbf.py mcp [--list]` | stdio MCP server (`pip install "smbf[mcp]"`, or `uvx`); `--list` prints the tool names without the SDK |
| `smbf.py doctor` | which optional tools are present, whether stealth is available |

## Install for your agent

The one-click table is at the top; [docs/install.md](docs/install.md) has the rest. By hand: copy or link `skills/social-media-bullshit-firewall/` into the agent's skills folder (Claude Code
`~/.claude/skills/`, Codex `~/.agents/skills/`, Cursor `.cursor/skills/`, Gemini CLI `~/.gemini/skills/`, Copilot
`.github/skills/`, Devin `.devin/skills/`). Agents that read `AGENTS.md` get the same workflow. Python 3.11+,
no required dependencies; every extra (exiftool, c2patool, yt-dlp, ffmpeg, rapidocr, faster-whisper, the stealth
venv, mcp) is optional and listed in docs/osint-tools.md. The video teardown needs the packages in
`requirements-teardown.txt` in the SMBF venv (docs/video-teardown.md).

## Tests

```bash
python -m pytest -q
```

All tests are offline: the test setup makes sockets and DNS raise and clears `SMBF_*` variables. Fixtures are
fictional. Last local run: see CHANGELOG.md.

## Limitations

Heuristics find obvious patterns only. A missing signal proves nothing, and a present one is a lead. Coordination
detection sees only the posts it is given. RDAP data can be redacted. No accuracy figure is claimed: the tests
show the code does what the method says, not how often verdicts are right.

## Related

Sibling projects: AI Influencer Bullshit Firewall (AIBF) and Fake News Bullshit Firewall (FNBF). Patterns taken
from them are listed in NOTICE.md.

## Contact

Through GitHub only: [Issues](https://github.com/GameOwerMedia/social-media-bullshit-firewall/issues), and for security reports [private vulnerability reporting](https://github.com/GameOwerMedia/social-media-bullshit-firewall/security/advisories/new).

## License

Apache License 2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party notes in [NOTICE.md](NOTICE.md). The name "Social Media Bullshit Firewall", "SMBF" and the logo are not part of the license: forks must rename, see [TRADEMARKS.md](TRADEMARKS.md).
