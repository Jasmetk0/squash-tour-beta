# Exact synthetic S2 W10 continuation, staged

No new simulation was launched. Run only if the previous audit/releases grant
headroom and the local cutoff allows, using the bounded hydration candidate.
The launcher pins the 203-revision W10 source hash/identity, authenticates
receipts against all ancestry commands, forbids Working Draft and nonempty
source WAL, and modifies only a byte-identical disposable copy. W9 and all of
S1 are retained evidence, not replayed or resimulated by this launcher.

Run the existing season proof from targets W24, W35, W52, then actual W52
play, ordinary rollover and the cold S3 W1 witness. Before the first write,
verify W10 expiry and preserve all S1 signed results for exact equality after
rollover. Ordinary independent end-to-end replay is not started by this
launcher. It is a separately admitted evidence step.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_second_year_continuation \
  --source /exact/career.sqlite --work /new/disposable-work \
  --progress /new/progress.jsonl --deadline 2026-12-18T08:30:00+01:00
```

Admission: RAM 4608 MiB, free filesystem 1280 MiB; active: 2250/512 MiB,
bounded per-pause and at most 120 s cumulative. Checks occur before
Preview/Execute (never within Execute→Save). The existing 120-second
engine HTTP and at-most-120-second readiness observer are unchanged.
Retention is only at W52 completed, S3 opening, or safe stop, with the
same disk guard. A failed gate is not a sporting failure or a successful
whole-season proof.
