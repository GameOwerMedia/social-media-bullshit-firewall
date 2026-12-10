# SMBF design

## Goal

Give any AI agent a careful, auditable procedure for checking a social media post: what it claims, what the
sources say, whether the content shows signs of machine generation, whether the accounts behave like bots or
spam, whether the text or link is spread in a coordinated way, and what is behind the domains it links to. The
output is a Community-Notes-style report with sources, plus a BULLSHIT LEVEL from 0 to 999 that summarises it
as a meme, never as the verdict.

## Division of labour

| Agent (follows SKILL.md) | Engine (scripts/, standard library) |
|---|---|
| decides final claims, types and centrality | proposes claim candidates and type guesses |
| researches primary sources and fact-checkers | counts independent origins, checks numbers, support and quotes |
| writes verdicts, confidence and rationale | validates the report against the verdict-scale rules |
| reads signals and decides what they mean | computes AI text, AI media, spam, bot, repost and coordination signals |
| asks the user before a handle lookup | runs the opt-in maigret adapter and keeps only site + URL |
| answers in the user's language | renders report.md (en or pl) and the BULLSHIT LEVEL |

## Pipeline

`intake -> claims -> research -> verdict -> accounts and spread -> linked domains -> (opt-in) handles -> report`

1. **Intake** (`smbf_ingest.py`): pasted text wins offline; otherwise one plain GET with redirects followed by
   hand (http(s) only, private/loopback/link-local hosts refused on every hop, 5 hops, 5 MB). Login, paywall,
   subscription or human-check pages give BLOCKED_BY_SITE, and the pasted caption is used if given. `--stealth`
   is opt-in and real (section "Stealth mode"); the report states `stealth: on` or `stealth: off` and the backend.
2. **Claims** (`smbf_claims.py`): sentence split; FACT, OPINION, PREDICTION, SATIRE, QUESTION guesses;
   checkable parts; injection hints.
3. **Research** (agent) with `smbf_verify.py`: canonical URLs, origin clustering (same URL, publisher or
   near-copy text count once), number normalisation (14T = 14 trillion), mechanical support, quote matching.
4. **Verdict** (agent), validated by `smbf_schema.py`.
5. **Accounts and spread** (`smbf_signals.py`): BOT_LIKE from public profile numbers; SPAM from bait,
   shorteners and hashtag stuffing; REPOST, COPYPASTA and CROSS_POST from near-duplicate text (4-word shingles,
   Jaccard >= 0.7); COORDINATED_TEXT and COORDINATED_LINK when 3+ accounts post the same within 6 hours.
6. **Linked domains** (`smbf_domains.py`): RDAP over HTTPS through rdap.org (registrar, registration date,
   name servers), DNS A/AAAA, RDAP for the hosting network (name, organisation, country, origin AS where the
   registry gives it), the redirect chain (HEAD, hop by hop). **A poster's IP address is not public, and SMBF
   does not try to obtain it**: no tracking links, no pixels, no lures, no requests for account data.
7. **Handles** (`smbf_handles.py`): opt-in, public accounts only, handles only; calls the audited maigret
   wrapper (`SMBF_MAIGRET`) at below-normal priority without a window; keeps only site and URL.
8. **Report** (`smbf_render.py`, `smbf_score.py`): report.json + report.md, "BULLSHIT LEVEL: N / 999" and the
   line that it is a meme scale, not a verdict.

Optional: `smbf_crossexam.py` is the double check by two judges from two different model families, the same for every agent.
A judge is the host agent (it answers the judge pack and declares its family), a saved answer, or a model configured in the
environment (anthropic, openai, google, xai, aimlapi, local; keys from the environment only, scrubbed from every error, never in
a report). The gate has three outcomes and a report cannot claim a double check without it: VERIFIED (two judges answered, two families), SINGLE_FAMILY (one
family twice: nothing is sent or compared) and UNVERIFIED (a judge is missing, failed or has an unknown family). Only VERIFIED sets
`double_verification: true`; the schema rejects a block that pretends. The families are declared or inferred from model names, not
authenticated: a judge that misstates its family is not detected. Disagreements are flagged, never averaged, and a judge
never changes the BULLSHIT LEVEL. `smbf_mcp.py` exposes the tools (including `judge_pack` and `cross_exam`) over stdio MCP.
Install paths for each agent: docs/install.md.

## Scoring module

`smbf_score.py`, `LEVEL_MAX = 999`. Parts and weights (the five maxima sum to 1100, the total is capped at 999):

| Part | Weight | Input |
|---|---|---|
| claims | 700 | researched FACT claims: verdict points (FNBF scale) + 100 per manipulation code (max 300), weighted by centrality |
| account | 150 | strongest account-signal confidence |
| coordination | 150 | strongest coordination confidence |
| ai_text | up to 50 | AI-generation signals of the text, scored on their own; only strong ones (combined confidence >= 0.60) add points |
| ai_media | up to 50 | AI-generation signals of images, video and audio, scored on their own; same rule |

Details and the open decisions are in docs/verdict-scale.md.

## Report format

