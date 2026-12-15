# W2 follow-up knockout fixture

**[PROPOSAL] Keep the independent W2 setups on the integration branch.**
The #2190 replay allowed a WAL-only change to reach another consumer.
The guards below address this and restore a missing HTTP comparison.
Sharing still changes two contracts worth preserving. The first knockout
POST moves to a fresh server, and each calendar exercises only one initial
Saved history instead of two. This branch is an isolated experiment for
review. The [decision record](decision.json) links the evidence. CI policy
stays unchanged.

This test-only alternative covers two real Gen I HTTP and SQLite
follow-up modules on W52 and W80. The opening
match, weekly transition, tournament, replay, Save and Restore still use their
production routes. The shared input ends at a genuinely saved W2. The tests
continue to check the native sporting checkpoint, prepared awards and history.
They provide no L5 migration evidence. [Reproduction commands](REPRODUCE.md)
cover the exact pins, locked environment and probes.

## Source and history

| Role | Commit | How it was used |
| --- | --- | --- |
| A, control | `642e209574408af660c8c44713e6e6133812aad9` | Verified integration base, each test builds its own W2 |
| Original #2190 | `3bb106e5b532c523732a19bfd5595958f058288e` | Diff from `f87a401d3c399ce05a7054649ca3984274cba6cf` |
| C, replay | `9de931740fd814fa214ecda4016be149153db558` | Exact #2190 diff applied to A for diagnosis |
| B, intermediate guard | `7a1f0d48f614335065b6ffc6bba2b0a747928391` | Private backups and original receipt checks on C |
| F, final guard | `75a3bf5cca8f632a6e854685cbef2c09f2cdf906` | Independent closed-file fingerprint and immutable readback check on B |

The source diff SHA-256 was
`588c5063d3bf97fee8a37a4ab82b8bdc7dc9f44459f12256c3ad2b13879c3e5f`.
The scheduler setting of 16.636 seconds belongs to the original #2190
experiment. No new scheduler tuning or production changes were made here.
The [original paired run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49314765833/job/151741646810)
used earlier pins on a single hosted runner. Its [48 phase
records](prior_trial.json) all passed. The three fixture and test blobs on
`d533558ade77d9cb5ca2bee7f0c7ac1fbc593a71` match #2190 and C. The measured
change was 16.636 seconds per two-module pytest invocation, or 2.43%.
That job ran all four legs in 2,737 runner seconds, with two seconds
between job creation and start. The workflow elapsed time was 2,742
seconds. It set `BETA_ENGINE_MATCH_WORKERS=0`. The local series below
used the ordinary environment without that override.

[Previous CI](previous_ci.json) records the exact four node IDs and phases
after scanning all 13 shard artifacts in each of two Fast CI attempts.
[Run 49327686198](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49327686198)
on #2190 placed both modules in shard 4 and built one session fixture.
Their phases totaled 682.744 seconds.
[Run 49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552)
on #2192 used the control tree, split the modules across shards 5 and 8,
and measured 661.619 seconds. Their jobs waited 205 and 219 seconds between
creation and start. Different commits, placement, other cases and runner
loads make that pair unsuitable for estimating the fixture's effect.

### Separate historical instrumentation

[Native Sporting Context Profile](profile.json) instruments seven production
methods on the same unscored node. Each job executes one width in isolation.
There is no other W2 consumer to share its preparation. The last listed
[run 40769080306](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/40769080306)
on 28 October recorded four actual profiles. Its W52 baseline and candidate
took 278.871 and 253.142 seconds. W80 took 236.816 and 237.826 seconds.
Each pair used the same test blob across two different source commits.
The four jobs consumed 1,095 runner seconds with an aggregate eight seconds
from job creation to start. Workflow elapsed time was 306 seconds.
Inclusive method timings overlap. This is separate historical evidence.

All 54 runs returned on 15 December were PR events. The manual trigger
reads both checkout references from the absent PR object. That leaves
no explicit baseline or candidate pin. Treat such a dispatch as a
repeat at the selected ref unless its logs establish separate commits.
No manual savings are demonstrated. Only two service paths and the
workflow itself are watched. Changing a fixture alone need not trigger
this profile. Preserve it, check both actual checkout SHAs and compare
the real setup and server lifetime before interpreting paired times.

