# Internal Admin Shell acceptance at 1,000 players

Master v90 §§31.3 and 31.41 and the [test policy](PRE_ALPHA_TEST_POLICY.md)
separate the release-scale Shell check from the routine 64-player browser
workflow. The calendar workflow now schedules one dedicated Chromium job for
`shell_1000` on the exact candidate commit. The ordinary Shell workflow, Fast
CI and the browser driver keep their existing settings.

The [first browser attempt](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48991720965/job/150687906560)
stopped at the shared-fork alert before population creation. It displayed
`Saved player HEAD belongs to another Run/Branch` as returned by the production
Run Home reader. This candidate takes the same single expectation correction
as [#2081](https://github.com/Jasmetk0/squash-tour-beta/commit/b3e673c619efc99ee25f57fa9e13ed9e0e8251e6).
The direct HTTP 409, exact `saved_players_inventory_unavailable` code and
visible alert assertions remain mandatory. No fallback or extra wait is used.

## Reproduce the dedicated component

Use a clean Linux checkout with Python 3.11, Node 20, npm and two available
loopback ports (8001 and 5173). As in the workflow, use a disposable virtual
environment outside the checkout. Install the existing locked dependencies
and the matching Playwright browser. The following commands assume the host
already has the Chromium system libraries used by the workflow.

```bash
set -eu
inputs=$(mktemp -d)
python3.11 -m venv "$inputs/venv"
. "$inputs/venv/bin/activate"
python -m pip install --only-binary=:all: --require-hashes --no-deps -r .github/requirements/saved-branch-browser.lock.txt
python -m pip check
npm --prefix web ci --ignore-scripts
python -m playwright install chromium
export CHROME_BIN=$(python -c 'from playwright.sync_api import sync_playwright; p=sync_playwright().start(); print(p.chromium.executable_path); p.stop()')
export PYTHONPATH="$PWD/src:$PWD"
sha=$(git rev-parse HEAD)
python -m tools.run_calendar_acceptance --expected-sha "$sha" \
  --component shell-1000-browser --output "$inputs/calendar-shell-1000-browser-$sha"
```

The component owns the disposable FastAPI service, Vite and the data root.
It checks both endpoints and starts the original
`web/acceptance/prealpha_shell_browser_smoke.py --population-size 1000`
with explicit URLs and artifact location. The browser has 1,200 seconds.
The full hosted browser job has 25 minutes including setup and upload. The
workflow retains evidence even when the driver fails. Keep other services
off those two ports. A partial result cannot satisfy the row.

## What the row covers

* Original Shell navigation, empty Run and Viewer behavior, history,
  comparison, draft guards and the browser's real Czech and English flows.
* A generated 1,000-player population in a disposable W52 Run starting in
  2030 at Year Week 35. Preview, adoption, explicit Save, reload, initial
  Health, one reviewed Health edit and a three-to-five season extension.
* A match fork from the original Saved population. A separate four-player
  knockout fork from the extended Health revision with a three-match replay,
  prepared points and Signed standings. Extension to six seasons across all
  Branches, two continuation matches, Saved sporting Week 2 and replay.

The reader checks the original driver and source hashes, command, status,
service parameters, completion log against the browser JSON, empty browser
error list, all 19 PNG signatures and the SQLite inventory. It copies SQLite
with any WAL/SHM companions into isolation and checks the database, Run and
Branch ownership, revision chains and both fork origins. It decodes physical
Saved payloads and compares distinct player IDs across opening, both Health
Saves and sporting Week 2. The aggregate repeats the checks on downloaded
artifacts and rejects a different head or configuration. Synthetic tests
exercise the rejection paths only.

## Limits

Browser reloads and this read-only SQLite inspection cannot certify a fresh
production API restart. Sporting preparation covers a specific checkpoint,
with neither an official Week or Season Transition nor healing claimed.
Prepared points stay unpublished. Manual-pair browser acceptance, W80, full
regression, two imported ATP seasons, 25 reference FAX seasons and reference
Windows measurements have separate requirements. A successful collection
can still document failure of another row such as #2107. All inputs are
internal disposable fixtures. No package rights or distribution clearance
are granted and release approval stays false.