`smbf.report/1` (docs/report-template.md). The validator rejects: a verdict on a non-FACT claim, NOT_A_CLAIM on
a FACT claim, a decisive verdict without evidence, HIGH confidence without a primary source or two origins, an
AI signal without a confidence, without a modality (text or media), with a verdict/label field, a `fetch` entry that does not say plainly whether stealth was on, any field that would hold a poster's IP, and a
handle lookup that is not opt-in and public.

## Stealth mode

Stealth is opt-in and real: with `--stealth` (or `SMBF_STEALTH=1`) the page is fetched by a headless Chromium with a realistic browser fingerprint (Scrapling StealthyFetcher), with a Chrome-TLS-impersonating client as the second tier. The report says plainly `stealth: on` and names the backend; without the flag it says `stealth: off`. It never logs in, reuses cookies or sessions, solves a CAPTCHA or passes a paywall: a wall stays BLOCKED_BY_SITE.

How it works (`smbf_stealth.py`):

- The engine stays standard-library only. The fetch runs in a worker subprocess under a separate interpreter that
  has Scrapling (`SMBF_STEALTH_PYTHON`), started hidden at below-normal
  priority with a hard timeout; on timeout the whole process tree is killed by PID.
- Tier 1: StealthyFetcher (patchright Chromium, headless, canvas noise, WebRTC blocked). Tier 2: Fetcher with
  curl_cffi Chrome TLS impersonation and realistic headers. The report names the one that served the page.
- `solve_cloudflare` is False. AIBF's path solves Cloudflare/Turnstile challenges; SMBF does not, because solving a
  human check is a bypass (NOTICE.md).
- Every browser request goes through a route guard: only public http(s) hosts, no private, loopback or link-local
  addresses, no other schemes; the final URL is checked again. No cookies, no profile, no session reuse.
- If the backend is missing or fails, a plain request is used and the report says
  `stealth: off` with the reason (requested, backend unavailable).
- A login, paywall, subscription or human-check page is BLOCKED_BY_SITE with or without stealth.

## Media path

`smbf_media.py` (command `smbf.py media <file>` or `check --media FILE`): exiftool metadata (`-json -G1`), c2patool
manifest, and optionally `--clip` (yt-dlp, public clip, no cookies), `--frames` (ffmpeg scene frames), `--ocr` (rapidocr) and `--speech`
(faster-whisper, model must be cached). Every tool is optional and called as a subprocess (exiftool is GPL/Perl
Artistic: called, never linked). A missing tool is noted in the report and the rest continues. Signals are
evidence with a confidence: a generator named in metadata or a C2PA "created by AI" action is strong; no C2PA
manifest is a weak 0.2 corroboration, because most real photos have none. OCR, transcripts and metadata are
untrusted data.

## Video teardown

`scripts/smbf_teardown.py` runs the vendored rea-video (`vendor/rea-video`, Apache-2.0, commit 70a0d5e, modified only to gate
everything that is not offline) as a subprocess in the SMBF venv, below-normal priority, hard timeout, whitelisted environment.
Its `breakdown.json` is parsed into the `video_teardown` object of the report (schema check in `smbf_schema.py`, section in
`smbf_render.py`). Evidence only: signals with a confidence; capped AI media estimates feed the existing AI media part, the
other signals add no points (docs/verdict-scale.md). Off by default (minutes of CPU); `--teardown` and `smbf.py teardown`
turn it on. A missing venv or ffmpeg gives status SKIPPED. Details: docs/video-teardown.md.

## WHOIS fallback

RDAP over HTTPS is first. When RDAP has no answer (some country TLDs), `smbf_domains.py` asks IANA over port 43 which
WHOIS server answers for the TLD, checks that host is public, and keeps only registrar, registration and expiry
dates and name servers. Personal fields in a WHOIS answer are never copied.

## Safety properties

- No login, cookies, sessions, posting, CAPTCHA solving or paywall bypass anywhere in the code, with or without --stealth.
- Tests never start the real browser or tools: the test setup points the stealth interpreter at a missing path.
- Network code: http(s) only, every hop checked, response size capped, no redirects followed automatically.
- Tests are offline (sockets and DNS raise in the test setup) and use fictional fixtures.
- Nothing is imported from AIBF or FNBF; adapted patterns are listed in NOTICE.md.

## Decisions

Decided on 2026-12-09:

- AI text and AI media are scored separately, up to 50 points each, only for strong signals (docs/verdict-scale.md).
- SMBF keeps its own copy of the claim schema (no shared schema with FNBF).
- Stealth is a real, documented, opt-in mode (this document, ethics-and-limits.md).
- The media tools (exiftool, c2patool, yt-dlp, ffmpeg, rapidocr, faster-whisper) are installed and wired in.

## Open decisions

1. Weights of claims, account signals and coordination (700/150/150 are starting values).
2. Detection thresholds (coordination: 3+ accounts within 6 h, Jaccard >= 0.7; bot-like: 72+ posts a day, ...).
3. The strong threshold for AI parts (0.60) and whether a valid C2PA "created by AI" manifest alone should count.
