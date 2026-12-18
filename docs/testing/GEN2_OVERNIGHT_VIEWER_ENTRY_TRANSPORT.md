# Managed Gen II Viewer Entry transport

This adds a read-only API and page to the existing isolated loopback Managed
Gen II pilot. Open **Published entries** next to a supported Run in its local
catalogue, or visit `/viewer/gen2/runs/{run_id}` directly. The page shows the
currently certified saved revision and pins item navigation, pagination and
shareable revision links to the revision returned by the server. It is not
rendered inside the stock layout and does not fall back to stock APIs.

This does not change stock Viewer routing, write or switch a Viewer Branch,
introduce production/public-network hosting, or add supported profiles. The
native Viewer transport is usable for already supported synthetic Entry
Portfolios, not arbitrary package imports.

`GET /viewer/gen2/runs/{run_id}/entries` returns the public Entry editions at
the latest verified Saved Viewer head. Add `edition_id` for one Edition's
paginated public applicants. Optional `revision_id` gives the exact historical
Saved view in that same Viewer lineage, not arbitrary Branch traversal or a
complete graphical Week selector. `limit` is bounded to 30. Pagination can be
pinned with the returned `revision_id`; clients should retain it, so a newer
publication cannot shift subsequent pages.

The page also offers **Official ranking**. The tab preserves the verified
revision when switching between views. `GET /viewer/gen2/runs/{run_id}/ranking`
uses the same authority and accepts only `revision_id`, `offset` and `limit`.
It publishes the latest official weekly snapshot from that selected Saved
state, not an earlier ordinal combined with later names or provisional
results. It returns only the ranking Week, position, player identity/display
name and official points. No fingerprint, discipline detail, ranking inputs,
contribution rows, Race standings or Season Closing Ranking are returned.

The Official ranking page links to **Ranking history**. The separate
`GET /viewer/gen2/runs/{run_id}/ranking-history` lists one immutable link per
actually Saved weekly publication, newest first. It chooses the oldest active
Saved revision of each week, not every Save, never an intermediate draft week,
and omits every abandoned Restore revision. Each returned week is checked
against the exact signed Official Ranking blob in that publication's manifest
and contains only `season_index`, `week`, and the target `revision_id`.
Continuations require the original anchor `revision_id` plus the previous
page's `next_before_revision_id`; stale/foreign/nonpublication cursors fail
closed. Entries use their own Edition-specific publication index.

History authenticates the physical chain once (O(number of Saved headers),
as the existing Viewer already does), walks the active Restore lineage, and
opens at most the current and selected anchor runtimes. It reads at most 128
lightweight manifest positions and validates at most 10 ranking snapshots per
request, not a full runtime per historical revision. It checks every scanned
active edge for monotonic Week and unchanged same-week ranking digest. If it
cannot prove a week's publication boundary before the scan limit, it doesn't
invent a link. `history_limited` makes incomplete pages explicit, including
pages that have not yet found any publication. When more verified scanning
can make progress, `scan_continuation` reopens the same Saved anchor and
resumes at the previously verified edge. It does not expose a mid-week
revision ID or replace canonical weekly links. A newer Save does not move the
anchor; an abandoned Restore future is still unavailable.

The app issues random opaque continuation tickets across all Runs. Its one
in-memory cache is limited to 128 tickets, each valid for 10 minutes and bound
to Run, Viewer Branch and the exact anchor revision/root. Resumption first
re-authenticates the active lineage, then rereads the bound starting manifest
and checks every new edge. The browser keeps the ticket in a URL fragment
and sends it only in the `X-Gen2-Viewer-Scan` header, not a server request URL;
shareable revision links do not include it. An expired, evicted or restarted
ticket can be replaced by restarting from the same Saved revision or opening
the latest history. Nothing is written to career storage. Master §§6.2–6.3
require choosing an actually generated historical Week without future data;
the dense-week continuation preserves that boundary. The local HTTP test
uses the existing small real signed Viewer/Restore career with a test-only
three-manifest scan budget. It verifies the header/anchor across an appended
Save, canonical manual pagination, explicit restart after process loss, and
rejection of a ticket from a same-week future discarded by Restore. With the
existing browser opt-in, that same small fixture (not a second simulation)
also checks the actual Chromium gesture on the built shared bundle, including
the fragment-to-header hop and recovery after process loss:
```sh
PYTHONPATH=src:. SQUASH_MANAGED_BROWSER=1 CHROME_BIN=/path/to/chromium \
  python -m pytest -q -o addopts= tests/api/test_gen2_managed_viewer_entries.py -k only_reads_saved
```

