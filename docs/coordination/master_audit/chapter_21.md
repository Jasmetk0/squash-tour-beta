# §21 · Statistiky, H2H, historie a ocenění (dílčí audit)

[Osnova](chapter_index.md) · [Metodika](README.md) · [§16](chapter_16.md) · [§18](chapter_18.md)

23.12.2026 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. M3983–4073. Priorita: autoritativní hrané výsledky a životopis kariéry, Saved historický scope, rozdíl Ranked/Unranked a W/O. Propracovaný budoucí katalog rivalit a Awards s otevřenými detaily není rovnocenný povinným PA milestone/record kontraktům. Nevyžadujeme per-shot statistiky, které Master odložil.

## Důkazy

- ST · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/saved_player_match_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_player_match_history.py); generic selected Saved Revision, identity+scope validation, záměrně nezahrnuje neuzavřené turnaje a živé sloty. `resolve_saved_player_match_history` jen event.result_published, no opponent/BYE skip, `_is_walkover` oddělí named W/O od played wins/losses. RET v scoreline se počítá jako played pokud receipt validní; RET0 problém §16 T16-1, DQ/ABN status chybí. Výsledný week je event.season_week, ne samostatné skutečné match week; horší pro C cross-week pokud se použije tento generic zdroj. Nativní global-slot match record existuje odlišně a úplnou jednotnou Viewer historii všech actual Saved Q/MD slotů jsme nedoložili. M3995 vyžaduje current saved completed matches i u rozehrané Edition, tato cesta je explicitně omezená. §2 dříve doložil vybrané Viewer read cesty, neopakovat.
- HC · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/deferred/viewerSelectedPublishedH2H.ts) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/deferred/viewerSelectedPublishedH2H.ts), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/deferred/ViewerSelectedPublishedH2HPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/deferred/ViewerSelectedPublishedH2HPage.tsx). Omezená source-complete selected H2H, max8 Legacy W61 publikací, distinct stable player IDs a verifiedSavedMatchResult, všechna vybraná source validní nebo null, named opponent evidence a visible scope limitations. **Počítá W/O do winsA/winsB, byť explicitně označuje jako publikovaný outcome a ne skutečně hranou bilanci.** Existující [B/C test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/deferred/viewerSelectedPublishedH2H.test.ts#L241-L250) přímo vyžaduje winsA=1 pro A→B W/O; není to proof správného oficiálního H2H. UI disclaimer je poctivý, ale oficiální H2H je podle M3182 bez W/O. Propojit s played history, ne ignorovat upozornění. Exact Player Comparison ve Vieweru používá samostatné source-locked vybrané hráče; rozsah otevřený.
- RV · H2H, §15 draw algorithm bez rivalry protection. Viewer cesty rivalries/most-played/finals-rivalries existují, ale route není source-based rivalry engine, kompletní mechanismus a lifecycle nedoložené. M4009–4019 převážně pracovní směr, žádný Rivalry Score vzorec není nový canon.
- CR · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_signed_records.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_signed_records.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_season_summary.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_season_summary.py). Native records přes podepsané dokončené sezony, cumulative player/country titles/finals/awarded_points (ne nejvyšší dosažené Official ranking body), selected closed season range, complete co-holder sets nezávislé na leaderboard limit, shared rank a establishment/improved/tied chronology. Změny jsou na closure boundary, nikoliv skutečný moment vytvoření rekordu. Výslovný scope v kódu jen closed season, ne aktuální uložený week, win streak/most wins/age/#1 weeks chybí v katalogu. Závažný rozdíl zdrojové schema u canonical results T21-1. Country records nenahrazují globální rekordy. Awards points across policy nepředstavují normalizovanou sportovní srovnatelnost.
- NR · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_country_records_read_model.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_country_records_read_model.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/country_saved_match_records.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/country_saved_match_records.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/country_match_record_highlights.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/country_match_record_highlights.py). Generic country results champion/finalist identity, hosted vs athlete, dvě country match metriky played wins/matches. Agreguje FULL verified Saved evidence před paging; period filters (from/to season/week), co-holders, explicit evidence drilldown; W/O v samostatném countu, no BYE. No global complete leaderboard or per-week record chronology proof. Native C summary path není automaticky běžná Country Records authority. Country code dle saved national identity, ne doložený historický sporting representation interval.
- CA · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_player_career.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_career_identity.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_career_identity.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_notifications.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_notifications.py). `native_player_career` explicit as_of ordinal/caller authentication, source fingerprint, coverage note first recorded, entry/TOP100/career_high/title/retirement milestones, retirement summary; `UNSUPPORTED=("injury","return_from_injury")`. Retirement summary includes titles/finals/rank/covered note (finals znamená finalist finish v této projection, champion samostatně). Follows/importance samostatné notifications. T21-1 níže: read model pro canonical v2 receipt čte staré pole main_points; unranked canonical awards empty => no appearance/title. Titles/H2H/statistics požadované pro Unranked bez ohledu na bodový award (§18 M3659). Source is selected Saved, not proof every as-of cutoff with newly supported formats.
- OR · §18 Official/Closing. Weeks #1 and maximal actual points must derive from immutable snapshots with policy; no substituting sum awarded.

