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
- **One fetcher.** The page fetch of `check`, the research engine (`research fetch`), the public readers (`read`), the name
  check (`handle`) and the rating's public APIs all go through the same fetcher (`smbf_netfetch.py`) on top of the same address
  guard (`smbf_net.py`): http and https only, ports 80 and 443 only, no credentials in the URL, GET and HEAD only, no cookie
  jar, no caller-supplied Cookie, Authorization or Proxy-Authorization header, a size cap and an overall deadline, and every
  redirect hop checked again. Plain `http://` clips and odd ports stay refused on purpose. `tests/test_one_guard.py` fails if one of the
  new modules opens a socket or resolves a name by itself, or if another module decides what a public address is.
- **What the guard does not see: `read youtube`.** yt-dlp is an outside program and opens its own connections for the metadata of the one
  video address that SMBF rebuilds from the video id (only youtube.com and youtu.be are accepted); SMBF cannot check what that program
  contacts after that. The caption file it lists is different: SMBF fetches it itself, through the fetcher and its address guard. An
  address that the guard refuses is never handed to a third party either (the Internet Archive lookup and the reader proxy check it first).
- **Environment proxies are ignored** by SMBF's own fetches: a proxy would resolve the host itself and the check could not
  see the connection.
- **Research runs are folders on your disk** (`$SMBF_HOME/research/<name>`). A page is stored with its hash and the time it was
  fetched, and every quoted passage is checked against the stored text. Text from a page is shown to a model only inside a
  delimited data block, and a passage that looks like an instruction to a model is withheld from it and counted. A search
  results page is never scraped; the only search the engine runs itself is on the self-hosted SearXNG address you put in
  `SMBF_SEARXNG_URL`. That request goes through the same guarded fetcher as every page (public addresses, every redirect
  checked again). The one exception is off by default: with `SMBF_SEARXNG_ALLOW_LOCALHOST=1` an instance on `localhost` or a
  loopback address, resolving to loopback addresses only, is reached directly (no proxy, no credentials, the name `localhost` is
  pinned to the address that was checked), and a redirect from it is followed only to a public address, never to a private,
  loopback or link-local one. **An instance on a home network (a private address) is not supported, on purpose:** allowing
  private ranges would turn one environment setting into a way to send requests to any machine on your network, including a
  router or a cloud metadata address, and the guard keeps one rule instead of a second exception. Run the instance on the same
  machine, or forward a port to loopback.
- **The one-name account check (`handle`)** is refused unless `--acknowledge-opt-in`, one name, a stated purpose and named sites
  are given; it refuses lists, wildcards, e-mail addresses, a second check within a minute and any run where a CI or scheduler
  variable is set; it makes one request per site, stops at the first block, and has no MCP tool.
- **The third-party reader proxy** (`read --allow-third-party jina web URL --via jina`) is off, is command line only (no MCP argument), and
  sends the address you read to a third party; it is never tried after a block, a login or a robots refusal.
- **robots.txt** is read by `read web`, `read feed` and `research fetch` under one rule (RFC 9309, `smbf_robots.py`): a 4xx answer from the
  robots.txt address itself means no rules; a 5xx answer, an unreachable file or any redirect of robots.txt itself (it is never followed; an answer
  that came from another address than the one asked counts as one, whatever its status) means the page is not fetched (`ROBOTS_UNCHECKED`, "assumed
  disallowed", not a statement by the site); a file longer than the 512,000-byte read limit is cut and read as "could not check" (its rules are not guessed). `--ignore-robots` (for
  `read` and for `research fetch`) is a command-line option only; no MCP argument turns it on. The post reader of `check` does not read
  robots.txt, by decision: it opens the one post address the user pasted, like a browser, and does not crawl.
- **Stealth mode (opt-in).** The impersonation tier checks the address right before each request. The headless-browser tier
  checks every request it makes with a route guard that fails closed (any error aborts the request), but the browser
  resolves names itself, so a very short DNS-rebinding window remains there. If you need the strict guarantee, do not use
  `--stealth`. Stealth is switched on only by the `--stealth` flag of the command line or by `SMBF_STEALTH=1` in the
  environment of the process; the MCP tool `check_post` has no stealth argument.
