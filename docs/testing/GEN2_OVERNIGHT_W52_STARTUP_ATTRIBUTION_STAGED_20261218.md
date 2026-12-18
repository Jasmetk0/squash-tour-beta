# Staged attribution: large synthetic W52 pre-read readiness

The generated 1,000-player / 24-Edition two-season run reached the exact clean
W52 boundary (163 revisions, SQLite 108,695,552 bytes), then the **test helper**
readiness observer exhausted its 40-second local polling window. The same
PID subsequently logged startup completion, listening and orderly shutdown
without a handled Tour request. This is not a recorded HTTP 120-second failure,
proof of startup deadlock or an exact 40-second startup CPU measurement.
A separately owned continuation later measured **45.260 s readiness** and
**5.767 s first full GET** at that exact cloned Saved head. Host reserve dips
are a capacity-gate observation, not process RSS. No new large run was made
by this diagnostic work.

The real Admin is constructed before Uvicorn enters lifespan. The lifespan
opens `L5Runtime` semantically, binds the exact Saved head, checks native
origin/live sources, creates the in-memory mirror, and checks draft recovery.
No HTTP service is ready before that completes. The first full Calendar Tour
GET is a distinct (potentially expensive) step and is suppressed by the
diagnostic option below, not by product logic.

Leading **unmeasured** scale hypotheses to split: decoding/strict window
validation, K-27 current Health/roster, authenticated origin lineage, and
`verify_live_sources` rechecking the planned/played portfolio; the last path
calls `rankings_at` on prior publication weeks, which decodes and scopes the
closed ranking prefix through its last required archived publication, and
uses archived Edition/receipt reads. Normal opening also builds a mirror.
Don't assume any bottleneck solely from code. Record the nested cumulative
and own CPU times / call counts, ledger header/blob reads, lifespan wall
and process CPU, app construction, and Linux parent max RSS. Nested times
overlap and must not be added; cProfile wall cannot replace ordinary readiness
wall. This diagnostic is not measuring a browser, HTTP, queue or worker RSS.

Only after express observer release, use the authorized immutable retained
or promoted copy of the exact 163-revision W52 checkpoint (the rolling
retention file is **not** known to name W52); verify its physical SHA independently.
Reserve room for the tool's sole disposable SQLite copy and check memory first:

```sh
PYTHONPATH=src:. timeout --signal=INT --kill-after=10s 240s \
  python -m tools.gen2_controlled_bench.cold_saved_inspect \
  --synthetic /authorized/released/w52.sqlite --tmp-dir /disposable/fs \
  --run-id run-dd18cf34e1e004c245c66d8974c5223f \
  --branch-id branch-dd18cf34e1e004c245c66d8974c5223f \
  --saved-head gen2-saved-4211dd4cd098499586df0da11daa22c9 \
  --saved-root f9b2345eec95619946440bf1650428f0cf690c2d2959b7da0e1c4bb20ff8b061 \
  --sha256 5a1fa952c587d4bd0c117ae39787945fbff53d0618f7f96fa39e3cdcb99b010f \
  --startup-only --profile --startup-rss
```

If that byte-exact artifact was not durably retained, stop instead of
substituting any W52 database or making a copy from a live process. Operation
uses ordinary native lifespan and cannot bypass startup validation. An
optional `--startup-rss` reports at most 20 self-RSS and high-water points at
boundaries of measured phases in this isolated diagnostic interpreter.
Sampling neither represents child/tree RSS nor observes phase-local spikes
below an earlier high-water mark. Wrappers preload the modules they observe,
so this mode changes import timing and must not replace plain readiness
measurement. The instrumentation adds no product hook and no API timeout
or policy change.

An independently reviewable experiment only releases inflated `top` texts
after the run/branch payload is parsed and `blobs` texts after all typed
windows and required saved JSON values are materialized. It rewrites no
parse, validation, signatures or policy. The Python allocator may retain
freed pages; no speed or RSS reduction is asserted without an exact paired
run. The data still held in the typed checkpoint requires independent proof
before any further optimization.

## Observed: exact 163-revision baseline, one startup only

Observed source `8eb604e0cd26675d190036a63d16ce1703d72337`, tree
`f8f6aec58323afcf8a968cf88b8589e6d7890538`, Linux Python 3.11.18,
no decode-last-use experiment applied. One disposable copy, no full GET or
second run. Original 108,695,552-byte generated source had no WAL/journal
and matched the exact published SHA, inode, modification time and permissions
before and after. Working file remained the same exact clean Saved position.
[Raw self-only profile](GEN2_OVERNIGHT_W52_STARTUP_PROFILE_1000.json), SHA-256
`4d8459afd1c6ea89e64d9444ad43289be09470780570acc0712794f7365acb63`.

| Named startup observation | Value |
|---|---:|
| App construction wall (after diagnostic imports) | 0.187 s |
| Actual native lifespan / process CPU | 47.988 s / 47.855 s |
| Checkpoint event typed decode, cumulative | 28.291 s |
| Checkpoint fingerprint extension, cumulative | 10.944 s |
| Native origin / archive live sources / portfolio ranking, cumulative and nested | 0.398 s / 0.282 s / 0.001 s |
| L5 inflate | 2.491 s across 508 reads / 486,062,455 inflated bytes |
| Before second bulk blob group → after | 140,152 → 608,096 KiB current process RSS |
| Before K27 Health check (events already decoded) | 2,359,580 KiB current RSS |
| At Ready | 2,392,480 KiB current RSS |
| Process peak RSS | 2,392,100 KiB from getrusage |

The two checkpoint stages account for ~82% of profiled startup CPU. Within
decode, 84 typed events included 40 canonical Global Slot validations and
3,786 rally validations; canonical slot evidence itself took 8.893 s,
including 8.469 s snapshot fingerprinting (nested, do not add).
In checkpoint hashing, 84 existing events went through `_event_text` and
`_canonical_text` (10.619 s nested); the native-week fast writer path included
44 `model_bytes` calls (7.243 s nested). Ledger had 165 header reads, 48
index hits, zero index misses/scans and no writes. No observed late RSS rise
from archived draw proof/ranking; that hypothesis is not a priority for
this exact W52 checkpoint. The ranked publications in this run were found
without a costly prefix scan; this is not a conclusion for later checkpoints.

Potential next experiments, **not measured here**:

1. Split previously last-use-only buffer release from a bounded one-use
   checkpoint-raw lifetime experiment. Large raw group overlaps typed decode
   by hundreds of MiB, whereas release after the whole decode may miss its
   peak. Preserve exact missing/corrupt digest failures, shared references and
   Pydantic validators. Test separately before considering integration.
2. Keep strict model validation and test whether the same canonical transform
   can be performed once at lower allocation cost before updating running
   SHA state. Never treat authenticated storage bytes as sufficient proof of
   canonical semantic serialization: nested defaults, writers, float lexemes,
   normalization and old replay would require exact parity or unchanged
   fallback. The existing re-encode (~10.62 s) and validation (~28.29 s)
   are separate targets.
3. Do not trade away rally/checkpoint validation to hit the former 40-second
   observer boundary. Prior ordinary readiness (45.260 s) and GET (5.767 s)
   remain separate measurements; this profiler run is not a speed comparison.