### T21-1 · native career/season projections závislé na starém typu odměny

New isolated projection probe Python 3.12. Verified B/C cloned source blobs season_summary `364123f10fafa174d503a50ed035d8b9e4f45519` both; player_career B `01551f2fdc3fa9793fe02d5e36d413d48ed922a7`, C `c0356710e8b46c65e7818d9e5258c288a1beb147`; global_slot_service B `774a5ad9f5a4d113a758fdbe76ed9927eb566fdd`, C `6655348a20a4c8e9bb2d4a9b06594e52054fd799`. Reuse existing post-auth synthetic `fixture(closing=1)` from tests/application/test_calendar_tour_season_summary.py with real CalendarTourEdition, same completed season, four Main entrants A–D and title won A. Adapt only current position and ranking week to valid typed as-of for career projection. In legacy control receipt old prepared_awards.main_points. New cases use actual `TournamentPlayerPointAwardAuthority.model_dump(mode="json")` (ranking_points_awarded field, no main_points) within completed_editions exact slot receipt wire structure. Canonical-count fixture adds a Q loser award so five awards for four Main entrants. Canonical-schema fixture controls count at four. Canonical-unranked sets ranked=False/empty awards as schema v1 actually does. State/world fixture only, no claim cryptographically authenticated actual Saved source; exercise read-side function expecting caller has already authenticated it. No actual season simulation and no file writes.

| Case on B/C | season summary | career A |
|---|---|---|
| legacy receipt | accepts 1 completed Edition | title1, appearance1, career high1 |
| Ranked canonical-like, Q loser additional award | ValueError “Season Edition player awards differ from recorded field” | KeyError 'main_points' |
| Ranked same-count canonical-like typed awards | KeyError 'main_points' | KeyError 'main_points' |
| Unranked canonical-like no awards | ValueError field count | title0, appearance0 (but fixture records A winner) |

Static upstream exact slot receipt writer `calendar_global_slot_service.completed_editions` serializes `event.ranking_awards` for NativeCanonicalTournamentResult.v2 in field prepared_awards, else event.prepared_awards. Native canonical v1 Unranked requires prepared_awards empty; v2 ranking awards are actual typed stage and additive ranking amounts. In C cross-week also validates real terminal week and phase match weeks. **The projectors do not consume those sporting result facts directly.** T21-1 uses synthetic post-auth data, not a fresh HTTP/Save proof; persistent receipts schema and code are evidence for the compatibility problem. This is data projection, not evidence that the underlying sport champion is wrong or that actual FAX runner fails.

## FIND-21-001 · P1 · Native career/season/records incompatible with canonical prize-free source

