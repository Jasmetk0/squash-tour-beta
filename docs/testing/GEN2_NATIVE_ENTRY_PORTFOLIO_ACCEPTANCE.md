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

## Two-season generated proof (Linux, local only)

Manual reproduction (not part of default hosted CI):

```sh
PYTHONPATH=src:. python tools/audit_native_entry_portfolio_two_seasons.py
```

Actual run on `00a439db3dd213b9488527c9f185ac59225996ca`: 72 generated players, four synthetic Editions, 16 signed decision slots, four Draws, and 24 completed matches with rally evidence. The S1 W52 → S2 W1 transition was saved, a fresh process reopened it, the completed-season list retained the first season, and live S1 awards were still counted. A year later S2 W10 published both new Edition sources; the earlier two award sources had expired. An independent persisted lifecycle read at that exact saved state showed one natural retirement at the unchanged stored threshold of age 46; S1 W52 had none.

- Parentless root: `saved-revision-bf47a438a36bfe859eafaf2a7dc4f8bc`
- Saved S2 W1: `gen2-saved-255b95a2696a4b5281ce62e2ba134439`
- Saved S2 W10: `gen2-saved-4315ab2cc14344d48a1905b6fa53c7ba`
- Independent replay: original root → same S2 W10, **102 revisions and 102 steps**, anchor not used.
- Local elapsed time including replay was 6m07s under concurrent work; this is acceptance, not a performance benchmark.

This slice proves actual play and publication in two seasons, not final closure of the second season, third-season entry, or use of any protected saved career. The setup signed a horizon of exactly two seasons.

Optional terminal-boundary continuation (`--terminal`): separately continued a consistent SQLite copy of the exact audited S2 W10 save through 42 ordinary weeks. S2 W52 saved as `gen2-saved-2488aba826104abbaf6d78367e1a13c7` and cold-reopened at the same head. S2 ranking awards were still counted, 60 players aged between the two checkpoints, and the original age-46 retirement remained the sole retirement. Ordinary Season Transition returned HTTP 409 `season_transition_horizon_exhausted`, without creating a third season. The signed horizon stayed at two seasons and the completed-season list remained `[0]`; final closure of the second season was not performed. Independent full replay was run once through the previously verified S2 W10 played endpoint, not repeated through the quiet W52 continuation.
