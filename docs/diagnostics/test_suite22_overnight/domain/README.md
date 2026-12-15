# Nine additional checks for sporting and reporting rules

This is an additive change against `642e209574408af660c8c44713e6e6133812aad9`.
All five modules retain their original 28 cases. The critical subset grows
from 11 to 20. The other 17 keep their existing selection.

| Production path | Missing observation | New cases |
| --- | --- | ---: |
| Finals group standings | Two actual two-way ties, direct winner behind on rally margin, six completed BO5 matches | 1 |
| Calendar closing Ranking | Exact expiry and counted contribution order with Best 1, 2 and 3 | 3 |
| Historical RankingRaceEngine report | The seventh event scores less. Best 12 drops it while Race keeps all 13, each exactly once | 1 |
| World Tour Finals replacement | Equal scores, opposite ID order, decline, acceptance and reseeding | 1 |
| Postseason knockout | Foreign Run, Branch or predecessor rejected before continuation, including an internally consistent event with a mismatched checkpoint | 3 |

The Finals ties also agree with two calendar standings implementations.
The case with unequal group points in [the earlier review](prior-review.md)
remains a discrepancy for Work. Official Best 15, successful postseason
replay, Gen II L5 and storage migrations require separate evidence.
None of these tests changes a policy, removes a case or alters application code.

## Final local replay

A, P and B are pinned in [the earlier comparison](prior-review.md).
The [first review](review-71d.json) identified two missing negatives.
The [second review](review-1b9.json) checked the B evidence after those fixes.
C is `790d99618221ede32acd4c9a53e8fe0c5214481f`. It factors the thirteen
tournaments into a fixture builder and checks the actual length of the
Race contributions as well as their identities and reported total.

| C run | Passed | Child wall s | pytest.main wall s | pytest.main CPU s | Sum of phases s | Peak RSS KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Forward | 37 | 57.253 | 55.779 | 14.182 | 49.814 | 238896 |
| Forward repeat | 37 | 43.813 | 42.695 | 14.081 | 39.807 | 238860 |
| Reverse IDs | 37 | 33.608 | 32.498 | 13.193 | 29.149 | 239404 |
| Critical | 20 | 3.490 | 2.346 | 1.068 | 0.016 | 59012 |

The after-run comparison of the first green set initially stopped because
the report test moved from line 307 to 319. It passed on repetition with
that single location adjustment. The node IDs, markers, fixtures and ordering
are identical to B. The setup, call and teardown statuses have been checked.
The timings reflect different host contention. No CI saving is inferred.

In both directions the selected original cohorts detect one of twelve
primary faults. B and C detect all twelve. Three further substitutions
use the first match in place of its checkpoint. B and C detect all three.
A six-process follow-up isolated an additional defect. Appending the last
Race contribution twice while keeping its summary unchanged passes all
12 original report tests and all 13 at B. C rejects it on the new length
assertion in both directions. All changes to the engine for these experiments
existed only in fresh disposable exports outside the development checkout.
This comparison covers the listed cohorts. Neighboring tests independently
catch some of the same defects.

## Inspect or repeat

[contracts.json](contracts.json) gives the link from each test to the
original contract, the C roster and the sixteen perturbations.
[observations.json.gz](observations.json.gz) has one JSON object. Its
`receipts` member contains all 129 pytest runs, comprising 89 for the earlier
comparison and 40 subsequent checks. These include repeated and overlapping
panels. Each entry has the commit, imported sources, node order, phase
outcomes, durations, process metrics, block I/O counters and raw report digest.
The earlier references retain their own line numbers and scope. No platform
billing or external release approval follows from these local synthetic runs.

From a full checkout at C, with the reviewed Fast CI Linux lock installed,
the healthy cohort can be reproduced with the following command.

```bash
PYTHONPATH=src:. PYTHONHASHSEED=0 python -B -m pytest --strict-markers -p no:cacheprovider \
  tests/domain/test_finals_engine.py \
  tests/domain/test_calendar_season_closing.py \
  tests/domain/test_ranking_race_engine.py \
  tests/domain/test_world_tour_finals_race_replacement.py \
  tests/domain/test_calendar_postseason_knockout_version.py
```

Append `-m pr_critical` for the smaller panel. The recorded runs used isolated
exports of the exact source blobs, separate temporary directories and the
same observer on Linux with CPython 3.11.16 and pytest 9.2.0. None of the
fault experiments replaces the healthy checkout or a required release gate.