A published Edition also offers **Entry history**.
`GET /viewer/gen2/runs/{run_id}/entry-history?edition_id={edition_id}`
uses the same Saved authority and scans only the active history of that Edition.
It requires a content-addressed Saved decision step and an exact matching
signed receipt for the active portfolio and applicable Edition slot. The
request must match the receipt; the recorded portfolio result must validate.
A malformed non-object Saved step fails closed. Well-formed unrelated steps
do not become publications. The endpoint never publishes the receipt or any hidden decision input. An
unannounced or unknown Edition returns the same empty history shape. Per Save,
only the last applicable slot can be offered; there is no link into an
intermediate draft. Each link reopens the existing public Entry projection on
that exact revision, so display names and statuses do not come from later Saves.

Each page authenticates the existing Saved lineage, then inspects at most
128 headers and 128 step blobs (combined with cursor review) and returns at most
10 links. On a scan limit it does not partially inspect a large Save; it returns
verified rows with an explicit incomplete indicator. The cursor requires the
same anchored revision and must itself be an actual publication for the chosen
Edition. This is not a timeline for unsaved, post-draw Admin overrides or
arbitrary package formats.

A published draw offers **Edition scores**. Its API is
`GET /viewer/gen2/runs/{run_id}/edition-scores?edition_id={edition_id}` and it
accepts the same explicit Saved revision plus an offset/limit (eight rows max).
A draw by itself is not a result; the Edition must have a confirmed **Saved**
result. The existing verified Edition projection binds the result to the
original draw, and the authenticated accepted match in its actual GlobalSlot
binds the two participants, winner, play Week and slot. The page shows games
won and, if recorded, a sporting retirement marker without cause. It never
builds a score from a walkover, a planned match or an unfinished Edition. It
does not return match IDs, replay, rally details, seeds, Health, internal
attributes, or scoring inputs. The page is intentionally narrower than the
general Scores product defined in Master §§6.3, 7.2 and 23.9.

The registered opening Branch must match the Viewer Branch in the authenticated
current Saved payload. A different Viewer pointer fails closed rather than
letting the registry choose a different timeline silently. The isolated pilot
does not yet register an alternate Viewer Branch. A private fork's head cannot
be requested even when it exists in the same Run. After Restore, the Viewer
walk jumps to the exact authenticated target of that Restore. Revisions in
the superseded future (even in the same Week) remain in Admin audit/history
and are not readable through Viewer. The implementation opens a
separate SQLite read-only connection and never replays or presents a Working
Draft. It reads a consistent SQLite snapshot, authenticates the selected
lineage/revision and checks the current pointer again before returning. Existing
loopback host/origin restrictions and no-store headers apply. No Admin
freshness token, journal, private priority, AI score, lock state or result proof
is returned.

Master §§2.2, 6.3, 7.2 and 15.1 govern this slice: public lists only after their
Saved commit, historically frozen on the selected lineage, one current Viewer
Branch with no writeback. §§6.5 and 18.1 distinguish the published weekly
Official Ranking from other ranking products and unpublished inputs.

Local acceptance, exact commands:

```sh
(cd web && npm run build)
PYTHONPATH=src:. SQUASH_MANAGED_BROWSER=1 CHROME_BIN=/path/to/chromium \
  python -m pytest -q -o addopts= tests/api/test_gen2_managed_viewer_entries.py
(cd web && npm exec vitest -- run src/pages/gen2/ManagedGen2Pages.test.tsx --maxWorkers=2)
```

The test drives a real native HTTP/SQLite tournament, reads before and during a
dirty Working Draft, Saves the successful publication, navigates to the old
revision, forks in Admin, restores within that Week and checks cold restart.
It also checks private-fork and selector refusals, response allowlists, and
unchanged SQLite/WAL content on Viewer reads. A new empty WAL sidecar is equivalent to absent for this
check; no frame is written.

The Chromium test uses the finished, locked web build on the same origin. It
opens through the catalogue, follows links pinned to immutable history, checks
that the earlier page shows only the already published Edition/applicants and
that an unavailable revision does not display stale content. It follows the
Official ranking link into the same Saved revision and verifies latest Week 9
differs from the earlier Week 3. Native tests additionally compare actual
positive points against the Saved Admin projection, prove W2 is invisible
until Save, verify pagination and reject foreign or superseded revisions.
Network capture
requires GET only. Run locally with `SQUASH_MANAGED_BROWSER=1` and an available
`CHROME_BIN` after building the web app. No hosted Actions, private careers,
Windows, full stock Viewer navigation or public-network deployment are tested.

