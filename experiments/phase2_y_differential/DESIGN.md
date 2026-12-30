# Contracts and implementation boundaries

## What is new

The existing cross-Run helper in `tests/support/cross_run_compare.py` supplies
comparison coordinates and a database snapshot. HTTP slot-order tests already
establish batch versus reversed match equivalence. Saved v3 and legacy RNG
tests already cover identity-sensitive proofs, Replay and archived history.
Worker, native arithmetic and slot byte tests own their respective low-level
contracts. Keep running those independently. Y adds a bounded cross-commit
driver with exact intermediate comparisons, independent checks, reduction
and operation timing for one supported service boundary.

The current tree's Master v90 §§6.6, 17.4, 31.18, 31.41, the owner decisions
in #2476 and the constitution §§11.2 and 12.2 constrain interpretation.
The original suite and `docs/PRE_ALPHA_TEST_POLICY.md` own release coverage.
In particular, deterministic operation equivalence assumes the same effective
configuration and compatible engine model. **UNCERTAIN** covers unapproved rule
changes, new historical mappings, arbitrary identity conversions and calibration.
Y has no oracle for them. Do not treat equality as correctness, or a differential
FAIL as automatic proof that B is wrong.

## From scenario to evidence

1. `scenario.py` has a closed JSON grammar, generator and transition validator.
   The case fixes schema version 1, generation seed, W52 or W61, initial
   population 8–24, weekly RNG and 1–80 operations. Offsets are 1 and 37,
   start year 2030, horizon two seasons. The generator seed controls its
   own local stream. Persist the generated JSON when comparing across Python
   versions. The existing fixture supplies tournament seed 891. The existing
   command helper supplies seed 231. The negative command control overrides
   it to 232. No ambient random generator decides sport.
2. `build.py` reads allowlisted paths from exact Git object IDs with
   `git archive`. The output is disposable. Each build has its own source
   directory, including the matching test helpers and fictional FAX inputs.
   No migrations, compiled engine files, user stores, Git checkout or external
   downloads. System Python libraries are selected explicitly in a fresh
   interpreter. Only trusted, locally reviewed refs are in scope. This is
   process isolation for deterministic testing, not a sandbox for hostile code.
3. `supervisor.py` and `winjob.py` contain the interpreter and descendants.
   Windows starts suspended, assigns a kill-on-close Job, then resumes.
   POSIX uses a fresh process group. Cancel, time, disk, nonzero exits and
   surviving children are distinct evidence. Each leg has a private cwd,
   TEMP, SQLite file and trace. The controller removes its own temporary
   tree on ordinary exit, error and handled cancellation. A hard host loss
   may leave an ignored run directory. The tool never sweeps arbitrary paths.
4. `cup.py` reuses NativeScenario, RankedMain and the native creation
   preview/confirmation API. `worker.py` configures L5 before importing
   `tests.support.gen2_legacy_rng`, uses its Preview/Execute command helper,
   then explicitly saves a child after each sporting command.
   The required order is create, schedule, week2, week3, submit, approve,
   draw, semis, final, confirm, publish. Prefixes are allowed. Entry requires
   four actual Turn Pro players. Lack of eligible players is UNSUPPORTED.
   A fork can follow week2. Restoring the draw after the final permits a
   second playing of the two rounds. Counts are cumulative work, including
   discarded futures. The parent pointer must stay unchanged.
5. The commands read, reopen, reject-save, reject-restore, restart and audit
   can be inserted at clean checkpoints. Reopen closes and opens the store
   and runtime. Restart verifies the exact current head, checkpoint, tour
   and match content from a new off-profile process. Audit reuses the
   independent unanchored read-only Replay helper, checking the exact steps,
   head, lineage and SQLite integrity. A negative command must produce the
   specified ValueError, no changes to SQLite total_changes and an unchanged
   sporting identity. The independent `oracle.py` reconstructs v6 scoring,
   Yes Let, game boundaries and match retirement, checks participation, slot
   source, advancement, linked timeline and stamina continuity and the fixed
   100/60/30/30 fixture awards. Other scoring schemas remain unsupported.
