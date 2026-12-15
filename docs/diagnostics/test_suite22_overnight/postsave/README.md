# Season acceptance after Save

## Decision for Radim

This is a **correctness alternative to [#2193](https://github.com/Jasmetk0/squash-tour-beta/pull/2193)**. It includes that exact commit, `4acf9c70b3b65f9cc916b7a31c79a8665c822e95`, on `buuk@642e209574408af660c8c44713e6e6133812aad9`. Review one resulting history. The code under review ends at `9dbbd1c5575f557a26c66b7e4c4795103a0d6004`. [Source pins, Git trees, test methods and hashes](scope.json) and [the ordered collection check](collection.json) document the scope.

Keep the streaming node check and the binding between the Save receipt and the first HTTP inspection. Preserve the independent reads for the actual week, the next command and the season boundary. These reads have different failure modes. **Do not count the earlier 3.81% W6 saving as a gain on this candidate.** No runtime files, sport rules, workflow filters, timeout, dependency or release gate change. The owner can discard this branch without a data migration. The recorded fixtures are synthetic. No real careers, databases, complete responses or new external content are included.

## What the extra reads detect

[Independent HTTP probes](postsave-summary.json) started from one real Saved v2 W4 SQLite backup, 17 revisions, SHA-256 `ace3e3ebc96dc06ed5c8b5bd372b5cd95d03649d37e7c25297489742f7a12baa`. Each of the 21 runs used its own copy. The probes executed real W5, W6 and Season Transition calls up to the rejection or S2W1. A diagnostic interceptor changed one response after the real GET. The racing-writer case performed an additional legitimate Save. The probe checked the visited prefix outside the shorter helper. It did not perform a full two-season acceptance.

| W5 or boundary observation | Original base | #2193 | Independent reads at `451e0a21` |
| --- | --- | --- | --- |
| Clean control | Pass | Pass | Pass |
| Wrong HEAD on the first read | Missed | Receipt mismatch | Receipt mismatch |
| Second read loses the Saved flag | Detected | Read absent | View mismatch |
| Second read reports the wrong week | Detected by clock sequence | Read absent | View mismatch |
| Wrong HEAD just before another command | HTTP 409 | Read absent | View mismatch |
| Wrong HEAD on the boundary read | Missed | Detected | View mismatch |
| Another writer saves between reads | HTTP 409 | HTTP 409 | View mismatch |

The three absent reads never received a fault. Counting them as successful detections or as observed bad responses would both be wrong. [An independent stale command](stale-head.json) changed only the expected head to the immediately preceding revision. Preview and Execute each returned 409 with an unchanged logical SQLite dump and an unchanged inspection. A valid retry still matched.

## Which work remains

The following table is a **modeled call trace** from executing pinned helper code against deterministic diagnostic responses. It keeps the real sequence of helper calls and uses recorded archive data for W6 and W52. Calls through the first part of setup are outside the probe. W61 and W80 stop before the first archive GET. Counts in those rows are partial.

| Width | Base Inspect | #2193 Inspect | Candidate Inspect | Tour Saves traced in each |
| --- | ---: | ---: | ---: | ---: |
| W6 | 107 | 83 | 107 | 28 |
| W52 | 475 | 267 | 475 | 120 |
| W61 | 546 | 302 | 546 | 138 |
| W80 | 698 | 378 | 698 | 176 |

For each width the ordered write request digest was unchanged. The W6 and W52 model preserved the 20 archive GETs in order. Each positive read checks its response schema, Run, Branch and expected Saved HEAD before allowing a legitimate extension to change the head. Single-season results, both comparison directions and compact country deltas are reconciled, including players, country identities, titles, finals and awarded points. The fixture yields 440 and 880 points in each independent aggregation. A missing side remains distinct from an actual zero in the detailed comparison. The compact projection has a different public contract and uses zero for subtraction.

The archive checks its ranking boundary, labels, overview, comparison basis and source Tour fingerprint within each phase. A change in the signed Tour fingerprint across explicit extension remains possible. Both archive copies can agree on incorrect data, so the check also compares each with separately requested summaries. The open third season must fail for lack of a signed terminal transition. The single 409 endpoint currently returns a generic conflict code, so the test also pins the specific reason. Review a deliberate change to that error text with its replacement contract.

### Why a new revision ID alone is insufficient

Four observed extension receipts had the **same new ID**, including W6, two W52 databases and W61. The ID is derived from Run, command and Branch. All four predecessors, content hashes and review fingerprints differed. This is expected for these independently built inputs. The test binds the read-only review to the actual preceding inspection. It binds the receipt to the same review, branch, predecessor, original and proposed calendar and Save command. It verifies that no simulation began. The restarted instance must report the intended fixed calendar including W61 offset 37, both completed seasons, the new head and the corresponding signed Tour.

* [Independent review](independent-archive-c370.json) checked four actual SQLite receipts against reconstructed reviews. All 12 foreign reviews, 12 foreign receipts and 12 branch-only swaps failed. Reconstructed inputs are explicitly distinguished from captured HTTP responses.
* [Earlier arithmetic review](independent-archive-67c45c0f.json) and [54 recorded-response faults](archive-faults.json) cover both W6 and W52. Each healthy replay returned the same normalized value. The earlier checks at `2c31d740` rejected six of 54 corruptions per width. The final archive helper rejected all 54.
* [End-to-end helper replay](closure-replay.json) covers a different, partially overlapping set of 163 faults **per width**. The base, #2193 and `2c31d740` rejected 57 each. The independent audit reached 159 at `74df19e9`. It found four remaining witnesses. The last change catches a coordinated false season label or overview after extension and restart, a repeated response with the wrong schema and a different 409 reason. Both widths rejected all 163 while keeping the successful trace. The replay used the reviewer's harness with the valid 409 control body set to the actual service schema and reason. No production mutation entered this branch.

## Storage, Restore and restart

The regular archive scenario starts a fresh application and server thread against the same SQLite file. The Saved v2 scenario also uses spawned Python processes for the scenario, Restore and Save, and final inspection. A child traceback and a child that exits without a response are separate failures. A cold inspection must agree with the complete result sent from the Restore process.

* [Cycle observations](cycle-451e.json) and [streaming checks](stream-451e.json) explain the bounded ancestry walk. Missing or repeated IDs stop before choosing a Restore target. Reachable count must match the stored count.
* [Independent Restore review](independent-postsave-2c31d740.json) checked actual earlier responses and a separate synthetic prefix. The test records every column of every older revision and all content-node digests before Restore. It checks an unchanged prefix, two consecutive appends, their kinds, branch, both parent links, receipt target, prior HEAD, final receipt ID and a stable final history across the process restart. It streams every node body through SHA-256. The prefix check by itself cannot validate arbitrary new logical payloads. Product reads and existing v1/v2 logical history and corruption tests remain necessary.
* [Readback records](live-local.json) include eight isolated negative controls for each of four retained results. Attempts to update or delete insert-only nodes on a backup were rejected by SQLite itself. Separate malformed table projections exercised the test assertions. No production trigger was disabled. Neither source file changed.

## Local execution

These are completed, **different** real Saved v2 scenarios, each run once. None is a speed pair. They used Linux CPython 3.11.16, pytest 9.2.0, SQLite 3.53.1 and the hashed Fast CI lock. CPU contention varied substantially. Resource numbers are for the local process tree. The maximum RSS is a process peak. I/O counters and file hashes are in [the machine record](live-local.json). No runner time or billing is inferred from local wall time.

| Code | Width | Pytest s | Wall s | CPU s | Max RSS KiB | Revisions | Content nodes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `2c31d740` | W6 | 735.13 | 739.078 | 589.928 | 1,072,192 | 35 → 37 | 2,473 → 2,496 |
| #2193 `4acf9c70` | W52 | 3,362.07 | 3,366.566 | 2,769.941 | 1,781,404 | 127 → 129 | 4,720 → 4,748 |
| #2193 `4acf9c70` | W61 | 4,168.09 | 4,174.258 | 3,359.997 | 1,889,916 | 145 → 147 | 5,345 → 5,373 |
| #2195 `174781d2` | W52 | 5,562.20 | 5,569.035 | 3,249.027 | 1,878,012 | 127 → 129 | 4,700 → 4,728 |

The last run persisted pytest and operating-system metrics before its console closed. Its SQLite summaries were re-read afterwards. Earlier interrupted attempts received no credit. Supplementary archive reads on the W61 and second W52 backups hit the 120-second deadline under load. Those extractions are excluded from the two-width HTTP records. No timeout was raised.

### Reproduction

Use a clean checkout and the existing locked test environment. The first invocation below passed 41 tests on the code pin, including the separate workflow policy. Ten unrelated or long invocations were deselected by that local marker filter. The second passed both ordinary smoke controls on `74df19e9`, before the last archive-only edit. It emitted 200 SQLAlchemy deprecation warnings about the changed PoolEvents.reset listener signature. Keep the three-argument listener review with the runtime owner.

~~~sh
export PYTHONPATH=src:.:tests/api
python -m pytest -q -o addopts= -m pr_critical \
  tests/api/test_native_season_archive_wide.py tests/api/test_saved_v2_long_seasons.py \
  tests/application/test_ci_acceptance_phase_policy.py::test_long_season_clocks_are_separate_from_the_fast_w6_case
python -m pytest -vv -o addopts= \
  tests/api/test_saved_v2_long_seasons.py::test_saved_v2_phase_reports_child_exit_without_a_message \
  tests/api/test_saved_v2_long_seasons.py::test_saved_v2_restore_recaptures_tour_with_the_authenticated_target
~~~

For each width use a separate fresh process and scratch path. Substitute `w6`, `w52`, `w61` or `w80` literally. The unfiltered real case remains essential.

~~~sh
unset GITHUB_EVENT_NAME
export PYTHONPATH=src:.:tests/api
clock=w6
SAVED_V2_RESTORE_FIXTURE_DIR="$(mktemp -d)" python -m pytest -vv -s --maxfail=1 --durations=10 \
  "tests/api/test_saved_v2_long_seasons.py::test_saved_v2_two_closed_seasons_save_restart_restore[${clock}]"
~~~

Require fresh hosted Fast CI and all applicable manual or Ready scenarios on the head being considered. Keep the separate native archive acceptance and all Saved v2 widths. No result above certifies a later checkout, a combination with #2195, Generation II, or a release.