## Why preserve both checks

The unscored v6 test on A compares the later Save response to the original
opening Save response. C replaces the original response with a fresh
repository read. A malformed response can then escape this case if storage is
correct. Both guard versions preserve the HTTP component in immutable JSON,
compare it with the stored opening before reuse and compare the later Save with **both**
the opening response and the independent read on the clone.

[Contract evidence](contracts.json) gives source blobs, exact initial inputs,
negative cases, and suffix hashes. The scored four-player test is byte-identical
to A from command construction onward. The unscored eight-player suffix is
byte-identical after the two listed substitutions for the W2 revision and
the opening component. This comparison checks the command and recovery code.
The setup boundary needs additional validation.

A, B and F inspect W2 immediately after saving it. Both guards require exact
inspection equality on every reopened private database and check the
opening and W2 HEADs against their respective receipts. **The following
POST runs on a reopened server** for these two variants. On A it ran on the
same server that saved W2. The independent scored-eight v7 and unscored-four v4
tests both retain their opening receipt checks and same-server execution
of the shared `CalendarFollowupKnockoutService.simulate` transaction.
A widespread defect might still reach those checks. Neither exercises
the unscored-eight v6 contract. The unscored-four W80 case also starts
in 2100. The two affected modules keep their later restart, actual
replay and both Restores. ApiServer restarts here
are new server instances in the pytest process. They provide no
process-crash or operating-system restart guarantee.

## Why matching numerical seeds is insufficient

[The real A2 control](development.json) provides a counterexample to the
assumption that these W2 databases started with interchangeable player
inputs. Both W52 modules used eight identical opening player records and
the same policy and numerical seed. The two opening checkpoints matched
after excluding just `source_saved_head` and `source_knockout_fingerprint`.
Those fields matter. The initial world Save obtains a fresh revision UUID.
The opening knockout records that identity, and the checkpoint fingerprint
covers both fields. The annual development calculation includes the
fingerprint in each attribute draw.

| W52 control, P-2030-GER-0004 | Opening Flair | Draw modulo 520,000 | Threshold | W2 Flair |
| --- | ---: | ---: | ---: | ---: |
| Unscored eight | 88 | 443 | 1,098 | 89 |
| Scored four | 88 | 116,294 | 1,098 | 88 |

These are synthetic players from a real test. The difference already
exists before either follow-up tournament. We independently reproduced the
developed and recovered player hashes and both BLAKE2b draws. To check the
draws without a checkout, run this inside the diagnostics directory.

```bash
python - <<'PY'
from hashlib import blake2b
import json
from pathlib import Path

for case in json.loads(Path("development.json").read_text())["observations"].values():
    digest = blake2b(case["hash_input"].encode(), digest_size=8).digest()
    assert int.from_bytes(digest, "big") % case["modulus"] == case["roll"]
    assert case["week_2"] == case["week_1"] + int(case["roll"] < case["threshold"])
PY
```

A [controlled A → B → A replay](identity.json) isolated the cause on the
unmodified integration base. [The script](replay_identity.py) builds a
new real API server and a fresh SQLite database for each leg. It supplies
the two recorded UUIDs through the normal API identity formatter, fixing
the other five generated IDs. Only the ID for the initial-world revision
at sequence 3 differs. All three first Saved payloads matched byte for
byte across the two variants. The opening and W2 payloads at sequences
4 and 5 then differed. W2 Flair followed 89 → 88 → 89. Repeating the
first UUID reproduced all five payload hashes and the full inspection
hash. Both original development and recovery digests matched. The probe
runs only through W2, before the follow-up command, and carries no timing
claim.

The two Saved inputs are distinct. This observation leaves deterministic
replay of the same snapshot intact. It does show that a single W2 snapshot
per calendar narrows input diversity. Main Work can assess whether future
development should depend on technical persistence IDs. Any change would
require an explicit compatibility and historical replay decision. No
simulation rule or historical revision changed in this experiment.

