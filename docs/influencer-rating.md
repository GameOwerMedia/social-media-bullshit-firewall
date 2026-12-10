# Influencer rating

The influencer rating is a separate, optional part of SMBF: evidence about a **public** account (a creator, brand,
outlet or public figure) built from public numbers only. It is shown as **INFLUENCER RATING: N / 100** (risk: higher
means more red flags) with its coverage, and it never changes the BULLSHIT LEVEL of a post. It is not a verdict
about a person, and it is not used in the trailer or any promo material.

Code: `scripts/smbf_rating.py` (standard library only). Commands:

```
smbf.py rating <handle|url> --public --input rating.json            # offline, from a file the agent or user wrote
smbf.py rating <handle> --public --x-user u.json --x-posts t.json   # X API v2 JSON from the agent's own X tools
smbf.py rating https://bsky.app/profile/<handle> --public --online  # allowed public API, explicit source
smbf.py rating ... --history history.json --comments comments.json  # extra public data the agent collected
smbf.py rating ... --judge-pack                                     # prompt for the two judges
smbf.py rating ... --judge-a a.json --family-a claude --judge-b b.json --family-b gemini
smbf.py check "<url>" --rating --public --author <handle> [--rating-input F | --rating-online]
```

MCP: `influencer_rating(target, public, platform?, data?, online?, judges?)`. `--public` (or `public: true`) is required:
SMBF does not rate private persons.

## Sources (researched 2026-12-09)

| Source | Free, no login? | Automated access under its terms | What SMBF does |
|---|---|---|---|
| Bluesky public AppView (`public.api.bsky.app`, `app.bsky.actor.getProfile`, `app.bsky.feed.getAuthorFeed`) | yes | public `app.bsky.*` reads are documented for unauthenticated use; generous rate limits (HTTP 429 when exceeded); bulk automation of interactions is banned, reads are fine | online adapter (`--online`) |
| Mastodon instances (`/api/v1/accounts/lookup`, `/statuses`) | yes on most instances (lookup was added to work without a token) | public API; each instance sets its own rules and limits | online adapter; give `user@instance` or `https://instance/@user` |
| YouTube Data API v3 (`channels.list`, `playlistItems.list`, `videos.list`) | needs an API key (free quota, 1 unit per list call) | the official way; YouTube's terms forbid other automated access (scrapers) without written permission | online adapter, opt-in: the user's own key in `SMBF_YOUTUBE_API_KEY`; the key is never printed, never in a source URL, a report or an error |
| YouTube channel RSS (`feeds/videos.xml`) | yes | unclear under the terms (automated access is banned except public search engines) | not used |
| X API v2 `public_metrics` (`followers_count`, `following_count`, `tweet_count` or `post_count`, `like_count`, `reply_count`, `retweet_count`, `quote_count`, `impression_count`) | no free read tier (paid per request); the site needs a login | the API is the sanctioned way; scraping x.com is not | no network in SMBF; the agent passes the JSON it already has from its own X tools (`--x-user`, `--x-posts`, or `x_user` / `x_posts` in the input) |
| Social Blade (follower history) | public pages, yes | the terms forbid botting, crawling and scraping; the Business API is paid (credits); sharing data is allowed with a credit and a link | no network; a person may copy the public history by hand into `history.json` with the source "Social Blade" and its URL |
| Instagram | public pages often behind a login or a check | the terms forbid collecting data by automated means without permission, logged in or not | BLOCKED_BY_SITE without a request; numbers pasted by a person are accepted with `--input` |
| TikTok | public pages often behind a check | the terms forbid scraping and automated extraction without written approval | BLOCKED_BY_SITE without a request; manual input only |
| Facebook, Threads, LinkedIn | mostly behind a login | the terms forbid automated collection | BLOCKED_BY_SITE without a request; manual input only |
| Reddit | anonymous `.json` is throttled or blocked | the Data API needs OAuth and has its own terms | BLOCKED_BY_SITE without a request; manual input only |
| Free fake-follower audits (HypeAuditor, Modash and similar web tools) | free web forms without sign-up exist | their terms forbid bots and scraping; APIs are paid | not automated; a person may record a result by hand in `third_party_audits` (shown, not scored: their methods are not public) |

`--stealth` is not used for the rating: every online source is an official public API. No login, no cookies, no CAPTCHA,
no paywall, no rate-limit evasion. A 429 or 403 is reported as FETCH_FAILED and not retried around. Every request is
checked like any SMBF fetch (http(s) only, public hosts only, redirects followed by hand).

## Input format (`rating.json`)

```json
{
  "platform": "bluesky", "handle": "example.bsky.social", "public": true,
  "profile": {"followers": 290000, "following": 410, "posts": 5200, "created_at": "2021-03-01T10:00:00Z",
              "source": {"name": "Bluesky public AppView API", "url": "https://...", "retrieved": "2026-12-09"}},
  "recent_posts": [{"id": "...", "time": "2026-12-01T08:00:00Z", "text": "...", "likes": 40, "comments": 3, "reposts": 2, "is_repost": false}],
  "posts_source": {"name": "...", "url": "...", "retrieved": "2026-12-09"},
  "history": [{"date": "2026-11-01", "followers": 250300}],
  "history_source": {"name": "Social Blade (copied by hand)", "url": "...", "retrieved": "..."},
  "comments": [{"handle": "fan_1", "text": "..."}], "comments_source": {"name": "...", "retrieved": "..."},
  "third_party_audits": [{"name": "...", "result": "...", "url": "...", "retrieved": "..."}],
  "judges": {"a": {"parts": {"comments": {"risk": 0.4, "reason": "..."}}}, "family_a": "claude", "b": {"parts": {}}, "family_b": "gemini"}
}
```

Raw X API v2 JSON (`{"data": {"public_metrics": ...}}`) is accepted as is, or as `x_user` and `x_posts` in the input.

## Formula

See docs/verdict-scale.md, "Influencer rating (0 to 100)". In short: eight parts with weights adding up to 100; each
known part has a risk from 0 to 1; the rating is `round(100 x sum(weight x risk) / known weight)` over the parts that
count; coverage is the known weight. Below 40 of 100 coverage the number is null (INSUFFICIENT_DATA). No data is
UNKNOWN, never zero.

Numeric parts (engagement, growth, follow ratio, age and cadence, reposts) need no judges. Interpretive parts
(comments, fact-check history, AI content) go through the same cross-examination as the post report
(`smbf_crossexam.family_of`): two judges of different model families, each answering the judge pack. Within 0.20 of each
other: VERIFIED and the lower risk is used (never an average). One family only (or one judge): SINGLE_FAMILY. No judges or an
unknown family: UNVERIFIED. Further apart: SPLIT. Only VERIFIED interpretive parts add points; the others are shown
with their heuristic value.

## Risks and limits

- Benchmarks of "typical" engagement vary by platform, niche and year; the tier values are starting points for calibration.
- Engagement far from typical has honest explanations (a viral post, a dormant audience, a brand or news account that posts a lot).
- A follower drop can be a platform purge of fake accounts, not the creator's doing; spikes can come from press coverage.
- Bluesky and Mastodon numbers are what the public API returns at retrieval time; YouTube rounds subscriber counts.
- The rating rests on a sample of recent posts and comments; say how big the sample was.
