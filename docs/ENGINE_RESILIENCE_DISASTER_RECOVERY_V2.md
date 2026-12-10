# Engine Resilience & Disaster Recovery V2 — 9 December 2026 (unmerged candidate)

Follow-up to V1 ([`ENGINE_RESILIENCE_DISASTER_RECOVERY_V1.md`](ENGINE_RESILIENCE_DISASTER_RECOVERY_V1.md),
Draft PR #2040). This is a separate Draft PR stacked on the V1 branch
`claude/serene-johnson-xcgt4s` (head `07d0996`). Work can therefore finish its
review of #2040 independently. Branch: `claude/serene-johnson-xcgt4s-v2`.

This PR does not change any sporting rule, Master decision, Saved
schema or fingerprint, CI gate or production configuration. It does not
touch Generation II (#1991, #1992, #2031), the ATP research or other agents' branches.
Two proposals would change the product contract (§5). They are documented
here but not implemented.

**Update 10 December 2026: integrated with the merged V1.** #2040 was merged
into `buuk` together with the owner's commit `95d7180b`. That commit sets the
rule that a raw OS error (`ENOSPC`, …) or `MemoryError` never promises a
rollback: the answer is `unknown_verify_after_restart`, not retryable. It
also gives the same answer for the final step of the legacy next-season
bootstrap.

This branch now merges `buuk`, and P1-1 follows that rule:
* A commit seen by the request upgrades only a **rollback promise**, i.e. a
  transaction-scoped SQLite fault, to `committed_before_failure_verify_state`.
* A fault that already asks for verification keeps the owner's wording.

The tests below were updated accordingly:
* A `MemoryError` before or after the Save commit now expects verification.
* A `SQLITE_BUSY` before the commit still expects rollback.
* A `SQLITE_BUSY` after the commit expects "committed, verify".

The same integration exposed a hang under a real memory limit, which is
fixed on this branch because the V2 memory tests depend on it. Under the
limit, the operating system created the Full Simulation lease-renewal thread
but its Python bootstrap died. `threading.Thread.start` then waited forever,
so the dispatcher hung and the lease stayed reserved until it expired. The
renewal thread now starts with a bounded wait (5 s); if it fails, the lease
is released and the task becomes recoverable. Tests:
`tests/infrastructure/test_resilience_v3_lease_renewal_start.py` and the two
real-limit tests in `test_resilience_v2_memory_http.py`. The V3 document
records this as P2-3.

## 1. Method

The environment for every test is bounded and isolated:

* **Databases:** a disposable copy of an SQLite database per test.
* **Processes:** real separate server processes, for kills and memory limits.
* **Disk limits:** `PRAGMA max_page_count` produces a genuine `SQLITE_FULL`;
  no real disk is ever filled.
* **Memory limits:** the soft `RLIMIT_AS` is lowered with `prlimit`, on the
  child server process only. The hard limit stays unlimited and the soft
  limit is restored afterwards. Neither the host nor the test process is
  ever constrained.
* **Comparison:** every recovered run is compared with an uninterrupted
  control run on a copy of the same base, using the same deterministic
  engine IDs.

Synthetic injections are named as synthetic wherever they are used.

## 2. Review of V1 (own implementation)

| Question | Result | Evidence |
| --- | --- | --- |
| Could the classifier promise a rollback after a write was already committed? | **Yes, it could (P1-1, fixed).** | Save runs two read transactions after its COMMIT (traced: 9 statements after the last write commit). A `MemoryError` or `SQLITE_BUSY` there was answered with "not committed, rolled back, repeat". Reproduced on V1 code for both cases. |
| Is `synchronous=FULL` a significant performance regression? | **No.** | FULL was already SQLite's compiled default (2) on 3.45.1 and 3.53.1, also after the switch to WAL. V1 pinned it, so the effective value did not change. Measured cost of FULL against NORMAL: 0.09–0.13 ms against 0.007 ms per small commit, and 1.42–1.45 ms against 1.15 ms per 256 KiB commit. Execute, Save and Restore each have exactly one write commit (counted with SQLAlchemy events), so the cost is under 1 ms per operation. Windows was not measured. |
| Storage Health endpoint: security, concurrency and cost | **One real cost problem (P2-2, fixed).** | Security: like every other admin endpoint it is a local-server endpoint without authentication. It only reads and returns the path the operator configured. Cost: an online `integrity=full` check on a large database holds a read snapshot, so the WAL cannot be checkpointed. Measured: WAL grew to 303 MiB with a held reader during 300 × 1 MiB rewrites, against 4.1 MiB without one. Concurrency: parallel full checks multiplied this. |
| fsync failure before and after the atomic rename | **Honest in V1. One adjacent P2 found and fixed (P2-1).** | When fsync of the staged file fails *before* the rename, the original is kept, no temporary file remains and the error is classified as `io` / "verify state". When fsync of the directory fails *after* the rename, the new content is already visible. The error is still classified as "verify", never as "rolled back". Services re-read the file, so no stale cache remains. The World Package dataset swap, however, had an unprotected window between its two renames (P2-1). |

## 3. Findings by severity

No P0 was found: no lost or duplicated sporting result, no Saved corruption
and no non-deterministic recovery.

### P1-1 — An error after a committed write was reported as "rolled back, repeat" (fixed)

* **Problem.** V1 mapped every storage or memory fault in a request to
  `not_committed_rolled_back` with `retryable=True`. Save runs read
  transactions after its COMMIT. A fault there means the Save *did* happen,
  yet the operator was told to repeat it. The repeat is safe, because the
  draft-version check returns 409 and no duplicate revision is created. The
  message, however, was false, and a different command without such a check
  could be duplicated by following the advice.
* **Reproduction.** `tests/api/test_resilience_v2_commit_boundary_http.py`
  raises the fault once at the first statement after the Save's write commit,
  for both `MemoryError` and `SQLITE_BUSY`. On V1 code both cases return
  `not_committed_rolled_back` (verified).
* **Fix.** `infrastructure/db/commit_tracking.py` counts the write commits
  of each request through SQLAlchemy `commit` and `handle_error` events. A
  failing COMMIT is not counted. The count is kept in the ASGI scope and a
  ContextVar, so threadpool endpoints are covered too. If a request already
  committed, the handler answers with the same HTTP status and the code
  `committed_before_failure_verify_state`, sets `retryable=false`, sends no
  `Retry-After`, and the message (EN/CS) says to reload and verify before
  any repeat.
* **Tests.** After commit (memory, busy): 503, no rollback promise, exactly
  one new Saved Revision, retry 409. A fault before commit: still "rolled
  back", and the retry succeeds once. A failing COMMIT itself (synthetic,
  rolled back by the driver): still "rolled back", 507.
* **Limitation.** Writes outside the SQLAlchemy engine are not counted. The
  only such writers are JSON files, which have their own atomic writer.

### P2-1 — Crash between the two renames of a World Package dataset swap left no country dataset (fixed)

* **Problem.** `replace_dataset` renames `countries` → `.countries-backup` and
  then the staged directory → `countries`. A kill between the two renames left
  no `countries` directory, so every country read failed until manual repair.
* **Reproduction.** A real child process is killed with `os._exit` right
  after the first rename. On V1 code, 3 of the 5 file tests fail.
* **Fix.** `recover_interrupted_swap()` runs when the index is loaded and before the next
  replacement. It moves the backup back only when `countries` is missing,
  neither path is a symlink, and the backup is a real directory. It then
  fsyncs the package directory. The staged JSON is also fsynced before the
  rename, and the directory after the promotion.
* **Tests.** `tests/infrastructure/test_resilience_v2_files.py`: after the
  kill, the configuration equals the state before; the next replacement
  works; a symlinked backup is never followed.
* **Limitation.** One orphaned `.countries-stage-*` directory from the killed
  writer remains. It is harmless and never read, but it is not removed
  automatically.

### P2-2 — An online full integrity check could grow the WAL without bound (fixed)

* **Problem.** `GET /admin/storage/health?integrity=full` read the whole
  database in one snapshot without any time limit, and any number of these
  checks could run at once. Each one blocks WAL checkpoints for its whole
  duration (see the measurement in §2).
* **Fix.** An online check now has a 30 s budget (an SQLite progress handler
  interrupts it). After the budget it reports `integrity_check_incomplete`
  (warning) instead of a result, and only one online check runs at a time;
  a second one gets 409 `storage_check_in_progress`. `integrity=none` is
  unaffected. The offline CLI keeps unbounded checks.
* **Tests.** A zero budget reports "incomplete" and a TRUNCATE checkpoint
  succeeds afterwards. The single-flight test runs over HTTP. Both fail on
  V1 code.

### P2-3 — A Full Simulation worker that could not start kept the global lease for 180 s (fixed, two paths)

* **Problem A (storage).** Start or Recover commits the task as `queued`
  together with the global execution lease. If the worker's first write
  failed (for example a full disk), the claim raised before the lease context
  was entered. The lease stayed reserved for its full 180 s, the task showed
  `queued` with a stale heartbeat, and *every* Full Simulation in the database
  was blocked.
* **Problem B (memory).** This was found with a **real memory budget**.
  Under a soft `RLIMIT_AS` just below the process size, the first thing that
  fails is starting a new thread, because its stack needs a new mapping. The
  lease-renewal thread was started outside the lease context's `try`, which
  gave the same 180 s block. The task showed `active` with a stale heartbeat.
* **Reproduction.** A: `test_worker_that_cannot_claim_a_recovered_task_releases_the_global_lease_at_once`
  (real `SQLITE_FULL` on the worker thread). B:
  `tests/api/test_resilience_v2_memory_http.py`, with a real `prlimit` on a
  separate server process. On the old code it stays `active` / stale with
  the lease held (verified).
* **Fix.** For A, `_release_unclaimed` frees the lease only if it still
  holds this task's token. The task is then immediately `recoverable`. For
  B, the lease context releases the lease when the renewal thread cannot
  start; the worker records `failed` with the cause ("…stopped before running
  any step; committed state is unchanged…") and only if it still owns the
  task. The server stays alive.
* **Tests.** The failure is visible within seconds, not 180 s. A repeated
  recovery under the same pressure fails the same way. A SIGKILL while the
  process is limited, followed by a restart, keeps `failed` and the error.
  Recovery after the limit is lifted equals the uninterrupted control
  exactly.

### P3-1 — No way to tell whether a Save whose reply was lost actually happened (added, read-only)

* `GET /admin/runs/{run}/branches/{branch}/calendar-tour/save-status?expected_draft_version=N&expected_calendar_tour_fingerprint=F`
  returns one of three answers:
  * `not_saved`: the draft is still at N and its current Tour fingerprint is F;
  * `saved`: the current clean draft is at N + 1 and the Saved head records
    that exact Save. The original Timeline binds the authenticated Tour Save
    summary to the matching audit event and draft version. A native fork uses
    the input version and fingerprint in its immutable Save summary;
  * `superseded`: the current state cannot confirm that request.
* The status response, authenticated Saved head and Save evidence come from
  the same read snapshot. The returned Tour fingerprint is the current one.
* **Tests.** The connection is cut by a real kill before COMMIT and after
  COMMIT. Before COMMIT the answer is `not_saved` and the retry returns 201.
  After COMMIT it is `saved`, the retry returns 409 and there is no
  duplicate revision. An invalid fingerprint returns 422.
* Save itself is unchanged; see §5 for the contract proposal.

### P3-2 — No automatic detection of operational problems before continuing (added, advisory only)

* `operational_preflight` (`GET /admin/storage/preflight`, schema
  `engine_operational_preflight.v1`, `advisory_only: true`) reads in one
  snapshot. It reports the storage health and these findings:

  | Finding | Severity | Meaning |
  | --- | --- | --- |
  | `wal_not_checkpointing` | warning | WAL larger than max(64 MiB, DB size) |
  | `task_interrupted_requires_recovery` | warning | queued/active task without a live lease |
  | `task_failed_awaiting_recovery` | warning | task in `failed` state |
  | `task_record_unreadable` | critical | task record cannot be read |
  | `interrupted_season_bootstrap` | warning | season bootstrap Run with no season state |

* The Full Simulation worker logs these findings before it claims a task.
  It never blocks, so product behaviour is unchanged.
* **Tests.** A clean database has no findings. Each finding appears in a
  real reproduced situation and disappears once the cause is resolved. The
  logical dump is unchanged by the read.

## 4. Scenarios verified without a code change

| Scenario | Result |
| --- | --- |
| Week Transition, Season Transition, Restore and Fork killed **before** COMMIT and **after** COMMIT (real separate server process, `os._exit`) | Each operation commits exactly once (write statements: week 3, season 3, save 4, fork 6, restore 24, all in a single transaction). Before COMMIT: the logical dump is unchanged and the retry returns 201. After COMMIT: the state is already applied; a retry replays or conflicts and never duplicates. `integrity_check` is ok. The final state equals the control (8 cases, `test_resilience_v2_crash_operations_http.py`). |
| Process killed after COMMIT but before the HTTP response | The same "after COMMIT" cases: the client gets no answer, and the state is durable and identical to the control. |
| Repeated `SQLITE_FULL` during recovery | The task fails closed again with nothing half-advanced; a later recovery equals the control. |
| Recovery command itself fails on a full disk (synthetic `SQLITE_FULL` on its UPDATE) | 507, rolled back, the task is exactly as before and can still be recovered; the later result equals the control. |
| `_finish` cannot record a failure because the disk is full | The lease is released in `finally`, the task shows `recoverable` with no error, and the preflight names it. |
| Execute and Save under a real `RLIMIT_AS` up to 1 MB below the current size | Both succeed (201). Plenty of address space is already reserved, so this limit is not reached; integrity is ok and retries replay or return 409. |

## 5. Product-contract proposals (not implemented; owner decision)

1. **Save replay receipt.** Store the Save's response keyed by
   `(run, branch, expected_draft_version, expected fingerprint)`. An identical
   retry after a lost reply would return the original 201 instead of 409. The
   cost is one extra row per Save inside the same transaction; it does not
   affect Saved history or fingerprints. Until then, the read-only
   `save-status` endpoint gives the same answer without any change in
   behaviour.
2. **Preflight in the UI and as an optional gate.** Show the advisory
   preflight before Full Simulation start and recovery. If the owner wants
   it, make the critical finding (`task_record_unreadable`) and
   `storage_corrupt` block a new start. Blocking is a product decision; V2
   only logs and reports.

## 6. Remaining limitations

* **Power loss** is still not emulated.
* **Memory limit failure point.** A real `RLIMIT_AS` makes thread start fail
  first. A `MemoryError` deep inside a sporting step under a real limit was
  not reached: the operations are short, and glibc arenas already have room.
  That path is still covered by V1's injected `MemoryError`. A kernel OOM
  kill is the SIGKILL case and is covered.
* **Mid-run kill under memory pressure.** The test task finishes in about
  1 s, so the kill happens while the worker is already stopped by the limit,
  not in the middle of a step. V1 covers kills at the first write, before
  COMMIT and after COMMIT.
* **Linux only.** The memory tests need `prlimit` (Linux) and are skipped
  elsewhere. Nothing was run on Windows.
* **Leftover file.** One orphaned World Package stage directory remains
  after a kill during a swap (P2-1).
* **Unprotected dispatcher log write.** If logging itself fails inside the
  dispatcher's exception handler, the dispatcher thread could stop. This was
  not reproduced and is not fixed.
* **Commit tracking scope.** It sees only the request's own engine.
  Background work is tracked by its own task state instead.

## 7. Recommendations for Generation II (not implemented; Gen II unchanged)

1. **Track the commit boundary.** Make "did this request commit?" an
   explicit property of every command result. Never derive "safe to repeat"
   from the error type alone (P1-1).
2. **Replay receipts for every state-changing command**, not only Execute,
   so that a lost reply never needs a heuristic status endpoint (§5.1).
3. **Start every resource before reserving anything.** Threads, file
   handles and connections should be acquired before a global lease or
   reservation is committed. Otherwise every reservation needs a release
   path that is itself safe under the same fault (P2-3).
4. **Use bounded, single-flight maintenance reads.** Long snapshots block
   WAL checkpoints. Run online verification in chunks or under a budget, and
   leave full checks to offline runs (P2-2).
5. **Keep directory swaps recoverable.** A swap must be recoverable at
   start-up in a single rename, or be made atomic through a pointer file
   (P2-1).
6. **Make the advisory preflight the first step of every long run.** Run it
   before each season of a 50-season run, together with an offline
   `storage_check --integrity full` and a verified backup.
7. **Add real memory-budget tests** (`prlimit` on a child server) to Gen II
   acceptance for every worker that starts threads or processes.

## 8. Test evidence

Python 3.12 with the locked CI dependencies, SQLite 3.45.1, Linux x86-64. The
exact results for the final head are listed in the PR description.

| Module | Kind |
| --- | --- |
| `tests/api/test_resilience_v2_commit_boundary_http.py` | real HTTP/SQLite; faults after and before commit; single-flight health |
| `tests/api/test_resilience_v2_crash_operations_http.py` | real separate processes killed before and after COMMIT; Save status |
| `tests/api/test_resilience_v2_recovery_http.py` | real `SQLITE_FULL` in the worker; repeated faults; fault in recovery |
| `tests/api/test_resilience_v2_memory_http.py` | real `RLIMIT_AS` on a separate server process; SIGKILL and restart |
| `tests/infrastructure/test_resilience_v2_files.py` | real process kill during a dataset swap; fsync EIO before and after rename; bounded integrity |
| `tests/infrastructure/test_resilience_v2_preflight.py` | engine database; reproduced interrupted bootstrap and WAL growth |
