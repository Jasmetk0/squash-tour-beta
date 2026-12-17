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

An intermediate Saved milestone is not an independent cold-audit or a completed season. The JSONL records its exact current scope.
