# Experiment 08 — round 5: transaction-local multi-root prefetch (DO NOT MERGE)

Start HEAD 3181083b9c3bbcbe94e11166a6b7d71355588e6e; base
be945627247998984b065050d9f473dd9bd172cd. New independent hypothesis:
reduce SQLite fetch calls without external keys, persisted trust, skipping
history, or changing the native store. Use round 4 real verified excerpt
(saved_v2_excerpt.py SHA256
42dde6d263047b8f870fb5e8a7cea76ad4a62cafcc11cffcddd21823180b441e).
A uses ordinary per-root materialize; B prefetches 64-root windows breadth-first,
32 digests per SQL fetch, checks actual SHA256 and parses bodies, admits them
to the same SnapshotCache through _RunView. No derived subtree proof inserted.
Both fully materialize and SHA256-check every revision using actual production
functions in the same explicit read-only SQLite transaction. If cache admission
fails, stop prefetch and let the existing reader perform all remaining work.
No persisted state, no Save-time preparation. Prefetch work is included in
HTTP and operation wall. All source rows fetched by Run and digest only.

Fixture: same generated 128-revision DAG as round 4, plus corrupt unreachable
rows in same/foreign Run; size 18,067,456 bytes, SHA256
d1cc9ea54562d353058f9db8b59bd501ce371adeea4d06c086a03e1c4962a682.
CPython 3.13.5 Linux, fresh processes, three alternating pairs per budget.
OS cache not flushed. The 2 MiB budget is intentionally artificial.
Source bytes unchanged. No checkout or sporting fixture, no real Tour DTO,
no SQLAlchemy guards, Encoder or native semantic replay; same excerpt limitation
as round 4. A/B isolate storage-layer prefetch only.

| Cache charge limit | Metric | A | B | Change |
|---|---|---:|---:|---:|
| 128 MiB | HTTP ms | 235.481 | 189.221 | -19.64% |
| | CPU ms | 233.436 | 189.806 | -18.69% |
| | process s | .952815 | .907980 | -4.71% |
| | peak RSS KiB | 143120 | 124116 | -13.28% |
| | fetch calls | 385 | 15 | -96.10% |
| | fetched nodes | 421 | 421 | identical |
| | fetched chars | 17867133 | 17867133 | identical |
| | cache charge | 17974041 | 17974041 | identical |
| 2 MiB | HTTP ms | 156.350 | 169.526 | +8.43% |
| | CPU ms | 155.022 | 170.425 | +9.94% |
| | process s | .862582 | .848593 | -1.62% |
| | peak RSS KiB | 143132 | 140560 | -1.80% |
| | fetch calls | 385 | 248 | -35.58% |
| | fetched nodes | 421 | 434 | +3.09% |
| | fetched chars | 17867133 | 19571511 | +9.54% |
| | cache charge | 2097096 | 2097140 | within limit |

Both materialized 128 revisions, hashed 151,016,466 logical chars.
Median prefetch time 71.415 ms (normal) and 5.932 ms (stress).
Every stressed B stops prefetch once and falls back; normal B never stops.
Cache charge is the production approximate accounting, NOT an absolute RSS cap.
Prefetch holds batches temporarily, and pending references are not charged.
A future integration needs limits on batch bytes, frontier size and adversarial
graph size as well as policy for admission/fallback; existing materialize
checks remain authoritative. The lower RSS may partly reflect this probe not
populating the production BODIES cache during prefetch, so do not ascribe it
all to fewer SQL calls. Different budget timings and tiny sample count reflect
noise and workload effects; do not compare across budgets as a speed claim.

All 12 successful head-text responses byte-identical by SHA256. Twenty negative
controls returned HTTP 409: changed/missing/foreign historical transitive leaf,
invalid new logical digest, invalid envelope size, each across both modes and
both budgets. Unreachable corrupt rows did not block either variant.
No actual Save or Tour HTTP measured. The fixed-size prototype is not a
production-ready optimization: regression under budget pressure, no native
transaction guard lifecycle, no fork/restore/concurrency tests.

## Reproduce

Linux, Python >=3.11, project dependencies. From checkout root:
```sh
tmp="$(mktemp -d)"
python scripts/experiment_rope_batch.py matrix --output "$tmp/round5"
```
Actual local command (same round 4 excerpt, in private temp dir):
```sh
python -m py_compile experiment_rope_batch.py
python experiment_rope_batch.py matrix --store saved_v2_excerpt.py --output result5
```
Runner SHA256 a3b35098ea5d2562ecc06c7e5255d34e7c485478abfcd3d5be312c0fcd222211;
Git blob a5003ac71c5b3959d0c3d6d05c40ab6b37366552.
Raw local results in result5/results.json.

## Decision

Promising safer direction: no external key or persistent proof, much less SQL
chatter, modest positive storage timing on this fixture. Reject unconditional
prefetch at this stage: under pressure it fetches extra data and regresses.
Next use byte-bounded, pressure-aware admission (including temporary batch
bytes and graph frontier), evaluate multiple window sizes and non-shared DAG
layouts, and enforce no redundant work on abort. Native fixture and production
semantic read still blocked; the round 2 procedure remains available.
