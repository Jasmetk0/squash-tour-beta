# P0: native Tour Save peak phase and deferred origin rows (2 December 2026)

## Result

The W09 planning Save peak is produced inside the staged origin gate
(`verify_saved_global_origins` → `verify_tour_origins`), in its final loop over
played historical Editions. Each iteration loaded the played origin's complete
Saved `payload_json` (22–109 MiB of Saved v2 text) only to hash it for a lookup
key. The ORM load event then kept `(text, digest)` in the snapshot digest memo,
so seven historical texts (≈480 MiB) stayed alive until HEAD installation, on
top of everything else the Save legitimately holds at that point.

One production change loads these origin rows with `payload_json` deferred,
using the same contract as the existing lineage walk
(`repositories.py` deferred ancestors). It lowered the W09 Save peak increment
by 488–529 MiB (≈22 %) on two hosts in ABBA order, and the W12 increment by
1,080 MiB (≈32 %). A W15 Save of a changed sporting checkpoint (eight real
MatchEngine matches) fell by 1,689–1,795 MiB (≈39 %) on two hosts. HTTP
responses, Save receipts, Saved revisions, nodes, audit, Working Draft, Viewer
selection and restart were identical in every pair.

Base `buuk` `be945627247998984b065050d9f473dd9bd172cd` (includes #1959).
`repositories.py` blob `296c5051c7c38deb408a25fe0d473702ff08b5ca` is unchanged.
The candidate touches only `src/beta_engine/infrastructure/db/calendar_tour.py`.
#1970 was neither modified nor used; #1967 and ATP packages are out of scope.

## Method

* Fixture: verified snapshot artifact `15245414522`
  (ZIP SHA-256 `00d901d4…2be60`), `after-W09.sqlite`
  `917941ef…a5977`, `after-W12.sqlite` `08442ef0…dee9ee`,
  `after-W15.sqlite` `3f443dd3…a304`. Every trial copies the file, rechecks the
  SHA-256, runs `quick_check`, and the input digest is checked again afterwards.
* Harness: the pinned real HTTP/SQLite `states` scenario (`c1513a52` with the
  `5419753` edits): cold GET, repeat, Preview/Execute of one real change, two
  GETs, explicit Save, two GETs and a GET in a fresh restart process. Normal
  120 s transport bound, external process-group memory guard (12 GiB), wall
  guard, `PYTHONHASHSEED=0`, deterministic IDs, Python 3.11.18 and the Fast CI
  dependency lock. Each arm is a fresh process on an identical SQLite copy.
* Phase marks: 37 in `save_viewer_branch_selection_atomically`, 13 in
  `verify_saved_global_origins`, 8 in `verify_tour_origins`, 3 each in
  `_played_origin_authority` and `verify_canonical_draw_origins`, and the
  router's begin plus 3 marks, inserted only into a disposable checkout. Each
  mark records wall, thread CPU, `/proc/self/status` and `smaps_rollup` (Rss,
  Pss, Pss_Anon, Anonymous), then **resets the kernel peak-RSS counter**
  (`/proc/self/clear_refs` = 5). The `VmHWM` read at the next mark is therefore
  the exact maximum RSS within that interval; the peak phase is exact at mark
  granularity (verified: `VmHWM` survives both `munmap` and `MADV_DONTNEED`).
  An external sampler (50 ms target; median 52 ms, maximum 93 ms) cross-checks
  the attribution: in every local run its sampled peak fell in the same phase,
  and on both hosts it was 0.05–2.6 % below the exact value. Probe cost is
  1.2–2.0 s per W09 Save and 5–7 s on W12/W15 (mostly `smaps_rollup`), of the
  same order in both arms of a pair.
* Attribution was run separately (`SAVE_PROBE_DETAIL=1`: glibc `mallinfo2`,
  pymalloc block count; census of large `str`/`bytes` objects reachable from
  the native proof memo, canonical-text operation/process proofs and the session
  identity map, with `hash()` to detect duplicate copies and `sys.getrefcount`
  to detect owners outside the enumerated roots). Census timings are not used.

Scripts are preserved at `79ff65f`/`af3c354`/`7bbf308`
(`scripts/diag_save_peak_20261202/`, removed again in `1da205c`).

Run notes: local base2 was stopped by the operator after its Save completed
(its Save timeline is valid; its post-Save GETs/restart did not run). A first
local census run overlapped another trial's cleanup in the shared checkout and
was discarded; trials are serialized by a lock since then. Local raw logs and
samples live in the session scratch area; the CI artifacts above are the
durable copies.

## W09 Save timeline (control A1, local host)

Save start 1,753 MiB, exact peak 4,024 MiB (+2,271 MiB), return 1,909 MiB,
29.1 s. Inner `vto.*`/`played.*` rows are folded into the enclosing phase.

| Phase ending at mark | wall s | RSS end | ΔRSS | exact peak | peak − start |
|---|---:|---:|---:|---:|---:|
| `read.draft_and_saved_head` | 1.36 | 1,985 | +232 | 2,102 | +349 |
| `read.scope_exit` | 0.02 | 1,868 | −117 | 1,985 | +232 |
| `capture.read_checkpoint` | 8.49 | 2,272 | +404 | 2,893 | +1,140 |
| `capture.calendar_match` | 3.23 | 2,257 | −14 | 2,659 | +906 |
| `verify.proof_key_hash` | 1.77 | 2,257 | 0 | 2,491 | +738 |
| `write.canonical_json` | 1.26 | 2,374 | +117 | 2,374 | +621 |
| `write.flush` | 2.61 | 2,388 | +14 | 2,739 | +986 |
| `receipt.reload_row` | 0.15 | 2,505 | +117 | 2,622 | +869 |
| `receipt.decode` | 0.89 | 3,004 | +499 | 3,004 | +1,251 |
| `staged.actual_dependency_signature` | 1.77 | 3,139 | +134 | 3,238 | +1,485 |
| `origins.replayed_global_tour_value` | 0.08 | 3,255 | +117 | 3,255 | +1,503 |
| `origins.seed.canonical_json` | 1.28 | 3,255 | 0 | 3,372 | +1,619 |
| `origins.reachable_and_parent_kind` | 0.41 | 3,410 | +117 | 3,526 | +1,773 |
| `origins.prefix_ready` | 0.22 | 3,447 | +37 | 3,458 | +1,705 |
| **`origins.verify_tour_origins`** | 2.07 | 3,896 | **+448** | **4,024** | **+2,271** |
| `staged.verify_origins` (return) | 0.03 | 3,747 | −148 | 3,894 | +2,141 |
| `install.head` | 0.05 | 3,052 | −695 | 3,747 | +1,994 |
| `draft_receipt.expire_all` | 0.19 | 2,934 | −117 | 3,168 | +1,415 |
| `tx.commit_close` | 0.02 | 2,828 | −106 | 2,934 | +1,181 |
| `router.after_service` | 0.84 | 2,409 | −419 | 2,828 | +1,075 |
| `end:tour-save` (response) | 0.22 | 1,909 | −501 | 2,409 | +656 |

The peak interval is the seventh `played.memo_key` (the last played origin's
`row_text_sha256`). Every control run put the peak inside the staged
`verify_saved_global_origins` call: base1 (coarse marks) in that call, base2/3
in its `verify_tour_origins`, and A1/A2 locally and on CI in the last
`played.memo_key`.

## Attribution at the peak boundary (separate runs)

`mallinfo2` (detail3): Save start → end of `verify_tour_origins`, RSS
1,741 → 3,886 MiB. glibc mmapped large blocks 95 → 1,240 MiB (**+1,144 MiB**,
roughly ten ≈117 MiB allocations), glibc arena unchanged at 633.5 MiB (in use
+109 MiB), pymalloc blocks 2.93 M → 29.42 M (decoded receipt/checkpoint/payload
objects). `install.head` frees 691 MiB of mmapped blocks.

Large-text census (census4) at the same boundary: 12 objects, 1,041.8 MiB, all
references accounted for by the enumerated roots (`hidden_refs` 0):

| Text | MiB | Owner(s) |
|---|---:|---|
| new HEAD `payload_json` (seq 54) | 116.9 | physical read cache rows, digest memo, retained ORM row |
| ASCII bytes of that text | 116.9 | canonical-text operation proofs `ascii_bytes` |
| old HEAD (seq 53), copy 1 | 116.9 | physical read cache row + digest memo |
| old HEAD (seq 53), copy 2 | 116.9 | session identity map (`parent_row`) |
| process proof reference text | 94.8 | `canonical_text.PROOFS` (across requests) |
| seq 52 (`previous_row`) | 108.8 | digest memo |
| played origins seq 49, 42, 34, 27, 20, 14 | 102.9 + 87.3 + 69.7 + 51.0 + 37.4 + 22.5 | digest memo only |

The census at `staged.assert_append` had only the first, third and fifth rows:
the played-origin texts appear one per `played.memo_key` and survive after the
ORM row itself is gone, held only by the snapshot digest memo
(`exact_text_sha256`, written by `_remember_snapshot_loaded_row`).

## Cause and owner

* **Location**: `calendar_tour.verify_tour_origins`, the v4/v5
  `previous_row`/receipt rows and the final played-origin loop
  (`session.get(BranchSavedRevisionModel, …)`), called from
  `verify_saved_global_origins` in the staged gate of
  `save_viewer_branch_selection_atomically`. The same function also runs once in
  capture, outside a native read scope, where the texts are transient.
* **Data owner**: the Save transaction's session and its native read-scope
  snapshot cache (`native_dependency_physical_rows`). The text is created by the
  ORM load (Saved v2 materialization), its last use is `row_text_sha256` in
  `_played_origin_authority` (all W09/W12 lookups hit the walk memo or compact
  inputs; `_origin_inputs` is never called), and it is released when the
  snapshot changes at `install_verified_global_save_head`.
* **Why deferral is correct**: inside the scope, the staged
  `actual_dependency_signature` already holds every graph revision as an
  authenticated `StoredTextDigest`; `row_text_sha256` on an unloaded column
  returns exactly that digest (`stored_column_sha256`), the same value the load
  event stores beside the text today. Outside a scope it loads and hashes the
  actual column as before. Any decode (`_origin_inputs` miss) accesses
  `payload_json`, which loads the actual stored text from SQLite in the same
  snapshot. An instance already in the identity map keeps its loaded value.
  On a lookup miss the key (physical digest) and the decoded text (deferred
  load) both derive from the same stored envelope and re-hashed nodes of one
  read snapshot; `test_tour_compact_played_origin` forces that miss path by
  disabling compact inputs and still passes, and its corrupted-node case is
  rejected with the exact node digest error. A Saved v1 row's digest comes from
  the physical reader's materialized text, as before.

No gate, proof, cache key, storage format, Saved schema, API or HTTP timeout
changes. The Save remains one explicit atomic transaction with the independent
receipt, the physical row checks, the staged and installed graph checks and the
post-commit-only proof publication.

## A/B (`buuk be94562` vs candidate, fresh processes, identical copies)

Peak values are exact interval `VmHWM`; "after return" is RSS when the client
has the response; wall/CPU are the harness's per-request values (process CPU).

W09 local host (4 vCPU, 16 GB, Python 3.11.18), order A1 B1 B2 A2:

| Metric (MiB, s) | A1 | B1 | B2 | A2 |
|---|---:|---:|---:|---:|
| RSS at Save start | 1,753.0 | 1,766.8 | 1,772.8 | 1,669.1 |
| Exact Save peak | 4,024.3 | 3,525.6 | 3,525.6 | 3,940.0 |
| Peak − start | 2,271.3 | 1,758.8 | 1,752.8 | 2,270.9 |
| External sampled peak | 3,992.0 | 3,509.2 | 3,501.0 | 3,920.2 |
| Target phase peak | 4,024.3 | 3,478.5 | 3,478.5 | 3,940.0 |
| Target phase retained Δ | +316.5 | −26.0 | −26.0 | +317.4 |
| RSS after return | 1,908.8 | 1,925.6 | 1,930.6 | 1,825.0 |
| Save wall / CPU | 29.1 / 28.9 | 28.0 / 27.8 | 30.1 / 29.7 | 29.3 / 29.0 |

W09 GitHub runner, [run 46901229623](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46901229623),
artifact `15616212158` (`sha256:35822c52…63489`), order A1 B1 B2 A2:

| Metric | A1 | B1 | B2 | A2 |
|---|---:|---:|---:|---:|
| RSS at Save start | 1,716.5 | 1,747.0 | 1,716.3 | 1,719.2 |
| Exact Save peak | 3,949.7 | 3,492.4 | 3,458.5 | 3,990.1 |
| Peak − start | 2,233.2 | 1,745.5 | 1,742.2 | 2,270.9 |
| Target phase retained Δ | +316.5 | −26.0 | −25.0 | +316.4 |
| RSS after return | 1,873.7 | 1,907.6 | 1,873.1 | 1,889.8 |
| Save wall / CPU | 21.4 / 21.4 | 20.6 / 20.6 | 20.8 / 20.7 | 21.9 / 21.8 |

W12 planning Save (`create-edition`), same run, artifact `15617791071`
(`sha256:632d7011…f27`):

| Metric | A1 | B1 |
|---|---:|---:|
| RSS at Save start | 2,336.2 | 2,379.6 |
| Exact Save peak | 5,732.4 | 4,696.0 |
| Peak − start | 3,396.1 | 2,316.4 |
| Target phase retained Δ | +787.9 | −39.0 |
| RSS after return | 2,599.2 | 2,635.0 |
| Save wall / CPU | 44.2 / 43.5 | 42.7 / 42.3 |

The candidate's new peak phase is `origins.reachable_and_parent_kind` (W09,
W12 and W15). Save wall time is 0.5–1.5 s lower in the W09/W12 CI pairs; the
local W09 difference is within run-to-run variation. RSS after return changes
only within the start variation: the change lowers a transient, not retained
process state.

