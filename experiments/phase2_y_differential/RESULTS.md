# Y · measurements on 30 December 2026

**Internal diagnostic evidence only.** No production changes. Read the
[design](DESIGN.md) for what each operation and comparator covers.
[Machine evidence](manifest.json) records the exact commits, source trees,
scenario and stream SHA-256, local report sizes and hashes, commands and
observed counters. Reports and temporary databases are excluded from Git.
Timing and resource hashes will change on reproduction.

## Test environment and scope

Windows x64 10.0.19045, CPython 3.12.10 MSC 1943,
`.cp312-win_amd64.pyd`, SQLite 3.49.1. The engine extension was disabled.
Process affinity mask 4095 exposed 12 logical CPUs. The available Job CPU
rate-control flags were zero. Physical memory 15.85 GiB, free disk about
219 GiB at intake. No other large Python or build job was observed before
the timed series. Background load, antivirus, thermal behavior and OS cache
were not controlled. Experiments ran serially. Reduction time includes
ordinary workstation activity and is not a benchmark.

Base `ecdf78ffa25f32352c27218dd91f1fd3f3369db0` is the merge of #2487
on top of #2478. The local tracking ref was stale. The live base and parent
were verified independently. The first core measurements used
`e13ede5f5902a6097ed4c9437b2af2fc9a3591c3`. The expanded corpus and controls
used `eee846e1e3a1316828ac6112a08a035b37007812` with the same executable
module fingerprint. The engine remained pinned. No historical ATP packages,
actual user data, third-party downloads, GitHub jobs or live API servers.

## Sporting checks

| Local label | Case and profiles | Legs | Observations per leg | Outcome |
| --- | --- | ---: | --- | --- |
| aa | W52 v2 quick, off/off | 4 | 5 operations, 189,835 B | PASS |
| profile | W52 v2 medium, off/fast | 4 | 13 operations, 2 slots, 3 matches, 144 rallies, 2,815,255 B | PASS |
| replay | W61 v3, off/fast | 2 | 19 operations, 4 slots, 6 matches, 360 rallies, 6,623,399 B | PASS |

The generated case `cross` (generator seed 7, W61, logical-week.v2) compared
the exact base to `a67574fa6f28b89820ff3126b68d9f07d05cae7f`. Both sides
passed 16 checkpoints with 3 matches, 165 rallies and identical 3,237,685 B
streams. This tests source selection across real commits. The #2487 changes
are in the Admin API, outside this particular command path.

All legs of each series had exactly equal streams. W61 includes a preserved
source pointer through fork, two rounds, a restore to the draw, two newly
played rounds, a ranking publication, cold restart and full root audit of
the short branch. The totals count performed work, including replayed rounds.
There is no season rollover or coverage claim for a large career. The W52
fixture is fictional and uses the built-in FAX world.

## Counterexample

The injected B-side change is made to an observation **after** real execution.
The original syntax is in [long.json](corpus/long.json). The generated
[witness](corpus/minimized.json) ends after the first slot. In both, index
7 is `semis`. The JSON Pointer is
`/matches/native-cup:sf1/result/rally_log/events/1/rally_seed`.

| A | B |
| --- | --- |
| 267369463105185012471595213792068704612 | 267369463105185012471595213792068704613 |

The reducer took 217.480 s (219.099 s including setup and cleanup).
It ran 18 independent A/B trials under a 24-pair budget, reused one
cached decision and skipped 25 dependency-invalid proposals. 40 → 20 → 10
→ 8 operations, an 80% reduction. The original included 29 deliberate
read probes. Five shorter trials passed and were rejected. Four smaller
initial populations changed the exact values, so all four were rejected
even though the same field differed. The surviving population is 12.
This is 1-minimal in the tested command and population grammar. Most removed
actions were cheap. An 80% reduction in operations does not imply an 80%
reduction in elapsed time.

## Performance

All figures below are per leg. Two pairs in ABBA order give only n=2
per mode. The p95 is the observed maximum. The paired ranges describe
these samples only. An isolated AB run has one observation per mode.

| Medium W52 | off | fast |
| --- | ---: | ---: |
| Process wall p50 / p95, s | 9.208 / 10.353 | 8.251 / 8.283 |
| Tree CPU p50, s | 7.797 | 12.219 |
| Sum of operation wall p50, s | 2.326 | 2.283 |
| Sum of capture wall p50, s | 2.209 | 2.220 |
| Concurrent sampled working set p50, MiB | 244.4 | 465.2 |
| Job commit peak p50, MiB | 230.0 | 411.3 |
| Job transfer reads p50, MiB | 22.4 | 44.7 |
| Processes per Job incl. venv | 2 | 6 |
| Monitor sample wall p50, ms | 55.0 | 55.1 |
| Final SQLite file, B | 471,040 | 471,040 |

Paired wall ratios B/A ranged from 0.800 to 1.020. The semifinal step alone
took median 275 vs 345 ms. The conservative local signal did not trigger
on this step. These observations cannot select a default profile. W61 replay
took 24.599 vs 23.513 s wall and 21.781 vs 33.172 s Job CPU in one AB pair.
The process totals include imports and separate cold probes.

