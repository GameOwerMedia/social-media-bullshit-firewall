# NOTICE

Social Media Bullshit Firewall (SMBF), Copyright 2026 OverJK, Apache License 2.0 (see LICENSE and the short NOTICE). Name and logo: see TRADEMARKS.md.

SMBF imports no code from its sibling projects at run time (the tests check it). Their public repositories were read, and patterns were re-written or
adapted here. Each one is listed with its source path. The one exception is the shared module source of the family (below): three
modules written once for the whole Bullshit Firewall family and copied, under a repository prefix, into each tool.

## AI Influencer Bullshit Firewall (AIBF)

Source: https://github.com/GameOwerMedia/ai-influencer-bullshit-firewall (same author), read only.

| Pattern | AIBF source | SMBF file |
|---|---|---|
| One script with subcommands, report.json next to report.md, state in a home folder | `scripts/aibf.py`, `scripts/aibf_trace.py` | `scripts/smbf.py` |
| One-link ingestion with fallbacks, BLOCKED_BY_SITE, pasted caption, `--stealth` opt-in | `scripts/aibf_trace.py`, README "Page-text backends" | `scripts/smbf_ingest.py` |
| Stealth fetch with Scrapling's StealthyFetcher (headless, network idle), opt-in only | `skills/ai-influencer-bullshit-firewall/scripts/aibf_trace.py` (the StealthyFetcher path) | `scripts/smbf_stealth.py` (re-written; runs in a worker subprocess) |
| Media path: public clip, frames, OCR, transcript as optional steps | `scripts/aibf_trace.py` (yt-dlp, ffmpeg, rapidocr, faster-whisper steps) | `scripts/smbf_media.py` (re-written; adds exiftool and c2patool) |
| BULLSHIT LEVEL built from named parts with evidence (the whole family uses the scale 0-999) | `aibf_trace.bullshit_level`, `render_markdown` | `scripts/smbf_score.py`, `scripts/smbf_render.py` |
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

## Shared modules of the family (guru, trend, deepfake)

Source: the family's `shared/modules` folder (one home for all tools, copied with `copy_to_repo.py`; versions and sha256 in
`docs/shared-rules.md`). The three modules, their rule packs and their tests are the same files in every tool of the family, the
repository prefix aside.

| Module | Origin | SMBF files |
|---|---|---|
| guru (courses, coaches, money claims, funnels, testimonials, local block list) | Guru Bullshit Firewall (GBF, same author), read only, commit 7f27e308; the money-claims pack, the funnel and testimonial rules and the block-list export format are kept byte for byte | `scripts/smbf_guru*.py`, `scripts/rules/money-claims.json`, `funnel.json`, `testimonials.json`, `tests/test_guru*.py` |
| trend (is a topic pushed) | written for the family, rules `trend.json` | `scripts/smbf_trend.py`, `scripts/rules/trend.json` |
| deepfake (skeleton) | written for the family; detects nothing and says so | `scripts/smbf_deepfake.py` |

The modules money, career, ads, reviews, catfish, youtube and the dormant SPBF call are SMBF's own (`scripts/smbf_mod_*.py`, `rules/catfish.json`).

## Fake News Bullshit Firewall (FNBF)

Source: https://github.com/GameOwerMedia/fake-news-bullshit-firewall (same author), read only.

| Pattern | FNBF source | SMBF file |
|---|---|---|
| Claim types FACT, OPINION, PREDICTION, SATIRE, QUESTION; NOT_A_CLAIM for non-FACT; verdict list and confidence rules | `docs/verdict-scale.md`, `scripts/fnbf_schema.py` | `docs/verdict-scale.md`, `scripts/smbf_schema.py` |
| Per-verdict points and +100 per manipulation flag (max 300), weighted by centrality | `docs/verdict-scale.md` | `scripts/smbf_score.py` (claims part) |
| Report field layout and rendered layout | `docs/report-template.md` | `docs/report-template.md` |
| Quote check (exact, normalised, near, fragments) | `scripts/fnbf_verify.py` | `scripts/smbf_verify.py` |
| Claim candidates with type guesses and injection hints | `scripts/fnbf_claims.py` | `scripts/smbf_claims.py` |

## Ideas credited for the research, name-check and reader modules (no code or data copied)

SMBF 0.3.0 added a research engine with an answer gate, an opt-in one-name account check and a set of public readers. They are
written for this repository from the ground up; each idea below was read, not copied, and no file, rule list or line of code
from these projects is included:

- sherlock-project/sherlock (MIT): the idea that "does this exact username exist on this site" can be asked with one request
  per site and a site-specific "not found" marker. Our rules are our own observation of each site, one by one, on 2026-12-10;
  we did not take or convert its data file, and the check adds guardrails that project does not have (one name, a purpose,
  named sites, no batch, no schedule).
- Panniantong/Agent-Reach (MIT): the idea of giving an agent one uniform reader for many public platforms and reporting which
  platform could be read and which could not. Our readers, status codes and untrusted-content blocks are our own.

Other ideas (a claim-by-claim check of an answer against its quoted sources, independent-origin counting, stopping rules for
research) follow the pattern already credited for AIBF and FNBF above; they are our own code.

