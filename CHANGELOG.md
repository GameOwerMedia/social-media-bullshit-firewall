# Changelog

## Unreleased

- Optional tools are found through environment variables (one per tool, e.g. SMBF_MAIGRET, SMBF_EXIFTOOL, SMBF_STEALTH_PYTHON), SMBF_TOOLS_DIR or PATH; the machine-specific default paths were removed from the code.

- License: Apache License 2.0. Full LICENSE text, a short NOTICE (rea-video attribution), TRADEMARKS.md (name and logo stay with the author;
  forks rename), license fields in README, CITATION.cff, pyproject.toml and the plugin manifests.
- Double check for every agent: `smbf_crossexam` can call two judges from two different model families (anthropic, openai, google,
  xai, aimlapi, local Ollama or LM Studio; `SMBF_JUDGE_A` and `SMBF_JUDGE_B`, keys from the environment only) or take the host
  agent's own answer. Gate with SINGLE_FAMILY and UNVERIFIED, never a silent single judge; `cross_exam` block in the report
  (schema-checked, rendered), `cross-exam --report`, MCP tools `judge_pack` and `cross_exam`, `doctor` lists the judges without keys.
- Install in one command: `install.sh`, `install.ps1`, `uvx`, Claude Code plugin and marketplace, `gemini-extension.json`,
  `CLAUDE.md`, `GEMINI.md`, Cursor and Windsurf rules, Copilot instructions, MCP snippets and "Add to Cursor" and "Install in VS Code"
  links (docs/install.md), `smbf.py mcp --list`, a real stdio MCP smoke test.
- README for the public release: trailer, install table, double check.

- Influencer rating (`smbf_rating.py`, schema `smbf.rating/1`): INFLUENCER RATING 0-100 (risk) of a PUBLIC account, its own scale,
  never part of the BULLSHIT LEVEL. Eight parts (engagement vs size tier, follower growth anomalies, follow ratio, age and cadence,
  reposts, comments, fact-check history from local reports, AI content); every part names its source and retrieval date; no data
  is UNKNOWN, never zero; coverage below 40 gives no number. Interpretive parts count only when two judges of different model
  families agree (smbf_crossexam): VERIFIED, else SINGLE_FAMILY, UNVERIFIED or SPLIT. Online only through official public APIs
  (Bluesky AppView, Mastodon, YouTube Data API with the owner's key); Instagram, TikTok, Facebook, Threads, LinkedIn, X, Reddit and
  Social Blade are BLOCKED_BY_SITE without a request; X API public_metrics JSON from the agent's own tools is accepted.
  `smbf.py rating`, `check --rating`, MCP `influencer_rating`, report section "Influencer rating", docs/influencer-rating.md.

- Video teardown: rea-video (JuneYaooo, Apache-2.0, commit 70a0d5e) vendored in `vendor/rea-video` with its LICENSE, NOTICE and a
  list of our changes; offline by default, no ChatCut, no installer, no remake or capsule commands; online options behind
  `--teardown-allow-online` and the owner's yes. `smbf.py teardown`, `rea`, `check --teardown`, MCP `teardown_video`, report
  section "Video teardown (rea-video)", signals (AI media estimates capped, template montage, repeated shots, hook order,
  reused footage by perceptual hash), docs/video-teardown.md, requirements-teardown.txt.

- Real, opt-in stealth fetch (`--stealth`, `SMBF_STEALTH=1`): headless Chromium with a realistic fingerprint, Chrome-TLS-impersonating
  second tier, route guard, no cookies, no CAPTCHA solving; reports say "stealth: on" and the backend. The 0.1 text
  "stealth changes nothing" is gone.
- Media path (`smbf.py media`, `check --media/--clip/--frames/--ocr/--speech`): exiftool, c2patool, yt-dlp, ffmpeg,
  rapidocr, faster-whisper, all optional, all subprocesses.
- BULLSHIT LEVEL: AI text and AI media are separate named parts, up to 50 points each, strong signals only
  (combined confidence >= 0.60). Example level 831 -> 861. Signals carry a `modality`.
- WHOIS port-43 fallback when RDAP has no answer. MCP server supports mcp 2.x (`MCPServer`) and has an
  `analyze_media` tool.
- Test setup no longer copies the real environment into subprocess tests; tests never start the real browser.

## 0.1.0 (2026-12-09, local)

- Skeleton: report schema `smbf.report/1` and validator, BULLSHIT LEVEL 0-999 (`LEVEL_MAX = 999`) with named
  parts, markdown renderer (en, pl), claim candidates, signals (AI-generation evidence, spam, bot-like, repost,
  copypasta, cross-post, coordination), one-link ingestion with BLOCKED_BY_SITE and pasted-caption fallback,
  RDAP/DNS/hosting/redirect checks for linked domains, opt-in maigret adapter for public handles, source
  independence and quote checks, judge pack and two-family comparison, stdio MCP server.
- Offline test suite on fictional fixtures.
