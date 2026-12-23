# §17 · Simulační model a rozsahy (první dílčí dávka)

[Osnova](chapter_index.md) · [Metodika](README.md) · [§16](chapter_16.md) · [§15](chapter_15.md) · [Pre-alpha](prealpha_playability.md)

23. 12. 2026 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. Výřez M3280–3466 (§17.1–17.6.2), navazuje sportovní causal model §17.7–17.8 a další oddíly. D05: nové kariéry nativně Gen II; D07: kompletní historie. Nezaměnit interní FAX runner (plná sezona doložena odděleně) s běžným product Full Simulation a legacy SQLite authoritative driver. Nepovažovat každý recovery checkpoint za hotový plně automatický režim.

## Důkazy

- GS · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_global_slot_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_global_slot_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_global_slots.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_global_slots.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_fork_runtime_reducer.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_fork_runtime_reducer.py). `_selected_matches` default první remaining slot match, výslovný match_id z téhož slotu; `accept_slot` zvaliduje selected Health a player collision, vypočítá z frozen slot inputs, sloučí výsledky deterministicky a uzavře pouze celý resolved slot. Konflikt jiné nezávislé unselected události neblokuje konkrétní zvolený zápas, pokud ji slot materialization již umí reprezentovat. Úplná scope matice (entry/rank/schedule invalid) a UI selectable neprokázány. C přidává performance fast paths, zachovává frozen inputs. Viz §6 a §13, #2292 odděleně.
- DR · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py), `simulate_next_match/slot/match_day/round/tournament/week/season/full_simulation`, preview/retarget/control/history. Široká obecná autorita existuje; nativní driver NF je samostatný. Nepřenášet automaticky legacy funkce na nativní FAX/ATP. `AuthoritativeFullSimulationRetargetCommand` podporuje relativní weeks/seasons a precise target pro generic, ne prokázaný native retarget.
- NF · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_full_simulation.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_full_simulation.py); shodný blob B/C. `NativeFullSimulationDriver.plan`, `_plan_step`, `_simulate_prepared_step`, `_simulate_full_path`, `control_full_simulation_in_session`. Explicitně Saved review, target open week nebo saved final closure; plán vytvoří max jeden sporting child, zkontroluje pending entry/result/tie/season closure, a po child vyžaduje manual Save. V Prepared path read transaction → DataVersion/HEAD/draft/lease validation → BEGIN IMMEDIATE install a append parent child společně, fallback přímá úplná cesta se samostatnou reconciliation. V C některé vnější guardy odlišné, ale planner stejný. Native target_week ve frozen command: validate_native_parent kontroluje effective_target_week jako jeho přesnou hodnotu; samostatnou nativní retarget autoritu jsme nedoložili. Viz FIND-17-001/002.
- LV · §16 LV a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py), `simulate_next_rally`, `_simulate_live_range`, return point, restore alternative, `simulate_game/rest_of_match`; generic live persisted checkpoint. Nativní calendar global slots přijímají whole played match; kód §16 prokazuje jiný persistence kontrakt, ne native rally-level interactive controls. Read-only step/replay již evidovány §16, neopakujeme ID.
- TK · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/full_simulation_tasks.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/full_simulation_tasks.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/full_simulation_invocation_lease.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/full_simulation_invocation_lease.py), DR/NF, [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/FullSimulationTasksNative.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FullSimulationTasksNative.tsx), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/GlobalSimulationTaskCenterPage.tsx) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/GlobalSimulationTaskCenterPage.tsx). Worker lease/single ownership, server task heartbeat/state, native explicit controls pause/resume/stop, terminal summary, closure review, reconnect. Browser není výpočetní proces. `_run_leased` ukončuje na boundary/recovery a při storage fault hlásí potřebu explicitní recovery; nezaručuje okamžité uložené mid-rally CPU continuation. `AuthoritativeFullSimulationControlCommand` jen tři akce, nikoli odlišná immediate pause. Native pause/stop se kontrolují na transakční hranici, ne nutně po jednom zápase při bulk global slot. Windows tray/browser UX rozlišit podle 27.23, netestováno. Jedna lease scope je technická ochrana; neprokazuje plnou branch-local lock matici nebo import/export TaskCenter.
- DET · §3 a §16 T1, §6, §13 (převzaté přesně omezené důkazy #2292 a #2391); `child_id/child_seed` v NF váže celý frozen parent a index, `authenticate_children` porovnává skutečný request a result. GS frozen slot a canonical sort. Legacy match input snapshot a exact hash logs, saved external operations idempotent. Interní runner #2391 dvě varianty 1201/1201 exact replay nejsou native product Full Simulation proof. #2375 cross-platform mismatch zůstává samostatný technický track, M3390 neprohlašuje stejný seed napříč platformou za automatickou garanci. P0 zachovat spolehlivost a neopravovat změnou pravidel.
- CB · Candidate Branches obecné budoucí plánování podle M3432–3443, současná PA jedna autoritativní Run simulace a Lab batch zvlášť. Z existence vnitřních multiprocessing workerů v GS nelze vyvodit Candidate Branch scheduler, Auto/Sequential/Lockstep.
- IV · §15 PRT a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py) `AuthoritativeExplicitEntryDecisionReview` / `AuthoritativeExplicitEntryDecisionSlotCommand` frozen decision context, operator/reason; native full driver umí zastavit kvůli tie, entry/result review. Tyto konkrétní workflow nejsou kompletní Intervene režim s uloženými AI options/filters/pause policy. C entry portfolio vykazuje skutečně zvažované alternativy a frozen decisions; kvalita vysvětlení, probability calibration, mode equivalence a manual effort/gameplan override zatím neprokázány. Neoznačujeme je za chybějící pouze na základě grep.
- LAB · Samostatné Test Lab služby a routes existují, §17 Lab parity a Run→Lab copy konkrétních pending situations zatím nedoloženy. Viz budoucí §27; neodvozovat běžný Run UX z Labu.
- UI · Typed APIs, native task panel a statický source nejsou náhradou skutečného browser průchodu, hlavní hratelnost před polish.

