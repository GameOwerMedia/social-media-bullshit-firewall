# Verdict scale and BULLSHIT LEVEL

## Claim types

| Type | Meaning | Verdict |
|---|---|---|
| FACT | Can in principle be shown true or false by evidence | one of the verdicts below |
| OPINION | An evaluation or preference ("the worst mayor ever") | NOT_A_CLAIM: labelled as an opinion, never false |
| PREDICTION | About the future | NOT_A_CLAIM; check its factual premise as its own FACT claim |
| SATIRE | Parody or humour | NOT_A_CLAIM; if spread as news, "this happened" is a FACT claim |
| QUESTION | A real or rhetorical question | NOT_A_CLAIM; check what it implies as a FACT claim |

## Verdicts for FACT claims

| Verdict | Use when |
|---|---|
| TRUE | Accurate, nothing material missing |
| MOSTLY_TRUE | Accurate on the point that matters; a minor error |
| MIXED | Substantial parts true and substantial parts false |
| MISLEADING | Literally accurate in part, but framing, omission, baseline or timing gives a wrong impression |
| MOSTLY_FALSE | A grain of truth, the core is wrong |
| FALSE | Contradicted by the evidence, or fabricated |
| UNVERIFIABLE | A documented search could neither confirm nor refute it; say what would settle it |
| UNREACHABLE | The source is behind a login, paywall or CAPTCHA, deleted or region-locked |

Confidence: HIGH needs a PRIMARY source or two independent origins; MEDIUM one good source; LOW otherwise.

Manipulation codes: OUT_OF_CONTEXT_QUOTE, FABRICATED_QUOTE, FALSE_ATTRIBUTION, RECYCLED_MEDIA, FALSE_DATE,
FALSE_PLACE, MANIPULATED_MEDIA, CHERRY_PICKED_DATA, MISLEADING_BASELINE, IMPOSTER_ACCOUNT, SATIRE_AS_NEWS.

AI generation is not a verdict. "The image was generated" is a hypothesis; the verdict is about what the claim
says. AI-generation signals are listed as evidence with a confidence, in two named parts, **AI text** and
**AI media**, each with its own evidence list and confidence.

## BULLSHIT LEVEL (0 to 999)

The report header is **BULLSHIT LEVEL: N / 999** followed by "A meme scale built from named parts, not a
verdict." Template: `BULLSHIT LEVEL: N / 999`. `LEVEL_MAX = 999` in `smbf_score.py`; the whole family (AIBF, FNBF
and SMBF) uses the scale 0-999.

### Parts

| Part | Weight | How |
|---|---|---|
| claims | 700 | per researched FACT claim: verdict points below + 100 per distinct manipulation code (max 300, claim max 1000); weighted mean by centrality (1-3); x 700 / 1000 |
| account | 150 | 150 x the strongest confidence of BOT_LIKE, SPAM, REPOST, COPYPASTA, CROSS_POST |
| coordination | 150 | 150 x the strongest confidence of COORDINATED_TEXT, COORDINATED_LINK, BURST |
| AI text | up to 50 | AI signals of the text (modality `text`), see below |
| AI media | up to 50 | AI signals of images, video and audio (modality `media`), see below |
| modules | 150 | only when the report has the key `modules`: 150 x the strongest confidence of the module signals that no other part counts, see below |

Verdict points (taken from FNBF): TRUE 0, MOSTLY_TRUE 100, UNVERIFIABLE 250, MIXED 450, MISLEADING 650,
MOSTLY_FALSE 750, FALSE 1000; UNREACHABLE is counted separately and adds nothing. Opinions, predictions, satire
and questions add nothing. Draft claims (`"researched": false`) add nothing until they are researched.

### AI text and AI media (decision of 2026-12-09)

Text and media are scored apart, so a strong image signal cannot lift a weak text signal and the reverse. Each
signal in the report has a `modality` (`text` or `media`). Per part:

1. combined confidence = 1 - product(1 - c) over the part's signals (independent signals add up; one signal never
   exceeds its own confidence);