To verify publication links, paging, scope exclusions and the hard scan
budget without rerunning Chromium:

```sh
PYTHONPATH=src:. python -m pytest -q -o addopts= \
  tests/api/test_gen2_managed_viewer_entries.py \
  tests/api/test_gen2_managed_viewer_history_guard.py tests/api/test_gen2_managed_entry_history_guard.py
(cd web && npm exec vitest -- run src/pages/gen2/ManagedViewerEntries.test.tsx --maxWorkers=1)
```

## Managed Viewer bootstrap isolation

The existing exact Managed Viewer path moves from the stock `App` routes to
one lazy sibling of the existing stock wildcard in the same browser router.
Paths outside that exact shape still use the original `App` layout and its
redirects, including nested stock Viewer and legacy Admin URLs. There is no
pathname sniffing, change to which HTML the servers provide, alternative
static asset mount, or change to the Viewer/Managed/stock authority. The
root StrictMode/QueryClient provider and shared CSS are unchanged; the
Viewer retains its own LanguageProvider. The catalogue imports only a
route string from the small route module, not a component from the Viewer.

Acceptance, in a free local execution slot, from the exact candidate:

```sh
(cd web && npm run build -- --manifest)
node web/scripts/check-managed-viewer-build-graph.mjs web/dist/.vite/manifest.json
(cd web && npm exec vitest -- run src/browserRoutes.test.tsx src/App.runtimeSmoke.test.tsx --maxWorkers=1)
PYTHONPATH=src:. SQUASH_MANAGED_BROWSER=1 CHROME_BIN=/path/to/chromium \
  python -m pytest -q -o addopts= tests/api/test_gen2_managed_viewer_entries.py \
    -k 'only_reads_saved or chromium_viewer_catalog_link'
```

The Vite manifest check walks the production entry's static dependency
graph, the two distinct lazy entries, the Viewer's static dependency graph,
and verifies shared CSS is still an initial asset. When that same manifest
is present, the direct-entry Chromium fixture checks actual asset requests:
the Viewer chunk must load and the stock App must not. The catalogue-to-Viewer
fixture separately starts on the normal Managed Admin page, follows its link
through the same router, and exercises historical private-authority guards.
The focused route tests cover trailing slash/deep/sibling paths, legacy
fallback ownership, query/fragment retention and in-app navigation. The
build graph and browser checks, not source structure alone, are the acceptance
for this boot change. No bundle-size or latency improvement is claimed until
measured on that exact build.

### Exact Linux build and runtime evidence (01:33 Prague)

Source `9de4bc83b6dbc60504c612b955d6e38b3a1f3ce1` (tree `11b0a409ac0b7769f679319bc3a6f8dc581059ee`) passed locked production
tsc/Vite with manifest, **25 focused Vitest cases** (11.82 s), and **two
real Chromium plus SQLite/HTTP cases** (61.97 s). The maintained stock
router smoke still runs. Chrome directly loaded the signed Managed Viewer,
opened a canonical rank page across the verified continuation, and never
requested the stock App chunk. Starting at the Managed catalogue and
following its actual Viewer link worked too. No browser writes or changed
read authority.

Vite's exact set of required JavaScript assets for direct Managed Viewer:

| Comparable builds | Raw JavaScript | Sum of Vite gzip sizes |
|---|---:|---:|
| Accepted monolithic boot (ca5a0767) | 3,639.80 kB | 915.51 kB |
| Direct Managed Viewer: entry + language + Viewer | 306.51 kB | 99.61 kB |

That is about 91.6% less built JS raw, 89.1% less by independently
compressed build size. These are asset-set sizes, not an asserted network
speedup or gzip transfer from the loopback server. Stock Admin and stock
Viewer still load the full application chunk. The split uses separate
requests; no stock page latency improvement is claimed.

### Full exact frontend regression (02:24 Prague)

All **4,343 tests across 430 distinct files** passed on the same exact
Viewer application source in six disjoint Vitest shards, zero failed,
pending, or duplicate files. Each invocation exited 0 and wrote a separate
JSON report; verified report digests and counts are in
`GEN2_OVERNIGHT_VIEWER_FULL_VITEST.json`. An initial single invocation
lost its environment before emitting totals and is not counted. In the
successful sharded execution, the outer shell's reporting tail was not
used (it saw an edited launcher); the independent JSON aggregation checked
all six committed-source run markers, test outcomes and unique files.
No Actions were triggered.
