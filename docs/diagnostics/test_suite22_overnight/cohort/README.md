# Large Initial Cohort browser and Saved country links

**Internal test correction for review.** Base `642e209574408af660c8c44713e6e6133812aad9`. Code `31b4533667b50dbb515a651adb026189692c85e0`. [Evidence](evidence.json) records source hashes, IDs, measured timings, all test attempts and limits. No workflow, runtime, storage, simulation, package, dependency or release policy change. No time saving or release clearance is claimed.

## What failed

[Run 49455216172, attempt 1, job 152238420828](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455216172/job/152238420828) at #2224 `b6881bac54fe7aebef3d4c752df9b51cb6d42403` failed in `admin_world_country_checks.py:155`. The manual workflow elapsed 82 s. The job waited 2 s from creation and ran 78 s (1.30 job minutes), including 39 s for the browser step. Billing is unknown. The scripts, backend and web trees match the base. The failing assertion waited 5,005 ms for exactly one `a[href$="/people/P-2000-POL-0001"]`.

The trace recorded Preview and Adopt with the same 1,000 unique generated players, a successful InitialWorld Save and a 200 response for the first 25 of 552 POL players at that Run, Branch and Saved HEAD. Frame 204 contains 25 corresponding IDs, names and links. Each href continues with `?fromCountry=…`. Both the per-player and final-click suffix selectors from #1407 missed these links. #1656 added the [filtered roster permalink](../../../COUNTRY_SAVED_ROSTER_SEARCH.md) and exact Branch/HEAD return check. See `RunWorldCountrySavedPlayers.tsx` lines 245–249, `countrySavedRosterPermalink.ts` and `SavedPlayerIdentityPage.tsx` lines 108–114. The artifact name `after-restart.zip` comes from the cleanup handler. This failure preceded ranking and restart.

## What the correction proves

- Keep generation, quotas, exact API pages, no prepared identities by default, equality to generated IDs, publication, independent backend restart, source digest and read-only HEAD/World checks. Bind the first roster to the InitialWorld Save receipt. The two ranking saves can advance HEAD before restart, so the reopened roster checks its own authoritative HEAD.
- Match one exact profile href per API-ordered row. Decode the sole `fromCountry` parameter and require the exact Run path, country, players tab, year, country query, page and JSON scope of Run, Branch, HEAD and country. Reject duplicate values, alternate IDs, paths, origins, history or opt-in drift. Query order is immaterial.
- Click the last player, require the complete URL, visible Overview with exact ID and HEAD, a visible exact return href, and retain the unavailable-identity negative. The tracked helper checks ordered ID labels across the table. It does not bind each `small` node to a row or assert display-name text. Generated Run IDs are plain ASCII. The profile path and scope tests cover encoded player IDs and Unicode scope.
- Independent review covered the direct diff and JS encoding. The separate local browser probe also clicked Back and revisited page 1. The hosted helper only checks the return link itself.

## Checks and limits

From the repository root with Python 3.11 and the Fast CI lock, run `python -m pytest tests/application/test_saved_players_inventory.py tests/application/test_country_roster_browser_links.py tests/application/test_saved_player_profile.py`. All 13 passed, including the four new `pr_critical` cases. Those four passed separately without Playwright in 1.68 s. Ruff passed on all three changed Python files. Under single-CPU contention, the 13-case command took 70.71 s wall, 37.13 s reported by pytest and 4.51 s process CPU.

The unchanged frontend suite ran with Node 20 and `npm ci` in `web`. Run `./node_modules/.bin/vitest run --no-file-parallelism --maxWorkers=1 src/pages/countrySavedRosterPermalink.test.ts src/pages/RunWorldCountryRosterSearch.test.tsx src/pages/SavedPlayerCountryRosterReturn.test.tsx`. At 5 s per test, 17/21 passed and the search module alone passed 7/12 on retry. All failures were timeouts. A separate diagnostic run of the search module with `--testTimeout=30000` passed 12/12. The default checks remain unresolved locally. No timeout setting changed in the repository.

For the local read replay, verify `saved_revision_content_hash` on the captured Save. Load the saved initial world, packages, ranking and prospect source through their production loaders. Call `resolve_saved_players_inventory` for POL with offsets 0 through 550 by 25 and the captured owner and revision. Page 1 matched the entire captured response. The 23 pages contained exactly the 552 generated POL identities. Resolve home identities and profiles at zero-based indices 24, 49, 551 and a missing ID. All three positives kept the expected ID, country and revision. The missing identity remained absent.