- **Modules** (`docs/modules.md`) read the text and files they are given and open no connection of their own; what needs the network comes in
  through a function the caller passes, and a test greps every module source for login, cookie, form, POST and socket code. LinkedIn is
  never fetched. The one program a module can start is SPBF, in the dormant `call_spbf` module: with nothing configured no process is started
  and no connection is opened; configured, it runs one of three allowed commands (`ads`, `reviews`, `doctor`) from an argument list, never
  through a shell, with a timeout, a cap on the output and a reduced environment, and only a whitelist of its answer (a level, a label from
  a fixed list, part keys and points) is used: no sentence of it reaches a report. The catfish module redacts e-mail addresses, phone numbers,
  links, @handles and the profile name in what it shows. Over MCP `analyze_module` accepts no file path and fetches nothing.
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
| `SMBF_TOOLS_DIR`, `SMBF_EXIFTOOL`, `SMBF_C2PATOOL`, `SMBF_FFMPEG`, `SMBF_FFPROBE`, `SMBF_YTDLP`, `SMBF_MAIGRET` | where an optional helper program is (the `youtube` reader takes only an absolute path in `SMBF_YTDLP` or an absolute `PATH` entry, never the current folder) |
| `SMBF_SEARXNG_URL` | base address of your own SearXNG instance for `research search` (http or https; unset means the engine never searches by itself). It must be a public address, like every other fetch |
| `SMBF_SEARXNG_ALLOW_LOCALHOST` | `1` lets `research search` use an instance on `localhost` or a loopback address (see below); any other value, or unset, keeps the public-address rule |
| `CI`, `GITHUB_ACTIONS`, `TF_BUILD`, `JENKINS_URL`, `GITLAB_CI`, `BUILDKITE`, `CIRCLECI`, `TRAVIS` | read only by `handle` to refuse to run in an automated context |
| `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` (and lower-case) | read only by the readers' `doctor`, to warn that they are ignored |
| `SMBF_TEARDOWN_PYTHON`, `SMBF_TEARDOWN_MODELS`, `SMBF_TEARDOWN_HOME` | the video teardown's interpreter, model folder and working folder |
| `SMBF_HANDLES` | `1` allows public handle lookup for this process (also needs `--opt-in`) |
| `SMBF_WHISPER_ALLOW_DOWNLOAD`, `SMBF_WHISPER_MODEL`, `SMBF_OCR_ALLOW_DOWNLOAD` | opt-in model downloads and the transcript model name |
| `SMBF_JUDGE_A`, `SMBF_JUDGE_B`, `SMBF_JUDGE_A_FAMILY`, `SMBF_JUDGE_B_FAMILY` | the two judges of the double check (`provider:model`, optional family override) |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` or `GOOGLE_API_KEY`, `XAI_API_KEY`, `AIMLAPI_KEY` or `AIML_API_KEY`, `SMBF_LOCAL_API_KEY` | the key of the configured judge's provider, read only when that provider is configured, sent only to that provider in its request header |
| `SMBF_AIMLAPI_BASE_URL`, `SMBF_LOCAL_BASE_URL` | endpoint of the `aimlapi` and `local` judge (http only on localhost, no credentials in the URL) |
| `SMBF_YOUTUBE_API_KEY` | YouTube numbers for `rating --online` |
| `SMBF_SPBF` | the path of the sister tool SPBF (its `spbf.py`, or the folder that holds it) for the dormant `call_spbf` module; unset (and no `spbf` key in `$SMBF_HOME/integrations.json`) means nothing is ever started. The child gets a reduced environment plus `SPBF_HOME`, a state folder of its own |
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
WHOIS. A configured judge receives the report evidence. Per new command:

| Command | What is sent, and to whom |
|---|---|
| `research fetch` | one GET per page you name or that a result list names, from your address |
| `research search` | the query, to the SearXNG instance you configured |
| `research results`, `add-text`, `tag`, `read`, `evidence`, `gaps`, `status`, `gate` | nothing: they read and write the run folder |
| `read web`, `read feed`, `research fetch` | a GET of the page and, first, of the site's robots.txt (`--ignore-robots` skips the second one, command line only) |
| `read github`, `wikipedia`, `wikidata`, `mastodon`, `activitypub`, `bluesky`, `hackernews`, `doi`, `archive` | the name or address you give, to that service's public API, without a login or a key |
| `read youtube` | yt-dlp, run by absolute path, fetches the metadata (and the platform's own captions when asked) of one public address |
| `read --allow-third-party jina web URL --via jina` | the address, to r.jina.ai (opt-in per call, command line only) |
| `handle check` | the name, in a URL, to each named site, one request each, with a User-Agent that names the tool |
| `gate --judge-*` | nothing, for saved judge answers; a judge configured in the environment gets the cited sentences and passages |

Over MCP the same rules hold: `research_fetch` and `read_public` fetch what they are told to through the same guard; there is
no tool for `handle` and none for the third-party proxy. Exactly two tools take a local file path: `analyze_media(path, ...)` and
`teardown_video(path, compare_with)`. The path is opened on your own machine and the file is never uploaded (the teardown runs
offline). Before anything runs, each path (and `compare_with`) must be one regular file that can be read, no larger than a fixed
cap (4 GiB for the media file, 8 MiB for the saved teardown JSON); a folder, a device, a pipe, a symbolic link or a junction is
refused with a plain note, and an error inside the analysis comes back as a short error, not a traceback. Every other tool takes
a name or an address, never a path. Nothing is sent anywhere else.

## Dependencies

The core uses the Python standard library only. Optional tools and packages are listed in `docs/osint-tools.md`; they
are installed and trusted by you, not by SMBF. `uvx --from "smbf[mcp] @ git+https://github.com/..."` installs from this
repository, not from a package index (the name `smbf` is not registered on PyPI by this project).
