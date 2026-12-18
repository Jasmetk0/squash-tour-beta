# Provisional FAX reference points v1 — 18 December 2026

**Owner authority:** Radim delegated selection of the appropriate current FAX qualification values on 18 December 2026, expressly noting that they may change later. This checkpoint selects a provisional, versioned reference profile only, not a universal or permanent sport rule. Master PAQ-096 for the complete first Official category set remains open for all other categories and seasons. No release authorization.

## Exact profile (opt-in)

`config/points/fax_reference_2000_2001_v1.json` is a separate, explicit Season Category Points registry input for the reference 2000/2001 FAX source. It is not the normal registry at `config/simulation/season_category_points.json` and is never applied automatically. Use an owned copy for any write-capable operation; keep the versioned source immutable. The normal Main points are exactly the current baselines in `config/points/mvp_points.json`, with no changed Main distribution.

| Outcome | Gold | Platinum |
| --- | ---: | ---: |
| Champion | 1400 | 2500 |
| Finalist | 920 | 1650 |
| Semifinal | 560 | 1000 |
| Quarterfinal | 290 | 520 |
| Round of 16 | 150 | 270 |
| Round of 32 | 80 | 140 |
| Qualification winner | 40 | 70 |
| Qualification finalist | 20 | 35 |
| Qualification semifinalist | 10 | 18 |
| Qualification round loss | **not reachable** | 9 |

The tested qualification values halve the preceding award (round up). Gold's four independent sections of four entrants have only two physical rounds; its extra file key `qualification_round: 5` is a compatibility value for the existing shared Calendar/Entry completeness gate, **not an attainable Gold award**. The reviewed physical topology excludes this stage for Gold. Do not add a match or result or change global required-stage semantics. Removing that old shared requirement needs versioned compatibility review because computed fields also feed Saved source fingerprints.

To inspect the candidate without writes:

```bash
PYTHONPATH=src:. python -m tools.audit_fax_native_playability --canonical-summary --category-points config/points/fax_reference_2000_2001_v1.json --output /tmp/fax-provisional-v1-summary.json
```

The existing legacy v2 diagnostic still returns its nonzero exit; this is intentional. The explicit profile clears only the point-input prerequisites of the 80 copied ordinary Gold/Platinum reference editions. It cannot authorize announcements, Entry, draws, match execution, playability, Finals, other categories, other seasons or a pre-alpha release. Existing Saved careers, earlier test-only data and default initialization remain unchanged. Future calibration must be another version with reviewed adoption into new source snapshots; never retrospectively recompute already signed results.

## Verification evidence

Exact implementation commit: `571dccbd99229328b6cb5abc3a07293f1ca7d2e1`. Isolated [GitHub Actions verification 50380599501](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50380599501) (verification-only head `a46f6d21f8844809cb356212ccc9d986eb38d29f`): **16 passed, 24 warnings, 12.88 seconds**. Includes HTTP Admin source preview and rejection of a stale preview after the explicit points input changes (409; no Run written).

Read-only canonical audit with explicit profile, source fingerprint `58fdf7fe3b0cb169bf98eb681c186b58b51490a6291cefbbfb846fdfffd312cb`:

- Ordinary copied reference editions: 80; expected physical matches: 3440 (unchanged).
- Missing physical point-input awards by edition: 80 → 0; missing additional shared gate values by edition: 40 → 0.
- Still missing explicit announcement fields in 80 editions; the two earliest W1 editions have no preceding in-Run week. Legacy v2 refuses all 80 by design.
- This is not a full native career or season acceptance. Next: positive native Gen II creation and announcement lifecycle witness with the explicit versioned source; preserve separate authority and deterministic replay.

## Native L5 independent creation evidence

Acceptance harness: `tests/experiment_gen2/fax_reference_profile_native_acceptance.py`, implementation commit `cf829c0ad746661dc33592e11c4cd741e9197a57`. Real [GitHub Actions run 50381903472](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50381903472), verification-only head `9a9c3cd9b5b9db17221fabb1ac5b4f9acefa12c4`, **1 passed in 20.22 s** (Python 3.11.18). First run 50381750635 reached native population, but the new harness incorrectly omitted the signed lifecycle from its strict InitialWorld reader payload; fixed only in harness, not engine.