**Lab throughput.** For the same full medium traces, alternate decoding
both sides with decoding only one side after exact byte equality.
Across eight measurements per method, medians 205.60 → 109.68 ms, ranges
192.10–218.73 and 107.79–121.74 ms. This reduces local matching work by
about 47% on the equal case. Different frames always decode both sides.
No engine computation, history parsing or validation was bypassed.

### Short witness against a known cost

Six additional verified L5 opens in B immediately after week2 model redundant
work in the lab adapter. The clean and perturbed cases use off/off. Both
prefix and replay start with the same three W61 operations and seed. All
four legs of each case agreed on every sporting byte. The complete series
cost includes setup, processes, comparisons and cleanup.

| Case | ABBA wall, s | Week2 median A / B, ms | Paired B/A range | First flag |
| --- | ---: | ---: | ---: | --- |
| short_clean | 24.395 | 36 / 37 | 1.006–1.030 | none |
| short_bad | 26.271 | 38 / 836 | 20.14–23.99 | week2 |
| replay_bad | 95.484 | 38 / 802 | 19.58–23.04 | week2 |

The prefix caught this particular injected cost with 72.5% less total time
than extended replay. A comparison of process totals alone was misleading.
The short perturbed process wall ratio had median 0.997, range 0.829–1.165.
There was no false positive on the short clean case, and neither of these
two injected witnesses missed the cost. This tiny set cannot estimate a
general false-negative rate. A witness ending before a later defect has
no power to detect it. The injected work was real verification, not a
production performance regression.

### Repeat measurement without injected work

Two fresh medium ABBA blocks, `abba_final` and `abba_confirm`, used the
same lab build `faae7f2e958e25fc93e5bcc37c0907a3e330ee75`.
All eight full traces matched, 2,816,676 bytes each. The same final-round
operation (index 8, Preview + Execute + Save) was flagged in both blocks.

| Block | Final off / fast p50, ms | Paired fast/off range | Whole-leg off / fast p50, s |
| --- | ---: | ---: | ---: |
| abba_final | 285 / 382 | 1.31–1.37 | 9.32 / 8.60 |
| abba_confirm | 281 / 440 | 1.41–1.72 | 9.12 / 8.49 |

The earlier `profile` block also measured a slower final in each pair,
but its observations did not clear the cross-sample margin. The heuristic
can miss a repeated difference, particularly on a noisy host. These
short synthetic Python-fallback results warrant investigation of this
operation if the profile is evaluated again. They do not identify a
cause, predict performance with the compiled extension, establish a
production regression between two versions, or justify a policy change.

## Negative controls and follow-up checks

The direct command control changed the actual semifinal input seed in B
from 231 to 232. It preserved the observed totals of three matches and
144 rallies and the size of the SQLite file. The Saved roots differed.
The first diagnostic reported a changed tour fingerprint. After recording
the supplied arguments explicitly, the same control located
`/request/seed` at operation 7. The separate copied-observation witness
identified slot 4, native-cup:sf1, game 1, rally 2. In that case the
two actual SQLite roots stayed equal, as expected. No mutated engine
code or database was published.

On `c3db27eb7cb2e90d9b6e017a4097d1d80c15ffc6` the repeat of W61 replay
passed with the same Saved root and 6,625,000 B per trace, including
the extra input evidence. That build also exercised these controls.

| Control | Observed outcome |
| --- | --- |
| Truncated B trace | INCONCLUSIVE despite two zero worker exits |
| Abrupt B exit 73 | INFRA ERROR |
| B blocked until its 12 s budget | INCONCLUSIVE at 12.002 s |
| 1 MiB aggregate budget | INFRA ERROR on A, B NOT RUN, 3,292,401 B observed |

The aggregate check caught the disk fault but sampled it too late to prevent
the large write. Commit `faae7f2e958e25fc93e5bcc37c0907a3e330ee75` checks
the trace allowance before writing a frame. The same 1 MiB case stopped
after draw with 720,570 B sampled, worker exit 6 and CLI exit 4. A combined
filesystem quota is still outside this runner. See `disk` and `disk_final`
in the manifest.

## Failures encountered

* Sandbox WinError 5 prevented access to newly created private Python
  temporary directories. The affected attempt was stopped and two empty
  test directories removed. Windows tests and experiments used the ordinary
  local interpreter outside that restriction.
* The first ad hoc adapter used history_receipt on an active slot and got
  None. Taking IDs from the actual Execute reply and using match_detail fixed
  the probe.
* An early Saved drift check compared active and archived model JSON bytes.
  After W4 publication the first semifinal and final had differently ordered
  keys in sets_won. Full object comparison found no sporting change. Y checks
  both exact canonical content across phases and raw model JSON hashes at
  the same retrieval phase across peers.
* Independent review caught a comparator that trusted equal sealed bytes
  without validating JSON structure. Identical malformed frames now fail
  closed. A second review added point reconstruction after demonstrating
  that an interior score error could disappear at game end.
