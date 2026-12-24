# Gen II chronological Finals prefix closure

## Scope and compatibility

Production implementation: 82d286474eb25ecd6f3d536898830f1d4f185430. Draft PR #2320, stacked on #2319. New native Finals sources may opt into the frozen `terminal_week_then_edition_id.v1` portfolio order. Ordinary and Finals editions are sorted together by actual terminal week and edition ID; adopting a draw replaces its reservation in place. Archived authorities must correspond to the confirmed owned schedule prefix; missing upcoming/drawn authority or inconsistent active suffix fails closed. Legacy source serialization, ordering and identities are unchanged when the optional policy is absent. The FAX native reference builder exposes an opt-in, not a default migration. No storage schema change.

## Recorded acceptance (synthetic, no private reference data)

- [#2319 negative control](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50622124026): physical reopen after actual summary eviction failed with Finals award differing from published contribution (327.24 s).
- [#2319 corrected legacy scenario](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50622125998): passed physical reopen, next-season W14 play, closure and independent replay (343.07 s).
- [#2320 targeted Actions acceptance](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50633959176), workflow-only child 3700ccfe272103d5be252e04bddf52ec6f76bfaf: 90 focused tests passed (3.69 s); actual W52 72-player test (two ordinary events and Finals, including actual award eviction, next-season W14 and independent replay) passed in 71.43 s. At W11 SQLite showed exactly three closed editions, at least 15 closed played matches and a positive closed event prefix; the later reservation did not pin the earlier Finals. The separate actual legacy Restore job also passed. Total 92 targeted tests.
- Observed comparison 343.07 -> 71.43 s (-79.18%, 4.80x). These are comparable scenario durations across distinct Actions runs and source identities, NOT a controlled paired benchmark; do not extrapolate to full FAX runtime or RSS.
- No full private 1,040-player FAX reference run or measured RAM saving yet. Local executor provisioning failed; no private reference data was transferred to public Actions.

## Next implementation dependency

Multiple native Finals seasons must use independent immutable reservations and unique edition identities. Preserve legacy singleton serialization and evidence; use a versioned multi-source representation with chronological ordering required for new multi-reservation portfolios. First supported contract: distinct seasons and cutoffs; reject ambiguity rather than infer sporting rules. Pass explicit reservation authority through admission, draw, stage, restore and independent verification; expose per-edition inspection. FAX adapter must generate distinct season-qualified edition identities before repeated full seasons. Verify an actual two-Finals career, closure, reopen, replay and legacy identity. Do not merge without owner approval.
