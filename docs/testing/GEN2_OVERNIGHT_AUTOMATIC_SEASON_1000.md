# Generated 1,000-player automatic Entry and season proof

Product runtime: `f1d8d0ddd93d78e94165dc10e550dd9e68b1b59d`.
Witness-only checkout: `6e09d5fe193e34dc48270f2d2aa3a7ad859d70e5`
(tree `c4b7a1e9c8d05ee75f5af77468f5550fe3a56f11`), carrying the
previously reviewed harness from `6f2bf89713230568d6acf6b7dbcc31cea3d1c0bc`
without runtime changes. The environment was Linux, with versioned
`config/world_packages` available and no private data. The fully generated
calendar contains eight reviewed synthetic editions across S1 W9, W23, W37,
and W52. This is not FAX, ATP, or release acceptance.

```sh
PYTHONPATH=src:. python -m pytest -q tests/tools/test_gen2_auto_entry_scale_witness.py
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_full_season \
  --players 1000 --reuse-saved-view --concrete-availability --progress /tmp/generated-season-1000.jsonl
```

12 fixture checks passed. The first invocation stopped before creating a
database because sparse checkout had omitted `config`; the measured trial
includes that tracked configuration. The witness submits normal exact-head
managed HTTP Preview/Execute/Save with actual tournament slots and signed
automatic Entry decisions. No hosted workflow or manual field assignment.

## Measured milestones

- Clean S1 W5 Saved at 40.546 s; 10 signed revisions and 0 actual tournament confirmations.
- Clean S1 W10 Saved at 106.715 s; 31 signed revisions and 2 actual tournament confirmations.
- Clean S1 W24 Saved at 300.441 s; 65 signed revisions, 23 week transitions and four actual tournament confirmations. A separate temporary byte copy matched the digest after the clean Save.
- Clean S1 W38 Saved at 604.505 s; 99 signed revisions, 37 week transitions and six actual tournament confirmations.
- Clean S1 W52 arrival Saved at 888.259 s; 123 signed revisions, 51 week transitions, eight draws and six previously confirmed editions. The two final-week editions remain unplayed at this checkpoint.

An intermediate Saved milestone is not an independent cold-audit or a completed season. The JSONL records its exact current scope.

## Released W52 results and exact cold S2 W1

- Actual W52 matches played and signed Saved at 953.106 s: both final
  editions (15 matches) confirmed; all eight editions completed.
- S2 W1 published and separately cold reopened at 994.918 s (fresh
  process/view 14.174 s). Same exact signed root and sporting projections.
  The published rankings include 17 W52 award rows.
- Eight owned editions, 60 actual matches, 3,092 rallies, 12 real
  qualifying winners in Main, and 68 total awards. All 1,000 original
  player identities retained, including eight retired. No historic
  contribution loss or miscount due to retirement.
- Eight exact Main cuts, eight Final Commitment fields and 32 actual Q
  candidate records, 12 head-bound deadlines, no incorrect cutoff
  warning; no forecast enabled.
- 134 signed revisions, terminal head
  `gen2-saved-58040fe6ffd74aefa633393edd165e14`, root
  `7f8cba35b7dff8422bbe4bea8ad7d95408c2da36cb263452ed56be386e74ffb4`,
  SQLite SHA-256 `f2d68bfd240b036f1162cedd655c4e50ab8440d9b7ff96ab4f2348aaf88d727f`
  (97,497,088 B). No database files committed.
- Observation of one generated execution, not an A/B comparison with
  earlier runs. Hosted workflows and protected real careers not used.

## Independent verification and resource bounds

The independent anchor-free audit started at the signed genesis and
verified 133 commands and 133 descendants through the exact terminal
head in 206.398 s. It matched the Saved SQLite digest without mutation.
The terminal SQLite and exact read-only temporary copy matched, SQLite
quick_check returned ok, and there was no draft or pending WAL data.

Total 1,201.359 s, child CPU 1,082.848 s; sampled aggregate peak RSS
2,272,172 KiB (4,463 samples, at most seven processes). Largest child
peak RSS 1,899,892 KiB. SQLite peaked at 97,497,088 B; WAL sampled peak
5,496,112 B and terminal WAL zero bytes. Other activity shared the
Linux host, so these are observed values, not target-machine estimates.