### T17-1 · izolovaný dispatch nativního Full Simulation (nová sonda)

Python 3.12. Ověřen `native_full_simulation.py` B/C i kopie shodný blob `c6a0c09d4cff8c97ffa6ba726378fad8c8ab0570`; `calendar_tour_service.py` B `57dc45e17c16d03e49af435e78bc2963540b6dda`, C `690c20f94b126b6e753c83333cc9daeb8c69d997`. Volán přesný `NativeFullSimulationDriver(None)._plan_step` s typed NativeFullSimulationCommand (root seed 71, výchozí S1W4, target S1W5 na W52/O1) a skutečně validovaným `CalendarTourEdition` v1, v2, v4 (8 entrants, Unranked, notice W3, play W4). Syntetický **post-auth** context: jedna due Edition s draw označeným jako present, bez výsledku, žádné receipts, čistý Saved, pending parent, bez pending child. Nejde o autentizovanou kariérní DB, nepoužita mock výměna samotné decision funkce. Porovnán stejný context s saved=False. Cílem otestovat pouze dispatch, nikoli simulaci sportovního pole.

| Edition | B (saved=True) | C (saved=True) | saved=False oba |
|---|---|---|---|
| v1 | child play audit-event | totéž | native_manual_save_required |
| v2 | child next-slot, edition_id=None | totéž | native_manual_save_required |
| v4 | child play audit-event | totéž | native_manual_save_required |

Všechny tři child volby měly stejný deterministický seed 145374181900022 v tomto totožném parent/index fixture. Z toho neodvozujeme sportovní ekvivalenci v4 a v1.

## FIND-17-001 · P1 / potenciální integrační blocker · v4 canonical Q/Main není směrován na Next Slot v plánu Full Simulation