6. Each leg writes its trace and timing samples separately. The supervisor
   retains a bounded 4 KiB process log tail. Reported command samples cover
   Preview/Execute/Save together for a sporting operation. A capture follows
   the command, so its CPU and I/O can warm a later read. This tool cannot
   establish uninstrumented engine throughput.

## Matching policy

The allowable differences are exclusively outside the sporting payload.

| Separate metadata | Reason |
| --- | --- |
| Engine SHA, tree, selected profile, process IDs, environment | Independent builds and processes are the experimental factors. |
| Temporary file location, SQLite file length, log tail | Physical execution context and diagnostics do not identify a Saved revision. |
| CPU, wall, sampled memory, I/O, capture sizes | These are measurements. Their names inside the payload have no exemption. |

There is **no identity map**. Both builds must reproduce the same Run, Branch
and revision IDs. The transcript includes complete match DTOs, ordered match IDs,
all rally, timeline and stamina events, public RNG evidence including rally
seeds, players, ranking, active state (including draw), reply, header,
checkpoint, tour and Saved root. It does not expose every internal RNG call.
Raw model serialization hashes compare the same retrieval phase on A and B.
Across active and archived retrievals the oracle uses exact canonical JSON of
the full value. Only object key order is immaterial. List order, Unicode,
float precision, numeric types, sign of zero and null versus absent are retained.
This distinction was verified after observing a different map insertion order
in sets_won. There is no ignore list inside sport.

`compare.py` reads one operation at a time (32 MiB maximum per encoded frame,
then fail closed). An equal pair needs one canonical decode because every byte
is identical. Different pairs require two. The decoder rejects duplicate keys,
unexpected shape and noncanonical values. A terminal seal binds scenario,
count and stream. A corrupt or missing tail invalidates even an earlier apparent
failure. No last-state bisection is valid here. A transient mismatch can
disappear after Restore or the next operation. Sequential comparison retains
the earliest mismatch and continues checking the tail. A seal detects accidental
corruption and is not a signature from a trusted third party.

## Reduction and diagnostics

`shrink.py` deterministically removes chunks down to individual commands, then
tries smaller populations. A valid dependency chain is mandatory. A fixed
calendar, time offset, generator seed, single required edition, draw capacity
and RNG contract are inputs. There is no legal subset of individual named
players in this generation request. Changing the population regenerates its
identities. Week width changes the world, so no rescaling or calendar conversion
is attempted. Partial reductions are labelled. The local SQLite cache is keyed
by full scenario, failure, build, dependency, execution and budget-limit context.
An unstable trial stops the search. A resumed result receives fresh source and
final confirmations. The result can be 1-minimal only for the implemented edits.

`performance.py` compares corresponding operations in AB then BA order.
A diagnostic flag requires both orders and minimum B wall above maximum A
wall times 1.25 plus 5 ms. This intentionally conservative heuristic is local
to Y and can miss smaller regressions. It cannot change any exit status.
Report the paired ratio range as descriptive uncertainty. At n=2 p95 is
the observed maximum. Fresh processes do not mean cold OS caches.

Windows hardware counters are Job process CPU and transfer bytes including
pipes, peak Job commit and a simultaneous sum of sampled process working sets
(shared pages can count twice). The sample interval target is 50 ms plus
measurement time. Transient peaks may be missed. Sampling time excludes
log-drain and instrumentation inside the worker. Counts include venv launchers.
Linux uses the existing process-tree sampler and waited-child CPU and block
accounting. Linux/other POSIX were not run on this Windows host. Trace writes reserve space for the terminal seal and stop before a frame
crosses the per-leg trace limit. Aggregate disk use is sampled across SQLite,
journals and output, so a transient overshoot is possible. There is no filesystem quota. Operation CPU excludes
separate child processes. Trace volume is observable. Engine-internal decoded
SQLite bytes are unavailable through the chosen service boundary and are not
estimated from trace length.
