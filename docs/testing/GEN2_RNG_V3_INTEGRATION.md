# Native Generation II RNG v3 integration · Draft / HOLD

This is one internal candidate on `buuk` at `c0adda32e6f395b9d2a374657316fba438ca16db`. It includes the following reviewed inputs. Use this branch alone for integration review.

| Source | Revision | Contribution |
| --- | --- | --- |
| #2453 | `ba28b2fbdb8b89c954acbee4e71701a1c36e63ee` | [Player streams and design](GEN2_SPORT_RNG_V3_20261225.md) |
| verify/rng-2453-turn-pro-20261225 | `a2380e75668601a7901bb804a6bdbfb6abebed4c` | Unchanged generated-roster and positive legacy Fork tests |
| #2457 | `cec2b2b3cf9fe2481915d3ed1e2c9a9d220fad2d` | [Frozen v1 and v2 histories](GEN2_LEGACY_SAVED_RNG_20261225.md), manifests and driver |
| #2459 | `5ad088f1050c612af9f4baab021c1fc115be7fed` | [Portable draws](GEN2_PORTABLE_MATCH_RNG_V3_20261225.md), verified native API and separate [numerical trials](GEN2_SPORT_MATH_V3_20261225.md) |

## Stored choice

| Signed `weekly_rng` | Meaning |
| --- | --- |
| absent | Historical checkpoint.v1. Keep absence on encoding. |
| `logical-week.v2` | Existing logical development, historical player decisions and matches. Still the creation default. |
| `sport-rng.v3` | Opt-in only through `native_creation.create(..., weekly_rng="sport-rng.v3")` in both preview and confirmation. No CLI, Admin or profile change. |

The command, derived IDs, frozen initial world and weekly advances bind the choice. The generation seed remains an integer in [0, 2^63). The v3 lifecycle and positive decision record carry `sport_rng = {version, seed}` for evidence replay. They inherit the origin. They cannot select a different policy. Earlier careers omit those fields. Opening validation recomputes membership, the live window checks provenance, and root Replay recomputes commands. There is no migration or implicit reseed on Restore, retry or Fork. To compare a different generation seed, create a separately reviewed opening. No mid-career reseed command is introduced.

* Membership, persistent and weekly self-perception inputs and first-entry tie tokens use the original player stream purposes. Time is the elapsed Run week, starting at zero. Signed lifecycle replay reconstructs the token with the predecessor stream. The Tour receipt separately authenticates the model and checks the decision against the recorded observation.
* Weekly development uses the logical-week input order with the v3 tag and the generation seed appended after the transition seed. Full order is version, start year, W, season offset, season index, week, policy, transition seed, generation seed. Existing player and attribute roll arithmetic is unchanged.
* The existing scheduled fixture seed remains authenticated. Before the ordinary match ID and participant branch, derive `PortableRngV3(Seed(generation_seed)).branch(SeedScope.MATCH, "fixture", str(fixture_seed))`. The string is the decimal integer without padding. A single shared C++ header implements the same API in the writer and standalone vector module. No new hashing inside a rally.
* The existing native switch controls acceleration only. Mode 1 uses the checked writer when available. ABI, file, source or draw failure selects Python before play. Verify mode requires the extension and compares values. V3 Replay always chooses the Python RNG. Gen II child tasks and preview reuse retain the stream. The legacy fork pool cannot carry this contract and is bypassed for v3.
* `sport-math.v3.candidate.1` is separate and inactive. No live module imports the numerical experiment or its shadow harness. Existing calibration, transforms, model order and historical arithmetic remain in force.

## Independent check

Use an isolated clean checkout with the backend dev dependencies. The following PowerShell sequence exercises the two frozen fixtures and the short actual v3 careers. On Linux use `export PYTHONPATH=src:.` and export the same variables. Run the first group without any compiled module if desired.

```powershell
$env:PYTHONPATH="src;."
$env:BETA_ENGINE_MATCH_WORKERS="0"
$env:PYTHONHASHSEED="0"
python -m pytest -q -o addopts= tests/domain/test_sport_rng_v3.py tests/api/test_gen2_sport_rng_opening_identity.py tests/api/test_gen2_turn_pro_fork.py tests/experiment_gen2/test_gen2_legacy_saved_rng.py tests/experiment_gen2/test_gen2_sport_rng_v3.py
git diff --exit-code cec2b2b3cf9fe2481915d3ed1e2c9a9d220fad2d -- tests/fixtures/gen2_legacy_rng tests/support/gen2_legacy_rng.py tests/experiment_gen2/test_gen2_legacy_saved_rng.py
```

