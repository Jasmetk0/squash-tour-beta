# Phase 11A: first matches in a newly created Gen II FAX test Run

This is a reviewed **generated release-test World, Calendar and points**
witness. It is not the archival continuation, a production FAX campaign,
or acceptance of a historical package. Setup uses no external Gen I
career database. The sporting pilot still uses the shared runtime's private
in-memory projection; it is not proof of an entirely ORM-free MatchEngine.

## Exact engine and input

- Published engine: `5bdbc276ba18ba52104b4aa297c3f65379e841e3`, tree
  `4140fa182270aba33c0b2c10d1f952751ba727c3`.
- An unchanged, closed stage-nine generated Run: 1,000 players and fresh
  Health identities, 9 exact Saved revisions, reviewed opening two Editions,
  no matches and no Draft. Head `saved-revision-c8f905c06128459825aa33b5369fd9fd`;
  root `b294fdc84c1295515bd269c84d48903b182952f169dc61be6995b93d489cd87f`;
  file SHA-256 `f7272d685c5dca7afd919f75c2552fbbadf5bc6c281b97d0dd060b2a58229f27`.

## Verified execution

On a disposable copy, opened the explicitly opted-in
`FaxW1PilotRuntime.open(..., expected_head=(id, root))`. The two reviewed
`adopt-saved-draw` commands were each Previewed, Executed with the exact
Preview fingerprint, and Saved separately. An unsaved Draft could not
unlock `next-slot`. After both Draw Saves, the next global slot played
**16 actual matches** across the two Editions, including sets and rally logs.
That command was Saved as revision 12.

The original nine full physical headers and roots matched exactly. SQLite
`quick_check` and foreign key check passed; no Draft remained. A new process
opened the result through SQLite `mode=ro` and `query_only`, independently
replayed the full setup and all three later requests, and reproduced the
exact 16 match IDs and expected Saved head/root without an audit anchor.
The generated source file digest was rechecked unchanged.

- Saved head: `gen2-saved-phase11a-actual-slot-1`.
- Root: `261f476a1d6417c9f6f028b4c24dd7b29e0bc9a699c3403bd630f0ad37043ac9`.
- Closed primary bytes: 5,767,168; SHA-256
  `9f87a499c3c0498e39af97db1f0e8c711f73e5ed9bd2486e6f7893c22f93578e`.
- Test harness: 118.0s from pin check through fresh-process exact replay;
  this is correctness evidence, not a paired performance comparison.
- Local focused controls on the same tree:
  `tests/experiment_gen2/test_fax_w1_pilot_authority.py` and
  `tests/experiment_gen2/test_fax_setup_w1_draw_selector.py` (16 passed).

## Bounds

Ordinary sporting open stays closed for this schema; the opt-in adds
exactly three Saved operations to the nine setup revisions. It cannot
Fork, Restore, publish a new week's ranking or automatically recover a
Working Draft, and it is not exposed as a general product endpoint.
The next proof is separately replaying the remainder of W1 and both result
confirmations against this exact witness, not bypassing missing authority.
