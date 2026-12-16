# Gen II internal scoped Saved Restore (candidate)

This is the separate, opt-in, loopback L5 Admin pilot. It is not the stock
global Run/Viewer Restore or Recovery checkpoint contract. It does not expose
arbitrary database access, select a Viewer Branch or edit historical revisions.

For the single Run and Branch with which the process was started:

- GET `/admin/runs/{run}/branches/{branch}/calendar-tour/saved-revisions/{target}/restore-preflight`
  authenticates that a different target is reachable from the current Saved
  HEAD, reports its root, sequence, week and fingerprints, and returns a
  `review` object binding the target and current clean position. This is
  read-only header/ownership review, not a full replay or a guarantee of
  successful Restore.
- POST the corresponding `/restore` path with the exact `review` fields and
  `explicit_confirmation: true`. An active Web session also supplies its
  current `X-Gen2-Snapshot` header via the existing local Admin policy.
  The reviewed HEAD/root/draft/target and physical database position are
  rechecked. The core validates the target before atomically installing a
  new immutable child revision under the writer lock.
- The response names the new Saved revision and `recovery_authority`, the
  actual authenticated previous Saved parent. It is not a fabricated stock
  safety-checkpoint or Viewer identifier. A fresh review can explicitly
  Restore that parent as a new child if recovery is needed. Old revisions
  remain unchanged.
- Dirty or competing drafts, stale reviews or snapshots, current/unknown/
  foreign targets are conflicts; reload and review again. Strict boolean
  confirmation and exact request fields are required. A repeated successful
  request is stale rather than an extra Restore. After a lost response,
  reopen and inspect the actual Saved position before another decision.
- Non-append Restore invalidates the historical evidence caches under the
  existing reader lock; it does not acknowledge unrelated external writes.

Acceptance uses only a generated eight-player Run, Saved-v2 source copy,
actual L5 migration, real HTTP, six matches, genuine closed evidence, cold
reopen/recovery, two competing HTTP processes and unanchored audit. Original
source bytes must remain unchanged. Candidate results belong to the exact
commit and workflow; no complete FAX, stock Viewer, global Recovery-DTO or
browser UI claim is made.
