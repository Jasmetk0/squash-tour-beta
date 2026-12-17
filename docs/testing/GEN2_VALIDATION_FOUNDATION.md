# Parentless Gen II validation foundation

Scope: generated test-only careers on the L5 candidate pinned by #2261
(`c2b20fa89d4e735b6bcf7beb8355287e9fc010e8`) and the native slot-order
contract (`5fce044a065ba3b538cd6bebcce24bcce1c7914b`). No changes to the runtime,
RNG, package data, branches under active development, or production/real career storage.

## Run locally

```sh
python -m pytest -ra tests/api/test_gen2_native_validation.py \
  tests/api/test_gen2_native_slot_order.py tests/api/test_gen2_native_creation.py
```

`tests/support/gen2_native.py` creates a parentless L5 store through the
production CLI preview/confirm, not an imported or manually seeded Gen I database.
A test supplies a new path and a `NativeScenario`: population and seed, calendar
width, first year/week and season horizon, optionally one generated ranked
Main. The currently supported test sizes are four or eight **entrants**,
independent of the player population. The optional JSON is created once next to
the new store (or at an explicitly supplied new path), never overwritten.
The built-in world definition inputs are read only.

```python
from tests.support.gen2_native import NativeScenario, RankedMain

scenario = NativeScenario(population=12, width=3, offset=2, seasons=2,
                          main=RankedMain(size=8))
career = scenario.create(tmp_path / "career.sqlite")
with career.serve() as tour:
    # Production Admin logic via a fresh loopback server process.
    opening = tour.view()
    assert opening["saved_head_revision_id"] == career.root
```

Use `tour.review()` and `tour.execute()` for assertion and retry of the same
specific request; `tour.step()` for an ordinary command. Save takes the reviewed
draft version and Tour fingerprint. A new `career.serve()` context reopens the
durable state in a new OS process. `career.fork()` uses the real internal L5
operation in a separate process (not a public Fork HTTP endpoint). The helper
forks the generated source pointer only; nested fork construction is not in this
fixture's contract. Restore uses the real preflight and explicit Admin confirmation; `career.audit()`
reconstructs from the parentless root with no anchor in a separate CLI process.
The ordinary production CLI clears all `G2_*` environment switches. The
test-only crash child builds the same production Admin app and arms just
`save_before_commit` after that profile is initialized; the normal CLI does not
learn any bypass. A deliberately interrupted Save must disconnect and exit 91,
not merely return an HTTP error.

Generated identities are deterministic on matching inputs even if two stores
live at different paths. Use **separate** stores for independent careers and
the real Fork operation when the identity must share ancestry. An exact opening
does not imply subsequent equal sporting development across two different
signed revision paths; the existing opt-in Restore witness remains separate.

## Shipped coverage and remaining precedence

| Previously useful coverage | Parentless Gen II evidence in this slice | Disposition |
| --- | --- | --- |
| Real three-round knockout, future-safe official ranking publication and season transition | Eight entrants out of 12 born from a signed generated root, W3 Main, seven actual matches and point awards activated after S2 opens. A real retired-age player is rejected. | Distinct new evidence; keep old overlapping-edition and broader long-season/real-sport paths. |
| Real Saved branch history/restore and rejection of sibling/foreign ancestry | Fork from clean W3; sibling completes rollover; old head recovers exactly after Restore and restart; source history stays unchanged. | Use the new parentless case for this lifecycle, keep shared history/export and stock/Gen II mixed migrations. |
| Save crash recovery | Existing parentless L5 `save_before_commit` crash under actual HTTP. Exact durable rows remain unchanged; recovered draft retry is idempotent, can be Saved once, and source and child each independently replay. | Exercise L5 path; old staged/migrated fork crash tests have different intent/transactions and are not replaced. |
| Frozen simultaneous slot and miss/retry across restart | Existing parentless 4-player batch vs reverse per-match test now uses the same generator, retaining accepted-record parity and independently audited histories. | No Gen I/shared test removed. Stock overlapping editions, engine-free reads, and concurrent writer isolation are distinct. |
| Old stock-only runtime selection and SQL layout | No parentless replacement is desired for these legacy implementation checks. | Candidate separation for a future retired policy: the stock `--engine gen1` web/CLI fallback legs of `test_internal_gen2_migration_play_replay_and_gen1_fallback`, and the pure old-store route/representation checks **only after** supported migration/recovery and product fallback are explicitly retired. Keep actual migration parity, old saved provenance/tamper rejection, and app-facing Save API contract. |
| Canonical Q→Main runtime, e.g. `test_actual_q_main_partial_save_restart_and_terminal` | Not proven by the new Main-only binding. | Keep old real Q→Main checks until native Package composition/authenticated feeder, unplayed→qualifier→Main draw, award/rank and Save/restart parity are available against such an input. |

One ranked generated Category Package is not multi-Package composition.
For Phase 10C, add a distinct authored synthetic Q/Main source document once
native creation accepts that production contract; reuse the lifecycle/transport
adapter rather than manufacturing a Q winner, stock migration, or a mock
qualifying API. Preserve reviewed source/rules/membership, qualification winner
identity in the Main field, slot ownership, ranking activation/expiry and
independent replay. This short synthetic rollover is not real FAX/ATP,
reference-hardware throughput, overlapping Editions, or all supported formats.

### Cheap Phase 10C component fixture

```sh
python -m pytest -ra tests/application/test_phase10c_scheduled_fixture.py
```

The existing scheduled knockout harness now takes a reviewed profile entity,
Run clock and Q/Main week positions. The original 44-player component
scenarios still use the same sourced inputs and actual MatchEngine. The
additional check authors a separate tiny test-only Category profile, generates
ten eligible synthetic identities, resolves the existing Entry/Wild Card/Draw
authorities, then runs two real Q matches and seven real Main matches. Exactly
the two Q winners feed the Main field; starting Main without the accepted
feeder-result inputs fails. The result remains unavailable to ranking in W4,
adds the Q/Main contributions once when S2 W1 opens, and expires at S3 W1.

This helper uses in-memory scheduled authorities and roundtrips the frozen plan
and Q records, with a sentinel Saved identity. It does **not** make a true
parentless SQLite Save, authorize a Package, prove native Package composition,
or extend current Gen II to Qualification. The separate parentless HTTP case
covers real persistence for the presently supported Main path. Combine those
two evidence layers only when the runtime owns an authenticated composed
Package and actual Q results.
