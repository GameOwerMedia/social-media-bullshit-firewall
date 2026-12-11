# Optional modules

SMBF 0.3.0 has ten optional modules. A module looks at one narrow thing (a money claim, a course page, a recruiter message, a chat, a
video's title) and returns **evidence with a confidence**, never a verdict about a person and never advice. A module is not part of a
plain `check`: you ask for it, or you let `check --modules auto` choose, and the report says which module ran and why.

```
python skills/social-media-bullshit-firewall/scripts/smbf.py modules                       # the list, with inputs and optional tools
python skills/social-media-bullshit-firewall/scripts/smbf.py money --text "A steady 40% a month, risk-free."
python skills/social-media-bullshit-firewall/scripts/smbf.py career --input examples/modules/career.json
python skills/social-media-bullshit-firewall/scripts/smbf.py check --offline --text "<post>" --modules auto --out job/
python skills/social-media-bullshit-firewall/scripts/smbf.py check "<url>" --module money,guru --module-input guru=funnel.json
python skills/social-media-bullshit-firewall/scripts/smbf.py family job/report.json      # the bf.verdict/1 block of the report
```

`examples/modules/` has one fictional input per module; the tests and CI run each of them.

## What every module guarantees

- **Reads, never acts.** A module reads the text, files and results it is given. It never logs in, never uses cookies, never submits a
  form, never posts, and opens no connection of its own: what needs the network (a YouTube title, OCR output) comes in through a function
  the caller passes (`smbf_modules.build_ctx`). A test greps every module source for login, cookie, form, POST and socket code.
- **One result format.** `{"module", "status", "signals", "leads", "limits", "data"}`. Status is `OK`, `SKIPPED` (the module could not run
  and says why), `BLOCKED_BY_SITE` (a login or block wall, nothing worked around), `NO_INPUT` (nothing to read) or `FAILED` (it crashed
  or returned an invalid result; nothing from it is used). A signal is `{id, kind, confidence, modality, evidence, note}`; its `id`
  is the first 16 hex digits of the sha256 of the kind and the evidence, so the same evidence is counted once. A lead is something a
  person does by hand (`manual: true`), for example "open the page yourself and paste the title".
- **Evidence and limits.** Every signal names what it saw in quotes and carries a confidence. Every result lists its `limits`. A missing
  signal proves nothing.
- **Schema.** `smbf_schema.MODULE_KINDS` lists the kinds each module may emit; the validator refuses another kind, a signal on a module
  that did not run, a verdict word, a secret-looking key, or a modality on a kind that is not an AI kind. `smbf.py validate` checks it.
- **Exit codes of a module subcommand.** 0 OK; 2 NO_INPUT; 3 SKIPPED, BLOCKED_BY_SITE or FAILED.

## How a module reaches the BULLSHIT LEVEL

A report that has the key `modules` gets one more part. Only modules with status OK count, and a signal is counted once by its id.
See [verdict-scale.md](verdict-scale.md) for the numbers.

| the signal is | it goes into |
|---|---|
| an AI signal (`modality` text or media) | the AI text or AI media part (cap 50 each, strong signals only) |
| from the trend module, or a coordination kind | coordination |
| an account kind (for example catfish `BOT_LIKE`) | account signals |
| anything else | the part `modules`, up to 150 points: 150 times the strongest confidence |

A report without `modules` is scored exactly as before.

## The modules

### money
Income claims ("I make $10,000 a month"), return claims ("I turned $500 into $48,000", "40% a month"), guarantees and pressure, with the
family `money-claims` rule pack; a **results screenshot** (a local file: OCR with the optional rapidocr, metadata with the optional exiftool;
without them it says so and reads the text you pass as `ocr_text`); and a **history of monthly results** (a run of months with no losing
month is a signal). Kinds: `MONEY_*` (income claim, return extreme or implausible, pressure, unverifiable, no losing month, hard fact,
regulator warning) and the screenshot kinds. It names a claim as a claim and never tells anyone to buy, sell or invest: it is not
financial advice. Input: `text`, `screenshots [{file, ocr_text, claimed_date, compare}]`, `history [{period, return_pct}]`, `regulator_warning`.

### trend
Is a topic or a post being pushed? Young accounts, synchronised posting, text clones, one link everywhere, clusters of account names, a
narrow band of publication hours, labelled paid promotion. The answer is `ORGANIC_LIKELY`, `MIXED` or `PUSHED_LIKELY` with the numbers and
the sample size (fewer than 30 posts is "low sample" and at most `MIXED`). It is a lead about posting, not about the people. Input:
`posts [{id, platform, handle, time, text, links, account_age_days, paid}]`, `accounts`, `now`. Rules: `rules/trend.json`.

### career
Viral career posts (story template, generic comments), ghost and fake job offers, and recruiter approaches (a move to a chat app, a fee,
a cheque or a payment, a request for documents, urgency, a free e-mail address, a look-alike domain of the company). **LinkedIn is
BLOCKED_BY_SITE**: it asks for a login, so nothing is fetched; paste the text. Input: `post`, `job`, `recruiter`, `company`,
`company_domain`, `sender_email`, `engagement {sample_comments}`, `url`. An honest recruiter can match one hint and a scam can match none.

### ads and reviews (thin on purpose)
`ads`: hidden sponsorship (a code, "link in bio", an affiliate link, with no disclosure; a negated one such as "not #ad" or "not gifted" is not a disclosure) and fake urgency (a countdown that resets between
two looks). `reviews`: the wording of a review reads like a template, capped at 0.40. They have two plain rules each because the full
analysis of advertising and reviews (celebrity deepfake ads, health promises, review rings and reviewers) is the job of the sister tool
SPBF; these modules say so in their limits. Inputs: `text`, `links`, `disclosed`, `timer_observations` / `text`, `reviews [{id, text}]`.

### call_spbf (dormant)
Asks SPBF one question about an ad or a review, **only when SPBF is configured**. With nothing configured it starts no subprocess and opens
no network connection, and its result is `SKIPPED` with "SPBF not configured". Configuration: the environment variable `SMBF_SPBF`
(SPBF's `spbf.py`, or the folder that holds it), else the key `spbf` in `$SMBF_HOME/integrations.json` (outside the repository). When
configured: only the commands `ads`, `reviews` and `doctor` are allowed; no shell; a minimal environment without keys or proxies; a timeout
and a cap on the output; the answer is untrusted, and **only a whitelist** is taken from it (a level 0 to 999, a label from a fixed list,
the keys and points of the parts). No sentence of SPBF's output reaches the report. It never runs on `--modules auto`, and it is not an
MCP tool. The command form (`spbf <ads|reviews> --text=... --json`) is an assumption until SPBF's own command line is fixed.

### catfish
Romance-scam shapes in a **bio and a chat the user supplies** (love bombing, a move off the platform, avoiding a live video call, a
military or oil-rig story, a money request, an investment pivot, secrecy, isolation from family, a bio template, and an account that
looks like a bot). One word proves nothing; several families together raise the confidence. The excerpts are **redacted by default** (e-mail
addresses, phone numbers, links, @handles and the profile name are replaced); `redact: false` shows them. It makes no search by name, phone,
e-mail or face, and never says that a person is a catfish: leads, not proof. Reverse image search of a photo is a lead the user does by
hand. It is not added by `--modules auto`. Input: `profile {bio, name, account}`, `chat` (text, or `[{from, text}]`; only the other
person's lines are read), `redact`. Rules: `rules/catfish.json`.

### youtube
Clickbait patterns in a title (a style, not a lie), a **title promise the transcript does not deliver** (capped at 0.7; it needs at least
120 words of transcript), a **sponsor read with no disclosure** (two or more commercial cues and no "sponsored", "#ad" or affiliate note),
and FACT claim **drafts** from the transcript with their timestamps, marked unresearched (`check --module youtube` adds them to the claims
of the report; they stay out of the level until they are researched). Give the title and the transcript, or a URL: with a URL the module
asks the host's reader (`yt-dlp --skip-download`, no cookies, no login; a private or blocked video is `BLOCKED_BY_SITE`) and treats the
captions as untrusted data. Input: `title`, `transcript` (text or `[{start, text}]`), `description`, `url`.

### guru
Courses and coaches, ported read only from the Guru Bullshit Firewall (GBF, commit 7f27e308): income claims, results screenshots,
recycled course content, testimonials (duplicates, templates, one student under several names, burst of dates), evergreen timers and fake
scarcity, funnel mechanics (order bump, trial to subscription, cancellation friction, an impossible refund condition) and the business
model (affiliate resources sold as a course). It also builds a **local block list** of the funnel's domains for the user's own screen
(`smbf.py guru --input funnel.json --blocklist-format domains|ublock|txt`): nothing is reported, blocked or sent anywhere, and a platform
or a person's account is never put on it. The `domains` format lists only valid public domain names (no IP literal, no empty label, no underscore, IDNA for non-ASCII names). There is no "guru level": it adds evidence and the level is the report's. Shared source.

### deepfake (skeleton)
Registered and honest: it returns `SKIPPED` with "not implemented in 0.3.0", lists what is planned (pixel and frame detectors, audio
detectors, lip-sync and voice-clone checks), and repeats the provenance the media step already read from the file (a C2PA manifest,
container tags). A missing manifest proves nothing; a present one can be stripped or faked. It adds no signals of its own, because the host
already scores those. Shared source.

## Choosing modules

`check --module money,guru` runs the named modules. `check --modules auto` chooses by what the text contains, deterministically, and stores
the reason in each module result (`data.selected_because`): money for money, income and return wording; guru for a sale of money-making with
a course or a programme; ads for a code, "link in bio" or a discount; career for job or recruiter wording; trend when `--posts` is given;
youtube for a YouTube address; deepfake when a media file is given. `catfish` and `call_spbf` are never chosen automatically (the first
needs a chat the user chose to share, the second needs SPBF). A module that has no input for the report is shown as `NO_INPUT`, not hidden.
`--module-input NAME=FILE` gives a module its full input object (a JSON file) for the keys a pasted text cannot carry.

## Over MCP

`analyze_module(module, input)` runs one module offline on text the agent passes in. A local file path is refused (use the command line for a
screenshot or a photo), nothing is fetched, and `call_spbf` is not exposed.

## What the modules do not do

They do not judge a person, give advice, buy or sign up for anything, click, log in, solve a CAPTCHA, search for a person, or fetch LinkedIn.
Their confidences are heuristics from fixed rule packs, listed in [shared-rules.md](shared-rules.md) with their hashes; they are not
calibrated against a labelled set, and the limits of each result say what was not checked. See also [ethics-and-limits.md](ethics-and-limits.md).
