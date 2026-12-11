# Engine Resilience V3 — Verified Backup & Long-Run Recovery (10 December 2026, unmerged candidate)

V3 is the third phase of the Engine Resilience & Disaster Recovery initiative:
* V1: [`ENGINE_RESILIENCE_DISASTER_RECOVERY_V1.md`](ENGINE_RESILIENCE_DISASTER_RECOVERY_V1.md), Draft PR #2040.
* V2: [`ENGINE_RESILIENCE_DISASTER_RECOVERY_V2.md`](ENGINE_RESILIENCE_DISASTER_RECOVERY_V2.md), Draft PR #2041.

V3 is the separate Draft PR #2042 on branch `claude/serene-johnson-xcgt4s-v3`.

**Dependencies.** #2040 (V1) was merged into `buuk` on 10 December 2026
together with the owner's commit `95d7180b`. #2041 (V2) now targets `buuk`
and merges it. #2042 is stacked on #2041. Merge order: #2041 → #2042. Review
#2042 against its stacked base `claude/serene-johnson-xcgt4s-v2`.

**Owner rule integrated.** `95d7180b` decided that a raw OS error or
`MemoryError` never promises rollback; it answers `unknown_verify_after_restart`.
V2 and V3 now follow it:
* Commit tracking upgrades only a transaction-scoped SQLite rollback promise
  to "committed, verify".
* Every test that expected a rollback after an OS or memory fault was
  updated (§2 P2-2).

**What V3 does not change.**
* Sporting rules, the Master, AGENTS, Saved schemas and fingerprints, CI
  gates and production configuration stay unchanged.
