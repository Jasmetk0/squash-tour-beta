# Profiling the Earth fork and native calendar closure

The control is `642e209574408af660c8c44713e6e6133812aad9` on Linux with
the hash-locked Fast CI Python 3.11 environment. The test-only experiment is
`673ee8a950fe8da3b01de5cf6e1dff606ac16293`. It changes how long decoded
responses stay in memory in one test module. The engine, sport, fixtures,
selection, release gate and production persistence remain unchanged.

This directory contains evidence and diagnostic drivers. The trial exists on
`work/suite22-overnight-earth-experiment`. It carries no approval to change a
gate, retire a historical test or claim release acceptance.
[Verification](verification.json) binds the recorded study files by SHA-256.
The following sections distinguish observed CI costs, controlled local runs,
rejected comparisons and estimates.

## Findings

- **Keep the eight-player fork.** Its median was 811.30 seconds in the
  17 [hosted captures](actions.json). In the corrected local control, the
  average total for copying and editing its source packages was under
  two seconds. Each process consumed 860 MB of HTTP bodies and exercised
  the real Gen I inline history path.
- **Leave the response-lifetime trial inactive.** Its mean peak RSS was
  12.85% lower and mean CPU time was 11.48% higher. The strict comparison
  rejected different body hashes. Later analysis reproduced every time
  field in the eight Saves and one history page. No runner savings are
  credited to this experiment.
- Both original branches continued independently and the source alone
  was restored in a fresh process. The [attempts](cold-process-attempts.json)
  include two client timeouts and both successful retries at the existing limit.
- **Keep the two result-closure cases together.** Fixed identities
  reproduced both layouts. Ordinary generated IDs changed the signed
  sporting history for both widths. The [17-run scheduling study](schedule-replay.json)
  also found regressions in the projected maximum shard time.

## Where the time goes

[actions.json](actions.json) extracts the complete per-node pytest times for
15 relevant modules and 10 fixture definitions from the Fast CI artifacts.
The first table uses
[49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552),
[49399212682](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399212682)
and [49401722908](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49401722908).
Each run contributes 95 nodes and its exact checkout, tree, module blobs,
runner versions, job IDs and results digest. The values in
the table are seconds for setup, call and teardown combined. Shard assignment,
runner contention and checkout differ. No pair in this table isolates a code change.

| Real scenario | 49381009552 | 49399212682 | 49401722908 |
|---|---:|---:|---:|
| Eight-player FIFA fork and continuation | 816.89 | 833.29 | 811.30 |
| Eight-player native result closure W52 | 460.82 | 443.83 | 514.28 |
| Eight-player native result closure W80 | 519.67 | 491.77 | 562.74 |
| Both Earth packages, 1,000 players, Save, reopen and fork | 450.99 | 421.26 | 438.90 |
| Calendar preview, 1,000 ATP Earth players | 88.65 | 71.28 | 61.15 |
| Calendar adoption, 1,000 ATP Earth players | 168.74 | 156.06 | 164.46 |
| ATP Next Gen and Finals source import, both cases | 357.36 | 269.13 | 345.28 |
| Single tournament forks, all four variants | 191.71 | 139.20 | 173.35 |

### Same focal modules across 17 complete Fast CI attempts

The integration and closure modules retained their exact Git blobs across
the sample ending at run [49446679201](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49446679201). The same 95 focused node
IDs passed on every checkout, totaling 1,615 observations.
The captures span four production trees with a common config tree and Linux
dependency lock. Actual pytest work is reported separately for each
synthetic merge checkout.

| Run | PR | Checkout prefix | FIFA s | W52 s | W80 s | Closure pair s |
|---|---:|---:|---:|---:|---:|---:|
| [49327686198](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49327686198) | #2190 | `ce34b1bba545` | 793.25 | 550.92 | 599.91 | 1150.83 |
| [49352475009](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49352475009) | #2189 | `bb8d842e9f32` | 810.89 | 492.13 | 540.77 | 1032.89 |
| [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) | #2192 | `46ae97fa4232` | 816.89 | 460.82 | 519.67 | 980.49 |
| [49399212682](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399212682) | #2193 | `6a0a27891fdb` | 833.29 | 443.83 | 491.77 | 935.60 |
| [49400903818](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49400903818) | #2194 | `72305ef3b46f` | 842.10 | 495.69 | 525.34 | 1021.03 |
| [49401722908](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49401722908) | #2195 | `2753836bd9f9` | 811.30 | 514.28 | 562.74 | 1077.02 |
| [49423440632](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49423440632) | #2216 | `0d30a095ddb5` | 805.79 | 392.11 | 468.70 | 860.81 |
| [49425682271](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49425682271) | #2217 | `af71238e1b65` | 815.28 | 467.05 | 537.59 | 1004.64 |
| [49429857718](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49429857718) | #2219 | `b9ac5a3d9c48` | 682.87 | 447.32 | 499.16 | 946.48 |
| [49432802783](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49432802783) | #2221 | `d3773cca9913` | 832.59 | 356.61 | 436.48 | 793.09 |
| [49437489470](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49437489470) | #2219 | `d29ea768fd65` | 804.31 | 381.27 | 429.78 | 811.06 |
| [49437913670](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49437913670) | #2216 | `a7d5af465a22` | 870.80 | 468.60 | 516.28 | 984.88 |
| [49442603371](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49442603371) | #2216 | `42d918634085` | 729.19 | 462.16 | 514.15 | 976.32 |
| [49442781674](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49442781674) | #2219 | `007a98efe026` | 822.72 | 386.85 | 435.52 | 822.37 |
| [49446037790](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49446037790) | #2217 | `616e3dda2bc8` | 791.47 | 469.06 | 534.01 | 1003.07 |
| [49446443566](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49446443566) | #2221 | `602353af3b54` | 795.57 | 383.06 | 411.80 | 794.85 |
| [49446679201](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49446679201) | #2216 | `1233412e9830` | 825.58 | 466.89 | 523.70 | 990.59 |
| Median |  |  | 811.30 | 462.16 | 516.28 | 980.49 |

The medians are separate statistics. The two closure cases occupied shard
0 alone. The W80 case consistently took longer. The closure pair had the
largest observed sum of pytest phases in 7 of 17 runs. Shard 1
also had the FIFA fork, plus up to 186.40 s of other observed phases.
The integration case never uses the seven new FIFA report fixtures on #2219.
Differences in these figures cannot measure a benefit from those fixtures.
Workflow completion can follow a different path because queueing, collection,
installation, overlap and final checks sit outside the phase totals.

### Should the widths run separately?

