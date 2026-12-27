# Portable Careers v1 · security, maintainability and memory · Draft / HOLD

This local candidate is based on #2465 `9eafc4db30057f0984fad44b055e84eb2251a76f` and `buuk` `c0adda32e6f395b9d2a374657316fba438ca16db`. Master v90 §24 and §31.41 govern the v1 archive scopes. The prior remote review reported 29 new files below 10.00, three critical CodeScene findings and a SonarCloud Security Rating of C on new code. [CodeScene review](https://codescene.io/projects/88726/delta/results/9076301) · [SonarCloud finding](https://sonarcloud.io/project/issues?id=Jasmetk0_squash-tour-beta&issues=AaK3Ry5fweR_B_85y_0x&open=AaK3Ry5fweR_B_85y_0x&pullRequest=2465)

## Security boundaries

The archive parser now reads an already open binary stream. Admin uploads are written to a private, server-created temporary file and the exact handle is passed through validation, confirmation and idempotent retry. Requests and ZIP members supply bytes. The local adapter opens a regular file explicitly selected by the operator and preserves absolute paths, relative paths and paths with spaces. Archive members are read by ZIP index into fixed staging tables. The server chooses all managed filesystem destinations. Unsafe names and special entries are rejected before content parsing. [Python temporary file contract](https://docs.python.org/3.12/library/tempfile.html#tempfile.TemporaryFile)

In the original Admin path, a replacement acquired the exclusive lease and closed the active runtime based on an unverified manifest. Replacement now acquires the lease only after deep archive verification and a matching confirmation, or after matching the input and fingerprint against a previously durable pending transaction. The target's Saved heads are checked again before publication. Receipt retries release the same scoped resources as first attempts. Admin keeps polling when cancellation is uncertain and displays the actual terminal result.

The recovery path binds a journal slot to its exact catalogue reservation or its ready replacement Run before reading, copying or swapping a file. Recovery checks the backup's Run and constrains backup storage identifiers to the generated layout. It matches the planned receipt with the journal before publishing. General catalogue recovery excludes import-owned reservations under the same storage lock. If a target is temporarily unavailable, recovery preserves the pending operation. An inconsistent slot is left for review. Existing filesystem checks continue to protect linked files and SQLite sidecars. The code review and tests cover service-owned staging. A local process with the operator's own write authority can still interfere with external files. Windows power-loss durability remains a separate evidence gap.

## Three critical findings

Local McCabe measurements compare the exact original and edited methods. CodeScene has a separate ruleset and needs a new exact-head evaluation.

| Method | Before → after | Design change |
|---|---:|---|
| `recover_portable_storage` | 7 → 3 | Separates selection and application of pending transactions from startup-only cleanup and audit. Catalogue-authorized paths precede disk reads and recovery. |
| `ManagedRegistry.publish_reserved_import` | 9 → 4 | Separates reservation identity, ready retries, and placing the closed file inside the transaction. Verifies the actual published Run against the expected identity. |
| `_verify_representative_metadata` | 6 → 4 | Shares the Viewer Branch selection rule with Full and Custom export. Compact retains its own Saved branch rule. |

## Disposition of the 29 CodeScene files

Scores are from the prior remote review. The later local changes have no remote scores yet.

| File | Prior score | Review and disposition |
|---|---:|---|
| `ManagedPortableImport.tsx` | 6.78 | Edited the cancellation boundary and shared polling. A lost cancellation response now leaves the job live. Preview and actual receipt remain separate UI states. |
| `managed.py` | 7.43 | The preview result now binds verified manifest, conflicts, chosen name and known identities. Confirmation consumes that result and reaches replacement leases after proof. |
| `ManagedPortableArchives.test.tsx` | 7.45 | Added a transport-failure variant to the existing commit-boundary test. The larger route test covers one uninterrupted jsdom interaction sequence with mocked HTTP. |
| `snapshots.py` | 7.46 | Reuses the archive Viewer Branch projection. Custom fork closure still owns the historical managed/manual receipt cases. Further work needs separate fixtures for narrowing those dependencies. |
| `archive_reader.py` | 7.54 | Binds ZIP parsing to a handle. Separates lexical path safety, inventory coverage and member budgets. Keeps streamed member integrity verification. |
| `gen2_managed_archives.py` | 7.57 | Consolidates upload ownership across sync and job paths, removes unverified replace routing and shares job cleanup on dispatch failure. |
| `ManagedPortableExport.tsx` | 7.80 | Shares the branch selection between preview and confirmation and uses one result path for saving either download. |
| `gen2_managed_career_proxy.py` | 7.91 | A busy Admin POST now discards a bounded body outside the career lock before sending its existing 409 response. This addresses interrupted Windows loopback responses observed during the real recovery test. The stream and JSON projection contracts remain distinct. |
| `backups.py` | 7.95 | Resolves verified backup sources inside the generated layout. Retains the distinction between an immutable recovery source and the destination's SQLite sidecars. |
| `staging.py` | 7.95 | Separates packed blob staging from the high-RSS L5 verification phase. Large members stream to SQLite. Only one archive at a time enters semantic verification per process. |
| `standalone.py` | 7.95 | Shares input ownership, digest and size handling with managed import. Keeps the publication boundaries specific to export versus SQLite import. |
| `jobs.py` | 8.03 | Reviewed queued cancellation, commit transitions and finalizer ownership. Import now consumes those states in Admin. Scheduling, queue pruning and download-lease policy remain intact. |
| `tx_journal.py` | 8.05 | Splits startup orchestration from pending transactions. Journal data cannot choose a different catalogue slot or backup owner. |
| `test_gen2_portable_transactional_recovery.py` | 8.27 | Multi-thread flag and crash tests exercise ordering and restore the original state. Preserved these end-to-end assertions. |
| `blobs.py` | 8.29 | Reviewed alias/fork lineage and the memoized closed DAG walk. Profile shows low RSS growth for the graph pass on the measured fixture. Cross-branch semantic work is in L5. |
| `bench_gen2_portable_archive.py` | 8.34 | Kept fixture generation intact. Reused an existing archive to keep this measurement independent of fixture changes. |
| `test_gen2_portable_full_archive.py` | 8.36 | Same-Run conflict, backup and retry assertions depend on one persisted career. Retained the sequence and added narrower security cases elsewhere. |
| `identity.py` | 8.55 | Branch relations derive from directional Saved-root membership. Replacing the order-dependent resolution needs separate evidence for both divergent and ancestor cases. |
| `test_gen2_portable_independent_copy_and_resilience.py` | 8.61 | All three archive formats share the identity, fork and replay proof. Kept the whole-path check. |
| `test_gen2_portable_custom_and_compact.py` | 8.67 | Compact origin, omitted history and continued exact parity use a common physical fixture. Preserved that joint proof. |
| `test_gen2_managed_portable_archive_api.py` | 8.91 | Retained the source-destruction HTTP test. Updated upload ownership checks and added a negative replacement route regression. |
| `test_gen2_managed_custom_compact_api.py` | 9.00 | Kept the real Admin-to-Saved path and post-import fork proof. Narrower validation regressions complement it. |
| `gen2ManagedArchives.ts` | 9.10 | Shares the typed export selection and confirmation contracts and one polling loop. Preview, confirm and download still have distinct HTTP contracts. |
| `test_gen2_managed_portable_9step_e2e_api.py` | 9.20 | One real loopback flow checks the same careers through multiple mutations and restart. Kept as release evidence. |
| `test_gen2_portable_concurrency_and_faults.py` | 9.22 | Lease blocking, cancellation and public error boundaries are separate from implementation size. The full fault sequence remains in the suite. |
| `gen2_portable_support.py` | 9.22 | Cold reopen intentionally joins integrity, audit and continuation in the same fixture. Potential helper boundaries can be evaluated after the quality gate is rerun. |
| `manifest_review.py` | 9.54 | Separates saved-world metadata checks from archive Viewer Branch projection and shares the projection with export. |
| `container.py` | 9.69 | `write_zip_member` binds ZIP insertion, per-member digest and writer budget. The import redesign leaves this writer contract intact. |
| `coordinator.py` | 9.69 | Verified exclusive-read/shared/write conflicts with the later lease boundary. Explicit lease relationships retain the current behavior. |

## Phase profile on an existing archive

The Windows profile reuses a 9,995,198-byte archive with four branches, 109 revisions and 56 played matches with 2,725 rallies on the primary branch. The instruments measure wall and process CPU time, working set sampled every 5 ms, and process I/O, including cached I/O. Both legs verified the exact preview and archive SHA-256. These are phase observations, based on one fresh interpreter per variant. [Fixture and prior paired measurements](GEN2_PORTABLE_V1_HARDENING_20261227.md)

| Candidate phase | Wall s | CPU s | Working set start / peak MiB | Read / write MiB |
|---|---:|---:|---:|---:|
| Whole-archive SHA-256 | 0.021 | 0.016 | 135.1 / 135.1 | 9.53 / 0.00 |
| ZIP index and manifest | 0.013 | 0.031 | 135.9 / 139.4 | 0.20 / 0.00 |
| Staging, including blob insertion | 0.393 | 0.391 | 139.7 / 144.5 | 9.28 / 9.91 |
| Packed blob read, verify and insert, inside staging | 0.368 | 0.359 | 140.5 / 144.5 | 9.16 / 8.06 |
| Storage structure and blob reachability | 0.069 | 0.078 | 144.5 / 144.8 | 1.91 / 0.00 |
| First L5 semantic open | 0.589 | 0.609 | 143.8 / 193.8 | 1.34 / 0.00 |
| First complete checkpoint audit | 0.227 | 0.375 | 193.8 / 202.4 | 7.18 / 0.00 |
| Three other semantic opens | 0.518 | 0.531 | Up to 202.1 | 0.29 / 0.00 |
| Three other checkpoint audits | 0.136 | 0.187 | Up to 207.0 | 3.77 / 0.00 |
| Whole validation | 2.267 | 2.469 | 135.0 / 207.0 | 44.79 / 9.93 |

Codec verification accounted for 0.266 s wall across 1,281 blobs. The baseline took 2.284 s wall and had 210.38 MiB process peak RSS. The candidate had 210.13 MiB process peak RSS. The first semantic open added about 50 MiB to the working set, followed by another 9 MiB during the first checkpoint audit. These small-archive results characterize phase costs. Whole-validation time and peak RSS were similar in the two runs. The previous W13/W18 attempts reached the shared-machine RAM guard. Those larger validation runs remain open. [Reference export and guard evidence](GEN2_PORTABLE_V1_FINAL_REVIEW_20261227.md)

The large-member staging change was measured separately on one valid zlib member. It used 64 MiB decoded UTF-8 data and a 38,218,690-byte packed body. A/B/B/A compared binding one packed byte string to SQLite with writing verified ZIP chunks into an incremental SQLite blob. Each measurement used a new process and staging DB. All four passed the decoded digest, packed digest and SQLite integrity check.

| Staging | Wall s | CPU s | Peak RSS MiB | Read / write MiB | Sampled disk MiB |
|---|---:|---:|---:|---:|---:|
| Bind whole packed body | 0.680 | 0.688 | 165.31 | 36.45 / 36.49 | 36.49 |
| Incremental SQLite blob | 0.655 | 0.656 | 56.78 | 72.93 / 72.97 | 36.49 |

The candidate retains the incremental path for packed members from 4 MiB. This isolates an approximately 108 MiB working-set saving in the measured case, at the cost of SQLite rewriting newly allocated pages. The existing per-member and ZIP limits remain. A process-local admission slot serializes the semantic phase of concurrent archive validations and allows cancellation while waiting. Shared L5 changes and production-size completion remain separate work. The boundary and profiling results were communicated to the parallel Gen II performance workstream.

## Local verification and HOLD gates

- On Windows with Python 3.12.10, the final startup batch passed 44 tests and skipped the two POSIX-only cases for SQLite file-size errors and private-directory link checks. It exercised the archive path and backup ID negatives, stale and corrupted receipts, double startup, true process exit during publication, concurrent leases, and the nine-step loopback Admin/Viewer scenario. Two earlier attempts lost the busy Save response with Windows error 10053. The final rerun received the expected 409 after the body-drain fix. [Uvicorn response completion behavior](https://uvicorn.dev/server-behavior/#response-completion)
- The format and history batch passed 26 tests for Full, Custom, supported Compact, independent copy, Saved history authentication, sport identity and continuation. The earlier Portable concurrency and streaming batch passed 51 tests with one POSIX-only skip. These earlier batches preceded the final startup-only fixes. The later boundary rerun passed eight cases, including explicit local CLI input and invalid backup identifiers.
- Vitest passed 16 Admin component cases across two files using mocked HTTP. TypeScript, portable module name validation, the production Vite build, default Ruff and `git diff --check` passed. The browser test environment and Vite emitted navigation and chunking warnings, respectively.

Keep Draft / HOLD. The local evidence covers the repaired boundary and scoped correctness. SonarCloud and CodeScene still need exact-head evidence, and production-size archive validation and import still need a completed resource run. The old remote results belong to `9eafc4db3`.