T17-1, `native_full_simulation._plan_step` podmínka obsahuje pouze v2/v3. Běžný `CalendarTourService` validátor explicitně odmítá Play pro v2/v3/v4 („Use Next Slot / Next Match for a shared-slot Edition“) a u canonical binding dovolí jen nezávislou confirmation nebo globální slot action. Root/Fork cesty nejsou totožné: fork reducer Next Slot používá správný global slot service; historická Play cesta volá `play_native_tournament` (4/8 entrants z Main player IDs, nikoli kompletní canonical Q/Main slot workflow). Viz [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_fork_runtime_reducer.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_fork_runtime_reducer.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_native_competition.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_native_competition.py). **Pozorování je skutečný izolovaný dispatch + statická downstream analýza, ne fresh E2E v4 Full Simulation failure na uloženém FAX Runu.** Nové v4 edice jsou pro Q/Main zásadní; testy #2292 Next Slot/Match nejsou tento parent driver. Ověřit na platné v4 Q/Main Saved kariéře a v native fork, včetně cross-week, pending/unannounced souběžné edice, exact no-anchor Replay. Do auditované větve nic neopravujeme.

## FIND-17-002 · P1 · Praktický Full Simulation ve standardním Adminu je stále ruční orchestrátor

NF review flag `manual_save_required_after_each_sporting_child=True` a `season_transition_requires_separate_review=True`. Po každém sporting child vrací native_manual_save_required; při nesaved odmítne další child, Entry/Draw a result confirmation vyžadují zásah, sezonní a final closure mají vlastní explicitní review. [Existující C test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_native_full_simulation_tasks.py#L185-L245) dokonce iteruje explicitní Save / approve_draw / confirm-result / season-approval; test nebyl znovu spuštěn. Long FAX runner může obejít ruční UX orchestraci samostatnou kontrolovanou cestou, proto není evidence skutečně autonomní product full simulation. Vlastní lifecycle evidence už zajišťuje bezpečné hranice; tato mezera není výzva obejít guardy, je to integrační cíl. Schválený §8/§27 odděluje Recovery Draft od ručního Save. Současný krátký test nepředpokládá, že je dovoleno auto-publikovat Viewer.

**PROPOSAL-17-001 · vlastní doporučení:** nejvyšší priorita pro hratelnost je jedna nativní pipeline, která přebírá *aktuálně platné* vstupy a umí bezpečně pokračovat po každém kauzálním batchi do pracovní/recovery větve, zastaví jen skutečně nevyřešené závislosti a explicitně zvolené intervence. Save/publikaci neautomatizovat v rozporu s Masterem, namísto toho používat oddělenou trvalou recovery/working authority. Zvlášť v4 routing a scope matici ověřit na jednom reálném FAX pre-alpha Runu a malém ATP scénáři. U většího workloadu musí pause/stop hranice odpovídat slíbenému UX, ne technicky zaměnit bulk slot commit za okamžitý mid-rally suspend.

**PROPOSAL-17-002 · vlastní doporučení:** Neoživovat kompletní Candidate Branch scheduler nebo plný kosmetický digest před tímto sportovním průchodem. Jeden autoritativní engine, snapshot/decision receipts jako zdroj pravdivého explain a Lab copy. V budoucnu derivovat relativní skóre ze skutečného rozhodnutí, ne generovat procenta zpětně. Tyto návrhy nejsou nové schválené mechaniky.

## Inventura (první dílčí dávka §17.1–17.6.2)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-17-0001 | 3282 | Simulace právě účinných Run policy a historické konfigurace | PARTIAL | PARTIAL | NF GS §16 | Ø |
| MA-17-0002 | 3288 | Next Match jako běžný Admin rozsah | PARTIAL | PARTIAL | GS DR | Ø |
| MA-17-0003 | 3289 | Next Slot jako běžný Admin rozsah | PARTIAL | PARTIAL | GS DR | Ø |
| MA-17-0004 | 3290 | Next Round | PARTIAL | PARTIAL | DR | Ø |
| MA-17-0005 | 3291 | Next Tournament | PARTIAL | PARTIAL | DR NF | Ø |
| MA-17-0006 | 3292 | Next Week | PARTIAL | PARTIAL | DR NF | Ø |
| MA-17-0007 | 3293 | Next Season | PARTIAL | PARTIAL | DR NF | Ø |
| MA-17-0008 | 3294 | Full Simulation | PARTIAL | PARTIAL | NF DR | Ø |
| MA-17-0009 | 3295–3298 | Další předvolby/custom přesný katalog otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0010 | 3300 | Next Slot jen nejbližší neuzavřený slot | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-17-0011 | 3300 | Dokončení pouze zbývajících událostí po vybraných zápasech | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-17-0012 | 3300 | Slot uzavřen po validním dokončení | PARTIAL | PARTIAL | GS | Ø |
| MA-17-0013 | 3302 | Next Match default první unresolved ve stabilním technickém pořadí | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-17-0014 | 3302 | Rozbalovací nabídka selectable unresolved v globálním slotu | PARTIAL | PARTIAL | GS UI | Ø |
| MA-17-0015 | 3302 | Vybrat konkrétní nezablokovaný zápas | IMPLEMENTED | IMPLEMENTED | GS | Ø |
| MA-17-0016 | 3302 | Pořadí nezávislých zápasů nemění společné vstupy/pravděpodobnosti | PARTIAL | PARTIAL | GS DET §6 | Ø |
| MA-17-0017 | 3302 | Nesmí přeskočit nesplněné dependency | PARTIAL | PARTIAL | GS | Ø |
| MA-17-0018 | 3302 | Detail pořadí/layout odložený | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0019 | 3304 | Bez jednoho globálního Start Run, operace podle vlastních vstupů | PARTIAL | PARTIAL | §1 NF DR | Ø |
| MA-17-0020 | 3304 | Samostatný zápas prvních hráčů ještě bez celé kariéry | PARTIAL | PARTIAL | §1 T1 | Ø |
| MA-17-0021 | 3306 | Hierarchická matice scope a skutečných závislostí | PARTIAL | PARTIAL | GS NF | Ø |
| MA-17-0022 | 3306 | Širší akce dědí všechny obsažené prerequisites | PARTIAL | PARTIAL | DR NF | Ø |
| MA-17-0023 | 3306 | Červená uvnitř scope blokuje bulk, ne validní nezávislý zápas | PARTIAL | PARTIAL | GS | Ø |
| MA-17-0024 | 3310 | Rally/game/rest: účastníci, formát, skóre, živé states, model/random state | PARTIAL | PARTIAL | LV §16 | Ø |
| MA-17-0025 | 3311 | Next Match: účastníci/feedery, formát, placement, states a schedule | PARTIAL | PARTIAL | GS §16 | Ø |
| MA-17-0026 | 3312 | Next Slot: slot-start prerequisites všech nezpracovaných povinných událostí | PARTIAL | PARTIAL | GS | Ø |
| MA-17-0027 | 3313 | Next Round: field/draw, participants, format, schedule a všechny zápasy | PARTIAL | PARTIAL | DR GS | Ø |
| MA-17-0028 | 3314 | Next Tournament: Edition, field/draw/schedule/body a match prerequisites | PARTIAL | PARTIAL | DR NF | Ø |
| MA-17-0029 | 3315 | Next Week: všechny povinné události a valid transition | PARTIAL | PARTIAL | NF §6 | Ø |
| MA-17-0030 | 3316 | Next Season/Full Simulation progresivní validace přicházejícího horizontu | PARTIAL | PARTIAL | NF | Ø |
| MA-17-0031 | 3317 | Custom scope sjednocení prerequisites výběru a časového rozsahu | NOT YET AUDITED | NOT YET AUDITED | DR | Ø |
| MA-17-0032 | 3319 | Budoucí ranked bez bodů blokuje jen příslušnou širší akci | PARTIAL | PARTIAL | §13 GS | Ø |
| MA-17-0033 | 3323 | Next Rally právě jedna kompletní rally | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0034 | 3324 | Simulate Game dokončí právě rozehraný game/set | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0035 | 3325 | Rest of Match dokončí zbytek zápasu | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0036 | 3327 | Vše navazuje na přesný aktuální pracovní stav | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0037 | 3327 | Krokový režim běžný Run | PARTIAL | PARTIAL | LV NAT | Ø |
| MA-17-0038 | 3327 | Krokový režim Match Test Lab | NOT YET AUDITED | NOT YET AUDITED | LAB | Ø |
| MA-17-0039 | 3329 | Automatický návratový bod před Game i Rest | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0040 | 3329 | Všechny dočasné body v lokální timeline | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0041 | 3329 | Návrat k bodu a alternativní průběh, předchozí alternativy dostupné | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0042 | 3329 | Retence po opuštění/potvrzení otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0043 | 3331 | Admin krokový detail kontroly/tlaku/úsilí | PARTIAL | PARTIAL | LV §16 RL | Ø |
| MA-17-0044 | 3331 | Terminální incident, call, délka/údery a stamina detail v Admin | PARTIAL | PARTIAL | LV §16 RL | Ø |
| MA-17-0045 | 3333 | Auto Play nemění sportovní logiku/pravděpodobnosti | NOT YET AUDITED | NOT YET AUDITED | LV UI | Ø |
| MA-17-0046 | 3333 | Auto Play postup po rally a rychlé zobrazení | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-17-0047 | 3333 | Auto Play přeskočení na konec game/zápasu | PARTIAL | PARTIAL | LV UI | Ø |
| MA-17-0048 | 3333 | Auto Play kdykoliv pauza | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-17-0049 | 3333 | Auto Play zastaví na game konci | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-17-0050 | 3333 | Auto Play zastaví při health/exception | NOT YET AUDITED | NOT YET AUDITED | UI §16 | Ø |
| MA-17-0051 | 3335 | Admin před rally přepíše úsilí či gameplan v běžném Runu | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0052 | 3335 | Totéž v Match Test Labu | NOT YET AUDITED | NOT YET AUDITED | IV LAB | Ø |
| MA-17-0053 | 3335 | Jednorázový override další rally, poté AI smí změnit | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0054 | 3335 | Zámek platí do odemčení v zápase | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0055 | 3335 | Čas/původ audit manual zásahu | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0056 | 3335 | Override ovlivní jen další skutečný Match Engine a následky | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0057 | 3335 | Zpětný zásah přes alternativní cestu/branch, nikoli edit Replay | PARTIAL | PARTIAL | LV IV | Ø |
| MA-17-0058 | 3339 | Pracovní směr: zápasy počítat až na řadě | PARTIAL | PARTIAL | GS NF | Ø |
| MA-17-0059 | 3341 | Přesná hranice předgenerace otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0060 | 3345 | Novější bezpečná pause dle §27.23, není okamžitá mid-match | PARTIAL | PARTIAL | TK NF | Ø |
| MA-17-0061 | 3347 | Před větší simulací rozsah + potvrzení | PARTIAL | PARTIAL | NF TK | Ø |
| MA-17-0062 | 3349 | Delší práce postupně s načítáním stavu | PARTIAL | PARTIAL | TK DR NF | Ø |
| MA-17-0063 | 3351 | Safe stop dokončí právě počítaný individuální zápas a uchová draft | PARTIAL | PARTIAL | TK NF | Ø |
| MA-17-0064 | 3353 | Okamžitá mid-match pause zmrazí interní výpočet a přesně resume | NOT IMPLEMENTED | NOT IMPLEMENTED | TK NF | Ø |
| MA-17-0065 | 3353 | Částečný zápas se nestane výsledkem ani Viewer publikací | PARTIAL | PARTIAL | GS LV | Ø |
| MA-17-0066 | 3355 | Uzamčená branch během okamžité pause | NOT IMPLEMENTED | NOT IMPLEMENTED | TK | Ø |
| MA-17-0067 | 3355 | Safe stop po okamžité pause obnoví pouze dokončení rozpracovaného zápasu | NOT IMPLEMENTED | NOT IMPLEMENTED | TK | Ø |
| MA-17-0068 | 3359 | Live current season/week | IMPLEMENTED | IMPLEMENTED | TK | Ø |
| MA-17-0069 | 3360 | Live zpracovaný tournament/round/match | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0070 | 3361 | Celkový průběh | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0071 | 3362 | Rychlost simulace | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0072 | 3363 | ETA | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0073 | 3364 | Live feed důležitých momentů | NOT YET AUDITED | NOT YET AUDITED | TK | Ø |
| MA-17-0074 | 3366 | Feed není náhrada World Event Log / Notification Center | NOT YET AUDITED | NOT YET AUDITED | §25 | Ø |
| MA-17-0075 | 3368 | Plánovaný stop po match/round/tournament/week/season či konzistentním bodě | PARTIAL | PARTIAL | DR NF | Ø |
| MA-17-0076 | 3370 | Změnit či zrušit plánovaný stop před dosažením | PARTIAL | PARTIAL | DR NF | Ø |
| MA-17-0077 | 3370 | Bez předčasného stopu doběhne původní cíl | PARTIAL | PARTIAL | DR NF | Ø |
| MA-17-0078 | 3370 | Task Center ukáže původní target, stop a právě zpracovanou část | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0079 | 3372 | Po W následuje W1 jen při povoleném scope a validním Season Transition | PARTIAL | PARTIAL | NF §6 | Ø |
| MA-17-0080 | 3374 | Vlastní transakční hranice pro kauzálně propojený batch | PARTIAL | PARTIAL | GS NF | Ø |
| MA-17-0081 | 3374 | Kandidáti staging, zvalidovat celý batch před commit | PARTIAL | PARTIAL | GS NF | Ø |
| MA-17-0082 | 3374 | Chyba uvnitř batchu nesmí ponechat částečný zápis | PARTIAL | PARTIAL | GS NF | Ø |
| MA-17-0083 | 3374 | Nezávislé skupiny slotu mohou samostatně commitnout | PARTIAL | PARTIAL | GS | Ø |
| MA-17-0084 | 3376–3378 | Souhrn důležitých událostí po ukončení dle scope | PARTIAL | PARTIAL | NF TK | Ø |
| MA-17-0085 | 3380 | Soukromý neblokující digest výsledků/rekordů/překvapení | NOT YET AUDITED | NOT YET AUDITED | TK | Ø |
| MA-17-0086 | 3380 | Digest orange/red a Future Locks s odkazy | NOT YET AUDITED | NOT YET AUDITED | TK | Ø |
| MA-17-0087 | 3380 | Dismiss/reopen/continue bez potvrzení, ne Viewer článek | NOT YET AUDITED | NOT YET AUDITED | TK | Ø |
| MA-17-0088 | 3382 | Detail feed, momenty a ETA metoda otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0089 | 3384 | Technický formát/latence immediate pause a nejjemnější stop granularity otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0090 | 3388 | Stejný Saved stav, policy, model, seed, příkaz → stejné zápasy/rally | PARTIAL | PARTIAL | DET | Ø |
| MA-17-0091 | 3388 | Nová alternativa explicitně nový zaznamenaný seed | PARTIAL | PARTIAL | DET LV | Ø |
| MA-17-0092 | 3388 | Retry/resume téže operace zachová seed | PARTIAL | PARTIAL | DET NF | Ø |
| MA-17-0093 | 3390 | Změna vstupů/modelu nemá garantovanou stejnou simulaci | PARTIAL | PARTIAL | DET | Ø |
| MA-17-0094 | 3390 | Cross-platform/hardware/verze není automaticky garantována | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0095 | 3390 | Candidate scheduling nezmění výsledek téhož kandidáta | NOT YET AUDITED | NOT YET AUDITED | CB | Ø |
| MA-17-0096 | 3392 | Stejná neúspěšná operace, stejný candidate | PARTIAL | PARTIAL | DET NF | Ø |
| MA-17-0097 | 3392 | Oprava lokální chyby nepřelosuje nezávislé výsledky | PARTIAL | PARTIAL | GS DET | Ø |
| MA-17-0098 | 3394 | Automatický/redraw draw seed uložen | PARTIAL | PARTIAL | §15 DA | Ø |
| MA-17-0099 | 3394 | Stejný seed a vstupy/algo verze → stejný los | PARTIAL | PARTIAL | §15 DA | Ø |
| MA-17-0100 | 3396 | Draw seed separátní od Match Engine RNG | PARTIAL | PARTIAL | DET | Ø |
| MA-17-0101 | 3400 | Zavření browser karty engine pokračuje | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0102 | 3400 | Reconnect bez automatického restartu po zániku procesu | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0103 | 3402 | Task Center stav/progress/result dlouhých simulací | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0104 | 3402 | Task Center import/export/validation úloh | NOT YET AUDITED | NOT YET AUDITED | TK | Ø |
| MA-17-0105 | 3406 | Viewer dostupný během Full Simulation | PARTIAL | PARTIAL | TK §2 | Ø |
| MA-17-0106 | 3407 | Simulovaná branch read-only v Adminu během úlohy | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0107 | 3408 | Úpravy jiných Runů během úlohy | NOT YET AUDITED | NOT YET AUDITED | TK | Ø |
| MA-17-0108 | 3410 | Zamčená source branch a relevantní shared data | PARTIAL | PARTIAL | TK NF | Ø |
| MA-17-0109 | 3410 | Viewer poslední Saved Viewer Branch, ne průběžný draft | PARTIAL | PARTIAL | TK §2 §8 | Ø |
| MA-17-0110 | 3412 | Jemné shared/run-local zámky, nezávislá branch upravitelná | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0111 | 3412 | Přesná matice locků otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0112 | 3414 | Konfliktní editace nikdy nemění vstupy running úlohy | PARTIAL | PARTIAL | NF TK | Ø |
| MA-17-0113 | 3414 | Admin nabídne fork z vhodného Saved pointu, safe stop, cancel | NOT YET AUDITED | NOT YET AUDITED | UI §7 | Ø |
| MA-17-0114 | 3416 | Čekající návrh konfliktní editace, revalidate po skončení | NOT YET AUDITED | NOT YET AUDITED | TK | Ø |
| MA-17-0115 | 3416 | Fronta a concurrency detail otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0116 | 3418 | Po dokončení uvolnění locků, draft k revizi a ruční Save | PARTIAL | PARTIAL | TK NF | Ø |
| MA-17-0117 | 3420–3424 | Nativní hlavní okno: pokračovat na pozadí, safe stop+Recovery Draft, nezavírat | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-17-0118 | 3426 | Windows tray stav/progress/otevřít Task Center a systémový alert | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-17-0119 | 3426 | Ukončit engine jako samostatná akce s bezpečnými možnostmi | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-17-0120 | 3428 | Znovuotevření aplikace reconnect k úloze nebo stopped result | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0121 | 3428 | Pád/PC shutdown použije poslední bezpečný stav a Recovery Draft | PARTIAL | PARTIAL | TK §8 | Ø |
| MA-17-0122 | 3428 | Typy automatického resume po restartu odloženy | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0123 | 3432 | Nejvýše jedna běžná autoritativní Run simulace současně v PA | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0124 | 3432 | Lab batching samostatný (není výjimka pro běžný Run) | NOT YET AUDITED | NOT YET AUDITED | LAB | Ø |
| MA-17-0125 | 3436 | Candidate Auto schedule z hardware, mimo povinnou PA concurrency | NOT YET AUDITED | NOT YET AUDITED | CB | Ø |
| MA-17-0126 | 3437 | Candidate Sequential | NOT YET AUDITED | NOT YET AUDITED | CB | Ø |
| MA-17-0127 | 3438 | Candidate Lockstep by Week | NOT YET AUDITED | NOT YET AUDITED | CB | Ø |
| MA-17-0128 | 3439 | Candidate Lockstep by Season | NOT YET AUDITED | NOT YET AUDITED | CB | Ø |
| MA-17-0129 | 3441 | Candidate concurrency 1/2/4/Auto a queue | NOT YET AUDITED | NOT YET AUDITED | CB | Ø |
| MA-17-0130 | 3443 | Candidate scheduling mění jen pořadí/čas/zdroje, sportovní výsledky stejné | NOT YET AUDITED | NOT YET AUDITED | CB | Ø |
| MA-17-0131 | 3447 | Auto a Intervene stejný engine a scope, Auto provádí podporované AI volby | PARTIAL | PARTIAL | NF IV | Ø |
| MA-17-0132 | 3447 | Intervene pozastaví na vybraném decision pointu, volba či AI | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0133 | 3449 | Filtr hráči/turnaje/typy/stop podmínky | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0134 | 3449 | Ostatní volby automaticky, při pause lze filtr změnit/vypnout | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0135 | 3449 | Branch uchová intervenční nastavení po zavření | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0136 | 3449 | Přesný katalog, četnost a UI otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0137 | 3451 | Pending volba, skutečné podklady a AI kontext uchovány po restartu | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0138 | 3451 | Engine bez uživatele pending volbu neudělá | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0139 | 3451 | Read/restart nemění nabídku a nespotřebuje sportovní RNG | PARTIAL | PARTIAL | IV DET | Ø |
| MA-17-0140 | 3451 | Změna relevantních vstupů zneplatní nabídku | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0141 | 3451 | Filter/navigace samy nemění podklady | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0142 | 3453 | Intervene ponechávající AI volbu stejný sportovní výsledek jako Auto | NOT YET AUDITED | NOT YET AUDITED | IV DET | Ø |
| MA-17-0143 | 3453 | Pause/read/explain nerandomizuje současné události | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0144 | 3453 | Současné volby čtou stejný pre-slot snapshot | PARTIAL | PARTIAL | §15 PRT | Ø |
| MA-17-0145 | 3455 | Override konkrétní rozhodnutí, ne automaticky preference/osobnost | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0146 | 3455 | Skutečné kauzální následky ovlivní další rozhodnutí | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0147 | 3455 | Trvalá změna profilu explicitní samostatný zásah | PARTIAL | PARTIAL | §11 §25 | Ø |
| MA-17-0148 | 3459 | Skutečně zvažované možnosti, důvody, informace v době volby | PARTIAL | PARTIAL | IV §15 | Ø |
| MA-17-0149 | 3459 | Volba/původ AI či Admin dohledatelný | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0150 | 3459 | Explain ze skutečného výpočtu, ne generativní příběh | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0151 | 3459 | Historie filtry hráč/turnaj/typ/čas/zachovaný kontext | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-17-0152 | 3459 | Novější AI nepřepočítá historické vysvětlení | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0153 | 3461 | Nabídka seřazená podle pravděpodobné volby tehdejší AI | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0154 | 3461 | Pro/proti a context realism | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0155 | 3461 | Pokud model probability není, pouze relative score/order (ne falešné procento) | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0156 | 3461 | Pravděpodobnost AI volby není pravděpodobnost výhry | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0157 | 3463 | Yellow/orange/red realism warning s kalibrací | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0158 | 3463 | Nerealistická ale proveditelná červená volba potvrditelná s auditem | NOT YET AUDITED | NOT YET AUDITED | IV | Ø |
| MA-17-0159 | 3463 | Fyzicky/technicky nemožná akce blokuje právě dotčenou operaci | PARTIAL | PARTIAL | GS IV | Ø |
| MA-17-0160 | 3463 | UI odlišuje překonatelné varování od tvrdé chyby | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-17-0161 | 3465 | Player vs omniscient Admin přepínač mimo PA | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0162 | 3465 | Podporovaná AI situace kopie do odpovídajícího Labu vyžadována v81 | NOT YET AUDITED | NOT YET AUDITED | LAB IV | Ø |
| MA-17-0163 | 3465 | AI pořadí a rozhodnutí jen oprávněné tehdejší informace | PARTIAL | PARTIAL | §15 IV | Ø |

Dílčí vzorek 163 ID, 151 účinných, 103 B / 103 C posouzených. M3333 Step Back/Forward, M3327 absence per-shot a M3388 Viewer playback již §16 M3247/3264. Další volné ID MA-17-0164. Pokračovat §17.7–17.8 a zbytek (M3467–3631), poté ranking §18.
