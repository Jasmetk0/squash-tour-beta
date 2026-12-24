# Reviewed prestart Entry history

This backend path uses the existing Admin Package, Calendar, Save and
authoritative simulation commands. It does not create past sporting facts.
The positive examples in the tests are synthetic inputs to disposable Runs.

## Prepare and bind

1. Inspect the Run-owned Calendar Edition at
   `/admin/runs/{run_id}/branches/{branch_id}/packages/calendar/{package_id}/editions/{event_id}/entry-timing`.
   Use its `edition_version`. For the reviewed #2080 Calendar, only 001 and
   002 have `planned_timing`. The timing contract uses actual calendar years
   and year weeks before opening. Week zero and negative Run seasons remain invalid.
2. Use ordinary Package preview and confirmation for the reviewed historical
   records. The record ID is the Package entity ID, and the entity kind is
   its schema version. The trust boundary is the reviewed import. No external
   issuer authentication or reconstruction of unknown history is implied.
   An edited record or another Branch's evidence cannot satisfy this read.
3. Supply the public announcement for the exact version and schedule, and
   an independent Official publication with policy, completed week, provenance
   and ranked rows. Preview and confirm the timing at the existing paths,
   then Save. A public read before announcement returns nothing. In YW30
   the public projection exposes Main with no YW31 ranking or fingerprint.
   The immutable historical binding lives on the Calendar, outside the
   running world's legacy ranking ledger.
4. Import historical Turn Pro decisions and individual actions through the
   same reviewed Package path and Save. The v87 reader checks the actual
   observation and keyed decision against the recorded model and player
   identity. Opening membership alone is insufficient. Inspect one Saved
   action at `entry-timing/participation/{player_id}/{action}`. The available
   actions are `main`, `qualification` and `definitive_wc`.

For Draw adoption, a player below the Main cut keeps the original Main
application under §15.1. The Qualification list does not imply a second
application. Check Turn Pro and the public information at the original
submission. A later Qualification record cannot replace a failed check.
A player who first applied during Qualification uses that later window.
Definitive wild cards still require their own dated evidence.

## Resolve one simultaneous slot

Use POST under
`/admin/runs/{run_id}/branches/{branch_id}/authoritative-simulation/entry-decision-slot/validation/automatic/`.
Send `expected_revision_id`, `expected_week` and `decision_slot_ordinal` to
`preview`. A historical week is a `prestart_week.v1` value with its complete
Run calendar. The server selects every matching frozen application in that
Saved revision. A running legacy slot uses its recorded RankingWeek, lifecycle
and Edition context. Older slots without frozen context require separate review.

For `commit`, repeat the input and include `expected_entry_slot_fingerprint`,
`expected_position_fingerprint` and `expected_validation_fingerprint` from
the preview. Never supply verdicts. The driver rechecks the head, identities,
policy, timing and full slot inside its existing writer transaction.
An authenticated wrong-window application receives an invalid outcome.
Missing or inconsistent evidence blocks the operation without partial writes.
Exact retries reuse the authority. Save the staged historical audit before
processing the next historical slot. A stale revision must be reviewed again.

## Verification and limits

The executable examples are in `tests/api/test_prestart_entry.py`,
`tests/api/test_prestart_eligibility.py`, `tests/api/test_automatic_prestart_validation.py`
and `tests/application/test_automatic_current_entry.py`. The last case installs
an isolated running slot and exercises the production validator over HTTP.
The adoption regression in `tests/api/test_prestart_draw_adoption.py`
uses a synthetic frozen Draw input and replays the native adoption command
against real Saved Package evidence. It does not generate a historical
Draw from a running Run's ranking ledger.
Historical v87 submissions never generate the legacy first-application trigger.
Keep the legacy copied-FAX adapter blocked without dated evidence. Draw
generation, broader unattended simulation and release clearance are separate.