## Isolation and failure handling

Each attempt gets a unique disposable directory. Failed preparation
publishes no seed and leaves the destination unused. Setup releases the
SQLAlchemy pool. A read-only SQLite connection makes a consistent online
backup including committed WAL pages. A quick check and a sidecar check
precede freezing the closed backup as bytes. The session only keeps that
image, SHA-256, immutable receipt data and the cache key. The key combines
the full Run calendar with effective Saved format. The actual format row
is checked before publication.

A clone requires exclusive creation, no existing journal, WAL or SHM, and
a SHA-256 readback. The session verifies the seed before cloning and again
during teardown. A failed private write may leave its own damaged file for
inspection. Retry that write to a **fresh** destination. Existing paths,
links, externally supplied databases and user history are never overwritten.
The first five small `pr_critical` cases in
`tests/api/test_followup_week_two_seed.py` exercise live WAL-only metadata,
private writes, backup interruption, damaged snapshots and copies,
destination collisions, competing writers and failure of a parallel consumer.

A later independent review found a gap in B. It pinned the hash of the
bytes it just read. A corrupted read could therefore certify itself after
the on-disk database passed SQLite checks. F uses `file_digest` on the closed
backup first, reads the cache image separately, rechecks sidecars and verifies
the immutable bytes against that independent digest **before publication**.
A sixth critical test exercises this read boundary. Both direct and independent
[readback probes](capture.json) reproduced header damage, truncation and
substitution of a different valid SQLite image on B. F rejected all three,
an interrupted read and a mutable image. A clean capture and retry passed.
The reviewer also checked eight destination collision and alias cases.

## Fault probes

[Fault results](faults.json) include exact pins, injected conditions, phase
outcomes and resource counters. All corruption was confined to disposable
local data or to the decoded response in the test process.

On the W52 unscored-eight case, [the mutation probe](probe_opening.py)
changed one decoded `calendar_standalone_match` immediately after a
successful opening Save. The database remained correct. A failed at the
original comparison against that response. The #2190 replay C ran the
entire case successfully despite the fault, including both Restores
and all three pytest phases in 469.87 pytest seconds. B and F both
detected it at the new receipt-to-storage assertion. This proves the
specific lost check on the replayed case. No other case received the
fault in these runs.

| Probe | Replay C | Guarded B and F |
| --- | --- | --- |
| Stop just before the W2 Save | Live DB and sidecars remained. Retry raised `RunIdentityConflictError`. | Both a normal exception and a keyboard interrupt left no files. The same destination succeeded on retry. |
| Write `user_version=121` to a private copy | Next clone remained at 0 | Next clone remained at 0 |
| Change only the requested storage format between W52 consumers | v1 → v1 → v1 | v1 → `saved_v2.rope.1` → v1 |
| Commit `user_version=122` through a 4,152-byte WAL at the previous seed location | The actual cached seed's main SHA-256 stayed fixed while the next clone read 122. Teardown accepted it. | There was no cached file. A decoy at the old location read 122 while the next clone still read 0. |

The W52 image contains 9,994,240 bytes. Each guard retains one image per
calendar and storage format in **each pytest process**. There is no shared
writable path across workers. An additional synthetic test takes the SQLite
backup with a writer still open, captures a WAL-only value of 7 and keeps
that value after the writer changes it to 122. Both real guarded probes ran two
parallel HTTP consumers. One stopped after writing private metadata 123.
The other inspected the expected W2 and retained metadata 0. An independent
interpreter also opened a private W52 copy, checked the full W2 inspection
against the original and verified the stored revision hash.

## Neighboring session fixtures on the integration control

[All resolved consumers and probes](neighbors.json) start from the baseline
7,859-case default pytest collection. The separately invoked `tools/tests`
are outside this count. An independent fresh API-only collection
resolved the same consumers across all 1,438 API cases. The wider
collection contained no other resolved consumers. Review of all five
`getfixturevalue` calls in `tests` and `tools` found no additional entry
point. `ready_slots_v2` stops at the earlier `ready(52)` boundary and has
a separate use in the committed-text tests.

