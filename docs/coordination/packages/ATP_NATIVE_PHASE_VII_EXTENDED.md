# ATP Earth Phase VII · private diagnostics · HOLD

This verification branch extends [#2474](https://github.com/Jasmetk0/squash-tour-beta/pull/2474)
at `132d7935f6b4ae2b1631c0391ae08b63914d57c3`. The Draft does not include
these follow-ups. No production code, new profile, changed default or workflow.
Keep the [original stage guide](ATP_NATIVE_PHASE_VII.md) for the shorter campaign.

## Two complete synthetic W52 seasons

Use `--two-seasons` **from creation** for a distinct three-year clock with two
full years of matches and one publication in S3 W1. The archived W1 rosters,
timing, position of the prior table, decision slots and Draw are built for
this clock. Never change a Saved calendar. A copied checkpoint must belong
to the same signed selection. Both formats keep the real squash match logs.

S1 retains the original 43 editions. S2 opens with the W4 cross-year field
and repeats the 22 waves from W9 through W52, with new edition and group
identities. No second archived W1 pair or W6 bulletin. Reuse S1 components
including champion points. Nominations refer to positions in each reviewed
field. Demand 240 distinct players for each major and a real reserve wildcard
in each phase. Check bracket occupancy, seeds and eight Main BYEs at Masters.
Phased Draws use a composite ranking reference, so compare the adopted plan
to the Saved binding. Do not equate that reference with Main admission alone.

| Opened week | Completed editions | Planned matches |
| --- | ---: | ---: |
| 11 (S1 W11) | 6 | 310 |
| 13 (S1 W13) | 7 | 386 |
| 15 (S1 W15) | 8 | 625 |
| 27 (S1 W27) | 20 | 1475 |
| 39 (S1 W39) | 30 | 2248 |
| 53 (S2 W1) | 43 | 3174 |
| 58 (S2 W6) | 44 | 3233 |
| 67 (S2 W15) | 49 | 3701 |
| 79 (S2 W27) | 61 | 4551 |
| 91 (S2 W39) | 71 | 5324 |
| 105 (S3 W1) | 84 | 6250 |

The two independent counts (bracket rounds versus population less one)
agree at 29 boundaries. This is arithmetic only. Python preflight, play
and Replay remain unverified for the extension. The shorter Linux job
uses the Draft only and cannot certify this selection.

```sh
export PYTHONPATH=.:src
python -m pytest -q tests/api/test_gen2_dense_w52.py tests/api/test_gen2_dense_w52_extended.py
python -m tests.support.dense_w52_stage ./s1-w15 --two-seasons --stop 15 --replay
python -m tests.support.dense_w52_stage ./s1-w27 --two-seasons --previous ./s1-w15 --stop 27
```

Continue into new private directories using 39, 53, 58, 67, 79, 91 and
105, or shorter intervals listed by the CLI. Keep free disk for SQLite,
sidecars and the next backup. At 105 verify no S1 points are counted,
S1 matches remain readable and root Replay reaches the exact Saved head.
Use a fresh destination and the same stop with `--replay` for a separate
audit. No import of external careers or historical data.

The separate [private 2000 check](https://github.com/Jasmetk0/squash-tour-beta/commit/5fc3afd49e3abe3dc71ed6ef5d7dbf6e2c6ee4c6)
compares exact review membership, versions and exceptions. V8 with in-memory
adapters passed 201 checks. All 69 real candidates remain on HOLD. Native
Node and filesystem execution still needed.

## Managed HTTP acceptance

The Admin runner only creates disposable installations. It has no argument
for an existing installation or career. It checks the optional profile,
preview and stale input rejection, then drives the managed loopback API
through preview, execute and Save for every command. With the server
stopped it copies both SQLite databases via backup to fresh directories.
Continue through a restarted Admin server on each copy. Verify every Viewer
ranking page against the Saved state, the previous revision after advancing,
and non-disclosure of the unannounced final S2 major. Check all played matches,
per-round ATP points and Replay from creation on the last copy.

```sh
python -m pytest -q tests/api/test_managed_w52_acceptance_driver.py
python -m tests.support.managed_w52_acceptance split
python -m tests.support.managed_w52_acceptance atp
# Alternative to atp for both years
python -m tests.support.managed_w52_acceptance atp-full
```

The split-date control has 11 matches and reaches S2 W2. The ten-event
ATP profile targets 965 through S2 W1 and 1,204 through S2 W6, or 1,986
through S3 W1 with atp-full. These are expected counts, pending real HTTP
execution. No claims of browser coverage beyond the Draft's earlier tests.
Do not start a hosted run without approval.

## Pinned Linux run, in progress

[One isolated job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52101913371/job/161104633039)
uses [this 120-minute recipe](https://github.com/Jasmetk0/squash-tour-beta/blob/0c281f41ea78f292d15177637a9d6755ae481b15/.github/workflows/atp-vii-masters.yml)
against the Draft at 132d7935. The updated scratch compatibility check
passed on #2472 c84d7bbd plus #2465 6392255d and #2471 e58230ca. No #2473.

At 11:52 UTC the W11, copied W13 and copied W15 steps succeeded. The
first Masters and major are complete. Eight fields, 625 distinct matches,
cold checks and original-root Replay through W15. The next step targets W23.
The Linux host discards its temporary files. No user Saves or exports.

The separate [roster proposal](https://github.com/Jasmetk0/squash-tour-beta/commit/0facc317ae8c9cd0ed9a69a059db95dd5c9ad968)
starts on the same Draft and splits the high-complexity dated professional
selection and Main release review. Preserve signed RNG, ordered prefixes,
ranking-only players and the two different error priorities before and
after dated evidence. A JS model of four-player subsets and quotas 1–5
agreed in 327,680 combinations including call order. The 32 Main release
combinations agreed as well. These are models, pending Python and CodeScene.
Run both tests/api/test_gen2_ordinary_template_carry.py and
tests/api/test_gen2_ordinary_template_package.py on that checkout and repeat
the archived v3 transfer before proposing its inclusion. No merge or CI
trigger on the two follow-up branches.
