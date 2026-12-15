# Domain contract checks after independent review

The revised candidate keeps the original nine added critical cases and closes
two gaps found during review. It changes two test functions on the local
branch `suite22/overnight-domain-parity`. No workflow, configuration,
runtime, web tree or prior test input from the integration base changed.

| Key | Commit | Role |
| --- | --- | --- |
| A | `642e209574408af660c8c44713e6e6133812aad9` | Integration base |
| P | `71d491f8c0f710a89fd4464dd46c10bbeccf0dcb` | First local test candidate |
| B | `1b9231731b16feff6b1b1706b003c622035b17ed` | Revised candidate, direct child of P |

The delta from A to B adds 257 lines to five domain test modules. Every
original module remains a byte prefix after normalization of a single added
pytest import in the Finals module. All 19 original test declarations, helpers,
markers, assertions and 28 original cases survive. The delta from P to B adds
11 lines and removes two. The revised tests preserve the earlier test IDs.
The repository Ruff comparison found no new diagnostics. Two previous I001
findings remain. The local measurement scripts passed Ruff.

## Why these changes matter

**Closing Ranking** uses a four-week calendar. The publication order
scores 100, 30, 60 and 15. The first result expires exactly at the boundary.
The best remaining result is between the oldest and newest. Best 1, 2 and 3
count 60, 90 and 105 points and check every counted record. Sorting by
completed week gives the same order as publication week for these inputs.
The oldest-first defect now picks 30 for Best 1. Its Best 2 and 3 totals stay
correct but both ordered record assertions fail. Newest-first picks 15 for
Best 1 and 75 for Best 2. Best 3 still rejects the wrong order. The W4, W52,
W61 and W80 inputs exercise calendar arithmetic.

**Postseason** begins with a deliberately malformed event that remains a direct
negative check of the outer reducer. Full model validation rejects an
inconsistent event and nested Run or Branch earlier. A second attempt now
keeps the original event and all three entries together while supplying a
checkpoint copy with exactly one foreign Run, Branch or fingerprint. Both
attempts must raise the outer identity error with zero continuation calls.
The untouched matching pair must reach the genuine inner reducer once and
reject the first sequence of two against empty history. These synthetic inputs
establish rejection order. They do not prove a valid complete v10 season,
typed deserialization or successful tournament replay.

**The Finals group case** uses six BO5 matches and 18
games. The two ties have wins 2/2/1/1 and points 12/12/6/6. Both direct
winners have a worse rally margin. Legacy Finals, the v2 standings builder
and the v3 calendar group reducer agree on p4, p1, p5, p7. These version
numbers refer to group standings schemas. An earlier proposed score set
would put p1 first in the older engine despite eight group points against
p2's fourteen. Both canonical reductions put p2 first under Master 15.14.
The read-only historical report test distinguishes its Best 12 ranking
from the full season Race. Official Best 15 remains separate. Frozen tied
reserves B, A, C exercise offer order, decline, acceptance and reseeding.

## Healthy local checks

| Run | Passed | Child wall s | pytest.main wall s | pytest.main CPU s | Sum of phases s | Peak RSS KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A forward | 28 | 50.369 | 48.681 | 14.437 | 42.057 | 238704 |
| A reverse | 28 | 41.890 | 40.864 | 13.344 | 38.247 | 239484 |
| A critical | 11 | 4.024 | 2.938 | 1.110 | 0.019 | 58664 |
| B forward | 37 | 46.920 | 44.782 | 13.758 | 38.031 | 238828 |
| B reverse | 37 | 58.499 | 56.870 | 13.862 | 52.943 | 239556 |
| B critical | 20 | 9.546 | 7.009 | 1.248 | 0.047 | 58836 |
| B additions alone | 9 | 7.535 | 5.070 | 1.351 | 0.027 | 58692 |

