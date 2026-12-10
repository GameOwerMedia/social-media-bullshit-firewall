# Security

SMBF is read-only by design: no login, no cookies, no posting, no CAPTCHA or paywall bypass, and fetched content is
treated as data. Report a vulnerability privately through GitHub private vulnerability reporting:
https://github.com/GameOwerMedia/social-media-bullshit-firewall/security/advisories/new. Please do not include real
personal data in a report.

## What the network code does

- **Public addresses only.** A host is resolved once, every answer is checked, and the connection is made to a checked
  address, so a name that changes its answer between the check and the connection (DNS rebinding) reaches nothing new.
  Refused: loopback, private, link-local, multicast, reserved, carrier-grade NAT (100.64.0.0/10), 6to4 and Teredo
  ranges, and IPv4-mapped, IPv4-compatible and NAT64 IPv6 forms that wrap one of those.
  This applies to the page fetch (on every redirect hop), to the WHOIS socket and to the clip download.
- **Clip download (`--clip`).** yt-dlp runs through a small local proxy that applies the same rule on every hop it
  makes, including redirects and the media hosts a page points to. The proxy accepts `CONNECT` to ports 80, 443, 8080
  and 8443 only, so plain `http://` clips are refused. A refused hop is reported as `REFUSED`.
- **Environment proxies are ignored** by SMBF's own fetches: a proxy would resolve the host itself and the check could not
  see the connection.
- **Stealth mode (opt-in).** The impersonation tier checks the address right before each request. The headless-browser tier
  checks every request it makes with a route guard that fails closed (any error aborts the request), but the browser
  resolves names itself, so a very short DNS-rebinding window remains there. If you need the strict guarantee, do not use
  `--stealth`. Stealth is switched on only by the `--stealth` flag of the command line or by `SMBF_STEALTH=1` in the
  environment of the process; the MCP tool `check_post` has no stealth argument.
- **Size caps and timeouts** on every response, and a size cap and linear parsing for page text (a 256 KB hostile page is
  handled in milliseconds, see `tests/test_ingest.py`).
- **Reports are inert.** Text from a post, a page, OCR or a transcript is escaped before it goes into `report.md`: no
  remote image, no raw HTML, no clickable link (URLs are shown as code), no terminal control characters.
- **Helper programs** (exiftool, c2patool, yt-dlp, ffmpeg, maigret, the stealth worker, the video teardown) are started
  from an argument list, never through a shell, with a hard timeout (the whole process tree is ended on a timeout) and
  with a reduced environment: only the variables listed below under "passed on" reach them, never an API key or a proxy.
- **Model downloads are off.** Transcript models (`SMBF_WHISPER_ALLOW_DOWNLOAD=1`), OCR models
  (`SMBF_OCR_ALLOW_DOWNLOAD=1`) and the teardown's online mode (`--teardown-allow-online`) each need an explicit opt-in.

## Environment variables the code reads, and why

| Variable | Why |
|---|---|
| `SMBF_HOME` | where checks and caches are written (default `~/.smbf`) |
| `SMBF_STEALTH` | `1` switches on the stealth fetch for this process |
| `SMBF_STEALTH_PYTHON`, `SMBF_STEALTH_BROWSERS`, `PLAYWRIGHT_BROWSERS_PATH` | the separate interpreter and browser folder of the stealth worker |
| `SMBF_TOOLS_DIR`, `SMBF_EXIFTOOL`, `SMBF_C2PATOOL`, `SMBF_FFMPEG`, `SMBF_FFPROBE`, `SMBF_YTDLP`, `SMBF_MAIGRET` | where an optional helper program is |
| `SMBF_TEARDOWN_PYTHON`, `SMBF_TEARDOWN_MODELS`, `SMBF_TEARDOWN_HOME` | the video teardown's interpreter, model folder and working folder |
| `SMBF_HANDLES` | `1` allows public handle lookup for this process (also needs `--opt-in`) |
| `SMBF_WHISPER_ALLOW_DOWNLOAD`, `SMBF_WHISPER_MODEL`, `SMBF_OCR_ALLOW_DOWNLOAD` | opt-in model downloads and the transcript model name |
| `SMBF_JUDGE_A`, `SMBF_JUDGE_B`, `SMBF_JUDGE_A_FAMILY`, `SMBF_JUDGE_B_FAMILY` | the two judges of the double check (`provider:model`, optional family override) |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` or `GOOGLE_API_KEY`, `XAI_API_KEY`, `AIMLAPI_KEY` or `AIML_API_KEY`, `SMBF_LOCAL_API_KEY` | the key of the configured judge's provider, read only when that provider is configured, sent only to that provider in its request header |
| `SMBF_AIMLAPI_BASE_URL`, `SMBF_LOCAL_BASE_URL` | endpoint of the `aimlapi` and `local` judge (http only on localhost, no credentials in the URL) |
| `SMBF_YOUTUBE_API_KEY` | YouTube numbers for `rating --online` |
| `APPDATA` (Windows) | to find a per-user yt-dlp install |

Passed on to helper programs (and nothing else): `PATH`, `HOME`, `USERPROFILE`, `HOMEDRIVE`, `HOMEPATH`, `APPDATA`,
`LOCALAPPDATA`, `ProgramData`, `SystemRoot`, `windir`, `TEMP`, `TMP`, `TMPDIR`, `COMSPEC`, `PATHEXT`, `LANG`, `LC_ALL`,
`XDG_CACHE_HOME`, `NUMBER_OF_PROCESSORS`, `PROCESSOR_ARCHITECTURE`, and for the stealth worker `PLAYWRIGHT_BROWSERS_PATH`.

Keys are held in memory only, never written to a report, a log or this repository, and the double check sends the
evidence only to the providers you configured (use a local judge if that is not acceptable). `gitleaks` runs in CI and
locally.

## What leaves your machine

The page you check (and every page, domain and clip you ask it to follow) is requested from your IP address. `--domains`
sends a HEAD request to each linked site and asks RDAP (through the public bootstrap at rdap.org) and, as a fallback,
WHOIS. A configured judge receives the report evidence. Nothing is sent anywhere else.

## Dependencies

The core uses the Python standard library only. Optional tools and packages are listed in `docs/osint-tools.md`; they
are installed and trusted by you, not by SMBF. `uvx --from "smbf[mcp] @ git+https://github.com/..."` installs from this
repository, not from a package index (the name `smbf` is not registered on PyPI by this project).
