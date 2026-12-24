# FAX World Tour candidate reference v0.3 — structural test input

**HOLD / non-canonical / not a playable Calendar Package.** This fixture is isolated
from the built-in FAX world and the original 80-edition acceptance contract.
The product owner authorized the 8-player Finals and requested testing the new
reference; the 80-edition acceptance gate and existing signed careers are unchanged.

Source: [issue #2271](https://github.com/Jasmetk0/squash-tour-beta/issues/2271),
[Finals](https://github.com/Jasmetk0/squash-tour-beta/issues/2271#issuecomment-7853121527),
[awards/lifecycle](https://github.com/Jasmetk0/squash-tour-beta/issues/2271#issuecomment-7853221959),
[Q and announcement correction](https://github.com/Jasmetk0/squash-tour-beta/issues/2271#issuecomment-7853281355).
The JSON in `tests/support/fax_reference_season_v03.json` transcribes the 75
regular Edition rows into named fields and replaces the outdated Finals and Q
tables. No player/private career data, real sporting dataset, new dependency,
or production asset is included. No external release approval follows.

## Design identity and planned counts

- 61 weeks, SW1=YW37. 75 ordinary Q/Main Editions + Finals at SW55, 8 players
  in two groups of four, 12 group and 3 knockout matches.
- 3,484 MD places including Finals; 2,344 Q places; 502 qualifier slots;
  492 planned Main BYEs; 3,416 Main/Finals matches + 1,842 Q matches = 5,258
  potential played matches at full occupancy, excluding retirements/cancellations.
- All regular Main opening losses are 1% of the champion award; Q first
  actual loss zero, later Q losses 0.2%/0.4%, Qualified 0.8%. Phase awards
  combine once per Edition. For a one-round Q the first loss maps to
  `qualification_final=0`. Undisputed physical stage names use existing
  `knockout_loss_point_stage` and canonical point tables, not new runtime keys.
- All 76 public announcements planned together in previous SW56. Relative
  week −5 is a design coordinate, not a valid negative Run ordinal, and 0
  is previous SW61. Entry opening for the first four Editions is previous
  SW57 (−4); 9 Editions start Main Entry before SW1. Finals entry is Race-based.
- Geography is intentionally unresolved; the geometry test creates only a
  disposable in-memory synthetic projection with a three-letter placeholder.
  This is NOT a valid country or a materializable package.

## Actual code mapping, blockers and next ordered integration

Inspected buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68` and unmerged
Phase 12 #2270 `42719e17f0b8268fdfbb353dd0300fca580bf514`.
Do not rebase or merge the ongoing runtime candidate from this fixture PR.

1. **Geometry/awards:** `build_fax_reference_bracket_topology` already owns
   physical power-of-two Main and equally divided/padded Q-section geometry.
   The new tests exercise it for all 75 ordinary Editions. In
   `CalendarEvent.required_ranking_point_stages` the aggregate QD size is used
   for required Q awards, even though each independent section plays fewer
   rounds. Static arithmetic identifies 67 affected Editions (65 need an
   unreachable qualification_round and 2 also qualification_semifinal).
   Phase 12 `fax_reference_point_blocker` deliberately separates physical and
   additional Calendar requirements. This candidate implements a narrowly
   versioned opt-in on `event_level_overrides.ranking_points_geometry`:
   `classic_equal_qualification_sections.v1`. The unmarked calculation and
   serialized fields remain unchanged; malformed geometry/unknown version fail
   closed and all physical Main/Q awards remain mandatory. No fake awards.
   Source profile materialization must persist the same marker on new Editions
   only; do not add it retrospectively to signed histories.
2. **Preview/Materialize:** `PreAlphaFaxReferenceMaterializationService` and
   `PreAlphaFaxAcceptanceProfileService` bind the existing 80-edition contract.
   Phase 12 source review keeps the same 80-count gate. Add an explicit
   candidate-profile input and use the existing CanonicalPackageDocument /
   Run-owned Preview/Confirm/Save path; do not lower or replace the release gate.
   Map reviewed source templates, valid test location and exact round-day
   scheduling into existing slots. Until then this fixture is intentionally
   not imported or playable.
3. **First career timeline:** `RunWeekPosition.season_index` is nonnegative;
   Phase 12's opening guard blocks unproved preseason history. Prove a
   legitimate pre-season startup for this profile, with ranking, Turn Pro,
   public World Event and contractual Entry chronology. Reuse normal
   authority and test Viewer/AI no-future-leak, rejection before publication,
   restart/Restore, and full season rollover. Never backdate a Saved event.
4. **Finals:** Phase 12 `FaxReferenceFinalsPlan` is pinned to knockout, SW61,
   Race cutoff SW60. The new group/KO profile requires explicit versioned
   source, actual group match authority and ranking aggregation, SW55 cutoff,
   A1–B2 / B1–A2, and no fabricated winner or Race. Determine from current
   group contracts what can be reused; unresolved abnormal outcomes remain
   fail-closed. Do not translate it as an eight-player knockout.
5. Native Gen II: first prove source-bound positive W3 with existing runtime
   candidate, then new pre-season and SW3–4 actual HTTP/SQLite play, Save,
   restart, Restore/redo, and first full SW61. Use private approved sources only;
   no public runner upload of real/private reference careers. Retain the old
   80-edition benchmark and release evidence; compare performance only on
   matching workloads, and keep the 25-season acceptance gate independent.

## Test command

```sh
PYTHONPATH=src:. GITHUB_EVENT_NAME=fax_v03_contract python -m pytest tests/domain/test_fax_reference_season_v03_contract.py -q
```

Five focused contracts cover geometry and feeder identities, real physical
ranking stage mapping and the observed legacy validation gap, announcement /
entry chronology and protected weeks, exhaustive 64 normal group-outcome
patterns for Finals award-range ordering, and malformed/missing awards and
invalid version/geometry rejection. The source design identifier WC is
namespaced as FAX-V03-WC in structural projection to meet minimum ID length.
The initial #2272 CI failed on this two-character test projection ID (not
on the sporting geometry); this revision corrects the projection for all IDs.
This is structural/component evidence, not sports simulation, integration, or
persistence acceptance. The old 80-edition fixture and its unmarked semantics
are unchanged. Only two production domain modules change, with no default
activation or writer change. GitHub-hosted execution is needed because local
provisioning failed; results must bind to the exact source SHA.
