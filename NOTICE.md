# NOTICE

Social Media Bullshit Firewall (SMBF), Copyright 2026 OverJK, Apache License 2.0 (see LICENSE and the short NOTICE). Name and logo: see TRADEMARKS.md.

SMBF imports no code from its sibling projects. Patterns were read from local read-only copies and re-written
or adapted here. Each one is listed with its source path.

## AI Influencer Bullshit Firewall (AIBF)

Source: https://github.com/GameOwerMedia/ai-influencer-bullshit-firewall (same author), read only.

| Pattern | AIBF source | SMBF file |
|---|---|---|
| One script with subcommands, report.json next to report.md, state in a home folder | `scripts/aibf.py`, `scripts/aibf_trace.py` | `scripts/smbf.py` |
| One-link ingestion with fallbacks, BLOCKED_BY_SITE, pasted caption, `--stealth` opt-in | `scripts/aibf_trace.py`, README "Page-text backends" | `scripts/smbf_ingest.py` |
| Stealth fetch with Scrapling's StealthyFetcher (headless, network idle), opt-in only | `skills/ai-influencer-bullshit-firewall/scripts/aibf_trace.py` (the StealthyFetcher path) | `scripts/smbf_stealth.py` (re-written; runs in a worker subprocess) |
| Media path: public clip, frames, OCR, transcript as optional steps | `scripts/aibf_trace.py` (yt-dlp, ffmpeg, rapidocr, faster-whisper steps) | `scripts/smbf_media.py` (re-written; adds exiftool and c2patool) |
| BULLSHIT LEVEL built from named parts with evidence (AIBF scale 0-9999; SMBF uses 0-999) | `aibf_trace.bullshit_level`, `render_markdown` | `scripts/smbf_score.py`, `scripts/smbf_render.py` |
| Source independence and citation support (method; AIBF credits jordan-gibbs/hyperresearch, MIT) | `scripts/aibf_verify.py` | `scripts/smbf_verify.py` (smaller re-implementation) |
| Cross-examination by two judges from different model families, provider settings from the environment, family gate, host judge pack, never averaged | `scripts/aibf_crossexam.py` | `scripts/smbf_crossexam.py` (re-written, one blind round, no rebuttal; adds the `aimlapi` provider and the explicit SINGLE_FAMILY and UNVERIFIED outcomes) |
| Install paths per agent (skill folders, MCP snippets) and the installer options | README "Install for your agent" | `install.sh`, `install.ps1`, `docs/install.md` |
| README video block: animated preview linking to the MP4 files, poster frame | README "Watch the video", `assets/video/` | `README.md`, `assets/video/` |
| stdio MCP server with an optional SDK, stdout reserved for JSON-RPC | `scripts/aibf_mcp.py` | `scripts/smbf_mcp.py` |
| AGENTS.md and SKILL.md layout, .claude-plugin files, CITATION.cff, offline tests with isolated state | repository root, `tests/conftest.py` | same places |
| Contributing guide and Code of Conduct (Contributor Covenant 2.1 summary) | `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` | `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` (adapted) |

**Deviation from AIBF in the stealth path.** AIBF calls `StealthyFetcher.fetch(..., solve_cloudflare=True)`, which
solves Cloudflare/Turnstile challenges. SMBF sets `solve_cloudflare=False`: solving a human check is a bypass, and
SMBF never bypasses a login, paywall or CAPTCHA. SMBF also adds a route guard (public http(s) hosts only), keeps no
cookies or profile, and states "stealth: on" and the backend in every report.

## Fake News Bullshit Firewall (FNBF)

Source: a sibling project of the same author (not published yet), read only.