The reverse runs execute the exact reverse node order, including parameter
cases. The same 17 original cases remain outside critical selection.
Every new case is selected. P passed its fresh critical control in both
orders at 20/20. The full A and B cohorts include both Finals simulations.
The new cases used 0.007890 to 0.026807 seconds of combined setup, call and
teardown per healthy B run. The old planner would use 20 seconds of placement
weight for these five modules after their counts change. Refresh estimates
from full telemetry on a final pin. No planner change is included here.

## Isolated single faults

Each row counts failed calls in one direction. The opposite order produced
identical outcomes and short tracebacks. In the main comparison, the selected
A cohorts detected one of twelve faults in 4 of 53 calls per order. B detected
all twelve in 25 of 81 calls, retaining all original detections. No healthy
case failed or skipped.

| Fault | A | B | Revised observation |
| --- | ---: | ---: | --- |
| Margins ahead of direct wins | 0/3 | 1/4 | Finals line 250 puts p1 before p4 |
| Count every eligible award | 0/4 | 2/7 | Closing line 93 |
| Truncate Best N at two | 0/4 | 1/7 | Closing line 93 |
| Expire one week late | 4/4 | 7/7 | Closing lines 36 and 93 |
| Prioritize recency in the historical report | 0/12 | 1/13 | Report line 330 |
| Offer reserves by ID | 0/3 | 1/4 | Replacement line 210 |
| Reseed by ID | 0/3 | 1/4 | Replacement line 218 reaches field validation |
| Replay before identity | 0/4 | 3/7 | Postseason line 132 |
| Ignore Run identity | 0/4 | 1/7 | Postseason line 132 |
| Ignore predecessor | 0/4 | 1/7 | Postseason line 132 |
| Sort the oldest result first | 0/4 | 3/7 | Closing lines 93 and 94 |
| Sort the newest result first | 0/4 | 3/7 | Closing lines 93 and 94 |

The direct-win fault omits the two full Finals simulations. All other primary
probes cover the affected module. The separate unchanged terminal-result
cohort expands the healthy critical controls to 14/14 and 23/23. Its Best 1
case already detects removal of the cap and newest-first ordering. It accepts
oldest-first and a cap of two. Keep this adjacent coverage.

A separate comparison checked the independent review fixes against P. The
chronological rows reuse the A and B data above. Every extra nested-entry
probe changes just one field used by the guard and retains the original
fallback for the earlier empty synthetic event. All three are detected at the
second checkpoint assertion, line 139, in both directions. The original
malformed-event attempt passes first in each case.

| Isolated fault | A | P | B |
| --- | ---: | ---: | ---: |
| Oldest first | 0/4 | 0/7 | 3/7 |
| Newest first | 0/4 | 3/7 | 3/7 |
| Trust first entry Run instead of checkpoint | 0/4 | 0/7 | 1/7 |
| Trust first entry Branch instead of checkpoint | 0/4 | 0/7 | 1/7 |
| Trust first entry predecessor instead of checkpoint | 0/4 | 0/7 | 1/7 |

## Evidence and limits

The dedicated Git worktree shares the repository object store. Each run
uses a new private export of 667 tracked files from its exact commit,
including the Git blob for `config/points/mvp_points.json` omitted by sparse
checkout. The adjacent cohort adds one file. No other working copy supplies
test inputs. The harness verifies all blobs before and after the single
substitution and after pytest. The observer checks actual test and engine
import locations and hashes. The shared Ruff binary runs on input bytes from
this checkout. No web server or remote operation is involved.

Linux, CPython 3.11.16, pytest 9.2.0, CPU 0, nice 5, hash seed 0, private
temporary storage, isolated HOME and disabled bytecode writes were used.
Contention varied. The 89 pytest processes include 247 successful healthy
calls and 552 calls on altered exports, with exactly 83 expected failures.
These counts include repetitions and overlapping panels. No time savings,
runner-minute estimate, queue time or billing figure follows from this work.
No L5, migration, Save, Restore, Windows, public API, long-season, browser,
release or combined final-head acceptance is claimed.