For the native gate build the standard writer in that checkout, then require native verification. Use CPython 3.11 or 3.12 release x64 on Windows or Linux, or Linux aarch64. The build record is specific to the ABI and exact sources.

```powershell
python tools/build_gen2_canonical.py
$env:TEST_RNG_V3_INTEGRATION="1"
python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_sport_rng_v3.py tests/experiment_gen2/test_gen2_match_rng.py
$env:SQUASH_GEN2_NATIVE_MATCH_RNG="verify"
python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_match_workers.py::test_saved_stream_per_task_and_reused_preview
```

Use the [separate vector and loader procedure](GEN2_PORTABLE_MATCH_RNG_V3_20261225.md#independent-reproduction) for wrong ABI, damaged source records, literal draws and arithmetic tests. Never rebuild a legacy fixture against this branch to resolve a failure.

## Local verification groups

| Tests | Passing cases | What they check |
| --- | ---: | --- |
| #2459 expanded suite including `test_numerics_v3.py` | 103 | Fixed vectors, ABI, isolation, arithmetic and match logs |
| Player streams, both verification tests, frozen Saved, `test_gen2_match_rng.py` and two worker checks | 57 | Legacy and new sources, worker ownership, preview invalidation |
| Turn Pro domain, native birth replay, performance profile, native creation and weekly default check | 104 | Real default and legacy paths plus domain controls |
| `test_gen2_sport_rng_v3.py` | 2 | Native L5 W52 and W61 with separate root audits |

The two worker tests are `test_saved_stream_per_task_and_reused_preview` and `test_children_belong_to_the_playing_store_and_never_to_a_replay`. For the domain group use `tests/domain/test_turn_pro_*.py`, `tests/domain/test_calendar_native_birth_replay.py`, `tests/experiment_gen2/test_performance_profile.py`, `tests/api/test_gen2_native_creation.py` and `tests/api/test_gen2_weekly_rng_v2.py::test_weekly_rng_default_is_review_bound_and_unknown_version_is_rejected`. The group reported existing deprecation warnings. The counts cover focused local runs, with repeated cases counted once.

## Evidence and limits

On Windows x64, CPython 3.12.10, the two [career tests](../../tests/experiment_gen2/test_gen2_sport_rng_v3.py) passed with native RNG and writer verification plus forced Python fallback. The local C++ build used Zig 0.13 at O2 via `tools/rng_v3/build.py --zig --loader --opt 2` on a copy of the real writer sources. Only its ABI-specific writer and build record were staged locally in the isolated package for the production loader. No binary is tracked. MSVC, Linux and ARM remain independent gates.

Each case uses 24 synthetic players, generation seed 803, W52/O1 or W61/O37, 2030, a four-player ranked Main in W3 and publication in W4. The cases fork from saved W2, repeat W3 and all three matches independently, restore the child to its saved draw, reopen cold and play again. Another database changes name, Run, Branch, revision and command IDs, path and Python hash seed. W52 records a real W3 Turn Pro for `P-2030-GER-0002`. W61 has no positive W3 decision. Both publish 100/60/30/30 points.

The comparison keeps membership, evidence, NR tokens, lifecycle, development, player records, rankings, opponents, sets and all sporting fields of rally, timeline and stamina logs. The signed log anchors and dependent hash links differ by construction. Only those named links are excluded from the sporting comparison. Each database undergoes its own read-only root audit (10 commands, 14 after Restore), SQLite checks and file digest check. Foreign Restore, switched preview policy, mismatched lifecycle/advance, wrong evidence seed, unknown versions and a damaged initial-world blob must fail. A separate two-worker test checks preview reuse across contracts.

Before activation, independently review the stored seed hierarchy, entry and draw paths across package formats, alternate seed semantics, full FAX and pre-start flows, generated cohorts, end-to-end timing and the arithmetic policy. Later birth admission is blocked for v3 because cohort construction still consumes Run identity. The FAX pre-season pilot is outside this contract. The native generated opening and ranked Main test establish a finite common prefix. Other paths such as population generation and Entry still use existing random or numerical functions. No claim of whole-career or cross-platform equality. Previous component benchmarks are historical measurements. No full-season campaign, release clearance or default change is implied. Keep HOLD until independent coordinator review and explicit owner decision.