The isolated Chromium probe mounted the unchanged Run World and Saved Player routes with branch, time, query and language providers. A loopback server returned those immutable projections, captured branch/package responses and empty Follow preferences. The final `verify_positive_world_country` requested pages 1–23 once each from UI and adapter, checked the last profile, then the probe followed Back to page 23 and First to page 1. All 25 hrefs equalled the hosted DOM and the old first-ID selector still found zero. Browser expect timeout was 5 s. Launch and action limits were 120 s. The 76.38 s includes browser startup and local replay. This probe excludes writes, full app routing, ranking and restart. Rerun `prealpha-large-initial-cohort-browser.yml` on the exact review candidate for fresh 1,000-player SQLite evidence. A successful sample from #1576 predates the permalink change and cannot certify this candidate.

## Remaining dispatch gap

All 13 changed files in #1656 missed the workflow paths at that merge, at the base and in #2224. This correction touches `scripts/admin_large_cohort_browser.py`, which is already watched on Ready. Four direct route inputs in [the path history](evidence.json) remain a separate owner decision. Replaying those paths in addition to #2224 adds 19 matches across 611 first-parent merges, 12 across the 425 after #1407, and 2 (#1924 and #1930) across the latest 118. Use `git rev-list --first-parent --merges --max-count=611 642e2095` and each first-parent diff with 50% rename detection and both names. These are hypothetical file matches. At the older 192 s per job, the latest two would add 6.4 job minutes if each ran once. No such expansion is included.

## Reproduce the captured-row check

Use a private temporary copy of artifact `16838534021` from the failed run while retained. Set `ARCHIVE` to the original ZIP. The following reads it in memory from the repository root at the documented code plus this evidence. It prints only counts. After artifact expiry the four committed tests and a fresh hosted run remain available.

```sh
python - "$ARCHIVE" <<'PY'
import hashlib, io, json, sys, zipfile
from pathlib import Path
from urllib.parse import urlencode

from scripts.admin_world_country_checks import assert_country_profile_links

proof = json.loads(Path("docs/diagnostics/test_suite22_overnight/cohort/evidence.json").read_bytes())
expected = proof["captured_table_replay"]
raw = Path(sys.argv[1]).read_bytes()
if not __debug__ or hashlib.sha256(raw).hexdigest() != expected["zip_sha256"]:
    raise ValueError("Use Python assertions and the exact retained artifact")
for name, digest in expected["code"].items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == digest
inner = zipfile.ZipFile(io.BytesIO(raw)).read(proof["hosted_failure"]["artifact"]["trace"])
trace = zipfile.ZipFile(io.BytesIO(inner))
events = map(json.loads, trace.read("trace.trace").splitlines())
frames = [e["snapshot"] for e in events if e["type"] == "frame-snapshot"]
request = json.loads(trace.read("trace.network").splitlines()[3236])["snapshot"]
data = json.loads(trace.read(request["response"]["content"]["_file"]))
run, branch, head = (data[k] for k in ("run_id", "branch_id", "saved_revision_id"))
ids = [p["player_id"] for p in data["players"]]

def walk(node):
    if isinstance(node, list):
        if node and isinstance(node[0], str):
            yield node
        for child in node[1:]:
            yield from walk(child)

table, = (n for n in walk(frames[204]["html"]) if n[0] == "TABLE"
          and n[1].get("aria-label") == "Saved country roster")
body, = (n for n in walk(table) if n[0] == "TBODY")
rows = [[n[1]["href"] for n in walk(row) if n[0] == "A"] for row in body[2:]]
assert len(rows) == len(ids) == 25
assert all(not row[0].endswith("/people/" + pid) for row, pid in zip(rows, ids))

def check(values):
    return assert_country_profile_links(values, ids, run_id=run, branch_id=branch,
                                        saved_head=head, country_code="POL", page_number=1)

def link(pid, source):
    return f"/admin/runs/{run}/people/{pid}?" + urlencode({"fromCountry": source})

_, back = check(rows)
rejected = 0
for i, pid in enumerate(ids):
    href, = rows[i]
    mutations = [[], [None], [href, href], rows[(i + 1) % 25], [link(pid + "0", back)],
                 [href.replace(run, "other", 1)], [href.split("?")[0]],
                 ["https://foreign.invalid" + href], [href + "&fromCountry="], [href + "#bad"]]
    for source in (back.replace(branch, "other"), back.replace(head, "prior"),
                   back.replace("/POL?", "/CZE?"), back.replace(run, "foreign"),
                   back + "&spPrepared=1", back + "&spPage=2", back + "&revision=rev",
                   back.replace("2020", "2010"), back + "&spScope="):
        mutations.append([link(pid, source)])
    for bad in mutations:
        try:
            check(rows[:i] + [bad] + rows[i + 1:])
        except AssertionError:
            rejected += 1
        else:
            raise AssertionError("Unexpected acceptance")
assert rejected == 475
print(len(rows), rejected)
PY
```
