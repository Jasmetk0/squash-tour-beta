# Generated 128-player automatic Entry: two W52 seasons

Product runtime `4fcf714a7f88255f68be2e360d9c9628f81a638d`; witness-only
tree `c5d30866a9e95c5d2b414e3a95ef58be8d1d2dca`
(tree hash `50d503c466ad73c62bee1d578c1ddde8f7695dca`).
Newly generated Linux scenario with an explicit **three-season** initial
calendar horizon (so two seasons can close), 128 players and eight
synthetic Q/Main editions: one pair at W9 and one pair at W52 in each of
the first two seasons. No changes to runtime, existing careers, RNG policy,
or hosted workflows. Exact concrete decision policy, no optional forecast.

```sh
PYTHONPATH=src:. python -m pytest -q tests/tools/test_gen2_auto_entry_scale_witness.py \
  tests/tools/test_gen2_auto_entry_two_completed_seasons.py
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_two_completed_seasons \
  --players 128 --progress /tmp/generated-two-seasons-128.jsonl
```

13 fixture controls passed on the exact witness. The product Preview,
Execute and Save use the real native Calendar Tour loopback HTTP route; no player field
is supplied by hand. Timings describe a correctness run on a shared
Linux host, not a controlled comparison with the one-season witness.

## Intermediate measured scope

- S1 W5: clean Saved in 14.607s, 10 signed revisions; 0 tournament confirmations for that season.
- S1 W10: clean Saved in 38.757s, 31 signed revisions; 2 tournament confirmations for that season.

These entries do not claim completed seasons, cold reopen, or terminal replay.

### First completed season

S1 W52 played in 249.284s and Saved.
S2 W1 reopened cold in 12.380s at elapsed 281.511s.
Four completed editions, 30 real matches, 1,533 rallies, six real Q
winners in Main and 34 published ranking awards. The final-week two
editions accounted for 15 matches. Exact head `gen2-saved-e3f70147af384d138f894a56d690217a`, root
`e1ea29066215d1f0585f3edc34c4bcfe71ee34d2ff402a307ecae71ffed2bb1a`, SQLite `111ad3e140c93bcc8f483e37f442c4cd68077547b8014bdc79fee3c44c74f91d`.
Second-season play and final full replay are still pending.

### S2 W10 expiry and continued play

At 478.100s, the two published S1 W9 editions were no longer
counted in the live ranking; their signed historical results remained.
Both later S1 W52 editions still counted, and the two newly played
S2 W9 editions published their points. Clean S2 W10 had 123
signed revisions and SQLite SHA-256 `d949aeb8269b782212aa6e99ecded1096d786b1178c0a8cf082154c0bb61d003`.
