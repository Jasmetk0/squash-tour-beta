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
