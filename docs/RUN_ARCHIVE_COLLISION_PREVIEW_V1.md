# Same-Run archive collision preview v1

Implementation candidate based on `buuk dee78893ad3e060b6481b0d86824b666088b4d93`.
Product authority: Master §24.2. This slice adds the reviewed comparison;
copy and backed-up replacement remain separate follow-up operations.

## Scope and compatibility

The existing import preview first validates the archive in an isolated database.
It then reads conflicts and the target's Saved histories inside the same explicit
read transaction. Only an existing `runs` row with the archive's exact `run_id`
receives `same_run_comparison`; matching display names never select a foreign Run.
Without that identity match, the existing response and fingerprint remain unchanged.

The optional `run_archive_same_run_comparison.v1` object compares Branch summaries
and reachable Saved revision headers. It distinguishes `match`, `different` and
`unknown`. Each revision retains its original owning Branch, parent, sequence,
schema and content hash. Target histories use the production lineage verifier,
including Saved v1/v2 physical integrity, ownership and fork reachability checks.
Corrupt target history fails closed before any comparison is displayed.

Full Saved Run archives establish the set of exported Saved branches. Partial
archives cannot establish absence outside their selection or the current HEAD of
a dependency exported only as a historical prefix. Those cases are `unknown`;
a proven difference in included history is still `different`. Equality applies
only to the reported Saved scope, not Working Drafts, task state or omitted data.

The comparison is included in the existing preview fingerprint. Target history
changes therefore invalidate that reviewed state. Existing cold restore remains
blocked by conflicts and still requires its original explicit confirmation and
idempotent command. No copy, overwrite, merge, database schema or archive format
change is introduced.

## User interface and evidence

The CS/EN Admin page shows both sides of each compared Branch and its reachable
Saved revisions. Identity-only and name-only conflicts remain distinct. API tests
exercise equal and changed history, partial scope, corrupted targets, read-only
previews and the unchanged import path. UI tests exercise contract binding,
the three statuses, both languages and exclusion of name-only foreign history.

The existing real Chromium acceptance additionally compares the restored Run
after a backend restart, advances only the target via a normal Viewer-selection
Save, and reviews the original archive again. It checks SQLite dumps around
previews, source-file bytes, and the original cold-restore/retry/replay scenario.

Candidate evidence must be read from the actual final-head CI runs. Neither this
document nor added tests alone claim an executed pass or merge readiness.

Focused local commands (from the repository root):

```bash
PYTHONPATH=src GITHUB_EVENT_NAME=workflow_dispatch python -m pytest tests/api/test_full_run_archive_api.py tests/api/test_run_branch_archive_api.py tests/api/test_custom_run_archive_api.py tests/api/test_run_branch_archive_boundaries.py --maxfail=1
npm --prefix web test -- src/api/runBranchArchiveImportPreview.test.ts src/pages/SavedBranchArchiveImportPage.test.tsx
npm --prefix web run build
PYTHONPATH=src BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 python web/acceptance/saved_branch_archive_import_browser.py --root work/archive-import-collision
PYTHONPATH=src BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 python web/acceptance/saved_branch_archive_import_browser.py --custom --root work/archive-import-collision-custom
```