T21-1: canonical Q losers cause Main-only count guard to fail, even count-correct typed canonical ranking awards lack main_points. For Unranked empty awards, career silently misses actual title/appearance instead of preserving results, season overview rejects and signed records rely on it. Old test fixture or legacy read-only report can pass without coverage of actual new canonical v4 Q/MD result schema. Impact: ordinary FAX/ATP product career and season views after new native matches, including true milestones/notification, may be absent or fail. Verify on real saved Q/Main ranked+unranked Edition, follow recovery/fork/as_of and actual UI. Correct projection must consume sporting result/stage/participant identity independently of ranked awards; awards are optional ranking evidence separately, no fabricated points for Unranked. Note explicit caveat M3659.

## FIND-21-002 · P1 · H2H view has outcome count, not actual played H2H

HC deliberately counts named-opponent W/O and shows warning. Honest bounded source report, but M3182 excludes W/O from H2H and career played balance (generic ST already separates W/O). No new sport rule needed: keep optional outcome records separate, H2H win/loss from actually started played matches including RET, no BYE/W/O. Need full Saved current-week native slot history, actual match time and no future data; present legacy-only selected max8 as partial analysis, not total career H2H. As-of date and W52/W61 not tied to string label. No need infer rivalries until correct records exist.

## FIND-21-003 · P1 (PA records scope) · Record catalog operates only on completed-season cumulative metrics

CR reads titles/finals/awarded points at season closure, supports coholders and chain; M4044/4048/3995 need actual match and ranking records at current Saved history, full holder lineage, date scope/tournament dimensions, peak Official points distinct from total awarded. NR has two country metrics and correct paging, not universal scope. Missing earlier history must be unknown, never false zero or world all-time. No claim false sport result as underlying data.

## PROPOSAL-21-001 · vlastní doporučení

Read projections over authenticated native result facts plus separate optional ranking/prize outcomes, indexed actual match identity/clock and provenance so titles, histories, H2H and records use one contract. Cover unranked/ret/WO and cross-week cutoffs, then generalize co-holder event history with selected period and policy tag. Preserve D07 logs, avoid independent redundant mutable stats stores; distinguish season records vs match-time records. Awards and rivalry scoring can wait for pre-alpha mechanical completeness. No approved change to sport.

