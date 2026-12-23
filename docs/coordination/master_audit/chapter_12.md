# §12 · Věk, stárnutí a retirement (dílčí audit)
[Osnova](chapter_index.md) · [Metodika](README.md) · [§9](chapter_09.md) · [§10](chapter_10.md) · [§18](chapter_18.md)

23.12.2026 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. M2136–2191. 45 ID, 41 účinných, 41 B / 41 C posouzených (R12). Player career retirement odlišit od match RET (§16). Kalibrace AI retirement/comeback je otevřená, existence lifecycle stavů a eligibility jsou rozhodnuté. §9 Turn Pro a §10 birth identity neopakujeme.

## Evidence

- L · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/lifecycle.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/lifecycle.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_lifecycle.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_prospect_birth.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_prospect_birth.py). Immutable PlayerLifecyclePolicy automatic_retirement_age16–120, default46 v legacy snapshot; source frozen policy. Legacy identity active/retired, retirement effective week, advance birthday v birth_year_week; starší schema může mít younger retired v DTO, ale neznamená validní mutation workflow. Native CalendarTourLifecycleState v3 (v4 intake subclass) **validuje retired iff age>=policy threshold**, status enum pouze active/retired. advance_calendar_lifecycle pravý Run calendar, consecutive, compatible horizon extension, recompute actual age, retained historic dates, retirement at age threshold. Native initial population < retirement age; Turn Pro separate v87 authority, no pre-professional application creates entry. M2138 říká configurable policy, comeback settings v policy chybí. Žádný v3/v4 event pro voluntary retirement, inactive or comeback. Tento rozpor není jen nedostatek testů. §9 již stavy pre-pro/pro řešil; ty nejsou totéž co status active/inactive/retired.
- E · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_native_competition.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_native_competition.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py). Week Transition spočte lifecycle, ages, retired IDs, ranking, připraví uloženou authority. Rejected retired-age new application a native projections hráče status retired výslovně odmítají; professional roster dle actual Turn Pro, ranking entry následující weekly publication dle §18. V C nový cross-week Q/Main umožňuje uzamknout field před birthday, část zápasů po retirement; statický guard vyřadí hráče ze samotného match context, ale dosud neprokázaná automatická oprava field/feeder/W/O bez zaseknutí. **Není potvrzen end-to-end deadlock**: nutno ověřit cílený saved boundary. V novější C automatic_entry_plan existuje player_inactive reason; to samo nedokládá skutečný lifecycle Inactive enum nebo re-entry case. Legacy separátní paths nejsou moderním workaroundem. 
- R · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/calendar_official.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/calendar_official.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/official.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/official.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_native_ranking_bridge.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_native_ranking_bridge.py). Ranking kernel roster retains entered retired identities but excludes them from classified rows, dates from publication and validity unchanged, eligibility requires Tour entry before week, expired results filtered Best N; zero-point active entrant stays classified. T2 toggles retired Boolean explicitly on synthetic ranking input, **not actual supported lifecycle mutation**. Native bridge validates previous publication ownership, replays birth/entry and result fingerprints, preserves all supplied source result fingerprints incl. expired. Native current lifecycle producer supplies true retired ids. §18 active Disciplinary Zero season closing issue separate; do not infer graduation/comeback from helper alone.
- H · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_player_career.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/saved_player_match_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_player_match_history.py). Career retirement marker and summary via earliest transition whose retired list contains ID, date/evidence visible after Saved as_of, no delete sports result intended. Actual new canonical award schemas read-side failures T21-1: not verified retirement career history for canonical Q/MD and Unranked. Detailed no-match-since visuals not audited. Once transition retire list contains player, career summary assumes terminal career, not comeback.
- A · Current age retire hard-rule is implemented. No probabilistic voluntary retirement model in native lifecycle, so active status continues regardless of performance/crisis until age/other explicit available constraints. Provisional factors in M2182 not final formula, do not claim exact AI calibration absent because a name wasn't found. Long FAX run D06 proves some actual seasons but not 25/50-season population, rare active 45 or voluntary retirements. No mass rerun. Existing tests/domain/test_calendar_tour_lifecycle.py includes W52/61/80 birthday and age retirement; tests/domain/test_turn_pro_lifecycle.py covers legacy vs v87 policy and actual entry; tests/domain/test_calendar_official_ranking.py contains expiry & Best N. Not counted as new executions.

### T12-1 · Native status rejects both voluntary retirement and Inactive

