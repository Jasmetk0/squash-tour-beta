# FIFA Earth retrospective estimates for four territories

This is an internal proposal for review on top of [the evidence correction](FIFA_EARTH_CHRONOLOGY.md)
at `ed26f3a9cb315e670281d2dbeed582e8d0d1075c`. It changes numerical inputs
for new imports. The package still ends on 3 October 2026.

## Decision and cost

The four v1 histories held authored levels constant between widely spaced
anchor years. This concentrated 17 of the 37 flagged changes in a single year,
2026. A report appearing in 2026 does not establish a sudden change in that year.
The v2 models keep all 60 authored numbers across ten anchors. They interpolate
each dimension linearly, rounding once to the nearest tenth, half up. There is
no added knot, result fitting, new measured rating or confidence promotion.

| Code | Original anchor years | Values changed out of 432 | Largest absolute difference | Jumps of at least 1.5 removed | Ratings with dated context now |
| --- | --- | ---: | ---: | ---: | ---: |
| KIR | 1955, 2026 | 411 | 2.2 | 6 | 4 |
| MNP | 1955, 2000, 2026 | 404 | 1.6 | 6 | 11 |
| PRK | 1955, 2026 | 410 | 2.3 | 3 | 22 |
| TUV | 1955, 1978, 2026 | 397 | 1.5 | 2 | 23 |

This changes 1,622 of 1,728 ratings. All changes are upward against the
old steps. The biggest change is PRK elite support in 2025, from 4.8 to 7.1.
The effective annual resolver reads that value directly. The values for 2026
and the subsequent carry-forward are unchanged in all four histories.
All four series now move by at most 0.1 per year. Smoothness is a
mathematical consequence, not evidence that development actually followed
that path. Periods of interruption and reversals remain largely unknown.
The 1,668 intermediate ratings explicitly retain both numeric endpoints.
These estimates would be unsuitable for point-in-time forecasting or backtests.
Only 60 ratings have any dated context. The other 1,668 rely on local priors.
These are different partitions of the ratings despite their equal sizes.

## Evidence review on 12 December 2026

The year below is the earliest annual use allowed in the model. Event years
remain separate. Context identifies activity or institutional history only.
No observation sets an anchor, a growth rate or the timing of a numeric change.