2. strong when the combined confidence is at least 0.60, otherwise weak;
3. points = round(50 x combined confidence) when strong, **0 when weak**.

Strong examples: media with no C2PA manifest (0.20) plus visual artifacts found by an agent (0.50) = 0.60 = 30
points; a generator named in the metadata (0.60) alone = 30, a C2PA manifest that records AI creation (0.90) alone = 45, leftover chatbot boilerplate in the text (0.80) alone = 40; several independent text signals (0.4, 0.4, 0.4 = 0.78
= 39). Weak examples: one stock-phrase hit in the text (0.30) = 0; no C2PA manifest alone (0.20) = 0. A weak part
is still listed, with its evidence and confidence. AI signals stay evidence, never a verdict.

Total = min(999, sum of parts), rounded per part. Same report, same number.

### Video teardown (rea-video): what counts and what does not

The section "Video teardown (rea-video)" is evidence for a person to read. Decision (2026-12-09), careful on purpose:

- Only the signals of kind AI_MEDIA enter the level, and only as ordinary AI media signals (modality `media`) under the rule above:
  they count when the AI media part reaches a combined confidence of 0.60. The teardown's own estimates are capped so that
  one of them can never get there alone: the share of runtime estimated as AI video 0.30 (0.50 after an agent looked at the
  frames and applied the review), a soundtrack leaning towards AI at most 0.25, an AIGC label found in the container
  metadata 0.80 (a declared label, not a measurement).
- Template montage (at most 0.50), repeated shots (0.30 to 0.45), hook order (0.20 to 0.40) and reused footage found by
  `--compare-with` (0.40 to 0.85, perceptual hash) are listed with their evidence and add **0 points**. Honest creators use
  templates and hooks too, and visual similarity is not proof of copying. A person can turn a confirmed recycled-footage case
  into the manipulation code RECYCLED_MEDIA on the claim it belongs to.
- The tool's own labels (live action, AI video, 3D, render) come from a small self-measured test set; the report says so.

Example: a 43 s clip estimated at 67% AI video (0.25), AI-leaning music (0.21) and no C2PA manifest (0.20) combine to 0.53:
weak, 0 points. With a C2PA manifest that records AI creation (0.90) the part is strong on its own, as before.

Worked example (examples/sample-report.json): C1 FALSE + RECYCLED_MEDIA (1000, centrality 3), C2 MIXED +
MISLEADING_BASELINE (550, centrality 1): (3000 + 550) / 4000 x 700 = 621; COPYPASTA 0.8 x 150 = 120;
COORDINATED_TEXT 0.6 x 150 = 90; AI text: one weak signal (0.30) = 0; AI media: no C2PA 0.20 + visual artifacts 0.50
= combined 0.60, strong = 30. 621 + 120 + 90 + 0 + 30 = **BULLSHIT LEVEL: 861 / 999**.

### Modules (0.3.0)

A report may carry the optional key `modules` (docs/modules.md). Each module result adds evidence, and the level counts it like this:

1. Only a module with status `OK` counts. `SKIPPED`, `BLOCKED_BY_SITE`, `NO_INPUT` and `FAILED` add nothing, and a module that did not run
   cannot carry signals (the validator refuses it).
2. A signal is counted once, by its `id` (the hash of its kind and its evidence), even if two modules report it.
3. An AI signal of a module (`modality` text or media) joins the AI text or AI media part and follows the rule above (strong at 0.60,
   at most 50 points). Signals of the trend module, and the coordination kinds, join **coordination**. An account kind (for example
   `BOT_LIKE` from the catfish module) joins **account signals**. Those three parts keep their weights, so a module never adds more than
   the part's own cap.
4. Everything else forms the part **modules**: round(150 x the strongest confidence). One strong signal gives its share; ten weak ones do
   not add up. The part exists, and the weight 150 is shown, only when the report has `modules`.
5. A report without `modules` is scored exactly as before: same parts, same weights, same number.

Worked example (examples/sample-report.json plus the money module run on examples/modules/money.json): the money module reports
MONEY_RETURN_EXTREME at 0.8 (and weaker signals), so the part modules is 0.8 x 150 = 120. 861 + 120 = **BULLSHIT LEVEL: 981 / 999**.
The total is capped at 999.