Python 3.12 component counterfactual on both pins, no actual Run storage or Admin edit. Source calendar_lifecycle blob 9e994657d8775f7908d5aefbe37eaea7fba0ca20 B=C, lifecycle blob 4ca315d751ea741ae601d9c03eb729ff8c4f83b7 B=C. W52 start2030, policy 46 v87, two players A birth2000 W1 (age30), B birth1984 W2 (age45 at W1). Actual advance W1→W2 yields A30 active, B46 retired. Serialize valid state, independently change one lifecycle status and retirement date and run strict model_validate_json, not model_copy which bypasses validation.

| Counterfactual at W2, B=C | Outcome |
|---|---|
| A30 retired with effective W2 | reject Native lifecycle age/status differs from birth identity and stored policy |
| A30 inactive | reject Input should be 'active' or 'retired' |
| B46 active (no retirement date) | reject Native lifecycle age/status differs from birth identity and stored policy |

Positive age and mandatory retirement, rejected statuses demonstrate native impossibility of approved earlier retirement and temporary inactive state, not just missing UI. Auto retirement permanence at same stored policy is correct.

### T12-2 · Ranking kernel supports correct expiry when caller can represent retirement/comeback

B calendar_official blob 8032358559af4c5e51934923a328cbf64bdf499a, C cd2cd9d33af56e35122c113e3b6927e0ba3f633b. Synthetic calendar W52, Tour entry W1, Best1, old result100 completedW1/publicationW2 validity3, new70 completedW2/publicationW3 validity5. Source filtered to actually published by each target; first exploratory probe incorrectly passed a future award to W2, kernel rejected with future leakage guard; corrected (no test pass counted for rejected attempt). Consecutive snapshots with same actual receipts and manual retired flag:

| Week | Flag | Classified/points |
|---|---|---|
| W2 | false | A 100 old |
| W3 | true | no row |
| W4 | false | A 100 old |
| W5–7 | false | A 70 new; old expired |
| W8 | false | A 0, no counted results |

Same B/C. Confirms ranking-level behavior under eligible roster input: return at W4 still Best1, no reinstate expired award, zero remains. **Does not prove native comeback**: T1 rejects even the preceding younger retirement state. Real lifecycle event + persisted historical evidence and actual entry/retirement return flow remains absent.

## FIND-12-001 · P1 · Native career lifecycle currently only age-triggered retirement, no Inactive/comeback

M2156–2178 actually decided states and return mechanics are not expressible in canonical native state (T12-1). This affects multi-season playability, roster sustainability and ranking/entry/history. Ranking kernel is already capable of intended Best N persistence across Boolean retired changes (T12-2), so avoid rebuilding it. Exact retirement AI probabilities are not yet approved, cannot invent them. Distinguish inactive (still classified, may return on valid application/definitive WC) from retired (not classified, voluntary possible return; mandatory never). Tour entry v87 separate pro event, reactivation for existing Tour player is not a new Tour entry or ranking tie token.

## FIND-12-002 · P1 · Verifikovat birthday během uzamčeného víceweekového turnaje

Native projection rejects retired player, C genuine cross-week Q/MD and slot-ledger supported. Need focused integrated witness: eligible at entry/lock, automatic retirement at intermediate Week Transition, unable to play subsequent slot, valid withdrawal/replacement or W/O as general authority requires, result history/ranking/Save/restart still consistent. No existing actual failure claimed; M2144/2148 and §15/16 contract intersection. No repeat full seasons for this purpose.

## PROPOSAL-12-001 · Návrh auditora, ne rozhodnutí

One Run-owned persisted lifecycle event ledger with event reason/provenance/effective position, stable original Tour-entry identity, active/inactive/voluntary-retired/automatic-retired distinct states. Keep automatic mandatory retirement terminal, validate voluntary return and eligibility without erasing awards, legacy snapshots immutable. Let Admin perform approved voluntary transitions first, then integrate player AI after acceptance of calibration. Couple to general entry+locked draw/withdrawal and authoritative ranking, not parallel special retirement-only ranking. Test narrow chronological boundary: retirement/temporary inactivity/return with valid and expired results, prior snapshots, entry cutoff, replay/fork. Cost = explicit event schema and cross-phase integration, not new sport policy. 

