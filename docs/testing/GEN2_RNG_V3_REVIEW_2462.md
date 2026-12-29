# Generation II RNG v3 review handoff · 26 December 2026

**Draft #2462 · HOLD.** Code revision `d4bb272cf95c3e6b05604147b27122becad6ee0d` on `codex/gen2-rng-v3-integration`, following `408e7899d8486c588d7a79331fc9db7600297138`. Evidence commit `033b6ee79827e0b8ca058efb4aa9cfa66171142a` precedes the quality follow-up below. Resolve the current PR tip and verify the checks on that exact SHA before a decision.

```sh
gh pr view 2462 --json headRefOid,baseRefName,isDraft,mergeable
gh pr checks 2462
git diff --exit-code cec2b2b3cf9fe2481915d3ed1e2c9a9d220fad2d -- tests/fixtures/gen2_legacy_rng
```

## Quality follow-up after 033b6ee79

On `033b6ee79827e0b8ca058efb4aa9cfa66171142a`, [changes](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51940606631/job/160590050637) reported 97 paths with both paths_complete and paths_classified true. [Fast CI Final](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51940606631/job/160597639865) passed. This resolves the original classification failure. CodeQL passed. [CodeScene](https://codescene.io/projects/88726/delta/results/9064265) flagged weight_power complexity and the argument count of the FAX completion check. SonarCloud passed with a warning about interrupted trial timing.

The follow-up separates the existing fixed-point allocation bounds from the input checks, validates ranking and calendar position separately from tournament results, and records timing in a finally block. No thresholds, gates or suppressions changed. Local Windows CPython 3.12.10 passed 57 focused tests with the existing Clang build, including the interrupted phase, synthetic rollover, and numerical cases. An additional comparison of 22,070 allocation inputs reproduced values and exceptions from 033b6ee79. The paired W61 Cup reproduced both stored digests and 68 Replay steps. The FAX prefix again failed full rollover acceptance as required. Check the subsequent GitHub results on the actual tip before review.

## Scope and evidence

Use the [integration manifest](GEN2_RNG_V3_INTEGRATION.md) and its pinned sources. At intake the remote base was `c0adda32e6f395b9d2a374657316fba438ca16db` (#2421). All three source PRs matched the manifest and were still open drafts. Their patches are consolidated by content, so they do **not** appear as Git ancestors. Only #2462 is a merge candidate. Keep #2453, #2457 and #2459 out of the merge queue. The owner can close them as superseded after acceptance. No source PR was modified.

The path comparison against the common base found all three #2453 files and all seven #2457 files, including byte-identical historical databases and manifests. The support driver and tests exercise both formats. Of 27 paths from #2459, 25 remain at their original locations. The arithmetic header moved into the production writer directory. The disposable eight-line writer shim was replaced by the real writer's checked API. The verification branch's opening and Fork coverage is present. Exercise the loader, API versions, known draws and failure paths before accepting this substitution.

For `408e7899d8486c588d7a79331fc9db7600297138` GitHub reported **29 passed, 33 skipped, 1 failed**. SonarCloud, CodeScene and CodeQL passed. Every [hybrid job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51933127111) passed, including the signed W52/W61 step on Ubuntu Linux x64 and ARM64 CPython 3.11.16 and Windows x64 CPython 3.12.10. These standard builds do not prove wide-integer Clang acceleration on Linux. All six critical shards and the backend aggregate passed. [Fast CI Final](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51933127067/job/160575330528) rejected five unclassified JSON paths. The fix adds exactly those paths and the new measurements to the critical backend filter in `.github/workflows/ci.yml`. No exemption or analysis suppression. Local selection tests passed 38 cases. Exercising the workflow scope script with the repository filter model classified all 97 paths and left a neighbouring unknown JSON unclassified. Verify the actual GitHub action again on the final tip.

On Windows x64 CPython 3.12.10 the local compiler was Zig 0.13 Clang (standalone O3 and loader O2). A reused binary was refused because the new checkout's line endings changed the source bytes. Rebuilding both modules with the [existing instructions](GEN2_RNG_V3_INTEGRATION.md#independent-reproduction) passed the loader check. No manifest was patched. Existing signedness and SQLAlchemy warnings remain.

Local final focused run **154 passed** with the compiled writer, standalone module, fallback, frozen histories, mixed-policy rejection, worker loss, observation keys, synthetic season rollover, retirement, Restore and independent Replay. Reproduce in the environment from the integration document with TEST_RNG_V3_COHORT, TEST_RNG_V3_INTEGRATION, TEST_RNG_V3_NATIVE, TEST_V3_MATH_FAST and TEST_RNG_V3_LOADER set to 1.

```sh
python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_v3_closure.py \
  tests/experiment_gen2/test_gen2_v3_acceptance_tools.py \
  tests/experiment_gen2/test_gen2_legacy_saved_rng.py \
  tests/experiment_gen2/test_gen2_sport_rng_v3.py \
  tests/experiment_gen2/test_gen2_v3_contracts.py \
  tests/core/test_portable_rng_v3.py \
  tests/core/test_numerics_v3.py \
  tests/core/test_rng_v3_loader.py \
  tests/core/test_rng_v3_numerics.py \
  tests/domain/test_sport_rng_v3.py \
  tests/experiment_gen2/test_gen2_match_workers.py::test_saved_stream_per_task_and_reused_preview \
  tests/experiment_gen2/test_gen2_match_workers.py::test_a_lost_child_is_replaced_by_this_process \
  tests/api/test_gen2_sport_rng_opening_identity.py \
  tests/tools/test_bench_fax_v03_native_runner.py::test_v3_one_portfolio_restarts_and_saves_next_season \
  tests/tools/test_bench_fax_v03_saved_counts.py
```

Earlier overlapping local groups included 59 passed with one optional skip before the final reduction optimization, plus 47 and 49 passed with one native-only skip respectively on Windows 3.12.16 and experimental fallback 3.13.6 during development. Do not treat those as final-tip certification. A supplementary path-safety test could not create a dangling symlink on Windows (WinError 1314). Its setup failed before the runner executed. No privilege, test, or safety rule changed.

Five short ranked Cup runs (two serial modes per clock plus W61 with two workers) matched the [previously pinned data](GEN2_RNG_V3_LOCAL_20261225.json) on sport, terminal player digest, 39 players, Replay counts, backend selection and matches handled by workers. W52 had 59 replayed commands, W61 had 68. The children took both semifinals. These are bounded tests on one machine. The verification matrix covers selected compiler/interpreter pairs. It cannot certify all platforms, numerical inputs, specialized tournament formats or process schedules.

## Performance and adversarial checks

A Python-only cProfile run of a two-week FAX prefix, including preview, creation and recovery, measured 26.97 s under instrumentation. JSON encoding used 2.88 s self time. Of the sporting functions, 7,518 calls to perception used 6.40 s inclusive, exact reductions 1.66 s inclusive, polynomial evaluation 0.62 s and two development/recovery calls 0.52 s inclusive. These times overlap. Most cost in this prefix is outside the weekly attribute rolls.

* `turn_pro_perception.py` retains one persistent group of normals per player stream (4,096 entries) and a separate typed weekly cache (16,384 entries). Keys retain the backend log callable so a recycled object ID cannot select old entries. The warm-cache test rejects a boolean and a float alias of week 1. Run IDs and names remain absent from v3 draw material.
* `numerics_v3.total` accumulates integers and exactly representable multiples of 2^-128 in integers. Scaling by a power of two does not round a finite binary64 result. The first fractional or overflowing scaled term resumes the original exact ratio algorithm with the accumulated prefix and remaining iterator. There is one final rounding. Tests compare against Fraction at every exponent from −1074 through 1023 and two neighbours, cancellation, subnormals, mixed counts, extremes and overflow. Nonfinite transforms fail closed. Extreme allocation powers avoid constructing unbounded integers when the correctly rounded result is already zero or known to overflow.
* Saved tests reject an unknown numerical version and the other valid arithmetic selection against the same recorded lifecycle. Historical v1 absence and v2 hashes are unchanged. No seed, coefficient, comparison threshold, fixture or rounding point was refreshed.

[Raw paired trials](results/gen2_rng_v3_2462.json) use CPython 3.12.10, Windows x64, PYTHONHASHSEED=0 and SQUASH_GEN2_NATIVE=0. Run `python -m tools.rng_v3.perception_trial` in fresh interpreters from this checkout, alternating PYTHONPATH between the absolute 408e7899d checkout's src directory and the candidate src directory, with the current repo root second. Six alternating pairs, then one separate pair with `--memory`. Each sample observes 256 players for eight weeks under the v3 stream and candidate math and hashes every observation. Same digest in all 14 runs.

| Median per arm | Prior wall / CPU ms | Candidate wall / CPU ms |
| --- | ---: | ---: |
| First week | 438.06 / 437.50 | 398.25 / 398.44 |
| Next seven weeks together | 571.37 / 578.12 | 441.30 / 437.50 |

Peak traced Python allocations fell from 4,466,582 to 2,174,342 bytes. This measures a player observation workload, including serialization, not whole-process RSS or full season speed. CPU timer granularity and background load limit precision.

## Calendar and future players

`native_cohorts.review_run_extension(store, season_count)` uses a separate read-only SQLite snapshot. It rejects drafts, missing pointers and inconsistent sources, verifies each Saved head and binds the sorted inventory, proposed calendar and validated epoch fingerprint. It regenerates the common source once. A concurrent database change during review invalidates the result. The W4 test covers a terminal and a lagging Branch, a later changed head, cold reopen, a third Fork, Restore across ancestry, an unsaved draft, Save and three independent root audits (7, 13 and 8 commands). The separate lifecycle probe admits the exact new rows only after the old horizon.

**No L5 publication.** The current native format binds `initial["top"]`, IDs, the package and root calendar to the live clock in `native_creation.validate_origin`. `native_cohorts.verify` authenticates the original source. Fork binds the exact ancestor components in `L5Store.authenticated_lineage`. Restore and `l5audit.replay_range` reproduce the target components and summary. A calendar or source edit would break these contracts on reopen or restore. The existing production all-Branch Save uses different persistence. No signed L5 extension revision or Replay operation exists. The reviewed proposal grants no write authority. There is no evidence of post-extension Saved Replay.

A separate versioned L5 change must retain the origin clock, support successive epoch prefixes, recheck all heads, drafts and task state under one writer transaction, and commit all revisions, audit and receipt or none. Re-derive it in root Replay. Preserve the current horizon on a historical Fork/Restore without rewriting sporting history. Test concurrent new forks, stale previews, nested extensions, interrupted commits, completed tasks and reopening on both sides of the boundary. Keep explicit continuation and Save. No new sporting input is required to continue an already approved generator. For a career with no recorded catalog, adding intake would need a separate explicit selection. Do not infer a target from the trial values.

## Private reference acceptance

The available 4,016,104 KiB of RAM (3.83 GiB) and about 251 GiB free disk were checked before simulation. The [historical baseline](GEN2_FAX_FULL_SEASON_BASELINE_20261220.md) peaked at 9,617 MiB in the parent alone. Use a private machine with substantial free memory beyond that peak for workers, Restore and root Replay, with room for SQLite, WAL, backup and logs. A 32 GiB host with at least 20 GiB free memory and 15 GiB free disk is a planning recommendation, not a measured upper bound. Keep databases, backups and logs private.

Use a clean checkout, installed backend dependencies and the [loader environment](GEN2_RNG_V3_INTEGRATION.md#independent-reproduction). From the repository root use a new private directory outside the checkout in place of `../private-fax`. Keep the DB and its .meta.json together. The following example uses a POSIX shell and a checked build. Use `PYTHONPATH=src;.` on Windows with the CPython DLLs on PATH. Require successful exit after every command.

```sh
set -eu
export PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0
export SQUASH_GEN2_MAX_READERS=2 SQUASH_GEN2_MATCH_WORKERS=0
export SQUASH_GEN2_NATIVE=1 SQUASH_GEN2_CPP_CANONICAL=on SQUASH_GEN2_NATIVE_MATCH_RNG=1
python tools/build_gen2_canonical.py --check
mkdir ../private-fax
db=../private-fax/fax.sqlite
run_fax() {
  python -m tools.bench_fax_v03_full_season --db "$db" --sport-rng-v3 --players 1040 \
    --seed 2030001 --start-year 2030 --planned-seasons 1 --open-next-season \
    --target-ordinal "$1" --json-out "../private-fax/$2.json"
}
run_fax 121 closing
run_fax 122 rollover
python -m tools.rng_v3.accept_fax --db "$db" --rollover > ../private-fax/audit.json
```

Ordinal 121 opens S1 W61 after a real preseason. Exit and resume in a new interpreter. The second invocation plays through that week and Saves S2 W1. The original clock reserves S2 with no additional editions. This is independent of extending a live career. Never reuse a previous two-season DB for this profile. For an interrupted run retain the original options and identity and supply a fresh telemetry filename. Stop on any mismatch.

Require 76 owned editions, 75 confirmed ordinary events, actual ordinary matches, eight Finals participants, 12 group and three knockout matches, 15 distinct played IDs and a champion. Check both closing and opening rankings. Require `integrity.restore_check.scope == "isolated_sqlite_backup"` on the rollover report. Compare its final head, root, ranking fingerprint, Finals and persisted ordinary counts with the independent audit. Require `scope == "one-reference-season-and-rollover"`, week [2,1], root Replay without an anchor, integrity and unchanged Saved head. Retain the SHA, environment, timings, peak memory and both reports. Do not compare sporting totals to a different RNG or calendar.

Only a two-transition preseason prefix ran here (1,040 players, 76 reservations, zero matches, S0 W3, root `47d72c8160aa9f76de94207f68642bad365a7d98cdb644122417428c347211ca`). It passed a separate prefix audit. The synthetic W52 driver test injects a three-edition package and clock, exercises real commands, Finals, restart, backup Restore and S2 W1 with full Replay. Neither qualifies as a full FAX season or the 25-season gate.

## Activation decision

1. Keep `logical-week.v2` as the creation default and preserve absent v1. Require independent review of the stored hierarchy, Q160 arithmetic, cohort policy, horizon limitation and the evidence above. Resolve any failed final checks and complete private reference acceptance first.
2. Radim chooses whether new careers opt into v3 and separately which arithmetic and cohort settings are offered. Bind those exact choices in preview and confirmation. A changed choice invalidates the preview. No implicit upgrade, historical regeneration or reseeding.
3. Before rollout, repeat the frozen histories and serial/worker comparisons on each supported build. Require the exact signed configuration through cold reads, Save, Fork, Restore and root Replay. Check the activation control on new openings only. Compare a small private sample before broadening it.
4. An unavailable or incompatible accelerator may use Python under the same signed contract. A verification discrepancy, unknown policy or damaged history blocks the affected operation. Preserve the original DB and audit evidence. Disable the accelerator, verify independently from root on a copy and reopen only after diagnosis. To roll back a creation default, use v2 for subsequent new previews only. Retain v3 readers and Replay for all established v3 careers.

Internal engineering evidence only. No change to external clearance, dependencies, ATP data, portable careers, Master, or release approval.
