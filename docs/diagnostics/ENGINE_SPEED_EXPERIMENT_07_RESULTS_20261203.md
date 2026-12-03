# Experiment 07 — receipt authentication in private batches (DO NOT MERGE)

**Status: component prototype measured; production integration blocked/unproven.**
No changes to production code, existing workflows, shared branches or sporting rules.
Baseline source: be945627247998984b065050d9f473dd9bd172cd; initial experiment HEAD: 72997ab4d89a9e30dbb61cdc69805d671fe62623.
Measured prototype Git blob (git hash-object): 9eb5f895f8edd947f38c2bd569aa831252e44d43.

## Actual code path and architecture

Read AGENTS, Master v90 §§6.5, 6.6, 6.8, 8.1, 17.4 and PRE_ALPHA_TEST_POLICY.
NativeFullSimulationDriver._plan_step authenticates the existing child history;
_install_prepared_step reconciles it with actual post-write receipts (or
read_native_task_progress), after preparing one child from one SQLite snapshot.
The current driver explicitly returns native_manual_save_required after every
ordinary prepared child. A multi-child automatic Save is not authorized by
Master §8.1. No evidence that this authentication dominates total runtime; the
existing profile_native_full_simulation_step.py is the appropriate real
harness for establishing that fraction.

Hypothesis: within an exclusively owned, immutable append-only staging batch,
authenticate the prefix once, verify each new receipt, then independently
reauthenticate at the boundary. PrivateBatch owns encoded immutable bytes,
does not retain an external mutable prefix, rejects duplicate IDs and invalid
new receipts, and does not allow external prefix replacement. This is a
component prototype, not a patch to the production driver. It must not be used
to skip independent verification of database rows or across a Save, pause,
lease/source change, target, operator review or restart. A future real scheduler
could use the technique within one authorized slot/group, with the frozen
slot-start inputs and all existing atomicity and verification guards.
No change to the manual operator boundaries is proposed.

## Method

Linux x86_64, AMD EPYC 9V74, Python 3.13.5; same local container; sequential
fresh processes, A/B order AB, BA, AB per batch size, three repetitions each.
No network access to clone the repository. The exact two production function
bodies were retrieved from the pinned experiment branch and copied verbatim
into the standalone harness; the default harness mode extracts those functions
via AST from a checked-out source tree instead. Only the standalone mode was run.
No third-party dependencies. Seed 1987, 384 initial receipts plus 64 appended
synthetic receipts, with next-slot/transition labels (not real sporting actions).
Each pair does identical work with identical checkpoint counts (64, 4, 1
respectively). Explicit checkpoint means a miniature SQLite blob write, commit,
connection close/reopen and independent full receipt verification, NOT native
Run Save or an actual process restart. Scope includes all staging, hashing,
serialization and checkpoint work, excludes synthetic input generation,
negative tests and final comparison. Peak RSS is whole-process ru_maxrss,
not a measurement of native Run memory. Reopened data and all final rows were
compared with the deterministic fixture.

From repository root, fresh DB per process:
python scripts/experiments/engine_speed_07_receipt_batch.py --standalone --mode A --batch 16 --db /tmp/exp07-A-16-1.db
Repeat with B and batches 1/16/64, three reps, alternating order.
Omit --standalone to extract baseline functions from the checkout.

## Medians (wall and CPU seconds, RSS KiB)

| Batch | A wall | B wall | A CPU | B CPU | A RSS | B RSS | A/B wall |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | .879006 | 1.389154 | .803799 | 1.304201 | 102288 | 102668 | .633x |
| 16 | .199282 | .119651 | .190150 | .112828 | 102280 | 102540 | 1.666x |
| 64 | .160699 | .027353 | .157965 | .023996 | 101516 | 102284 | 5.875x |

All 18 runs had exactly the same final canonical SHA-256:
fd5eb6978d5203f2721bb8f18f06de7625595a614ff25fed9c80620ee4f66511.
Negative checks in every process passed: outside mutation cannot change private
prefix, corrupt appended receipt rejected, duplicate rejected, corrupt initial
history rejected. These are component tests, not integration evidence.

Raw measured wall/CPU/RSS in execution order (seconds, seconds, KiB):

batch,rep,mode,wall,cpu,rss
1,1,A,0.841810635,0.766798252,102404
1,1,B,1.398128722,1.322326680,102668
1,2,B,1.389153962,1.304200963,102668
1,2,A,0.883310094,0.803798660,102288
1,3,A,0.879005813,0.816995969,102148
1,3,B,1.336450004,1.250702415,102668
16,1,A,0.199281873,0.190149935,102284
16,1,B,0.119651448,0.112827539,102540
16,2,B,0.153434085,0.145691410,102540
16,2,A,0.189214453,0.182263695,102156
16,3,A,0.202204000,0.194828638,102280
16,3,B,0.117357688,0.111159409,102544
64,1,A,0.160737154,0.157964934,101516
64,1,B,0.036812918,0.033827619,102288
64,2,B,0.027352966,0.023995754,102280
64,2,A,0.160698916,0.158351850,101516
64,3,A,0.159468797,0.157013805,101520
64,3,B,0.025396638,0.022689349,102284

## Decision and limitations

Negative result for the present native Admin boundary: batch=1 is 58% slower.
For hypothetical authorized larger batches the component improves 40% / 83%
wall time, not total engine time. The candidate assumes private ownership and
uses a simplified receipt shape; it does not exercise sporting computation,
actual journal/parent hash-chain validation, source signatures, dependency
reviews, actual Week/Season Transition, real Save, engine restart, pause/lease
races or Viewer behavior. Synthetic transition labels do not establish any
transition correctness. The miniature database stores only these receipt rows.
The experiment therefore does NOT satisfy the full end-to-end first-round goal.

Do not merge or relax Save. To continue, first profile real global-slot
preparation and post-write authentication using
scripts/profile_native_full_simulation_step.py (short/global fixture, paired
immutable SQLite copies). Only if a material fraction is attributable to work
inside one legally authorized step, build a candidate with private staging
and retain independent pre-write/post-write verification; run the short
actual-match rollover acceptance with explicit Save and actual process restart,
plus source/lease/pause/target and corrupted-prefix negative checks and
byte-equal persisted sporting/audit history. No hosted runs dispatched here.
No speedup claimed for ordinary Admin today.
