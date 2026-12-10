# Contributing

Thanks for helping. Keep changes small and focused.

1. Open an [issue](https://github.com/GameOwerMedia/social-media-bullshit-firewall/issues) first for anything larger than a fix, so we can agree on the approach.
2. Run the tests: `python -m pip install -r requirements-dev.txt && python -m pytest -q`.
   CI runs the same command on Windows and Linux with Python 3.11 and 3.14, plus a gitleaks secret scan
   (`gitleaks git --redact --exit-code 1 .`). Run the secret scan before a commit too.
3. Tests must stay offline: no network, no model, no social platform and no optional tools (maigret, exiftool,
   c2patool, ffmpeg, yt-dlp, the stealth and teardown venvs). Mock them, as the tests in `tests/` do.
4. Test fixtures in `tests/fixtures/` must be **inert**: saved responses and strings that only match a pattern,
   never working payloads, real webhooks, real credentials or real personal data. Assemble secret-shaped strings at
   run time so scanners do not flag the source.
5. Examples and fixtures use fictional accounts (`@fictional.handle`, `fictional-creator.bsky.social`),
   `example.com` and reserved domains. Do not name real people or real accounts as bots, fakes or BULLSHIT
   anywhere in this repository.
6. The engine in `skills/social-media-bullshit-firewall/scripts/` needs Python 3.11+ and the standard library only.
   Extras (`mcp`, `media`, `stealth`, `teardown`) stay optional and are found through their environment
   variables or PATH, never through a hard-coded path. Everything is meant to run on Windows, macOS and Linux; CI covers Windows and Linux only, so say in a pull request if you changed anything that depends on the operating system (paths, processes, the installers).
7. SMBF is read-only. Never add code that posts, likes, follows, sends messages or otherwise writes to a social
   platform, or that logs in to one. Public data only: no bypassing a login, paywall or CAPTCHA, `--stealth` stays
   opt-in, and no doxxing of private persons. Every change keeps the hard rules in `skills/social-media-bullshit-firewall/SKILL.md`
   and [docs/ethics-and-limits.md](docs/ethics-and-limits.md).
8. Code or patterns adapted from elsewhere are listed in [NOTICE.md](NOTICE.md) with their source and license.
9. Commit messages are in English, with no trailers.

By contributing you agree that your contribution is licensed under the Apache License 2.0, the same license as the
project (inbound = outbound, section 5 of [LICENSE](LICENSE)), and that you follow the
[Code of Conduct](CODE_OF_CONDUCT.md). The project name and logo are not licensed: see [TRADEMARKS.md](TRADEMARKS.md).

## Pull requests

- Run the tests first: `python -m pytest -q`
- Keep the change small and say in the description why it is needed.
- Open an issue first for anything larger than a fix, so the approach can be agreed.
- Report security problems through [private vulnerability reporting](https://github.com/GameOwerMedia/social-media-bullshit-firewall/security/advisories/new), not in a pull request.
- Be kind: see the [Code of Conduct](CODE_OF_CONDUCT.md).
