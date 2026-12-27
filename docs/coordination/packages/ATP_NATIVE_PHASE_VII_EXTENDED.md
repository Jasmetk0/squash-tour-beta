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

## Review additions after the pinned run started

The extended checkout now carries three further checks. These are isolated
changes under tests. No production changes or package activation. Readback and
path review are complete. Python execution is pending.

* [Draw identity](https://github.com/Jasmetk0/squash-tour-beta/commit/b524f84ecf0186bfc958ecdad7ac1fbcf0d15b08)
  reconstructs the typed original receipt and the Saved input. Compare the
  scope and input fingerprint, actual entrants, global Q and Main seed
  numbers, wild cards and qualifier placeholders. The new M28 control swaps
  seeds in both phases, moves a wild card, substitutes a player and changes
  the commitment fingerprint. These are checks on original Draws before later
  replacements. The W1 pair still uses its own archived-opening validation.
* [Timing](https://github.com/Jasmetk0/squash-tour-beta/commit/47fa8fe5e29b517f651b76640d6e7329208462b6)
  prints ATP_OPEN for the store and runtime opening, ATP_RESTORE for the
  backup and manifest checks, and ATP_REPLAY after an anchor-free audit.
  ATP_WEEK is emitted on stderr after a week in a segment with receipts.
  Its elapsed time includes the week transition. The phase totals (preview,
  execution, save) and command totals describe overlapping work. Never add
  the two breakdowns. No timing enters a Saved state or sporting command.
* [Managed points](https://github.com/Jasmetk0/squash-tour-beta/commit/f763982f7648703d6310b2e8559fb6ecd82da93d)
  compares weekly counts and Main/Q breakdowns against awards derived from
  match results. In atp-full, S2 W10 and W11 each have 1,204 matches. The
  S1 W10 title entered the rankings in S1 W11 and must expire in S2 W11.
  The S2 W5 result must count at both stops. Continue to verify every Viewer
  page and a pinned earlier publication after advancing.

The separate [paired compatibility check](https://github.com/Jasmetk0/squash-tour-beta/tree/1d12904c75da1400ba3daa05320eb2169fb55b78/tools/atp_compat)
uses #2474 132d7935, #2472 640fc612, #2465 9eafc4db and #2471 e58230ca.
It compares an ATP-only SQLite backup and a Full Archive import on the
temporary composition, including each result's complete rally log. Execution
is pending. The separate #2473 repair still shares the Draw Input v14 tag
with ATP templates. No combined reader or migration is implied.

## Pinned Linux run completed through W47

[27 December 2026 run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52101913371/job/161104633039)
using [the isolated workflow](https://github.com/Jasmetk0/squash-tour-beta/blob/0c281f41ea78f292d15177637a9d6755ae481b15/.github/workflows/atp-vii-masters.yml)
on the unmodified Draft at 132d7935. All eight checkpoints had the planned
match count and the reported Saved head. Seven were also reopened on new
backups with matching match, rally and Best 15 counts. Root Replay passed
at W15 only. The reported week is the week **opened**. At W47, three majors,
eight Masters and eight three-site groups had finished, plus the first three
events. The fourth major was still to play. No 2000 historical credit.

| Open | Editions | Matches | Rallies | Over 15 | Stage s | Cold GET s | Peak GiB | SQLite MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 11 | 6 | 310 | 16279 | 0 | 270.41 | 13.100 | 2.13 | 35.39 |
| 13 | 7 | 386 | 20523 | 0 | 154.91 | 18.112 | 2.64 | 44.31 |
| 15 | 8 | 625 | 33309 | 0 | 523.64 | 27.220 | 4.11 | 66.50 |
| 23 | 16 | 1083 | 58976 | 0 | 691.40 | 49.119 | 6.37 | 115.93 |
| 27 | 20 | 1475 | 80647 | 0 | 646.04 | 65.275 | 8.26 | 154.18 |
| 35 | 28 | 1933 | 106246 | 0 | 1237.27 | 92.272 | 10.53 | 204.42 |
| 39 | 30 | 2248 | 124074 | 63 | 1004.95 | 105.003 | 12.08 | 237.41 |
| 47 | 38 | 2706 | 150343 | 77 | 1805.83 | 127.023 | 14.41 | 288.81 |

Stage seconds include setup, opening or restoration, play, publication
verification and, at W15, Replay. Cold GET is the final full-history request
of the stage, excluding server startup. Peak is GNU time maximum RSS for
the stage, not simultaneous memory summed across processes. SQLite is the
main file at the end of the stage. These are measurements of the diagnostic,
not of interactive Admin or an uninterrupted season.

The W39 to W47 stage alone took 1,805.83 s with 19,099 major page faults,
compared with zero in all earlier stages. The host reported 15 GiB RAM and
3 GiB swap at setup. Do not infer the responsible process or a memory leak
from this sample. The extended branch now logs ATP_MEMORY on Linux for
the worker on open and after each transition, the HTTP server before and
after GET, and the client after GET. Read RSS, lifetime high-water mark and
current swapped memory independently in KiB. A missing sample is unknown.
These probes are unrun.

The time guard skipped W53, W58 and the final Replay. There are 468 matches
and five S1 events left at this boundary. No SQLite artifacts were retained.
A new attempt must start from creation unless a separately validated private
checkpoint exists. Prefer a persistent local checkout with measured resource
headroom. Keep the existing submission and full-history checks. Measure the
first expensive phase before changing engine behavior. No further CI approved.

### Separate compatibility step in the same run

The disposable combination passed on #2472 c84d7bbd plus #2465 6392255d
and #2471 e58230ca. One used-parent fixture, one archived ATP v3 import,
35 WC and lifecycle checks, four fork transfers, and a separate Full Archive
W9 Q31 import followed by W11 with 58 matches, 3,049 rallies and root Replay.
Combined Python source digest
`1f23067aa647a35a2cdc644d65460fc3aa12e017191edcb38e0a130b3156a1a9`.
The dense campaign ran on ATP alone. No #2473, newer Portable, paired
probe or two-season extension was run.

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

## Separate startup, history and weekly play costs

Two comparable eight-week stages from the pinned run both added two Masters
and two groups of three concurrent events. Each opened a backup, checked the
parent publication, played two four-week segments and checked the new
publication. Neither ran Replay. Durations in seconds are rounded.

| Open weeks | Matches | Rallies | Stage | Both first GETs | Through confirmations | Other worker window | Remaining stage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 15 → 23 | 458 | 25,667 | 691.40 | 76.13 | 328.71 | 180.79 | 105.78 |
| 39 → 47 | 458 | 26,269 | 1,805.83 | 233.33 | 713.31 | 548.29 | 310.91 |

Sum the last cumulative confirmation timer in each worker (W18 and W22,
then W42 and W46). Subtract this sum from the interval between the
parent verification and the last Saved report. This other worker window
includes subprocess startup, opening, final transitions, checks, transport
and parent work. The remainder includes backup and server startup. The
two GETs account for 157.20 s of the 1,114.43 s increase (14.1%). The
2.61× stage time with 2.35% more rallies warrants measuring all phases.
The log cannot isolate reopen time or attribute the slowdown to one cause.

### Private controls for the next run

Start with the short fixture. The worker test advances the same W5 backup
through W13 with one and two processes, checks the Draw receipts, 22
matches and ranking after cold restart and audits the retained path from
the root. Each path generates independent revision IDs.

```sh
export PYTHONPATH=.:src
python -m pytest -q tests/api/test_gen2_dense_w52_history.py tests/api/test_gen2_dense_w52_workers.py
SQUASH_GEN2_PROFILE=fast python -m tests.support.dense_w52_stage ./w11 --stop 11
python -m tests.support.dense_w52_compare ./w11
```

The W1–W2 opening still needs the full application receipts. After that,
publication checks consume inline evidence and retrieve each missing
completed edition by its ID. Require consistent run, branch, revision,
draft version, checkpoint and Tour on every response. The comparison
uses two temporary SQLite backups and checks the same manifest, checkpoint,
ranking and per-edition evidence hashes. Use `--fast-first` to reverse
the order and `--two-seasons` for the longer selection. Check ATP_BACKEND
against the installed native module. Report ATP_PUBLICATION startup and
read-and-check separately. The latter includes the initial GET, deferred
reads and evidence validation before the final ranking checks. ATP_HISTORY
tracks just the extra requests and their position checks. Include full
history cost even when the first response is smaller.

Only after the small controls succeed, use an existing matching private
W15 stage, one process at a time, keeping the same profile for both paths.

```sh
python -m tests.support.dense_w52_stage ./separate23 --previous ./w15 --stop 23
python -m tests.support.dense_w52_stage ./retained23 --previous ./w15 --stop 23 --reuse-worker
```

Worker reuse is opt-in. It combines only adjacent four-week segments
inside a stage and season. Verify the signed selection, live Saved head
and both fingerprints at the midpoint. Both reports undergo the original
parent checks once returned. A failed pair leaves no validated stage.
Each pair has the combined 2,400 s timeout of the original two workers.
Compare ATP_OPEN, ATP_WEEK, ATP_MEMORY, total elapsed time and peak RSS.
Retaining state can raise the memory peak. Keep separate workers if it
does. Preserve final cold verification and Replay.

An independent JavaScript scheduling model preserved all ordered edges in
1,052 cases (120 short and 406 extended ranges, each with reuse off and
on). Python, native execution and the performance impact of these changes
remain unverified. No new Actions run requested.

## Isolate the last five S1 events and the first S2 Draw

The private rollover probe creates a new 384-player career in a temporary
directory. It keeps both W1 events, the W6 bulletin, the W47 major, the W49
Masters, all three W51 sites and the S2 W4 event from the short selection.
Keep every intervening calendar transition. Removing 35 other events changes
the package, entry decisions, ranking history and possible results. This
probe cannot resume or certify the dense season, Best 15 cut or performance.

```sh
export PYTHONPATH=.:src
python -m pytest -q tests/api/test_gen2_dense_w52_rollover.py
python -m tests.support.dense_w52_rollover
```

The explicit play command requires root Replay. It takes no input career
and writes no resumable stage. Expected counts below refer to opened weeks.

| Open | Played | Matches in completed editions | Completed events | Events contributing points |
| --- | ---: | ---: | ---: | ---: |
| S1 W47 | 157 | 157 | 3 | 3 |
| S1 W51 | 472 | 472 | 5 | 5 |
| S1 W52 | 540 | 472 | 5 | 5 |
| S2 W1 | 625 | 625 | 8 | 8 |
| S2 W2 | 625 | 625 | 8 | 8 |
| S2 W3 | 625 | 625 | 8 | 6 |
| S2 W6 | 684 | 684 | 9 | 7 |

W51 has 68 qualification matches and W52 has 85 Main matches. Check
their exact IDs by week after closing all three sites. Keep each completed
event's HTTP results and match summaries unchanged across cold reads.
The W2 results first count in W3 and expire exactly at S2 W3. The W7
result still contributes in S2 W6. Verify all ranked players against the
reconstructed points at each listed opening.

The S2 W4 Draw must bind the following independently read official tables.

| Purpose | Publication |
| --- | --- |
| Main entry | S1 W52 |
| Qualification entry | S2 W1 |
| Main seeds | S2 W2 |
| Qualification seeds | S2 W3 |

Require W51 Main applications, the W52 cutoff, consecutive previous
fingerprints and the exact composite in the Saved Draw. The dense driver
also checks the S2 W1 predecessor against the frozen W52 reference on play,
on backup reopen and in the two-profile comparison.

An independent JavaScript check derived the 684 matches from bracket
occupancy and from field sizes. It checked the expiry rule for 1,372
subsets of completed editions across ten boundaries. These are schedule
and eligibility checks only. Python compilation, simulation, HTTP and
Replay remain pending for this selection. The last dense evidence is W47.
