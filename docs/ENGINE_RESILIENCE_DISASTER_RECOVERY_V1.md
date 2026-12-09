# Engine Resilience & Disaster Recovery V1 — 9 December 2026 (unmerged candidate)

Separate initiative requested by Radim: raise the engine's resistance to
critical operational failures before long simulations of tens of seasons and
thousands of players. This document is evidence and handoff for one Draft PR.
It changes no sporting rule, Master decision, Saved schema/fingerprint, CI gate
or production configuration, and it does not touch Generation II (#1991,
#1992, #2031), ATP research or the open performance PRs.

Base: `buuk 8dd81820b7466ede2b3c4d02c009221f3312a7a5`. Branch:
`claude/serene-johnson-xcgt4s`.

## 1. Method

* Read AGENTS.md, CLAUDE.md, the review handoff, the persistence layer
  (`infrastructure/db/engine.py`, Saved v2 store/hooks, Full Simulation lease and
  task worker, Run/Branch archive, legacy repositories), the desktop launcher
  (data lock, offline backup) and the existing failure tests, plus the open PRs
  that touch the same files (#1950 `engine.py`, #2038/#2021 `repositories.py`).
* Exercised every scenario on disposable SQLite copies through the real
  production HTTP/SQLite stack (`ApiServer`/uvicorn) or real separate server
  processes. Faults are SQLite's own:
  * **disk exhaustion** — `PRAGMA max_page_count` lowered to the current size
    for every statement, so growth fails with the genuine `SQLITE_FULL` exactly
    where a full volume would stop it (no real disk is ever filled);
  * **writer lock expiry** — a real second connection holds `BEGIN IMMEDIATE`
    while the engine's per-connection `busy_timeout` is shortened → genuine
    `SQLITE_BUSY`;
  * **process termination** — a real server process ends with `os._exit` (no
    cleanup, equivalent to SIGKILL/OOM kill) at the first write, immediately
    before COMMIT or immediately after COMMIT; a new server reopens the file;
  * **physical damage** — a b-tree page overwritten on disk; a non-database file.
* Only three injections are synthetic and labelled so: a DBAPI-level
  `SQLITE_IOERR`/`MemoryError` during a Saved v2 node fetch, a DBAPI-level
  `SQLITE_FULL` in the disposable archive-validation database (the tiny
  archive fits in already allocated pages), and `ENOSPC` from a staged JSON
  write.
* Every failed attempt is followed by the identical command and compared with
  an uninterrupted control run on a copy of the same database with the same
  deterministic engine IDs.

## 2. Coverage before and after

| Scenario | Before this PR (evidence) | Added here |
| --- | --- | --- |
| SQLITE_FULL during Execute / Save / Restore | Not tested. SQLite rolled back correctly, but the client got a plain-text `500 Internal Server Error` | Real fault per operation: 507 `storage_full`, logical DB unchanged, `integrity_check` ok, exact retry equals control |
| SQLITE_BUSY / writer lock | Archive restore mapped "locked" text to `target_busy`; elsewhere anonymous 500 | 503 `storage_busy` + `Retry-After`, unchanged DB, retry plays exactly once, repeat replays the receipt |
| Disk full inside a Full Simulation task | Python-level `ValueError` rollback and "process loss after commit" tests (`test_native_full_simulation_tasks.py`) | Real SQLITE_FULL in the worker's child write: task `failed` with `storage_full (SQLITE_FULL)`, explicit recovery equals control |
| Process kill during transactions | Full Simulation SIGKILL browser acceptance (`docs/FULL_SIMULATION_SERVER_TASK_V81.md`); lease crash reclaim | Execute and Save killed at 3 phases each: all-or-nothing, intact file, one effect after retry |
| Concurrent engine instances | Cross-factory lease tests; desktop `DataLock` | Two real server processes on one file: same Execute → once; same Save → exactly one revision |
| Saved v2 integrity | Tamper/foreign/downgrade fail closed (`test_saved_v2_http.py`) | I/O and memory faults during a v2 read are no longer reported as integrity failures; tamper still 409 |
| Archive import | Size pre-checks; target busy/full mapping | Validation-DB exhaustion no longer declares a valid archive invalid |
| Restart / recovery | Many restart/replay tests | Offline read-only storage check after a crash, then restart |
| Corrupted / unreadable DB | Desktop backup `quick_check` of its snapshot only | Read-only `/admin/storage/health` and `python -m beta_engine.storage_check` |
| Durability of acknowledged commits | Inherited compile-time `synchronous` | Pinned `synchronous=FULL` in WAL |
| Legacy JSON configuration writes | Pre-allocated staging + rollback (`test_codeql_security_boundaries.py`) | fsync of staged file and directory; ENOSPC keeps original |
| Legacy next-season bootstrap | Idempotency and pedigree tests | Storage read fault fails closed; interrupted bootstrap completes exactly |

## 3. Findings by severity

No **P0** was found: in every exercised path SQLite's atomic rollback kept the
last committed and Saved state intact, no committed sport was duplicated or
lost, and all databases passed `integrity_check` after each fault and kill.

### P1-1 — Legacy next-season bootstrap silently erased player origin history (fixed)

* **Problem.** `list_generated_player_provenance` and
  `list_generated_player_provenance_history` caught *every*
  `OperationalError` and returned `[]` (meant for older databases without the
  table, which `bootstrap_schema` now always creates). The legacy writer
  `bootstrap_next_season_run` reads the parent's provenance through it. A disk
  I/O error, lock timeout or memory failure on that read therefore became
  "no provenance", and the bootstrap succeeded.
* **Reproduction (original code).** One injected `disk I/O error` on the
  parent provenance read: `bootstrap_next_season_run` returned normally and
  **74 of 74** carried players were permanently recorded with
  `origin_source_type = None` and `origin_season = None`.
* **Fix.** Only a genuinely missing table/column still reads as empty
  (`storage_faults.is_missing_schema_object`); every other error propagates and
  the writer fails closed.
* **Tests.** `test_provenance_reads_raise_storage_faults_instead_of_returning_no_provenance`
  and `test_interrupted_legacy_next_season_bootstrap_fails_closed_and_the_same_command_completes_it_exactly`
  (both fail on the original code: "DID NOT RAISE").

### P2-1 — Interrupted legacy bootstrap blocked its child Run forever (fixed)

* **Problem.** The bootstrap commits the child Run row first and its talent
  plan, allocations, provenance, players and finally season state in separate
  transactions. A crash or full disk in between left the child without season
  state; every retry then failed with "exists but has no season state".
* **Fix.** If the existing child has exactly the expected bootstrap metadata
  and the same world-generation fingerprint, the same command completes the
  remaining deterministic replace/upsert steps. Different world inputs still
  fail closed with an explicit message.
* **Tests.** The legacy test above interrupts once at the provenance read
  (I/O error) and once with a real `SQLITE_FULL` after provenance was
  committed; both retries give child provenance, players, plan and season
  state identical to the uninterrupted control, and a further call is
  `already_bootstrapped`.

### P2-2 — Storage faults reached the Admin as anonymous plain-text 500 (fixed)

* **Problem.** `SQLITE_FULL`, `SQLITE_BUSY`, I/O errors and memory exhaustion
  produced `500 Internal Server Error` as `text/plain`; routers that convert
  unexpected errors produced generic `internal_*` 500s. The Admin could not tell
  a full disk from a bug, nor whether to retry.
* **Fix.** `infrastructure/db/storage_faults.py` classifies by SQLite primary
  result code (message fallback), errno and `MemoryError`;
  `api/storage_fault_handlers.py` returns one JSON `detail` with `code`,
  English `message`, Czech `message_cs`, `source`, `retryable` and
  `failed_operation`. Statuses: `storage_full` 507, `storage_busy` 503 +
  `Retry-After: 5`, `storage_io_error` 503, `memory_exhausted` 503,
  `storage_corrupt` 500. Every other error keeps its previous response.
  `failed_operation` is `not_committed_rolled_back` only where SQLite
  guarantees it (FULL, BUSY, NOMEM); after I/O errors or detected corruption it
  is `unknown_verify_after_restart`.
* **Reproduction.** Original code: Execute/Save/Restore with SQLITE_FULL and
  Execute with SQLITE_BUSY return `b'Internal Server Error'` with status 500.

### P2-3 — Transient Saved v2 read failures were reported as integrity corruption (fixed)

* **Problem.** The verified v2 reader wrapped any exception in
  `SavedV2IntegrityError("v2 Saved read failed: …")`, answered as `409`. A disk
  I/O error or `MemoryError` while materialising a large Saved payload looked
  like proof that authenticated history had changed — an invitation to restore
  backups or distrust valid history.
* **Fix.** `saved_v2_store.read_failure` keeps real authentication failures as
  `SavedV2IntegrityError`, but a classified environment fault becomes
  `StorageUnavailableError` (deliberately not a `ValueError`, which routers turn
  into 409). Used by the SQL read function and the native fork refresh.
* **Reproduction.** Original code: `409 {'detail': 'v2 Saved read failed: disk I/O error'}`.
  Now 503 `storage_io_error` / `memory_exhausted`; the next read returns the
  identical payload; physical tampering is still 409.

### P2-4 — A valid archive was declared invalid when temporary space ran out (fixed)

* **Problem.** `validate_in_isolated_database` catches `StatementError`, of which
  `OperationalError` is a subclass, and reported `invalid_archive_persistence`
  ("Archive cannot satisfy the supported SQLite schema: database or disk is
  full"). An operator could discard a good backup.
* **Fix.** `SQLITE_FULL` → `insufficient_temporary_space` (the existing archive
  code); other classified faults → 503 storage diagnostic. Genuine schema
  violations are unchanged.
* **Reproduction.** Original code: `invalid_archive_persistence`. Now
  `insufficient_temporary_space`, target DB unchanged, and the same archive
  previews `can_restore = true` once space is available.

### P3 items (fixed)

* **P3-1 Full Simulation task diagnostics.** A storage fault in the worker was
  stored as `"OperationalError: worker failed; inspect server logs…"`. It is now
  `"storage_full (SQLITE_FULL): … Earlier committed steps remain authoritative;
  resolve the cause, then use explicit recovery."`
* **P3-2 Durability pinned.** Acknowledged commits must survive power loss, not
  only a process kill; WAL needs `synchronous=FULL`. The engine inherited the
  compiled default (FULL on CPython/Ubuntu builds, but a build option).
  `sqlite_durability.py` pins FULL in its own connect listener (kept out of the
  `engine.py` lines changed by #1950). No change on current builds.
* **P3-3 Configuration file durability.** `atomic_json_file` now fsyncs the
  staged file before any replacement and the directory after it (POSIX), so a
  power loss cannot expose an empty or partial `countries.json`/overrides file.
* **P3-4 Storage diagnostics.** Read-only `GET /admin/storage/health
  ?integrity=none|quick|full` and offline `python -m beta_engine.storage_check
  DB [--integrity …]` (exit 0 ok / 1 warning / 2 critical / 3 invalid
  invocation): DB and WAL size, free space, page/freelist counts, journal mode,
  SQLite `quick_check`/`integrity_check`, and CS/EN reasons. Free-space
  thresholds (critical below max(512 MiB, ½ × (DB + WAL)), warning below
  max(2 GiB, 2 × (DB + WAL))) are **provisional operational defaults**, not
  product rules. It opens `mode=ro`; only the volatile `-shm` read marks that
  every WAL reader maintains are touched.

## 4. Verified behaviour that needed no change

* **Atomicity under real faults.** Execute, Save and Restore under SQLITE_FULL,
  and Execute under SQLITE_BUSY, left every table byte-identical.
* **Kill at three phases.** First write and before COMMIT: database
  byte-identical to the pre-request dump; the retry succeeds and equals control.
  After COMMIT: the commit is durable. An exact Execute retry returns `201` with
  the identical receipt (no second match); a Save retry returns `409 expected
  draft version 14, found 15` and creates no second revision.
* **Two instances.** The same Execute sent to two server processes at once
  takes effect once; the same Save produces `[201, 409]` and one revision.
* **Full Simulation worker.** A real SQLITE_FULL in its first sporting child
  rolls that child back, records `failed`, and explicit recovery after space is
  freed produces state, Tour and checkpoint fingerprints identical to the
  uninterrupted control. If even the failure record cannot be written, the
  task stays `active` until its lease expires (≤ 180 s), after which the
  existing explicit crash recovery applies — fail-closed by design.
* **Saved v2 caches.** `KNOWN`/`TEXT_DIGESTS` are hints re-authenticated against
  the current snapshot; a rolled-back insert drops its hints. No poisoned read
  was observed after any fault.
* **Desktop backup.** Uses SQLite's online backup, `quick_check`, a `.part`
  file removed in `finally`, verification and atomic publication.

## 5. Remaining limitations (not fixed here)

* **Power loss** is not emulated (no custom VFS); durability relies on
  `synchronous=FULL` and fsync semantics of the platform.
* **Memory pressure** is exercised by `MemoryError` injection and
  classification, not by a real `RLIMIT_AS`/OOM run. An OOM kill is the
  process-kill case above.
* **Save replay receipt.** A Save retried after a post-COMMIT crash gets a 409
  draft-version conflict rather than its original receipt. Safe, but the
  operator must refresh to see that the Save succeeded.
* **Writer hold vs. busy timeout.** #1950 measured a W16 Save holding the writer
  lock for 70–98 s while the busy timeout is 30 s; a concurrent writer now gets a
  retryable `storage_busy` instead of an anonymous 500, but the mismatch remains.
* **No free-space preflight block.** SQLite already fails atomically; a red
  per-operation block would be a product behaviour change. The health report
  warns instead.
* **WAL size limit deliberately not set.** `journal_size_limit` would truncate a
  large WAL after checkpoints, but the next large command would then have to
  re-allocate the same space mid-transaction, increasing exposure to `ENOSPC`.
* **Admin UI** still shows `detail.message` (English); `message_cs` is ready
  for the frontend but not wired (frontend outside this task).
* Slot match worker pools (#1909/#1944) are not in buuk and were not tested.
* Windows: the kill and multi-instance tests are portable (`os._exit`, HTTP),
  but were executed only on Linux here.

## 6. Recommendations for Generation II (not implemented; Gen II unchanged)

1. **Reuse the fault taxonomy at the storage boundary.** Classify environment
   failures with `storage_faults.classify_storage_error` and never convert them
   into ledger/Saved authentication failures (P2-3) or input-validation
   failures (P2-4).
2. **One command, one transaction — or a resumable, deterministic tail.** Write
   the idempotency marker last, or make every step after it a deterministic
   replace keyed by the command (P2-1). Never swallow storage errors in readers
   that writers use (P1-1).
3. **Exact replay receipts for Save** and every other state-changing command, so
   a retry after a post-COMMIT crash returns the original result.
4. **Bound write amplification.** #1950 measured ~400 MB of WAL for one global
   slot because 200+ MB live rows are rewritten per command. Append-only ledger
   segments make free-space needs predictable and allow an honest per-operation
   free-space estimate before committing.
5. **Bound writer-lock hold time** below the busy timeout (prepare outside the
   lock, short commit) or route all writes through one queue.
6. **Avoid materialising huge texts** in memory for verification (stream and
   hash in chunks); a 50-season Run multiplies peak memory, and the OOM killer
   does not raise `MemoryError`.
7. **Adopt this PR's harnesses as Gen II acceptance gates**:
   `tests/support/storage_faults.py` (real SQLITE_FULL/BUSY) and
   `tests/support/crash_server.py` (kill at first write / before / after
   COMMIT) for every new writer, plus `integrity_check` afterwards.
8. **Long-run operations.** Between seasons of a 50-season run, schedule an
   offline `storage_check --integrity full` and a verified backup; keep one
   engine process per data directory (the uvicorn development path has no data
   lock; the desktop launcher has one).

## 7. Operator guide (CS)

* `storage_full` (507): uvolněte místo na disku s databází, příkaz zopakujte.
  Poslední uložený stav je zachován; neúspěšná operace nebyla potvrzena.
* `storage_busy` (503, `Retry-After`): jiný zapisovač drží databázi (např.
  dlouhý Save). Počkejte a zopakujte stejný příkaz; nevznikne duplicitní výsledek.
* `storage_io_error` / `storage_corrupt`: nezapisujte dál, ukončete engine,
  spusťte `python -m beta_engine.storage_check <cesta k DB>` a při chybě
  integrity obnovte ověřenou zálohu.
* `memory_exhausted`: ukončete jinou zátěž nebo engine restartujte, příkaz
  zopakujte.
* Full Simulation úloha ve stavu `failed` s kódem úložiště: po odstranění
  příčiny použijte explicitní **recover**; dříve potvrzené kroky zůstávají platné.

## 8. Test evidence

Python 3.12 with the locked CI dependencies, SQLite 3.45.1, Linux x86-64.

| Module | Tests | Kind |
| --- | --- | --- |
| `tests/infrastructure/test_storage_faults.py` | 8 | real SQLite errors; legacy writer on real SQLite; JSON writer; storage health/CLI |
| `tests/api/test_storage_fault_resilience_http.py` | 6 | real HTTP/SQLite; Full Simulation server worker |
| `tests/api/test_crash_phase_recovery_http.py` | 7 | real separate server processes, kill + restart, two instances |

The PR description lists the exact commands, durations and the regression
modules run against the final head.
