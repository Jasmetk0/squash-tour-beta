# Phase II Y · Deterministic Engine Differential Laboratory

An offline developer tool for [#2491](https://github.com/Jasmetk0/squash-tour-beta/issues/2491).
Use a **trusted** local checkout of Y with Git history and an existing Python 3.11+
project development environment. The tested host and package versions are in
[RESULTS.md](RESULTS.md) and [manifest.json](manifest.json). No new dependencies.
Run from the root of the Y checkout. Keep the current checkout fixed during a job.

## Y2 · Windows measurement

See [results](Y2_RESULTS.md), [reproduction and status](Y2_RESUME.md),
[measured series](Y2_manifest.json) and the [short witness](Y2_witness.json).
The original Y results above apply to the preserved Y branch. Y2 adds
separate per-leg `--a-engine` and `--b-engine` choices. The default remains
`python`. `msvc` and the separate experimental `zig` option compile trusted
local code inside private archives. No installed module is selected.
Use only trusted commits and toolchains. The controller runs their build
and target code with your account's permissions.

## First run

```sh
python -B -m experiments.phase2_y_differential quick
python -B -m experiments.phase2_y_differential medium --b fast --pairs 2 --diff-bench --name profile
python -B -m experiments.phase2_y_differential replay --b fast --name replay
python -B -m experiments.phase2_y_differential medium --generate 7 --print-case
python -B -m experiments.phase2_y_differential medium --generate 7 --b-ref a67574fa6f28b89820ff3126b68d9f07d05cae7f --name cross
```

The last line exercises the parent of #2487. Both engine refs default to
`ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. Set `--a-ref` and `--b-ref` to
complete **local** commit IDs. There is no network fetch. A pinned build needs
the same Native Cup, L5, profile and support interfaces. `--a` and `--b`
accept `off` or `fast`. The examples above force Python fallback, set the legacy
slot-worker value to one and load no external compiled module. The fast profile may use helper processes.
Use an equivalent sporting and serialization contract on both sides. A difference
between intentionally different rule versions needs review, not a bug label.

The final JSON line gives the result and local report path. All generated
data live under `experiments/phase2_y_differential/work/` (ignored). One
`--name` per simultaneous invocation. Each report includes profile, build,
scenario, command, seeds, exit codes, process accounting, log tail, observed
heads, counts, timing distribution, first divergent JSON Pointer and values.
Indices in paths and operation positions start at zero. Large divergent
subtrees use bounded previews with length and SHA-256. Reports may contain
local paths in the command and error tail. Keep them private. Publish only
reviewed, path-free evidence. Generating new measurements will change timings.

| Exit | Result | Meaning |
| --- | --- | --- |
| 0 | PASS | Every planned pair completed, independent checks passed, exact equality held. |
| 1 | FAIL | Sporting invariant failed, observation differed, or a requested failure was reproduced. |
| 2 | NOT RUN | Initial on-disk status or requested native precondition unavailable. Argument syntax errors also exit 2. |
| 3 | UNSUPPORTED | Scenario, profile, local ref or supported domain precondition unavailable. |
| 4 | INFRA ERROR | Process crash, filesystem, budget or uncategorized execution error. |
| 5 | INCONCLUSIVE | Cancellation, timeout, malformed evidence, repeat drift or unstable search. |

A report created before an interrupted controller can remain NOT RUN. The
ordinary CLI never retries a failed leg. `--resume` reuses only complete,
sealed successful pairs with the same context and plan. It does not resume a
partial SQLite transaction. Drop the flag for fresh measurements. Do not mix
resumed and fresh measurements for performance claims.

## Find and reduce a difference

```sh
python -B -m experiments.phase2_y_differential medium --fault rng
python -B -m experiments.phase2_y_differential long --fault rng --shrink 24 --name reduce
```

Both commands are **expected to exit 1**. The first changes a copy of the
second rally seed after real simulation. The second repeatedly executes real,
separate pairs. Check `shrink.complete`, `stop_reason`, `signature`, `removed`
and `reproduce`. The latter is an argv array for the reduced JSON. Repeat
the shrink command to resume the same search cache. Initial, accepted and
final failures require two independent observations each. The budget counts
fresh pairs, including confirmation. Search can reproduce a failure while
leaving minimality unresolved. Trial results are logged to local
`attempts.jsonl`. Each trial may change inputs and identities, so the claim
is limited to the exact failure property. Never interpret a reduced run as
the original saved history.

Use `--fault command` to alter a real B input at the semifinals, or
`--fault reread --pairs 2` to measure six extra verified reopens of the
same Saved state at week 2. Other controls are `result`, `rally`, `order`,
`ranking`, `event`, `revision`, `normalization`, `incomplete`, `crash` and
`timeout`. A timeout control runs only to the per-leg limit. No control
modifies a production file.

## Scope of the evidence

Read [the design and limits](DESIGN.md), [measured results](RESULTS.md)
and [reproduction handoff](RESUME.md). These are small, synthetic service
and SQLite scenarios. No external release, CI, application install, sporting
policy, quality threshold or production data migration is part of this tool.
