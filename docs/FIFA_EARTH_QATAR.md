# Qatar evidence and report dates

Internal research reviewed on 12 December 2026 against `7fe74f5c`. The
annual cutoff remains 3 October 2026. No changes to the 432 numerical
estimates, historical labels, anchors, model identifier or survey counts.

## What changed

One source about football growth in the 1950s appeared in all six dimensions
in all 72 years. In 1955–58 the decade had not even ended. Those 24 links
accounted for every remaining `other_overlapping_period` flag. The other
21,156 period flags concern explicit baselines and derived territorial
context. They remain visible under the same audit rules.

The [QFA history](https://www.qfa.qa/en/football/history) dates its formation
to 1960, FIFA entry to 1963 and AFC entry to 1967. The
[QFA strategy page](https://www.qfa.qa/en/vision-mission) repeats the dates
and describes plans for 2024–30. We could not date either edition to the
cutoff. Retain the original claims in the source register for review.
Neither page supplies annual evidence. The 1963 and 1967 knots survive
as authored inputs. They provide no independent support for the dates.

## Dated evidence

| Bound | Source | Use |
| --- | --- | --- |
| 2019 | [Rolim, Diagoras 3, 132–152](https://www.diagorasjournal.com/index.php/diagoras/article/view/68), [author copy](https://www.researchgate.net/publication/337026961_Qatar_in_the_Olympic_System_The_emergence_of_the_Al-Thani_Nation_representatives_and_diplomatic_recognition_1971-1981) | Pages 139–140 discuss provisional status in connection with the 1970 Gulf Cup and a reply acknowledging full FIFA membership in 1972. The original correspondence has not been independently reviewed. The description of subsequent AFC membership does not establish a safe annual date here. |
| 2019 | [FIFA report for 2018](https://resources.fifa.com/image/upload/xzshsoe2ayttyquuxhq0.pdf#page=150) | The affiliation legend and entry 156 give 1972. Use the report approval year. The study and FIFA list agree on 1972 for full affiliation. The QFA's account remains a separate claim. |
| 2021 | [FIFA competitive balance study, p. 197](https://profootball.fifa.com/pluginfile.php/1760/mod_resource/content/3/CompetitiveBalance_compressed.pdf#page=197) | The Qatar column of the association foundation row gives 1960. The year in the following row describes clubs. |
| 2024 | [QNA interview, 5 June](https://qna.org.qa/en/news/news-details?date=5/06/2024&id=0030-qfa-director-of-football-development-to-qna-current-season-among-most-successful,-qatari-national-team-aims-for-2026-world-cup) | Coaching cooperation and elite programmes inform development and elite support. The season calendar informs competition only. These three uses end in 2024. No membership dates, budgets, participation estimates or evaluations of playing strength are drawn from this interview. |

Institutional claims provide historical context for tradition alone.
The five other attributes retain their own survey boundaries in 2007
and 2024. Only project priors remain for 358 estimates. For 55 ratings,
confidence falls from medium to low. The legacy citations removed comprise
432 uses of the decade account, 402 of formation, 192 of FIFA membership,
180 of AFC membership and 12 of the strategy. All 432 citation lists change.

There are now 384 source records, 389 datasets and 2,210 observations.
The model still uses retrospective interpolation and has no direct
validation of annual levels. Only individual factual summaries are stored.
No bulk reproduction, archival verification or clearance for external use
is claimed. The [release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md) remains open.

## Reproduction

```sh
export PYTHONPATH=src:.
out=$(mktemp -d)
python scripts/materialize_fifa_qatar.py --output "$out/qatar"
python scripts/materialize_fifa_emirates.py --output "$out/emirates"
cmp "$out/qatar/QAT.json" config/earth_research/countries/fifa_earth/QAT.json
cmp "$out/emirates/ARE.json" config/earth_research/countries/fifa_earth/ARE.json
python scripts/build_earth_sport_package.py config/earth_research/fifa_earth.json --output "$out/fifa_earth"
cmp "$out/qatar/QAT.json" "$out/fifa_earth/generation/country_histories/QAT.json"
python scripts/audit_fifa_history.py > "$out/audit.json"
python -m pytest -q tests/application/test_fifa_history_chronology.py tests/application/test_earth_seed_progress.py tests/application/test_earth_country_history_integration.py
```

The two materializers share survey validation. Each has independent
territorial rules for structural evidence. Tests compare rebuilt histories
with published bytes, pin the previous Qatar numbers and verify the evidence
after SQLite Save and reopen. A fresh import may have a different fingerprint.
Existing Runs keep their saved snapshots.