## Influencer rating: patterns and data sources

- The two-judge rule for interpretive parts reuses SMBF's own `smbf_crossexam.py` (itself a re-implementation of the AIBF
  cross-examination pattern, see above); no code is imported from AIBF.
- Typical engagement rates per account size are rough starting values from public industry benchmarks (nano, micro, mid, macro
  tiers); no data set is copied.
- Data comes only from official public APIs under their terms: Bluesky public AppView (`public.api.bsky.app`), Mastodon instance
  APIs, YouTube Data API v3 (the user's own key). X API v2 `public_metrics` is read by the agent's own tools, not by SMBF.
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

## Models the video teardown can fetch (referenced, never bundled)

No model file is part of this repository or of any release. The video teardown runs offline by default and uses a model only
when you put the file in the folder you chose (`SMBF_TEARDOWN_MODELS`); the module downloads one only after
`--teardown-allow-online` for that job. Each model has its own licence, and some are not free for commercial use or need
attribution or share-alike, so read the licence before you use a model, and do not assume SMBF's Apache-2.0 covers it.
The table says what was read on 2026-12-10 (the licence page or model card named in the last column was opened);
"not checked" means it was not opened and nothing is claimed.

| Model (used for) | Licence of the file or card | Where it was read |
|---|---|---|
| `UVR-MDX-NET-Inst_HQ_3.onnx` (voice and music split) | MIT, with a request to credit UVR; the hosting repository `TRvlvr/model_repo` has no licence file of its own | Ultimate Vocal Remover README, section "License" (github.com/Anjok07/ultimatevocalremovergui) |
| `bandit-v2-multi.onnx` (BandIt v2, speech, music and effects split) | **CC BY-SA 4.0**: attribution and share-alike; the ONNX file is a third-party conversion of the Zenodo checkpoint | release notes `separator-models-v1` of github.com/xuankhanh/MediaDownloader and Zenodo record 12701995 |
| `face_detection_yunet_2023mar.onnx` (face count) | MIT (the model folder's LICENSE) | github.com/opencv/opencv_zoo, `models/face_detection_yunet/LICENSE` |
| SenseVoice small, int8 sherpa-onnx conversion (speech to text) | FunASR Model Open Source License Agreement (model-name and attribution requirements; the official weights allow commercial use under it). The conversion's own card: not checked | github.com/FunAudioLLM/SenseVoice README, "License"; Hugging Face card FunAudioLLM/SenseVoiceSmall (`license: other`) |
| Silero VAD (voice activity) | MIT | github.com/snakers4/silero-vad, LICENSE |
| pyannote segmentation 3.0, sherpa-onnx conversion (speaker turns) | MIT for the original model; the conversion's card: not checked | Hugging Face card pyannote/segmentation-3.0 |
| 3D-Speaker CAM++ (speaker embeddings) | code Apache-2.0; the weights' own card: not checked | github.com/3DSpeaker/3D-Speaker README, "License" |
| Vosk small streaming Bengali, sherpa-onnx conversion (optional `--asr-lang bn`) | Apache-2.0 | Hugging Face card alphacep/vosk-model-small-streaming-bn |
| PP-OCR text recognition models (RapidOCR, PaddleOCR) | Apache-2.0, converted ONNX files under the same terms | github.com/RapidAI/RapidOCR README, "License" and github.com/PaddlePaddle/PaddleOCR |
| Whisper models through faster-whisper (`--speech`) | MIT | Hugging Face card Systran/faster-whisper-base |

The vendored package also ships a text catalogue of many other models (video generators, segmenters, separators, speech
recognisers such as Wan, HunyuanVideo, SAM 2, demucs and whisperX) in `vendor/rea-video/rea_video/capabilities/`. It is
documentation data: SMBF does not call, download or run any model named there, and their licences (several are
non-commercial) were **not checked**.

## External programs (called, not included)

- onnxruntime (MIT), opencv-python-headless (Apache-2.0), numpy (BSD-3-Clause), Pillow (HPND), PyYAML (MIT), videomd (see its
  package) and rapidocr (Apache-2.0): installed in the SMBF venv for the video teardown, not part of this repository.
  The cached models used by rea-video are not part of this repository either; see the table above.

- maigret (soxoj/maigret, MIT), any install you point `SMBF_MAIGRET` at (0.6.7 was the version tested), called as a subprocess only.
- exiftool 13.67 (Phil Harvey, Perl Artistic or GPL), called as a subprocess only, never linked or bundled here.
- c2patool 0.27.23 (contentauth/c2pa-rs, MIT or Apache-2.0), called as a subprocess.
- yt-dlp (Unlicense), ffmpeg (LGPL/GPL build), called as subprocesses.
- rapidocr (Apache-2.0) and faster-whisper (MIT), optional Python packages.
- Scrapling (BSD-3-Clause), patchright and playwright (Apache-2.0), curl_cffi (MIT), browserforge: installed in a
  separate venv and used only by the stealth worker; not part of this repository.
- mcp (Python SDK, MIT), optional.
- gitleaks 8.30.1 (MIT), used by CI and the local secret scan.