* Generation II (#1991, #1992, #2031), the ATP research and other agents'
  branches are untouched.
* No automatic backup is introduced. The verified backup and the
  long-run probe are **experimental tools under `tools/resilience/`**. The
  engine, the API, the desktop launcher and any schedule never import them.
  Adopting them is an owner decision (§6).

## 1. What existed (survey)

| Mechanism | Where | What it guarantees | Gaps found |
| --- | --- | --- | --- |
| Desktop offline ZIP backup (`--backup`, `--verify-backup`) | `tools/desktop/launcher.py` | Engine must be stopped (OS data lock). A SQLite online-backup snapshot including committed WAL frames, `quick_check`, a SHA-256 manifest, no symlinks, publication via `.part` file and link/rename, verification without extraction | No fsync before publication (P2-1); full disk messages (P3-1); no restore command; no Saved-level verification; a killed backup leaves a hidden `.part` and a private temporary snapshot (§7) |
| Manual folder copy (documented in `docs/WINDOWS_PREVIEW.md`) | operator | Whole data folder, engine stopped | Copying only `beta_engine.db` after a crash would lose committed WAL frames. The doc correctly says "whole folder". |
| Run/Branch archive export/import | `run_branch_archive_service.py`, `/admin/run-archives` | Per-Run reviewed export; hostile and truncated archives are refused before any target write (`test_run_branch_archive_boundaries.py`) | Validation-DB commits counted as request writes (P2-2) |
| Saved revision restore (within a Branch) | Calendar Tour `/restore` | One transaction; V2 kill tests | — |

**Read-only snapshot of a crashed WAL database (probed).** After a writer was
killed with committed WAL frames, a `mode=ro` connection read every committed
row. This held with and without the `-shm` file, on SQLite 3.45.1 and 3.53.1.

## 2. Findings by severity

No P0 was found. No integrity-threatening data loss was reproduced in any
backup, restore or classification path.

### P2-1 — Desktop backup reported "complete" before the archive was durable (fixed)

* **Problem.** `offline_backup` wrote the ZIP to a hidden `.part` file,
  verified it by reading it back (the reads were served from the page cache),
  then published it with `os.link` on POSIX or `os.rename` on Windows and
  printed `BACKUP COMPLETE`. Nothing was fsynced at any point. After a power
  loss or OS crash, the final name could point to an empty or truncated
  archive. That archive is the one a user would later rely on.
* **Reproduction.** `tools/tests/test_desktop_backup.py::test_archive_is_fsynced_before_it_is_published`
  records the order of operations. On the old code there is no fsync at all.
* **Fix.** The archive is fsynced before publication, and the folder after
  it. On Windows there is no directory handle; NTFS journals the rename.
* **Limitation.** Power loss itself is not emulated (no custom VFS).

### P2-2 — Commit classification missed writes, and miscounted others (fixed)

V2 decided whether a request had committed from the SQL text SQLAlchemy sent.
The V3 audit of every significant write path found three gaps:

| Gap | Effect | Reproduced on V2 code |
| --- | --- | --- |
| Writes that do not start with a DML verb (raw driver cursor, `WITH … INSERT`, a leading comment) were not counted | A later fault would be answered "rolled back, repeat" for a **committed** write. This is the critical direction. No current production request was found that writes *only* this way (all raw-driver uses are reads), so this was a latent hazard. | 3 tests fail |
| Commits into the disposable archive-validation database counted | A preview that never touched the target was reported as "may have taken effect, do not repeat" (`SQLITE_BUSY` case, 503) | test fails (`committed_before_failure_verify_state`) |
| JSON configuration and World Package datasets are published by an atomic rename, which SQLite tracking cannot see | A fault after the rename (directory fsync `ENOSPC`, `MemoryError` while answering) said "rolled back, repeat" although the new file was live | 2 tests fail |

* **Fix.**
  * SQLite's own per-connection `total_changes` counter now decides whether
    a transaction wrote: rows inserted, updated or deleted by any route,
    including triggers. Schema statements still count by their verb.
  * The disposable validation engine is excluded with
    `exclude_from_request_tracking`.
  * The publish points (`replace_json_file`, the two-file World Package
    import, the per-country and whole-dataset World Package promotions) call
    `note_published()`.
* **After the owner rule (`95d7180b`).** A raw OS or memory fault after a
  file rename no longer says "rolled back" in any case. The recorded publish
  point now matters for a transaction-scoped SQLite fault raised after the
  rename; the parametrized test covers `ENOSPC`, `MemoryError` and
  `SQLITE_BUSY`.
* **Tests.** `test_resilience_v3_commit_classification.py` (7 tests) and
  `test_resilience_v3_file_publish_classification.py` (4 tests). Before
  publication a fault is still "rolled back", and the retry succeeds once.
  After publication the operator is told to verify, and a blind repeat is
  refused as a duplicate. Before publication an `ENOSPC` now also asks for
  verification (owner rule); the file is unchanged and the repeat succeeds
  once.
* **Remaining.** Two groups of write paths do not yet record their publish
  point:
  * The legacy season pipeline services write their own JSON registries with
    `tmp_path.replace(...)`, without fsync: season calendar, draws, entry
    lists, matches, results, awards, ranking snapshots, category points and
    tournament templates.
  * World Package *create country*, *delete country* and *population* edits
    use staged, compensating steps whose final point is in the service layer.

  For these paths, a fault after their rename can still be reported as a
  rollback. Recommendation: route them through
  `atomic_json_file.replace_json_file` (§6).

### P2-3 — Full Simulation dispatcher hung when the renewal thread died while starting (fixed)

* **Problem.** Under a real memory limit, the operating system created the
  Full Simulation lease-renewal thread, but its Python bootstrap died with
  `MemoryError` ("Exception ignored in thread started by"). CPython's
  `threading.Thread.start` waits for the new thread's start signal without
  a bound. The task dispatcher therefore hung for good:
  * the task stayed `active` with a stale heartbeat;
  * the global lease stayed reserved for its 180 s term;
  * no later Full Simulation task in that server process could run.
* **Reproduction.** The integration with `buuk` changed the memory layout.
  The two existing V2 tests with a real `RLIMIT_AS` on a separate engine
  process then failed: after 90 s the task was still `active` and holding
  the lease, and the server log showed the dead thread. Before the
  integration, the same limit failed one step earlier with `can't start new
  thread`, which V2 already handled.
* **Fix.** `full_simulation_invocation_lease` starts the renewal thread with
  `_thread.start_new_thread` and waits at most 5 s for it to report
  (`RENEWAL_START_SECONDS`). On failure it sets `stop`, releases the lease
  and raises, and the worker records "stopped before any step". A thread
  that starts late finds `stop` set and exits without renewing.
* **Tests.**
  * `tests/infrastructure/test_resilience_v3_lease_renewal_start.py`
    (3 tests; component, real SQLite): the thread is created but never runs,
    the thread cannot be created, and the thread starts late.
  * Both real-limit HTTP tests pass again.
  * The existing lease tests still pass.
* **Remaining.** `exact_text_digest.py`, new in `buuk` from other work, also
  starts a `threading.Thread` per call and could hang the same way under
  memory pressure. It is not changed here (other work's area); recommended
  for its owner.

### P3-1 — Desktop backup named a full disk as a damaged database or a raw OSError (fixed)

* A full *temporary* volume during the snapshot reported "Saved SQLite
  database cannot be safely backed up", which reads as data damage.
* A full *destination* volume surfaced as a raw `[Errno 28]`.
* Both are now named as missing space, with "original data unchanged". The
  check covers POSIX `ENOSPC`, `EFBIG`, `EDQUOT` and Windows
  `ERROR_DISK_FULL` / `ERROR_HANDLE_DISK_FULL`.
* **Tests.** The portable tests run on the Windows runner. A Linux test fills
  a **real tmpfs volume** (RAM-bounded, smaller than the archive): nothing
  is published, no `.part` is left, and the retry succeeds.

### P3-2 — SQLite reports a refused write that is not ENOSPC as a generic I/O error (documented)

With `RLIMIT_FSIZE` (the kernel's `EFBIG`), SQLite returned
`SQLITE_IOERR_WRITE`, not `SQLITE_FULL`; the errno is lost. The experimental
backup therefore classifies it honestly as `write_failed`, never as success
or as missing space. It also checks free space *before* writing.

## 3. Experimental verified backup (`tools/resilience/verified_backup.py`)

**Boundary.** SQLite's online-backup API copies the whole database in one
step, from one read snapshot, including committed WAL frames. Another
connection may keep committing during the copy. Every Saved Revision
committed at that instant is included and nothing after it. A backup at a
Saved or season boundary is simply one taken right after that Save or Season
Transition. Unsaved Working Draft state at the snapshot is preserved too; it
does not compromise the Saved history.

**Create.**
1. Check that the destination volume has room before writing.
2. Write the snapshot into a hidden `*.vb-part` directory.
3. Run a full `integrity_check` and `foreign_key_check`.
4. Validate **every Branch's complete Saved lineage** read-only with the
   engine's own reader (`get_branch_saved_revision_history`: content hashes,
   lineage and Saved v2 node authentication), and run the V2 advisory
   preflight.
5. Fold the WAL back so the backup is one file, then compute its SHA-256 and
   fsync it.
6. Write the manifest last and fsync it, then fsync the directory.
7. Publish by atomic rename, never over an existing destination.

**Verify.**
* The directory must contain exactly `engine.db` and `manifest.json`.
* An unpublished `*.vb-part` is never accepted.
* Size and SHA-256 of the scratch copy must match the manifest.
* The engine repeats all deep checks on that exact copy. It switches the
  scratch file to WAL and compares the resulting evidence with the manifest.

**Restore.**
1. Refuse if a database (or its `-wal`/`-shm`) already exists at the target.
2. Re-verify the backup and retain the manifest for that generation.
3. Check space on the target volume.
4. Copy to a hidden part file, fsync it and check its size and hash against
   the same verified manifest. An intervening backup rotation cannot change
   which generation is eligible for publication.
5. Publish with `os.link` (POSIX, exclusive) or `os.rename` (Windows refuses
   an existing target).

**Evidence** (real engine database: a Run played to the saved terminal week
of a season through two real transitions and Saves):

| Scenario | Result |
| --- | --- |
| Backup while another connection commits continuously | One consistent boundary; verification passes; every Saved Revision is counted |
| Restore into a clean location, then Season Transition + Save | Byte-for-byte equal to the uninterrupted control (`_comparable` view + Saved history); integrity ok |
| Kill at `after_snapshot` / `before_manifest` / `before_publish` (real process `os._exit`) | No backup under the final name; exactly one hidden part, refused by verify and removable with `discard_incomplete`; source dump unchanged; the retry succeeds |
| Kill during restore before publication | No database at the target, so the engine can never start on a partial file |
| Volume too small (real tmpfs) | Refused before writing anything |
| Disk fills during backup / restore (real tmpfs, another writer takes the space) | Real `SQLITE_FULL` / `ENOSPC` → `insufficient_space`; nothing published; no part left |
| Kernel refuses the write (`RLIMIT_FSIZE` in a child process) | `write_failed`; nothing published |
| Flipped byte / truncated file | `checksum_mismatch` / `database_incomplete` |
| Saved payload altered **and** manifest re-signed | Refused by the engine's Saved validation |
| B-tree page overwritten **and** manifest re-signed | Refused by `integrity_check` |
| Missing manifest, extra `-wal` file, head mismatch, unknown format | Refused with a specific code; nothing restored |
| Windows runner (portable tests) | Backup of an open WAL database, restore into a non-ASCII path, refusal to overwrite, every produced file deletable immediately afterwards (no lingering handles), a destination that appears mid-backup is never replaced |

**Cost** (29 MB engine database, one Branch, 14 revisions): create 5.1 s,
verify 3.2 s, restore including re-verification 2.6 s, peak RSS 288 MB.
The Saved lineage validation dominates (§5).

## 4. Restart and multi-platform behaviour

* **Restart.** A restored database is opened by a fresh engine and continues
  exactly like the control (§3). V1 and V2 already cover restart after kills
  around COMMIT, two engine instances on one file, Full Simulation recovery
  and memory limits.
* **File locks.** The desktop `DataLock` uses `msvcrt` on Windows and `flock`
  elsewhere, and existing tests run on Windows. A backup holds the lock until
  final verification; a kill releases it, and the next backup succeeds (Linux
  test). The experimental backup closes every SQLite handle before rename or
  delete; the Windows runner test proves this by deleting every file
  immediately afterwards.
* **Never replacing.** Restore publishes with `os.link` on POSIX (fails if
  the target exists) and `os.rename` on Windows (also fails). A directory
  rename on POSIX *would* replace an empty directory, so the backup checks
  just before renaming. The race window is documented.
* **Not run here.** macOS, and Windows real-volume faults: tmpfs and
  `RLIMIT_FSIZE` exist only on Linux. On Windows the space handling is
  covered by the portable synthetic `ENOSPC` test.

## 5. Long-run operational diagnostics

Measured cost of each candidate probe, each in a fresh process, on a 29 MB
engine database:

| Probe | Time | Extra peak RSS | WAL effect |
| --- | --- | --- | --- |
| file/WAL sizes, `page_count`, `freelist_count` | 1 ms | <1 MB | none |
| V2 operational preflight | 49 ms | ~4 MB | one short read snapshot |
| `PRAGMA quick_check` | 9 ms | ~3 MB | one read snapshot |
| `PRAGMA integrity_check` | 9 ms | ~3 MB | one read snapshot (V2: 30 s budget online) |
| full Saved lineage validation, 1 Branch | 3.0 s | **+183 MB** | one 3 s read snapshot |
| Saved head only | 3.0 s | +134 MB | the same |

The Saved validation cost is dominated by materializing the *largest*
revision. The 13 older revisions added almost nothing. Its RAM therefore
grows with the size of one season's state, not with the number of seasons.

**Design (experimental `tools/resilience/long_run_probe.py`, wired nowhere).**
At each season boundary, run only the cheap probes, with `quick_check` under
a 5 s budget. Compare the result with the previous boundary's record:

* `projected_space_shortfall`: growth per season × remaining seasons, plus
  room for one backup and its verification copy (2 × the database), exceeds
  the free space;
* `wal_growing_between_boundaries`: checkpoints are being starved by a long
  read snapshot;
* `free_pages_not_reused`: an offline VACUUM would return space.

The probe is advisory and read-only. Three tests show that it leaves the
database unchanged, stays within its budget, and catches each trend.
Full Saved validation belongs to the verified backup, run off the simulation
path, ideally in a child process under a memory budget (V2 `MemoryBudget`).

## 6. Proposals (owner decision; not implemented as product behaviour)

1. **Adopt the verified backup** as `--verified-backup` / `--restore-backup`
   in the desktop launcher. Optionally offer it after a Season Transition
   (prompted, never automatic). Run the Saved validation in a child process
   with a memory budget.
2. **Incremental Saved verification for 50+ seasons.** Record each
   revision's raw-byte SHA-256 in the manifest. A later backup then only
   validates revisions whose bytes are new. Old revisions are checked by
   byte equality, streamed with bounded RAM.
3. **Route the legacy JSON registries** (§2 P2-2 "Remaining") through
   `atomic_json_file.replace_json_file`. They gain fsync and correct commit
   classification together.
4. **Remove leftovers of a killed backup** (hidden `.part` and the
   temporary snapshot). Do it only when the user next runs a backup, and only
   for names that match the tool's own pattern.

## 7. Remaining limitations

* Power loss is not emulated. The fsync order is pinned by tests instead.
* A killed desktop backup leaves a hidden `.part` ZIP in the backup folder
  and its private temporary snapshot (a full database copy) in the temp
  folder. Both are measured by a test; neither is ever published or read as
  a backup.
* The publish-point coverage listed in P2-2 "Remaining" is not done yet.
* The experimental verified backup validates the Saved data with the code
  version that runs it. A backup from another build is out of scope; the
  desktop data is also bound to its build.
* Real space faults are Linux-only (tmpfs needs root; elsewhere those tests
  are **skipped, not passed**). CI runners without root skip them too.

## 8. Portable fault-injection kit (`tests/support/fault_kit.py`)

The kit offers one import surface for every bounded, host-safe fault used in
V1–V3. It does not depend on Generation I internals, so a Generation II
writer can adopt it as an acceptance gate unchanged:

| Fault | How | Helper |
| --- | --- | --- |
| `SQLITE_FULL` | `max_page_count` at the current size | `StorageFaultInjector` |
| `SQLITE_BUSY` | a real second writer | `StorageFaultInjector` |
| `ENOSPC` | small RAM-bounded tmpfs | `small_volume`, `fill_leaving` |
| `EFBIG` / refused write | `RLIMIT_FSIZE` in a child | `child_python(fsize=)` |
| Process kill at a phase | `os._exit` in a child via a hook | `child_python`, `kill_at` |
| Kill around COMMIT | separate server process | `tests.support.crash_server` |
| Memory budget | soft `RLIMIT_AS` via `prlimit` | `MemoryBudget` |
| Damaged file | flip / truncate | `flip_byte`, `truncate_half` |

Pair each fault with three checks: `logical_dump` and `integrity` on the
database, and an uninterrupted control run.

**Recommendations for Generation II** (Gen II itself unchanged):
* Every writer should pass the kit's kills (before and after COMMIT), a real
  space fault and a memory budget.
* Decide "committed?" from the storage engine's own counters, never from
  statement text (P2-2).
* Give every non-SQLite artefact a single publish point that records the
  commit.
* Make backups verifiable at the domain level (Saved lineage), not only at
  the file level.

## 9. Handoff for Work

**Review order.**
1. #2040 (V1) is merged.
2. #2041 (V2) now targets `buuk`. Its integration commits are `1eadd530`
   (merge of `buuk`) and `668942da`, which applies the owner rule and the
   P2-3 lease fix.
3. #2042 (this PR) follows #2041.

In the stack, review the product-code changes first:

| File | Change |
| --- | --- |
| `src/beta_engine/infrastructure/db/full_simulation_invocation_lease.py` | bounded renewal-thread start (P2-3; commit `668942da` on V2) |
| `src/beta_engine/api/storage_fault_handlers.py` | "committed" upgrade only for a rollback promise (owner rule; `668942da`) |
| `src/beta_engine/infrastructure/db/commit_tracking.py` | `total_changes`, `exclude_from_request_tracking`, `note_committed_write` |
| `run_branch_archive.py` | one exclusion call |
| `atomic_json_file.py` | `note_published` |
| `world_package_storage.py`, `world_package_service.py` | publish points |
| `tools/desktop/launcher.py` | fsync and space messages |

Everything under `tools/resilience/` is experimental.

**Shared files with other open work.** In earlier phases this initiative
touched `repositories.py` and `engine.py`, which #1950, #2038 and #2021 also
change. V3 changes neither. `launcher.py` is shared with the Windows preview
work; the V3 change there is additive.

**Correctness checks for the reviewer.**
* Can `total_changes` ever count a read-only request as a write? Only if it
  writes a TEMP table; no current path does (grep found none).
* Can `_start_renewal` leave a live renewal thread after a failed start?
  No: `stop` is set before returning failure, and the thread checks `stop`
  before every renewal.
* Does the rename-based publish ever happen before validation completes?
  Each `note_published` call sits after the final rename and before any
  cleanup.

**Next dependency.** Owner decisions on §6.1 (adopt the verified backup) and
§6.3 (legacy JSON registries), and the Save replay receipt proposed in V2.