[The frozen #2216 planner inputs](schedule-pins.json) and
[replay](schedule-replay.json) cover all modules in all 17 archived v1
matrices, including the observed outer session setup. The sample contains
9,789 module measurements and 88,416 case outcomes, including 88,331 passes
and five skips per matrix. The planner is
`2736a5e7fa41e86524c7a2f6dd23d19c7c7af37c`. Its original six captures, training pair
49381009552 and 49399212682 and calibrated per-module weights
are unchanged. All original six width projections reproduced exactly.
The alternative changes only the costing unit for the two width IDs.
At each shard count the calculation uses the same actual phase observations
and grouping logic. The table shows seconds removed from the modeled largest
shard. Negative entries represent a slower modeled maximum.

| Sample | Shards | Improved | Worse | Tied | Worst s | Mean s | Median s | Best s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original six | 12 | 3 | 3 | 0 | -59.41 | 3.58 | 7.70 | 68.30 |
| Eleven later runs | 12 | 5 | 6 | 0 | -58.42 | -2.41 | -5.93 | 60.72 |
| Original six | 13 | 6 | 0 | 0 | 35.22 | 79.57 | 80.44 | 133.22 |
| Eleven later runs | 13 | 8 | 3 | 0 | -30.89 | 31.50 | 45.84 | 79.56 |
| Original six | 14 | 6 | 0 | 0 | 100.81 | 145.11 | 142.22 | 191.82 |
| Eleven later runs | 14 | 6 | 4 | 1 | -55.80 | 54.92 | 89.82 | 146.63 |

At 13 shards, increased maxima on the later sample occurred in
49432802783 (+30.887 s), 49442781674 (+3.436 s), 49446443566 (+20.380 s). The two plans have identical total modeled phase
seconds to the reported precision across all 51 comparisons. This is
an estimate for each observed workload. The cost of a cold import or an
altered fixture lifetime is outside the model. #2190 also introduced a
candidate W2 setup absent from the reviewed planner groups. Its forecast
is conditional. The later sample includes repeated PRs and shared source
trees. These measurements do not estimate the probability of a faster
future PR. Keep both widths in the module and measure scheduling changes
on independent inputs before considering any policy change.

To replay from the original complete archives, use the clean scheduler
checkout, both `TOOLS` and `OUT` defined in the measurement protocol and
a private `ARCHIVES` directory containing
`<run ID>/unpacked/pytest-{collection,shard-N}-attempt-1/` directories and
`<run ID>/unpacked/critical-results-attempt-1/results.json`.
[The simulation](closure_schedule.py) checks archive and outcome digests,
collection order, full coverage, both exact width IDs and the frozen hints.
[The observation check](check_actions.py) compares all 1,615 focused timings
and the ten reviewed fixture definitions against the same inputs. Git
metadata and job IDs are archived observations. The original GitHub
artifacts may expire. Retained summaries cannot recreate missing raw events.

```bash
export PYTHONPATH=. PYTHONHASHSEED=0
"$PYTHON" "$TOOLS/closure_schedule.py" "$TOOLS/schedule-pins.json" "$ARCHIVES" "$OUT/replay.json"
cmp "$OUT/replay.json" "$TOOLS/schedule-replay.json"
"$PYTHON" "$TOOLS/check_actions.py" "$TOOLS/schedule-pins.json" "$ARCHIVES" "$TOOLS/actions.json"
```

## What the eight-player test actually protects

`tests/application/test_earth_world_package_run_integration.py::test_fifa_earth_small_run_can_fork_and_continue_independently`
exercises real HTTP, SQLite, the authoritative simulation driver, Run-owned
world and calendar snapshots, ranking, sporting state and transition receipts.
This is a Gen I inline Saved v1 scenario. The test uses the default W61
calendar starting at Year Week 37 in 2000, with a 50-season horizon. The new Run has no row in
`run_saved_storage_formats`. The cost of this test should not be attributed to
the isolated Gen II L5 runtime or to Saved v2 ropes.

The disposable fixture removes events from the first three weeks **before**
the calendar becomes Run-owned. It uses 250 countries and seed 2000071. The
test checks historical weighting, repeats pool and transition previews,
adopts and saves the real population, completes Week 1 and saves the transition
to Week 2. It also checks the reopened world after the private source package
has been removed. The test creates a fresh API server in the same Python process,
forks from the actual Saved HEAD and advances the target from Week 2 to Week 3.
It checks that the target has its own new history and the source is unchanged
at Week 2. There is no Tour Inspect or Tour Execute endpoint in this node. Position,
empty-week completion and transition confirmation are its actual operations.
The original node does not subsequently write to the source, start
a second Python process or Restore. The separate diagnostic below covers these
operations without silently changing the meaning of the critical node.

[baseline.json](baseline.json) records the first unmodified run with ordinary
generated IDs. It passed in 1,200.58 seconds of pytest call time. Including
pytest startup, the wrapper measured 1,206.72 seconds elapsed, 1,072.83 CPU
seconds and peak RSS of 3,437,688 KiB. It read 42,915,176,717 logical bytes
via system calls and wrote 2,268,086,272 bytes according to Linux
`/proc/self/io` `write_bytes`. These counters include the client and server.
They differ from physical database size and from GitHub runner billing.
This first diagnostic ran alongside other work, including a small transport
probe on the same core. It is excluded from all paired comparisons.

A later, separate [incomplete trial](incomplete.json) stopped during a Cloud
disconnection after 13 middleware lines. It produced no call or teardown
report. None of its measurements entered the pair. All four trials restarted
from private empty directories on the recovered host.

The original `EARTH STEP` middleware emitted 57 successful-request observations.
Their total of 1,179.094 s measures time to the ASGI response, before the
client finishes reading and decoding the body. Seven position reads alone
cost 246.672 s. Five ranking Saves cost 179.886 s. Two real empty-week
completions cost 141.677 s. The fork itself cost 67.326 s. Reading the
historical country projections twice cost 38.042 s. Twelve Saved rows stored
728,379,000 bytes of inline payload JSON. Eleven independently signed rows
each contain about 66 MB. The eight-player count hides this large input.

## Test-only experiment

The world and calendar confirm routes return the entire package state in
`src/beta_engine/api/routers/admin_run_packages.py`. The old helper returned
that response alongside the revision. Unpacking into `_` kept the last
decoded tree alive for the remainder of the test. The candidate extracts
the draft version, releases the preview and confirmation responses before
Save, and returns the revision only. It also releases the country lists
after retaining the fingerprint and Qatar record, and drops the reviewed
pool and world preview objects after their final checks.

[The offline audit](compare.py) undoes the allowed response releases, the
two revision bindings and the move of the fingerprint extraction in memory.
The full restored module syntax tree must equal the original, including every
one of its 69 assertions, both markers and all helper bodies. [Five controls](module-controls.json)
show that in-memory edits to the week, Save, marker, replay comparison or
response release fail this audit. [The replay](source_checks.py) also rejects
releasing the pool before its last read. These faults stay in memory.
An [independent review](review-module.json) also verified both entry points,
30 request and driver call sites, and the final use of each of the seven released
references. [Collected targets](scope.json) record the actual marker, fixtures
and imported helper locations of all five measured pytest cases on the control.

The [Earth contract map](earth-contracts.json) groups the 69 assertion sites
by their enclosing functions and conditional guards. Of these, 57 sites are
shared, 11 are specific to continuing the eight-player fork and one checks
that a player attribute changed after three weeks in each 1,000-player
smoke case. This is a static breakdown. Imported helpers have more checks.
[Earth Full-Stack Acceptance](../../../../.github/workflows/earth-full-stack-acceptance.yml)
remains available by manual dispatch or for a change to that workflow on
a non-draft PR. Editing the test file alone does not run those two jobs.

### Why the first four runs do not establish equivalence

[The first series](rejected.json) used a fresh random directory for each run.
Every test passed with the same request routes and status codes. The first
control and trial differed on 38 of the 57 complete exchange signatures and
13 table fingerprints. The first discrepancy was the response to the
source-calendar preview. Technical UUID control alone did not fix the input.
[File observations](unaligned-paths.json) from the ordinary-ID case and two
independent pilots record distinct path and file digests. Replacing just
that path in a separate text stream produces one digest for all three.

The season builder records `metadata.persistence_path` in
`src/beta_engine/application/season_calendar_service.py`.
`CalendarPackageRunAdapter.build_document` includes the calendar metadata and
fingerprints the whole calendar. The [path experiment](calendar-probe.json)
builds the real fixture three times, changing only the directory and then
returning to the original pathname with fresh files. It compares all other
package fields independently. The whole-source digest and package fingerprint
change with the directory and reproduce when the pathname returns. Keep that
field in the evidence. Its significance for portable production package
identities is a question for the runtime owner. This experiment establishes
a fixture dependency. It does not show production data loss.

These four independent observations are **excluded from all savings claims**. Differences are relative to A1.

| Pilot | Wall s | CPU s | Peak RSS KiB | Exchanges differing | Tables differing |
|---|---:|---:|---:|---:|---:|
| A1 | 1315.16 | 1094.05 | 3,504,544 | 0 | 0 |
| B1 | 1561.00 | 1230.61 | 2,907,100 | 38 | 13 |
| B2 | 1659.57 | 1313.57 | 2,996,932 | 38 | 13 |
| A2 | 1615.87 | 1224.93 | 3,438,756 | 38 | 13 |

[Two second-process controls](independent-cold.json) continued and restored
the A2 and B2 pilots separately. Both retained independent inputs and are
excluded from the aligned result.

[The corrected driver](aligned.py) uses a dedicated absolute path for every
fresh process, creating the test directory exclusively and retiring it after
the run. Each measured test starts without a database or package from any
previous test. Two immutable backups feed only their own follow-up checks.
The [workspace checks](workspace-controls.json) verify retry after interruption,
reject a simultaneous second owner, and leave an existing directory or link
untouched. Each successful arm records the complete source file digest,
calendar digest, path digest, test identity and phase outcomes.

### Fixed-path observations and a second explicit rejection

[The four observations](aligned-rejection.json) passed the actual test
on both checkouts. The original [strict comparator](compare.py) refused
the comparison with `b1: changed HTTP exchange`. All four started with
the same full calendar digest. The 57 request signatures, status codes,
top-level identity fields, 12 Saved revisions and row fingerprints for
22 populated tables matched. The empty storage-format
table also matched. The SQL clock exclusions are listed under measurement
protocol. The ordinary-ID baseline has the same routes and different IDs.

**Nine response bodies differed in every one of the six comparisons**,
including A1 versus A2 and B1 versus B2. The other 48 were byte-identical.
All zero-based indices below refer to successful requests only.

| Index | Endpoint | Differing JSON paths |
|---|---|---|
| 15 | Initial-world Save | `/saved_revision/created_at`, `/audit_event/created_at` |
| 19, 28, 33, 48, 53 | Ranking Save | Both Save clocks |
| 24, 44 | Authoritative simulation Save | Both Save clocks |
| 55 | Target Saved history | `/saved_revisions/*/created_at` for the 12 entries |

The direct Save responses return `ViewerBranchSaveResult` from
`src/beta_engine/application/run_working_draft_service.py`.
The repository reads the new Saved row and audit event after commit.
Their `created_at` fields are generated by SQLite `CURRENT_TIMESTAMP`
in `src/beta_engine/infrastructure/db/models.py`. The
`ViewerBranchWorkingDraftRecord` response omits the physical draft update
clock. Package Saves at indices 5 and 8 use the narrower response mapping
in `src/beta_engine/api/routers/run_containers.py` and matched exactly.

[The secondary replay](save_clocks.py) reconstructed each full response
from a read-only synthetic backup. It used the repository record types,
the stored payload, the audit payload and the clean draft immediately after
Save, whose version is the saved draft version plus one. The original
response byte length and SHA-256 had to match, including both clocks.
Neither clock was removed. The three byte ranges before, between and after
the two clock strings matched independently between the two backup owners.

For B2 and A2 the replay read the two clocks directly from SQLite.
In six of those 16 Save responses, the Saved timestamp was one second
later than the audit timestamp. Assuming that both timestamps are always
identical would fail to reproduce these responses.
For the earlier A1 and B1 processes their original temporary databases had
already been retired. Their clocks are **inferred**. Bounds use the UTC
start and complete pytest invocation, excluding the elapsed durations of
other sequential HTTP calls. All non-HTTP work widens those bounds. For
each response, exactly one pair among 2,916 to 7,056
possible pairs of whole seconds reproduced the original length and
SHA-256. Both sealed backups yielded the same inferred values, including
a direct cross-check of B2 against its SQL timestamps. History checks
were performed inside every original process against all 12 actual rows.
The original raw hashes, reproduced segment hashes, clock values, time
bounds and all request results are retained.

This is a post-run explanation. The evidence cannot promote itself to a
successful controlled benchmark. The table describes observed work.

| Run | Wall s | CPU s | Pytest call s | Peak RSS KiB | Read bytes | Written bytes |
|---|---:|---:|---:|---:|---:|---:|
| A1 | 1595.151 | 1232.220 | 1583.102 | 3,503,676 | 121,982,976 | 2,267,275,264 |
| B1 | 1725.825 | 1353.312 | 1713.680 | 3,046,448 | 227,287,040 | 2,265,186,304 |
| B2 | 1717.816 | 1394.372 | 1704.994 | 3,061,084 | 198,307,840 | 2,264,756,224 |
| A2 | 1571.712 | 1232.508 | 1561.899 | 3,504,080 | 130,822,144 | 2,264,657,920 |

Mean wall time was 1583.43 s on A and 1721.82 s on B.
Mean CPU was 1232.36 and 1373.84 seconds.
Mean peak RSS was 3,503,878 and 3,053,766 KiB.
These differences use each numbered A observation as its own denominator.

| Observation | Wall s | Wall | CPU s | CPU | Peak KiB | Peak |
|---|---:|---:|---:|---:|---:|---:|
| B1 minus A1 | +130.67 | +8.19% | +121.09 | +9.83% | -457,228 | -13.05% |
| B2 minus A2 | +146.10 | +9.30% | +161.86 | +13.13% | -442,996 | -12.64% |

Both B processes reached lower memory peaks and took longer on wall and
CPU clocks. The two mean peaks differed by 439.6 MiB
(12.85% of A). B's mean wall time was 8.74% higher
and its CPU time was 11.48% higher. Four observations on a shared machine
do not establish a reliable change in runtime. The strict comparator
rejected the first cross-version comparison. Raw bodies differed
during control repetition too. Keep the trial inactive. The study claims **no
reduction in Fast CI time or runner-minutes** from the response releases.
Every critical, compatibility and acceptance case remains required under
its existing policy.

### Request breakdown

Each successful request belongs to exactly one line. The sums exclude failed
startup probes and work outside the client calls.

Each process read **860,019,992 HTTP body bytes**. Thirteen responses of
at least 66 MB accounted for 859,659,046 bytes (99.958%).
The client hashes added 0.512 to 0.789 thread CPU seconds
per process. Body sizes exclude HTTP headers and transport framing.
All six repeated request pairs returned byte-identical bodies within each
individual process. The first three intentionally test replay. The last
three check position around the server reopen, before advancing the
target or across writes to the target.

| Operation | Calls | Body bytes per run | Mean A s | Mean B s |
|---|---:|---:|---:|---:|
| Healthy server, initial and reopened | 2 | 30 | 0.58 | 0.49 |
| Create Run and retrieve branch | 2 | 1,143 | 0.73 | 0.78 |
| World and calendar preview and confirmation | 4 | 198,238,137 | 163.86 | 165.96 |
| Save both package drafts | 2 | 2,742 | 106.37 | 128.32 |
| Historical country projections | 2 | 132,102,962 | 63.94 | 64.66 |
| Pool review, replay, world review and adoption | 4 | 304,027 | 128.69 | 128.63 |
| Initial world Save preview and Save | 2 | 66,137,052 | 43.75 | 47.91 |
| Prepare and publish initial ranking | 3 | 1,665 | 5.97 | 6.91 |
| Ranking Save previews | 5 | 1,640 | 22.53 | 24.05 |
| Ranking Saves | 5 | 330,862,030 | 235.81 | 258.01 |
| Current authoritative position | 7 | 4,487 | 279.09 | 329.82 |
| Complete empty weeks | 2 | 2,342 | 182.91 | 208.40 |
| Simulation Save previews and Saves | 4 | 132,326,333 | 111.14 | 115.65 |
| Derive transition authorities | 4 | 8,830 | 0.06 | 0.08 |
| Preview and replay both transitions | 4 | 5,468 | 82.80 | 87.79 |
| Confirm transitions | 2 | 1,518 | 29.70 | 29.88 |
| Reopened world and target Saved history | 2 | 19,010 | 4.35 | 4.11 |
| Fork from W2 | 1 | 576 | 103.29 | 100.59 |

On A, creating the server fixture, copying the base worlds and editing the
first three weeks took 0.02,
1.38 and
0.06 seconds
on average. These timers cover those helpers alone. The real source W1 to W2
advance took 323.62 seconds. The
target W2 to W3 advance took 378.39
seconds. Both advances include requests already present in the table.

### Can the complete history body also be reproduced?

Yes. [Additional evidence](history-clocks.json) covers index 55 in all
four corrected processes and the separate FIFA profile. The
[history replay](history_clocks.py) read only metadata for the 12
revisions from the sealed A2 backup and rendered the
`SavedRevisionHistoryPageResponse` from `src/beta_engine/api/schemas.py`.
Each original observation had already checked the seven SQL columns per
entry, including the creation clock, and hashed all other decoded fields.
All five of those non-clock digests matched. Each original raw body had
its own SHA-256.

| Arm | Clock source | Four-clock combinations | Body bytes | SHA-256 prefix |
|---|---:|---:|---:|---:|
| A1 | Inferred | 12,316,560 | 8517 | 1043e871e4d2 |
| B1 | Inferred | 18,832,968 | 8517 | cc8c7371e692 |
| B2 | SQLite | – | 8517 | 8a61aadcd0a6 |
| A2 | SQLite | – | 8517 | eaac3ae36ebd |
| SAMPLE | Inferred | 7,378,560 | 8517 | 296bd1f03542 |

The A2 and B2 clocks were available directly from their own SQLite
backups. For A1, B1 and the profile, the Save reconstructions supplied eight
revision clocks. Four more arise from Run creation, two package Saves
and fork, at request indices 1, 5, 8 and 39. The verifier enumerated all
whole seconds within the corresponding observed request bounds. Exactly
one combination per process reproduced its original sorted SQL row
digest. Inserting all 12 clocks then reproduced that process’s complete
HTTP body length and SHA-256. All non-clock fields came from the same A2
template. Four detached changes to a timestamp, pagination flag, HEAD flag
or change summary failed verification. This explanation preserves the
strict rejection and all observed differences.

The intermediate `private-history.json` contains synthetic identifiers
and change summaries. Keep it in the private workspace. The published
evidence contains only digests, bounds, measured lengths and clocks.

No request was replaced with a cached result. In particular, the second
position read immediately before advancing the fork is intentionally retained.
The intervening work is read-only, but the second call still checks fresh
readiness and supplies its own position fingerprint. Reusing the first value
can miss a regression on the next read. `_position` in
`src/beta_engine/application/authoritative_run_simulation_driver.py` reserves
a SQLite writer and can exercise the real transition under rollback.
`_validate_expected` checks the current week, fingerprint and HEAD.
Keep the independent Preview, Execute, Save and subsequent reads. A database
version token alone cannot establish that the writer authenticated the bytes
it is about to use. See the [earlier withdrawn reuse experiment](../../PREVIEW_CONFIRMATION_REUSE_WITHDRAWN_20261206.md).

[Twenty-three negative controls](pair-controls.json) operate on temporary copies of
the reports. These reject stale commits, mismatched dependencies, different
configuration, a failed process, a missing or reordered request, a different
identity field digest, a rejected HTTP request, a different Save request,
a repeated week, changed Saved bytes, changed transition receipts, changed
calendar path or file bytes, missing setup, a missing teardown, a different
module blob, an unexpected backup, inconsistent pytest timing, an altered
response body, a changed history digest, a dropped teardown event and a
forged call duration. They
test the diagnostic verifier. Physical database faults are separate.

[Response capture](response_bodies.py) delegates to the real Python HTTP
client. It hashes each completed body on the caller thread before returning
the same bytes. This adds measured CPU work to the instrumented critical
runs. The separate [live check](response-checks.json) observed 24 successful
client reads using a disposable Run and 11 explicit Viewer selection Saves
after Run creation. Changing a timestamp, content hash or revision ID in
detached history data failed independent comparison with the 12 SQLite rows.
[The check](response_checks.py) also verified that the observer was removed.

## Additional process and fault controls

[Storage controls](seed-checks.json) exercised a second, smaller real HTTP case
on both exact commits. In private copies only, [storage_checks.py](storage_checks.py)
interrupted an SQLite backup after one page, verified that its digest differed
from the seed and built a fresh independent copy. A valid JSON change of the
same byte length in a Saved change summary changed only that table’s digest.
The number of rows stayed identical. A timestamp-only edit was detected
within a branch and ignored by the intended cross-process normalization.
Both original seeds retained their exact SHA-256.

The [first aligned B2 continuation](cold-timeout.json) failed. The request
to complete the source’s empty Week 2 exceeded the unchanged 120 s client
timeout at line 66 of `tests/api/test_saved_revision_history_api.py`.
The server logged 121.986 s to response headers. The process had spent
464.536 wall seconds and 343.143 CPU seconds at failure, with peak RSS
of 1,700,656 KiB. It verified the original input digest on exit.

An independent replay of the sealed backup overlapped this attempt on
CPU 0 at nice 12. Its complete invocation consumed 32.173 CPU seconds and
peaked at 1,388,536 KiB. It ended about ten seconds after the failed
command. This overlap can affect elapsed time. The available measurements
do not isolate the cause of the timeout. I repeated the continuation
in a fresh process and working copy of the same read-only backup, without
a concurrent backup replay. The original failure remains separate from
all successful observations.

The [complete series](cold-process-attempts.json) includes every
aligned second-process attempt. The first A2 attempt also exceeded the
same client timeout. The two request columns measure ASGI time to response
headers. Both requests call the same endpoint. The first deliberately
uses a stale revision. The second is the real independent source advance.

| Arm | Attempt | Outcome | Stale 409 s | Source W2 s | Wall s | CPU s | Peak KiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| B2 | 1 | Timeout | 48.959 | 121.986 | 464.536 | 343.143 | 1,700,656 |
| B2 | 2 | Passed | 42.191 | 105.367 | 897.522 | 755.156 | 2,176,608 |
| A2 | 1 | Timeout | 47.494 | 129.345 | 468.688 | 370.843 | 1,705,032 |
| A2 | 2 | Passed | 35.945 | 95.039 | 844.299 | 789.150 | 2,224,820 |

Each retry reopened the same owner’s read-only input in a new private copy.
The first A2 attempt overlapped a separate read of that backup on CPU 2.
The 120 s transport limit remained unchanged throughout. This is a
reproducible risk under contention on this host. A retry that completes
all checks does not erase the original failure. The extra continuation
is a diagnostic and is separate from the passing original pytest node.

### Can both branches write and recover independently?

Yes, for these synthetic inputs. [The continuation](cold.py) reopened a
verified SQLite backup in a fresh interpreter and used another private
working copy. A2 and B2 each passed in the original series and again in
the aligned series. The [aligned outcomes](cold.json) match after removing
timers and resource counters. The [pilot processes](independent-cold.json)
are independent observations and contribute no paired evidence.

| Process | Wall s | CPU s | Peak RSS KiB | Read bytes | Written bytes |
|---|---:|---:|---:|---:|---:|
| Pilot A2 | 1037.530 | 812.885 | 2,249,060 | 18,038,784 | 1,818,873,856 |
| Pilot B2 | 918.609 | 749.133 | 2,175,240 | 4,501,504 | 1,817,743,360 |
| Aligned A2 | 844.299 | 789.150 | 2,224,820 | 126,996,480 | 1,817,251,840 |
| Aligned B2 | 897.522 | 755.156 | 2,176,608 | 373,198,848 | 1,817,309,184 |

These timings include copying and validating the private working database.
The direct step timings below exclude some setup and validation overhead.
The B2 process ran first in both series.

| Aligned process step | A wall s | A CPU s | B wall s | B CPU s |
|---|---:|---:|---:|---:|
| Reopen and read both branches | 183.16 | 142.72 | 180.02 | 141.30 |
| Reject previous revision | 40.28 | 39.09 | 47.18 | 37.08 |
| Advance source with the fork’s command IDs | 320.39 | 314.52 | 340.58 | 289.56 |
| Check both branches at W3 | 79.64 | 78.15 | 88.16 | 86.79 |
| Restore preflight | 7.14 | 7.14 | 5.80 | 5.67 |
| Reject stale Save | 30.15 | 30.12 | 31.84 | 31.19 |
| Reject stale Restore | 13.10 | 13.08 | 9.70 | 9.50 |
| Restore the source | 45.11 | 44.98 | 52.60 | 43.02 |
| Verify W2 source and W3 target | 83.78 | 83.70 | 102.67 | 80.49 |
| Reject a corrupt ancestor | 15.47 | 15.43 | 13.76 | 10.80 |

In each process the target was already at W3. The source continued from
W2 to W3 with the same command IDs used on the fork and appended three
real Saved rows. The same eight player IDs appeared under two different
sporting owners. The source continuation
preserved the target’s position, lineage and branch data. The checks
include per-branch counts of commands, transition receipts, official
rankings, health and lifecycle states.

Restore returned HTTP 201, appended a new revision and preserved the
safety checkpoint links to the previous HEAD, selected W2 revision and
new HEAD. The source recovered the exact W2 sporting state and no longer
had W3. The target remained at W3 with the same history and branch data.
A stale revision, stale Save and stale Restore each returned the expected
HTTP 409 with their specific error. Changing exactly one ancestor’s Saved
summary in the disposable copy caused the history endpoint to return
`saved_revision_history_conflict` with HTTP 409. No other table changed.
All four input backups retained their original file digests.

### Why compare each branch against its own control?

The first A2 pilot had different W3 player-record hashes on source and
target. The first B2 pilot had equal hashes. Their inputs differ and the
earlier digests cannot identify which fields differed. In the matched runs,
both A2 and B2 had different player-record hashes between the two branches.
Each source result matched its source control and each target matched its
target control.

The weekly development kernel in
`src/beta_engine/domain/players/sporting.py` uses the branch ID and
fingerprints of the predecessor and completed context in each draw.
[The branch replay](branch_draws.py) read each sealed synthetic W2/W3
backup with immutable SQLite access. It used each owner’s original W2
lifecycle ages and sporting state. It projected the source using the
fork’s observed zero-match W2 calendar evidence under the source owner
and compared the result with the real second-process source continuation.
This projection is specific to that shared empty calendar.

The [observations](branch-draws.json) verify both W3 sporting state
digests, all player-record digests and the eight IDs. Independent BLAKE2b
and threshold calculations reproduced all 456 attribute values per owner.
The source had 0 changed attributes and the fork had
2. The draw vectors differed. Four detached changes
to the source observation failed verification on each checkout. This
comparison keeps both real continuations and Restore.

The two fork-only changes matched in both aligned continuations.

| Player digest prefix | Attribute | From | To | Draw | Threshold |
|---|---:|---:|---:|---:|---:|
| 7b08f23b3953 | Hustle | 148 | 149 | 10 | 18 |
| 1e6b856cc45e | Composure | 92 | 93 | 0 | 18 |

## Handoff for the runtime owner

### Repeated reads of large inputs

The [additional control runs](profiles.json) record each node, pin, database
summary and resource counters. [The request log](requests.jsonl) retains all
234 client observations, including retries and expected rejections.
Only the FIFA fork and two closures enabled SQL and method tracing.
The FIFA profile used the same calendar path, fixed IDs and complete
body checks with a separate Save replay. Both closures used newly
generated IDs. ATP preview and adoption ran in separate processes.

| Diagnostic process | Wall s | CPU s | Peak KiB | Read bytes | Written bytes | 2xx | Other status |
|---|---:|---:|---:|---:|---:|---:|---:|
| FIFA fork | 1245.742 | 1230.283 | 3,524,016 | 39,878,656 | 2,269,097,984 | 57 | 0 |
| W52 closure | 691.198 | 673.486 | 1,197,344 | 4,534,272 | 284,934,144 | 58 | 6 |
| W80 closure | 743.179 | 729.925 | 1,316,876 | 9,048,064 | 307,208,192 | 58 | 6 |
| ATP preview | 115.965 | 112.553 | 1,968,496 | 106,340,352 | 383,492,096 | 2 | 0 |
| ATP adoption | 265.787 | 260.537 | 1,918,896 | 1,069,056 | 515,342,336 | 8 | 0 |

Thread CPU includes nested calls. Adding rows would count some work more
than once. Counts cover instrumented call sites active during requests.
An imported alias held elsewhere can bypass a patched binding. The results
describe observed work and do not estimate the cost of omitting a check.

| Observed call | FIFA n | CPU s | W52 n | CPU s | W80 n | CPU s |
|---|---:|---:|---:|---:|---:|---:|
| `_from_json` | 149 | 33.13 | 272 | 6.32 | 272 | 8.80 |
| `_packages` | 13 | 62.30 | 0 | – | 0 | – |
| `_position` | 11 | 338.07 | 0 | – | 0 | – |
| `_to_branch_saved_revision` | 51 | 89.67 | 97 | 121.07 | 97 | 141.98 |
| `_validate_saved_revision_once` | 224 | 109.08 | 508 | 122.74 | 508 | 144.64 |
| `_validated_branch_revision_lineage_core_in_session` | 43 | 134.32 | 74 | 83.38 | 74 | 91.24 |
| `_validated_saved_revision_core_in_session` | 304 | 167.93 | 508 | 127.63 | 508 | 149.54 |
| `load_saved_calendar_match` | 20 | 0.01 | 20 | 114.62 | 20 | 132.94 |
| `load_saved_run_package_state` | 20 | 56.50 | 20 | 0.01 | 20 | 0.01 |

The observer also grouped `_to_branch_saved_revision` calls with at
least one million characters of already-loaded `payload_json` by SHA-256
and character count. A repeat means another observation of the same bytes
inside the same request. The Saved query column counts cursor executions
starting with SELECT and mentioning `branch_saved_revisions`.
The table covers requests with a response. During the startup probes,
an additional 19 cursor executions were observed for FIFA, 11 for W52 and
14 for W80, with no additional Saved SELECTs. The complete request log
includes those observations.

| Diagnostic | Cursor executions | Saved SELECTs | Large conversions | Distinct hashes | Within-request repeats | Characters | Digest CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| FIFA fork | 3,143 | 652 | 47 | 11 | 13 | 3,111,793,138 | 2.31 |
| W52 closure | 2,938 | 1,053 | 80 | 10 | 6 | 583,407,514 | 0.47 |
| W80 closure | 2,938 | 1,053 | 80 | 10 | 6 | 627,588,680 | 0.48 |

In FIFA, the most frequently observed large value appeared
6 times. Of 47 large conversions,
18 requested component validation
and 17 received an already decoded value.
The separately traced `_from_json` handled 30 inputs
of at least one million characters (33.13
inclusive CPU seconds). These two series can overlap. Equal bytes
alone do not authenticate the row identity, ancestors, receipts, immutable
links or current HEAD.

The three highest process CPU intervals for each traced case are listed
below. The indices count responses in order, starting at zero. The complete
request log retains the startup attempts separately in the original order.

| Process | Index | Route suffix | Status | Process CPU s | Saved SELECTs | Large conversions |
|---|---:|---:|---:|---:|---:|---:|
| FIFA fork | 39 | `POST …/run-id/branches` | 201 | 75.85 | 51 | 8 |
| FIFA fork | 42 | `POST …/empty-week/complete` | 201 | 73.46 | 4 | 0 |
| FIFA fork | 22 | `POST …/empty-week/complete` | 201 | 69.02 | 4 | 0 |
| W52 closure | 59 | `POST …/saved-revision-id/restore` | 201 | 42.61 | 47 | 3 |
| W52 closure | 62 | `POST …/saved-revision-id/restore` | 201 | 42.32 | 51 | 3 |
| W52 closure | 44 | `POST …/calendar-continuation/save` | 201 | 38.29 | 38 | 3 |
| W80 closure | 62 | `POST …/saved-revision-id/restore` | 201 | 49.90 | 51 | 3 |
| W80 closure | 38 | `POST …/calendar-continuation/save` | 201 | 43.08 | 34 | 3 |
| W80 closure | 44 | `POST …/calendar-continuation/save` | 201 | 41.81 | 38 | 3 |

The two FIFA empty-week completions each required over a minute of CPU
despite zero observed large Saved conversions inside either request.
Those calls merit a separate profile of sporting and package processing.
The branch creation call performed eight large conversions. For W52 and
W80, instrument the real match load and hash validation on Save and
Restore. Avoid attributing CPU to a common stack frame without checking
its code. For example, the frequently sampled dispatcher at
`application/full_simulation_tasks.py:738` waits for work.

Start with `SimulationPersistenceRepository` in
`src/beta_engine/infrastructure/db/repositories.py` at the measured control
pin. The branch walk calls the Saved revision validator, which can
reconstruct the record and its package state. Distinguish repeated
deserialization from required verification in any production follow-up.
Reproduce the complete node and the independent continuation under the
same owner IDs. Preserve the stale HEAD, Restore and corruption checks
even if a profile shows a repeated read.

### What a shared W2 fixture could cover

The next table sums client intervals with a response through and including
the first `save_continuation`, before the eight-player scored follow-up.
The four real Restore helper timings are separate, inclusive measurements
later in each node. Replaying a backup still requires copying, isolation,
integrity validation and each consumer’s own postconditions.

| Width | Responses through W2 Save | HTTP s | CPU s | All HTTP s | Four Restore helpers s |
|---|---:|---:|---:|---:|---:|
| W52 | 15 | 29.95 | 28.55 | 650.19 | 149.16 |
| W80 | 15 | 23.16 | 22.44 | 704.37 | 149.50 |

The prefix totals are measured work. A different setup per calendar width,
or two consumers on different runners, does not share this work. Neither
width nor any Restore was removed.

### Dependency follow-up

The 15 completed pytest processes in the corrected and layout series
reported 2,129 warnings. The [printed groups](warnings.json) all refer
to a deprecated `PoolEvents.reset` listener signature. A separate
[in-memory reproduction](warning-reproduction.md) observed the same message
after importing `saved_v2_hooks`. The listener is registered on the pool
class. Seeing this warning in an inline Saved v1 case does not establish
that its data is stored in Saved v2. The production owner should retain all
snapshot invalidation paths during any signature update.

## Other expensive tests and fixture boundaries

### Separate W52 and W80 closure invocations

The [six local processes](closure-runs.jsonl) executed eight passing cases
on the control checkout. Ordinary IDs ran first, as the whole module and
then each width. The fixed-ID controls reversed that order. Every process
ran serially on CPU 2. Each fresh process collected its own selection and
passed setup, call and teardown for every selected node. The two singleton
node IDs form the exact disjoint union of the module selection in each mode.

| IDs | Layout | Process to end of pytest s | Invocation s | CPU s | Phases s | Collection s | Peak KiB | Read bytes | Written bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ordinary | pair | 1966.19 | 1965.10 | 1591.81 | 1953.27 | 9.06 | 1,660,436 | 25,210,880 | 592,232,448 |
| Ordinary | 52 | 1088.16 | 1085.75 | 824.26 | 1072.22 | 9.48 | 1,215,400 | 10,133,504 | 284,995,584 |
| Ordinary | 80 | 1262.49 | 1261.72 | 882.48 | 1249.00 | 8.78 | 1,325,512 | 2,744,320 | 307,347,456 |
| Fixed | 80 | 1389.35 | 1387.96 | 843.51 | 1373.20 | 9.24 | 1,324,980 | 643,072 | 307,363,840 |
| Fixed | 52 | 1386.88 | 1386.46 | 859.52 | 1372.28 | 10.53 | 1,197,972 | 700,416 | 285,007,872 |
| Fixed | pair | 1579.20 | 1578.95 | 1574.44 | 1569.96 | 6.74 | 1,606,864 | 831,488 | 608,264,192 |

The process timer starts at Linux process creation, with one tick of
resolution. The invocation timer starts just before the pytest call.
Both stop before further SQLite inspection. Below, a positive value means
more observed time for the two singleton processes combined. Residual
invocation time is invocation minus setup, call and teardown. It includes
collection. These are differences across single observations on a shared
host. There was no concurrent execution of the two singletons and no
measurement of parallel elapsed time in this experiment.

| IDs | Process s | Invocation s | CPU s | Phases s | Collection s | Residual invocation s |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary | +384.46 | +382.36 | +114.93 | +367.95 | +9.20 | +14.41 |
| Fixed | +1197.03 | +1195.46 | +128.58 | +1175.51 | +13.04 | +19.94 |

Each case produced 13 signed Saved rows including four Restores of
sequences 6 through 9. The audit checked the parent chain, checkpoint
hashes, five command receipts, both weekly advances, seven knockout
matches, the later exhibition, eight awards and the safety links for
each Restore. Each result rejected four separate exhibition-link faults
in memory. The [comparison](closure-variance.json) also rejects 13 changes
to detached reports, including lost nodes, wrong policy inputs, changed
Saved parents, receipts, outcomes, safety bookmarks and missing phase events.

| Weeks | Observation | Sporting records | Changed linked results | Development witnesses |
|---|---:|---:|---:|---:|
| 52 | Ordinary pair vs single | different | 0 | 4 |
| 52 | Fixed pair vs single | equal | 0 | 0 |
| 52 | Paired ordinary vs fixed | different | 0 | 1 |
| 52 | Single ordinary vs fixed | different | 0 | 4 |
| 80 | Ordinary pair vs single | different | 0 | 1 |
| 80 | Fixed pair vs single | equal | 0 | 0 |
| 80 | Paired ordinary vs fixed | different | 0 | 1 |
| 80 | Single ordinary vs fixed | equal | 0 | 0 |

The strict ordinary-ID comparison failed with `Sporting outcomes differ`.
For each width the first two Saved rows matched. At sequence 3, the initial
world revision ID and signed hash differed. At sequence 4, the opening
checkpoint fingerprints differed. Each matched the subsequent weekly
advance in its own history.

The result of `develop_and_recover` in
`src/beta_engine/domain/players/calendar_sporting_week.py` depends on the
source checkpoint fingerprint. The policy ID, fingerprint, seed, player ID
and attribute feed the BLAKE2b draw. Both jobs used the same development
seed 431. The table shows the draws computed from each actual checkpoint
when the preceding player record, threshold, week and policy matched.
Observed changes appear in parentheses. A draw on the unchanged side is
the candidate value of the same formula. The engine can omit a draw when
the player has no growth or decline direction.

| Weeks | Command | Player | Attribute | Threshold | Module draw | Single draw |
|---|---:|---:|---:|---:|---:|---:|
| 52 | week-advance | P-2030-GER-0004 | Unpredictability | 1,098 | 43,823 | 900 (87→88) |
| 52 | week-after-closed | P-2030-GER-0003 | Durability | 854 | 418,793 | 499 (109→110) |
| 52 | week-after-closed | P-2030-HUN-0001 | Durability | 854 | 313,259 | 335 (167→166) |
| 52 | week-after-closed | P-2030-HUN-0001 | Efficiency | 854 | 233,072 | 810 (142→141) |
| 80 | week-after-closed | P-2030-GER-0003 | Volley | 854 | 466 (109→110) | 34,898 |

The final population hashes changed for **both** ordinary widths.
W52 also had a different projection hash on `eight-scored:qf3`.
The seven elimination results and exhibition, after validation of their
identity links, matched between ordinary layouts for each width. Champions,
finalists and awards matched too. Matching those results alone misses a
change to the player population.

The strict stock-to-fixed module comparison also failed. The extended
diagnostic records both the module and single-width observations below.

| Weeks | Layout | Sporting fields that differ | Changed linked results |
|---|---:|---:|---:|
| 52 | Module | `population_sha256`, `elimination_matches` | none |
| 52 | One width | `population_sha256`, `elimination_matches` | none |
| 80 | Module | `population_sha256` | none |
| 80 | One width | none | none |

With the same technical ID sequence per width on both sides, the two
layouts matched on all nine comparison fields, including the complete
per-table digests under the documented SQL clock exclusions, Saved chains,
development witnesses, command receipts, match digests, Restores, sporting
records, Saved kinds and rejected link faults. No case was removed.
Keep the ordinary module intact. The fixed-ID control isolates a layout
comparison for these inputs and does not authorize changing production
identities, selecting fewer cases or reusing results from other histories.
The ordinary variation alone is insufficient to attribute a regression
to pytest ordering.

These local timings include host contention. Other diagnostic processes
used a portion of CPU 2 during this series. No observed layout difference
is credited as savings.

The 1,000-player Earth acceptance checks both independently materialized
worlds, historical country vectors, pool and allocation differences,
a fresh persistence engine and per-world forks. Its two seasonal cases
exercise a separate API including prospects and three simulated weeks.
Neither replaces the eight-player authoritative transition and fork.
The slow country-history tests build complete research packages, check
distributed registry semantics and rating years, and verify adapter output.
The corresponding worlds and production boundaries differ.

### 1,000-player ATP calendar cases

The local comparison used two existing pytest cases on the control SHA.
Both start in 1955 under a 52-week Earth calendar. Preview validates ages,
unique players, historical population weights and rating fallback, then
compares a second database dump with the first. Adoption confirms the
world, verifies the real Saved hash and opens another server against the
same private database.

| Diagnostic | Helper | Wall s | CPU s | HTTP observations |
|---|---:|---:|---:|---:|
| ATP preview | `_world` | 83.57 | 81.19 | 0 |
| ATP preview | `_dump` | 1.32 | 1.26 | 0 |
| ATP preview | `_dump` | 1.64 | 1.59 | 0 |
| ATP adoption | `_world` | 90.25 | 88.45 | 0 |
| ATP adoption | `request` | 10.45 | 10.28 | 1 |
| ATP adoption | `review` | 41.14 | 40.41 | 1 |
| ATP adoption | `confirm` | 61.55 | 60.56 | 1 |

After the two `_world` preparations, world ID, returned
fingerprint and the cross-process table digest all matched in these fixed-ID
processes. This identifies an input worth testing separately. Fixed-ID
agreement cannot prove that two ordinary-ID cases may reuse an input.
Production sharing would also require measuring fresh backups and copies
and preserving independent restart and mutation checks.
The cases run under different modules. Keep both and measure against any
separate fixture work before considering an additional change.

[The knockout contract matrix](closure-contracts.json) identifies 10 exact
node IDs, 17 source blobs, their run clocks and separate mutation checks.
These five modules exercise successive calendar checkpoint schemas on the
Gen I persistence path. All use the population fixture with eight players,
seed 802, an opening knockout with seed 833 and W2 preparation with seed 431.
The table reports pytest phase totals at the exact #2192 merge tree. Mutation
counts cover the forged payload loop for each width, independently of HTTP
rejections, Restore checks and the rollback injection.

| Checkpoint | Follow-up | Forged payload cases per width | Restore points per width | W52 s | W80 s |
|---|---|---:|---:|---:|---:|
| v4 | Four entrants, unscored, rollback injection | 4 | 2 | 141.24 | 102.59 |
| v5 | Four entrants, explicit awards | 5 | 2 | 116.43 | 117.81 |
| v6 | Eight entrants, unscored, bracket and no awards | 4 | 2 | 222.58 | 204.80 |
| v7 | Eight entrants, explicit awards and seven replays | 6 | 3 | 218.52 | 239.02 |
| v8 | Saved result closure, later exhibition and W3 | 5 | 4 | 460.82 | 519.67 |

Both v7 and v8 use the same scored eight-player command. The first rejects
invalid award policy and verifies all seven exact replays before and after
restart. The second rejects early closure, command collisions and corrupt
closure evidence, then checks the later exhibition against that predecessor.
It also compares the complete original opening match payload after Save.
Keep both scenarios and the original evidence for each.

Two expensive modules have similar-looking setup calls with different inputs.
`test_atp_next_gen_edition.py` starts with week offsets 48 and 43. One case
imports an unranked Next Gen draw, the other the ranked Finals. Both play
fifteen real matches, reopen and compare standings. Their missing-Saved-source
and point checks also differ. `test_single_tournament_saved_revision_fork.py`
either removes Week 2, keeps it, schedules a parallel tournament, or schedules
a parallel tournament and keeps Week 2. These four source configurations
diverge before the Run exists. Preserve all six original setups.

The two-module setup in [#2190](https://github.com/Jasmetk0/squash-tour-beta/pull/2190)
at `3bb106e5b532c523732a19bfd5595958f058288e` targets the eight-player
unscored and four-player scored follow-ups. The 2030 calendar also appears
in the eight-player scored follow-up and the closure. Putting the closure
module beside both #2190 consumers would combine 980.49, 427.38 and 234.24
seconds of historical pytest work in a single shard before fixture savings.
The separate four-player unscored scenario uses 2100 for width 80. The
corresponding 2030 seed cannot represent that clock. No further grouping
or W2 sharing is proposed here.

The Saved v2 HTTP module's `built` fixture took 210.87, 164.39 and 144.88
seconds. It constructs both storage formats with matching IDs, verifies
hashes and compares logical payloads and public responses. The two
`before_first_entry` preparations also represent different storage formats.
Long-lineage, recovery, corruption and archive sources are independent.
A second setup in another shard for the same W52 global-slot source is a
scheduling opportunity. `prepared_slots` delegates to `prepared_slots_w52`
for the default width. Their telemetry intervals overlap. Adding both
would double count the same work. Arbitrary external databases, another
calendar and the Saved v2 source have distinct contracts.

The [session totals](verification.json) use only `prepared_slots_w52`.
Twelve of the 17 archives recorded two paid W52 setups on separate shards.
The smaller setup in each of those 12 runs lasted 33.0646 to 45.9972 s
with median 35.1892 s. Their sum was 441.0234 s, or 7.35 minutes of past
pytest work. Five runs recorded a single W52 setup, four on #2216 and
one on #2217. This comparison describes observed work under different
checkouts. It cannot establish a causal change to future job cost.

Two direct calls to a test function explain an overlap invisible to
node-ID comparison. `test_native_runtime_canonical_single_pass.py` runs the
W52 worker and checks at least 100 runtime loads plus nine paired parser
comparisons. `test_native_terminal_tournament_index.py` runs the seven-week
worker and checks terminal projection equivalence. The independent
`prealpha-native-full-simulation.yml` calendar jobs run unwrapped scenarios
using their own dependency installation and preserve SQLite evidence.
Keep all three contexts.

## Measurement protocol

Use two clean checkouts and the hash-locked Fast CI Linux Python environment.
Point `A` at the control checkout and `B` at the lifetime experiment. Set
`PYTHON` and `TOOLS` to absolute paths for the interpreter and this directory.
Begin in a trusted working directory outside the checkouts. Each invocation
uses a fresh process. Earth profiling used CPU 0. Closure layout trials used CPU 2.
Each series ran serially. Other work used the remaining CPU budget on
the shared Linux machine, with a four-CPU cgroup limit and 16 GiB of RAM.
Substitute available CPUs consistently. Check free disk and memory before
each job. The FIFA backups are disposable private SQLite files of roughly
one GB each. Keep them out of source control.

For a read-only check of the retained bundle, first obtain both pinned Git
objects. From the clean control checkout, run
`PYTHONPATH=src:. "$PYTHON" -B "$TOOLS/review_bundle.py"`.
The [review script](review_bundle.py) verifies the file hashes, source
controls, W52 setup observations, closure layouts, full body digests, process
proofs and per-request aggregates. The trusted Git commit anchors the
file manifest. This check cannot replace a fresh acceptance run.

```bash
set -eu
umask 077
base=642e209574408af660c8c44713e6e6133812aad9
trial=673ee8a950fe8da3b01de5cf6e1dff606ac16293
OUT=$(mktemp -d "$(pwd -P)/earth-measurements.XXXXXXXX")
mkdir "$OUT/tmp"
export PYTHONPATH=src:. PYTHONHASHSEED=0 TMPDIR="$OUT/tmp"
run_python() { taskset -c 0 "$PYTHON" "$@"; }

cd "$A"
run_python "$TOOLS/source_checks.py" "$TOOLS"
run_python "$TOOLS/workspace_controls.py" "$OUT"
run_python "$TOOLS/calendar_path.py" "$base" "$OUT"
run_python "$TOOLS/storage_checks.py" "$OUT/seed-check-a.json"
run_python "$TOOLS/response_checks.py" "$OUT/response-checks.json"
cd "$B"
run_python "$TOOLS/storage_checks.py" "$OUT/seed-check-b.json"
for arm in a1 b1 b2 a2; do
    case "$arm" in
        a*) cd "$A" && pin="$base" ;;
        b*) cd "$B" && pin="$trial" ;;
    esac
    run_python "$TOOLS/aligned.py" "fifa-$arm" "$pin" "$OUT"
    if [ "$arm" = b2 ]; then
        run_python "$TOOLS/cold.py" "$OUT/fifa-b2" "$OUT/cold-b2"
        run_python "$TOOLS/branch_draws.py" inspect "$OUT/fifa-b2" "$OUT/draws-b2.json"
        run_python "$TOOLS/save_clocks.py" "$OUT" b2 "$OUT/clocks-b2.json"
    fi
done
if run_python "$TOOLS/compare.py" "$base" "$trial" "$OUT" "$OUT/fifa-pair.json"
then
    echo "Unexpected exact match. Investigate the changed behavior."
    exit 1
fi

cd "$A"
run_python "$TOOLS/cold.py" "$OUT/fifa-a2" "$OUT/cold-a2"
run_python "$TOOLS/branch_draws.py" inspect "$OUT/fifa-a2" "$OUT/draws-a2.json"
run_python "$TOOLS/branch_draws.py" compare "$OUT" "$OUT/branch-draws.json"
run_python "$TOOLS/save_clocks.py" "$OUT" a2 "$OUT/clocks-a2.json"
run_python "$TOOLS/history_clocks.py" extract "$OUT" "$OUT/private-history.json"
run_python "$TOOLS/explain_saves.py" classify "$OUT" "$base" "$trial" "$OUT/aligned-rejection.json" "$OUT/pair-controls.json"
for test_case in fifa-sample w52 w80 atp_preview atp_adopt; do
    run_python "$TOOLS/aligned.py" "$test_case" "$base" "$OUT"
done
run_python "$TOOLS/save_clocks.py" "$OUT" a2 "$OUT/clocks-sample.json" --include-sample
run_python "$TOOLS/history_clocks.py" report "$OUT" "$OUT/private-history.json" --include-sample --output "$OUT/history-clocks.json"
run_python "$TOOLS/explain_saves.py" summarize "$OUT" "$OUT/summary"

run_layout() { taskset -c 2 "$PYTHON" "$@"; }
mkdir "$OUT/closure-layouts"
for layout in pair 52 80; do
    run_layout "$TOOLS/closure.py" "$layout" "$OUT/closure-layouts/stock-$layout"
done
for layout in 80 52 pair; do
    run_layout "$TOOLS/closure.py" "$layout" "$OUT/closure-layouts/fixed-$layout" --fixed-ids
done
run_layout "$TOOLS/closure_variance.py" "$OUT/closure-layouts" "$OUT/layout-observations"
run_layout "$TOOLS/closure_compare.py" "$OUT/closure-layouts" "$OUT/layout-summary"
```

The corrected comparison requires all four `aligned.py` arms to share the
same parent directory. A different parent produces different calendar
identities across separate studies. For disk capacity the additional B2
process ran between B2 and A2 and the A2 process after A2. Both are excluded
from the timed ABBA arms. The branch replay uses only a sealed copy. The
commands above run it after the corresponding process. In the study, the
read-only checks overlapped the failed B2 continuation and finished before
the retry. They ran before the A2 continuation. The A2 backup was retained for the independent sample
comparison. Each backup remained read-only throughout.

The separate history metadata extraction used the sealed A2 backup on
CPU 2 at nice 16. It took 6.831 CPU seconds across a 359.678 s interval
overlapping the A2 continuation on CPU 0 and fixed-ID W52 case on CPU 2.
An earlier algorithm check against 12 artificial metadata rows in a
disposable SQLite file used 3.259 CPU seconds during fixed-ID W80.
The commands above run the main diagnostics in sequence to avoid
additional contention.

[The clock audit](explain_saves.py) independently requires the original
comparison to fail with the documented error. It checks the archived
digests against each reconstruction and exercises the report controls
using temporary copies. The review tables add per-operation grouping to
its output. To diagnose the first rejected series only,
the original [measure.py](measure.py) command was
`measure.py fifa "$OUT/fifa-$arm" --fixed-ids`, also passing `--keep-seed`
on B2 and A2. Use a separate output directory for that experiment.
[unaligned.py](unaligned.py) reports mismatches without calculating savings.

[closure.py](closure.py) invokes pytest with either the complete unmodified
two-case module or one exact node. The ordinary-ID mode only captures selection
and private database locations. The fixed-ID mode resets the technical ID
sequence for each width. It checks the full history and four checkpoint
bookmarks, then compares every receipt, table and sporting record across layouts.
In ordinary-ID mode, each projection must refer to its own checkpoint,
each award to its tournament and each player effect to the complete result.
The diagnostic compares the remaining projection, award and effect values.

[Growth verification](growth.py) checks the player hashes signed by each
of the two weekly advances against the actual preceding and succeeding
Saved records. It reconstructs the BLAKE2b draw for each observed attribute
change, using completed-week data only. A draw by itself cannot establish
age or potential eligibility. [The observation report](closure_variance.py)
retains the fixed-ID checks and records differences between independent
inputs. [Strict comparison](closure_compare.py) fails when a width produces
different sporting results. Keep this final error visible even if all six
pytest processes were successful.

The continuation match anchor signs the Saved HEAD. Changing its technical
ID also changes chained hashes for rallies, timeline events and stamina
transitions. [match_links.py](match_links.py) validates each full match
and requires an exact model round trip. The analyzer separately damages four
links in detached copies of the post-closure exhibition and requires
validation to reject each change. It maps only the verified original hashes and their
links to the corresponding event positions before comparing the complete
result structure. Full raw hashes of every receipt, match and result are
retained separately. Fixed-ID comparisons require those raw hashes to match.
The test still carries out all of its own production validations.

The two large Earth full-stack smoke cases were not repeated
against the experiment. The strict comparison already failed and no
activation is proposed. The ATP calendar preview and adoption measurements
above exercise separate tests on the control. They cannot certify the
experiment against the shared full-stack helpers.

[aligned.py](aligned.py) uses the original measurement hooks, real pytest
collection and existing telemetry.
HTTP durations include the caller’s body decoding. Stage timers enclose HTTP
calls. Their intervals overlap. Pytest totals cover the complete invocation
through teardown and exclude the subsequent evidence extraction and backup.
CPU is process time. Peak RSS is Linux `VmHWM` in KiB. I/O counters report
`/proc/self/io` deltas. A filesystem cache hit may produce zero `read_bytes`.
All results describe local work on a shared host. They give no direct measurement
of hosted runner cost, queueing or whole-workflow elapsed time.

[Host counters](host-windows.json) were read around each of the 17 aligned
and closure invocations. Their outer intervals include the corresponding
driver’s startup and evidence extraction, with backups on A2 and B2.
CPU usage in these intervals is `cpu.stat` usage in seconds divided by
elapsed seconds for **all** work in the shared cgroup. Throttling is the
fraction of quota periods with throttling. It cannot be converted to
single-job wait time. The cgroup recorded no OOM kills in these intervals.
Earlier pilot launches lacked a complete counter series.

| Arm | UTC start | Outer elapsed s | Mean CPUs used by group | Periods throttled |
|---|---:|---:|---:|---:|
| A1 | 2026-12-15 03:17:53 | 1604.43 | 4.000 | 99.95% |
| B1 | 2026-12-15 03:44:37 | 1737.29 | 3.999 | 98.75% |
| B2 | 2026-12-15 04:13:35 | 1733.48 | 3.995 | 88.43% |
| A2 | 2026-12-15 05:06:03 | 1587.73 | 3.999 | 98.50% |

The fixed-ID mode follows the pairing convention in
`scripts/profile_native_week_ab.py`. Only the API technical ID factory
`deps.uuid4` receives a deterministic sequence during each measured test.
The sports inputs, calendar, random seeds, data and engine remain unchanged.
The strict audit compares the exact path, query and helper arguments without
the ephemeral server port, every status, available top-level fingerprints,
week and revision IDs, response-body hashes and row hashes for every
populated SQLite table. It retains all 57 real response digests. For the
history response alone, cross-run comparison uses canonical JSON excluding
the server-generated `created_at` values on each entry. This is the one
clock exclusion in HTTP responses. Each observed timestamp must match its
Saved row within the same run.
Across independent SQLite copies the row comparison excludes only `created_at` on
the Saved revisions, checkpoints and audit events, and `updated_at` on working
drafts. It includes these fields within every check for changes to a branch.
A branch audit covers tables with both `run_id` and `branch_id`. Global
tables are included in the complete snapshots. Stage indices are zero-based
and end-exclusive in the original sequence including startup retries. The
fixed-path report gives the retry indices separately. The successful request
groups use zero-based indices after removing those retries.

The sampled modes enable [observe.py](observe.py) in separate diagnostic passes.
It calls each original method, accumulates inclusive thread CPU times,
counts SQLAlchemy cursor executions and hashes the serialized payloads of
already-loaded Saved rows with at least one million characters. It also
samples Python call stacks at a nominal 25 ms cadence. Both stack
frequencies and method totals overlap. Background server activity in the same process
may contribute during each request. A long operation holding the GIL may
suppress samples. Payload hashing adds overhead, including to outer methods.
These measurements locate repeated production work. They cannot establish
that skipping any particular validation would be safe.

Run [cold.py](cold.py) only on the synthetic output of a successful
`aligned.py fifa-b2` or `aligned.py fifa-a2` execution from the same clean checkout. The
script verifies the seed before creating a private database. All writes,
including the deliberate corruption, are confined to that database. The
original backup is checked again on exit. The [existing helper tests](helpers.json)
passed on both exact SHAs, with 59 pytest cases per checkout. They include
rejection of the wrong source hash, WAL sidecars, existing targets and dangling
links, and preservation of the untouched source after writing to a private copy.

## Safety and scope

The trial releases only decoded test responses after their final use. The
test helpers are private to this module. No additional runtime, service,
dependency, schema, product rule, sports data or distribution is introduced.
The study exercised existing project fixtures in isolated directories. Only
metrics, synthetic identifiers, hashes and diagnostic code are retained.
Keep all generated databases private. This is internal engineering evidence.
The [external-release gate](../../../PRODUCT_RELEASE_COMPLIANCE_GATE.md) and
[pre-alpha policy](../../../PRE_ALPHA_TEST_POLICY.md) still apply.
The owner decides integration and release. Historical compatibility,
rollbacks, full Earth acceptance, Windows measurements and the independent
Gen II release gate remain outside this result.