| Territory | Source | Earliest use | Scope and uncertainty |
| --- | --- | ---: | --- |
| KIR | [OFC review of the Kiribati visit](https://www.oceaniafootball.com/archives-8309/) | 2010 | Kiribati coaching and refereeing activities. The visit does not establish completion of planned infrastructure. |
| KIR | [OFC development update for Kiribati](https://www.oceaniafootball.com/football-development-ramping-up-in-kiribati/) | 2020 | Kiribati referee education. A reported course does not establish continuous provision or population coverage. |
| MNP | [AFC Congress decision on Northern Mariana Islands membership](https://www.the-afc.com/en/about_afc/afc_congress/afc_congress_2020/news/afc_congress_approves_nmifa%E2%80%99s_membership.html) | 2021 | AFC association status, including a retrospective account of the associate period. The decision belongs to the 2020 Congress. Use 2021 as a conservative web availability year. AFC status does not imply FIFA membership. |
| MNP | [NMIFA-hosted news report on the Koblerville training centre](https://nmifa.com/2022/10/31/nmifa-inaugurates-2nd-regulation-size-pitch-governor-donates-750000/) | 2022 | Regulation-size pitches in Koblerville. Local reporting hosted by NMIFA. Venue existence does not establish broad access, utilisation or completed spending. |
| PRK | [FIFA visit to Pyongyang](https://inside.fifa.com/organisation/president/news/fifa-president-starts-east-asian-tour-by-attending-korean-derby-in-pyongyang) | 2019 | Pyongyang International Football School. The report confirms a visit, without establishing an opening date or national coverage. |
| PRK | [DPR Korea Football Association statutes, 2020 edition](https://assets.the-afc.com/migration/d/p/dprk-fa-statutes-edition-2020) | 2020 | Affiliation as stated in the association statutes hosted by AFC. Edition year only. This clause does not establish original accession dates or current participation. |
| PRK | [FIFA profile of football in DPR Korea](https://inside.fifa.com/en/news/enigmatic-north-korea-and-their-distinctive-football-achievements) | 2020 | Federation foundation, national technical centre and league structure as reported in 2020. The publication gives historical and structural context. It cannot certify a membership snapshot in 2026 or measure the six attributes. |
| TUV | [OFC Congress account of association admissions](https://www.oceaniafootball.com/archives-18369/) | 2009 (paired) | One of two accounts of Tuvalu admission to OFC as an associate. The OFC account published in 2009 gives a different date. Keep the two claims together and the effective date unresolved. |
| TUV | [OFC account of Tuvalu preparations in Fiji](https://www.oceaniafootball.com/archives-13481/) | 2007 | Tuvalu status and preparations for the Pacific Games. The article attests to associate status by July 2007. It does not settle the effective date. |
| TUV | [OFC and Tuvalu cooperation agreement](https://www.oceaniafootball.com/archives-14971/) | 2009 | Cooperation and a retrospective statement on Tuvalu admission. Admission chronology differs from the 2006 Congress account. Commitments do not demonstrate delivery or payments. |
| TUV | [OFC coaching course in Funafuti](https://www.oceaniafootball.com/tuvalu-islands-fa-certifies-more-coaches-in-a-push-to-grow-football/) | 2024 | Coach education and a temporary venue constraint in Tuvalu. One episode of flooding cannot establish a lasting loss of access. Course attendance is not a national measure. |

- KIR uses the clinic and referee course only in their report years.
  The [2026 visit](https://www.oceaniafootball.com/a-new-chapter-for-football-in-kiribati-begins-with-ofc-visit/)
  supplies workshop and associate context only. A first-visit interpretation
  would conflict with the earlier visit report.
- MNP records the July 2009 and December 2020 AFC transitions together from
  2021. The [AFC follow-up](https://www.the-afc.com/en/about_afc/about_afc/the_president/news/shaikh_salman_reaffirms_support_to_nmifa_.html)
  corroborates the decision. Both the July 2018 facility and the second pitch
  enter only with the 2022 report. The former undated directory was checked after the package cutoff.
  The end snapshot now uses the East group on page 20 of the
  [activity report](https://assets.the-afc.com/AFC_Congress/2026/36th-AFC-Congress-2026---Activity-Report.pdf#page=20)
  for the [28 April 2026 Congress](https://www.the-afc.com/en/about_afc/afc_congress.html/news/stage-set-for-36th-afc-congress-2026).
- PRK uses the 1945 founding claim from the 2020 profile only from its
  publication year and only for institutional tradition. The misattributed
  2026 membership claim is removed. Statutes article 1(3) supplies the
  edition-year affiliation statement. The school, centre and league are
  separate contexts for development and competition.
- TUV uses the July 2007 report for associate status. The 2006 and 2007
  admission claims enter together only from the 2009 account. Neither is
  selected as definitive. The 2009 agreement and 2024 course are single-year
  context. The temporary displacement affects only 2024 access evidence.
  [Congress in 2026](https://www.oceaniafootball.com/32nd-ofc-ordinary-congress-commences-in-vancouver-canada/)
  supplies an institutional snapshot only. The [UN report on Tuvalu](https://digitallibrary.un.org/record/15163/files/A_33_23_Rev.1%5EVol.IV%5E-EN.pdf#page=103)
  supports year-end labels for separation on 1 October 1975 and independence
  on 1 October 1978. Administrative changes carry no sporting weight.

Each new source stores a manually written factual summary and locator.
The dataset digest protects the normalized records. No archived source
document or permission to redistribute federation material is claimed.
Keep the [release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md) open.

## Verification and Run impact

At this four-territory checkpoint, before the [TLS evidence pass](FIFA_EARTH_CHRONOLOGY.md),
the full bundle has 361 sources, 366 datasets, 2,174 observations and 217
referenced models for 250 territories across 72 years. All 108,000 ratings
remain derived estimates with 87,311 low and 20,689 medium confidence.
27,710 ratings use only project priors and 75,707 use a later numeric endpoint.
The separate review of 21,270 ratings with overlapping periods remains open.
The Earth audit moves from 37 to 20 large jumps and 656 to 632 long flat
runs. All four territories still need review because every rating has low
confidence. The number of flagged territories stays at 182. Eight groups of
identical histories within FIFA Earth and 31 identical histories between the
two sports still require separate review.

```sh
export PYTHONPATH=src:.
out=$(mktemp -d)
python scripts/materialize_fifa_endpoints.py --output "$out/histories"
python scripts/build_earth_sport_package.py config/earth_research/fifa_earth.json --output "$out/fifa_earth"
for code in KIR MNP PRK TUV
do
  cmp "$out/histories/$code.json" "config/earth_research/countries/fifa_earth/$code.json"
  cmp "$out/histories/$code.json" "$out/fifa_earth/generation/country_histories/$code.json"
done
python scripts/audit_fifa_history.py
python -m pytest -q tests/application/test_fifa_history_chronology.py tests/application/test_earth_seed_progress.py tests/application/test_earth_country_history_integration.py
```

The regression test computes all annual values independently in integer
tenths, verifies dated evidence and checks the four histories after a scoped
Preview, import, Save and SQLite reopen. A fresh import may change the
inputs used for historical cohorts. Existing Runs keep their snapshots.
A different fingerprint may conflict on reimport of the same version.
No automatic migration, season acceptance or gameplay realism claim is made.