| Fixture | Consumers | Fresh input | Measured risk |
| --- | ---: | --- | --- |
| `storage_fault_seed` | 18 critical cases in 4 modules | W6 inline v1, fixed IDs, 13 revisions, compacted SQLite copy | A committed 4,152-byte WAL escaped the main-file hash at teardown. The real storage-health case consumed the changed copy and passed. |
| `prepared_slots_v2` | 40 smoke cases in 10 modules | W52 Saved v2 through W6, 19 revisions including 15 large entries | A 9,059,912-byte WAL was already attached after setup. The session has no final fingerprint check. A later committed change propagated to a private clone and the supplied override. |

In both experiments the first private write stayed isolated. We then
changed only `PRAGMA user_version` on a fresh disposable source with
the writer open. A later clone contained 122 while the previous clone
still contained 0. The main-file SHA-256 stayed fixed. SQLite quick checks
passed, as did the v2 lineage test on v2 data. The exercises demonstrate
a fixture integrity gap. They do not show loss or mutation of sporting
history. The two probes took 93.747 and 174.915 seconds locally and
include extra work. They are diagnostics, outside the paired benchmark.

A supplied W6 v1 source took precedence over a requested W80 calendar.
The v2 fixture also accepted that file. Its dedicated lineage case then
raised `SavedV2IntegrityError`. An invalid SQLite file reached the
consumer, which raised `DatabaseError`. Missing paths and directories
failed in setup. Empty input fell through to a genuine W52 v2 build.
The storage environment was restored after interruption and success.

Scanning all 13 shards of #2192 identified one `storage_fault_seed` setup
in shard 3. Its 33.493 seconds are included in 260.928 seconds of measured
phases across the 18 cases. None of the 40 smoke cases appeared there.
Future protection should use a consistent SQLite backup, verify its
identity independently, then give each consumer its own path. Preserve
`VACUUM` on the disk-full route, the original fault points, fixed
identity stream and coverage of external source overrides. An attached
WAL can hold valid committed pages. Rejecting all live WALs would discard
a working input. This review leaves both fixtures unchanged.

## Coverage and timing method

[Collection evidence](collection.json) compares fresh full `pr_critical`
collections using the repository planner, resolved fixture consumers and
the default 13 shards. The control had 5,159 distinct IDs, equal to the
archived #2192 selection. B retains every control ID in the same relative
order and adds exactly the five SQLite guards for 5,164 IDs. F adds one more
case for a total of 5,165. All three planned unions are disjoint and complete. The order of the four original cases and
their marker sets are the same. On this branch the two W2 modules move
from separate shards 5 and 8 to shard 4. The added unmarked planner test from
C runs in the separate preflight. The 68 local guard and focused CI cases
on B passed. F passed those 68 and the new readback test, with all 207
setup, call and teardown phases passing. The full matrix
was collected and planned only. No hosted guarded run or billing data is
available.

The [measurement launcher](measure.py) checks for clean worktrees, creates
a private TMPDIR per run and uses the existing PytestTelemetry plugin.
Each run gets a new Python process with its own API servers, SQLite files
and ordinary UUID generation. The calendar, generation settings, numerical
seeds, lockfile, installed versions and CPU affinity stay fixed. Commands
retain their real, run-specific preconditions and Saved IDs. No speed run
patches an engine function, response or clock. Linux `wait4` supplies CPU,
peak resident KiB and block I/O counters for the child process. The counters
depend on the filesystem cache. They cannot count logical SQLite operations.
Local wall minutes are elapsed seconds divided by 60, without a GitHub
queue, VM startup, dependency installation or artifact processing.

The first control attempt A1 recorded a 120-second HTTP transport timeout on
the first idempotent POST of the unscored W52 case at line 79. Several other
workloads were pinned to CPU 2 at the time. The three remaining cases passed.
The [first measurements](intermediate_benchmark.json) preserve that failed
attempt separately. The production request and timeout remained unchanged.

