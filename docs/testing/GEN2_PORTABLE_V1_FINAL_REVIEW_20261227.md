# Portable Careers v1 · final review · Draft / HOLD

The Portable work starts at `167daadf9` and follows Master v90 §24 and §31.41. GitHub `buuk` was `c0adda32e6f395b9d2a374657316fba438ca16db`. Draft #2465 started this review at `6392255dce98df0253a33aac64770eef6419a1e2`. Draft #2472 was pinned to `64c328ab2a0194f79dc4ca8b2690eb920234f2bc` for the separate local composition.

## Safety and compatibility

- The ZIP reader now bounds the directory read before Python allocates its index. The writer enforces the same directory budget in addition to the v1 total-file and member limits. The archive digest, strict metadata, reachable immutable Saved revisions, blob integrity, semantic branch opens and checkpoint audits remain verified.
- Standalone publication uses create-only rename on Windows and a same-volume hard link on POSIX. An unavailable primitive fails with a structured error. Staging and directory support are checked before publication. If the directory fails to sync after successful publication, the response identifies the durability uncertainty and leaves the completed file available for inspection. POSIX rename can replace an existing file, so an unavailable hard link cannot fall back to that operation. [Python 3.12 file publication primitives](https://docs.python.org/3.12/library/os.html#os.rename) · [Linux hard-link behavior](https://man7.org/linux/man-pages/man2/link.2.html)
- Standalone import rechecks names for SQLite sidecars immediately before publication. Managed replacement lets SQLite checkpoint a closed target before inspecting it. An active SQLite owner, or a sidecar that appears during commit, blocks the swap. Backup restoration also requires a closed target and preserves its sidecars. [SQLite journal mode](https://www.sqlite.org/pragma.html#pragma_journal_mode)
- A second confirmation for the same Run ID is checked again inside the storage lock. The catalogue also checks the expected identity inside the publication transaction. Recovery verifies the command's reservation before recording a recovered receipt. A temporarily unreadable target leaves its transaction pending for a later retry.
- The CodeScene work targets current risks in the previously flagged CLI export routing, standalone publication, ZIP container, managed import and transaction journal. CLI Preview and confirmation now share the same mode and branch dispatch. The original CodeScene gate reported 28 new files below 10.00. The existing remote threshold and CI configuration remain the authority for the next exact-head check.

This review covers the v1 supported archive scopes, repository-generated histories, concurrent managed operations and process-level crash recovery. Windows directory durability across power loss and replacement against an uncooperative process that directly mutates a managed directory require separate evidence.

## Local integration with #2472

The local integration branch `codex/gen2-portable-2472-validation` at `849999783` composes the pinned #2472 with Portable code `a43aab39a`. The two independent origin validators and both sets of current-state evidence were retained when composing the trees. The integration branch is local.

Four focused tests passed on Windows. The W52 and W61 RNG v3 cases independently exported and validated Full and Custom archives, imported independent copies with a distinct local Run ID, and retained the original sporting Run and Branch owners. Custom retained the authenticated parent dependency and omitted the unselected sibling. Both modes opened at the saved Restore, continued against the disposable control, and matched the control's Saved root and sporting results after independent Python Replay from the root. The other cases transferred and replayed the frozen checkpoint.v1 and logical-week.v2 histories. Three unrequested cases from the borrowed overnight harness were deselected.

## Final candidate checks

Portable code commit `a43aab39a9bff819d8fdd5986c72c1f1bb6238ab` passed 66 backend tests in two batches on Windows with Python 3.12.10. One POSIX-only file-size fault test was skipped. The 25-test focused batch included the real nine-step Admin/Viewer loopback, concurrent jobs and process-crash scenarios, an active SQLite reader, a race creating a SQLite sidecar, and injected unsupported publication. The 41-test regression batch covered Full, Custom and supported Compact transfers, saved-history authentication and Viewer reads. Default Ruff and `git diff --check` passed. The local McCabe diagnostic still flags four functions in the Portable and archive-route modules. This is separate evidence from CodeScene.

## Existing reference careers

The FAX probes used verified copies of the reference databases from the [#2472 morning report](https://github.com/Jasmetk0/squash-tour-beta/blob/64c328ab2a0194f79dc4ca8b2690eb920234f2bc/docs/testing/GEN2_MORNING_VALIDATION_20261227.md) in the separate local composition. Each standalone Preview, export and validation phase ran in a fresh Windows process. Peak RSS is the process working-set peak. I/O is Windows process read/write volume, including cached I/O. Disk is the sampled logical file size under the phase's private output directory. Source and archive hashes were checked outside the timed interval. The RAM guard sampled every 250 ms and stopped the isolated process at 2,850 MiB working set or below 1,150 MiB available system RAM. The inputs were existing Runs.

| Existing FAX career | Phase | Wall s | CPU s | Peak RSS MiB | Read / write MiB | Sampled disk MiB |
|---|---|---:|---:|---:|---:|---:|
| S1 W18 | Full preview | 10.87 | 10.88 | 84.96 | 320.62 / 0.00 | 0.00 |
| S1 W18 | Full export | 10.98 | 10.86 | 85.61 | 320.62 / 313.96 | 313.96 |
| S1 W13 | Full preview | 8.35 | 8.34 | 83.34 | 247.89 / 0.00 | 0.00 |
| S1 W13 | Full export | 8.73 | 8.58 | 83.35 | 247.89 / 243.33 | 243.33 |

The W18 archive is 329,213,872 bytes with 259 revisions. Preview and export agreed on the archive SHA-256 `6519cfc8d6c716831e125124f0e797f8a95513d7891afd301e9bcd31591878be`, the `rev-000258` root and `sport-rng.v3`. The source copy retained SHA-256 `ca7abefedf6f7af03da9414939fc55d80f84cdd6bdab162fdeb95ee8ff86e364`. This reference contains 1,040 players, 1,857 played matches and 98,911 rallies.

W13 contains 1,314 played matches and produced 255,147,567 bytes with 197 revisions. Preview and export agreed on archive SHA-256 `8b6e093f0794bd4eb3cb7054dec2015a12dbc00a93548d0613d961e4555de6d0`, the saved head and `sport-rng.v3`. The source copy retained SHA-256 `99accb57eb3a659610d2e15505ff9d3ef6c88a89ef32125f7127c9b2f9d14ee2`.

The guard stopped validation on both copies. For W13 the terminating sample was 2,951.9 MiB RSS, with 2,325.3 MiB still available to the system. Neither W13 nor W18 reached the import phase. The measured wall, CPU, RSS and I/O results therefore cover export. The earlier paired verification results and decision to exclude the overnight lifetime experiment remain in the [first hardening report](GEN2_PORTABLE_V1_HARDENING_20261227.md).

## Integration gates

Keep #2465 on Draft / HOLD. Review the exact-head CodeScene and CI results. Before integrating for production use, measure a completed validation and import of representative logged data. The local composition provides v1 transfer and continuation evidence for #2472. Acceptance of that change and the combined release candidate remains with the coordinator and product owner.