## Ledger

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-12-0001 | 2138 | Player Lifecycle Policy Run-local automatic retirement age, ne globální hard-coded 46. | IMPLEMENTED | IMPLEMENTED | L | NOT YET AUDITED |
| MA-12-0002 | 2138 | Official FAX default automatic retirement age 46. | IMPLEMENTED | IMPLEMENTED | L | NOT YET AUDITED |
| MA-12-0003 | 2138 | Návratová pravidla a pravděpodobnosti Run-config. | NOT IMPLEMENTED | NOT IMPLEMENTED | L | NOT YET AUDITED |
| MA-12-0004 | 2142 | Zestárnutí ve vlastním birth_year_week (ne na konci sezony). | IMPLEMENTED | IMPLEMENTED | L,§10 | NOT YET AUDITED |
| MA-12-0005 | 2144 | Birthday age effective v Week Transition při otevření weeku. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T1 | NOT YET AUDITED |
| MA-12-0006 | 2144 | Nový věk platí pro první sloty otevřeného weeku. | PARTIAL | PARTIAL | L,E | NOT YET AUDITED |
| MA-12-0007 | 2148 | Automatic retirement při dosažení policy age v birth_year_week. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T1 | NOT YET AUDITED |
| MA-12-0008 | 2150 | Default 45 maximální aktivní věk. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T1 | NOT YET AUDITED |
| MA-12-0009 | 2150 | Hráč aktivní až do 45 má být velmi vzácný. | PARTIAL | PARTIAL | L,A | NOT YET AUDITED |
| MA-12-0010 | 2152 | Politika může být později výslovně změněna bez přepisu historie. | PARTIAL | PARTIAL | L | NOT YET AUDITED |
| MA-12-0011 | 2156 | Dobrovolně retired před 46 se může vrátit. | NOT IMPLEMENTED | NOT IMPLEMENTED | T1 | NOT YET AUDITED |
| MA-12-0012 | 2158 | Simulace může výjimečně vyvolat comeback. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,T1 | NOT YET AUDITED |
| MA-12-0013 | 2158 | Admin může provést comeback ručně. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,T1 | NOT YET AUDITED |
| MA-12-0014 | 2160 | Po automatic retirement při threshold není comeback. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T1 | NOT YET AUDITED |
| MA-12-0015 | 2162 | Dobrovolně retired hráč chybí v Official ranking. | PARTIAL | PARTIAL | R,T2 | NOT YET AUDITED |
| MA-12-0016 | 2162 | Jednotlivé výsledky retired hráče zůstávají uloženy. | PARTIAL | PARTIAL | R,H | NOT YET AUDITED |
| MA-12-0017 | 2162 | V retirement výsledky stárnou a expirují původním clockem. | PARTIAL | PARTIAL | R,T2 | NOT YET AUDITED |
| MA-12-0018 | 2164 | Po comebacku jen dosud platné výsledky v aktuálním Best N. | PARTIAL | PARTIAL | T2 | NOT YET AUDITED |
| MA-12-0019 | 2164 | Expirující výsledky se při comebacku nikdy neobnoví. | PARTIAL | PARTIAL | T2 | NOT YET AUDITED |
| MA-12-0020 | 2166 | Přesné načasování comeback uvnitř weeku, entry vazba a AI pravděpodobnost otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-12-0021 | 2170 | Inactive a retired jsou odlišné lifecycle stavy. | INCORRECT | INCORRECT | L,T1 | NOT YET AUDITED |
| MA-12-0022 | 2170 | Dočasné opuštění Tour bez konce kariéry a návrat. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,T1 | NOT YET AUDITED |
| MA-12-0023 | 2172 | Již Tour-entered Inactive hráč zůstává v MSA rankingu. | PARTIAL | PARTIAL | R,T2 | NOT YET AUDITED |
| MA-12-0024 | 2172 | Tour-entered zůstává i s 0 body, dokud není retired. | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T2 | NOT YET AUDITED |
| MA-12-0025 | 2174 | Po dlouhé době bez zápasu nevzniká automaticky Inactive. | IMPLEMENTED | IMPLEMENTED | L | NOT YET AUDITED |
| MA-12-0026 | 2174 | Inactive vzniká z rozhodnutí AI nebo výslovné ruční změny Adminu. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,T1 | NOT YET AUDITED |
| MA-12-0027 | 2176 | Doba od posledního zápasu historický údaj, nemění status. | PARTIAL | PARTIAL | H,L | NOT YET AUDITED |
| MA-12-0028 | 2176 | Dlouhá neaktivita může být vizuálně zvýrazněná v Admin/Viewer (volitelné). | NOT IMPLEMENTED | NOT IMPLEMENTED | R12L + H | NOT YET AUDITED |
| MA-12-0029 | 2178 | Inactive se reaktivuje okamžitě první platnou MSA application. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,E | NOT YET AUDITED |
| MA-12-0030 | 2178 | Inactive se reaktivuje okamžitě definitivním valid WC field assignment. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,E | NOT YET AUDITED |
| MA-12-0031 | 2178 | WC návrat nevyžaduje samostatné přijetí WC. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,E | NOT YET AUDITED |
| MA-12-0032 | 2178 | Reaktivace při platné application i když se nevejde přes cut. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,E | NOT YET AUDITED |
| MA-12-0033 | 2180 | Dobrovolné retirement možné v libovolném weeku. | NOT IMPLEMENTED | NOT IMPLEMENTED | L,T1 | NOT YET AUDITED |
| MA-12-0034 | 2180 | Častější po sezoně pouze očekávání, ne číselné pravidlo. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-12-0035 | 2182 | Prozatímní směr: retirement AI víc než jedno věkové % nebo izolovaný hod. | NOT IMPLEMENTED | NOT IMPLEMENTED | R12L + A | NOT YET AUDITED |
| MA-12-0036 | 2182 | AI kombinuje věk/zdraví/performance trend/ambice/osobnost a očekávání. | NOT IMPLEMENTED | NOT IMPLEMENTED | R12L + A | NOT YET AUDITED |
| MA-12-0037 | 2182 | AI zohledňuje neaktivitu, injury, úspěchy, neúspěchy, cíle, comeback form. | NOT IMPLEMENTED | NOT IMPLEMENTED | R12L + A | NOT YET AUDITED |
| MA-12-0038 | 2182 | Částečně stochastic, různé branche mohou rozhodnout jinak (prozatímní). | NOT IMPLEMENTED | NOT IMPLEMENTED | R12L + A | NOT YET AUDITED |
| MA-12-0039 | 2182 | Hlavní review po sezoně, mimořádný event kterýkoli week (prozatímní). | NOT IMPLEMENTED | NOT IMPLEMENTED | R12L + A | NOT YET AUDITED |
| MA-12-0040 | 2184 | Slabý směr: AI porovná active/inactive/retired, temporary vs long-term crisis. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-12-0041 | 2186 | Konkrétní důvody, pravděpodobnosti a AI calibration odloženy. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-12-0042 | 2190 | Bez hráčských licencí v lifecycle/Turn Pro/ranking/entry. | IMPLEMENTED | IMPLEMENTED | L,E,R | NOT YET AUDITED |
| MA-12-0043 | 2190 | Tour/turnaj/ranking eligibility z lifecycle, Tour entry, age, sanctions a specifických pravidel. | PARTIAL | PARTIAL | L,R,E,§18,§20 | NOT YET AUDITED |
| MA-12-0044 | 2190 | Comeback nevyžaduje získat či obnovit licenci (neimplementovaný comeback). | PARTIAL | PARTIAL | R12L + L | NOT YET AUDITED |
| MA-12-0045 | 2190 | Turn Pro v87 samostatný lifecycle event, nikoli licence (viz §9). | IMPLEMENTED | IMPLEMENTED | L,E | NOT YET AUDITED |

