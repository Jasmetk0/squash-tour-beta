# Native Generation II RNG v3 integration · Draft / HOLD

**Latest evidence and independent review** · See the [#2462 handoff](GEN2_RNG_V3_REVIEW_2462.md)
for exact code revision, CI scope repair, multi-Branch review, faster exact
reductions, activation gates and private FAX procedure through S2 W1.

This is one internal candidate on `buuk` at `c0adda32e6f395b9d2a374657316fba438ca16db`. It includes the following reviewed inputs. Use this branch alone for integration review.

| Source | Revision | Contribution |
| --- | --- | --- |
| #2453 | `ba28b2fbdb8b89c954acbee4e71701a1c36e63ee` | [Player streams and design](GEN2_SPORT_RNG_V3_20261225.md) |
| verify/rng-2453-turn-pro-20261225 | `a2380e75668601a7901bb804a6bdbfb6abebed4c` | Generated-roster and positive legacy Fork tests |
| #2457 | `cec2b2b3cf9fe2481915d3ed1e2c9a9d220fad2d` | [Frozen v1 and v2 histories](GEN2_LEGACY_SAVED_RNG_20261225.md), manifests and driver |
| #2459 | `5ad088f1050c612af9f4baab021c1fc115be7fed` | [Portable draws](GEN2_PORTABLE_MATCH_RNG_V3_20261225.md), verified native API and separate [numerical trials](GEN2_SPORT_MATH_V3_20261225.md) |

## Integration closure · 26 December

Follow-up to `5b2549367be2a30e17a3f42692aac26447f0b030`. The earlier measurements below refer to that revision. This follow-up retains the same numerical policy, fixture bytes and explicit opt-in.

* Both native batch functions value-initialize all 32 seed slots before the checked derivation. This covers the zero-child call flagged by GCC on x64 and Arm. The batch limit, rejection paths, output count and strict build flags remain unchanged. The L5 load scope is again established before reading the summary. Only the inner decoder reads the store and selects the recorded stream. The original success and exception tests pass unchanged.
* The trial process uses a fixed executable and argument list. A validated JSON request on stdin carries the stage, width, season flag, database and owners. A regression uses option-like owner text. The cohort service separates annual planning, weekly allocation and individual evidence. Arithmetic API checks and the test readers have smaller responsibilities.
* [Boundary tests](../../tests/experiment_gen2/test_gen2_v3_closure.py) exercise a W4 calendar with real 40–45-year-olds and the original age-46 retirement policy. At season end the historical roster retains retirees excluded from the current ranking. After a W2 Fork, the existing explicit command seed 232 changes development relative to 231. Both the receipt and advance record that choice. Restore to the common state and repeat seed 231 to recover identical player records. The untouched parent and child pass separate root audits. The generation seed, perception and match streams stay bound to the original opening. No general reseed command is added.
* The same test prepares a third season from a clean Saved terminal head using `native_cohorts.review_extension`. Regenerate and check the original catalog, append new records only, then pass the epoch component through the existing strict Saved parser and prefix checks. The old source stays effective through the original last week. The domain lifecycle admits every added player on the extended clock. The test rejects shortening and damaged rows. This is a read-only proposal. Publishing it would require the joint calendar transaction for all L5 Branches, which this PR does not provide.
* The separate W52 managed HTTP test uses the synthetic two-edition portfolio, actual applications and qualification, Finals admission, eight participants, three group rounds and knockout, 15 Finals matches, publication, restart and independent audit. This does not cover every specialized format or an entire FAX schedule.
* The existing hybrid matrix now runs short explicit v3 careers with compiled match verification, fallback, frozen histories, retirement, recovery and arithmetic checks on Ubuntu x64/Arm64 CPython 3.11.16 and Windows x64 CPython 3.12.10. Standard GCC/MSVC builds exercise portable arithmetic. The standalone Clang-only case requires the optional separate build. A configured job is not evidence of success. Inspect its actual step and SHA.

Windows x64, CPython 3.12.10, Zig 0.13 Clang. A local compiled batch of 170 passed including recovery. The focused matrix rehearsal passed 53 with the optional standalone Clang case skipped in that group. The two boundary scenarios passed individually. The 25-test group covered cohort preview, opening identity, historical births and acceptance guards. Counts overlap. Existing SQLAlchemy warnings remain. Local short W52 pairs agreed at 15 audited commands. The exact immutable reference directory still matches #2457.

## Single-season acceptance

For acceptance **including Season Transition**, use the [three-season clock procedure](GEN2_RNG_V3_REVIEW_2462.md#private-reference-acceptance). The historical two-season clock below stops at S1 W61 and cannot open S2.

Use a private isolated checkout with enough free memory for simulation, recovery and full root Replay. The [measured baseline](GEN2_FAX_FULL_SEASON_BASELINE_20261220.md) reached 9,617 MiB in the parent alone. This workstation had about 4.4 GiB free, so the complete season was not launched. No external upload or expensive remote job is needed. Use the environment and loader steps below. Run the following in a fresh private directory for outputs, using the repository root as the working directory. Retain the SQLite file and its adjacent metadata together.

```sh
python -m tools.bench_fax_v03_full_season --db fax-one.sqlite --json-out fax-one.json --sport-rng-v3 --players 1040 --seed 2030001 --start-year 2030 --planned-seasons 1 --target-ordinal 122
python -m tools.rng_v3.accept_fax --db fax-one.sqlite
```

The benchmark performs cold reopen, checkpoint verification and an isolated-backup Restore. Require the report's restore scope to be `isolated_sqlite_backup`. The independent process opens a read-only inspection reader, checks the frozen portfolio and exact profile, requires S1 W61, a published ranking, 75 confirmed ordinary editions, 12 group and 3 knockout Finals matches and a champion. It checks full root Replay, SQLite integrity and unchanged head. Match totals are reported without importing a legacy winner or match count into the v3 contract. Compare final head, root, ranking and counts with the benchmark. For a short rehearsal use a separate path with target 2 and `--prefix` only on the verifier. That output is labeled `prefix-only`. The local two-command audit reached `rev-000002`, root `5027d52739d865a58632043a0f57a0e2d3436e5268157474483e11401cafb572`. The full acceptance command rejected that same unfinished database.

## Stored choice

| Signed `weekly_rng` | Meaning |
| --- | --- |
| absent | Historical checkpoint.v1. Keep absence on encoding. |
| `logical-week.v2` | Existing logical development, historical player decisions and matches. Still the creation default. |
| `sport-rng.v3` | Opt-in only through `native_creation.create(..., weekly_rng="sport-rng.v3")` in both preview and confirmation. No CLI, Admin or profile change. |

The command, derived IDs, frozen initial world and weekly advances bind the choice. The generation seed remains an integer in [0, 2^63). The v3 lifecycle and positive decision record carry `sport_rng = {version, seed, numerics?}` for evidence replay. They inherit the origin. They cannot select a different policy. Earlier careers omit those fields. Opening validation recomputes membership, the live window checks provenance, and root Replay recomputes commands. There is no migration or implicit reseed on Restore, retry or Fork. To compare a different generation seed, create a separately reviewed opening. No mid-career reseed command is introduced.

* Membership, persistent and weekly self-perception inputs and first-entry tie tokens use the original player stream purposes. Time is the elapsed Run week, starting at zero. Signed lifecycle replay reconstructs the token with the predecessor stream. The Tour receipt separately authenticates the model and checks the decision against the recorded observation.
* Weekly development uses the logical-week input order with the v3 tag and the generation seed appended after the transition seed. Full order is version, start year, W, season offset, season index, week, policy, transition seed, generation seed. Existing player and attribute roll arithmetic is unchanged.
* The existing scheduled fixture seed remains authenticated. Before the ordinary match ID and participant branch, derive `PortableRngV3(Seed(generation_seed)).branch(SeedScope.MATCH, "fixture", str(fixture_seed))`. The string is the decimal integer without padding. A single shared C++ header implements the same API in the writer and standalone vector module. No new hashing inside a rally.
* The existing native switch controls acceleration only. Mode 1 uses the checked writer when available. ABI, file, source or draw failure selects Python before play. Verify mode requires the extension and compares values. V3 Replay always chooses the Python RNG. Gen II child tasks and preview reuse retain the stream. The legacy fork pool cannot carry this contract and is bypassed for v3.
* Non-match consumers retain their seed paths. In v3 scope the existing injected RNG takes its draws from the portable implementation, including integer rejection, choice and shuffle. The optional checked CPython MT word source has a pure integer fallback. This does not change the legacy seed derivation algorithm.
* Pass `numerics="sport-math.v3.candidate.1"` separately at preview and confirmation. Omission retains historical arithmetic, including for previously created v3 roots. The [kernel](GEN2_SPORT_MATH_V3_20261225.md) uses exact dyadic reductions and Q160 range reduction. This covers match transforms and stamina, gameplan and time log checks, self-perception, hazard, entry preference, weighted population and intake. Allocation powers use the Q160 log and exponential with the actual binary64 exponent, and log10 is the quotient of the two rounded logs. The fast path is optional. The verified writer needs SPORT_MATH_API 1, exact coefficient digest and six known answers. Unsupported operations and compilers fall back to Python. Replay uses Python sporting operations. Writer serialization can still be accelerated. No shadow module is loaded by the application.

## Future cohorts

Pass `cohort_target=14` for the synthetic trials at both creation calls. This is the existing annual base input with variation and growth, not a new default. Omitting it leaves the future catalog absent. Only explicit v3 accepts the two additional options.

* Build the dated prospect catalog for the configured horizon at review. The opening owns W1. Later weeks receive only the rows due that week. No backfill. The existing annual planner, weighted Country allocation, individual profiles, development and potential seeds remain in use. The v3 policy is `native_calendar_15yo_cohort_sport_rng_v3`. Use the canonical hash of [version, "cohort", generation seed, start year, W, offset] for the generator identity. World, season, week, country and local sequence still distinguish records. Reject duplicate keys and collisions with the opening roster.
* The first 128 bits of [version, generation seed, "cohort.personality", player ID] hashed as canonical JSON seed the same six ordered individual draws and four-place rounding as the opening generator. Store the seed and personality. Validate them at birth and automatic Entry. Prospects retain absent legacy ceiling/growth metadata and unspecified style. Their own personality informs Turn Pro and applications. No new calibration or forced entry.
* Keep the actual owner in the enclosing source, authenticated origin and lifecycle links. Reconstruct the source from the frozen package at the root. Reconstruct due profiles before admission. Original and child branches have distinct Saved heads and share only authenticated ancestry. Root Replay checks the ownership-dependent hashes excluded from the sporting digest.
* In the separate FAX weekly prestart pilot, negative logical weeks can consume the explicit player stream. The prestart test exercises this function and positive evidence on real generated players. The public setup and default pilot selectors stay unchanged.

## Independent reproduction

Use an isolated checkout with backend development dependencies and the repository's existing libcrypto support. Windows requires the standard CPython DLLs directory. Run the fallback checks before installing a native module. Repeat without TEST_RNG_V3_COHORT to exercise the earlier v3 opt-in without future cohorts or candidate arithmetic.

```powershell
$env:PYTHONPATH="src;."
$env:BETA_ENGINE_MATCH_WORKERS="0"
$env:PYTHONHASHSEED="0"
$env:TEST_RNG_V3_COHORT="1"
python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_legacy_saved_rng.py tests/experiment_gen2/test_gen2_sport_rng_v3.py tests/experiment_gen2/test_gen2_v3_contracts.py tests/core/test_portable_rng_v3.py tests/core/test_numerics_v3.py
git diff --exit-code cec2b2b3cf9fe2481915d3ed1e2c9a9d220fad2d -- tests/fixtures/gen2_legacy_rng
python tools/build_gen2_canonical.py
python tools/build_gen2_canonical.py --check
$env:TEST_RNG_V3_INTEGRATION="1"
python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_sport_rng_v3.py tests/experiment_gen2/test_gen2_match_workers.py::test_saved_stream_per_task_and_reused_preview
```

On Linux x64 and aarch64 use `export PYTHONPATH=src:.`, `export BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 TEST_RNG_V3_COHORT=1`, the same Python commands and `export TEST_RNG_V3_INTEGRATION=1` after building. Use release CPython 3.11 or 3.12 for the native loader. Since 30 December 2026 the normal MSVC, GCC and Clang builds all accelerate the arithmetic, see [the measurement](GEN2_NATIVE_SPORT_MATH_20261230.md). On the local Windows x64 CPython 3.12 test machine the optional Zig 0.13 commands were as follows in a clean disposable checkout.

```powershell
python tools/rng_v3/build.py --zig
python tools/rng_v3/build.py --zig --loader --opt 2
Copy-Item build/rng-v3/loader/experiment_gen2/_g2_canonical.cp312-win_amd64.pyd,build/rng-v3/loader/experiment_gen2/_g2_canonical.build.json -Destination src/beta_engine/experiment_gen2
python tools/build_gen2_canonical.py --check
python -m tools.rng_v3.career_trial --width 52 --season
python -m tools.rng_v3.career_trial --width 61 --season
python -m tools.rng_v3.career_trial --width 61 --season --mode workers
```

On Linux with the optional Zig compiler copy the corresponding built `_g2_canonical*.so` and build JSON into the isolated package. The pair asserts native RNG and math are both active. Use `--mode python` for fallback only. Worker verification waits for two children and fails if no matches are taken over. Keep the fixture files and expected values immutable. See the [loader vector procedure](GEN2_PORTABLE_MATCH_RNG_V3_20261225.md#independent-reproduction) for wrong ABI, damaged source records and literal draws.

## Acceptance and measurements

The ranked Cup uses 24 opening players, W52/O1 seed 3136 or W61/O37 seed 5267, start year 2030. An actual W2 German prospect aged 15 develops and turns professional at W4 on each clock. Three W3 matches yield 100/60/30/30 points. Compare all sporting log fields after excluding named owner-dependent hash links, the complete prospect rows, development, player records, lifecycle, evidence and ranking against a fixed W4 digest. Test a W2 Fork, child Restore to the drawn field, changed name, IDs, path and Python hash seed. Each path gets its own fresh-process root audit, inclusive of the restored continuation. Reject cross-owner Restore, changed creation inputs, mixed histories and damaged blobs.

A separate W52 automatic Entry trial uses 72 opening players and actual Main and Qualification decisions, draw, six matches and W8 publication. The new professional is present at Main close. Selection remains up to the existing model. Test stepwise play through JSON at every rally, retirement, and a mismatched stream on resume.

[Raw process measurements and digests](GEN2_RNG_V3_LOCAL_20261225.json) are one local pair per clock. Wall and process CPU are seconds, peak is the process high-water mark, excluding child processes. Each phase starts in a fresh interpreter for creation, continuation or audit. The comparison switches writer, RNG and math together. It cannot isolate the speedup of an individual function. Creation includes preview, a rejected confirmation, actual confirmation, scheduling and W2 admission. Weekly time covers preview and execution including development and admission from W4 through Season Transition. Save totals exclude setup and draw. Full Replay includes SQLite integrity and before/after byte checks. Background activity may affect these single samples.

| Clock and mode | Opening wall | Cold wall | 3 matches wall | Weekly wall / CPU | Saves wall | Root Replay wall | Peak MiB | DB bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W52 Python | 1.467 | .556 | .759 | 4.801 / 4.750 | .537 | 4.610 | 245.4 | 4,759,552 |
| W52 native | 1.432 | .532 | .455 | 3.652 / 3.578 | .534 | 3.686 | 248.0 | 4,759,552 |
| W61 Python | 1.401 | .551 | .610 | 6.213 / 6.094 | .677 | 8.443 | 236.6 | 5,718,016 |
| W61 native | 1.711 | .532 | .369 | 4.489 / 4.531 | .639 | 4.527 | 238.2 | 5,718,016 |

W52 covered 49 timed weeks, 52 timed Saves and 59 audited commands. W61 covered 58, 61 and 68. Both finish at next season W1 with 39 players. The two-worker W61 repeat actually took over both semifinals and matched the serial sport and final player digests. Native W61 creation was slower in wall time. It still uses portable Python generation.

For the short FAX pair set SQUASH_GEN2_MAX_READERS=2, SQUASH_GEN2_MATCH_WORKERS=0 and SQUASH_GEN2_NATIVE_MATCH_RNG=1. Use SQUASH_GEN2_NATIVE=0 and SQUASH_GEN2_CPP_CANONICAL=off first, then 1 and on respectively.

```sh
python -m tools.bench_fax_v03_full_season --players 1040 --target-ordinal 2 --sport-rng-v3 --quiet
```

FAX v0.3 used 76 owned editions and two preseason advances, no matches or added cohort. Wall / CPU / peak MiB were 13.606 / 13.531 / 349.21 and 12.198 / 12.094 / 365.64. Saved and combined digests agreed, DB 3,522,560 bytes. Smaller populations of 24 and 256 correctly failed the geometry guard. For a separately approved full reference use a fresh database and replace the bound with `--planned-seasons 1 --target-ordinal 122`. Verify Saved, root Replay, recovery, qualification, rankings and Finals before considering activation. No full reference run was started.

Repeat the short FAX command with `--cohort-target 80` for the additional catalog trial. The two totals were 14.653 / 14.578 / 358.62 and 12.992 / 12.938 / 375.22, with matching digests and 3,665,920 bytes each. A resume must supply the original RNG, arithmetic and cohort selection. The target 80 is a test input only.

### Isolated arithmetic cost

Repeat `python -m tools.rng_v3.math_trial --benchmark --native` first with `--accelerate`, then without, using the standalone build on PYTHONPATH. Six alternating pairs use a common native match RNG with host versus candidate arithmetic. Median paired changes for six matches were +1.926% accelerated and +9.468% Python. The 315 rally events and complete result digest agree with the [independent component reference](GEN2_SPORT_MATH_V3_20261225.md). For two fresh-cache batches of 16 players per clock the corresponding changes were +13.082% and +94.874%. Repeated group membership is precomputed and nonzero log1p is memoized. Do not equate these cold costs with the full saved weekly path. Python cold performance remains a concern.

### Local matrix

| Platform | Profile and tests | Outcome |
|---|---|---|
| Windows x64 CPython 3.12.10 | Before edits, frozen v1/v2 histories and corruption | 4 passed |
| Windows x64 CPython 3.12.10 | Clang via Zig 0.13, standalone plus actual O2 writer, vectors, numeric edges, ABI, player streams, opening, Turn Pro Fork, matches and default | 165 passed |
| Same | Explicit cohort and arithmetic, native verify plus fallback, new contracts, birth Replay, cohort preview, math, frozen histories | 44 passed, 1 standalone acceleration test skipped in this group, covered above. Existing SQLAlchemy deprecation warnings |
| Same | Additional new pro eligibility, profile tamper, opening witness, worker and stepwise checks | 6 passed, cases overlap |
| Same | Forced child loss and retry with legacy and v3 streams, preview takeover under native verification | 3 passed |
| Windows x64 CPython 3.12.16 and 3.13.6 | Same fallback command per interpreter with SQUASH_GEN2_NATIVE=0, including both frozen careers and fixed W4 digests | 51 passed, 1 native-only skip each. 3.12.16 used an isolated runtime with its bundled libcrypto under DLLs. 3.13 is fallback evidence only |
| Windows MSVC, Linux x64 and aarch64, GCC, CPython 3.11 | No local execution | Unverified |

The earlier comparison exposed signed-zero aliasing in a log1p cache. The tiny input path now precedes lookup. Literal signed-zero and existing oracle cases pass. No legacy binary, manifest or expected result was refreshed. The receipt and comparison helpers were split without dropping evidence or assertions. Results are focused local checks, not CI or release acceptance.

### Remaining gates

Keep HOLD. Request independent coordinator review of the stored hierarchy, Q160 arithmetic, catalog horizon and personality mapping, and owner approval before any activation. Review large catalog memory and the policy for adding future seasons beyond the reviewed catalog. Run the above platform matrix and the separately approved single FAX season. Verify the remaining specialized formats and public prestart setup independently. The tested normal Q/Main and small ranked Main do not demonstrate every tournament variant, Finals, retirement path, arbitrary inputs or universal cross-platform equivalence. There is no new alternate-seed command. No ATP content, transfer paths, production default, external dependency or release clearance changes.
