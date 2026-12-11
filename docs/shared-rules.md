# Shared rules and shared modules

SMBF 0.3.0 carries three modules whose source is shared with the other Bullshit Firewall tools (the family): **guru** (courses,
coaches and money claims, ported from the sibling GBF), **trend** and **deepfake**. This page says which version of each rule pack
and which shared file this repository holds, with the sha256 of each, so that any two tools of the family can be compared without
trusting a sentence. The tests (`tests/test_shared_modules.py`) read this page and fail when a copy no longer matches.

## How a copy is made

The shared source has one home, the family's `shared/modules/` folder (outside this repository). A tool copies it with the
source's own script, `copy_to_repo.py --prefix smbf --scripts <scripts> --tests <tests>`. The only change allowed between the source
and a copy is the repository prefix: `bf_guru*`, `bf_trend` and `bf_deepfake` become `smbf_guru*`, `smbf_trend` and `smbf_deepfake`
in file names and in imports. Rule files, test fixtures and the screenshot maker are copied byte for byte. Hashes are over the
LF form of a file (this repository keeps LF).

- **source hash**: sha256 of the file in the shared source.
- **copy hash**: sha256 of this repository's file.
- **conformity**: a copy conforms when its LF bytes equal the source's LF bytes with the prefix applied (code and tests) or the source's
  bytes unchanged (rules, fixtures, support file). For rules, fixtures and the support file the two hashes are therefore equal.

To check without writing anything: `python copy_to_repo.py --prefix smbf --scripts skills/social-media-bullshit-firewall/scripts --tests tests --check`.
A change to a shared file is made in the shared source first, announced there, and copied; it is never edited here alone.

## Rule packs

| pack | schema | version | sha256 (LF) | origin |
|---|---|---|---|---|
| `rules/catfish.json` | `bf.rules/1` | 1 | `668af2ca42a0cacda187c90672a4588fa48c1c3d8fe7ae13f6e6939c855b7912` | SMBF only |
| `rules/funnel.json` | `gbf.rules/1` | 1 | `12e46770f52f64a64d14e93a6b643e17893b380885c11bdb4122b83fdf69cd78` | shared source (byte for byte) |
| `rules/money-claims.json` | `bf.rulepack/1` | 1 | `2a5148c54ca9394432a94ac9ff3ab2b253b4b4a99366b9c95622bad364b8026f` | shared source (byte for byte) |
| `rules/testimonials.json` | `gbf.rules/1` | 1 | `989a6da0f98dc0bde9ef7f6202020717b4a75d28b65c015d5e5f769488b1a4a6` | shared source (byte for byte) |
| `rules/trend.json` | `bf.rules/1` | 1 | `095348efafa8535f43722f710bda26d07944df0daf5817431f8e46ff9d20b313` | shared source (byte for byte) |

The packs live in `skills/social-media-bullshit-firewall/scripts/rules/`. After `pip install .` they are installed under
`<prefix>/share/smbf/rules/`, and a module looks there when the folder next to it is missing. The money-claims pack is the same
file in every tool of the family, so a claim is matched by the same words everywhere.

## Shared modules (source release 1.0)

Each module result carries `data.source_version`: `1` for guru, trend and deepfake. A bump of that number means the rules or the
signal kinds changed, and the family's changelog says so.

