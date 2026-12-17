# Phase 10G: Saved match details in the managed Admin

The experimental loopback managed Admin has an explicit, read-only endpoint

```text
GET /admin/gen2/runs/{run}/branches/{branch}/calendar-tour/saved-revisions/{revision}/match-details
  ?match_id={id}&match_id={another_id}
```

It accepts 1–8 distinct match IDs in request order. Each response contains the
requester's run and branch, exact selected revision and authenticated root, and
at most 50 rally rows per match. A request asking for one match can supply
`rally_offset` to page through its original signed log. The response is a
projection of game scores, result, and replayed/signed rally evidence (with
event hashes), not a newly simulated match or a full raw continuation record.
It does not expose MatchEngine inputs, seeds or player Health state. The browser
compares its response with the selected revision, root and match summary before
rendering any rows. Confirmed Edition match lists offer selection and loading;
draft entries are not shown by this history surface.

The route uses the existing managed branch/file ownership checks and the
authenticated reachable revision chain. An older revision/true shared ancestor
remains selectable independent of the current draft. The immutable probe uses
the same strict full-object decoding and event/segment authentication as the
bounded core match batch. Unrecognized or duplicated selectors are rejected;
if any match is absent in the chosen revision the entire request fails (no
partial response). There is no global cache or database mutation. Scope remains
the local experimental managed Admin, not stock, public Viewer, or imported FAX.

Focused checks:

- `PYTHONPATH=src python -m pytest -q tests/api/test_gen2_managed_sport_history.py`
  exercises real managed HTTP, authenticated batch/single equality, root and ID
  ordering, rally paging, invalid or missing IDs, true shared Fork ancestry, a new
  Restore head without the later match, unchanged historical readability, both
  branches after process restart and concurrent independent readers.
- `cd web && npm test -- --maxWorkers=1 src/pages/gen2/ManagedSavedSport.test.tsx`
  exercises selection cap, ordered GET, rally paging without deleting sibling
  records, and root mismatch rejection.
- The existing opt-in managed Q/Main Chromium script also loads two Saved match
  details from a reopened career and asserts there are no POSTs in that read flow.
