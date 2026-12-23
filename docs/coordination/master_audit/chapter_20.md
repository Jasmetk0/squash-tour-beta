# §20 · Disciplína a doping (dílčí audit)

[Osnova](chapter_index.md) · [Metodika](README.md) · [§15](chapter_15.md) · [§18](chapter_18.md)

23.12.2026 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. M3973 v72: doping není pre-alpha release gate, běžná disciplína a automatická attention/conflict detection ano. Nepřidávat nové číselné sankce ani externí autoritu.

## Důkazy

- DZ · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/ranking_zero_batch.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/ranking_zero_batch.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/zero_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/zero_history.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/ranking_week_command.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/ranking_week_command.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/official_ranking_transition.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/official_ranking_transition.py), §18 T18-3. Generic explicitní zero decision batch podporuje scope/unique identity/effective target a historickou verzi, active zeros omezují Best N. Native Closing výpočet je ignoruje (0 vs 100 v T18-3), běžná native lifecycle ingestion neověřena. Oddělená correction/přepsání source výsledku není automaticky discipline deduction ledger; start ban, no-show a health exemption jako kompletní authority nedoloženy.
- AT · C [Entry Portfolio](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_portfolio.py#L219-L241), [native_entry_portfolio_slot](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_entry_portfolio_slot.py), §15 frozen PRT. `_attention` rozpozná match collision, still competing, infeasible/unknown travel, timing provisional/main_close/final_commitment. Forced ineligible withdrawals separate. B legacy entry field/validation and commitment (viz §15). To je skutečný pozitivní dílčí proof detekce, nikoli automatická historicky verzovaná sanction authority; `EntryAttention` nemá povahu discipline case, evidence/appeal ani penalty. Žádná doložená specializovaná detekce „podezřelá rychlá prohra a transfer“ s investigation. Native group withdrawal evidence má reason categories vč. no_show/injury, ale sama o sobě neuděluje sankci (viz §16 WO). Explicitní health exemptions a start bans potřebují navázání na source cases. C shared sport AI deterministic functions, ne LLM generování sportovní pravdy. B/C DQ před start i post-start a ABN mezery v typed MatchResult, viz FIND-16-004; jejich ranking/prize outcomes již MA-16-0034–0038, nerozmnožujeme ID za stejné povinnosti.

## FIND-20-001 · P1 (pre-alpha) · Detekce konfliktního vstupu není uzavřený disciplinární proces

C frozen Entry Portfolio poskytuje attention a timing, generic ranking přijímá explicitní zero versions, nativní Closing zero ignoruje (T18-3). Není doložená společná policy volící sanction podle cause/timing a prokázaného health exemption, ani nezávislé penalty za různé skutečné případy při zachování original match/entry history. Engine musí běžný jasný konflikt sám vyřešit v rozhodnutém scope, ale může předat nejednoznačnou příčinu Adminovi. Neodpovídáme předčasně na otevřenou otázku konkrétní výše/stupňů. Doping a podrobné důkazní standardy odloženy; nejsou blocker.

**PROPOSAL-20-001 · vlastní doporučení:** společný Run-local, season-versioned discipline evidence & decision ledger, odlišit attention od offence od sankce/účinku; vedle zero jako samostatný efekt body deduction/forfeit nebo eligibility block podle skutečně schválené policy. Importovat do nové native ranking/lifecycle cesty, ne povinně zachránit starý engine. Ověřit entry collision vs omluvený zdravím, genuine no-show, late quick resolution a dvě samostatná provinění, expiry i Season Closing. Neimplementovat doping nebo svévolné numerické tresty. Pouze architektonický návrh.

## Inventura (dílčí)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-20-0001 | 3955 | Discipline/doping policy konkrétního Runu | PARTIAL | PARTIAL | DZ AT | Ø |
| MA-20-0002 | 3959 | Disciplinární tresty, start bans a suspendace | PARTIAL | PARTIAL | DZ | Ø |
| MA-20-0003 | 3961 | Pozdní entry conflict / wrongful late WD / no-show může odečet/Disciplinary Zero nebo combination | PARTIAL | PARTIAL | DZ AT | Ø |
| MA-20-0004 | 3961 | Nezávislé skládání více samostatných provinění | PARTIAL | PARTIAL | DZ | Ø |
| MA-20-0005 | 3961 | Přesné sankce/částky/délky X otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-20-0006 | 3965 | Start injured/ill či pozdější disclosure sama není discipline case | PARTIAL | PARTIAL | AT | Ø |
| MA-20-0007 | 3965 | Základ jen health a sport effects | PARTIAL | PARTIAL | AT §11 | Ø |
| MA-20-0008 | 3965 | Podvod/tanking/safety/nonpublic health misuse pozdější vrstva | UNDECIDED | UNDECIDED | M | Ø |
| MA-20-0009 | 3969 | Důvody, sazby, effective/expiry, evidence, appeal a public historické zobrazení otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-20-0010 | 3971 | Automatické rozpoznání entry commitment konfliktů | PARTIAL | PARTIAL | AT | Ø |
| MA-20-0011 | 3971 | Automatické vyšetření relevantních suspicious průběhů | NOT IMPLEMENTED | NOT IMPLEMENTED | AT | Ø |
| MA-20-0012 | 3971 | Běžný známý případ uložená policy, reason/result záznam | PARTIAL | PARTIAL | AT DZ | Ø |
| MA-20-0013 | 3971 | Nejednoznačný/nepokrytý případ může žádat Admin decision | PARTIAL | PARTIAL | AT | Ø |
| MA-20-0014 | 3971 | Preferovaný samostatný běh bez každé ruční potvrzovací drobnosti | PARTIAL | PARTIAL | AT §17 | Ø |
| MA-20-0015 | 3971 | Rychlé resolution, suspicious rapid loss/transfers a serious no-show odlišné | PARTIAL | PARTIAL | AT | Ø |
| MA-20-0016 | 3971 | Run/season jiné historicky uložené sanction policies | PARTIAL | PARTIAL | R20POL + DZ AT | Ø |
| MA-20-0017 | 3971 | Engine AI deterministický model, ne externí LLM svévolně měnící výsledky | IMPLEMENTED | IMPLEMENTED | AT §17 | Ø |
| MA-20-0018 | 3973 | Doping není release gate PA, běžná disciplína zůstává | UNDECIDED | UNDECIDED | M | Ø |
| MA-20-0019 | 3977 | Budoucí dopingové případy a následné tresty | NOT IMPLEMENTED | NOT IMPLEMENTED | R20POL + M | Ø |
| MA-20-0020 | 3979 | Generace, typ, evidence, annulment, prize reclaim/rank/public detail otevřené | UNDECIDED | UNDECIDED | M | Ø |

M3963/3967 odkazují na existující M2957 §15 a M3193–3197 §16, bez duplicitních ID. Zdravotní a sportovní důsledky podrobně §11/16.

Dílčí vzorek 20 ID, 15 účinných, 15 B / 15 C posouzených (R20). Další volné ID MA-20-0021. Zbývá rozdělit složené položky a U; scope podle release gate.

## R20POL · Poslední 2 evidované U a aliasy

[Zero history B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/zero_history.py#L11-L45) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/zero_history.py#L11-L45) actual immutable version of concrete zero decision per effective week, requires same run/branch/zero/player/effective identity. To je historická verze jednotlivého rozhodnutí, ani explicitní reason/case v C entry attention nenahrazuje obecnou per-run/per-season sanction tariff policy. P 0016, zejména §18 Closing ignoruje active zero T18-3. Doping explicitně odložen (M3973), N pro budoucí ability 0019, nikoli PA blocker. Žádné skutečné doping cases nezavádíme. M3963 již MA-15-0213 (N) + §13 eligibility, M3967 již MA-16-0033/34/37/38 (sportovní výsledek po startu, oddělená policy, prestart zero), §18 i §19 payout; ne nové ID. Všech 15 evidovaných E posouzeno. Prioritou automatický ordinary conflict/late WD/no-show case s health exemption a immutable effect do native rankingu/lifecycle, ne další punishment tabulka ani doping. Žádný nový test/V.
