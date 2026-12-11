# Report template

The report is a JSON object (`smbf.report/1`, checked by `smbf.py validate`) rendered to markdown by
`smbf.py render`. `examples/sample-report.json` and `examples/sample-report.md` show a complete fictional one;
`smbf.py template` prints an empty skeleton.

## Fields

| Field | Notes |
|---|---|
| `schema_version` | `smbf.report/1` |
| `status` | `DRAFT` while claims are not researched |
| `subject` | `url`, `platform`, `type` (post, thread, video, image, article, statement, other), `author_handle`, `published`, `retrieved`, `language`, `title`, `text_excerpt` |
| `claims[]` | `id`, `text`, `quote`, `location`, `claim_type`, `centrality` (1-3), `verdict`, `confidence`, `rationale`, `researched`, `evidence[]` (`url`, `source_type`, `stance`, `accessed`, `publisher`, `origin`), `checks`, `manipulation[]`, `fact_checkers[]`, `ai_signals[]` |
| `ai_signals[]` | `signal`, `modality` (`text` or `media`: scored as the separate parts AI text and AI media), `confidence` (0-1), `evidence`, `tool`, `note`. No `verdict`, `label` or `is_ai` field allowed |
| `fetch` | how the text was obtained: `stealth` (true or false, required), `backend` (required), `source`, `tier`, `fallback` |
| `media[]` | files examined: `file`, `kind`, `exif_status`, `c2pa`, `notes` |
| `video_teardown` | optional, from `smbf.py teardown` or `check --teardown`: `status` (OK, SKIPPED, FAILED, NO_FILE), `online` (required; an online run needs `warnings`), `tool` (rea-video, commit 70a0d5e), `shots`, `timeline[]`, `cuts[]`, `made_mix[]`, `transitions`, `text`, `audio`, `hooks[]`, `repeated_shots[]`, `fingerprint`, `signals[]` (`kind` AI_MEDIA, TEMPLATE_MONTAGE, REPEATED_SHOTS, HOOK_ORDER, REUSED_FOOTAGE; `confidence` 0-1; no verdict key), `caveats[]`. See docs/video-teardown.md |
| `influencer_rating` | optional, from `check --rating`: `schema` smbf.rating/1, `public` true, `max` 100, `rating` (integer or null), `status` (OK, INSUFFICIENT_DATA), `coverage`, `parts[]` (`key`, `weight`, `interpretive`, `status` OK, UNKNOWN, VERIFIED, SINGLE_FAMILY, UNVERIFIED, SPLIT; `risk` 0-1 or null; `points`; `source` with `name`, `url`, `retrieved`; `evidence[]`; `judges`), `cross_exam`, `third_party_audits[]`. Its own scale; it never changes the BULLSHIT LEVEL. See docs/influencer-rating.md |
| `account_signals[]` | `kind` (BOT_LIKE, SPAM, REPOST, COPYPASTA, CROSS_POST), `confidence`, `evidence`, `members` |
| `coordination[]` | `kind` (COORDINATED_TEXT, COORDINATED_LINK, BURST), `members` (2+), `confidence`, `evidence` |
| `domains[]` | `domain`, `rdap`, `dns`, `hosting[]`, `redirects[]`, `flags`. Never a poster's IP |
| `handles[]` | `handle`, `opt_in: true`, `public: true`, `sites_found[]` (site, url) |
| `answer_gate` | optional, from `gate --report-json` or `research` plus `gate`: `schema` smbf.answer_gate/1, the `header` (sentence counts per label, `unchecked_untagged` (sentences with no citation, number, date, name or tag that were not checked), first failing gate, `removed`, `marked`, the `entailment` line, source origins, the notice), the `mode` (mark or remove), the `run` it was checked against, `claims` (per claim: its sentences and labels), `sources` (what each cited id was) and the `unbacked_verdicts` (researched FACT claims whose rationale has no surviving sentence). It never changes a verdict. `judges` records how many answered and the mode (`cross-examination`, `single-family`, `single-judge` or `none`); one judge or two of one family are counted as one |
| `red_flags[]` | instruction-like text found in the content |
| `limitations[]` | what was not checked or could not be read |
| `needs_human` | true when a person should decide before the report is used |

## Rendered layout

1. Title and subject.
2. **BULLSHIT LEVEL: N / 999**, then the line "A meme scale built from named parts, not a verdict."
   (Template: `BULLSHIT LEVEL: N / 999`; `--lang pl` renders the same layout in Polish.)
3. Claim table: claim, type, verdict, confidence. Non-FACT claims show "NOT_A_CLAIM (labelled, not judged)".
4. Per claim: quote, rationale, evidence with the number of independent origins, manipulation flags,
   fact-checkers, AI signals, hints.
   When the gate ran, the rationale carries its marks in place (`[UNSUPPORTED G#: reason]`, `[single source]`) and the section
   "Answer gate" follows the claims: counts per label, the count of sentences that were not checked, the first failing gate, the entailment line and the sources cited.
5. AI text signals and AI media signals (two sections, each with its own evidence and confidence), media files,
   the video teardown (when one ran; evidence, offline or ONLINE stated), the influencer rating (when asked; INFLUENCER RATING: N / 100 with coverage), account signals, coordination.
   A `Fetch` line under the subject says plainly `stealth: on` or `stealth: off` and names the backend.
6. Linked domains, opened by the note that a poster's IP is not public and is not collected.
7. Handle lookups (only when opted in).
8. BULLSHIT LEVEL parts table (the AI text and AI media rows show combined confidence and strong or weak), notes,
   red flags, limitations.
