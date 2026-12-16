# ATP · pinned research and edition crosswalk · 16 December 2026

Companion to [ATP_GEN2_RULE_MODEL_AND_INTEGRATION.md](ATP_GEN2_RULE_MODEL_AND_INTEGRATION.md) and [Phase 9 acceptance](PHASE9_GEN2_PACKAGE_ACCEPTANCE.md). **Internal read-only coordination evidence, not a package, source clearance, sporting conversion, release authorization or executable schedule.** No new external collection.

## Reproducible inputs and interpretation

- Installed source: [buuk fa4cd02dc](https://github.com/Jasmetk0/squash-tour-beta/tree/fa4cd02dc5227768f75b3d12d3501a40ded30a68/config/reference_packages/atp_tour_1990_2026): calendar.json (2,444 entities = 2,407 occurrences + 37 coverage), seasons_1990_2026.json (37 season rows), squash_sporting_profiles_v1.json (23 profiles). Only occurrence entities in the decision range.
- [#1919 c1e8a67fd](https://github.com/Jasmetk0/squash-tour-beta/tree/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons), plus exact season PRs below. Read changed path inventories; join on `(source season, stable series_id)` using `seasons/<year>/profiles/<id>.md`, not event names or old PR descriptions. The canonical register's large Markdown and baseline/state.json are archival; do not use their old counts as live progress. For 2024/25, **read all 127 profile files' first-line coverage metadata**, not just filenames. All 127 have at least one qualified gate (✓*); only two have an explicitly missing gate. Other seasons: existence only, not a review of all nine gates.
- [#1898 50824dd4c](https://github.com/Jasmetk0/squash-tour-beta/tree/50824dd4c47e713f24a54da14f86d91c190bfd2b/config/reference_packages/atp_tour_1990_2026/phase_calendar_evidence): phase evidence files 2024.json/2025.json. Exact occurrence, series, category and Main-date joins for all 119 ATP references succeeded. `main_year_weeks` is source proposal, NOT authoritative installed Run slots; actual observations aren't planned nominal phase dates. No sporting schedule installed.
- [#1903 4174cc999](https://github.com/Jasmetk0/squash-tour-beta/tree/4174cc9993f155c5f30178fb9b1e6f4de219004c/config/reference_packages/grand_slams_1990_2026): calendar_evidence_v1.json (148 1990–2026 inventory slots, 8 detailed modern editions), draw_evidence_v1.json (8 geometries), modern_rules_evidence_v1.json (source-only). The separate register #1919 holds later evidence, so status differences need reconciliation, not overwrite.
- Preserve the rights constraints in [TENNIS_DATA_RIGHTS_RELEASE_GATE](../../TENNIS_DATA_RIGHTS_RELEASE_GATE.md). No names from historical draws, no historical results, no replicated PDFs or assets here.

## A. 27-season handoff

ATP dated rows exclude known-not-held; GS nominal includes cancelled and unreviewed. Expected profile candidates = ATP dated + GS nominal − cancelled; in 2026 all 56 ATP and 4 GS remain conditional until reconciled. Research count = distinct matched keys across pinned register and specialist branch. These are source *files*, not production profiles, not approval, not evidence that all content is correct. All expected/actual sets matched except one known future-status row in 2026. **1,742 / 1,743** distinct candidate keys have a research file (99.94% by existence); **not 99.94% completed or playable**.

| Year | ATP dated | ATP known-not-held | GS nominal | Research files / expected | Specialist source (pinned head) | Rules source | Missing key / note |
|---|---:|---:|---:|---:|---|---|---|
| 2000 | 65 | 0 | 4 | 69/69 | [#1998 @ f56c1dad8](https://github.com/Jasmetk0/squash-tour-beta/tree/f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3/docs/data/tennis_research/seasons/2000) | #2028 | — |
| 2001 | 65 | 0 | 4 | 69/69 | [#1997 @ a3451f35f](https://github.com/Jasmetk0/squash-tour-beta/tree/a3451f35f7435c7a8166ef2416a33bd9d57bf327/docs/data/tennis_research/seasons/2001) | #2028 | — |
| 2002 | 62 | 0 | 4 | 66/66 | [#2007 @ 58cb9e727](https://github.com/Jasmetk0/squash-tour-beta/tree/58cb9e727d39bcebe507b58a8441b4ba09dfebac/docs/data/tennis_research/seasons/2002) | #2028 | — |
| 2003 | 63 | 0 | 4 | 67/67 | [#1995 @ e2d327f00](https://github.com/Jasmetk0/squash-tour-beta/tree/e2d327f00e73dde6f6d72b8d0999e09be047ed66/docs/data/tennis_research/seasons/2003) | #2027 | — |
| 2004 | 63 | 0 | 4 | 67/67 | [#1993 @ bd526b5a7](https://github.com/Jasmetk0/squash-tour-beta/tree/bd526b5a70c17be4acc2517d35c5bb90f34f872c/docs/data/tennis_research/seasons/2004) | #2027 | — |
| 2005 | 63 | 0 | 4 | 67/67 | [#1994 @ 5900bb7f5](https://github.com/Jasmetk0/squash-tour-beta/tree/5900bb7f5f3a07750235d0a691303fa8e6b414f7/docs/data/tennis_research/seasons/2005) | #2027 | — |
| 2006 | 63 | 0 | 4 | 67/67 | [#1996 @ 14cd6071d](https://github.com/Jasmetk0/squash-tour-beta/tree/14cd6071dce28129b9bf583047e362408374d49e/docs/data/tennis_research/seasons/2006) | #2027 | — |
| 2007 | 62 | 0 | 4 | 66/66 | [#1978 @ ef0248c80](https://github.com/Jasmetk0/squash-tour-beta/tree/ef0248c805d98ce4dc6cc658e0acbaf1335a5a17/docs/data/tennis_research/seasons/2007) | #2027 | — |
| 2008 | 61 | 1 | 4 | 65/65 | [#1977 @ 45be11d0d](https://github.com/Jasmetk0/squash-tour-beta/tree/45be11d0d0e2689bcdc4316cf57ad3266af6fab9/docs/data/tennis_research/seasons/2008) | #2027 | — |
| 2009 | 61 | 0 | 4 | 65/65 | [#1976 @ 69a7e2802](https://github.com/Jasmetk0/squash-tour-beta/tree/69a7e2802dc6c63504893aa11a274c3e3365f967/docs/data/tennis_research/seasons/2009) | #2027 | — |
| 2010 | 61 | 0 | 4 | 65/65 | [#1974 @ a80c53ea6](https://github.com/Jasmetk0/squash-tour-beta/tree/a80c53ea669ff279649fcd86ef28bcfd572ea987/docs/data/tennis_research/seasons/2010) | #2027 | — |
| 2011 | 61 | 0 | 4 | 65/65 | [#1975 @ 9fe02d830](https://github.com/Jasmetk0/squash-tour-beta/tree/9fe02d830fada9e097b6709946bf03541af8810e/docs/data/tennis_research/seasons/2011) | #2027 | — |
| 2012 | 61 | 0 | 4 | 65/65 | [#1972 @ 3a1393bb0](https://github.com/Jasmetk0/squash-tour-beta/tree/3a1393bb040b46fe08f4cbfd088f1c03104a7aea/docs/data/tennis_research/seasons/2012) | #2027 | — |
| 2013 | 61 | 0 | 4 | 65/65 | [#1973 @ 5e0976121](https://github.com/Jasmetk0/squash-tour-beta/tree/5e09761218946d2b1577aa867a8bc1aa8b18325a/docs/data/tennis_research/seasons/2013) | missing #2027 year shard | — |
| 2014 | 60 | 0 | 4 | 64/64 | [#1971 @ 93027ce7e](https://github.com/Jasmetk0/squash-tour-beta/tree/93027ce7ef9b8dc2b5ee0cd6a57c2a2cbbf4d0d0/docs/data/tennis_research/seasons/2014) | missing #2027 year shard | — |
| 2015 | 62 | 0 | 4 | 66/66 | [#1968 @ 2fc98f29d](https://github.com/Jasmetk0/squash-tour-beta/tree/2fc98f29dd61873d06f02d07b595fe5b326333b6/docs/data/tennis_research/seasons/2015) | #2030 | — |
| 2016 | 62 | 0 | 4 | 66/66 | [#1969 @ 8dee98ddd](https://github.com/Jasmetk0/squash-tour-beta/tree/8dee98ddddfde226ea81526375872ab2bb790b46/docs/data/tennis_research/seasons/2016) | #2030 | — |
| 2017 | 64 | 0 | 4 | 68/68 | [#1965 @ dc39fe675](https://github.com/Jasmetk0/squash-tour-beta/tree/dc39fe675cebc00da53dfa5485393eb96bbddadb/docs/data/tennis_research/seasons/2017) | #2030 | — |
| 2018 | 64 | 0 | 4 | 68/68 | [#1964 @ dbf9c045c](https://github.com/Jasmetk0/squash-tour-beta/tree/dbf9c045cedec8145c0201ba6ff0d8661f9aa74d/docs/data/tennis_research/seasons/2018) | #2030 | — |
| 2019 | 63 | 0 | 4 | 67/67 | [#1966 @ 2cd28e4cd](https://github.com/Jasmetk0/squash-tour-beta/tree/2cd28e4cd8293dab8ee522cec69d793dfd423ae2/docs/data/tennis_research/seasons/2019) | #2030 | — |
| 2020 | 29 | 12 | 4 | 32/32 | [#1963 @ bab814eec](https://github.com/Jasmetk0/squash-tour-beta/tree/bab814eecb8d4c58b2ab57f85cc6dc0d8eef38e2/docs/data/tennis_research/seasons/2020) | #2030 | Wimbledon cancelled |
| 2021 | 58 | 7 | 4 | 62/62 | [#1962 @ 8b6f55cfb](https://github.com/Jasmetk0/squash-tour-beta/tree/8b6f55cfb3d9924e05946efef2552f497322301c/docs/data/tennis_research/seasons/2021) | missing #2030 year shard | — |
| 2022 | 65 | 4 | 4 | 69/69 | [#1961 @ 9597949e3](https://github.com/Jasmetk0/squash-tour-beta/tree/9597949e303f6de6448af0fc6164411bc193e5b5/docs/data/tennis_research/seasons/2022) | missing #2030 year shard | 59 base + 12 changed = 69 distinct; 2 overlaps |
| 2023 | 62 | 0 | 4 | 66/66 | [#1919 @ c1e8a67fd](https://github.com/Jasmetk0/squash-tour-beta/tree/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2023) | missing #2030 year shard | — |
| 2024 | 62 | 0 | 4 | 66/66 | [#1919 @ c1e8a67fd](https://github.com/Jasmetk0/squash-tour-beta/tree/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2024) | missing #2030 year shard | — |
| 2025 | 57 | 0 | 4 | 61/61 | [#1919 @ c1e8a67fd](https://github.com/Jasmetk0/squash-tour-beta/tree/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2025) | missing #2030 year shard | — |
| 2026 | 56 | 0 | 4 | 59/60 | [#1919 @ c1e8a67fd](https://github.com/Jasmetk0/squash-tour-beta/tree/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons/2026) | #2030 partial entries only | next_gen_atp_finals future flag; 4 GS statuses conflict with #1903 |
| **Total** | **1636** | **24** | **108** | **1742/1743** | | | **1 cancelled GS; 4 unreviewed GS in #1903; 56 provisional ATP** |

Known-not-held ATP source IDs (not new Drafts): 2008 bangalore_2008; 2020 beijing, canadian_open, chengdu, halle, hangzhou, indian_wells, madrid, miami, monte_carlo, next_gen_atp_finals, queens_club, shanghai; 2021 basel, beijing, chengdu, hangzhou, houston, rio, shanghai; 2022 beijing, chengdu, hangzhou, shanghai. Cancelled GS: 2020 grand_slam_wimbledon. No simulation or default points for cancellations. Distinguish source-level historical not-held from proposed Run lifecycle; explicit status evidence and approved adaptation.

Three 2020–22 branches (#1963/#1962/#1961) also touch baseline/inventory-intro.md; #1961 touches four overlapping 2022 paths (Adelaide and Marseille/lyon profile+open pairs) and the existing year inventory. Reconcile content/metadata and immutable archives with exact diff; do not overwrite as a blanket cherry-pick. All earlier year branch changed paths (2000–2019) are within their year directory. Each is open and based on #1919; no source PR is approved for merge here. Do not copy all data into this docs PR. Check research validation at the eventual consolidated SHA.

2026: #1919 already has four GS profiles with HOTOVO nominal metadata (read each) while older #1903 flips them to unreviewed. This is a source reconciliation task, not new GS research. The only missing profile file by key is Next Gen ATP Finals; #1919 lists it as BUDOUCÍ with a Dec 9–13 announcement (stale-status candidate as of Dec 16). Require evidence of final occurrence/status, do not infer held/cancelled from today's date. Existing 2026 provisional ATP calendar and #2030 partial rule evidence do not certify the season.

## B. Modern pilot exact edition crosswalk (127 unique IDs)

All rows map through stable IDs to the profile shard at [#1919 pinned source](https://github.com/Jasmetk0/squash-tour-beta/tree/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research/seasons), even where city names differ (Marseille uses lyon, Lyon uses lyon_old). ATP dates are canonical archive-labelled Main windows, Q days are observations from #1898, not program; a `scheduled` observation is not played. For Finals neither onsite qualifying nor fabricated qualification entrants. GS Q windows and their evidence kind are from #1903; confirm nominal program in specific register shard (AO 2024 rain shift and US Open 2025 differing evidence especially). All ATP proposal weeks are from #1898; GS weeks are ISO evidence labels, NOT approved Run placement. No approval or runtime result for any row. `N*` = nominal HOTOVO with at least one ✓*; `OPEN` = missing gate. Profile key `—` = absent explicit installed sporting record; GS-source = standalone research/candidate only. KO/G8 keys describe existing content equivalence ignoring identity/date/provenance, not implemented shared templates. Flags mark conflicting/observed boundary evidence, not a complete list of all special rules (see main document).

| Occurrence ID | Category | Main archive window | Source weeks | Q evidence (local date) | Research gates | Sporting profile family | Phase review |
|---|---|---|---|---|---|---|---|
| `atp_2024_brisbane` | atp_250 | 2023-12-31 – 2024-01-07 | 2024-W01 | 2023-12-30, 2023-12-31 | N* | — | opening-evidence, prior-year Q |
| `atp_2024_hong_kong` | atp_250 | 2024-01-01 – 2024-01-07 | 2024-W01 | 2023-12-31, 2024-01-01 | N* | — | opening-evidence, prior-year Q |
| `atp_2024_adelaide` | atp_250 | 2024-01-08 – 2024-01-13 | 2024-W02 | 2024-01-07, 2024-01-08 | N* | — | opening-evidence |
| `atp_2024_auckland` | atp_250 | 2024-01-08 – 2024-01-13 | 2024-W02 | 2024-01-06, 2024-01-07 | N* | — | — |
| `atp_2024_grand_slam_australian_open` | grand_slam | 2024-01-14 – 2024-01-28 | 2024-W02, 2024-W03, 2024-W04 | 2024-01-09 – 2024-01-12 [observed_endpoints] | N* | GS-source | planned differs |
| `atp_2024_montpellier` | atp_250 | 2024-01-29 – 2024-02-04 | 2024-W05 | 2024-01-28, 2024-01-29 | N* | — | opening-evidence |
| `atp_2024_cordoba` | atp_250 | 2024-02-05 – 2024-02-11 | 2024-W06 | 2024-02-03, 2024-02-04 | N* | — | — |
| `atp_2024_dallas` | atp_250 | 2024-02-05 – 2024-02-11 | 2024-W06 | 2024-02-04, 2024-02-05 | N* | — | opening-evidence |
| `atp_2024_lyon` | atp_250 | 2024-02-05 – 2024-02-11 | 2024-W06 | 2024-02-04, 2024-02-05 | N* | — | opening-evidence |
| `atp_2024_buenos_aires` | atp_250 | 2024-02-12 – 2024-02-18 | 2024-W07 | 2024-02-10, 2024-02-11 | N* | — | — |
| `atp_2024_delray_beach` | atp_250 | 2024-02-12 – 2024-02-18 | 2024-W07 | 2024-02-10, 2024-02-11, 2024-02-12 | N* | KO28 | opening-evidence |
| `atp_2024_rotterdam` | atp_500 | 2024-02-12 – 2024-02-18 | 2024-W07 | 2024-02-10, 2024-02-11 | N* | KO32-WC3 | — |
| `atp_2024_doha` | atp_250 | 2024-02-19 – 2024-02-24 | 2024-W08 | 2024-02-17, 2024-02-18 | N* | — | — |
| `atp_2024_los_cabos` | atp_250 | 2024-02-19 – 2024-02-24 | 2024-W08 | 2024-02-17, 2024-02-18 | N* | — | — |
| `atp_2024_rio` | atp_500 | 2024-02-19 – 2024-02-25 | 2024-W08 | 2024-02-17, 2024-02-18 | N* | — | — |
| `atp_2024_acapulco` | atp_500 | 2024-02-26 – 2024-03-02 | 2024-W09 | 2024-02-24, 2024-02-25 | N* | KO32-WC3 | — |
| `atp_2024_dubai` | atp_500 | 2024-02-26 – 2024-03-02 | 2024-W09 | 2024-02-24, 2024-02-25 | N* | KO32-WC3 | — |
| `atp_2024_santiago` | atp_250 | 2024-02-26 – 2024-03-03 | 2024-W09 | 2024-02-24, 2024-02-25 | N* | — | — |
| `atp_2024_indian_wells` | atp_masters_1000 | 2024-03-06 – 2024-03-17 | 2024-W10, 2024-W11 | 2024-03-04, 2024-03-05 | N* | — | opening-evidence |
| `atp_2024_miami` | atp_masters_1000 | 2024-03-20 – 2024-03-31 | 2024-W12, 2024-W13 | 2024-03-18, 2024-03-19 | N* | — | — |
| `atp_2024_estoril` | atp_250 | 2024-04-01 – 2024-04-07 | 2024-W14 | 2024-03-30, 2024-03-31 | N* | — | — |
| `atp_2024_houston` | atp_250 | 2024-04-01 – 2024-04-07 | 2024-W14 | 2024-03-30, 2024-03-31 | N* | — | — |
| `atp_2024_marrakech` | atp_250 | 2024-04-01 – 2024-04-07 | 2024-W14 | 2024-03-31, 2024-04-01 | N* | — | opening-evidence |
| `atp_2024_monte_carlo` | atp_masters_1000 | 2024-04-07 – 2024-04-14 | 2024-W15 | 2024-04-06, 2024-04-07 | N* | — | opening-evidence |
| `atp_2024_barcelona` | atp_500 | 2024-04-15 – 2024-04-21 | 2024-W16 | 2024-04-13, 2024-04-14 | N* | — | — |
| `atp_2024_bucharest` | atp_250 | 2024-04-15 – 2024-04-21 | 2024-W16 | 2024-04-14, 2024-04-15 | N* | — | opening-evidence |
| `atp_2024_munich` | atp_250 | 2024-04-15 – 2024-04-21 | 2024-W16 | 2024-04-13, 2024-04-14 | N* | — | — |
| `atp_2024_madrid` | atp_masters_1000 | 2024-04-24 – 2024-05-05 | 2024-W17, 2024-W18 | 2024-04-22, 2024-04-23 | N* | — | — |
| `atp_2024_rome` | atp_masters_1000 | 2024-05-08 – 2024-05-19 | 2024-W19, 2024-W20 | 2024-05-06, 2024-05-07 | N* | — | — |
| `atp_2024_geneva` | atp_250 | 2024-05-19 – 2024-05-25 | 2024-W21 | 2024-05-18, 2024-05-19 | N* | — | opening-evidence |
| `atp_2024_lyon_old` | atp_250 | 2024-05-19 – 2024-05-25 | 2024-W21 | 2024-05-18, 2024-05-19 | N* | — | opening-evidence |
| `atp_2024_grand_slam_roland_garros` | grand_slam | 2024-05-26 – 2024-06-09 | 2024-W21, 2024-W22, 2024-W23 | 2024-05-20 – 2024-05-24 [schedule_and_closure] | N* | GS-source | — |
| `atp_2024_s_hertogenbosch` | atp_250 | 2024-06-10 – 2024-06-16 | 2024-W24 | 2024-06-08, 2024-06-09 | N* | — | — |
| `atp_2024_stuttgart` | atp_250 | 2024-06-10 – 2024-06-16 | 2024-W24 | 2024-06-08, 2024-06-09 | N* | KO28 | — |
| `atp_2024_halle` | atp_500 | 2024-06-17 – 2024-06-23 | 2024-W25 | 2024-06-15, 2024-06-16 | N* | KO32-WC3 | — |
| `atp_2024_queens_club` | atp_500 | 2024-06-17 – 2024-06-23 | 2024-W25 | 2024-06-15, 2024-06-16 | N* | — | — |
| `atp_2024_mallorca` | atp_250 | 2024-06-23 – 2024-06-29 | 2024-W26 | 2024-06-22, 2024-06-23 | N* | — | opening-evidence |
| `atp_2024_eastbourne` | atp_250 | 2024-06-24 – 2024-06-29 | 2024-W26 | 2024-06-22, 2024-06-23 | N* | — | — |
| `atp_2024_grand_slam_wimbledon` | grand_slam | 2024-07-01 – 2024-07-14 | 2024-W27, 2024-W28 | 2024-06-24 – 2024-06-27 [observed_endpoints] | N* | GS-source | — |
| `atp_2024_bastad` | atp_250 | 2024-07-15 – 2024-07-21 | 2024-W29 | 2024-07-14, 2024-07-15 | N* | — | opening-evidence |
| `atp_2024_gstaad` | atp_250 | 2024-07-15 – 2024-07-21 | 2024-W29 | 2024-07-13, 2024-07-14 | N* | — | — |
| `atp_2024_hamburg` | atp_500 | 2024-07-15 – 2024-07-21 | 2024-W29 | 2024-07-13, 2024-07-14 | N* | — | — |
| `atp_2024_newport` | atp_250 | 2024-07-15 – 2024-07-21 | 2024-W29 | 2024-07-14, 2024-07-15 | N* | — | opening-evidence |
| `atp_2024_umag` | atp_250 | 2024-07-21 – 2024-07-27 | 2024-W30 | 2024-07-20, 2024-07-21 | N* | — | opening-evidence |
| `atp_2024_kitzbuhel` | atp_250 | 2024-07-22 – 2024-07-27 | 2024-W30 | 2024-07-20, 2024-07-21 | N* | — | — |
| `atp_2024_atlanta` | atp_250 | 2024-07-22 – 2024-07-28 | 2024-W30 | 2024-07-20, 2024-07-21 | N* | — | — |
| `atp_2024_washington` | atp_500 | 2024-07-29 – 2024-08-04 | 2024-W31 | 2024-07-27, 2024-07-28 | N* | — | — |
| `atp_2024_canadian_open` | atp_masters_1000 | 2024-08-06 – 2024-08-12 | 2024-W32 | 2024-08-04, 2024-08-05, 2024-08-06 | N* | — | conflict, opening-evidence |
| `atp_2024_cincinnati` | atp_masters_1000 | 2024-08-12 – 2024-08-19 | 2024-W33 | 2024-08-11, 2024-08-12 | N* | — | opening-evidence |
| `atp_2024_winston_salem` | atp_250 | 2024-08-18 – 2024-08-24 | 2024-W34 | 2024-08-17, 2024-08-18 | N* | — | opening-evidence |
| `atp_2024_grand_slam_us_open` | grand_slam | 2024-08-26 – 2024-09-08 | 2024-W35, 2024-W36 | 2024-08-19 – 2024-08-22 [observed_endpoints] | N* | GS-source | — |
| `atp_2024_chengdu` | atp_250 | 2024-09-18 – 2024-09-24 | 2024-W38 | 2024-09-17, 2024-09-18 | N* | — | opening-evidence |
| `atp_2024_hangzhou` | atp_250 | 2024-09-18 – 2024-09-24 | 2024-W38 | 2024-09-17, 2024-09-18 | N* | — | opening-evidence |
| `atp_2024_tokyo` | atp_500 | 2024-09-25 – 2024-10-01 | 2024-W39 | 2024-09-23, 2024-09-24 | N* | — | — |
| `atp_2024_beijing` | atp_500 | 2024-09-26 – 2024-10-02 | 2024-W39 | 2024-09-24, 2024-09-25 | N* | — | — |
| `atp_2024_shanghai` | atp_masters_1000 | 2024-10-02 – 2024-10-13 | 2024-W40, 2024-W41 | 2024-09-30, 2024-10-01 | OPEN P | — | — |
| `atp_2024_almaty` | atp_250 | 2024-10-14 – 2024-10-20 | 2024-W42 | 2024-10-13, 2024-10-14 | N* | — | opening-evidence |
| `atp_2024_brussels` | atp_250 | 2024-10-14 – 2024-10-20 | 2024-W42 | 2024-10-13, 2024-10-14 | N* | — | opening-evidence |
| `atp_2024_stockholm` | atp_250 | 2024-10-14 – 2024-10-20 | 2024-W42 | 2024-10-12, 2024-10-13 | N* | — | — |
| `atp_2024_basel` | atp_500 | 2024-10-21 – 2024-10-27 | 2024-W43 | 2024-10-19, 2024-10-20 | N* | — | — |
| `atp_2024_vienna` | atp_500 | 2024-10-21 – 2024-10-27 | 2024-W43 | 2024-10-19, 2024-10-20 | N* | KO32-WC3 | — |
| `atp_2024_paris_masters` | atp_masters_1000 | 2024-10-28 – 2024-11-03 | 2024-W44 | 2024-10-26, 2024-10-27 | N* | — | — |
| `atp_2024_belgrade` | atp_250 | 2024-11-03 – 2024-11-09 | 2024-W45 | 2024-11-02, 2024-11-03 | N* | — | opening-evidence |
| `atp_2024_metz` | atp_250 | 2024-11-03 – 2024-11-09 | 2024-W45 | 2024-11-02, 2024-11-03 | N* | — | opening-evidence |
| `atp_2024_atp_finals` | atp_finals | 2024-11-10 – 2024-11-17 | 2024-W46 | no onsite Q | N* | G8-ranked | opening-evidence |
| `atp_2024_next_gen_atp_finals` | next_gen_finals | 2024-12-18 – 2024-12-22 | 2024-W51 | no onsite Q | N* | G8-unranked | opening-evidence |
| `atp_2025_brisbane` | atp_250 | 2024-12-29 – 2025-01-05 | 2025-W01 | 2024-12-28, 2024-12-29 | N* | — | conflict, prior-year Q |
| `atp_2025_hong_kong` | atp_250 | 2024-12-30 – 2025-01-05 | 2025-W01 | 2024-12-29, 2024-12-30 | N* | — | conflict, prior-year Q |
| `atp_2025_adelaide` | atp_250 | 2025-01-06 – 2025-01-11 | 2025-W02 | 2025-01-05 (scheduled), 2025-01-06 | N* | — | conflict |
| `atp_2025_auckland` | atp_250 | 2025-01-06 – 2025-01-11 | 2025-W02 | 2025-01-04, 2025-01-05 | N* | — | conflict |
| `atp_2025_grand_slam_australian_open` | grand_slam | 2025-01-12 – 2025-01-26 | 2025-W02, 2025-W03, 2025-W04 | 2025-01-06 – 2025-01-09 [schedule_and_closure] | N* | GS-source | — |
| `atp_2025_montpellier` | atp_250 | 2025-01-27 – 2025-02-02 | 2025-W05 | 2025-01-26, 2025-01-27 | OPEN E | — | conflict |
| `atp_2025_dallas` | atp_500 | 2025-02-03 – 2025-02-09 | 2025-W06 | 2025-02-01, 2025-02-02 | N* | KO32-WC3 | — |
| `atp_2025_rotterdam` | atp_500 | 2025-02-03 – 2025-02-09 | 2025-W06 | 2025-02-01, 2025-02-02 | N* | KO32-WC4 | — |
| `atp_2025_buenos_aires` | atp_250 | 2025-02-10 – 2025-02-16 | 2025-W07 | 2025-02-08, 2025-02-09 | N* | — | — |
| `atp_2025_delray_beach` | atp_250 | 2025-02-10 – 2025-02-16 | 2025-W07 | 2025-02-08, 2025-02-09 | N* | KO28 | — |
| `atp_2025_lyon` | atp_250 | 2025-02-10 – 2025-02-16 | 2025-W07 | 2025-02-09, 2025-02-10 | N* | — | — |
| `atp_2025_doha` | atp_500 | 2025-02-17 – 2025-02-22 | 2025-W08 | 2025-02-15, 2025-02-16 | N* | KO32-WC3 | — |
| `atp_2025_rio` | atp_500 | 2025-02-17 – 2025-02-23 | 2025-W08 | 2025-02-15, 2025-02-16 | N* | — | — |
| `atp_2025_acapulco` | atp_500 | 2025-02-24 – 2025-03-01 | 2025-W09 | 2025-02-22, 2025-02-23 | N* | — | conflict |
| `atp_2025_dubai` | atp_500 | 2025-02-24 – 2025-03-01 | 2025-W09 | 2025-02-22, 2025-02-23 | N* | KO32-WC3 | — |
| `atp_2025_santiago` | atp_250 | 2025-02-24 – 2025-03-02 | 2025-W09 | 2025-02-22, 2025-02-23 | N* | KO28 | — |
| `atp_2025_indian_wells` | atp_masters_1000 | 2025-03-05 – 2025-03-16 | 2025-W10, 2025-W11 | 2025-03-03, 2025-03-04 | N* | — | — |
| `atp_2025_miami` | atp_masters_1000 | 2025-03-19 – 2025-03-30 | 2025-W12, 2025-W13 | 2025-03-17, 2025-03-18 | N* | — | — |
| `atp_2025_bucharest` | atp_250 | 2025-03-31 – 2025-04-06 | 2025-W14 | 2025-03-30, 2025-03-31 | N* | — | opening-evidence |
| `atp_2025_houston` | atp_250 | 2025-03-31 – 2025-04-06 | 2025-W14 | 2025-03-29, 2025-03-30 | N* | KO28 | — |
| `atp_2025_marrakech` | atp_250 | 2025-03-31 – 2025-04-06 | 2025-W14 | 2025-03-30, 2025-03-31 | N* | — | opening-evidence |
| `atp_2025_monte_carlo` | atp_masters_1000 | 2025-04-06 – 2025-04-13 | 2025-W15 | 2025-04-05, 2025-04-06 | N* | — | opening-evidence |
| `atp_2025_barcelona` | atp_500 | 2025-04-14 – 2025-04-20 | 2025-W16 | 2025-04-12, 2025-04-13 | N* | — | — |
| `atp_2025_munich` | atp_500 | 2025-04-14 – 2025-04-20 | 2025-W16 | 2025-04-12, 2025-04-13 | N* | KO32-WC3 | — |
| `atp_2025_madrid` | atp_masters_1000 | 2025-04-23 – 2025-05-04 | 2025-W17, 2025-W18 | 2025-04-21, 2025-04-22 | N* | — | — |
| `atp_2025_rome` | atp_masters_1000 | 2025-05-07 – 2025-05-18 | 2025-W19, 2025-W20 | 2025-05-05, 2025-05-06 | N* | — | — |
| `atp_2025_geneva` | atp_250 | 2025-05-18 – 2025-05-24 | 2025-W21 | 2025-05-17, 2025-05-18 | N* | — | opening-evidence |
| `atp_2025_hamburg` | atp_500 | 2025-05-18 – 2025-05-24 | 2025-W21 | 2025-05-17, 2025-05-18 | N* | — | opening-evidence |
| `atp_2025_grand_slam_roland_garros` | grand_slam | 2025-05-25 – 2025-06-08 | 2025-W21, 2025-W22, 2025-W23 | 2025-05-19 – 2025-05-23 [schedule_and_closure] | N* | GS-source | — |
| `atp_2025_s_hertogenbosch` | atp_250 | 2025-06-09 – 2025-06-15 | 2025-W24 | 2025-06-07, 2025-06-08, 2025-06-09 | N* | — | conflict, opening-evidence |
| `atp_2025_stuttgart` | atp_250 | 2025-06-09 – 2025-06-15 | 2025-W24 | 2025-06-07, 2025-06-08 | N* | KO28 | — |
| `atp_2025_halle` | atp_500 | 2025-06-16 – 2025-06-22 | 2025-W25 | 2025-06-14, 2025-06-15 | N* | KO32-WC3 | — |
| `atp_2025_queens_club` | atp_500 | 2025-06-16 – 2025-06-22 | 2025-W25 | 2025-06-14, 2025-06-15 | N* | KO32-WC3 | — |
| `atp_2025_mallorca` | atp_250 | 2025-06-22 – 2025-06-28 | 2025-W26 | 2025-06-21, 2025-06-22 | N* | — | opening-evidence |
| `atp_2025_eastbourne` | atp_250 | 2025-06-23 – 2025-06-28 | 2025-W26 | 2025-06-21, 2025-06-22 | N* | — | — |
| `atp_2025_grand_slam_wimbledon` | grand_slam | 2025-06-30 – 2025-07-13 | 2025-W27, 2025-W28 | 2025-06-23 – 2025-06-26 [observed_endpoints] | N* | GS-source | — |
| `atp_2025_los_cabos` | atp_250 | 2025-07-14 – 2025-07-19 | 2025-W29 | 2025-07-12, 2025-07-13 | N* | — | — |
| `atp_2025_bastad` | atp_250 | 2025-07-14 – 2025-07-20 | 2025-W29 | 2025-07-13, 2025-07-14 | N* | — | opening-evidence |
| `atp_2025_gstaad` | atp_250 | 2025-07-14 – 2025-07-20 | 2025-W29 | 2025-07-12, 2025-07-13 | N* | — | — |
| `atp_2025_umag` | atp_250 | 2025-07-20 – 2025-07-26 | 2025-W30 | 2025-07-19, 2025-07-20 | N* | — | opening-evidence |
| `atp_2025_kitzbuhel` | atp_250 | 2025-07-21 – 2025-07-26 | 2025-W30 | 2025-07-19, 2025-07-20 | N* | — | — |
| `atp_2025_washington` | atp_500 | 2025-07-21 – 2025-07-27 | 2025-W30 | 2025-07-19, 2025-07-20 | N* | — | — |
| `atp_2025_canadian_open` | atp_masters_1000 | 2025-07-27 – 2025-08-07 | 2025-W30, 2025-W31, 2025-W32 | 2025-07-26, 2025-07-27 | N* | — | conflict, opening-evidence, 3-week review |
| `atp_2025_cincinnati` | atp_masters_1000 | 2025-08-07 – 2025-08-18 | 2025-W32, 2025-W33, 2025-W34 | 2025-08-05, 2025-08-06 | N* | — | conflict, 3-week review |
| `atp_2025_winston_salem` | atp_250 | 2025-08-17 – 2025-08-23 | 2025-W34 | 2025-08-16, 2025-08-17 | N* | — | opening-evidence |
| `atp_2025_grand_slam_us_open` | grand_slam | 2025-08-24 – 2025-09-07 | 2025-W34, 2025-W35, 2025-W36 | 2025-08-18 – 2025-08-22 [schedule_and_closure] | N* | GS-source | planned differs |
| `atp_2025_chengdu` | atp_250 | 2025-09-17 – 2025-09-23 | 2025-W38 | 2025-09-16, 2025-09-17 | N* | — | conflict, opening-evidence |
| `atp_2025_hangzhou` | atp_250 | 2025-09-17 – 2025-09-23 | 2025-W38 | 2025-09-16, 2025-09-17 | N* | — | opening-evidence |
| `atp_2025_tokyo` | atp_500 | 2025-09-24 – 2025-09-30 | 2025-W39 | 2025-09-22, 2025-09-23 | N* | — | — |
| `atp_2025_beijing` | atp_500 | 2025-09-25 – 2025-10-01 | 2025-W39 | 2025-09-23, 2025-09-24 | N* | — | — |
| `atp_2025_shanghai` | atp_masters_1000 | 2025-10-01 – 2025-10-12 | 2025-W40, 2025-W41 | 2025-09-29, 2025-09-30 | N* | — | — |
| `atp_2025_almaty` | atp_250 | 2025-10-13 – 2025-10-19 | 2025-W42 | 2025-10-11, 2025-10-12 | N* | — | — |
| `atp_2025_brussels` | atp_250 | 2025-10-13 – 2025-10-19 | 2025-W42 | 2025-10-12, 2025-10-13 | N* | — | opening-evidence |
| `atp_2025_stockholm` | atp_250 | 2025-10-13 – 2025-10-19 | 2025-W42 | 2025-10-11, 2025-10-12 | N* | — | — |
| `atp_2025_basel` | atp_500 | 2025-10-20 – 2025-10-26 | 2025-W43 | 2025-10-18, 2025-10-19 | N* | — | — |
| `atp_2025_vienna` | atp_500 | 2025-10-20 – 2025-10-26 | 2025-W43 | 2025-10-18, 2025-10-19 | N* | KO32-WC3 | — |
| `atp_2025_paris_masters` | atp_masters_1000 | 2025-10-27 – 2025-11-02 | 2025-W44 | 2025-10-25, 2025-10-26 | N* | — | — |
| `atp_2025_belgrade` | atp_250 | 2025-11-02 – 2025-11-08 | 2025-W45 | 2025-11-01, 2025-11-02 | N* | — | opening-evidence |
| `atp_2025_metz` | atp_250 | 2025-11-02 – 2025-11-08 | 2025-W45 | 2025-11-01, 2025-11-02 | N* | — | opening-evidence |
| `atp_2025_atp_finals` | atp_finals | 2025-11-09 – 2025-11-16 | 2025-W46 | no onsite Q | N* | G8-ranked | opening-evidence |
| `atp_2025_next_gen_atp_finals` | next_gen_finals | 2025-12-17 – 2025-12-21 | 2025-W51 | no onsite Q | N* | G8-unranked | opening-evidence |

**Pilot verification:** 2024: 62 ATP + 4 GS, 65/66 nominal HOTOVO, Shanghai open P. 2025: 57 ATP + 4 GS, 60/61 nominal HOTOVO, Montpellier open E. All 127 have individual register sources, 125/127 N*; no missing profile shards. 19 knockout + 4 group sporting profile records, 96 ATP without explicit sporting profiles, eight GS research-only. The phase evidence records 60/55 ATP occurrences with observed Q, 2/2 without onsite Q, 23/20 Q overlap projected Main week, 10/9 observed Main opening outside proposal, 6/4 finish outside, 2/2 Q before January start; 2025 Adelaide has a scheduled-only day, Canada/Cincinnati each touch three ISO weeks. Raw archived Main windows touch more than one ISO week for 21/22 ATP occurrences; not the same measure as proposed mapped duration. No implicit date normalization.

Source-based checks executed here: parsed JSON and sets in connector-side JS; 127 unique exact row IDs, all 119 matched against phase inputs including identical category and dates, exact 127 register matches, all 23 explicit profiles matched (five structural signatures), all 27 census rows. No local pytest, no sports simulation, no workflow changes. This list is a reproducible work index, not a source of new values for the engine.
