# Modifications to rea-video (Apache-2.0 section 4b)

This directory holds a vendored copy of **rea-video** by JuneYaooo (https://github.com/JuneYaooo/rea-video),
Apache License 2.0, copied from the audited commit **70a0d5ea314329a617d493ab5b4c9eddcdd1365c** (70a0d5e).
`LICENSE` and `NOTICE` are the author's, unchanged. SMBF is Apache-2.0 as well; this directory keeps the author's own LICENSE and NOTICE.
Every changed file starts with a line "SMBF NOTICE (Apache-2.0 section 4b): modified from rea-video 70a0d5e ...".
Modified for SMBF on 2026-12-09.

Not changed: the analysis code (shot detection, classification, audio, packaging, overlay, survey, review, moments,
report and VIDEO.md writers) and the capability map files, byte for byte.

## Not included

- The **ChatCut** part (the author's sponsor) and the vendor installer (`scripts/install_skill.sh`, `references/chatcut.md`): never copied.
- `rea_video/integrations/` (the Capsule Cinema bridge): removed. Nothing here starts another program or spends money.
- The tests, docs, i18n and eval folders of the upstream repository.

## Changed files

| File | Change |
|---|---|
| rea_video/_offline.py | NEW (not upstream). The offline gate: `allowed()` is true only when the environment variable `SMBF_TEARDOWN_ALLOW_ONLINE=1` is set, which SMBF does only for `--teardown-allow-online`. |
| rea_video/util.py | `fetch()` (the one function that downloads a model on first use) calls the gate first and raises `OnlineBlocked` offline. Models must be cached in `$REA_VIDEO_MODELS`. |
| rea_video/vlm.py | `VLMClient._post` calls the gate; `make_client()` returns None offline, so no VLM client can exist. |
| rea_video/gemini.py | `configured()` is false offline; `GeminiClient._call` calls the gate. |
| rea_video/cli.py | Commands removed: `capsule`, `remake-plan`, `remake-run`, `capsule-draft`, `assemble`, `compare`, `remake`, `code-remake`, `drive`, `eval`, `plan`, `models`, `correct`, `prefs`, `memory` (they hand footage to other tools, plan paid generation or write preferences). Kept: `decompose`, `survey`, `review`, `apply-review`, `summary`, `moments`, `tiles`, `frames`, `stems`, `probe`, `videomd`, `pdf`, `clean-paths`. `--vlm` (and `prefs vlm=on`) and `--env-file` exit with "blocked ... needs the owner's yes" unless online is allowed; no `.env` is read offline. |

Text printed by the kept commands may still mention the removed commands (for example "rea-video remake"); they do
not exist in this copy. Do not update the pin without a new audit.

## How to check

`python -m pytest tests/test_teardown.py` (the gate, the marked files, the missing commands, no ChatCut text).