W15 sporting Save. The after-W15 snapshot needs this week's Saved draws before
a slot can run, so the scenario first performs the pinned `play_week` field
stage (submit/approve/draw for both week-16 Editions, each with its explicit
Save, not probed), then plays the next real global slot (`next-slot`, eight
MatchEngine quarter-finals) and probes only that Save. The live sporting
checkpoint changed from `7f270887…` to `6801cf94…` in every arm. Its cold
reads exceed the normal 120 s bound in both arms (local 194–214 s, CI
145–158 s), so only this case ran with a raised transport timeout and every
violation is reported. [Run 46910173936](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46910173936),
artifact `15624074753` (`sha256:1de69dfc…e5d3`), and the local host:

| Metric | CI A1 | CI B1 | local A1 | local B1 |
|---|---:|---:|---:|---:|
| RSS at Save start | 3,896.3 | 3,651.3 | 3,769.4 | 3,927.9 |
| Exact Save peak | 8,285.4 | 6,351.4 | 8,205.0 | 6,569.0 |
| Peak − start | 4,389.2 | 2,700.1 | 4,435.7 | 2,641.1 |
| Target phase retained Δ | +1,322.1 | −57.1 | +1,355.3 | −54.1 |
| RSS after return | 4,130.4 | 3,899.5 | 4,011.8 | 4,154.1 |
| Save wall / CPU | 54.9 / 54.7 | 52.4 / 52.2 | 73.5 / 73.0 | 65.6 / 65.2 |

