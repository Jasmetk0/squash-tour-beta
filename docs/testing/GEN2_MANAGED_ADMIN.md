# Phase 10D: managed native Gen II Admin

This is an isolated, explicit, **local single-operator** candidate. It is not
the default Run Create path, a migration of installed careers, a hosted or
multi-user service, or release approval. The existing Gen I Run UI and the
separate single-file `serve … --web` command retain their defaults.

## Use the built local Admin

Build the pinned dependencies and web assets from this same checkout, then
start a dedicated loopback process from the repository root:

```sh
cd web && npm ci && npm run build && cd ..
PYTHONPATH=src:. python -m beta_engine.experiment_gen2.internal \
  serve-managed /path/to/private-new-catalogue --port 8000
```

Open `http://127.0.0.1:8000/admin/runs/new`, then choose **Gen II careers
(experimental)**. The link only appears when this process advertises the
capability. Choose **Empty career** or the explicitly labelled **Synthetic
W52 qualification + main draw**, review the exact opening, then confirm.
Open the exact ready Run and Branch from the catalogue. The optional
`--api-only` skips serving browser assets; it does not change authoring
guards. No package upload, path parameter or external discovery is supported.

For an empty Run, review/confirm each of two authored profiles, Save them,
review and play a standalone match, inspect game scores/rallies, Save, then
stop and restart the exact same managed command to reopen. The current native
manual profile deliberately stops after one match; it is not the full
standalone-match product or player editor.

For the synthetic Tour, advance to W2 and Save, review/accept the ranked
field and draw, Save, advance through W3/W4 with Saves, play Qualification
and Main, Save before confirmation, confirm the result and Save, then
advance to W5 and Save the published ranking. At a Saved final week with
another configured season and no unresolved slots or blockers, explicitly
review, execute and Save the Season Transition. **Load Saved revisions**
reads the authenticated lineage and exact selected revision. Live Working
Draft is labelled separately. Qualification history before terminal Main is
not fabricated as closed tournament evidence.

## Ownership and failure boundaries

- The private catalogue contains only your exact create key, normalized
  display name, reviewed opening digest, physical opaque storage ownership,
  and ready native Run/Branch selection. The L5 SQLite file alone owns
  sporting state, history, draft, Save, and replay. No Gen I database is
  opened as part of managed creation.
- Preview changes neither sporting files nor catalogue. The persisted
  reserved create key lets the same request retry an interrupted creation;
  restart only reconciles an already-published database if the authenticated
  parentless native origin matches the reserved SHA. Missing or foreign
  storage remains closed. The Admin can list pinned, unpublished pending
  reservations without revealing paths; start a new tab to resume the same
  review or cancel without deleting a ready Run. The browser retains an
  attempted request in same-tab session storage, but never auto-posts after
  reload and neither that cache nor the list owns game state.
- Only a private operator-owned root, the explicit IPv4 loopback host, and
  same-origin JSON Admin writes are supported. The catalogue has no
  user-supplied path surface, API docs, stock dispatch, Viewer exposure, or
  forwarded proxy trust. Existing native command/receipt/CAS is preserved.
  Managed Tour also requires a fresh Saved/Draft header; an exact already
  recorded Execute can recover its receipt without applying another write.
- Stop the old managed process before starting another on that catalogue.
  An externally changed position invalidates the cached connection; refresh
  is required and a write is never silently replayed by the router. The
  managed UI opens the catalogued base Branch; arbitrary managed Fork,
  branch switching and graphical Restore/Import are not released here.
  The scoped Tour Restore API reuses the L5 authenticated ancestor review
  and appends a new Saved revision without rewriting the previous HEAD.
- Windows/packaged installer, target-machine I/O, denser/full public careers,
  arbitrary mixed cross-week shapes, and external rights clearance remain
  separate. Do not treat Linux browser proof as a production rollout.

## Local acceptance and review boundaries

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/experiment_gen2/test_managed_registry.py \
  tests/api/test_gen2_managed_admin.py \
  tests/api/test_gen2_checkpoint_portability.py

# Build first; CHROME_BIN must be a working local Chrome/Chromium binary.
CHROME_BIN=/path/to/chrome SQUASH_MANAGED_BROWSER=1 PYTHONPATH=src:. \
  python -m pytest -q tests/api/test_gen2_managed_browser.py
# Adding SQUASH_MANAGED_SEASON=1 adds one real W52-to-S2 managed journey.
```

The Chromium test uses the real built React application, loopback HTTP,
native MatchEngine and owned SQLite. The earlier saved Q database is copied
by SQLite backup and its exact two match record hashes are compared against
the final published Tour; a fresh Admin opens the same ranking after
restart. The test restores a reviewed earlier W4 revision and compares
the old W5 history entry after Restore. These are bounded generated proofs.
No private checkpoint, distribution package or GitHub Actions is required.

The [Master draft boundary](GEN2_CONFIGURATION_DRAFT_BOUNDARY.md),
[portable native checkpoint proof](GEN2_NATIVE_CHECKPOINT_PORTABILITY.md) and
[mixed schedule and legacy boundary](GEN2_MANAGED_SCOPE_AND_LEGACY.md) are
separate acceptance scopes. For Test Suite 2.2, see
[Fast CI Final adoption](FAST_CI_FINAL_ADOPTION.md): this branch does not
enable a new required check or scoped collector. The opt-in Chromium and
long season test are not certified by an ordinary green Fast CI. Review the
new portability/API/mixed-file classification locally, then seek separate
approval for exact hosted ownership/attempt/artifact acceptance if needed.