A2, B1 and B2 completed with four passes each. A cloud interruption left
only the first setup report on the next A attempt. That incomplete run has
no process counters or final pytest outcome. In A2 → B1 the guard increased
elapsed time by 16.577 seconds and CPU time by 10.018 seconds. B2 was faster
than A2. B lacked F's independent readback protection and there is no second
matched control in that cohort.

The [ordinary histories](intermediate_sport.json) came from the twelve
private databases from A2, B1 and B2. The first attempt to assert identical
sporting state across runs failed. [The refined comparison](compare_sport.py)
keeps different states, validates each full checkpoint hash, verifies the
development and recovery record hashes and checks that Restores at sequences
8 and 9 reproduce the correct earlier states. It compares all sets,
selected fields of every rally, winners and prepared point values. These
tournament projections matched within each of the four cases. For W52,
the recovered W2 population still had three different hashes across unscored
runs and two across scored runs. W80 had one recovered population hash per
case. Tournament projections omit the history-dependent log anchors and
the full stamina and timeline logs. Compare complete payloads only with
the same persistence inputs.

After recovery the environment recorded the same platform string, Python
and SQLite versions, installed package list, affinity and lock hash.
`pip check` passed. A fresh control started a separate series. The machine was
shared with other tasks. An early read-only comparison of prior results
also briefly shared CPU 2 during the first case of the new control. No
causal savings estimate follows from these wall times.

### Pool callback deprecation in both storage contexts

[Warning counts](pool_warnings.json) on the inline v1 path also name
the deprecated SQLAlchemy `PoolEvents.reset` signature. A3 and A4
reported 462 occurrences each. F1 and F2 each reported 402. The same
callback in `saved_v2_hooks.py` handles six pool events. Main Work can
review a dedicated three-argument reset adapter while preserving snapshot
invalidation on all boundaries. No production edit, suppressed warning
or speed attribution follows from the counts.

## Post-recovery measurements

[Four fresh processes](benchmark.json) ran on Linux, logical CPU 2 of a
shared host with a four-CPU quota. Each executed the same four node IDs
in ordinary order. All 16 cases passed, including 48 successful phases.

| Run | Wall s | CPU s | Pytest s | Peak KiB | Input blocks | Output blocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A3 | 1,187.062 | 985.667 | 1,184.463 | 1,049,416 | 29,848 | 898,368 |
| F1 | 1,212.674 | 969.729 | 1,210.015 | 1,066,040 | 24 | 1,047,464 |
| F2 | 1,269.900 | 1,010.107 | 1,267.020 | 1,043,040 | 11,544 | 1,018,208 |
| A4 | 1,374.724 | 1,084.929 | 1,372.016 | 1,052,176 | 28,984 | 898,672 |

F1 took 25.613 seconds longer than A3. F2 took 104.824 seconds less than
A4. Mean elapsed time went from 1,280.893 to 1,241.287 seconds, a difference
of 39.606 seconds or 3.09%. Mean CPU fell 4.38%, mean peak RSS rose 0.36%
and output block counts rose 14.95%. Local elapsed time differed by 0.660
minutes per invocation on average. No GitHub runner-minute or billing
reduction has been measured.

[Ordinary histories](sport.json) show the same tournament projection for
each role across these four runs. The unscored W52 and W80 brackets had
375 and 305 rallies respectively. Each scored case had 174 rallies and
prepared 30, 30, 60 and 100 points. Recovered W3 player hashes varied in
every role. Two additional controls reproduced the W2 sampling difference.

| Control | Player | Attribute | Start | Unscored W2 | Scored W2 |
| --- | --- | --- | ---: | ---: | ---: |
| A3 W52 | P-2030-GER-0002 | Toughness | 99 | 100 | 99 |
| A4 W80 | P-2030-GER-0003 | Backhand | 110 | 110 | 111 |

F1 and F2 each used one immutable W2 input per width. The opening and W2
IDs and payload hashes matched between consumers, as expected. All later
revision IDs remained independent. Physical isolation succeeds, while
the number of genuinely different starting histories falls.