Here nine played origins accumulated ≈1.3 GiB in the control; the candidate
lowers the sporting Save increment by 1,689–1,795 MiB (≈39 %) and its wall
time by 2.5 s (CI) and 7.9 s (local; single pairs). Earlier runs of
this case failed for scenario reasons before any Save, never on a comparison:
run 46901229623 (cold W15 GET hit the 120 s transport bound) and run
46906027909 (`next-slot` correctly refused without Saved draws).

Every pair compared complete non-Save JSON, every Save receipt apart from its
two `created_at` fields, history digests, all Saved revisions (54/77/98), nodes
(8,527/12,459/16,243), audit rows, Working Draft (all columns but `updated_at`),
`run_branches`, the Viewer selection and the restart view: all equal.

## Correctness checks on the candidate (local, Python 3.11.18)

New `tests/api/test_tour_save_deferred_origin_rows.py` (real Saved v2
HTTP/SQLite, played historical Editions): a failure inside the staged origin
gate before HEAD installation and a late write between installation and commit
both return 409 with every Saved/draft/branch/Viewer row unchanged; the retry
succeeds; the staged gate saw only deferred origin rows; all tables and the
receipt are byte-identical to the previous complete-load behaviour under
deterministic IDs; a restarted server returns the same view.

Existing modules (all passed): `test_tour_compact_played_origin`
(warmed corrupt historical origin rejected by its exact node digest),
`test_calendar_global_slots` (incl. Restore and v1/v2 fixtures),
`test_calendar_global_slots_boundaries`, `test_saved_v2_bounded_cold_lineage`,
`test_native_long_run_cold_lineage`, `test_native_long_run_text_proofs`,
`test_calendar_tour_inspection_decode` (60 tests); `test_calendar_tour_appended_slot_verification`,
`test_save_committed_oversize_text`, `test_native_official_ranking_reuse`,
`test_calendar_tour_save_fast_path`, `test_native_fork_append_sqlite_equivalence`,
`test_saved_v2_http` (stale concurrent Save, warm-read corruption, v1 Runs,
post-write rollback), `test_native_saved_branch_review`,
`tests/domain/test_calendar_tour_contract` (45 tests);
`test_native_fork_public_continuation` (fork, Restore, restart);
`test_calendar_tour_flow` (native Tour acceptance, 525 s). These are local runs,
not the Ready-triggered hosted acceptance workflows.

## Remaining uncertainty and next experiment

* Mark resolution: the peak is exact per interval, not per line. The probe adds
  1–7 s per Save; both arms carry it equally.
* The census enumerates only supported roots; a text held solely by an active
  frame (for example `canonical_payload_json`) is not listed, but `refcount`
  showed no unaccounted holder of any listed object.
* At the new peak (`origins.reachable_and_parent_kind`, candidate census) the
  large texts are 562 MiB: new HEAD text and its ASCII bytes copy, the old HEAD
  twice (physical reader copy and `parent_row` identity-map copy loaded only for
  `is_global_slot_row`) and the process proof reference. Next distinguishing
  experiment: defer `parent_row` in `verify_saved_global_origins` (≈117 MiB),
  which first needs proof for its `prefix_row`/`assert_current_saved_row`
  and `_validated_saved_revision_in_session` uses. Separately, the
  `capture.read_checkpoint` transient (+1,140 MiB peak) is #1907's area.
* W15 cold Inspect exceeds 120 s before any Save (193 s locally): an existing
  performance violation outside this change, reported rather than waived.
