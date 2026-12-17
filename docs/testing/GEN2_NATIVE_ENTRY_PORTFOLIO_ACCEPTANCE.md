# Native Entry Portfolio acceptance (opt-in)

The versioned Category scope `native_entry_portfolio_edition.v1` is separate from the Phase 10I single-Edition scope. It uses the same canonical field resolver, ranking snapshot authority, draw, qualification feeders, match simulation and award publication. The older source and its command are not migrated. The Run retains applied Package snapshots, not a live lookup.

The generated control has two co-located Editions in W9, each with a separately dated Main and Qualification window and its own Main-close publication. W3–W6 run two global Entry Decision Slots each. For one slot the same Saved lifecycle and player snapshot are used for every eligible player–Edition pair. Decisions are collected canonically before any updates, and every new application uses the existing native professional eligibility authority. Priorities are not irrevocable choices. Subsequent slots may carry forward, withdraw or reprioritize provisional applications. The history preserves the initial or renewed application time and the immutable signed sequence of outcomes. The Admin inspection only exposes the Saved list with Edition, player ID, original Entry window and current commitment; it does not expose personal preferences, scores, or unsaved candidates.

The W7 and W8 Draws derive the field from the independently published, exact closing ranking for each Edition and its signed application history. Underfill has an explicit signed result and cannot make up a participant. Same-site disjoint rounds do not trigger a whole-week ban. When intersecting eligible fields conflict on a possible Round slot, or overlapping candidates in the same week have no reviewed shared-site evidence, Draw is rejected for policy/operational review. Simultaneously due fields are compared before either is adopted. This is intentionally a pre-Draw unresolved guard, not a finding of a real played match collision, an automatic withdrawal, sanction, or a full travel model.

Focused local acceptance:

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/api/test_gen2_native_entry_portfolio.py \
  tests/domain/tournaments/test_entry_portfolio.py
```

The test uses the real local Admin HTTP service and disposable SQLite. The played control ends after W10 ranking publication and checks cold restart and independent replay without a trusted anchor. The negative control gives two fields overlapping actual scheduled Round slots; it asserts both Draws remain unsaved and restart/replay keep the same blocker. Domain controls cover input order, repeated changes, commitment, locks, specific match positions, unresolved travel, and conditional Still Competing evidence.

Not claimed: Admin amendment/lock commands, Viewer integration, versioned real movement/travel-load evidence, committing a conflict after an authorized resolution, late withdrawal or disciplinary decision, Unranked Editions, or complete WC/RWC/Lucky Loser and reserve lifecycle. The latter share the existing field resolver vocabulary but need separate versioned operational policy and end-to-end proofs in this route. This generated control does not validate any reference FAX or ATP career.
