# Independent evaluation of the SQLite path-copy guard

**[PROPOSAL] Separate experiment.** The source is
`ed3a848ab34eb67b75cd1698b12b87c5e7cb152f` (C), based on
`2a1f0b94faa7dc4ce779065df0e6f31e44596d51` (B).
Only `tests/support/storage_faults.py` and eleven new controls in
`tests/infrastructure/test_storage_fault_copy.py` differ.
This report does not apply the experiment to the shared candidate.

The unsealed helper in B can silently create a missing source or overwrite
a private destination, including via a symlink. The independent small
SQLite review reproduced both and confirmed refusal on C. Its receipts
are in the earlier storage-seed evidence at
`3114752fb62283d8b3b6a23334f044052df2c14b`.

C opens the live origin read-only and requires pages. It checks for
sidecars and reserves an exclusive new target. SQLite's online backup
still sees committed WAL pages. Reopening with `mode=rw` prevents
accidental creation during VACUUM. The guard preserves partial reservations.
A retry needs a different path. The destination directory and local
processes must be trusted.

## Results at C

The seven direct consumer modules covered all 61 original IDs with
**58 passes and 3 bounded-volume skips**. The phase order and
call statuses matched B. Together these cases took
1,612.826 s of pytest-call wall and 1,298.289 s of CPU. All 47 controls passed, including the eleven new cases.

| Mode | Passed | Skipped | pytest wall | Call wall | CPU | Driver peak | Warnings |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `controls` | 47 | 0 | 10.73 s | 12.135 s | 10.445 s | 206.7 MiB | 0 |
| `verified` | 19 | 3 | 138.22 s | 139.830 s | 136.990 s | 517.2 MiB | 210 |
| `forward` | 18 | 0 | 606.20 s | 608.135 s | 493.692 s | 862.6 MiB | 797 |
| `api_rest` | 15 | 0 | 607.49 s | 610.819 s | 488.331 s | 722.1 MiB | 837 |
| `memory` | 6 | 0 | 251.65 s | 254.042 s | 179.276 s | 559.0 MiB | 373 |

Call wall includes the observer around pytest. CPU includes reaped
children. Across these five executions the 2,217 warnings involved the
tracked SQLAlchemy 2.1.6 `PoolEvents.reset` signature warning (#2221).
The changed SQL observer
and different local load limit timing comparisons. No hosted runner
savings or billing result is inferred.

The observer matched all 62 targets in order, by case, source type,
filename and open count. Each of the 38 path destinations had one
`mode=ro` origin open and two `mode=rw` destination opens. Each of the
24 sealed clones had one `mode=rw` destination open. The fresh W6 input
matched B on HEAD and the ordered digest of all 13 revision tuples.
The additional controls cover committed and uncommitted WAL pages,
missing, empty and damaged sources, occupied destinations and sidecars,
aliases, interrupted reservation, fresh retry and concurrent reservation.

The root collection retained all 7,895 ordered node, fixture and
marker triples. C collected 7,906 total and 5,206 critical.
The unchanged 13-way planner moved 426 pre-existing modules
relative to B. The 18 W6 cases remain on partition 3. The audit proves
a disjoint plan. It executed no shard tests.
The separate root collection also reported one invalid escape sequence
in an unchanged tournament test. The register identifies the file and
its matching Git object on both revisions.

## Reproduction and limits

Use the trusted files in `storage-seed/replay` from the exact earlier
documentation commit above. Set `STORAGE_REPLAY` to that directory,
`REVIEW` to the directory containing these files, `CHECKOUT` to a
clean complete C worktree and `PY` to the absolute path of the locked
Linux interpreter. Use absolute paths and a private filesystem.

```bash
set -eu
cd "$CHECKOUT"
export STORAGE_REPLAY PYTHONPATH=src:. PYTHONHASHSEED=0
export GITHUB_EVENT_NAME=storage_fixture_pair BETA_ENGINE_MATCH_WORKERS=0
pin=ed3a848ab34eb67b75cd1698b12b87c5e7cb152f
scratch=$(mktemp -d)
for mode in controls verified forward api_rest memory; do
  "$PY" "$REVIEW/review_paths.py" "$scratch/$mode" --pin "$pin" --mode "$mode"
done
"$PY" tools/run_pr_critical_shard.py --audit --telemetry-dir "$scratch/critical" \
  --github-output "$scratch/partitions"
```

[The reference](expected.json) records the exact helper hashes, controls
and original target sequence. [The observer](review_paths.py) checks the
new SQLite helper stack. Fourteen invalid synthetic URI traces were
rejected separately. [The register](results.json) gives source pins,
collection hashes, phases, resource counters, exact skips and input
fingerprints.

A host supporting bounded tmpfs is still required for the three skipped
verified-backup ENOSPC cases. Windows, network paths, hostile path
replacement and a full hosted matrix remain outside these results.
Keep the experiment isolated for owner review. No production, product
data, workflow or release policy change is included.