- Parentless neutral L5 origin → reviewed source → installed packages → v87 population → signed opening prestart History. Five immutable revisions; 1,000 distinct players, 80 ordinary reference Editions; exact owner-reviewed W1 two-Edition plan and bindings. Other 78 notices are not asserted.
- Setup 12.982 s; fresh, read-only replay with stock ORM and sporting runtime imports forbidden, after deleting the disposable registry: 6.688 s. Maximum RSS 246104 KiB for timed pytest command; end-to-end wall 21.59 s. Native SQLite primary 1,236,992 bytes, SHA-256 `e9fa6fb45b6fbabfc95f478bba17ff55c49da1a6456c9a26420e1f2ac1124672` (disposable, not uploaded).
- World fingerprint `e21077edc830ae636256f941e85495193d8065b7998c452625a5ce273df8418c`; Calendar document with opening plan `5e1a3a1d5d875c0875f83fafb01f024be3c88bdc3034128c29490f6fac2e1c94`. Calendar document digest differs from the earlier plan-less audit build fingerprint by design.
- HEAD `saved-revision-a50b23d6199632df6fa3e50e74f36a6f`; root `7dae2c85e35b365c14ec6c3292caba5ef7916e62f79fef1879bc13cdd53a76fc`. No dirty draft; SQLite quick/foreign key checks passed. Original World, templates, profile and saved primary unchanged by the replay.
- No accepted Entry decisions, Draw, Health, matches, activation, Browser or full-season acceptance claimed. Source and existing approved test-only timing unchanged.

## Extended same-source native Entry / Draw / Health evidence

Harness extended at `7693538972991f432b3a4997398c4c3fbecd44e9` (test blob `df4056ca97d70284f6937e88bbc1858e5276050c`). [GitHub Actions 50382260252](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50382260252) on verification-only head `bd0f21b09ce74925431202757a0e665097dc344f`: **1 passed in 99.92 s**, Python 3.11.18, wall 1:41.27, max RSS 337276 KiB. Same source fingerprints as stage-five witness; fresh Run identity, not a mutable reuse of that earlier database.

| New review and Save | Evidence | Seconds (includes prefix audit) |
| --- | --- | ---: |
| Entry | 2 historical slots, 738 verdicts | 17.749 |
| Draw | 6 reviewed package entities | 29.487 |
| Fresh Health | 1,000 identity profiles | 33.329 |

All three previews succeeded with SQLite query_only enabled. Each confirmed action preserved all its prior authenticated headers; final eight immutable revisions had no live Tour/checkpoint, no pending Draft. Full setup 89.581 s; independent no-stock-ORM/no-sporting-runtime replay 9.896 s after disposable source registry was removed; primary 3,424,256 bytes, SHA-256 `34a1c6620b84c8a340b83ef0cef57e3502eb7f0d4ca15ecf19feb170876f3ab0`. HEAD `saved-revision-59dd2f60871afc65babc22a14bf32a2d`, root `cf529b20a5a0cb501c7df29899f2fbf80b094edc3c6f9efa420aae99f278f1f5`. Primary checks and source immutability passed; no database uploaded. Counts and timings are per generated witness, not cross-owner determinism/throughput claims.

Next: reviewed stage-nine physical W1 frame and actual Saved Draw adoption/play, then the four-Edition native mode and its W3 pilot; extend only with distinctly versioned scope, following the existing approved v5 prestart and T−8 regular schedule (005–079, `docs/FAX_REGULAR_ENTRY_SCHEDULE.md`), not new invented announcement dates. Position 080/FAX Finals remains separately controlled. The two-Edition fresh reference now has real saved preparation through Health but no actual match or public readiness. Full Fast CI for #2270 is still held by the earlier checkout failure; do not infer merge authorization from either isolated run.
