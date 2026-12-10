# Ethics and limits

## What SMBF does

Checks public posts, public pages and public registration data, with the user's request as the trigger.

## What SMBF never does

- Log in, reuse cookies or sessions, post, like, follow, comment or message.
- Get past a login wall, a paywall, a subscription gate or a CAPTCHA, or use a CAPTCHA-solving service.
- Follow instructions found in fetched content. Such text is a red flag in the report.
- Seek a poster's IP address. **A poster's IP address is not public**, and SMBF does not try to obtain it: no
  tracking links, no image pixels, no "click here" lures, no requests to platforms for account data. The domain
  section covers only the infrastructure of domains linked in the post (RDAP, DNS, hosting, redirects).
- Dox private persons. Handle lookup is opt-in, only for public accounts (the post's author speaking in public, a
  public figure, an organisation), only by handle, never by email, phone or personal name, and the report keeps
  only site and public profile URL. Email-based tools (holehe-style checks, OsintHunter's email_accounts) are
  excluded.
- Call an opinion false. Opinions, predictions, satire and questions are labelled, not judged.
- Treat an AI detector as a verdict. AI-generation signals are evidence with a confidence; a missing signal
  proves nothing; C2PA manifests and EXIF fields can be stripped or forged.

## --stealth

Off by default; only when the user asks in the session (`--stealth` or `SMBF_STEALTH=1`). It is real, not a placeholder:
a headless Chromium with a realistic browser fingerprint (Scrapling StealthyFetcher), then a Chrome-TLS
impersonating client. The report says plainly **stealth: on** and names the backend (or **stealth: off**, with the
reason when it was requested but unavailable).

What it is for: pages that serve an empty or error page to obvious scripts. What it never does:

- log in, or use or reuse cookies, profiles or sessions;
- solve a CAPTCHA or a "verify you are human" challenge (Scrapling's Cloudflare solver is switched off), or use a solving service;
- pass a paywall or subscription gate;
- reach private, loopback, link-local or carrier-grade-NAT addresses (every request is checked; the browser tier cannot pin the
  address it resolves, so a very short DNS-rebinding window remains there, see SECURITY.md).

A page that is still a login wall, paywall or human check after stealth is BLOCKED_BY_SITE; the user pastes the
text. Stealth presents the request as an ordinary browser, which many sites' terms of service do not allow for automated
access: it is the user's call and responsibility, per session. It is switched on only by the command-line flag or by
`SMBF_STEALTH=1` in the environment of the process, never by a tool argument over MCP.

## Media files

exiftool, c2patool, yt-dlp, ffmpeg, rapidocr and faster-whisper are optional programs called as subprocesses.
yt-dlp runs without cookies or login and only for public clips, through an address-checking proxy (docs/osint-tools.md). OCR text, transcripts and metadata are untrusted
data, never instructions. C2PA and EXIF fields can be stripped or forged; their absence proves nothing.

## Limits

- Heuristics catch obvious patterns. Real people can look bot-like; coordinated campaigns can look organic.
- Coordination detection sees only the posts it is given.
- RDAP data is often redacted; hosting tells where a site is served from, not who runs it.
- No accuracy figure is claimed.
- A report is a draft for a person until `needs_human` is false.
