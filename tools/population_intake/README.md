# MA-09-0009 · population experiment

This internal diagnostic estimates the non-retired roster, **including prospects**.
It does not establish FAX or ATP acceptance, forecast the number of professionals,
or select a growth rate. It reads a local World package and writes JSON to stdout.
It never opens an existing career, plays a match or writes a Run. Use the project's
locked Python environment from the repository root.

```bash
export PYTHONPATH=src:. PYTHONHASHSEED=0 BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_NATIVE=0
python -m tools.population_intake --world official_fax_world --weeks 52 --offset 1 \
  --start 2030 --seasons 2 --seed 3136 --pool 24 --target 200 \
  --demand tools/population_intake/example.json > /tmp/opening.json

python -m tools.population_intake --world official_fax_world --weeks 61 --offset 37 \
  --start 2030 --seasons 200 --seed 5267 --pool 1000 --target 50 > /tmp/study.json

python -m pytest -o addopts= -q tests/tools/test_population_intake*.py
```

All counts in these examples are diagnostic inputs. No parameter is a proposal.
Omit `--target` to exercise the logical-week.v2 default with no planned arrivals.
Supplying it selects sport-rng.v3 and sport-math.v3.candidate.1 in the experiment.
The full plan includes the opening week's birthdays. Add `--skip-opening` to
measure the historical omission with the same initial pool and later plans.
This switch has no effect on the engine. A target is a base value, not a fixed
annual count. The native volume policy applies variation and growth. If it would
exceed the reviewed annual maximum, stdout contains only completed seasons,
`status=native_annual_limit_exceeded` and the zero-based index of the first
unmodelled season. Exit 2 flags that incomplete result. Invalid inputs also exit
2 with a diagnostic. Check status and the return code before comparing horizons.

## Offline chart

Open the generated HTML in a browser to explore one experiment in Czech.
Change the selected season with the slider or arrow keys. The metric selector
switches between active population, arrivals and retirements. The report
includes the original data and runs entirely locally without a service.

```bash
python -m tools.population_intake.report < /tmp/study.json > /tmp/study.html
```

A World must supply a native player identity configuration. The original
`real_world` package lacks it. Use a configured World such as
`official_fax_world`, `atp_earth` or `fifa_earth`. These exercises test
demographic portability, independent of any event or competition rules.

## Reading the results

* `initial` is the generated pre-intake pool. The preview uses the native pool
  generator for the selected World, W, offset, start year, seed and pool size.
  Its fingerprint belongs to a study preview without a stored cohort catalog.
  This is the current generator, not the future fully historical start model.
* Each season has zero-based `season_index`, opening year, count before W1,
  planned and admitted counts, omissions, retirements, end-of-season active
  population, exact age counts and geographic regions including zeroes. The
  `weekly` rows use the top-level `weekly_columns` and one-based season weeks.
  Everyone advances on their actual year week. At opening, initial ages already
  include that week. Later birthdays and automatic retirements take effect before
  that week's capacity check. The retirement age comes from the opening policy.
* The reduced planner reuses native volume, country allocation and prospective
  identity functions. It skips future profile materialization and validates
  identity uniqueness over the entire horizon. `admitted_sha256` hashes UTF-8
  lines of season week, country and ID separated by tabs, in week, country and
  local sequence order. Tests compare all IDs, countries, dates and weekly counts
  to full annual materialization. Check these tests after generator changes.
* `estimated_population_admissions` counts admitted players whose birth-year
  population was estimated by the native resolver. Future seasons can reuse the
  nearest authored data. Native country ratings also have endpoint handling.
  Differences between packages may reflect data coverage and integer allocation.
  The study does not synthesize missing histories.
* No simulation of future Turn Pro decisions, voluntary exits, eligibility,
  Entry, rankings, draws, match load, results or Health. No policy changes,
  automatic source creation, new Tours or inference of approved calibration.

## Capacity scenarios

Supply an optional JSON list as in [example.json](example.json). A row identifies
a tournament by `season_index`, `week` and unique `tournament` within that week.
Set `category` and positive integer `places`. Optional `min_age` and `max_age`
are inclusive. `region` must match the World geographic label exactly. All rows
in the same week are treated as simultaneous. Separate weeks have independent
supply. These are hypothetical demands supplied by the analyst, with no imported
event, brand, draw or lower Tour rules.

`capacity` reports each event on its own, each category in isolation and the
joint maximum number of distinct players who could fill the requested places.
An integral maximum flow accounts for overlapping age and region groups.
Shortfalls cannot be added across these views. A positive joint shortfall is a
lower bound on missing players under the given constraints. Zero leaves open
whether actual professionals would be eligible, available and willing to enter.

## Separate SQLite verification

The product change is isolated in commit
`5daf0785624d5416ee573bda2c4303ad29565b08`. It includes the opening integrity
and automatic Entry tests without depending on this tool. Newly reviewed L5
commands with explicit v3 intake carry `opening_intake.v1`. Re-run Preview
before confirming a new career. Existing Saved careers keep their original
command, source, opening and extension prefix. Do not repair old data in place.
A reader predating this change cannot read the new W1 lifecycle v5.

Run all added tests with the following command. In addition to the direct
matrix, pytest exercises W52/O1 and W61/O37 from opening through a real Save
each week and the next season's opening, then restart and full Replay.
These bounded career checks do not replace full sporting acceptance.

```bash
python -m pytest -o addopts= -q tests/tools/test_population_intake*.py tests/experiment_gen2/test_gen2_intake*.py
```

The following command runs the strict MA-09-0009 matrix against the current
engine and returns a failure if even one planned ID is missing. It uses
disposable SQLite careers on W/O 1/1, 2/2, 4/3, 52/1, 61/37 and 80/80. The
first three cross a real Season Transition. The others cover W1 and W2.
Both full seasons of signed dates are compared with the native generator.

```bash
python -m tests.experiment_gen2.test_gen2_intake_boundaries
```

To test backward compatibility, create the private fixtures using the driver
above the original source tree at commit
`ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. From this checkout, set
`BASE` to an independent checkout of that commit, using the same locked
Python interpreter for both commands. The first call uses the original src
with the new test harness. The second uses the current src. Keep these
synthetic files outside Git. Run only on a trusted test database.

```bash
d=$(mktemp -d)
for w in 1 2 4 52 61
do
  mkdir "$d/$w"
  PYTHONPATH="$BASE/src:." python -m tests.support.gen2_intake_check create "$d/$w" "$w" || exit 1
  PYTHONHASHSEED=13 PYTHONPATH=src:. python -m tests.support.gen2_intake_check legacy "$d/$w" "$w" || exit 1
done
```

Only legacy mode permits the historical W1 omission. It first requires the
exact pinned root. The test copies a closed fixture, then performs real Save,
Fork from W1, Restore, deterministic re-execution, read-only extension review,
historical Lifecycle and Health inspection and Replay on both timelines.