| module | kind | shared source file | this repository | source sha256 | copy sha256 |
|---|---|---|---|---|---|
| guru | code | `guru/bf_guru.py` | `skills/social-media-bullshit-firewall/scripts/smbf_guru.py` | `5d70e6e7d571cf56b3f9a7115dde85b551585d3bbc585fd8a6a319a22fb94661` | `c5dd1b24254c519056ff95d0de9d1f1fed7dfc837aaa0aa61fad67210d41b7ba` |
| guru | code | `guru/bf_guru_business.py` | `skills/social-media-bullshit-firewall/scripts/smbf_guru_business.py` | `b34396f03e85bcc782528cdc9f8002fbd4163ce8d189e20e325154a48851a9e6` | `f4a13b76415af9bf96b7c8e43feddb3326234f1e3920be14cf9871b50cf64df4` |
| guru | code | `guru/bf_guru_content.py` | `skills/social-media-bullshit-firewall/scripts/smbf_guru_content.py` | `b6591744eec7f95d0304ff0cb071238b51f37253a635bba121b178247223bb2e` | `9c04543519382254635a83cc4ede4172b2665ac49938cb3882fed6940ac67304` |
| guru | code | `guru/bf_guru_domains.py` | `skills/social-media-bullshit-firewall/scripts/smbf_guru_domains.py` | `8d204890fd48d6639eeffeaed50e87a56afbf69b1997a22b4efc07fa2b8ccd03` | `ff568ac69712d5639ff2fae639246e0f07554e4c740988c5519970e8d216736e` |
| guru | code | `guru/bf_guru_funnel.py` | `skills/social-media-bullshit-firewall/scripts/smbf_guru_funnel.py` | `0b017c29fb6be770e95322f33b87e4a96eec4238f687940a98021baef83ea033` | `220b072302d15f4734565b830bb0196437d4456ffaa6abd3afcfd9fdbff2e30f` |
| guru | code | `guru/bf_guru_money.py` | `skills/social-media-bullshit-firewall/scripts/smbf_guru_money.py` | `8b824b54564acc9f644351587d8f38bf37987557ff6839c4ef063da537984bcc` | `21b16c38ebd29582eb20628424f5eae8a5954bfcb45fc630449649c0bffa453d` |
| guru | code | `guru/bf_guru_shot.py` | `skills/social-media-bullshit-firewall/scripts/smbf_guru_shot.py` | `0ef36f7d63f9b4c04608105457a73d810ea09f2001cf512d22765fc89cb161ad` | `4bd8bd22bb4934d37a5200cd1607419100132eccadf176e7cf7a1de5ede3b7c1` |
| guru | code | `guru/bf_guru_testimonials.py` | `skills/social-media-bullshit-firewall/scripts/smbf_guru_testimonials.py` | `6a2121b593bed751e3d087de6d40ff450d0bdcb3eeb39748b2c9d1cbd684c5e8` | `97d39b1d0b88a067f315dbc92626d31f6d6487e76198eba0eb56de5c63b263b9` |
| guru | rules | `guru/rules/funnel.json` | `skills/social-media-bullshit-firewall/scripts/rules/funnel.json` | `12e46770f52f64a64d14e93a6b643e17893b380885c11bdb4122b83fdf69cd78` | `12e46770f52f64a64d14e93a6b643e17893b380885c11bdb4122b83fdf69cd78` |
| guru | rules | `guru/rules/money-claims.json` | `skills/social-media-bullshit-firewall/scripts/rules/money-claims.json` | `2a5148c54ca9394432a94ac9ff3ab2b253b4b4a99366b9c95622bad364b8026f` | `2a5148c54ca9394432a94ac9ff3ab2b253b4b4a99366b9c95622bad364b8026f` |
| guru | rules | `guru/rules/testimonials.json` | `skills/social-media-bullshit-firewall/scripts/rules/testimonials.json` | `989a6da0f98dc0bde9ef7f6202020717b4a75d28b65c015d5e5f769488b1a4a6` | `989a6da0f98dc0bde9ef7f6202020717b4a75d28b65c015d5e5f769488b1a4a6` |
| guru | test | `guru/tests/test_guru.py` | `tests/test_guru.py` | `7de9678880c8f856ac52f9b1affbcf3b06493f680c59e5a8e2c832ff80f8fdbd` | `867b9344a4dc4311f8dc6f7ca80de302602c7acc78f51c48a8e0ad068e1e485e` |
| guru | test | `guru/tests/test_guru_business.py` | `tests/test_guru_business.py` | `754b23b18e9931af006a493347baa968b83332ea3f242eee8946dc762c1370d2` | `fbc4f76a0688181d99d9ce8f9f5ce9752082f524cf136d42e7252b471ae971e8` |
| guru | test | `guru/tests/test_guru_content.py` | `tests/test_guru_content.py` | `08a5cd54561b571009ed152c58ded65cb96d71a8e97bfd9449e98e666c733312` | `5f1fedfdba4aabe538aa0897b597c86ffe4ee1f4cbcc410376b70c22f452b44b` |
| guru | test | `guru/tests/test_guru_domains.py` | `tests/test_guru_domains.py` | `cf3b3c3412ba1a6e88ce600b130f2b62d5dad5a3d51aa5c40b3d3b717707cd17` | `ff0a717acfb2f6151df4ac08dfdc6a3bf1e83a87c6f20670cd5d337731531e3b` |
| guru | test | `guru/tests/test_guru_funnel.py` | `tests/test_guru_funnel.py` | `7d9dc6b30447fc9ab23bf24109055188bcf3e031d357b131e01c1b05a97cf5a7` | `7657353c05c10c320789625c78e7a5b5bca855435bf6a2d77b4c85015a3aea0c` |
| guru | test | `guru/tests/test_guru_honest_control.py` | `tests/test_guru_honest_control.py` | `583d0c2c09f0689c474fe15eef3b8998c38ce1bc527a7cfd65dafedb26675463` | `00a610d0b3ac510851aa79d42fe07b4c059a3be5fdbfe353a161a7c85fa875b6` |
| guru | test | `guru/tests/test_guru_money.py` | `tests/test_guru_money.py` | `11aa78096173044ffec34c0eba618178d02dce78d12823bfdcf2b7934899ae0b` | `a3241342ebf42e21b0295f6e9668eee5a7b062e841e7f662fe18503d35bee8b8` |
| guru | test | `guru/tests/test_guru_shot.py` | `tests/test_guru_shot.py` | `6980515d5366a4697b5ccbe0d14a8a2df7b2bd5e4eca6fab21abaaff189aae1f` | `632c59a7f81654ae7faabab6b254c8c6d31b9b1ceaaf3445c6ab8bd9f583b6be` |
| guru | test | `guru/tests/test_guru_testimonials.py` | `tests/test_guru_testimonials.py` | `604e1219f38ce24968dce1201f0a763f1240f01b25f01ba135dba18817f18448` | `e30fe8324b817e9e79db1f6407b865adc1902b3d666051575076383d98dd2a45` |
| guru | support | `guru/tests/make_shots.py` | `tests/make_shots.py` | `16b9aef10b5f2e3614d38aff3700ac032f541021b1512f7dc4d85f5e9e5bc799` | `16b9aef10b5f2e3614d38aff3700ac032f541021b1512f7dc4d85f5e9e5bc799` |
| guru | fixture | `guru/tests/fixtures/domains_export_gbf.v1.json` | `tests/fixtures/domains_export_gbf.v1.json` | `ec42ad6041f51264ce62d6451c148ab3850d72175914eb26c1dcae9ce3623941` | `ec42ad6041f51264ce62d6451c148ab3850d72175914eb26c1dcae9ce3623941` |
| guru | fixture | `guru/tests/fixtures/money_golden.v1.json` | `tests/fixtures/money_golden.v1.json` | `c8a4cf041f2797df4341b69946fc99aa5a6cb907210c51f68284cc42d4cbb552` | `c8a4cf041f2797df4341b69946fc99aa5a6cb907210c51f68284cc42d4cbb552` |
| trend | code | `trend/bf_trend.py` | `skills/social-media-bullshit-firewall/scripts/smbf_trend.py` | `217b0b8f41e6ae3b22102759e4bec262973182cd335bda1232896b8ae38ea4bb` | `70c1800c7637aebbb1c5ce9e59e87704bb01f51c4866d1ab051a9efa1c6cbd28` |
| trend | rules | `trend/rules/trend.json` | `skills/social-media-bullshit-firewall/scripts/rules/trend.json` | `095348efafa8535f43722f710bda26d07944df0daf5817431f8e46ff9d20b313` | `095348efafa8535f43722f710bda26d07944df0daf5817431f8e46ff9d20b313` |
| trend | test | `trend/tests/test_trend.py` | `tests/test_trend.py` | `40889249ddc841420f51d2567ef6efb9d47b36b10969ec1253861dc477c52789` | `33fe305fa2d01dde551ab91501a3c24996f86fe879de274d6da3bb7b7d2ed93a` |
| deepfake | code | `deepfake/bf_deepfake.py` | `skills/social-media-bullshit-firewall/scripts/smbf_deepfake.py` | `05518a6e38699a40d26ee70923ca6f5cc975ad136b33110e1c3932891d460ce9` | `8174b32cfb876b1b7d06942f4b61f6baf92beae51e6b3127d91f2690646fe42b` |
| deepfake | test | `deepfake/tests/test_deepfake.py` | `tests/test_deepfake.py` | `184f168df23dfe762d62625aa2f71401819a54939a19fbbc97b82304c9ff9bb5` | `b4064740b6dce918d76efd74f52e3d855b4eda5905f881dd5fc347a3aab56915` |

## What is not shared

The modules money, career, ads, reviews, catfish, youtube and call_spbf are SMBF's own (`smbf_mod_*.py`). The money module reads the
same `money-claims` pack through the shared guru code but adds screenshot and history reading of its own. `rules/catfish.json` is
SMBF's own pack. Nothing in this repository is changed in a shared file; a shared file that must differ is a defect to report in
the shared source.
