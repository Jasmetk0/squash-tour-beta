# FIFA Earth review of four African association histories

Internal numerical proposal against `5a2ff2d0c`, reviewed 12 December 2026.
The research cutoff stays 3 October 2026. All 1,728 local ratings retain
low confidence. Source availability and numerical interpolation are separate.

## Model choice and limits

The previous model carried the last anchor unchanged until a new one took
effect. It concentrated decades of assumed growth in a few years, including
the partial year 2026. The v2 proposal keeps every original level at the
original year, including the 1997 DR Congo anchor. It uses the same
[retrospective convention](FIFA_EARTH_ENDPOINTS.md) as the earlier four
histories. Interpolate each pair of adjacent anchors in decimal arithmetic,
round once to tenths with ties up and retain both endpoints on intermediate
years. No new anchor, numerical measurement, performance target or confidence
promotion is introduced.

| Territory | Original years | Changed values of 432 | Maximum increase | Longest flat interval before and after | Dimensions flat for at least 12 years, before and after |
| --- | --- | ---: | ---: | --- | --- |
| Central African Republic (CAF) | 1955, 1961, 1964, 1965, 2026 | 374 | 0.8 | 61 → 12 | 6 → 2 |
| Republic of the Congo (COG) | 1955, 1962, 1964, 1966, 2026 | 375 | 0.8 | 60 → 15 | 6 → 2 |
| DR Congo (COD) | 1955, 1964, 1997, 2026 | 359 | 0.8 | 33 → 16 | 6 → 2 |
| Somalia (SOM) | 1955, 1962, 1968, 2026 | 359 | 0.5 | 58 → 29 | 6 → 6 |

All 1,467 changes are upward because the old anchors increase throughout.
There are 108 unchanged anchor values and 1,620 intermediate estimates.
This choice changes historical cohort inputs. It cannot describe interruptions,
in particular those documented in Somalia. A level line can reflect rounding
even when the two endpoints differ. No additional precision is justified.
The series is unsuitable for point-in-time evaluation. Do not infer the
extent of annual progress from these sources.

## Review of inputs

The previous annual histories ignored 14 populated observations already
in the checked-in surveys. Resolve each observation independently through
the [identity builder](../scripts/build_fifa_observation_identity_resolutions.py).
The all-player estimate informs popularity. Registration and club counts give
limited organised participation context for access and development. Each is
eligible from 2007 under the [Big Count rule](FIFA_EARTH_CHRONOLOGY.md).
The mixed-sex counts include casual participation in the all-player field
and cannot establish a directly comparable national level.

| Code | Big Count association key | Professional report page | Professional fields |
| --- | --- | ---: | --- |
| CAF | central-african-republic | 78 | Both missing |
| COG | congo | 81 | Both missing |
| COD | congo-dr | 82 | Both populated |
| SOM | somalia | 114 | Both missing |

Only COD has the two non-null fields for competition and elite context.
The [professional report was released on 1 March 2024](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023).
Retain its national-sum discrepancy and all missing cells. No neighbouring
or predecessor association can supply missing counts. These surveys are
historical context in later years and are not annual measurements.

### Structural evidence

