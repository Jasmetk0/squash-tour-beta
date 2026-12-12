# Same original standalone match: confirmed Saved-history recovery

This closed extension continues archive head
`80fc3e637384719baa6bd603a5dbb9729cd235ce` in Draft PR #2055.
It integrates `buuk ce1aea32c0be3caa0078559ba9a02e64388adbd5`, preserving
#2105's calendar acceptance changes. Product authority is Master §24.2.
Final candidate execution belongs to its exact Actions logs; source contracts
and previous-head passes do not certify new runtime behavior.

## Accepted source and target

The new review profile is
`standalone_same_match_existing_run_restore.v1`.
The original [metadata profile](RUN_ARCHIVE_METADATA_RESTORE_V1.md) is unchanged.

Both source and target must pass the existing strict standalone-history source
validator. They retain the same Run ID, complete ordinary Branch roster,
Branch seeds and original fork provenance. Their one original empty creation
Saved, one original authoritative manual standalone-match Saved and its original
audit must be identical. Later supported Viewer-selection Saves may differ.
The archive must actually contain the authenticated history; no missing history
is synthesized and no match is simulated again.

The profile does not accept a different original match, another sporting command,
missing or extra physical runtime evidence, changed Branch ancestry, native
season state, Task/checkpoint state, legacy or unknown runtime. Sharing a Run
name grants no comparison or recovery authority.

Existing cold-import/copy receipts retain their complete referenced identity
roster. An archive cannot remove a revision still owned by such a receipt.
The positive recovery fixture therefore imports the older three-Saved archive,
creates a genuine fourth Viewer Save through the ordinary command, and then
restores the older archive. It does not delete or rewrite receipt evidence.

## Physical ownership and in-place sporting state

The adapter compares every column and every Run-owned row in these seven
actual production tables against the typed original Saved match:

| Table | Retained evidence |
| --- | --- |
| `initial_world_states` | Original Run/Branch world and fingerprint |
| `player_lifecycle_week_states` | Original player lifecycle state |
| `player_health_week_states` | Original player health state |
| `player_sporting_week_states` | Original sporting state |
| `simulation_slots` | Original slot input and completion evidence |
| `simulation_event_groups` | Original result and event group |
| `authoritative_simulation_commands` | Complete original command and result receipt |

These rows remain physically in place throughout both replacement and return.
The writer does not call component installation and performs no INSERT, UPDATE
or DELETE against the seven tables. Their complete raw before/after evidence
must match, including encoded text. Normal production component capture checks
every branch's Saved HEAD independently before deletion and after installation.
The temporary metadata gap is checked with raw rows, because ordinary component
stores require their Branch rows to exist.

Cold import creates fresh live Draft IDs while retaining the original audited
Draft IDs. Recovery must reserve both. The independent physical test oracle
therefore includes raw owned audit Draft references before and after the
operation, in addition to old reservations and live physical identities. It
requires exact equality, reports missing and unexpected identities and leaves
the unrelated Run's reservation oracle unchanged.

The metadata/history writer changes only its existing owned projection. It
creates clean Drafts at restored HEADs and retains local preferences. Selective
return restores the original raw Saved/Branch/audit projection, dirty Drafts and
preferences. Immutable Saved v2 nodes, spent identity reservations and allocator
floors remain monotonic. Later changes to other Runs survive.

## Review, consent and restart

The application chooses the adapter from the verified source archive. There is
no client-selected profile field and no fallback from invalid sporting evidence
into metadata permission. The selected profile is bound into the original closed
ten-field review, its external fingerprint and the command receipt. Existing
metadata review bytes and hashes remain unchanged.

The [same durable Admin API](RUN_ARCHIVE_RESTORE_ADMIN_API_V1.md) and
[CS/EN controls](RUN_ARCHIVE_RESTORE_ADMIN_UI_V1.md) prepare a full SQLite backup,
independently restore it and execute the actual replacement and return against
a private verification database before offering consent. Preparation and review
do not write the target database. The UI displays the scope from the verified
stored review, including after reload without an archive File.