The family block `bf.verdict/1` (`smbf.py family report.json`, and the key `family` of every `report.json` that `check` writes) repeats the
level, the parts (with their maxima), one finding per judged FACT claim, the signals (module signals as `module:KIND`) and the limits for
the other Bullshit Firewall tools. SMBF has no bands, so its `label` is null.

## Influencer rating (0 to 100)

A separate scale for a PUBLIC account (smbf_rating.py, schema smbf.rating/1, docs/influencer-rating.md):
**INFLUENCER RATING: N / 100**, risk, higher = more red flags, with its coverage. It never changes the BULLSHIT
LEVEL, has no bands and is not a verdict about a person.

| Part | Weight | Kind | Risk (0 to 1) |
|---|---|---|---|
| engagement | 20 | numeric | median (likes + comments + reposts) / followers over own recent posts (3+), against a typical rate by size: nano <10k 4.0%, micro 10k-100k 2.0%, mid 100k-1M 1.2%, macro 1M+ 0.6%. Ratio < 0.1: 0.8; < 0.3: 0.5; > 10: 0.5; > 3: 0.2; else 0 |
| growth | 20 | numeric | follower history (5+ dated points): a spike or drop is a daily change above 5x the median daily change, 1% of followers and 500; 0.3 per spike + 0.2 per drop, max 0.9 |
| follow_ratio | 10 | numeric | following >= 1000 and following/followers >= 20: 0.7; >= 1: 0.4; following >= 5000 and >= 0.5: 0.1; else 0 |
| age_cadence | 10 | numeric | lifetime posts per day >= 72: 0.7, >= 24: 0.4; under 90 days old with 100k+ followers: 0.5; recent cadence (10+ posts) >= 72/day: 0.6, >= 24/day: 0.3; the highest counts |
| reposts | 10 | numeric | repost share above 50% adds up to 0.5; plus the share of near-identical own posts (shingles, Jaccard >= 0.7); max 0.9 |
| comments | 10 | interpretive | heuristic: near-identical, generic or emoji-only, digit-run handles, bait phrases in a sample of 10+ comments |
| fact_checks | 15 | interpretive | researched FACT claims by this author in local SMBF reports (3+): FALSE 1.0, MOSTLY_FALSE 0.75, MISLEADING 0.65, else 0; mean |
| ai_content | 5 | interpretive | share of own posts of 20+ words whose AI text signals combine to 0.60 or more |

Rating = round(100 x sum(weight x risk) / known weight) over the parts that count; coverage = known weight. Coverage
below 40: no number (INSUFFICIENT_DATA). A part without data is UNKNOWN, never zero, and is left out.

Interpretive parts count only after two judges of DIFFERENT model families (smbf_crossexam) agree within 0.20:
VERIFIED, the lower of the two risks is used, never an average. One family or one judge: SINGLE_FAMILY; none or an
unknown family: UNVERIFIED; further apart: SPLIT. Those are shown and add nothing. Numeric parts need no judges.

Example (tests/fixtures/rating/input_ok.json, fictional account, 290k followers): engagement 0.8 x 20 = 16, growth
one spike 0.5 x 20 = 10, follow ratio 0, age and cadence 0, reposts 0.2 x 10 = 2, comments VERIFIED (claude 0.45,
gemini 0.35, lower 0.35) x 10 = 3.5, fact checks and AI content unknown. Known weight 80: 31.5 / 80 x 100 =
**INFLUENCER RATING: 39 / 100**, coverage 80. Without judges the comments part is UNVERIFIED: 28 / 70 = 40.

### Open decisions

- The weights 700/150/150 and the part modules (150) are starting values; the AI maxima (50 + 50) and the 0.60 threshold are a project decision.
- Whether a valid C2PA manifest that says the content was created by AI should count alone (now: it is one
  strong signal, 0.90).
- Whether to add verdict bands (for example a label from 650 up); there are none now, on purpose.
