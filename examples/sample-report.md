# SMBF report: Fictional post about a flooded bridge (hand-written illustration, not the output of a real check)

**BULLSHIT LEVEL: 861 / 999**

A meme scale built from named parts, not a verdict.

**Subject:** url: `https://x.com/fictional_account/status/1000000000000000001`; platform: x; author_handle: fictional_account; published: 2026-12-01; retrieved: 2026-12-09; language: en

**Fetch:** stealth: off; backend: http (urllib, one plain GET, no cookies); source: fetched

## Claims

| # | Claim | Type | Verdict | Confidence |
|---|---|---|---|---|
| C1 | This photo shows the Northbridge bridge flooded yesterday. | FACT | FALSE | HIGH |
| C2 | Unemployment in Northbridge rose to 12% in November. | FACT | MIXED | MEDIUM |
| C3 | The mayor is the worst mayor this city ever had. | OPINION | NOT_A_CLAIM (labelled, not judged) | - |
| C4 | The bridge will collapse next year. | PREDICTION | NOT_A_CLAIM (labelled, not judged) | - |

### C1: This photo shows the Northbridge bridge flooded yesterday.

- Quote: "Northbridge bridge flooded yesterday" (post text, sentence 1)
- Rationale: The same photo was published in 2019 by the city archive; it shows an older flood.
- Evidence (1 independent origins):
  - [PRIMARY, REFUTES] `https://archive.example.net/photos/2019/flood-0042` (Northbridge City Archive (fictional))
- Manipulation flags: RECYCLED_MEDIA

### C2: Unemployment in Northbridge rose to 12% in November.

- Rationale: The statistics office reports 12% for youth unemployment; the overall rate is 6.1%.
- Evidence (1 independent origins):
  - [PRIMARY, CONTEXT] `https://stats.example.org/northbridge/2026-11` (Northbridge Statistics Office (fictional))
- Manipulation flags: MISLEADING_BASELINE

### C3: The mayor is the worst mayor this city ever had.

- Rationale: An evaluation: labelled as an opinion, not judged.

### C4: The bridge will collapse next year.

- Rationale: About the future; its premise (the bridge's condition) would be its own FACT claim.

## AI text signals (evidence with a confidence, not a verdict)

- **stock LLM phrasing** (0.30): delve into _heuristic: evidence with a confidence, not a verdict_

## AI media signals (evidence with a confidence, not a verdict)

- **no C2PA manifest** (0.20): c2patool: no Content Credentials in flood-photo.jpg _weak: most real photos have none either; corroboration only_
- **visual artifacts (agent review)** (0.50): warped railing near the left pier; garbled sign text _an agent's visual reading: evidence with a confidence, not a verdict_

## Media files

- **flood-photo.jpg** (image): C2PA: NO_MANIFEST; exiftool: OK

## Account signals (bots, spam, reposts, cross-posts)

- **COPYPASTA** (0.80): near-identical text from 3 accounts

## Coordination (leads for a person to review, not proof)

- **COORDINATED_TEXT** (0.60): 3 accounts posted near-identical text within 0.5 h

## Linked domains

A poster's IP address is not public, and SMBF does not try to obtain it. Only the public infrastructure of linked domains is shown.

- **example.com**: registrar Fictional Registrar Ltd, registered 2026-11-30T10:00:00Z, hosting 192.0.2.10 AS64500 FICTIONAL-NET, flags: domain registered 9 days ago

## BULLSHIT LEVEL parts

| Part | Points | Evidence |
|---|---|---|
| FACT claims (verdicts weighted by centrality, plus manipulation flags) | 621 | C1: FALSE x3 +RECYCLED_MEDIA; C2: MIXED x1 +MISLEADING_BASELINE |
| account signals (bots, spam, reposts, cross-posts) | 120 | COPYPASTA 0.80 |
| coordination (leads, not proof) | 90 | COORDINATED_TEXT 0.60, 3 members |
| AI text | 0 | combined confidence 0.30, weak (below 0.60): 0 points; stock LLM phrasing 0.30 |
| AI media | 30 | combined confidence 0.60, strong (at least 0.60): 30 of 50 points; no C2PA manifest 0.20; visual artifacts (agent review) 0.50 |
| **BULLSHIT LEVEL** | **861 / 999** | |

## Notes

- 2 claim(s) labelled (opinion, prediction, satire or question), not judged, 0 points.

## Limitations

- Fictional example: every name, account, address and number is invented.
