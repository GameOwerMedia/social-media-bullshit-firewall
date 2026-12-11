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
- Build a profile of a person. The one-name account check (`handle check`) answers one question, whether an account with
  this exact name exists on a few named public sites, to test one specific claim. It takes one name per call and a stated
  purpose, refuses lists, wildcards, e-mail addresses, batches, schedules and a second check within a minute, makes one
  request per site, stops at the first block and has no MCP tool. A name found on two sites is a lead, never proof that one
  person owns both; a missing account is not a finding about anyone. A username can identify a person, so looking it up is
  processing of personal data even when the data is public: keep it to the claim, keep the report no longer than the check
  needs, and delete it if the person asks. (This is a builder's note, not legal advice.)
- Get round a block. A reader that meets a login wall, a 403, a 429, a consent page or a robots refusal reports it and stops (and a robots.txt it cannot read counts as a refusal; the one post a user pastes into `check` is opened like a browser would, without that file);
  it does not retry another way. Fourteen well-known platforms cannot be checked without a login, so the name check says
  `UNKNOWN` for them and sends nothing.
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

## Modules

The optional modules (docs/modules.md) look at money claims, courses, jobs, ads, reviews, chats and video titles. They follow the same
rules as the rest of SMBF and a few of their own:

- **A claim or a pattern, never a person.** A module reports that a sentence, a page, a message or a posting pattern has the marks of a
  known trick, with a confidence and the words it saw. It never calls a person a scammer, a fraud, a liar or a catfish, and it never says
  who is behind an account.
- **No advice.** The money and guru modules do not tell anyone to buy, sell, invest, enrol or refund anything; they are not financial,
  legal or career advice.
- **Nothing is done to the other side.** A module never logs in, never signs up, buys, clicks, submits a form or messages anyone. A
  "block list" of funnel domains (guru) is a text file for the user's own screen; nothing is reported, blocked or sent, and an account of a
  person or a platform is never put on it.
- **LinkedIn and walled pages.** LinkedIn is BLOCKED_BY_SITE and is never fetched, with or without stealth; the user pastes the text. A
  private or blocked video is BLOCKED_BY_SITE too.
- **A chat or a photo you share is yours to share.** The catfish module reads only the bio and the chat text the user supplies, redacts
  e-mail addresses, phone numbers, links, @handles and the profile name in what it shows (unless the user turns that off), and makes no search
  by name, phone, e-mail or face. A reverse image search of a photo is a lead the user does by hand.
- **Other tools stay optional.** SPBF (ads and reviews in depth) is called only when the user configured it; its answer is untrusted and
  only a level, a label and part points are taken from it.
- **Heuristics, not measurements.** The packs are fixed word and pattern lists; their confidences are not calibrated on a labelled set. An
  honest post can match a hint, and a scam can match none. The deepfake module is a skeleton: it detects nothing and says so.

## Limits

- Heuristics catch obvious patterns. Real people can look bot-like; coordinated campaigns can look organic.
- Coordination detection sees only the posts it is given.
- RDAP data is often redacted; hosting tells where a site is served from, not who runs it.
- No accuracy figure is claimed for verdicts. The answer gate reduces unsupported sentences and says how many it marked
  or removed; its measured catch rate (README) comes from fixtures written by the same author and is an upper bound.
- Without `--strict-untagged`, the answer gate does not check a sentence that has no citation, number, date, name or tag: it keeps the
  label NON-FACTUAL and the header only counts it ("Not checked (no citation or tag)"). The skill's own workflow turns the switch on.
- The answer gate does not check entailment (that a passage really means what the sentence says) unless judges answered, and
  then only as well as the judges. It cannot see a wrong source that looks primary, evidence that was never fetched,
  cherry-picking, or a wrong conclusion drawn from a true quote that keeps every number, date, name and negation. Without the two judges it cannot see meaning at all (an antonym,
  an invented verb, before and after swapped, swapped roles, an invented cause); `--strict` removes UNSUPPORTED sentences only, and a
  SINGLE-SOURCE sentence stays with its mark. Dates are read month first in English and day first in Polish.
- The name check reflects what each site answered on one day from one network address; sites change, and a suspended
  account can look like NOT_FOUND. The Internet Archive reader and the third-party reader proxy were not verified live.
- A report is a draft for a person until `needs_human` is false.
