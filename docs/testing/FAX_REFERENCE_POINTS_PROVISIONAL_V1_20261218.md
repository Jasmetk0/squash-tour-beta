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
