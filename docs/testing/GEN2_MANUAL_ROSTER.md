# Native manual roster and standalone exhibition history

This is an opt-in extension of the existing managed manual L5 profile, not a
new Tour, World or default product mode. There is one signed L5 sporting
history. A Saved manual Run is still created from the original name-only
parentless v1 opening. Existing v1 previews, command receipts, Saved revisions
and the legacy `manual-exhibition-1` full result replay with their original
identity and bytes.

## Explicit workflow

1. **Add roster player** reviews `add-roster-player` with the existing fully
   validated authored player DTO. Player IDs must remain unique and nonempty.
2. **Update roster player** reviews `update-roster-player` with the full DTO
   and its existing ID. It changes current/future authored inputs only; no
   delete, rename-ID, retroactive edit, or invented ranking impact. An earlier
   exhibition keeps the original participant snapshots and outcome.
3. Save the reviewed roster. **Play exhibition** uses
   `play-exhibition` with two distinct IDs from that Saved roster and an
   explicit seed. You can play other pairs or a rematch; every exact command
   has its own stable exhibition identity. Unrelated unsaved roster edits
   block play until Save, but more than one reviewed exhibition can be in a
   Working Draft before Save. The standard BO5/11/win-by-two MatchEngine
   settings are retained. The pending-command technical ceiling is 128;
   Save before composing another pending command at that limit.
4. Save the draft to publish it. The Admin result list is newest/oldest as
   selected by the client from ordered oldest-to-newest authenticated
   summaries. Each summary and full detail (sets, rallies, timeline, stamina)
   is derived from the exact authored match context and real stored result.
   Draft details are explicitly distinguished from Saved details.

The first new action lifts the draft state into the nested
`gen2.manual_roster_state.v2` schema. The original L5 manual Run header
family is retained; v2 mode, commands and anchor are separately committed.
The next explicit Save adds a new immutable successor; roots of prior v1
revisions do not change. V2 stores each new full exhibition as a single
content-addressed L5 blob, with ordered references in snapshots. During the
one-time lift a pre-existing legacy result is referenced by its original
canonical digest; the legacy snapshot is not replaced. Independent replay
recomputes work and authenticates every newly reached exhibition body. The
older v1 executable is not a reader of a new v2 suffix.

No statistics outside observable signed values are implied (for example
official ranking, fatigue carried across exhibition sessions, performance
projections or Tour activity). The no-Tour mode has no calendar advancement.

## Reproduce

```sh
PYTHONPATH=src:. python -m pytest --override-ini addopts='' -q \
  tests/experiment_gen2/test_native_empty_ledger.py \
  tests/api/test_gen2_empty_standalone.py tests/api/test_gen2_manual_roster.py
```

The generated real HTTP/SQLite journey verifies the exact prior
`de122cdfa91f993b68483069282bea842b0851ea` v1 Saved roster and exhibition
root hashes before v2 continuation. It verifies Czech player naming,
three players, a historical name preserved after editing the current
player, repeat pairs, Saved/Draft boundaries, exact retry/conflicting nonce,
dirty restart and full replay. A disposable result-body deletion separately
confirms fail-closed opening; it is not a repair/import experiment and no
private career is used.