## Controlled reverse-order comparison

[The controlled run](history.json) used a fresh interpreter per arm and
reversed both the module order and width order. Scored W80 and W52 ran
first, followed by unscored W80 and W52. A and F each passed all four
cases and all twelve phases. No sporting method changed. Only the UUID
source and observation wrappers differed from ordinary execution.
IDs are fixed per width through W2 and distinct per case afterwards.
A took 1,513.846 wall and 1,162.396 CPU seconds in this probe.
F took 1,571.237 wall and 1,082.749 CPU seconds. Both used a shared
machine, including intermittent competition for the same logical CPU.
These diagnostic runs serve as a control on histories and responses.
The results show what happens with the same histories. They cannot
establish that replacing two independent histories with one is safe.

[The capture](compare_history.py) compared 126 returned HTTP exchanges
from the first follow-up POST and 36 Saved rows. All method, path,
query, input, status and response digests matched across A and F. Every
raw `payload_json` hash matched. For comparison of complete SQL rows and
HTTP responses, the capture parses and replaces non-null `created_at`
insertion times. The [exchange records](exchanges.json) preserve the
common sequence. Each row gives method, path, query, input SHA-256, HTTP
status and normalized response SHA-256. Both arms produced the same
trace hash. Within each arm the API servers ran on threads. F changed the first POST from warm
to reopened for every node, even when used first in the pair.

[An independent enumeration](summarize_http.py) checks all 25 expected
exchanges per scored case and 38 per unscored case. Each recorded 422
and 409 before the valid command. The successful repeated requests
returned one consistent reply per node. Unscored cases repeated all
seven exact match replay reads across restart. Restore targeted sequences
5 and 7 for unscored and 6 and 7 for scored. All 22 same-count mutations
of private trace copies were rejected. These altered the negative
status, input, response, replay identity, order or Restore target. They
exercise the evidence checker. The separate opening mutation exercised
the original live test.

### Where the time goes

The figures below are seconds around real HTTP calls from the first
follow-up command onwards. They include the client, the API thread and
decoding, before diagnostic hashing. CPU is process time. Setup HTTP is
reported separately below.

| Operation | Calls per arm | A wall | A CPU | F wall | F CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Replay GET | 34 | 263.814 | 199.828 | 301.197 | 197.322 |
| Inspection GET | 28 | 254.232 | 194.350 | 267.824 | 183.988 |
| Restore POST | 8 | 219.971 | 164.986 | 229.840 | 160.113 |
| Save POST | 8 | 213.527 | 164.646 | 235.501 | 164.673 |
| Successful tournament POST | 18 | 212.071 | 160.194 | 218.241 | 150.176 |

All follow-up exchanges together consumed 1,296.368 and
1,387.287 wall seconds respectively. Setup HTTP took
144.404 seconds for 64 returns on A and
91.886 seconds for 40 on F.
These figures exclude direct repository operations, SQLite copies and
transport retries that raised before returning. No timing applies
outside this diagnostic run.

Of 18 successful tournament submissions per arm, four are first
executions and 14 check idempotency. On A, first executions took
51.050 seconds and
the retries took 161.021 seconds.
The retries cover four pending, four after saving the W2 event, two after
saving W3 and four after reopening. Their distinct persistence boundaries
make them poor candidates for removal.

For a deeper runtime profile, start at
`src/beta_engine/application/calendar_continuation_service.py`.
The inspected v5 and v6 histories use `replay` at line 271, checkpoint
verification and MatchEngine reconstruction. Inspection at line 114
uses `_context` and the original opening service. The previous
same-transaction duplicate context read is already gone. Retain each
real checkpoint, replay, negative response, Save and Restore. The
measurements identify expensive routes without isolating their inner
function costs.

## Separate module invocations

Only complete [standalone
checks](standalone_scope.json) carry a verdict. The controlled pair
and ordinary four-case processes remain separate evidence.

- W52 unscored standalone passed.
- W80 scored standalone deferred.

W52 scored and W80 unscored ran in the full sets only. Keep the integration branch unchanged.
