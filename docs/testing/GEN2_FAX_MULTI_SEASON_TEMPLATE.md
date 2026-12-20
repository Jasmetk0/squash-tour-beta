# Native Gen II FAX v0.3 recurring reference template
Stacked on #2321 (generic immutable multi-Finals reservations). New opt-in source builder:
```python
clock = RunCalendar.fax_default(start_year=2030, season_count=3)
document = build_fax_v03_multi_season_portfolio_document(
    load_fax_v03_design(), clock, first_season_index=1, season_count=2,
)
```
This produces a single frozen Category package with 152 unique owned Editions (150 ordinary, two native Finals; 76 per playable season). Each ID uses the Run's absolute season index, e.g. FAX-V03-S01XB01 and FAX-V03-S02XB01; legacy unqualified IDs and default single-season builder are unchanged. Points, draw geometry, Q/WC calibration, slots, Race best-N, seeds and sporting policies are from the existing reviewed design and single-year planners; only Edition IDs, explicit WC audit references and Finals direct-entry source identities are season-qualified. No new sport rule is invented. Provenance binds exact source fingerprint of every generated season; overlapping ranges on the same Run calendar produce identical entities.

A real preceding season is necessary: schedule at S0 W55, publication at S0 W56, first Entry at S0 W57; actual sporting target seasons S1 and S2. They each use their preceding season's announcement and W55 Finals cutoff. Multi-season portfolios opt into chronological prefix closure. Bounds: at least two consecutive Seasons within indices 1..49, consistent with the currently shared Race schema.

Testing: full source geometry/points/dates equality against both existing single-season plans; deterministic repeated and overlapping ranges; invalid horizons; disposable real 320-generated-player native L5 create/Preview/Save of 152 reservations, first Saved public notice and actual Entry restricted to S1, physical reopen. No private FAX career data is used. This is not a full multi-season match simulation or a benchmark. The existing single-season benchmark remains unchanged for existing callers; multi-season benchmark telemetry and full private reference acceptance are follow-ups. No merge.

## Verified acceptance — 20 December 2026

Production code head b488b4db5e109a67e44fec47b022e54fbf011436; verification-only child ae63207c9008ddd2ece6a584ac58572a4ec8766c. [Actions run 50649565347](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50649565347) passed both lanes:
- 25 source contracts passed in 5.60 s (156287818671): 152 distinct Edition IDs, full payload equality except deliberate identity references, exact dates and distributions, isolated Race sources, stable overlapping source ranges, invalid-horizon rejection and legacy regression coverage.
- 1 real internal CLI/loopback HTTP/L5 test passed in 46.14 s (156287818884) with 320 generated players. Parentless Preview+Create, 54 actual week transitions, signed schedule at S0 W55 owning all 152 reservations, exactly 76 public Season 1 editions at S0 W56 (75 ordinary, one Finals), actual first automatic Entry at S0 W57, no Season 2 public list or applications, physical reopen preserving Saved head and Entry.
- Earlier attempts [50649198642](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50649198642) and [50649371722](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50649371722) passed source contracts but failed at test runtime initialization (G2 profile flags are import-time); final test uses the supported real process entrypoint rather than changing engine flags or bypassing validation.
- Total final candidate: 26 tests passed. Real test stops at first Entry: neither full-season match simulation, second publication nor private reference benchmark is asserted.
