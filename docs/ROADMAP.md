# Roadmap

- 0.1 (this release, local): schema, validator, BULLSHIT LEVEL 0-999, renderer en/pl, claim candidates,
  signals, ingestion with fallbacks, RDAP/DNS/hosting/redirects, maigret adapter, judge pack and comparison,
  MCP server, offline tests.
- 0.2 (local, done): media path (exiftool, c2patool, yt-dlp, ffmpeg frames, rapidocr, faster-whisper), real
  opt-in stealth fetch, AI text and AI media as separate parts, WHOIS fallback.
- 0.3 (local, done): deep-research engine, answer gate, opt-in one-name account check, public readers, MCP tools for the
  research steps, the gate and the readers.
- 0.3 modules (local, done): the ten optional modules (money, trend, career, ads, reviews, the dormant SPBF call, catfish, youtube, guru and
  the deepfake skeleton), the report key `modules` and the part `modules` of the level, the family block `bf.verdict/1`, BURST from the
  pipeline, shared source for guru, trend and deepfake.
- Later, modules: a real deepfake detector (pixel and frame, audio, lip-sync and voice-clone checks); reverse image search of a catfish
  photo and OCR of a YouTube thumbnail; the SPBF command line once SPBF fixes its own (the call is built on an assumed
  `spbf <ads|reviews> --text=... --json`); a labelled evaluation set per module to calibrate the confidences; more rule packs (more
  languages); the other tools of the family reading the same `bf.verdict/1` block.
- 0.4: fact-checker lookup (ClaimReview), reverse-image leads, more search providers (configured by the user, keys only from the
  environment); a by-hand re-check of the account-name rules before each release; a live run of the Internet Archive reader when
  the service is healthy; more optional page-text backends; screenshot fallback.
- Later: evaluation set of fictional and public cases with expected verdicts; calibration of the weights and
  thresholds with the maintainers.