## R12 · Došetření všech 7 zbývajících zaznamenaných položek

L/T12-1 již skutečně odmítl native `inactive` i early voluntary retired a potvrdil age 46; §6 calendar effective birthday. Career history H má poslední dostupné source výsledky a terminální retired marker, [C profile](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py#L195-L235) tvoří retirement event z prvního transition; stock Admin/Viewer profil bez explicitního zvýraznění dlouhé absence. N 0028 pro volitelný UI cíl, ne blocker. [B lifecycle](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_lifecycle.py#L224-L286) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py#L224-L286) native age transition a profesionální entry, ne samostatné career willingness, trend/health/ambition, exceptional anytime nebo post-season review. §11 R11POT a §9 turn-pro hazard jsou jiné mechanismy; stochastic week RNG neznamená random voluntary retire. N 0035–39 jako nezavedený provisional směr, nikoli tvrzení, že produkt používá konkrétní zakázaný náhodný hod. 0044 P: absence licencí v existující authority (0042 I), ale comeback vůbec není realizován, nevydávat za ověřený licence-free comeback. T12-2 ranking kernel přesně expiroval staré body, nedokazuje skutečný comeback. Prioritně doplnit časově verzovaný stav active/inactive/voluntary-retired/mandatory-retired a pouze potom řídit entry/comeback a kalibrovat pravděpodobnosti; při dalších cílených testech zahrnout 46th birthday v rámci cross-week lock, nikoliv širokou sezonu, a ověřit, že expirace se neobnoví. Všech 41 evidovaných E posouzeno B/C, physical locators hotové, semantic partial jmenovatel nepřeklasifikován. Žádné nové testy ani V.