Live replacement and return retain one BEGIN IMMEDIATE transaction, current
execution-lease checks, exact target and consent pins, retained-reference checks,
immutable-identity reservations and a final durable receipt. A changed target
requires new review; a missing or altered original match is a profile blocker.
An exact committed retry returns its original receipt before reopening files.
An uncertain response retains the original request in the browser.

## Focused proof

The new production service/API/SQLite contracts reuse one genuine source match
per Saved storage format and clone closed test databases for fault cases:

- both v1 and v2: read-only preview, actual replacement, another Run's later
  preferences/Draft, independently reopened stored replay with an empty global
  Viewer, fresh-process return, original dirty Draft and exact retries;
- changed target after review: original confirmation rejected without writes;
- missing slot, group or command, changed fingerprints, an extra command and
  the missing complete slot/group/command triple: explicit profile blockers;
- interruption after actual metadata DELETE in both replace and return:
  zero Branch/Saved rows inside the active transaction, all seven runtime tables
  intact, whole transaction rolled back, then the original command succeeds;
- domain and client receipt contracts: original metadata hash, closed profile
  values and external consent pins cannot be replaced by rehashing another
  otherwise supported profile.

The focused backend tests call the production internal command service while
using real HTTP to author and read state. The browser case exercises the actual
Admin transport. Client/component tests explicitly mock HTTP.

The existing standalone-history Chromium job reuses its genuine source match
and copies. It now also prepares the complete backup, confirms older history in
Czech, verifies original result/replay after a real process restart, stages an
unrelated Run's dirty Draft, previews return in English, loses the real return
HTTP 201, restarts and retries the exact request. It checks all seven tables,
original dirty Draft/preferences, other-Run preservation and unchanged archive
and preparation bytes. Original copy assertions and workflow timeouts remain.

~~~sh
python -m pytest tests/api/test_run_archive_restore_standalone_api.py tests/domain/test_run_restore_command_receipt.py --maxfail=1 --durations=20
python -m pytest tests/api/test_full_run_archive_api.py tests/api/test_admin_run_restore_api.py tests/api/test_run_restore_replacement_api.py --maxfail=1 --durations=20
npm --prefix web run test -- --run src/api/runRestoreOperationsContract.test.ts src/pages/SavedRunArchiveRestoreImport.test.tsx
python web/acceptance/saved_run_archive_history_copy_browser.py --root work/archive-history-copy-browser
~~~

These are reproduction commands, not a local execution claim. A focused job
in the existing archive browser workflow runs all twelve new API cases with
the same hash-locked Python dependencies as Fast CI. It gives direct feedback
on this profile without waiting for older long copy proofs; the full critical
selection and every previous browser command/timeout remain intact. Final-head
Fast CI, the focused API job, both archive Chromium jobs and Cross-Run Chromium
supply runtime evidence. Broader release and Draft-skipped gates remain separate. This change
adds no dependency, external integration, historical dataset or third-party
asset. General sporting/native/Task recovery remains a separate future adapter.

## Abrupt writer-process exit

The dedicated archive acceptance workflow additionally executes two independent
process-death cases (one per Saved storage format). Each case terminates the
real live replacement and then the selective-return writer with `os._exit(73)`
after actual metadata deletion, before Python can unwind the transaction. The
child first proves the transaction is active, Branch and Saved rows are absent,
and independently pinned raw rows of all seven sporting tables still match.
The parent compares every database row and schema object before reopening the
application, checks the sealed bundle, reopens with a fresh process, retries the
exact reviewed request and verifies original result/replay, Draft/preferences,
monotonic reservations and unrelated Run changes. The two faults occur on
separate transaction attempts; no production fault hook is introduced.

These broader process/replay tests use the `smoke` marker and a separate matrix
job with the same locked environment and existing 10-minute test deadline;
the twelve earlier contracts, Fast CI selection and browser jobs are retained.
Reproduce with:

```sh
python -m pytest tests/api/test_run_archive_restore_standalone_crash_api.py --maxfail=1 --durations=20
```

This is an implementation checkpoint, not a passing runtime claim. The actual
process exit, rollback, cold reopen and retry must pass on the final candidate.
