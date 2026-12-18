# FAX v0.3 — preseason Entry planning on the Run clock

**HOLD / read-only planning, no sporting execution.** Stacked on #2273
(pinned source 81de8765a7259ee80c6b55754821ab4d38a8ef7a). Reuses the
reviewed fixture from #2272 and owner decisions in #2271, without modifying
the fixture, Master, canonical 80-edition acceptance, or existing package
preview. No new dependencies, data sources, private inputs or release rights.

## Contract

The new planner accepts the exact design fingerprint, an explicit writable-schema
W61/O37 RunCalendar, and the caller's target season index. It uses
RunCalendar.position_at_ordinal and RunWeekPosition, not legacy RankingWeek
or a negative Run ordinal. Index 0 is refused because the entire calendar must
be announced upon entering the preceding SW56, not retroactively invented at
first-career SW1. This is a prerequisite plan, not proof that the preceding
season's history actually exists.

All 76 edition IDs share the same planned announcement. The 75 ordinary
editions reuse the existing EditionEntryTiming and resolve_entry_timing for
two-week Main and one-week Qualification windows, with distinct completed-week
and ranking-publication labels. The plan retains the next three stabilization
weeks and Draw week; no entry or Wild Card commitment is created. No ranking
override is guessed. Finals is excluded from ordinary Entry windows and keeps
a separate typed Race cutoff; no Race standings or participants are generated.

Example for the first ordinary editions, with target index 1:

| Event | Actual Run position |
|---|---|
| Common announcement | season 0, SW56 |
| Main Entry | season 0, SW57–58 |
| Required ranking data / publication | season 0, SW57 / SW58 |
| Qualification Entry | season 0, SW59 |
| Stabilization | season 0, SW60 through season 1, SW1 |
| Draw | season 1, SW2 |
| First play | season 1, SW3 |

Nine ordinary editions open Main Entry in the previous season, four a week
after announcement. The rest retain their individual dates. None opens at
announcement. Future dates are not public evidence and must not be interpreted
as World Events or accepted applications.

## Verification and next boundary

Focused test command:
```sh
PYTHONPATH=src:. GITHUB_EVENT_NAME=fax_v03_contract python -m pytest -q \
  tests/domain/test_fax_reference_v03_entry_plan.py \
  tests/domain/test_fax_reference_season_v03_contract.py \
  tests/api/test_fax_reference_v03_calendar_preview.py
```

Tests check all rows on two target seasons, exact prior-season crossing,
existing entry-window states, ranking labels, repeat determinism, source
immutability, legacy/foreign clocks and invalid horizons/fingerprint. Actual
test results are recorded against the exact PR head separately. No local
executor was available.

Next, bind this plan to real owner-scoped native Gen II commands, first
establishing a legitimate start before the preceding SW56 transition.
Use an actual authenticated Official Ranking and real public World Event on the
existing Week Transition authority; show Viewer and AI cannot see planned
editions beforehand, entry requires publication, Save/restart and Restore
preserve the correct history, and prior-future histories survive. Do not
activate the incomplete #2273 preview, synthesize a ranking or backdate an
event. Exact slot mapping, authoritative templates, replacement mechanisms,
Finals, geography and the full FAX/Gen II integration gate remain open.