## Inventura (dílčí)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-21-0001 | 3989 | Automatické statistiky, rekordy a H2H z dokončených výsledků | PARTIAL | PARTIAL | ST HC CR | Ø |
| MA-21-0002 | 3991 | Viewer statistiky odpovídají historickému bodu, bez budoucích zápasů | PARTIAL | PARTIAL | ST HC | Ø |
| MA-21-0003 | 3993 | Live H2H/statistics/records odvozeny ze Saved zápasů, ne nové snapshoty | PARTIAL | PARTIAL | ST HC CR | Ø |
| MA-21-0004 | 3995 | Historický week inclusive pouze dostupná data do konce zvoleného weeku | PARTIAL | PARTIAL | ST HC | Ø |
| MA-21-0005 | 3995 | Aktuální week i dokončené uložené zápasy ještě neuzavřených turnajů | INCORRECT | INCORRECT | ST | Ø |
| MA-21-0006 | 3997 | Odvozená cache není source-of-truth | PARTIAL | PARTIAL | CR §24 | Ø |
| MA-21-0007 | 4001 | Viewer propracované H2H | PARTIAL | PARTIAL | HC | Ø |
| MA-21-0008 | 4001 | Player comparison | PARTIAL | PARTIAL | HC | Ø |
| MA-21-0009 | 4003 | Přesné filtry/surface/rounds/period/importance a comparison scope otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-21-0010 | 4007 | Budoucí rivality jako analytická schopnost | PARTIAL | PARTIAL | R21RV + RV | Ø |
| MA-21-0011 | 4009 | Pracovní směr auto-detekt rivality z historie | NOT IMPLEMENTED | NOT IMPLEMENTED | R21RV + RV | Ø |
| MA-21-0012 | 4009 | Rivalita 2+ či skupina, překrývající se více bez pevného limitu | NOT IMPLEMENTED | NOT IMPLEMENTED | R21RV + RV | Ø |
| MA-21-0013 | 4011 | Group context i individuální H2H, různá intenzita vztahů | NOT IMPLEMENTED | NOT IMPLEMENTED | R21RV + RV | Ø |
| MA-21-0014 | 4011 | Síla/lifecycle, historical existence nemizí | NOT IMPLEMENTED | NOT IMPLEMENTED | R21RV + RV | Ø |
| MA-21-0015 | 4013 | Rivalry Score konkrétní vzorec, škála/vstupy/práh otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-21-0016 | 4015 | Rivalita sama bez přímého výkonového bonusu/samoposilování | PARTIAL | PARTIAL | RV | Ø |
| MA-21-0017 | 4015 | Analytický kontext oddělený od skutečného tlaku/motivace/znalosti/stylu | PARTIAL | PARTIAL | RV §17 | Ø |
| MA-21-0018 | 4017 | Manual Rivalry při chybějících datech, původ/období/context | NOT IMPLEMENTED | NOT IMPLEMENTED | R21RV + RV | Ø |
| MA-21-0019 | 4017 | Manual Rivalry nevymýšlí juniorské výsledky/H2H | PARTIAL | PARTIAL | RV | Ø |
| MA-21-0020 | 4019 | Explicitní Scenario Direction ovlivňuje možnosti, ne záruku, respektuje entry/draw | NOT IMPLEMENTED | NOT IMPLEMENTED | R21RV + §22 | Ø |
| MA-21-0021 | 4019 | Zaručené setkání pouze Future Lock | NOT IMPLEMENTED | NOT IMPLEMENTED | R21RV + §22 | Ø |
| MA-21-0022 | 4019 | Automatic rivalry sama nemanipuluje draw | PARTIAL | PARTIAL | RV §15 | Ø |
| MA-21-0023 | 4021 | Pracovní H2H/Rivalries tree, konečné umístění otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-21-0024 | 4025 | Rekordy v kontextu svět/turnaj/hráč/season/country | PARTIAL | PARTIAL | CR NR | Ø |
| MA-21-0025 | 4029 | Tituly podle kategorie | PARTIAL | PARTIAL | CR CA | Ø |
| MA-21-0026 | 4030 | WC/Finals titles | PARTIAL | PARTIAL | CR §26 | Ø |
| MA-21-0027 | 4033 | Největší upsety | NOT IMPLEMENTED | NOT IMPLEMENTED | R21REC + §22 | Ø |
| MA-21-0028 | 4034 | Nejlepší sezony | PARTIAL | PARTIAL | R21REC + CR | Ø |
| MA-21-0029 | 4035 | Win streaks | NOT IMPLEMENTED | NOT IMPLEMENTED | R21REC + CR | Ø |
| MA-21-0030 | 4036 | Most played/final rivalries | NOT IMPLEMENTED | NOT IMPLEMENTED | R21RV + RV | Ø |
| MA-21-0031 | 4038 | Historické milníky | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0032 | 4040 | PA povinná historie established/tied/broken a holders/co-holders | PARTIAL | PARTIAL | CR | Ø |
| MA-21-0033 | 4040 | Autoritativní výsledky, žádná budoucí data | PARTIAL | PARTIAL | CR ST | Ø |
| MA-21-0034 | 4040 | Jednotná reusable výpočetní vrstva je směr, ne prescription | UNDECIDED | UNDECIDED | M | Ø |
| MA-21-0035 | 4044 | World/country/tournament rekordové scope podle metriky | PARTIAL | PARTIAL | CR NR | Ø |
| MA-21-0036 | 4044 | Nejvíc titulů | PARTIAL | PARTIAL | CR NR | Ø |
| MA-21-0037 | 4044 | Nejvíc finálí | PARTIAL | PARTIAL | CR NR | Ø |
| MA-21-0038 | 4044 | Nejvíc vyhraných zápasů | PARTIAL | PARTIAL | NR | Ø |
| MA-21-0039 | 4044 | Nejdelší vítězná série | NOT IMPLEMENTED | NOT IMPLEMENTED | R21REC + CR | Ø |
| MA-21-0040 | 4044 | Nejmladší/nejstarší champion | NOT IMPLEMENTED | NOT IMPLEMENTED | R21REC + CR | Ø |
| MA-21-0041 | 4044 | Týdny #1 celkem i nepřetržitě | NOT IMPLEMENTED | NOT IMPLEMENTED | R21REC + CR | Ø |
| MA-21-0042 | 4044 | Nejvyšší někdy dosažené ranking points (ne sum awarded) | PARTIAL | PARTIAL | R21REC + CR OR | Ø |
| MA-21-0043 | 4044 | Rozšiřitelný, ne uzavřený katalog rekordů | PARTIAL | PARTIAL | CR NR | Ø |
| MA-21-0044 | 4046 | Pouze skutečně evidovaná historie, ne smyšlené prestart výsledky | PARTIAL | PARTIAL | CA CR | Ø |
| MA-21-0045 | 4046 | Record scope coverage period, missing history není zero/absolute | PARTIAL | PARTIAL | CA CR | Ø |
| MA-21-0046 | 4048 | Current hodnota a všechny shodné holders | PARTIAL | PARTIAL | CR NR | Ø |
| MA-21-0047 | 4048 | Leaderboard dalších players/výkonů | PARTIAL | PARTIAL | CR | Ø |
| MA-21-0048 | 4048 | Shared rank při shodě hodnot nepřednostní player ID | IMPLEMENTED | IMPLEMENTED | CR | Ø |
| MA-21-0049 | 4048 | Historie establishment/tie/break a podklady | PARTIAL | PARTIAL | CR | Ø |
| MA-21-0050 | 4048 | Jednotlivé refresh nevytvářejí novou history událost | IMPLEMENTED | IMPLEMENTED | CR CA | Ø |
| MA-21-0051 | 4050 | Společný výběr all-recorded/season/custom period + kombinovatelné filters | PARTIAL | PARTIAL | CR NR | Ø |
| MA-21-0052 | 4050 | Win streak úplná vs část vybraného období | NOT IMPLEMENTED | NOT IMPLEMENTED | R21REC + CR | Ø |
| MA-21-0053 | 4050 | Bodové records odlišují odlišné rules, ne false sporting comparison | PARTIAL | PARTIAL | R21REC + CR | Ø |
| MA-21-0054 | 4050 | Univerzální normalizovaný rating není schválen | UNDECIDED | UNDECIDED | M | Ø |
| MA-21-0055 | 4052 | Exact definice metrik/edge-status eligibility a compare policies k testování | UNDECIDED | UNDECIDED | M | Ø |
| MA-21-0056 | 4056 | Season player awards existují jako budoucí konfigurace | NOT IMPLEMENTED | NOT IMPLEMENTED | R21AW + AW | Ø |
| MA-21-0057 | 4058 | Samostatný Player of the Year za civilní rok | NOT IMPLEMENTED | NOT IMPLEMENTED | R21AW + AW | Ø |
| MA-21-0058 | 4060 | Názvy/nominace/votes/calculation a přesná history otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-21-0059 | 4066 | Osobní milestones první titul/TOP100/career high | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0060 | 4066 | Rozšiřitelný katalog, source true events a as_of scope | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0061 | 4066 | First recorded title při neúplném prestart, ne smyšlené tituly | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0062 | 4068 | Hráč profil společná timeline důležitých událostí | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0063 | 4068 | Tour entry/rank breakthroughs/title/retirement | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0064 | 4068 | Zranění a návrat v timeline | NOT IMPLEMENTED | NOT IMPLEMENTED | CA | Ø |
| MA-21-0065 | 4068 | Filter detail a klik na podpůrný event/rank/health | PARTIAL | PARTIAL | CA UI | Ø |
| MA-21-0066 | 4068 | Timeline odvozená, ne samostatné události vzniklé prohlížením | IMPLEMENTED | IMPLEMENTED | CA | Ø |
| MA-21-0067 | 4068 | Admin poznámky odlišené od skutečných událostí, nemění AI | NOT IMPLEMENTED | NOT IMPLEMENTED | R21AW + CA §23 | Ø |
| MA-21-0068 | 4070 | Automatický retirement souhrn, trvale profil a rozkliknutí | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0069 | 4070 | Obsah titles, finals, best rank, #1, nejlepší sezona/milníky | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0070 | 4070 | Pouze skutečná data a coverage period | PARTIAL | PARTIAL | CA | Ø |
| MA-21-0071 | 4070 | Retirement nemaže hráče/historii | PARTIAL | PARTIAL | CA §12 | Ø |
| MA-21-0072 | 4070 | Retirement upozornění jen dle follows/importance, ne všem hráčům | PARTIAL | PARTIAL | CA §25 | Ø |
| MA-21-0073 | 4072 | Detail katalogu, significance, nejlepší sezona, layout/performance otevřené | UNDECIDED | UNDECIDED | M | Ø |

