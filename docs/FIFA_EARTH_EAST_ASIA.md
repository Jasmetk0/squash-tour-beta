# FIFA Earth evidence for Hong Kong, Macau and Chinese Taipei

Internal review of `8c0667912`, 12 December 2026. Data cutoff 3 October 2026.

All 1,296 annual estimates remain low confidence. All 60 original anchor
values, their effective years, historical labels, scope notes, model IDs
and 2026 fallback inputs are unchanged. The shared materializer now has
an explicit `carry_forward` option for these three existing stepped models.
Long periods without a numerical change remain visible. A new source alone
cannot identify the shape or size of a trend.

| Earth code | Anchor years | Longest flat period | Prior alone | At least one report |
| --- | --- | --- | ---: | ---: |
| HKG | 1955, 2011, 2026 | 1955–2010 | 357 | 75 |
| MAC | 1955, 1978, 2026 | 1978–2025 | 364 | 68 |
| TWN | 1955, 1980, 1989, 2026 | 1989–2025 | 364 | 68 |
| Total | | | 1,085 | 211 |

## What the sources support

The parent attached institutional events to all six attributes. In Macau
642 annual references to the [21 May 2020 FIFA account](https://inside.fifa.com/news/tiny-macau-eyes-big-gains-from-down-to-earth-development)
preceded that publication. The 1939 and 1978 events remain in the register
and are eligible for tradition from 2020. A separate affiliation list
was available earlier.

The [HKFA chronology](https://www.hkfa.com/en/about-us/organisation) and
[CTFA history, section 一、會史](https://www.ctfa.com.tw/aboutus/ctfa-organization/40-about-ctfa/basic-info/46-2011-04-20-07-42-37.html)
do not establish when the consulted text became available. The parent
used 960 and 1,374 annual references to these pages respectively. Keep
the records for research and remove the annual links. The CTFA account
distinguishes its 1980 English name change from its 1989 AFC return.
Neither establishes a step in coaching or competition quality. TWN
represents the Chinese Taipei association in this package. The 1924
founding year concerns institutional lineage. No China PR totals or
assumptions about the location of that event are transferred.

| First use | Evidence | Scope |
| --- | --- | --- |
| 2007 | [Big Count chronology](FIFA_EARTH_CHRONOLOGY.md), 2006 fields for hong-kong, macau and chinese-taipei | The mixed all-player count informs popularity. Registration and clubs describe organised participation for access and development. No annual remeasurement. |
| 2010 only | [Hong Kong government, 11 March](https://www.info.gov.hk/gia/general/201003/11/P201003110208.htm) | A development review recommended youth provision and a pitch strategy. Acceptance in principle cannot establish implementation. |
| 2011 only | [Hong Kong government, 21 December, reply (c)](https://www.info.gov.hk/gia/general/201112/21/P201112210341.htm) | Project Phoenix, actual district grants and youth programme support. The [2014 reply](https://www.info.gov.hk/gia/general/201402/12/P201402120253.htm) corroborates the funding chronology. Budget intentions are excluded from effects. |
| 2019 | [FIFA 2018 financial report](https://resources.fifa.com/image/upload/xzshsoe2ayttyquuxhq0.pdf), affiliation legend, entries 43, 88 and 117, approval in 2019 | TPE and HKG affiliation in 1954, MAC in 1978. Tradition only. FIFA affiliation does not establish continuous confederation membership. |
| 2021 | [FIFA competitive balance study](https://profootball.fifa.com/pluginfile.php/1760/mod_resource/content/3/CompetitiveBalance_compressed.pdf), printed pages 193 and 195 | The association founding row gives 1914 for HKG, 1924 for TPE and 1939 for MAC. The club rows serve a different purpose. |
| 2021 only | [FIFA, 8 April](https://inside.fifa.com/en/news/proud-history-and-ambitious-plans-in-hong-kong) | The Hong Kong Premier League began in 2014. Restrict the retrospective account to competition context in its publication year. |
| 2024 | [Professional report release, 1 March](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023) | Use the two 2023 professional fields on page 28 only for HKG competition and elite context. Both fields on pages 26 (Chinese Taipei) and 41 (Macau) are missing. No zeros or proxies. |
| 2025 only | [AFC Grassroots Review 2024](https://assets.the-afc.com/Corporate_Page/Technical/AFC-Grassroots-Review-2024.pdf), [release on 18 April 2025](https://www.the-afc.com/en/about_afc/technical/grassroots.html/news/afc-grassroots-review-2024-and-afc-elite-youth-bulletin-available-now) | Hong Kong summer programme, Macau summer classes, Chinese Taipei school programme. Only local development context. No claim of continuation in 2026. |

All eleven populated survey fields require exact direct resolution.
The raw country code can be absent. The checks reject reassignment,
a different professional page, missing numbers and unapproved fields.
Report years are conservative first-use bounds for the cited publications,
not claims about the earliest possible knowledge of an event.

## Audit interpretation

The histories contain 1,224 ratings in intervals of at least twelve
years. Of these, 197 cite a report and 1,027 have only project assumptions.
Across the full package, 31,566 ratings now use only priors, up from 30,481.
The 77,327 later numerical endpoints and 29,104 ratings in long intervals
are unchanged. There are 394 source records, 399 datasets, 2,236
observations and 217 referenced models.

The new `flat_review.publication_review` orders country and source pairs
by the number of annual ratings in long intervals that cite a dated
observation with no registered publication year. It counts each source
once per rating. A rating citing several such sources can appear under
each. A mixed rating also counts in `ratings_with_report` and is excluded
from `ratings_with_event_but_no_report`. Some other ratings use period
baselines. The three counters therefore need not exhaust all intervals.
The full queue is in the audit and calibration artifact's `summary.json`.
CI console output retains the first ten rows. This queue identifies
dates to investigate. Its position does not justify a numerical change.

## Reproduction

```sh
set -eu
export PYTHONPATH=src:.
out=$(mktemp -d)
python scripts/materialize_fifa_east_asia.py --output "$out/review"
python scripts/build_earth_sport_package.py config/earth_research/fifa_earth.json --output "$out/fifa_earth"
for code in HKG MAC TWN
do
  cmp "$out/review/$code.json" "config/earth_research/countries/fifa_earth/$code.json"
  cmp "config/world_packages/fifa_earth/generation/country_histories/$code.json" "$out/fifa_earth/generation/country_histories/$code.json"
done
python scripts/audit_fifa_history.py > "$out/audit.json"
python -m pytest -q tests/application/test_fifa_history_chronology.py tests/application/test_earth_seed_progress.py tests/application/test_earth_country_history_integration.py
```

The SQLite test pins the parent numerical series and revised citations
after Preview, confirmation, Save and reopen. Changed inputs produce new
fingerprints for new imports. No automatic migration of existing Runs.
The individual factual records include source locators. No original report
is redistributed. Keep external use and source permissions subject to the
[release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md).
