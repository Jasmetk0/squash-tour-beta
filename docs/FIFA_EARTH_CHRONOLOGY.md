# FIFA Earth historical evidence audit

The [seven-territory review](FIFA_EARTH_JUMP_REVIEW.md) supersedes the
counts below and adds reporting bounds for AND, RUS, SGP and FSM.

## Timor-Leste reporting dates, 12 December 2026

This pass follows the four [numerical revisions](FIFA_EARTH_ENDPOINTS.md)
at `1a3351a3abe030d8beddd8e1a4a408188f1555df`. It changes only evidence
and rationales in the TLS history. The 432 values, confidence levels,
numerical anchors, methods, model ID, territory mapping and historical
labels are preserved. The six jumps in 2002 still need calibration review.

Previously, 144 ratings from 2002 through 2025 cited a September 2026
article 408 times. The chronology screen did not know its publication date.
A zero count for known later reports is conditional on the source register.

| Event | First annual citation | Evidence and scope |
| --- | ---: | --- |
| 2002 federation foundation | 2026 | [FIFA, 16 September 2026](https://inside.fifa.com/advancing-football/fifa-forward/news/timor-leste-football-investment-nilton-gusmao-dos-santos) gives this date retrospectively. Institutional tradition only. |
| 2003 international debut | 2020 | [FIFA, 2 September 2020](https://inside.fifa.com/news/football-flourishing-in-timor-leste) describes the March 2003 qualifier. The old article attribution was removed. Competition context only. |
| 2005 FIFA admission | 2005 | [OFC, 13 September 2005](https://www.oceaniafootball.com/archives-2445/) reports the decision of 12 September. The 2026 profile corroborates it in its own report year. Institutional tradition only. |

These dates reflect the reviewed reports. Earlier independent accounts may
exist. No scores, rankings, funding promises or inferred player development
are used. The project prior remains explicit even when an event is eligible.
150 citation lists change, with 424 references removed and 29 added.
The 2026 evidence also changes to restrict the events to their relevant
dimensions. Across all years 29 TLS ratings have context beyond the prior.

The combined package now has 363 sources, 368 datasets, 2,175 verified
records and 217 models. Of 108,000 estimates, 27,831 cite only project
priors. The 21,270 overlapping-period flags remain separate. Existing Runs
keep their snapshots. New imports can differ in fingerprint and evidence.
No automatic migration or distribution permission is implied. The
[release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md) remains open.

```sh
export PYTHONPATH=src:.
out=$(mktemp -d)
python scripts/materialize_fifa_timor_leste.py --output "$out/tls"
cmp "$out/tls/TLS.json" config/earth_research/countries/fifa_earth/TLS.json
python scripts/build_earth_sport_package.py config/earth_research/fifa_earth.json --output "$out/fifa_earth"
cmp "$out/tls/TLS.json" "$out/fifa_earth/generation/country_histories/TLS.json"
python scripts/audit_fifa_history.py
python -m pytest -q tests/application/test_fifa_history_chronology.py tests/application/test_earth_seed_progress.py tests/application/test_earth_country_history_integration.py
```

The regression test serializes one compact JSON array per line in ascending
year and game attribute order, with LF endings. It pins the territory frame,
integer tenths, endpoints, method, confidence and model ID from the parent.
It also checks the annual observation lists on a reopened SQLite Run.

## Earlier evidence pass

The totals and value-preservation checks below describe the evidence pass
through `ed26f3a9`. See [the four subsequent numerical revisions](FIFA_EARTH_ENDPOINTS.md)
for KIR, MNP, PRK and TUV and their reproduction steps.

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
| USA | 866 | 3 | 389 | 61 |
| South Africa | 553 | 3 | 252 | 36 |
| Faroe Islands | 373 | 3 | 221 | 79 |
| Total | 4,951 | 31 | 2,203 | 539 |

The first column counts later observations against the original dates.
Correcting the NASL cessation to 1985 excludes three more links from 1984.
The two batches remove 4,985 premature references. Changed lists include
65 USA ratings where only the event ID changed after its date was corrected.
The other 2,138 lists lost at least one premature reference.

The seven new records across two datasets are explicit project priors.
They add no measured facts. The evidence index excludes them from empirical
calibration. The seven-country checkpoint had 317 sources, 320 datasets and 2,088
records including 72 project assumptions. All 108,000 authored values
remained `derived_estimate` (85,115 low, 22,885 medium). The sporting cutoff is
2026-10-03. Subsequent research access dates do not extend that cutoff.

## Chronology and limitations

The reviewed candidates for each dimension are filtered by year. The second
batch retains the original full lists at the endpoint. The third batch stores
its lists, inclusive confidence intervals and dated rationale in the
[calibration definition](../config/earth_research/calibration/fifa_fro_usa_zaf_review_model_v1.json).
Source IDs are rebuilt from the eligible observations. A missing dimension
uses only a local undated project prior. Before the survey, a federation or
club history alone gives low confidence for participation and access. The
specific Faroese surface change supports the existing medium access estimate
from 1986 to 2006. The third batch downgrades 48 confidence labels. Preserve numeric anchors, including later endpoints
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

### USA, South Africa and the Faroe Islands

- [U.S. Soccer's timeline](https://www.ussoccer.com/history/timeline) and
  [its NASL retrospective](https://www.ussoccer.com/stories/2026/05/usmnt/26-moments-past-to-present-rise-fall-lasting-impact-of-nasl)
  distinguish 1968, the final playing season in 1984, cessation in 1985 and
  MLS in 1996. The 1984 numeric anchor remains 3.4 for competition. Only
  1985 and later may cite cessation. The shared input file binds 25 FIFA
  datasets. Only the U.S. timeline changes an event. The other 24 receive
  the new input digest and corresponding semantic hashes. The held-out
  seed stays separate.
- Keep the [2003 Carson site](https://www.ussoccer.com/history),
  [2007 academy launch](https://www.ussoccer.com/mnt-travel-roster/2017/10/five-things-to-know-about-the-us-soccer-development-academy),
  [2018 centre](https://www.ussoccer.com/stories/2018/05/ribbon-cutting-ceremony-marks-grand-opening-of-national-development-center)
  and [2024 groundbreaking](https://www.ussoccer.com/stories/2024/04/us-soccer-breaks-ground-on-the-arthur-m-blank-us-soccer-national-training-center)
  separate. The last event alone establishes no completion or outcome.
- The old South African FIFA PDF URL redirected to a document index on
  recheck. [South African History Online](https://sahistory.org.za/article/general-south-african-history-timeline-1960s)
  corroborates the 1961 suspension and records a temporary reinstatement in
  1963. The 1961 event cannot establish continuous exclusion. [CAF](https://www.cafonline.com/inside-caf/member-associations/south-africa/)
  distinguishes the 1991 association from its 1992 FIFA and CAF affiliations.
- [UEFA](https://www.uefa.com/nationalassociations/fro/) dates the first
  Faroese club to 1892, championship to 1942, independent association to 1979
  and artificial turf to 1986. No Danish totals enter the estimates.

### Eight European survey histories

The [Italy, Netherlands, Belgium and Portugal model](../config/earth_research/calibration/fifa_ita_nld_bel_prt_model_v1.json)
and [Austria, Denmark, Sweden and Switzerland model](../config/earth_research/calibration/fifa_aut_dnk_swe_che_model_v1.json)
share two survey dates and the same six evidence rules. The 1955–2005
ratings already disclosed that they were backcasts. Their annual observation
lists nonetheless contained 4,488 links to the later survey, making those
lists indistinguishable from evidence available for the simulated year.

The [FIFA Communications summary](https://rtmag.co.il/images/FIFA_BIG_COUNT.pdf)
is dated 31 May 2007 on page 1. FIFA's [announcement](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023?requester=MediaHub)
and [2024 annual report](https://inside.fifa.com/official-documents/annual-report/2024/around-fifa/professional-football)
place publication of the professional report in March 2024. The statistical
summary is a mirrored copy. This dates the summary only. The first publication
date and survey versus estimation status of each Big Count cell remain unknown.
The dates are annual lower bounds for using these reports in this review.

| Rating years | Annual sources for the eight countries | Changed ratings |
| --- | --- | ---: |
| 1955–2005 | Local project assumption. Retain the 2006 calibration inputs in the model. | 2,448 |
| 2006 | Local project assumption pending the dated summary. | 48 |
| 2007–2022 | Big Count 2006. | 0 |
| 2023 | Big Count only. Defer the professional component for three dimensions. | 24 |
| 2024–2026 | Keep professional counts for development, competition and elite support only. | 0 |

The table counts changes to observation lists. Rationale and territory notes
are regenerated throughout. All 40 country-specific survey inputs stay
traceable in the two models. The generator verifies each association and
metric against the normalized observations and the two identity resolution
sets. A direct identity match does not establish a directly measured count.
The 2023 national sums still disagree with the global headline. The review
does not validate the population denominators or tune the rating anchors.

The generator retains 1,904 annual links, moves the 4,488 later-observation
links out of annual evidence and excludes 136 references in the report
gaps (88 in 2006 and 48 in 2023). It reduces 48 confidence labels to low.
The 2,496 early ratings use eight new undated project assumptions. For
example, Italy's competition estimate remains 8.9 in 2023 with low confidence
and no professional counts. From 2024 those counts can support the estimate.

### Pacific associations

The [reviewed source records](../config/earth_research/observations/fifa_pacific_chronology_v1.json)
supply 11 dated context records and two undated priors for the first three histories. Each
source section has its own canonical input SHA-256. No original documents
are redistributed. Context and priors remain outside the empirical evidence
index. The [calibration model](../config/earth_research/calibration/fifa_asm_pyf_ncl_model_v1.json)
contains the original anchor vectors, source lists, confidence windows and
dated explanations. Annual links are retroactively reviewed context. Where a
publication floor can be established, the annual list must also respect it.

| Territory | Later events | Early survey links | Other early reports | Changed lists | Prior only | Medium to low |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| American Samoa | 174 | 3 | 6 | 260 | 174 | 10 |
| French Polynesia / Tahiti | 204 | 3 | 11 | 361 | 84 | 2 |
| New Caledonia | 0 | 3 | 0 | 6 | 0 | 53 |
| Total | 378 | 9 | 17 | 627 | 258 | 65 |

Of 627 changed lists, 399 lost at least one early link. Another 228 gained
context only. All 1,849 original links eligible at the reviewed dates remain.
The additional 17 links came from two retrospective articles whose publication
years were previously unchecked. The chronology audit now applies these
floors as well as the reported gazette date below. A later account of a
milestone can corroborate an earlier account without adding another score.

**American Samoa.** The [OFC profile](https://www.oceaniafootball.com/american-samoa/)
dates ASFA to 1984 and affiliation to 1998. The 1955–1983 estimates retain
only a local prior. This makes no claim that football was absent. The
[2005 lease](https://www.oceaniafootball.com/archives-13705/) establishes
committee activity by October. The [2007 account](https://www.oceaniafootball.com/archives-13441/)
dates installation to 2005 while a [2012 article](https://www.oceaniafootball.com/archives-6255/)
describes 2006–08. The exact mandate remains uncertain. The
[founding congress](https://www.oceaniafootball.com/archives-11301/) took
place in November 2007. References to its account enter only from 2007.

[Damage and a squad's return in 2009](https://www.oceaniafootball.com/archives-7443/),
[preparations in 2010](https://www.oceaniafootball.com/archives-15065/) and
[the league's return in 2011](https://www.oceaniafootball.com/archives-2453/)
are distinct. OFC reports that the 2010 season used another field. The model
lowers confidence in access, development and support during 2009–10 without
assuming a national stoppage or inventing a numerical damage penalty.

**Tahiti.** The [FTF history](https://www.ftf.pf/la-federation/presentation-generale-3/)
describes club organisation in 1923 and a common body in 1932.
[Article 1 of the statutes](https://www.ftf.pf/cms/wp-content/uploads/2025/11/17.11.25_Statuts-consolides-FTF-Congres-du-15-novembre-2025.pdf#page=7)
and the [federation account](https://www.ftf.pf/organisation-du-football/)
distinguish the league formed on 15 November 1969 from the FTF formed by
transformation on 26 May 1989. The league first enters the evidence in
1970, the reported publication year of its formation act. Its 1971 affiliation
informs local pathways only. No French ratings enter PYF. The
[OFC profile](https://www.oceaniafootball.com/tahiti/) dates international
membership to 1990. The profile's undated popularity claim is confined to 2026.

Use the [2023 pitch inauguration](https://inside.fifa.com/organisation/president/news/fifa-president-visits-tahiti-and-takes-part-in-spectacular-inauguration-of-festival-des-iles)
and [2025 FIFA programme milestone](https://inside.fifa.com/talent-development/news/tahiti-talent-academy-gianni-infantino-oceania-1st)
from their original announcements. The [local account](https://www.ftf.pf/lacademie-de-la-ftf-officiellement-reconnue-par-la-fifa/)
identifies recognition of a national academy. Neither its first training
session nor player outcomes can be inferred. Add the
[2026 retrospective](https://inside.fifa.com/advancing-football/fifa-forward/news/tahiti-football-development-thierry-ariiotima-infantino)
only in 2026.

**New Caledonia.** The [federation](https://www.oceaniafootball.com/new-caledonia/)
and [league](https://inside.fifa.com/tournaments/mens/clubworldcup/qatar2019/news/hienghene-wave-the-flag-for-new-caledonia-s-rich-football-history)
date to 1928, before [full membership in 2004](https://www.oceaniafootball.com/tavergeux-elected-president-in-new-cal/).
Federation age alone leaves popularity at low confidence until the survey
report. The [2023 headquarters opening](https://inside.fifa.com/fr/organisation/president/news/gianni-nfantino-inaugure-nouveau-siege-federation-caledonienne)
documents an administrative facility. The current Forward snapshot combines
ongoing and completed projects and remains restricted to 2026. Its live
dashboard was only partially accessible on recheck. Funding figures were
not refreshed.

In all three territories the 2006 participation and club survey enters from
2007. Professional player and club fields on pages 187, 190 and 195 of the
checked-in 2023 extract are all null. No zero, national transfer or result
substitutes for them. The 2005–07 governance trajectory, the 2006 access
jumps and all other original numeric choices remain estimates.

### Cook Islands, Fiji, Papua New Guinea and Solomon Islands

The [second calibration model](../config/earth_research/calibration/fifa_fji_png_slb_cok_model_v1.json)
uses the same generator. The table compares to `e348c028`. These first two Pacific
models introduced 26 context records and five undated assumptions across
14 source sections. The recorded annual estimates are retrospective.
An undated history may establish an event year without demonstrating that
the account was available at the time. Known publication years apply separately.

| Identity | Later events | Early survey links | Other early reports | Changed lists | Prior only | Medium to low |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cook Islands | 96 | 3 | 0 | 432 | 216 | 38 |
| Fiji | 19 | 9 | 354 | 382 | 0 | 56 |
| Papua New Guinea | 50 | 3 | 0 | 188 | 42 | 2 |
| Solomon Islands | 6 | 3 | 342 | 432 | 6 | 82 |
| Total | 171 | 18 | 696 | 1,434 | 264 | 178 |

848 annual lists lose 885 premature links. This includes 696 links to two
dated retrospectives whose publication years were not previously checked.
Separately, 129 links to one side of a disputed pair are withheld until
both claims are eligible. Another 122 Fiji links now use the confederation
history for its founding members. In total 2,474 original links remain.
Of the changed lists, 441 gain context only and 145 change only for reasons
other than premature links or additions alone. All confidence changes are
conservative project judgements. Organisation alone is weak evidence of
participation, national league depth or a disputed institutional history.

**Cook Islands.** [OFC](https://www.oceaniafootball.com/cook-islands/)
reports 1971 and [CIFA](https://www.cookislandsfootball.com/privacy-policy/about-cifa/)
reports 1991. Keep both institution claims together from 1991 and use a
local prior for all six dimensions before that. The 1971 numeric knot still
exists. It is not a verified founding date. The local list documents men's
competitions in 1992 without establishing a first season. Both accounts
give 1994 for FIFA membership. Pukapuka's 2003 admission and two pitches
in 2004 are separate context. The profiles disagree on network size.

**Solomon Islands.** [SIFF](https://www.siff.com.sb/about-siff) places
local organisation in Honiara in 1956. Its undated retrospective supplies
local context. [OFC's dated account](https://www.oceaniafootball.com/archives-15569/)
joins only in 2013. The [OFC profile](https://www.oceaniafootball.com/solomon-islands/)
gives 1978 for the national body and 1988 for FIFA membership. Its indexed
excerpt was available on recheck. SIFF gives 1979 and 1989. Show each pair
only from the later year. The 1999 office and first assistance allocation
and 2001 stadium upgrade are bounded local evidence.

The [FIFA Global Competitive Balance Report](https://profootball.fifa.com/pluginfile.php/1760/mod_resource/content/3/CompetitiveBalance_compressed.pdf#page=248)
lists 1971 and 1978 on pp. 248–249. It enters both histories only from
[2 March 2021](https://inside.fifa.com/en/organisation/news/new-fifa-report-maps-global-competitive-balance).
No vote across publications resolves the contradictions. Prior source records
remain attributable to the original publishers. The new narratives are
excluded from the empirical evidence index. The earlier index entries have
not been reclassified. This correction concerns annual evidence in the World.

**Fiji and Papua New Guinea.** OFC separates the national associations
([Fiji](https://www.oceaniafootball.com/fiji/), 1938 and
[PNG](https://www.oceaniafootball.com/papua-new-guinea/), 1962) from
FIFA affiliation in 1963 and [regional organisation](https://www.oceaniafootball.com/history/)
in 1966. The [referees retrospective](https://www.oceaniafootball.com/archives-12245/)
dates the Fiji body to 1954 but first enters in 2014. The live Forward page
could not be rechecked. Retain the existing infrastructure snapshot only in
2026 without inferring completion. The [2006 PNG league announcement](https://www.oceaniafootball.com/archives-4729/)
is independent of 2006 participation counts first used in 2007.

In the checked-in professional extract, pages 188, 192 and 194 carry two
nulls each. Fiji's page 189 records 307 players and 10 clubs. Use these
only from [March 2024](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023?requester=MediaHub)
for development, competition and support. The national sums still differ
from the report's global totals. No missing value is imputed.

### Samoa, Tonga and Vanuatu

The [third model](../config/earth_research/calibration/fifa_wsm_ton_vut_model_v1.json)
preserves a separate anchor calendar per dimension. Relative to `d4b75ca3`,
144 lists lose 156 premature references. These include three Big Count
measures for two dimensions in each country. The 2006 numerical anchors
stay fixed. The survey is first cited in 2007. On professional report
pages 193, 196 and 197 both national counts are null.

| Identity | Later events | Early survey links | Changed lists | Prior only | Medium to low |
| --- | ---: | ---: | ---: | ---: | ---: |
| Samoa | 78 | 6 | 183 | 78 | 22 |
| Tonga | 60 | 6 | 130 | 60 | 8 |
| Vanuatu | 0 | 6 | 78 | 0 | 17 |
| Total | 138 | 18 | 391 | 138 | 47 |

Another 196 lists gain context only. For 51 lists the changes include
restricting an undated site-use statement or replacing a youth competition
reference. Of 2,804 old links, 2,597 remain. The Pacific seed now has 27
sections with 39 context records and seven undated assumptions in total.
Context records stay outside empirical calibration. Dated historical
accounts with no publication year are retrospective. Their use does not
demonstrate what a contemporary observer knew.

**Samoa.** Both [FFS](https://www.footballsamoa.ws/about-ffs/) and
[OFC](https://www.oceaniafootball.com/samoa/) date federation formation to
1968. No earlier rating uses that event. Keep Western Samoa through 1996
and Samoa from 1997. The [2005 academy report](https://www.oceaniafootball.com/archives-13351/)
documents premises. Its anniversary wording cannot establish a different
foundation year. The [October 2008 suspension](https://www.oceaniafootball.com/archives-6581/)
affected FIFA participation and assistance. The [award of 5 May 2009, p. 3](https://jurisprudence.tas-cas.org/Shared%20Documents/1695.pdf#page=3)
records reinstatement on 20 December 2008. This account enters in 2009.

The FFS venue chronology dates local competition resumption to September
2009, consistent with the [season announcement](https://www.oceaniafootball.com/archives-16609/).
Its detailed account is more specific than the broad inactivity summary.
The committee decision and implementation dates also differ across sources.
Keep 2010 reform context separate from the [March 2011 elective congress](https://www.oceaniafootball.com/archives-8831/).
The numeric downturn cannot establish an all-year shutdown. [Savai’i](https://www.oceaniafootball.com/archives-2465/)
adds facility context in 2013. National team qualification alone leaves
domestic competition depth at low confidence.

**Tonga.** The [OFC profile](https://www.oceaniafootball.com/tonga-2/)
dates the association to 1965. Its aggregate of five Goal projects enters
only in 2015, the end of the reported 2002–2015 period. The [2004 notice](https://www.oceaniafootball.com/archives-10755/)
announced the Atele opening. [OFC's later account](https://www.oceaniafootball.com/cms/wp-content/uploads/2017/02/OFC-Activity-Report-2004-2006.pdf#page=14)
corroborates it. The [2009 Just Play pilot](https://www.oceaniafootball.com/archives-10173/)
does not establish the planned programme's reach. [Cyclone damage](https://www.oceaniafootball.com/futsal-court-bears-brunt-of-storm/)
in 2018 leaves local access and support uncertain. The 2018–19 confidence
window is a project judgement. No repair date or nationwide stoppage is assumed.
[FIFA's 2020 report](https://inside.fifa.com/advancing-football/fifa-forward/news/a-new-home-for-football-in-tonga)
dates the Vava’u opening and distinguishes island popularity from national
interest. OFC's undated description of both sites in use is retained only
in the 2026 snapshot. This removes 18 references from 2020–25 without
assigning a publication date.

**Vanuatu.** Preserve New Hebrides through 1979 and the [1934 lineage](https://www.oceaniafootball.com/vanuatu/)
as territorial history. The [2005 premises](https://www.oceaniafootball.com/archives-17687/)
had unfinished accommodation. The [OFC activity report](https://www.oceaniafootball.com/cms/wp-content/uploads/2017/02/OFC-Activity-Report-2008.pdf#page=14)
distinguishes selection in 2008 from [documented residential training in 2009](https://www.oceaniafootball.com/archives-5749/).
The later OFC profile calls the 2016 event U-19. Both the
[semifinal](https://www.oceaniafootball.com/vanuatu-seal-u-20-world-cup-spot-with-late-drama/)
and [final](https://www.oceaniafootball.com/new-zealand-seal-sixth-title/)
accounts identify an OFC U-20 Championship qualifying for the following
year's FIFA U-20 World Cup. Retain the original profile observation for
traceability. Remove all 33 annual uses of that label. Use the dated
account for youth development and support only. No senior strength is
inferred from a youth result or a single club finalist.

The [2022 club announcement](https://ccmariners.com.au/news/mariners-sign-experienced-vanuatu-international-brian-kaltak/)
establishes one signing without proving national precedence. The
[2023 FIFA account](https://inside.fifa.com/organisation/president/news/fifa-president-visits-fifa-forward-development-projects-in-vanuatu)
documents Freshwater investment in millions of USD and an academy pathway.
The [2024 account](https://inside.fifa.com/advancing-football/fifa-forward/news/milestone-tournament-delivered-in-vanuatu-with-the-help-of-fifa-forward)
documents tournament use. The repeated USD 4.15 million concerns one project.

### Ecuador

The [25-country audit](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48979266879/job/150647942180)
flagged the 1967 board in 72 earlier ratings. It also flagged nine early survey
links. It had no publication bound for the statutes. This missed 732 more links
to the same retrospective document, affecting 327 additional ratings after
deduplication. Recheck the old file at `3edcae7c` by counting each occurrence
of a structural observation in 1955–2021. There are two per rating, 804 in all.
Of these, 72 already failed the event-year check.

The [ministry copy of agreement 0255](https://www.deporte.gob.ec/wp-content/uploads/downloads/2022/09/acuerdo_ministerial__0255_reforma_de_estatuto_fef__final-signed-signed_2.pdf#page=11)
separates the 1925 multisport structure, the first football board on 30 June
1967 and the gazette entry of 24 January 1968. The agreement itself is dated
23 September 2022. Use 2022 as the earliest year for this particular account.
Earlier sources may exist. [CONMEBOL statutes, p. 8](https://www.conmebol.com/wp-content/uploads/documents/Estatutos-Conmebol-2020-esp.pdf#page=8)
give 1927 for confederation membership, a different event. That account
was checked for context and is absent from the model's annual inputs.

The [Big Count summary](https://rtmag.co.il/images/FIFA_BIG_COUNT.pdf) is
dated 31 May 2007. Five references leave the 2006 annual lists. The
[professional report announcement](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023)
is dated 1 March 2024. Four references leave the 2023 annual lists.
The checked-in professional extract identifies page 176 and flags a
discrepancy between national sums and the global total. The original page
could not be rechecked in this review. All five survey cells stay unchanged.
Association identity and non-null counts do not establish direct measurement
of any game rating.

The [Ecuador model](../config/earth_research/calibration/fifa_ecu_model_v1.json)
retains 172 of 985 previous annual links. In 404 of 432 lists, 813 links
drop out. The 357 lists left empty use a single explicit project prior.
The prior stays outside empirical calibration. Confidence drops from medium
to low in 131 cases. Registration alone cannot establish coaching quality,
and governance alone cannot establish sporting tradition or elite support.
These are review judgements. The original 1967 tradition estimate remains
7.6 with its single numerical anchor and low confidence. A new Run sees
the prior at that date and first sees the statutes in 2022.

### Argentina, Australia, Mexico and New Zealand

The [previous audit](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48981257039/job/150654485121)
isolated all 77 remaining later point-event citations in Australia and
New Zealand. They affected 63 ratings. Argentina and Mexico share the
[same anchor model](../config/earth_research/calibration/fifa_arg_mex_aus_nzl_model_v1.json).
All four also cited the surveys in their observation years.

| History | Later events | Early survey links | Lists changed | Prior only | Medium to low |
| --- | ---: | ---: | ---: | ---: | ---: |
| Argentina | 0 | 9 | 5 | 0 | 4 |
| Australia | 55 | 9 | 46 | 25 | 5 |
| Mexico | 0 | 9 | 5 | 0 | 3 |
| New Zealand | 22 | 9 | 27 | 0 | 14 |
| Total | 77 | 36 | 83 | 25 | 26 |

**Australia.** [Football Australia](https://footballaustralia.com.au/history)
distinguishes ASFA membership in June 1956 from formation of the successor
ASF in 1961 and its admission in 1963. Of the 55 early links, 36 predated
ASF formation, eight predated admission and eleven predated OFC founding
in 1966. [Roy Hay's account](https://www.sesasport.com/australia-and-fifa/)
distinguishes provisional admission in 1954 from full admission in 1956,
citing Executive Committee minutes and the Lisbon Congress. The original
minutes were not independently inspected. Keep 1955 as a low-confidence
prior. Nine later entries use ASFA as retrospective context only. For
support, the 1960 disruption replaces it. For tradition, the 1961 successor
replaces it. These citation windows do not assign legal expiry dates.

The national history mentions a ban starting in 1959. Hay describes
a formal suspension decision in April 1960 and a later notice giving a
different start. Use 1960 for the reported disbandment only. The precise
start of the suspension remains open. The [league chronology](https://footballaustralia.com.au/history/aleague-men)
separates the end of the NSL and announcement of eight teams in 2004
from first play on 26 August 2005. [AFC](https://www.the-afc.com/en/national/afc_asian_cup/news/australia_at_the_afc_asian_cup_a_look_back_1.html)
distinguishes acceptance in 2005 from entry in 2006. The [31 December 2020
announcement](https://footballaustralia.com.au/news/australian-professional-leagues-be-unbundled-football-australia)
documents the change in league management. It does not measure funding.

**New Zealand.** [OFC](https://www.oceaniafootball.com/new-zealand/)
distinguishes the national body in 1891 and FIFA affiliation in 1948 from
OFC formation in 1966. Remove the 1966 event from competition and tradition for
1955–1965. The [2 November 2011 report](https://www.oceaniafootball.com/archives-12647/)
describes foundation awards and approximately 85,000 organised players
under 19. Keep the age restriction, approximation and one-time observation.
Never add that number to the mixed-age survey or infer subsequent outcomes.

**Argentina and Mexico.** [AFA](https://www.afa.com.ar/i/pages/historia)
separates the 1891 Buenos Aires championship, the 1893 association lineage,
1912 affiliation and professional play in 1931. [FMF](https://fmf.mx/historia)
distinguishes its predecessor, the 1927 foundation, the first eight-team
1927–28 season and regulation in 1929. Hosting in 1970 and 1986 gives
historical context only. Undated federation histories are retrospective
and cannot prove when an account was first available.

**Shared boundaries.** The [2007 summary](https://rtmag.co.il/images/FIFA_BIG_COUNT.pdf)
and [March 2024 announcement](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023)
supply conservative report years. Per country, three links first enter in
2007 and six in 2024. The checked-in professional extract uses pages
171, 19, 152 and 191 respectively. No original cell or discrepancy flag
changed. The original PDF could not be rechecked. The 2006 and 2023
numerical knots stay in place. Confidence never increases. Lower the 2006
popularity and access labels, tradition before the cited OFC founding,
and medium labels first supported solely by the withheld professional
counts. Other pre-existing confidence windows remain upper bounds.

The 1,728 lists retain all 4,114 eligible old references in order. In the
old rationales 635 entries mentioned a later four-digit year. Text can
describe a later calibration choice without being a false citation. The
new annual notes avoid such references and retain the retrospective
explanation separately in the model. The Run test checks the four
histories after Save and reopening, including both sides of each transition.

### Eleven African and Asian survey histories

The [previous audit](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48983312425)
showed Algeria with 30 premature survey links. Eleven histories had at least
18 each. Rechecking the underlying reports exposed two other publication
bounds that the old audit did not know. Relative to `c80b8cfd`, 1,296
distinct ratings cited at least one of these four reports too early.
The counts below refer to links for the first two columns and ratings
for the last three. A rating can cite several reports.

| Earth | Early survey links | Other early report links | Lists changed | Prior only | Medium to low |
|---|---:|---:|---:|---:|---:|
| AGO | 18 | 0 | 254 | 144 | 15 |
| BGD | 18 | 0 | 432 | 365 | 60 |
| CIV | 24 | 0 | 156 | 30 | 9 |
| CMR | 18 | 0 | 134 | 24 | 15 |
| DZA | 30 | 0 | 168 | 42 | 6 |
| ETH | 18 | 0 | 110 | 0 | 15 |
| IRN | 18 | 792 | 432 | 354 | 60 |
| IRQ | 24 | 396 | 432 | 354 | 63 |
| JOR | 24 | 396 | 432 | 354 | 63 |
| LBY | 18 | 0 | 168 | 42 | 66 |
| TUN | 24 | 0 | 138 | 12 | 63 |
| Total | 234 | 1,584 | 2,856 | 1,721 | 435 |

- The [Big Count](https://rtmag.co.il/images/FIFA_BIG_COUNT.pdf) dated 31 May 2007
  removes 138 early links. The [professional report announcement](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023)
  dated 1 March 2024 removes 96. Check survey fields against the existing
  CSV and JSON extracts. Cell-level Big Count directness remains unknown.
  The latter extract has only clubs for IRQ (page 32), JOR (34), CIV (83)
  and TUN (120). LBY (98) has neither count. These omissions stay missing.
  Other pages are BGD 21, IRN 31, DZA 70, AGO 71, CMR 77 and ETH 89.
- FIFA [announced the balance report](https://inside.fifa.com/en/organisation/news/new-fifa-report-maps-global-competitive-balance)
  on 2 March 2021. Its [AFC table](https://profootball.fifa.com/pluginfile.php/1760/mod_resource/content/3/CompetitiveBalance_compressed.pdf)
  lists Iraq 1948, Jordan 1949 and Iran 1920 in the member association
  founding row. The [Iranian bid book](https://assets.the-afc.com/downloads/asian-cup/AC-2027-BID-BOOK-IR-IRAN.pdf)
  describes establishment in 1946 and FIFA membership in 1948. The
  [AFC release](https://www.the-afc.com/en/national/afc_asian_cup/news/afc_publishes_bid_books_for_afc_asian_cup_2027%E2%84%A2.html)
  supports annual use from 2021. The year 2027 describes the competition.
  Both founding accounts stay paired as context from 2021. The definitions
  may differ. Neither enters the empirical evidence index.
- CAF profiles document association creation in
  [Angola](https://www.cafonline.com/inside-caf/member-associations/angola/) (1979),
  [Cameroon](https://www.cafonline.com/en/inside-caf/member-associations/cameroon/) (1959),
  [Côte d’Ivoire](https://www.cafonline.com/en/inside-caf/member-associations/cote-divoire/) (1960),
  [Algeria](https://www.cafonline.com/en/inside-caf/member-associations/algeria/) (1962),
  [Ethiopia](https://www.cafonline.com/inside-caf/member-associations/ethiopia/) (1943),
  [Libya](https://www.cafonline.com/en/inside-caf/member-associations/libya/) (1962) and
  [Tunisia](https://www.cafonline.com/en/inside-caf/member-associations/tunisia/) (1957).
  These event dates provide retrospective context with unknown first publication.
  For Algeria, the 1961 history carries only the territorial assumption,
  creation enters in 1962, FIFA in 1963 and CAF in 1964. The loader maps
  the stored Angola key ANG to AGO. The [Bangladesh profile](https://inside.fifa.com/associations/BAN/organisation)
  uses BAN for Earth BGD. It applies only to the 2026 snapshot.
- Annual evidence now uses total participation for popularity, registration
  and clubs for access and development, professional counts for competition
  and elite support, and no census for tradition. These are proxies only.
  Retain the old lower bound for medium confidence and require an eligible
  count. Clubs alone leave elite support at low confidence. Keep the old
  modelled territorial intervals for provenance in the research datasets.
  Where no eligible context remains, use a separate undated local assumption.
  None of these assumptions measures activity or proves it was absent.

### Ten European association histories

The [previous audit](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48986402623)
found 17 premature references in each of EST, FIN, HRV, LTU, LVA, NOR,
POL, ROU, SVN and UKR. Their three calibration models have institutional
inputs as well as surveys. Each original list now retains the same eligible
survey fields, in order. Compare all 30 Big Count and 20 professional
records with the existing extracts. The [2007 Big Count report](https://rtmag.co.il/images/FIFA_BIG_COUNT.pdf)
and [2024 professional publication](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023)
supply year-level lower bounds. The former cells have unknown directness.

| Corrected year | Affected dimensions | Ratings | Early links removed |
|---|---|---:|---:|
| 2006 | All six | 60 | 110 |
| 2023 | Development, competition and elite support | 30 | 60 |

The same confidence rule as in the earlier European survey histories
reduces 569 labels. Of these, 520 concern tradition through 2006. A dated
institution or league supplies chronology but cannot measure tradition.
The other changes are 29 survey-dependent labels in 2006 and 20 in 2023.
The Ukrainian access estimate remains low throughout. The stored 2006
extract pairs 692,317 registered players with just 70 clubs and gives no
basis for reconciling the two scopes.

For the six successor territories, preserve the existing transition knots
and distinguish them from international admission. Reviewed UEFA profiles
provide retrospective event dates with unknown first publication.

- [Estonia](https://www.uefa.com/nationalassociations/EST/) re-formed its
  association in 1988, resumed FIFA activity in 1991 and joined UEFA in
  1992. [Lithuania](https://www.uefa.com/nationalassociations/LTU/) has a
  separate 1990 transition, 1991 FIFA readmission and 1992 UEFA entry.
- [Latvia](https://www.uefa.com/nationalassociations/lva/) separates
  1991 independence and 1992 competition reorganisation. The profile also
  mentions an interrupted 1941 competition. Its 1945 entry is restricted
  to post-war play, consistent with the [Latvian federation](https://lff.lv/lff/vesture/).
- [Croatia](https://www.uefa.com/nationalassociations/cro/) and
  [Slovenia](https://www.uefa.com/nationalassociations/SVN/) each have a
  1991 transition, 1992 FIFA membership or renewal and 1993 UEFA admission.
  No Yugoslavia-wide data are allocated to their territories.
- [UEFA's Ukraine profile](https://www.uefa.com/nationalassociations/UKR/)
  places the preceding Soviet system in the 1991 transition narrative.
  Its former 1955 locator was the start of the game horizon. The correction
  limits that reference to 1991 and uses an undated local assumption for
  all 216 ratings in 1955–1990. The [UAF retrospective](https://uaf.ua/en/article/55202)
  distinguishes the 24 August 1991 state declaration from the 13 December
  football separation. It is a 2025 editorial cross-check only. No club
  withdrawal day is inferred. The first independent league and cup enter
  in 1992. No USSR-wide counts or outcomes enter any successor history.
- Two contemporary UAF reports document the [early end of 2021/22](https://uaf.ua/article/44960)
  on 2 May 2022 and the [opening of 2022/23](https://uaf.ua/en/article/46042)
  on 23 August. Both records appear only in 2022 competition context.
  They do not quantify changes to later ratings or imply a missing season.
  The two reports and the 1991 transition record remain outside the
  empirical evidence index.

[Finland](https://www.uefa.com/nationalassociations/FIN/) describes a
regional development programme without establishing a start year. Its
2026 research snapshot stays in that year. [Norway](https://www.uefa.com/nationalassociations/nor/)
distinguishes formation and international debut. [Poland](https://www.uefa.com/nationalassociations/pol/)
dates the co-hosting context to 2012. [Romania](https://www.uefa.com/nationalassociations/rou/)
distinguishes the 1930 federation and the 1957 FRF. These are institutional
and competition facts. All six game attributes remain authored estimates.

In this batch 507 lists change. There are 596 removals, including 426
uses of the Ukrainian transition outside 1991, and 218 additions. The
90 survey-affected ratings overlap with the Ukraine changes.

### Remaining survey citations in 132 histories

At [d5388bc6](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48988825105)
the report-year check still flagged 847 ratings. All their original survey
fields appear in exactly the same order the following year. This makes it
possible to remove premature references without extending or replacing the
underlying surveys. The date comes from the specific report being cited.

| Report | First eligible year | Countries | Ratings | Removed links | Distinct survey records |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Big Count 2006, dated 31 May 2007](https://rtmag.co.il/images/FIFA_BIG_COUNT.pdf) | 2007 | 132 | 660 | 737 | 214 |
| [Professional Football Report 2023, published 1 March 2024](https://inside.fifa.com/legal/news/fifa-publishes-professional-football-report-2023) | 2024 | 65 | 187 | 310 | 114 |

In 843 ratings the remaining evidence supplies context. In 366 of these
only a prior project baseline remains. In four ratings the original list
would become empty. Use the existing Czech 1901 and Slovak 1938 association
references already present in 2005 for 2006 popularity and access. Neither
establishes participation numbers. All 847 estimates have low confidence,
including 150 already low. The Czech and Slovak histories remain inline.
The five research keys CHA, EQG, GAM, LES and SEY still map to TCD, GNQ,
GMB, LSO and SYC respectively.

The 127 affected models identify the first eligible years for the survey
families they use. The bounds apply only to these survey reports. Serbia's
2006 transition, Malaysia's 2023 statutes and their dated structural facts
remain in place. Null fields stay missing. The six cases AFG, BEN, GAB,
GIN, MLI and MUS also cite professional data for popularity, access and
tradition from 2024. The relevance of those fields still needs review.
This migration does not establish historical validity for those proxies.

### Combined result

The 183 histories retain all 79,056 numeric values and their interpolation
endpoints. Across the package there are 351 sources, 356 datasets and
2,159 records including 100 project assumptions. All 108,000 ratings remain
estimates (87,311 low and 20,689 medium). Of these, 27,320 have only project
assumptions in their annual lists. This includes retrospective models with
later calibration inputs.

The loader resolves six inline histories and 244 country files, 35 inline
sources and 316 source files, 40 inline manifests and 316 manifest files.
The 217 referenced models cover 250 identities. Two source records have
an access date of 3 October 2026, 311 fall on 4–7 October and 38 on
12 December. These dates record retrieval. The simulation cutoff remains
3 October. Publication bounds are checked separately where documented.
Across the 183 histories, 11,872 lists changed, 2,265 confidence
labels fell from medium to low and none rose.

The original screen flags 21,270 ratings exclusively for overlapping
periods. No later point event, period starting in the future or premature
report remains under the documented bounds. Of those overlaps, 18,762 are
explicit project baselines, 2,394 derived territorial contexts and 114 other
cases. First publication remains unknown for many retrospective narratives.

The realism audit still flags 182 countries. The package still has 37 large jumps, 656
long flat series, eight groups of identical paths within FIFA Earth and 31
histories that match the comparison world. Correcting evidence dates leaves
74,039 ratings with a later numerical endpoint. This is retrospective calibration.

### Reading the timing audit

The calibration export's `history_audit.chronology.review_detail` partitions
the raw flags without changing the source filter used to build histories.

- `later_date_or_report_ratings` counts each rating once if a point observation,
  the start of a period or a checked report year comes later. The export lists
  individual observation-year links by country and report gaps by source.
- `overlapping_period_only_ratings` counts the rest. The only timing flags
  here come from periods containing the rating year. For example, Aruba's
  explicit 1955–2005 baseline triggers the old end-year check in 1955–2004.
  A period endpoint alone establishes no new information in 2005.
- `local_baseline_only_ratings` is a strict subset. Every cited record must be
  a local, non-numeric, explicitly marked project baseline with a modelled
  collection method and low rating confidence. South Sudan's derived
  pre-association context has its own category. Unflagged or ambiguous
  intervals stay visible under `other_overlapping_period`.
- Reasons partition flagged links. A rating may appear under several reasons.
  No dates, historical estimates or confidence labels change as a result of
  this diagnostic. Undocumented publication dates remain open.

## Reproduction

Run from the repository root with the locked test dependencies, outside the
PR selector. The cross-world audit reads the comparison world without edits.

```sh
export PYTHONPATH=src:.
out=$(mktemp -d)
python -m scripts.materialize_fifa_batch3_histories --output "$out/histories"
python -m scripts.materialize_fifa_europe_surveys --output "$out/europe"
for code in ITA NLD BEL PRT AUT DNK SWE CHE EST FIN HRV LTU LVA NOR POL ROU SVN UKR
do
  cmp "$out/europe/$code.json" "config/earth_research/countries/fifa_earth/$code.json" || exit 1
done
python -m scripts.materialize_fifa_pacific_histories --output "$out/pacific"
python - "$out/pacific" <<'PY'
from pathlib import Path
import sys
out = Path(sys.argv[1])
for path in out.rglob("*.json"):
    reference = Path("config/earth_research") / path.relative_to(out)
    if path.read_bytes() != reference.read_bytes():
        raise SystemExit(f"Pacific reconstruction differs at {reference}")
PY
python -m scripts.materialize_fifa_ecuador --output "$out/ecuador"
cmp "$out/ecuador/ECU.json" config/earth_research/countries/fifa_earth/ECU.json || exit 1
python -m scripts.materialize_fifa_arg_mex_aus_nzl --output "$out/four"
for code in ARG AUS MEX NZL
do
  cmp "$out/four/$code.json" "config/earth_research/countries/fifa_earth/$code.json" || exit 1
done
python -m scripts.materialize_fifa_africa_asia_surveys --output "$out/surveys"
for code in ANG BGD CIV CMR DZA ETH IRN IRQ JOR LBY TUN
do
  cmp "$out/surveys/$code.json" "config/earth_research/countries/fifa_earth/$code.json" || exit 1
done
python scripts/audit_fifa_history.py > "$out/fifa.json"
python scripts/audit_earth_realism.py --output "$out/realism.json" >/dev/null
python scripts/build_earth_sport_package.py config/earth_research/fifa_earth.json --output "$out/fifa_earth"
for code in ASM NCL PYF COK FJI PNG SLB TON VUT WSM ECU ARG AUS MEX NZL AGO BGD CIV CMR DZA ETH IRN IRQ JOR LBY TUN EST FIN HRV LTU LVA NOR POL ROU SVN UKR
do
  rel="generation/country_histories/$code.json"
  cmp "$out/fifa_earth/$rel" "config/world_packages/fifa_earth/$rel" || exit 1
done
python -m pytest -q tests/application/test_fifa_history_chronology.py tests/application/test_earth_seed_progress.py tests/application/test_earth_country_history_integration.py tests/application/test_fifa_calibration_review_export.py tests/application/test_fifa_structural_features.py tests/application/test_fifa_structural_event_normalization.py tests/application/test_fifa_country_evidence_index.py
```

Use the builder output for distributed country histories. The research
generator writes non-ASCII characters directly in UTF-8. The package country
store escapes them in JSON. Copying a research file directly into the package
therefore changes the expected bytes for Samoa and Tonga, even when both
files decode to the same history.

The structural tests regenerate each dataset and manifest from the FIFA
seed via `scripts.normalize_fifa_structural_events`. The package test checks
the installed seed against its source and compares the rebuilt files byte
for byte using the existing compact serialization for structural data and
the original calibration filenames. The Run test selects the 183 affected
countries from the real document, saves to SQLite and reopens it. The first
3,024 entries are compared with the original prototype. Only the explanatory
text on the 1984 prototype anchor changed.

For the next 3,456 European entries the test pins a SHA-256 from the eight histories
at `945b1ae56c1aeef3b45894f0f42353cfa78b57e2`. To reproduce the pin,
iterate in ascending country, year and attribute order. For each old rating
retain the original observation IDs in order, filtering Big Count until
2007 and the professional report until 2024. Hash the concatenated compact
JSON arrays `[code, year, name, value_in_tenths, anchor_years, retained_ids]`
with a single LF after each. The new local assumption IDs are checked
separately. This verifies year-by-year date filtering and preserves numeric
inputs independently of regeneration.

For the 1,296 Pacific entries the independent numeric pin uses the first
five fields of the same array from `46190cd810871a96f2192d10c5d1ec36e061227c`.
Unlike the European models, an exact anchor year has one endpoint. The
first Pacific model reproduces all 56 half-tenths with half-up rounding.
Use the same five-field procedure for COK, FJI, PNG and SLB on
`e348c028345ed430dd3946564f0ba2660ce11ae2`. This checks 1,728 more entries,
including 86 half-tenths. Use the same procedure for TON, VUT and WSM at
`d4b75ca3a91a3181949ea939b3eb795df6ee34c5`. For these 1,296 entries, each
dimension has its own knots. Binary64 linear interpolation, multiplying the
delta by the elapsed fraction before adding the start, then rounding to the
nearest tenth reproduces all 92 mathematical half-tenths. Decimal half-up
would instead change VUT elite support in 1989 from 5.1 to 5.2 and WSM
popularity in 2001 from 5.9 to 6.0. The independent digest covers both
values and the endpoint arrays. All 91 regenerated Pacific research files
are checked against the repository. The integration test verifies package
copies against the production builder.

For Ecuador, use the same five-field digest for all 432 entries at
`3edcae7c14e9ca832ba1c40901225f34e0365b14`. The shared FIFA interpolator
reproduces the original binary64 values. Decimal half-up would raise
development in 1957 and access in 1961 by 0.1. The test verifies the
digest on both the generated history and the reopened SQLite selection.

For ARG, AUS, MEX and NZL use the six-field procedure at
`44d9c468e4b9db24d335e1625499798be3e9592e`. In addition to both survey
bounds, exclude events after the rating year using the four-digit suffix
of each original structural observation. In the rebuilt history omit the
two new Australian IDs from the digest. Their exact windows are tested
separately. Decimal half-up reproduces all 76 half-tenths. The digest
covers the values, anchor lists and ordered eligible references.

For the eleven African and Asian histories, hash the pre-change package
at `c80b8cfd35237eb18047af45ab5b8e1b16ca9bf4`. Iterate sorted Earth codes,
ascending years and `GAME_ATTRIBUTE_NAMES` in order. Append one compact
JSON array per line with code, integer year, attribute name, integer
tenths and anchor years. The test checks the SHA-256 after rebuilding and
after reopening the Run. Binary64 interpolation preserves 12 values that
would differ under decimal half-up.

For the ten European association histories use the package at
`7e3dd375ef79fd28a1689de4aa47d083cb9e64a4`. Append the original ordered
observation IDs as a sixth field to the five-field procedure above.
Exclude Big Count before 2007, professional counts before 2024 and the
Ukrainian preceding-system ID outside 1991. Exclude the three new IDs
when checking the rebuilt digest. The test checks their exact windows
separately. Decimal half-up reproduces all 54 halfway cases. Run the
European command once to generate the original eight and the new ten.

To reproduce the last migration independently, export the pinned input
directory into an empty working area. The migration writes 130 country
files, the inline catalogue and 127 model files. It does not update the
checkout. With the same `out` and `PYTHONPATH` as above, run

```sh
mkdir "$out/pre"
git archive d5388bc6b1d392aca66e277de067d6ea8816216a config/earth_research | tar -x -C "$out/pre"
python -m scripts.migrate_fifa_survey_dates \
  --research "$out/pre/config/earth_research" --output "$out/changed"
python - "$out/changed" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1])
for path in root.rglob("*.json"):
    reference = Path("config/earth_research") / path.relative_to(root)
    if path.read_bytes() != reference.read_bytes():
        raise SystemExit(f"Migration differs at {reference}")
PY
```

The independent digest in `test_fifa_history_chronology.py` starts with
the same input commit. In sorted country and year order, walk
`GAME_ATTRIBUTE_NAMES`. Filter each report in its survey year, retain
all other IDs in order, apply only the four 2005 fallbacks described above
and set low confidence on changed ratings. Hash one compact UTF-8 JSON row
per line containing code, year, historical entity, attribute name, integer
tenths, anchor years, method, model ID, confidence, source IDs and observation
IDs. Hash the concatenated hex digests of the 132 countries. The same check
runs on research and on the reopened Run. Compare builder output as parsed
JSON for these legacy files because integral floats and Unicode escapes may
differ in storage. The existing byte checks on earlier batches still apply.

A changed fingerprint can conflict with an older import of the same built-in
version. No historical replacement or automatic migration is requested.

Existing football source rights and branding remain open under the
[release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md). No new third-party
extract, branding, dependency or external distribution is included.