Dílčí vzorek 73 ID, 65 účinných, 65 B / 65 C posouzených (R21). M4031/32/37 je upřesněno M4044; existující M3182 a M3659 odkazovány bez druhého ID. Další volné ID MA-21-0074. Pokračovat §26 big competitions a §5/12, poté zbývající.

## R21 · Všech 21 zbývajících zaznamenaných položek

**R21RV.** [B route](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/deferred/ViewerH2HSubroutePage.tsx#L15-L60) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/deferred/ViewerH2HSubroutePage.tsx#L15-L60) projects selected published H2H for Rivalries; most-played/finals show explicit unavailable/required-source notice. P for broad analytical foundation, not automatic detection. Search B/C src/web for rivalry yields route/tests/config, not authoritative auto-detect/group/context/overlap/dated Manual Rivalry resource. N for specific future capabilities, not PA gate. HC selected W/O count (explicit outcome scope) not played H2H; use ST source distinctions, not rename current list as rivalry. §22 MA-22-0105 / 0072 (Direction / Future Lock) canonical future scenario authority missing, same requirement reviewed N here, no new IDs. Actual draw follows authority §15 (doesn't silently use rivalry), no hidden guarantee; generic replay/fork/reconstruction are different.

**R21REC.** [B/C signed records METRICS](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_signed_records.py#L18-L26) actual list player/country × titles/finals/awarded_points, [aggregation L100–156](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_signed_records.py#L100-L156) from closed seasons only, sums awarded_points, doesn't reference max published ranking totals nor policy normalization across time. Native career [C L154–192](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py#L154-L192) already iterates actual ranking snapshots and rank milestones incl points per event, not highest points independent of rank. P for this substrate, P for best season (summaries, no chosen best-season metric) and policy comparability (historical ranking fingerprints preserved but cumulative awarded_points not comparable as sport result). N for largest upset, true win streak and full vs clipped, youngest/oldest champion and #1 week streak/total; raw birth dates and rank history can support them, but no current record read model, not an actual bad ranking week. PA M4044/48 require them, unlike full external Viewer or rivalry future. T21-1 remains important native reader schema mismatch/prize-free titles; no new tests.

**R21AW.** SeasonPointAwardsService is ranking-point award not annual accolade. No independent season player award or civil-year Player of the Year authority found on B/C, N future (details open). §25 R25NOTE no personal note resource, audit reason/note distinct; N admin personal notes and distinct AI semantics as unimplemented contract, not claim notes now modify AI. Career timeline scope excludes medical events, §11 has health facts but no causal output; priority source exact factual milestone stack.

**Physical locators:** M3985 chapter scope→definition of recorded facts vs Run award config 0001–08/0056–58; M4027 list introduction→0025–31/0035–42; M4031/32→0041/0040; M4037→0035/36/38 plus CR/NR established country scopes. Existing ID aliases, no duplicate. 65 recorded E B/C assessed, no new V; semantic denominator partial as cross-chapter duplicate reconciliation remains.