| First eligible year | Source | Use |
| --- | --- | --- |
| 2019 | [FIFA 2018 report](https://resources.fifa.com/image/upload/xzshsoe2ayttyquuxhq0.pdf) | Affiliation legend and entries 39, 46, 47 and 173. CTA maps to CAF and CGO to COG. Both Congos have a 1964 affiliation year. Approval in 2019 sets the annual floor. |
| 2021 | [FIFA study of competitive balance](https://profootball.fifa.com/pluginfile.php/1760/mod_resource/content/3/CompetitiveBalance_compressed.pdf) | Association founding rows on pages 209, 210 and 215. Only institutional history. The adjacent average club founding row is a different field. |
| 2022 | [FECOFA statutes, September 2022 edition](https://fecofa.cd/public/uploads/document/3e17559d9324496cf7a7fd6d10bdafbe.pdf) | Institutional lineage on the cover of the statutes adopted on 15 September 2022. The year concerns institutional origins. The undated CAF profile gives a different date. Legal continuity and the meaning of that later date are unresolved. |
| 2023 | [FIFA decision on the Congo DR association, 24 April 2023](https://inside.fifa.com/about-fifa/associations/media-releases/normalisation-committee-appointed-in-congo-dr) | FIFA decision to appoint a normalisation committee for FECOFA. Institutional context in 2023 only. The original mandate does not establish an actual exit date or any sporting effect. |
| 2025 | [FIFA decision lifting the suspension of FECOFOOT, 14 May 2025](https://inside.fifa.com/associations/news/fifa-lifts-suspension-of-congolese-football-association) | A temporary measure affecting the Republic of the Congo association within 2025. The same report dates both decisions. No claim is made about domestic suspension, subsequent status or magnitude of a sporting effect. |
| 2024 | [FIFA account of a renovated technical centre in the Central African Republic, 23 January 2024](https://inside.fifa.com/news/central-african-republic-president-inaugurates-national-technical-centre) | Inauguration of a renovated national facility, distinct from a separate planned centre. Single facility context for 2024 only. No countrywide availability, completion of additional projects or coaching effectiveness inferred. |
| 2017 | [FIFA report on Banadir Stadium, 8 September 2017](https://inside.fifa.com/associations/news/somalia-to-enjoy-first-floodlit-game-for-30-years-2907420) | Retrospective report on earlier redevelopment of Banadir Stadium in Mogadishu. Use for facilities in the year of the report only. The announced fixture is not treated as an observed match. This facility is distinct from Stadium Mogadishu. |
| 2020 | [FIFA report on reopening Stadium Mogadishu, 1 July 2020](https://inside.fifa.com/en/advancing-football/fifa-forward/news/joyous-return-for-stadium-mogadishu-after-16-year-wait) | Reopening of one venue following a period of disruption. No national capacity, continuous availability or date of completion at other venues is inferred. |

Retain the undated CAF profiles of [Central African Republic](https://www.cafonline.com/inside-caf/member-associations/central-african-republic/),
[Congo](https://www.cafonline.com/en/inside-caf/member-associations/congo/), [Congo DR](https://www.cafonline.com/en/inside-caf/member-associations/congo-dr/)
and [Somalia](https://www.cafonline.com/inside-caf/member-associations/somalia/) in the research register.
The current editions cannot establish their first availability. In particular,
the Congo DR profile lists creation in 1997 alongside affiliation in 1964.
The FIFA study and FECOFA statutes give 1919 for institutional origins.
The [federation history](https://fecofa.cd/fr/fecofa/histoire) describes a predecessor.
The precise legal continuity and the meaning of the profile's 1997 entry
remain open. The annual model retains a separate 1997 numerical knot and
state-name change. Neither establishes the foundation of an association.

### Territorial display

Historical names are year-end labels for current Earth territory. They
are distinct from the supporting reports and supply no numerical evidence.
The 48 revised labels do not change any canonical code.

- Use descriptive pre-independence labels for the [Central African Republic](https://history.state.gov/countries/central-african-republic)
  and [Congo (Brazzaville)](https://history.state.gov/countries/congo-republic).
  The [UN membership guide](https://research.un.org/en/unmembers/currentmembers)
  places the imperial title in 1976–79. The year-end labels use 1976–78.
- The [UK historical names table](https://www.gov.uk/government/publications/country-names/timeline-of-country-name-changes-in-hmg-use-1919-to-present) records the 1969 and 1992
  title changes for Brazzaville. The [Congolese embassy](https://us.ambacongo.org/en/the-congo/history/)
  places the transition in 1991. Use a short geographical label in 1991.
- The [UN catalogue](https://digitallibrary.un.org/record/1202065) distinguishes
  the Léopoldville name, the 1964 change, Zaire and the return to the
  Democratic Republic name in 1997.
- The [UN Somalia report](https://somalia.un.org/sites/default/files/2020-02/somalia_2001_en.pdf#page=215)
  records the 1960 union. Earlier years do not imply a combined national survey.

## Coverage, audit and use

Out of 1,728 local estimates, 246 cite surveys and 37 have structural
reports, with four in both groups. The other 1,449 rely on a local project
prior alone. The stricter treatment of undated profiles increases the
bundle's prior-only count from 29,164 to 30,481. There are now 77,327
estimates with later numerical endpoints. The 250 territories retain
108,000 complete estimates, 390 source records, 395 datasets, 2,224
observations and 217 referenced models.

The existing 12-year screen identifies the longest interval per country
and dimension, retaining the earliest tied interval. It falls from 632
to 620 flagged pairs. The new `flat_review` expands each pair into all
qualifying intervals, including ties. `selected_by_screen` marks the first
longest interval. `ratings_in_intervals` counts all annual ratings in these
intervals. Each rating belongs to at most one run of a given dimension.
The audit and calibration artifact's `summary.json` retain the detailed
intervals. The calibration export's console output omits that list.

Of the 620 longest intervals, 306 reuse one anchor, 43 reference multiple
anchors at equal levels, and 271 reference anchors at different levels.
These counts concern only the first longest interval per pair.

| Code | Intervals before | Intervals after | Ratings in intervals before | Ratings in intervals after |
| --- | ---: | ---: | ---: | ---: |
| CAF | 6 | 8 | 366 | 96 |
| COG | 6 | 7 | 360 | 93 |
| COD | 12 | 3 | 372 | 44 |
| SOM | 6 | 17 | 348 | 264 |
| Total | 30 | 35 | 1,446 | 497 |

The number of separate intervals increases in three histories. Rounding
splits a long constant period into several shorter ones. Both counts matter.
The audit groups intervals by the number and levels of referenced anchors.
Years with only priors and years with at least one report bound need not
sum to the interval length. Some observations have only event dates.
Nothing in the screen determines a replacement rating.

The complete bundle contains 1,251 qualifying intervals covering 29,104
ratings. Subtracting the four revised histories and restoring the four
parent histories gives 1,246 intervals covering 30,053 ratings in the parent.

Compare each output with its own tracked file. The research writer keeps
literal UTF-8 characters. The package writer escapes non-ASCII characters
in country histories, so the two representations of Léopoldville decode
to the same name but differ in bytes.

```sh
set -eu
export PYTHONPATH=src:.
out=$(mktemp -d)
python scripts/materialize_fifa_africa_endpoints.py --output "$out/review"
python scripts/build_earth_sport_package.py config/earth_research/fifa_earth.json --output "$out/fifa_earth"
for code in CAF COG COD SOM
do
  cmp "$out/review/$code.json" "config/earth_research/countries/fifa_earth/$code.json"
  cmp "config/world_packages/fifa_earth/generation/country_histories/$code.json" "$out/fifa_earth/generation/country_histories/$code.json"
done
python scripts/audit_fifa_history.py > "$out/audit.json"
python -m pytest -q tests/application/test_fifa_history_chronology.py tests/application/test_earth_seed_progress.py tests/application/test_earth_country_history_integration.py
```

The tests retain independent integer anchors and compare every annual
rating, citation and territorial label across research and SQLite Run
reopen. The new imports have different fingerprints. Existing Runs keep
their snapshots, with no automatic migration or season acceptance.
The new source records contain individual factual summaries and locators.
The original publications are not redistributed. The [release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md)
remains open for source permissions, product use and external distribution.