| Pattern | FNBF source | SMBF file |
|---|---|---|
| Claim types FACT, OPINION, PREDICTION, SATIRE, QUESTION; NOT_A_CLAIM for non-FACT; verdict list and confidence rules | `docs/verdict-scale.md`, `scripts/fnbf_schema.py` | `docs/verdict-scale.md`, `scripts/smbf_schema.py` |
| Per-verdict points and +100 per manipulation flag (max 300), weighted by centrality | `docs/verdict-scale.md` | `scripts/smbf_score.py` (claims part) |
| Report field layout and rendered layout | `docs/report-template.md` | `docs/report-template.md` |
| Quote check (exact, normalised, near, fragments) | `scripts/fnbf_verify.py` | `scripts/smbf_verify.py` |
| Claim candidates with type guesses and injection hints | `scripts/fnbf_claims.py` | `scripts/smbf_claims.py` |

## Influencer rating: patterns and data sources

- The two-judge rule for interpretive parts reuses SMBF's own `smbf_crossexam.py` (itself a re-implementation of the AIBF
  cross-examination pattern, see above); no code is imported from AIBF.
- Typical engagement rates per account size are rough starting values from public industry benchmarks (nano, micro, mid, macro
  tiers); no data set is copied.
- Data comes only from official public APIs under their terms: Bluesky public AppView (`public.api.bsky.app`), Mastodon instance
  APIs, YouTube Data API v3 (the owner's key). X API v2 `public_metrics` is read by the agent's own tools, not by SMBF.
- Social Blade data copied by hand into a follower history must credit Social Blade with a link, as its terms ask; SMBF never
  crawls Social Blade. Third-party audit results (for example HypeAuditor, Modash) are recorded by a person, shown and not scored.

## rea-video (vendored)

Source: https://github.com/JuneYaooo/rea-video by JuneYaooo, Apache License 2.0, audited commit
`70a0d5ea314329a617d493ab5b4c9eddcdd1365c` (70a0d5e). A copy of the Python package is **included** (vendored) in
`skills/social-media-bullshit-firewall/vendor/rea-video/` with the author's `LICENSE` and `NOTICE` unchanged. This is the one
place where SMBF contains code from somebody else; that directory stays Apache-2.0, the rest of SMBF is Apache-2.0 as well.

Modified for SMBF on 2026-12-09 (Apache-2.0 section 4b): an offline gate (`_offline.py`) was added, `util.py`,
`vlm.py` and `gemini.py` refuse downloads and model calls unless online is explicitly allowed, and `cli.py` lost the remake,
capsule, plan, drive, eval, models, correct, prefs and memory commands and gates `--vlm` and `--env-file`. Every changed file
carries a notice on its first line and is listed in `vendor/rea-video/MODIFICATIONS.md`. Not included: the ChatCut part (the
author's sponsor), the vendor installer, the Capsule Cinema bridge, tests, docs and i18n of the upstream repository.
The SMBF adapter is `scripts/smbf_teardown.py`; see docs/video-teardown.md. The pin is not updated without a new audit.

## External programs (called, not included)

- onnxruntime (MIT), opencv-python-headless (Apache-2.0), numpy (BSD-3-Clause), Pillow (HPND), PyYAML (MIT), videomd (see its
  package) and rapidocr (Apache-2.0): installed in the SMBF venv for the video teardown, not part of this repository.
  The cached models used by rea-video (UVR MDX-Net, BandIt v2, YuNet) are not part of this repository either.

- maigret 0.6.7 (soxoj/maigret, MIT), a pinned install, called through its wrapper only.
- exiftool 13.67 (Phil Harvey, Perl Artistic or GPL), called as a subprocess only, never linked or bundled here.
- c2patool 0.27.23 (contentauth/c2pa-rs, MIT or Apache-2.0), called as a subprocess.
- yt-dlp (Unlicense), ffmpeg (LGPL/GPL build), called as subprocesses.
- rapidocr (Apache-2.0) and faster-whisper (MIT), optional Python packages.
- Scrapling (BSD-3-Clause), patchright and playwright (Apache-2.0), curl_cffi (MIT), browserforge: installed in a
  separate venv and used only by the stealth worker; not part of this repository.
- mcp (Python SDK, MIT), optional.
- gitleaks 8.30.1 (MIT), used by CI and the local secret scan.
