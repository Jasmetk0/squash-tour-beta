# Internal export and recovery acceptance

Master v90 §§24.1, 24.2 and 31.41 require three export scopes and an
independent recovery. The six components below extend the same 31-row matrix
as the [calendar checks](CALENDAR_SEMANTICS_ACCEPTANCE.md). The last pre-change
candidate was `704f680b10e041b7b3e5dd7a651419571406149b` in #2105. Its
[results](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48978935730)
remain attached to that commit. Every new collection checks out the precise
candidate, including its Windows baseline and W30, calendar and history jobs.

## Which claims the fixtures support

| Row | Required evidence | What remains open when all selected checks pass |
| --- | --- | --- |
| export_full | Two API cases and the full import browser. Three active Branches in the Saved v2 roundtrip, shared history, stale and dirty rejection, two retained Branches in the browser. | Archived Branches, populated restore checkpoints and complete Package and competition data. |
| export_custom | Two API cases and the custom import browser. Two selected forks, one shared owner dependency and one excluded fork in the API. Foreign IDs, altered selection and stale review rejected. | Explicit selection of checkpoints, history depth and other data. |
| export_compact | Three API cases and the compact download browser. One current non-Viewer head, materialized played fork, isolated reader, corruption, unsaved edits and stale review. | Covers current Saved data and validation only. Import as a playable Run has to be rejected. |
| independent_recovery | The same two full components run once. Source removed, independent target, real process restart, history for every retained Branch and exact match replay. | The missing full-archive content must also survive independent restoration. |

A selected pass sets `component_status=passed` on incomplete rows and leaves
them blocked. A failed component fails each dependent row. A missing component
prevents successful collection. The compact row can pass only on its own pair.
A compact file has no independent-recovery role. Compare, copy, replacement,
backup and return under #2055 are separate production work.

All fixtures use disposable local data and an actual standalone game with
seed 777. The import browser generates its source via HTTP, deletes that SQLite
source and opens an independent target. Chromium checks the English and Czech
review, an altered file, a separate name collision, explicit confirmation and a
lost response with an exact retry. After another backend restart it checks
both histories and replay. The API roundtrip uses fresh interpreter processes
in a separate directory. These are distinct fixtures. Counts and identifiers
must agree within each fixture, not between different games.

The compact browser separately downloads Branch, full and custom archives for
the same reviewed state. It validates the compact file in an isolated Python
interpreter with database access disabled. The second download requires a new
Save and review. The evidence reader verifies both downloads and their parent
link, compares the original head against each archive, then checks the final
Saved graph in the retained source. Its output explicitly records
`playable_recovery=false`.

## Reproduce

Run the repository's `Calendar internal acceptance evidence` workflow on
the intended revision. The normal PR trigger uses the PR head. Jobs run against
their own fresh checkouts. For a local Linux check use Python 3.11, a clean
checkout and the workflow's locked environments. API and browser jobs install
their respective lock files. The browser additionally needs Node 20,
`npm --prefix web ci --ignore-scripts` and
`python -m playwright install --with-deps chromium`. The archive drivers use
Playwright's bundled Chromium. Set `CHROME_BIN` to the installed Chromium
path for the recorded version check. Run browser cases sequentially on a
shared host because the existing drivers use ports 5173 and 8023.

```bash
set -eu
export PYTHONPATH="$PWD/src:$PWD"
sha=$(git rev-parse HEAD)
inputs=$(mktemp -d)
for component in export-full-api export-custom-api export-compact-api \
                 export-full-browser export-custom-browser export-compact-browser
do
  python -m tools.run_calendar_acceptance --expected-sha "$sha" \
    --component "$component" --output "$inputs/calendar-$component-$sha"
done
```

These six directories alone cannot stand in for the combined run. The workflow
downloads each job's bundle into one input directory and runs
`python -m tools.combine_calendar_acceptance --expected-sha "$sha" --inputs "$inputs" --output "$output"`
with a new output directory outside the checkout. The aggregate contains
`result.json`, `matrix.json`, `summary.md` and validated evidence bundles.
Read the collection status, each requirement and the release decision separately.
The calendar import diagnostic can still reproduce #2107 even when collection
succeeds. The owner's merge and release decisions remain independent.

## Evidence integrity

* Each API component collects the planned node IDs independently and then
  executes them with assertions enabled. JUnit must match every node without
  skips, errors or failures. Expected primary database counts are 2, 2 and 3.
* The original browser drivers require new direct children of `work/`.
  The runner derives a per-output name, rejects reused or linked directories
  and retains partial evidence on failure. Original 10, 5 and 9 minute driver
  deadlines apply. W80 retains its separate 18 minute deadline.
* Input and command records include exact source copies, flags, hashes, host,
  elapsed time and logs. A second reader validates the downloaded files,
  screenshot signatures, scope, source identities and Saved bytes. Full and
  custom restores require one matching receipt after retry, preserved target
  conflict, exact Branch heads, Viewer and all logical Saved payloads.
  SQLite checks use disposable copies of the sealed main file plus its recorded
  WAL and SHM. Neither parsing nor composition modifies the archived evidence.
* Raw evidence is internal, contains synthetic fixtures only and follows the
  existing 30-day Actions retention. No external data or dependency is added.
  The [release review](PRODUCT_RELEASE_COMPLIANCE_GATE.md) remains mandatory.
