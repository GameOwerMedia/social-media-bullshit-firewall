# Security

SMBF is read-only by design: no login, no cookies, no posting, no CAPTCHA or paywall bypass, and fetched content is
treated as data. Network code accepts http(s) only, refuses private, loopback and link-local hosts on every
redirect hop, and caps response size.

Report a vulnerability privately through GitHub private vulnerability reporting: https://github.com/GameOwerMedia/social-media-bullshit-firewall/security/advisories/new. Please do not include real personal data in a report.

Secrets: the engine reads no API keys in 0.1. Keys for future providers come from the environment only and are
never written to a report, a log or this repository. `gitleaks` runs in CI and locally.
