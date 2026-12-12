# FIFA Earth historical evidence audit

This is an internal research correction. It changes evidence attached to new
World imports. Saved Runs own their existing snapshots. The engine's rating
resolution, population inputs and sporting rules are unchanged.

## Baseline and priority

On `0c9ef125058b7420446e82f941ac0171b889d916`, the production loader resolved
6 inline histories plus 244 shards, 35 inline sources plus 280 shards, 40 inline
manifests plus 278 shards, 2,081 verified records and 217 referenced models.
There were 250 identities × 72 years × 6 dimensions, all derived estimates.
The realism audit flagged 175 countries, 37 jumps, 656 flat runs and eight
groups of identical trajectories within FIFA Earth. These are review signals.

There were 32,103 citations to later observations across 127 countries.
India (1,020) and Senegal (940) led that list. Their batch also accounts for
all 680 premature citations to the professional player and club observations.
Unlike a large numeric jump, the dates can be checked without fitting a new
sporting model. The same list of references had been copied to every year
for each dimension in this batch.

| History | Later observations removed | Additional survey-year citations removed | Ratings with changed sources | Prior only |
| --- | ---: | ---: | ---: | ---: |
| Japan | 669 | 6 | 302 | 10 |
| India | 1,020 | 6 | 358 | 131 |
| Morocco | 530 | 5 | 307 | 56 |
| Senegal | 940 | 5 | 374 | 166 |
| Total | 3,159 | 22 | 1,341 | 363 |

The additional four normalized records in one dataset are explicit internal
priors. They add no measured facts. The evidence index excludes them from
empirical calibration. The revised totals are 316 sources, 319 datasets and
2,085 records including 69 project assumptions. All 108,000 authored values
remain `derived_estimate` (85,067 low, 22,933 medium). The sporting cutoff is
2026-10-03. Subsequent research access dates do not extend that cutoff.

## Chronology and limitations

For each dimension, retain the previously reviewed observation list in the
final year and filter it for earlier years. Rebuild the cited source set from
the eligible IDs. When no eligible record remains, use only that territory's
undated project prior at low confidence. Reduce pre-survey participation and
access confidence to low. Preserve numeric anchors, including later endpoints
used for retrospective interpolation. No inference of contemporary public or
AI knowledge follows from a model anchor or a retrospective account.

- [JFA history](https://jfa.jp/eng/about_jfa/history/) separates JSL (1965),
  the training centre (1977), professional league incorporation (1991) and
  competition (1993).
- [AIFF history](https://www.the-aiff.com/history) dates its first regional
  academy to 2012. Its [accreditation announcement](https://www.the-aiff.com/index.php/article/aiff-announces-academy-accreditation-rules-and-regulations-2023-24)
  concerns 2023–24. Programme launches do not measure results.
- [FRMF chronology](https://frmf.ma/fr/histoire-du-football-marocain) documents
  the pre-independence league. The stored FIFA [establishment account](https://www.fifa.com/en/tournaments/womens/womensworldcup/australia-new-zealand2023/articles/morocco-womens-world-cup-team-2023-atlas-lionesses-france-preview)
  and [opening account](https://inside.fifa.com/advancing-football/news/talent-development-scheme-gains-new-ground-in-morocco)
  remain separate. The 2009 date stays disputed and 2019 is cited only from
  that year. Neither date proves a change in academy quality.
- [CAF](https://www.cafonline.com/inside-caf/member-associations/senegal/)
  dates Senegal's federation to 1960. Its [academy retrospective](https://www.cafonline.com/afcon2025/news/football-academies-supply-senegal-s-den/)
  dates Génération Foot, Diambars and the professional league to 2000, 2003
  and 2009. [FIFA](https://inside.fifa.com/advancing-football/news/fifa-forward-paves-way-for-youth-competitions-in-senegal)
  dates national youth leagues to 2020.
- Retain the actual measurement years. Apply a conservative report-year
  floor of 2007 for [Big Count 2006](https://condorperformance.com/wp-content/uploads/2020/02/emaga_9384_10704.pdf)
  ([bibliographic record](https://arc.hhs.se/download.aspx?MediumId=841))
  and 2024 for the [2023 professional report](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023?requester=MediaHub)
  announced on 1 March 2024. The first publication of every original table
  cell is unknown. Annual context does not imply availability at Week 1.

Only the four histories above have been corrected. The audit distinguishes
dated context, later observations, later reports, unknown dates, project
priors and numeric anchors. It cannot certify all publication dates. The
remaining 28,944 later observation citations include retrospective backcasts
and need review by model. No automatic changes follow from the counts.

## Reproduction

Run from the repository root with the locked test dependencies, outside the
PR selector. The cross-world audit reads the comparison world without edits.

```sh
export PYTHONPATH=src:.
out=$(mktemp -d)
python scripts/audit_fifa_history.py > "$out/fifa.json"
python scripts/audit_earth_realism.py --output "$out/realism.json" >/dev/null
python scripts/build_earth_sport_package.py config/earth_research/fifa_earth.json --output "$out/fifa_earth"
python -m pytest -q tests/application/test_fifa_history_chronology.py tests/application/test_earth_seed_progress.py tests/application/test_earth_country_history_integration.py tests/application/test_fifa_calibration_review_export.py
```

The build test compares all touched package outputs byte for byte, accounting
for the original calibration filename. The Run test selects only the four
countries from the real document, saves to SQLite, reopens and compares all
1,728 numeric values and their anchor years with the untouched prototype.
A changed fingerprint can conflict with an older import of the same built-in
version. No historical replacement or automatic migration is requested.

Existing football source rights and branding remain open under the
[release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md). No new third-party
extract, branding, dependency or external distribution is included.
