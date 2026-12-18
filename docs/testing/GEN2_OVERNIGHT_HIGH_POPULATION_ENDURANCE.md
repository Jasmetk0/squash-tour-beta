# Guarded generated 1,000-player, two-completed-season witness

Accepted product base: published `455a001a2470361fe1e138290547cdcb4d4c5256`
(tree `4ac42ba399f7975858e6f1bdff43966c50dbc708`).
The authoring checkout `f3cc4e806a420acd2c0a2d7bdb59606a9d82c9cc`
was validated on the identical tree. Additions here are harness, tests
and documentation only.

This is a local-only generator and controlled witness, not FAX, ATP,
Managed catalogue or release acceptance. It starts an entirely fresh
three-season W52 horizon. The optional 24-edition profile uses six
reviewed same-week Q/Main pairs in each of the first two seasons:
W9/16/23/30/41/52. It checks 180 genuinely played matches (if the whole
run passes), per-edition qualifying winners/awards, W52 publication
twice, expiry of S1 W9 points at S2 W10 while retaining signed history, no S1 point
leak into S3 W1, exact cold restart, and a separate replay from genesis.
No manual draw fields, private career, hosted workflow, or new product
setting is used.

Before running this larger local correctness proof, verify the
authorized candidate, no competing timing/hosted work, adequate current
capacity (recommended ≥4.5 GiB host available and ≥1.2 GiB temporary
filesystem free for the selected 24-edition trial), and a fresh output
directory. Absolute host paths are chosen per run.

```sh
PYTHONPATH=src:. python -m pytest -q tests/tools/test_gen2_auto_entry_scale_witness.py \
  tests/tools/test_gen2_auto_entry_two_completed_seasons.py \
  tests/tools/test_gen2_auto_entry_capacity.py
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_two_completed_seasons \
  --players 1000 --editions 24 \
  --deadline 2026-12-18T08:30:00+01:00 \
  --startup-min-memory-mib 4608 --startup-min-free-mib 1280 \
  --min-memory-mib 2250 --min-free-mib 512 --pause-max-s 180 \
  --replay-timeout-s 1500 \
  --progress /tmp/fresh-owned-gen2-endurance.jsonl \
  --rolling-dir /tmp/fresh-owned-gen2-endurance-checkpoint
```

The startup reserves are checked just before opening the initial career;
the separately specified active reserves protect subsequent commands and
checkpoint copies. These local admission thresholds do not replace
host monitoring or impose resource limits on the engine. The memory
sample combines Linux available and visible finite cgroup headroom when
available; the evidence explicitly records when only Linux host memory
is visible. Filesystem reserve comes from the temporary filesystem.
If these observations are absent, the witness refuses new operations.
Before each new Preview and first Execute it must be clean Saved and
strictly before the explicit offset-aware deadline. It may pause in
the same process from exact Saved state, retaining source head/root, but
does not interrupt or delay a started Execute→Save pair. With a bounded
pause exhausted or deadline reached, it stops cleanly, emitting the exact
checkpoint instead of claiming a pass. This does not reconstruct witness
memory after executor loss or restart automatically.

At cross-season boundaries, the S2 W10 expiry checkpoint, or a safe stop,
it may retain a single checksum-verified, bytewise read-only SQLite copy
with no pending WAL, and only if the additional staging copy still leaves
the configured reserve. Otherwise the exact clean original and hash
manifest remain without a second copy. Other Saved windows do not copy
SQLite. No database bytes are
intended for GitHub. The longer replay timeout only changes the local
benchmark observer; it never changes replay validation or product
timeouts. Do not treat peak database/WAL file sizes as I/O-operation
counts or bytes written.

Fixture/capacity controls: 19 tests passed, including full validation
of the 24 authored edition descriptors against the current contract.
The ordinary CLI with an expired offset-aware deadline returned exit 75
and an explicit `deadline_reached` receipt before constructing any SQLite
file. These are setup and admission checks only, not evidence that a
1,000-player multi-year run has completed.
