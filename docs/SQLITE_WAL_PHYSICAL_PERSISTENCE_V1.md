# Physical SQLite/WAL persistence of a long native Saved v2 Run — v1 (29 November 2026)

Task: [#1948](https://github.com/Jasmetk0/squash-tour-beta/issues/1948). Parallel to
the Python checkpoint work in #1945/#1946. Diagnostic plus one infrastructure
change; nothing here sets a performance threshold.

## Result in one paragraph

On the 1,040-player W15 Saved v2 state, **Save itself performs almost no physical
work**. Its COMMIT takes 0.00–0.13 s and appends 42–1,989 WAL pages (0.2–8 MB) of
new Saved v2 nodes and pointer rows, insert-only. The 70–98 s for which Save holds
the writer lock are Python verification (SQL reads 8–12 s, flush/encode 2.5–11 s,
the rest CPU). The large physical writes come from the **commands**. Every
next-slot and Week Transition rewrites the 203–220 MB live sporting-checkpoint row,
and every command rewrites the 9.6 MB Tour authority row. With Ubuntu's system
SQLite (compiled with `SECURE_DELETE`, so `secure_delete=1`), **every page freed by
such a rewrite was zero-filled and written to the WAL, then copied into the main
file again at checkpoint**. That is 47.9 % of all WAL frames of a global slot
(49,764 of 103,857). With `PRAGMA secure_delete=FAST` on every production
connection, the same slot appends 54,142 frames instead of 103,857, and process
storage writes fall from 842 to 441 MB. The WAL file high-water mark falls from
408 to 213 MB and COMMIT (with its in-call autocheckpoint) from 0.79 to 0.46 s.
The logical Saved/live state is byte-identical. Wall time on this host is within
noise (below). Physical persistence is therefore **not** what limits Save. CPU
optimization of the Save/command verification keeps priority.

## Input and exact trees

- Artifact `giant-nov27-snapshots-x64-2-seq-46076041064` (#1936, run
  [46076041064](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46076041064)).
  `after-W15.sqlite`, SHA-256 `3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304`,
  equals its `manifest.jsonl`. `PRAGMA quick_check` = `ok`. Run `run` / Branch
  `branch`, Saved HEAD `saved-revision-93c68a9598aa4f49b338ba1755b5f63d`, 95
  revisions, 1,040 players, opens S1 W16. The file was made read-only. Every trial
  used a fresh copy whose SHA-256 was checked first, in its own process.
- Fixture physical layout: page size 4096, 130,117 pages, 46,729 on the freelist
  (191 MB). `calendar_player_sporting_checkpoints` is one 203,638,374-character row
  (49,766 pages). All 15,202 Saved v2 node bodies total 105.6 MB.
  `calendar_tour_authorities` is one 9.6 MB row.
- **Measurement tree (arm A):** the exact nightly tree from which the fixture was
  produced, `5ee76e2ce92dbef237c4f70484befd2d3915fc13` (#1936 recipe on `buuk 29784d5`,
  equal to its `candidate.txt`). On top come all #1945 commits `e1ded04..f23eb3f`
  and the #1946 commits `61e2a59 44edd01 a0e18e8`: commit `a41cd871…`, tree
  `46156098f7e3296e8faf6ee2fea062dc2dde70eb`. Default `buuk 76cc5ec` lacks the
  nightly optimizations. On it, the cold read and Saves of this state are far above
  the 120 s Save deadline (#1945/#1946), so a physical profile there would be
  dominated by timeouts. The fixture itself was written by the nightly tree.
  `src/beta_engine/infrastructure/db/engine.py` is byte-identical in `buuk 76cc5ec`
  and the measurement tree, so the proposed change is the same in both.
- **Arm B:** arm A plus exactly this PR's `engine.py` change. Commit `589bdfb…`,
  tree `e70067c168b23513f5ec99def6bc842d8df57581`.
- Harness `51dbde8990e0118af9827485ac12d3f27286c3e4`
  (`scripts/giant_native_five_season_load.py`), W16 sequence and seeds unchanged.
  Python 3.11.18, `.github/requirements/fast-ci-linux.lock.txt`, `PYTHONHASHSEED=0`,
  `BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2`, `BETA_ENGINE_MATCH_WORKERS=0`.
  Linux x86-64 container, 4 vCPU, 15 GiB, nothing else running in timed trials.
  System `libsqlite3` 3.45.1 (Ubuntu): compile option `SECURE_DELETE`, so the
  library default is `secure_delete=1`. Defaults: `synchronous=FULL`,
  `wal_autocheckpoint=1000`, `journal_size_limit=-1` (the WAL file never shrinks;
  its size is a high-water mark), `cache_size=-2000`, `mmap_size=0`.
- Persistence IDs come from a fixed sequence (`deterministic_ids`, as #1945) so
  both arms write the same logical bytes. Only the `created_at`/`updated_at`
  wall-clock columns differ between runs; the comparisons below exclude them.

## Instrumentation

`scripts/sqlite_wal_probe.py` observes the production engine only. It changes no
SQL, PRAGMA, transaction boundary or payload. Per SQLite transaction it records:

- thread, request, BEGIN kind, writer-lock wait and hold time (from `BEGIN IMMEDIATE`
  to the return of COMMIT/ROLLBACK);
- SQL statement counts per verb/table, bound-parameter **lengths** (never values)
  and cumulative statement time;
- time spent in `Session.flush`;
- the COMMIT call itself, with the WAL frames it appended and the frames it
  backfilled. Both come from the `-shm` wal-index header, read without a lock.
  `wal_autocheckpoint` runs **inside** the COMMIT call, so COMMIT time includes
  copying the WAL into the main file and its fsync. The probe also records the
  WAL/DB file sizes and the committing thread's `/proc/thread-self/io`.
- optionally (`PROBE_FRAMES=1`) the page number of every committed frame;
- optionally (`PROBE_DBSTAT=1`, separate attribution runs only) the owner of each
  written page via `dbstat` after the commit. A page that is on the freelist after
  the commit ("free") was written only to be zero-filled.

The driver `scripts/profile_w16_sqlite_wal.py` replays the pinned harness W16
sequence over production HTTP (in-process uvicorn, as #1945). Every `/save` keeps
the unchanged 120 s client transport. Per request it records wall, process CPU,
peak RSS (Linux: reset per request through `clear_refs`), `/proc/self/io`, DB/WAL
sizes and the wal-index header before and after.

**Limitations of the metrics.**

- `write_bytes` is whole-process and is charged when pages are dirtied, so it
  includes the WAL and the checkpoint copy into the main file. `wchar` also counts
  HTTP socket writes: the ~3.8 MB per inspect GET is the response body.
- fsync counts were not traced, so `strace` overhead could not distort the timing
  trials.
- File size is a high-water mark. New pages are those beyond the previous DB
  size. Re-written pages are pages already present in the same WAL generation.
- The probe's "identical page" comparison is invalid when the same COMMIT already
  backfilled the frames, so it is not used.
- Linux only: `/proc` counters and the peak-RSS reset. On Windows they are `null`;
  frame counts from `-shm` still work.

## Baseline profile (arm A, attribution runs `explore-1`/`explore-2`)

Fresh copy, W16 from the fixture: plan W18, Edition 1 submit/approve/draw + Save,
Edition 2, three global slots, two confirms and the Week Transition, each with an
explicit Save. W16 completed with 104 revisions and `quick_check` ok. Lock is the
writer-lock hold from `BEGIN IMMEDIATE`. No request waited for the lock (all
writers sequential, lock wait 0.00 s). Pages are 4 KiB WAL frames committed by
that transaction.

| request | wall s | lock s | SQL s | flush s | COMMIT s | WAL frames | freed pages zero-filled | live checkpoint pages | Tour pages | Saved node pages | process write MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| plan create-edition¹ | 87.6 | 86.1 | 5.7 | 0.04 | 0.04 | 4,697 | n/a | – | n/a | – | 37.5 |
| plan Save¹ | 81.2 | 78.3 | 10.4 | 5.22 | 0.13 | 42 | n/a | – | – | n/a | 0.2 |
| submit / approve / draw (each) | 93–116 | 91–114 | 6.6–7.5 | 0.05 | 0.04–0.06 | 4,735–4,747 | 2,361–2,372 | – | 2,363–2,374 | – | 38.0 |
| Draw Save (Edition 1 / 2) | 72.9 / 86.5 | 69.7 / 81.9 | 8.4 / 11.7 | 2.5 / 5.2 | 0.01 / 0.00 | 60 / 65 | 1 | – | – | 25 | 0.3 |
| global slot 1 / 2 / 3 | 109.8 / 101.8 / 107.7 | 106.6 / 98.1 / 104.0 | 7.0–8.6 | 1.5–1.7 | 0.99 / 0.89 / 0.90 | 103,857 / 107,121 / 109,368 | 49,764 / 51,716 / 53,026 | 51,717 / 53,029 / 53,964 | 2,375 | – | 843 / 868 / 885 |
| slot Save 1 / 2 / 3 | 89.8 / 87.8 / 95.7 | 85.4 / 84.2 / 92.3 | 8.6–9.3 | 5.8–6.1 | 0.04 / 0.03 / 0.01 | 1,989 / 1,294 / 786 | 1 | – | – | 1,637 / 952 / 524 | 27 / 20 / 3 |
| confirm-result (each) | 97.8–101.5 | 95.9–99.3 | 5.1–5.2 | 0.04 | 0.06–0.08 | 4,756–4,758 | 2,377–2,378 | – | 2,378–2,379 | – | 39–50 |
| confirm Save (each) | 79.4–85.6 | 76.2–82.2 | 8.7–9.2 | 2.8–3.0 | 0.00 | 50–53 | 1 | – | – | 18–19 | 0.3 |
| Week Transition | 129.6 | 125.2 | 6.7 | 1.60 | 0.82 | 112,170 | 53,698 | 55,823 | 2,550 | – | 909 |
| transition Save | 87.4 | 84.0 | 8.6 | 5.59 | 0.03 | 1,300 | 1 | – | – | 973 | 20 |

¹ `explore-1` ran without `PROBE_DBSTAT`; the Edition 1 submit/approve/draw
and Draw Save of that run (4,708–4,721 and 60 frames) match the attributed
Edition 2 rows.

Findings:

1. **Save:** COMMIT ≤ 0.13 s and at most 1,989 frames, insert-only (nodes, revision
   envelope, audit, draft, pointer). The writer lock is held for the entire Python
   verification. The physical write is < 0.2 % of the lock time.
2. **Commands:** every command rewrites the 9.6 MB Tour authority row. Slots and the
   transition also rewrite the 203–220 MB sporting-checkpoint row. Each rewrite
   frees the old overflow chain. With `secure_delete=1` every freed page is
   zero-filled. Those frames are pages the next rewrite reuses, so the zeros carry
   no lasting value. They are the "free" column, ≈ the old row size again. The
   remaining frames are the new row value and a few b-tree/freelist pages. No page
   was written twice within one transaction (WAL frame overwrite), no write lost
   its WAL reset, and every large COMMIT backfilled fully.
3. **WAL growth** is the largest single transaction: 408 → 441 MB high-water
   during W16 here, reaching the 530 MB at W18 of the Linux nightly. All read
   transactions are request-scoped (`BEGIN` … `ROLLBACK`). None stayed open across
   requests, and in the sequential harness none spanned a writer's commit. A
   lingering reader therefore did not cause the growth.
4. **Cross-platform:** the Windows x64 pool-3 nightly reported 261.5 MB WAL after
   W17, about one checkpoint rewrite without zero-fill. Python.org Windows builds
   ship their own SQLite without `SECURE_DELETE`. This is an inference from the
   two nightly reports and the measured doubling, not a Windows measurement.
   Check on Windows with the command below.
5. An exact retry of an already executed Week Transition (helper's second
   `/execute`) holds `BEGIN IMMEDIATE` for 76 s and writes nothing. That is
   verification CPU under the writer lock, outside this physical task. Handed off.

Micro-confirmation (raw `sqlite3`, 9.6 MB row, changed-length UPDATE): 4,694 frames
with `secure_delete=1`, 2,351 with `FAST` and with `0`. The equal-length case
overwrites in place: 2,347 frames in every mode.

## Change

`create_sqlite_engine` adds `PRAGMA secure_delete=FAST` to the existing connect
hook, after `foreign_keys` and `journal_mode`. FAST still zero-fills deleted
content on b-tree pages that are written anyway. It never zero-fills freelist
pages, so it never adds I/O. File format, page layout rules, `synchronous`, the
journal mode, transaction boundaries, explicit Save, rollback, reader isolation,
integrity checks and every Saved/live schema are unchanged. Existing databases
open and update unchanged (test below). The setting is per connection; nothing is
stored in the file. On a library already built without `SECURE_DELETE`
(e.g. Windows Python), only the in-page b-tree clearing is added, which has no
I/O cost. Freed pages keep their old bytes on the freelist until reused (FAST
semantics). Product data here is not secret, so no product rule depends on
zero-filled free pages.

## A/A and alternating A/B (`ab-slot1`)

Input: the measured state after W16 Edition 2 Draw Save (`w16-pre-slot1.sqlite`,
SHA-256 `d696a458…d70612`, 98 revisions). Each trial is a fresh process with a fresh
copy of that file. It does a cold inspect, global slot 1 (`next-slot`), its Save,
and an exact retry of the same Save request (an uncertain response). Order
`A B B A A B`.

| trial | slot wall s | slot CPU s | slot lock s | slot COMMIT s | slot WAL frames | slot process write MB | WAL file MB | DB MB | Save wall s | Save lock s | Save COMMIT s | Save frames | slot / Save peak RSS GiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 01-A | 99.63 | 99.10 | 97.88 | 0.82 | 103,857 | 842.1 | 408.1 | 528.1 | 93.66 | 90.11 | 0.05 | 1,989 | 6.71 / 8.05 |
| 02-B | 106.25 | 106.05 | 104.60 | 0.45 | 54,142 | 441.5 | 212.7 | 528.1 | 101.29 | 97.90 | 0.05 | 1,989 | 6.84 / 8.13 |
| 03-B | 95.10 | 94.93 | 93.30 | 0.43 | 54,142 | 441.5 | 212.7 | 528.1 | 91.98 | 88.63 | 0.04 | 1,989 | 6.91 / 8.16 |
| 04-A | 92.36 | 91.90 | 90.82 | 0.79 | 103,857 | 842.1 | 408.1 | 528.1 | 88.77 | 85.57 | 0.04 | 1,989 | 6.83 / 8.09 |
| 05-A | 89.47 | 88.77 | 88.20 | 0.75 | 103,857 | 842.1 | 408.1 | 528.1 | 89.78 | 86.77 | 0.05 | 1,989 | 6.71 / 8.03 |
| 06-B | 101.76 | 101.36 | 99.98 | 0.51 | 54,142 | 441.4 | 212.7 | 528.1 | 99.61 | 96.81 | 0.05 | 1,989 | 6.77 / 8.06 |
| **mean A** | 93.82 | 93.26 | 92.30 | **0.787** | **103,857** | **842.1** | **408.1** | 528.1 | 90.74 | 87.48 | 0.048 | 1,989 | 6.75 / 8.06 |
| **mean B** | 101.04 | 100.78 | 99.30 | **0.464** | **54,142** | **441.5** | **212.7** | 528.1 | 97.63 | 94.45 | 0.047 | 1,989 | 6.84 / 8.12 |

- **Deterministic physical effect:** each arm repeats its frame count, write bytes
  and WAL size exactly. B appends 47.9 % fewer WAL frames, writes 400.7 MB less,
  and leaves a WAL file 195 MB smaller. COMMIT is 0.32 s shorter, and the A and B
  COMMIT ranges (0.75–0.82 vs 0.43–0.51 s) do not overlap. DB size is identical:
  the same pages are allocated and reused, only the zero-fill is gone.
- **Wall/CPU: no conclusion beyond noise.** The A/A spread is 89.5–99.6 s for the
  slot. B is on average 7 s slower, but the Save is slower by the same 7 s, and
  Save performs identical physical work in both arms (same 1,989 frames, same
  COMMIT). That points to host drift during the B trials, not the change. The
  removed work is ≤ 0.4 s of COMMIT plus kernel page-cache copying per large
  command on this host. Slower storage (hosted runners, notebooks) pays more for
  the same 400 MB, but that is not measured here.
- **Logical equality:** in all six trials, the revision rows, audit events, all
  16,210 Saved v2 nodes, Working Draft, live checkpoint, live Tour, standalone
  match row and Branch rows (wall-clock columns excluded) have identical digests.
  The final Tour inspection digest `d6c96b60…a705` and the new HEAD
  `saved-revision-b29c9202…` are also the same. Every retry of the same Save
  request returned `409` with `saved=true` and the unchanged HEAD: no second
  revision.
- Peak RSS is unchanged (slot 6.7–6.9 GiB, Save 8.0–8.2 GiB).

## Restart, reader, rollback and interrupted Save

Each case ran as a fresh process on a fresh SHA-checked copy. It used the same ID
sequence as the A/B trials, so its logical state can be compared with them.

- **Week Transition A/B pair** (input after both W16 confirms,
  `w16-pre-transition.sqlite` `e7e05927…7242`, transition + Save + exact retry):

  | | A | B |
  |---|---:|---:|
  | WAL frames | 112,170 | **58,525** (−47.8 %) |
  | process write | 909 MB | **477 MB** |
  | WAL file | 441 MB | **230 MB** |
  | COMMIT | 1.18 s | **0.49 s** |
  | DB size | 573.0 MB | 573.0 MB |

  Transition wall time was 148.7 / 150.3 s and its Save 101.6 / 99.0 s, with peak
  RSS 8.1 / 7.9 GiB. The logical state is identical in both arms, as are the
  inspection digest `35918147…4384` and the new HEAD `saved-revision-2ab3d486…`.
  The retry of the same Save request returned 409.
- **Restart** of the uninterrupted post-Save state of both arms (03-B, 04-A): a new
  process, first cold read 225 / 235 s, Tour inspection equal to the pre-restart
  inspection (`d6c96b60…`). `verify_saved_history_http` and the complete
  SQLite Saved v2 ancestry check passed (99 revisions). The restart changed no
  logical row, and the post-Save states of A and B are logically identical.
- **Rollback after a flushed write** (B): a diagnostic hook raised after the slot
  command had flushed its 211 MB live-row rewrite, inside the production
  transaction. Before the rollback, 211 MB of uncommitted pages had already
  spilled into the WAL file; `mxFrame` stayed 0. HTTP returned 409. Saved HEAD,
  checkpoint and Tour fingerprints and draft version were unchanged. The real
  command then committed 54,142 frames. The final logical state and inspection
  equal the uninterrupted B trials.
- **Controlled termination right after the Save COMMIT** (A and B):
  `os._exit` ran inside the COMMIT wrapper. There was no HTTP response, no
  post-commit Python, no explicit checkpoint and no connection close. The
  receipt was therefore lost, exactly as with a crash. A new process opened the
  file with its `-wal`/`-shm`. HEAD was the committed revision, 99 revisions
  passed the history API and ancestry checks, and the inspection equalled the
  uninterrupted run. The logical state equalled the uninterrupted trials. This
  Save appended 1,989 frames, more than `wal_autocheckpoint`, so the COMMIT had
  already backfilled them. The WAL-only case is next.
- **Termination with the committed Save only in the WAL** (B). Input:
  `w16-after-plan-save.sqlite` (`0894ef47…067e`). The run performed Edition 1
  submit/approve/draw and the Draw Save, then exited right after its COMMIT.
  The COMMIT appended 60 frames and backfilled none (`nBackfill` 0). The main
  file still had 130,117 pages and lacked the new revision. A new process
  recovered from the WAL: HEAD `saved-revision-b241a811…`, 97 revisions,
  history API and ancestry checks passed. Inspection and every logical row
  equal an uninterrupted run with the same ID sequence (`ref-draw-B`).
- **Concurrent reader.** The production HTTP read of a historical revision
  (`GET …/saved-revisions/{id}`, revisions 50 and 20) concurrently with the slot
  Save was **killed by the 15 GiB container OOM limit** in all four attempts. The
  in-process uvicorn held the Save and the read at the same time: 12.6–13.9 GiB
  anon RSS, `dmesg` "Memory cgroup out of memory". The read validates the
  complete reachable lineage while the Save holds ~8 GiB. That is a memory
  finding outside physical persistence. It is recorded here because the 120 s
  Save acceptance cannot be shown with such a reader on a 15 GiB host, let alone
  the 8 GB reference PC.
- **Long reader holding a historical revision across the commits** (separate
  process, A and B). One SQLite read transaction read the actual bytes of
  revision 50: its envelope and all 7,399 reachable Saved v2 nodes,
  52.4 M characters (111.1 M logical). It held that snapshot for 311–315 s
  across slot 1 and its Save, then released it. The mechanism:

  | | A | B |
  |---|---:|---:|
  | slot command frames / backfilled in its COMMIT | 103,857 / **0** | 54,142 / **0** |
  | Save frames / backfilled | 1,989 / **0** (appended, no WAL reset) | 1,989 / **0** |
  | WAL frames held when the reader ends | 105,846 | 56,131 |
  | WAL file | 436 MB | 231 MB |
  | deferred PASSIVE checkpoint after release (separate instrumented call) | 105,846 frames, 0.82 s | 56,131 frames, 0.53 s |

  Throughout the reader's lifetime, the reader keeps every later commit in the
  WAL. No checkpoint can backfill past its snapshot, and the next writer cannot
  restart the WAL, so all commits made in that time add up. Writers are not
  blocked: lock wait stayed 0.00 s, and the Save took 87.3 / 92.5 s with the
  same frames. The copy work moves out of the commands to whoever checkpoints
  after the reader ends. For the command, `write_bytes` was 221 vs 426 MB.
  The logical state equals the A/B trials of the same arm. This explains how a
  WAL can exceed one rewrite, for example several slot commands during one long
  Viewer/Task Center read. The change halves each such retained commit. The
  harness itself has no concurrent reader: every read transaction it made was
  request-scoped and none spanned a commit.

## Tests actually run (final source, Python 3.11.18, pinned lock)

- New `tests/infrastructure/test_sqlite_secure_delete_fast.py` (`pr_critical`):
  - every production connection reports `secure_delete=2`, with WAL and
    foreign keys unchanged;
  - a changed-length rewrite of a 2 MB row through the production engine writes
    only its new pages (vs. a forced `secure_delete=1` baseline that also
    rewrites the old chain); the value, `integrity_check` and a reopened engine
    are correct;
  - a database written with `secure_delete=1` opens, reads and updates unchanged.

  On `buuk` sources (Ubuntu SQLite) the first two fail and the compatibility test
  passes.
- That file plus `tests/infrastructure/test_saved_v2_store.py` and
  `test_process_measurement.py`: 45 passed, 1 skipped (Windows-only reader).
- Real HTTP/SQLite: the new file, `test_saved_revision_history_api.py`, all
  `tests/api/test_saved_v2_*.py` and `test_calendar_tour_flow.py`: **37 passed,
  4 deselected** (the four `two_closed_seasons` widths, run by the
  `saved-v2-acceptance` workflow, 300 min). Took 24 min 42 s.
- **Not run:** the complete `pr_critical` (without the CI changed-module filter
  it is thousands of tests; Fast CI runs its filtered set on the PR), the full
  suite, the Ready/manual acceptance workflows (Draft), Windows and the
  five-season matrix.

## Is physical persistence the next priority?

No. For Save, the physical cost is ≤ 0.13 s per 70–98 s lock and ≤ 8 MB. For
commands, after this change the physical cost is ≈ the row being rewritten, once
(≈ 212 MB WAL per slot/transition). That cost remains structural. Removing it
would need a different live storage layout for the sporting checkpoint, which is a
live-schema change and outside this task. CPU optimization of verification under
the writer lock should continue first: #1945 hand-off 2–4, and the 76 s no-op
retry above. The OOM of the concurrent production history read during a Save
(above) is a memory problem, not a physical persistence problem, and needs its own task.

## Reproduction commands

```bash
# arm A as in #1946 (tree 46156098…): #1936 recipe on buuk 29784d5, then
#   git cherry-pick -x e1ded04 649e858 a2cfc1a 12ddf1a 9bf979a d4b5705 f23eb3f 61e2a59 44edd01 a0e18e8
# arm B: arm A + this PR's src/beta_engine/infrastructure/db/engine.py
export PYTHONPATH=src:.:tests/api BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 \
  BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 REPRO_HARNESS=<harness 51dbde8>/scripts
P=<this PR checkout>/scripts/profile_w16_sqlite_wal.py
# baseline profile (explore-1 without, explore-2 with page attribution; slow)
PROBE_FRAMES=1 python $P run --input after-W15.sqlite \
  --sha 3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304 \
  --stages plan,draw1 --keep-each-save --id-seed w16-phys --out runs/explore-1
PROBE_FRAMES=1 PROBE_DBSTAT=1 PROBE_FRAME_HASH=1 python $P run \
  --input runs/explore-1/after-02-*.sqlite --sha <its sha> \
  --stages drawrest,slots,confirm,transition --keep-each-save --id-seed w16-phys-rest --out runs/explore-2
python $P report runs/explore-2
# timing trials, one process each, order A B B A A B, from the post-Draw-2 backup (pre-slot1)
python $P run --input runs/explore-2/after-01-*.sqlite --sha <its sha> --stages slots \
  --max-slots 1 --retry-saves --keep --id-seed ab-fixed --out ab/01-A     # cwd: the arm-A tree
python $P compare ab
# transition pair from the backup after both confirms (after-06)
python $P run --input pre-transition.sqlite --sha <sha> --stages transition --retry-saves --keep \
  --id-seed ab-fixed-tr --out tr/01-A
# restart of a kept post-Save state
python $P restart --input ab/03-B/post.sqlite --sha <sha> --expect-inspection <final_inspection_sha256> --out restart-03-B
# rollback after a flushed write (diagnostic hook in the driver process only)
python $P run --input pre-slot1.sqlite --sha <sha> --stages slots --max-slots 1 --retry-saves \
  --id-seed ab-fixed --fail-first-execute --out rollback-B
# termination right after the Save COMMIT, then recovery from SQLite/WAL (exit code 86 expected)
PROBE_EXIT_AFTER_COMMIT=/calendar-tour/save python $P run --input after-plan-save.sqlite --sha <sha> \
  --stages draw1 --id-seed crash-draw --out crash-draw-B
python $P restart --input crash-draw-B/work.sqlite --sha <sha of work.sqlite> \
  --expect-inspection <inspection of the uninterrupted ref-draw-B run> --out recover-draw-B
# one SQLite read transaction over revision 50 held across slot 1 and its Save
python $P run --input pre-slot1.sqlite --sha <sha> --stages slots --max-slots 1 --retry-saves \
  --id-seed ab-fixed --hold-reader saved-revision-6fb67f71564249b082f2f72c96672963 --out held-reader-B
```

The timing, restart, rollback and termination trials ran an earlier copy of the
same probe and driver, with identical measured code. The repository version adds
Windows portability, `report`/`compare` and `--hold-reader`. The held-reader and
WAL-only termination trials ran the repository version.

Windows x64 (PowerShell, same locked dependencies; not run in this task):

```powershell
$env:BETA_ENGINE_NEW_RUN_SAVED_STORAGE = "saved_v2"; $env:BETA_ENGINE_MATCH_WORKERS = "0"
$env:PYTHONHASHSEED = "0"; $env:PYTHONPATH = "src;.;tests/api"; $env:REPRO_HARNESS = "<harness>\scripts"
python -c "import sqlite3;c=sqlite3.connect(':memory:');print(sqlite3.sqlite_version, c.execute('pragma secure_delete').fetchone(), 'SECURE_DELETE' in [r[0] for r in c.execute('pragma compile_options')])"
python <PR>\scripts\profile_w16_sqlite_wal.py run --input after-W15.sqlite --sha 3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304 --stages plan,draw1 --keep-each-save --out runs\win-explore-1
python <PR>\scripts\profile_w16_sqlite_wal.py report runs\win-explore-1
```

If the first command prints `(0,) False`, Windows has no zero-fill to remove, and
the expectation is equal frame counts in both arms there.
