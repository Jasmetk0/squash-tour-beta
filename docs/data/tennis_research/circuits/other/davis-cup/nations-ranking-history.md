# Davis Cup Nations Ranking — historical snapshots and version conflicts

**Status: ROZPRACOVÁNO; second evidence pass, 2026-12-06.** Historical tennis research only, not a normative ranking implementation. See [transition](transition-2019-2022.md), [2018 regulations](pre-reform-regulations-2018.md) and [modern ranking](modern-format-and-ranking.md). National ranking, annual finish, player ATP ranking, and seeding are distinct.

## Sources
- N20 [ITF March 2020 qualifiers preview](https://www.itftennis.com/media/3318/2020-davis-cup-qualifiers-preview-notes.pdf), p.3, text retrieved, screenshot failed.
- N21 [ITF 2021 Finals preview](https://www.itftennis.com/media/7164/2021-davis-cup-finals-group-stage-preview-notes.pdf), pp.3–4, p.3 visually checked, p.4 text.
- N18 [2018 ITF AGM agenda](https://www.itftennis.com/media/2250/2018-itf-agm-agenda.pdf), p.57, text, screenshots failed.
- N26 [ITF rankings explained](https://www.daviscup.com/en/rankings-explained), mutable page retrieved 6 Dec 2026, contains multiple inconsistent tables.
- K24 [Kelley, 23 Feb 2024, Using simulations to compare the current Davis Cup ranking system to Elo](https://doi.org/10.1371/journal.pone.0298188), PLOS ONE 19(2), e0298188. Peer-reviewed independent academic evidence; ITF funded the author's salary through Sheffield Hallam University, data/code repository linked. Received Oct 2022, not a normative rulebook or an independent validation of 2026 rules.
- B24 [Sheffield Hallam Sports Engineering Research Group, 28 Feb 2024](https://engineeringsport.co.uk/2024/02/28/the-design-of-the-davis-cup-ranking-system/), table 1.
- H [historical ranking summary](https://en.wikipedia.org/wiki/Tennis_national_team_rankings), secondary leads to pre-reform tables; exact annual versions not authenticated.

## Chronology and weighting
N20/N21 date launch of national ranking to end 2001. Before that, do not infer availability of this four-year ranking. N18 approved reform principles retain prior year-end ranking at start of 2019; new detailed schedule to be distributed before Qualifiers. No actual 2019 schedule recovered. N26 describes recalibration of 2015–18 points by dividing annual totals by 10 and weighting them 25/50/75/100% respectively. Treat as published transition description, not proof of whether discount is stored in Pyear or applied later. Avoid double discounting those components. Original 2019 schedule and intermediate historical annual point tables required.

N26 ordinary formula T = Pyear + .75 Pyear-1 + .50 Pyear-2 + .25 Pyear-3. Exceptional 2021 year-end: T = (P2020 + P2021) + .75 P2019 + .50 P2018 + .25 P2017, with 2020/21 counted as one competition cycle. This does not authorise summing two overlapping cumulative rankings or counting 2020 as a zero-performance season. N26 says fewer ties played ranks higher at equality, then joint rank; rounding to 2 decimals. Historic exact rounding/quarter-by-quarter expiry not established. N20/N21 rank snapshots are observed ordinal records, not point reconstructions.

## Published academic 2024 snapshot (B24 table 1)
| Starting stage | Stage points |
|---|---:|
| Finals |140|
| Qualifying |120|
| WGI playoffs |100|
| WGII playoffs |45|
| Regional III |45|
| Regional IV |25|
| Regional V |5|

| Tie won | Win bonus |
|---|---:|
| Finals final |40|
| Finals semifinal |30|
| Finals quarterfinal |20|
| Finals group |10|
| Qualifying |15|
| WGI playoff |15|
| WGI |5|
| WGII playoff |50|
| WGII |5|
| Regional III–V |variable, max 50 across ties|

Rank bonus by defeated opponent rank: 1–2:10;3–4:8;5–8:6;9–16:4;17–32:2. Fixed 10 points for an away tie win (B24 explicit). Stage points once at start, win bonuses per tie. K24 shows simulation-based assessment of ranking responsiveness, protection, skill/finish correlation; ordinary Elo less responsive in the simulated competition, alternative K-factor optimization performed comparably. No recommendation for engine or inference that empirical results guarantee performance in other sports. B24 table is a dated secondary snapshot, not automatically identical to every 2020–24 season.

Derived example using B24: WGI playoff entrant with one away playoff win against #20 and one home WGI win against #40 earns 100+15+5+2+10=132. Hypothetical example only; do not treat as observed ranking. Rank bonus uses opponent rank at time of tie; no individual player points.

## Modern page inconsistency check (N26, 6 Dec 2026)
N26 now has THREE different stage tables:
| Level | First overview | Summary | Detailed |
|---|---:|---:|---:|
| Regional III |45|45|45|
| Regional IV |30|25|45|
| Regional V |15|5|30|

All retained as ROZPOR. This supplements the two-table comparison in [modern ranking](modern-format-and-ranking.md). First overview also lists away bonus 10 points, corroborating B24 historic fixed value; later prose defines A=.25(S+W+R), substitutes S=50 in Qualifiers and claims two away wins impossible. That prose conflicts with the two-round 2025+ Qualifiers and with fixed bonus table. No authoritative resolution; do not calculate a modern point award from inconsistent source. N26 says changes approved 2024 caused recalibration for home/away rounds replacing group stage. B24 values 140 Finals, 15 Qualifying win and 10 Finals group win differ from modern 170/155/145 stage variants, 20 per Q1/Q2 win and absence of group bonus; this is evidence of versioned parameters, not proof of an exact day of effect for every change. Regional III–V current win bonus schedule per tie for 1–8 ties =50/25/16/12/10/8/7/6. Sum for winning all ties may be <50; do not force normalized 50.

Open: original 2001–2018 official schedules and publication cadence, 2019 operative schedule, 2020 specific adjustment, 2024 exact amendment decision, modern contradictory values, observed points per nation and reconciliation. No source hashes, no runtime changes.
