# Native Gen II FAX v0.3 recurring reference template
Stacked on #2321 (generic immutable multi-Finals reservations). New opt-in source builder:
```python
clock = RunCalendar.fax_default(start_year=2030, season_count=3)
document = build_fax_v03_multi_season_portfolio_document(
    load_fax_v03_design(), clock, first_season_index=1, season_count=2,
)
```
This produces a single frozen Category package with 152 unique owned Editions (150 ordinary, two native Finals; 76 per playable season). Each ID uses the Run's absolute season index, e.g. FAX-V03-S01XB01 and FAX-V03-S02XB01; legacy unqualified IDs and default single-season builder are unchanged. Points, draw geometry, QA/WC calibration, slots, Race best-N, seeds and sporting policies are from the existing reviewed design and single-year planners; only Edition IDs, explicit WC audit references and Finals direct-entry source identities are season-qualified. No new sport rule is invented. Provenance binds exact source fingerprint of every generated season; overlapping ranges on the same Run calendar produce identical entities.

A real preceding season is necessary: schedule at S0 W55, publication at S0 W56, first Entry at S0 W57; actual sporting target seasons S1 and S2. They each use their preceding season's announcement and W55 Finals cutoff. Multi-season portfolios opt into chronological prefix closure. Bounds: at least two consecutive Seasons within indices 1..49, consistent with the currently shared Race schema.

Testing (pending): full source geometry/points/dates equality against both existing single-season plans; deterministic repeated and overlapping ranges; invalid horizons; disposable real 320-generated-player native L5 create/Preview/Save of 152 reservations, first Saved public notice and actual Entry restricted to S1, physical reopen. No private FAX career data is used. This is not a full multi-season match simulation or a benchmark. The existing single-season benchmark remains unchanged for existing callers; multi-season benchmark telemetry and full private reference acceptance are follow-ups. No merge.
