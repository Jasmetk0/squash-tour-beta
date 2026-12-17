# Gen II · explicit one-slot provisional Entry lock

Master §15.1 permits an audited Admin lock until manual release or a
preset expiry. This isolated vertical slice is opt-in per operation: one
existing eligible provisional application, one upcoming decision in the
same currently signed week. It does not create an applicant, confirm a
commitment, change a sporting cut, act after Draw, or apply a sanction.
Final Commitment itself is intentionally not an admissible target. Different
future slots and the first slot of a new week are outside the contract.
Existing v1/v2 decision requests, their results and old replay have no new
fields when the feature is not used.

Use the owned Calendar Tour command Preview, explicit Execute, then Save.
Action `resolve-live-entry`, no top-level Edition, command ID
`native-portfolio:manual-lock:<week ordinal>:<target ordinal>` (or
`manual-unlock` to release the existing active lock). The exact inputs are:

```json
{
  "schema_version": "native_entry_portfolio_manual_lock.v1",
  "operation": "lock",
  "edition_id": "<owned public Edition with an open Entry window>",
  "player_id": "<eligible player who actually applied>",
  "application_id": "<signed existing provisional application ID>",
  "previous_slot_fingerprint": "<SHA-256 of canonical prior signed portfolio_result>",
  "target_decision_id": "<current pending actual Portfolio decision ID>",
  "ordinal": 2
}
```

The previous decision must be the immediate earlier Saved slot of the same
week. Audit retains source Saved HEAD, exact slot, operator and reason,
original application, and on release the exact lock fingerprint. A second
lock or unlock without a matching lock is rejected. One lock plus one
explicit release per decision is supported; re-locking is not. Release
must be Saved before the decision. No UI or external Viewer exposure is
added. The public list never discloses internal reason or lock data.

At the next decision, the engine still computes all genuine AI preferences.
The existing portfolio resolver uses a single bounded `locked_through`
for the identified eligible application. The played/signed decision
references the applied lock proof, not a new manually invented AI result.
Once passed, that lock position cannot affect later eligibility or draw.
A release restores ordinary decisions; commands without a lock or with a
valid release keep the existing decision schema.

```sh
PYTHONPATH="$PWD/src:$PWD" python -m pytest -q -s \
  tests/api/test_gen2_portfolio_manual_entry_lock.py
```

## Local evidence

Two 72-player real HTTP/SQLite controls saw an actual W3 AI withdrawal
in read-only Preview before the intervention. For v1, the signed lock
preserved the exact same provisional application, its ID, origin, and
priority during W3 slot 2; no manual proof applied to W4. For v2, the
signed release pointed to its earlier lock and restored the AI's genuine
withdrawal; the earlier locked Preview was rejected as stale. Both Runs
cold-opened with the exact same head and verified independent replay,
respectively eight and nine commands, with unchanged SQLite bytes.
Wrong slot, wrong prior fingerprint, foreign Edition, wrong application
ID, missing lock, and effect before Save were tested.
