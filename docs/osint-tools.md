# Optional tools

SMBF's engine is the Python standard library and needs nothing else. Every tool below is optional, is called as a program (never
linked or imported), and is never installed by SMBF itself. A missing tool is reported by `smbf.py doctor` and the step ends as
`SKIPPED` or is noted in the report; nothing else stops. API keys: only environment variable NAMES are listed here; values never go
into this repository, a report or a log. Each tool is found through its environment variable first, then `SMBF_TOOLS_DIR`, then `PATH` (see "Where SMBF looks for tools" below). SMBF has no built-in path of any computer.

| Tool | Version tested | How SMBF uses it | License | Env var names |
|---|---|---|---|---|
| [maigret](https://github.com/soxoj/maigret) | 0.6.7 | `smbf.py handles <handle> --opt-in --public` runs it with `--json simple --folderoutput <tmp> --no-color --no-progressbar --top-sites N` or `--site X`, through a wrapper that refuses `--ai`, `--web`, cookies, `--db`, `--force-update`, Cloudflare bypass and neo4j. Public handles only | MIT | `SMBF_MAIGRET` (path to the wrapper), `SMBF_HANDLES` (opt-in) |
| OsintHunter | 1.1.0 | not called by SMBF. Its `email_accounts` module (account enumeration through login and sign-up endpoints) is excluded | MIT | - |
| [exiftool](https://exiftool.org) | 13.67 | `exiftool -json -G1 -a -u <file>`; metadata fields become media signals. Use the official build and check its published checksum | Perl Artistic or GPL (dual); subprocess only | `SMBF_EXIFTOOL` |
| [c2patool](https://github.com/contentauth/c2pa-rs) | 0.27.23 | `c2patool <file>`; Content Credentials manifest as JSON; "no manifest" is a weak 0.2 corroboration. Use an official release and check its digest. Its sample test key is not used | MIT or Apache-2.0 | `SMBF_C2PATOOL` |
| [Scrapling](https://github.com/D4Vinci/Scrapling) in its own virtualenv (stealth) | scrapling 0.5.3, patchright 1.64.4, playwright 1.65.3, curl_cffi 0.17.1, browserforge 1.2.4 | worker for `--stealth` (smbf_stealth.py): StealthyFetcher, then Fetcher with Chrome TLS impersonation. A separate venv keeps a shared Playwright untouched | BSD-3-Clause (Scrapling); Apache-2.0 (playwright, patchright); MIT (curl_cffi) | `SMBF_STEALTH_PYTHON` (the venv's interpreter), `SMBF_STEALTH` (opt-in), `PLAYWRIGHT_BROWSERS_PATH` (set for the worker) |
| Video teardown venv (rea-video, vendored) | numpy 2.5.5, opencv-python-headless 4.14.x, onnxruntime 1.32.0, Pillow 13.0.0, PyYAML 6.0.4, videomd 1.2.0, rapidocr 3.10.1 | `smbf.py teardown`, `smbf.py rea`, `check --teardown`: shot-by-shot teardown, offline; the subprocess gets a whitelisted environment and runs at below-normal priority. Engine: rea-video (JuneYaooo) vendored at 70a0d5e, see docs/video-teardown.md and `requirements-teardown.txt` | Apache-2.0 (rea-video, onnxruntime, opencv, rapidocr); BSD-3-Clause (numpy); HPND (Pillow); MIT (PyYAML) | `SMBF_TEARDOWN_PYTHON`, `SMBF_TEARDOWN_MODELS`, `SMBF_TEARDOWN_HOME`; the online switch exists only as the CLI flag `--teardown-allow-online` |
| mcp (Python SDK) | 2.3.0 | `smbf.py mcp` (uses `MCPServer`; falls back to FastMCP for 1.x); `smbf.py mcp --list` needs no SDK | MIT | - |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | 2026.08.19 | `check --clip`: public clip and subtitles, `--ignore-config`, no cookies, 200 MB cap | Unlicense | `SMBF_YTDLP` |
| gallery-dl | 1.32.18 | roadmap: public images; run as a program only (GPL) | GPL-2.0-only | - |
| [FFmpeg](https://ffmpeg.org) (ffmpeg, ffprobe) | 8.1 | `--frames`: scene-change keyframes (max 12) | LGPL/GPL build; subprocess only | `SMBF_FFMPEG`, `SMBF_FFPROBE` |
| [RapidOCR](https://github.com/RapidAI/RapidOCR) | 3.10.0 | `--ocr`: text in images and frames (untrusted data) | Apache-2.0 | - |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | 1.2.1 | `--speech`: transcript; `local_files_only` unless `SMBF_WHISPER_ALLOW_DOWNLOAD=1` | MIT | `SMBF_WHISPER_MODEL` (default base), `SMBF_WHISPER_ALLOW_DOWNLOAD` |
| [gitleaks](https://github.com/gitleaks/gitleaks) | 8.30.1 | repository secret scan (CI and local) | MIT | - |
| WHOIS (port 43) | - | built into `smbf_domains.py` (standard library socket); fallback when RDAP has no answer: IANA referral, then the registry; only registrar, dates and name servers are kept | Apache-2.0 (SMBF) | - |
| nslookup / Resolve-DnsName | - | optional manual DNS cross-check; SMBF uses the standard library resolver | - | - |

Versions are the ones the tests and the author's runs used; other versions usually work.

## Where SMBF looks for tools

SMBF never ships a path of one computer. Every optional tool, interpreter and folder is looked up in this order:

1. **Its own variable**, for example `SMBF_MAIGRET`, `SMBF_EXIFTOOL`, `SMBF_C2PATOOL`, `SMBF_FFMPEG`, `SMBF_FFPROBE`,
   `SMBF_YTDLP`, `SMBF_STEALTH_PYTHON`, `SMBF_TEARDOWN_PYTHON`, `SMBF_TEARDOWN_MODELS`, `SMBF_TEARDOWN_HOME`,
   `SMBF_STEALTH_BROWSERS`.
2. **`SMBF_TOOLS_DIR`**, one folder that holds your optional tools in this layout (any of them may be missing):

   ```
   $SMBF_TOOLS_DIR/
     maigret/maigret(.cmd|.exe)          handle lookup wrapper
     exiftool/exiftool(.exe)             or exiftool/<version>/exiftool(.exe)
     c2patool/c2patool(.exe)             or c2patool/<sub>/c2patool(.exe)
     ffmpeg/<sub>/bin/ffmpeg(.exe)       and ffprobe
     yt-dlp/yt-dlp(.exe)
     smbf-venv/Scripts/python.exe        or smbf-venv/bin/python (stealth and teardown venv)
     smbf-venv/browsers/                 Playwright browsers for stealth
     smbf-teardown/models/               teardown model files
     smbf-teardown/home/                 teardown state
   ```

3. **`PATH`** (executables only).
4. For the teardown models and state folders and the stealth browsers folder only: a per-user cache folder
   (`%LOCALAPPDATA%\smbf\...` on Windows, `$XDG_CACHE_HOME/smbf/...` or `~/.cache/smbf/...` elsewhere). Nothing is downloaded
   there by SMBF.

If a tool is nowhere, the step that needs it is reported as missing (`TOOL_MISSING`, `SKIPPED`) and nothing else stops. Set the
variables in your own environment or shell profile, never in a file of this repository.
