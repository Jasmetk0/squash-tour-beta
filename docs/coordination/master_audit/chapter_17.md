# §17 · Simulační model a rozsahy (dvě dílčí dávky)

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
| MA-17-0031 | 3317 | Custom scope sjednocení prerequisites výběru a časového rozsahu | PARTIAL | PARTIAL | R17SCOPE | Ø |
| MA-17-0032 | 3319 | Budoucí ranked bez bodů blokuje jen příslušnou širší akci | PARTIAL | PARTIAL | §13 GS | Ø |
| MA-17-0033 | 3323 | Next Rally právě jedna kompletní rally | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0034 | 3324 | Simulate Game dokončí právě rozehraný game/set | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0035 | 3325 | Rest of Match dokončí zbytek zápasu | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0036 | 3327 | Vše navazuje na přesný aktuální pracovní stav | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0037 | 3327 | Krokový režim běžný Run | PARTIAL | PARTIAL | LV NAT | Ø |
| MA-17-0038 | 3327 | Krokový režim Match Test Lab | NOT IMPLEMENTED | NOT IMPLEMENTED | R17STEP | Ø |
| MA-17-0039 | 3329 | Automatický návratový bod před Game i Rest | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0040 | 3329 | Všechny dočasné body v lokální timeline | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0041 | 3329 | Návrat k bodu a alternativní průběh, předchozí alternativy dostupné | PARTIAL | PARTIAL | LV | Ø |
| MA-17-0042 | 3329 | Retence po opuštění/potvrzení otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0043 | 3331 | Admin krokový detail kontroly/tlaku/úsilí | PARTIAL | PARTIAL | LV §16 RL | Ø |
| MA-17-0044 | 3331 | Terminální incident, call, délka/údery a stamina detail v Admin | PARTIAL | PARTIAL | LV §16 RL | Ø |
| MA-17-0045 | 3333 | Auto Play nemění sportovní logiku/pravděpodobnosti | PARTIAL | PARTIAL | R17STEP | Ø |
| MA-17-0046 | 3333 | Auto Play postup po rally a rychlé zobrazení | PARTIAL | PARTIAL | R17STEP | Ø |
| MA-17-0047 | 3333 | Auto Play přeskočení na konec game/zápasu | PARTIAL | PARTIAL | LV UI | Ø |
| MA-17-0048 | 3333 | Auto Play kdykoliv pauza | PARTIAL | PARTIAL | R17STEP | Ø |
| MA-17-0049 | 3333 | Auto Play zastaví na game konci | PARTIAL | PARTIAL | R17STEP | Ø |
| MA-17-0050 | 3333 | Auto Play zastaví při health/exception | NOT IMPLEMENTED | NOT IMPLEMENTED | R17STEP | Ø |
| MA-17-0051 | 3335 | Admin před rally přepíše úsilí či gameplan v běžném Runu | NOT IMPLEMENTED | NOT IMPLEMENTED | R17EFFORT | Ø |
| MA-17-0052 | 3335 | Totéž v Match Test Labu | NOT IMPLEMENTED | NOT IMPLEMENTED | R17EFFORT | Ø |
| MA-17-0053 | 3335 | Jednorázový override další rally, poté AI smí změnit | NOT IMPLEMENTED | NOT IMPLEMENTED | R17EFFORT | Ø |
| MA-17-0054 | 3335 | Zámek platí do odemčení v zápase | NOT IMPLEMENTED | NOT IMPLEMENTED | R17EFFORT | Ø |
| MA-17-0055 | 3335 | Čas/původ audit manual zásahu | NOT IMPLEMENTED | NOT IMPLEMENTED | R17EFFORT | Ø |
| MA-17-0056 | 3335 | Override ovlivní jen další skutečný Match Engine a následky | NOT IMPLEMENTED | NOT IMPLEMENTED | R17EFFORT | Ø |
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
| MA-17-0073 | 3364 | Live feed důležitých momentů | NOT IMPLEMENTED | NOT IMPLEMENTED | R17TASK | Ø |
| MA-17-0074 | 3366 | Feed není náhrada World Event Log / Notification Center | PARTIAL | PARTIAL | R17TASK §25 | Ø |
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
| MA-17-0085 | 3380 | Soukromý neblokující digest výsledků/rekordů/překvapení | PARTIAL | PARTIAL | R17TASK | Ø |
| MA-17-0086 | 3380 | Digest orange/red a Future Locks s odkazy | NOT IMPLEMENTED | NOT IMPLEMENTED | R17TASK | Ø |
| MA-17-0087 | 3380 | Dismiss/reopen/continue bez potvrzení, ne Viewer článek | PARTIAL | PARTIAL | R17TASK | Ø |
| MA-17-0088 | 3382 | Detail feed, momenty a ETA metoda otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0089 | 3384 | Technický formát/latence immediate pause a nejjemnější stop granularity otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0090 | 3388 | Stejný Saved stav, policy, model, seed, příkaz → stejné zápasy/rally | PARTIAL | PARTIAL | DET | Ø |
| MA-17-0091 | 3388 | Nová alternativa explicitně nový zaznamenaný seed | PARTIAL | PARTIAL | DET LV | Ø |
| MA-17-0092 | 3388 | Retry/resume téže operace zachová seed | PARTIAL | PARTIAL | DET NF | Ø |
| MA-17-0093 | 3390 | Změna vstupů/modelu nemá garantovanou stejnou simulaci | PARTIAL | PARTIAL | DET | Ø |
| MA-17-0094 | 3390 | Cross-platform/hardware/verze není automaticky garantována | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0095 | 3390 | Candidate scheduling nezmění výsledek téhož kandidáta | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CB | Ø |
| MA-17-0096 | 3392 | Stejná neúspěšná operace, stejný candidate | PARTIAL | PARTIAL | DET NF | Ø |
| MA-17-0097 | 3392 | Oprava lokální chyby nepřelosuje nezávislé výsledky | PARTIAL | PARTIAL | GS DET | Ø |
| MA-17-0098 | 3394 | Automatický/redraw draw seed uložen | PARTIAL | PARTIAL | §15 DA | Ø |
| MA-17-0099 | 3394 | Stejný seed a vstupy/algo verze → stejný los | PARTIAL | PARTIAL | §15 DA | Ø |
| MA-17-0100 | 3396 | Draw seed separátní od Match Engine RNG | PARTIAL | PARTIAL | DET | Ø |
| MA-17-0101 | 3400 | Zavření browser karty engine pokračuje | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0102 | 3400 | Reconnect bez automatického restartu po zániku procesu | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0103 | 3402 | Task Center stav/progress/result dlouhých simulací | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0104 | 3402 | Task Center import/export/validation úloh | NOT IMPLEMENTED | NOT IMPLEMENTED | R17TASK §24 | Ø |
| MA-17-0105 | 3406 | Viewer dostupný během Full Simulation | PARTIAL | PARTIAL | TK §2 | Ø |
| MA-17-0106 | 3407 | Simulovaná branch read-only v Adminu během úlohy | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0107 | 3408 | Úpravy jiných Runů během úlohy | PARTIAL | PARTIAL | R17TASK | Ø |
| MA-17-0108 | 3410 | Zamčená source branch a relevantní shared data | PARTIAL | PARTIAL | TK NF | Ø |
| MA-17-0109 | 3410 | Viewer poslední Saved Viewer Branch, ne průběžný draft | PARTIAL | PARTIAL | TK §2 §8 | Ø |
| MA-17-0110 | 3412 | Jemné shared/run-local zámky, nezávislá branch upravitelná | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0111 | 3412 | Přesná matice locků otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0112 | 3414 | Konfliktní editace nikdy nemění vstupy running úlohy | PARTIAL | PARTIAL | NF TK | Ø |
| MA-17-0113 | 3414 | Admin nabídne fork z vhodného Saved pointu, safe stop, cancel | PARTIAL | PARTIAL | R17TASK §7 | Ø |
| MA-17-0114 | 3416 | Čekající návrh konfliktní editace, revalidate po skončení | NOT IMPLEMENTED | NOT IMPLEMENTED | R17TASK | Ø |
| MA-17-0115 | 3416 | Fronta a concurrency detail otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0116 | 3418 | Po dokončení uvolnění locků, draft k revizi a ruční Save | PARTIAL | PARTIAL | TK NF | Ø |
| MA-17-0117 | 3420–3424 | Nativní hlavní okno: pokračovat na pozadí, safe stop+Recovery Draft, nezavírat | PARTIAL | PARTIAL | R17DESKTOP | Ø |
| MA-17-0118 | 3426 | Windows tray stav/progress/otevřít Task Center a systémový alert | NOT IMPLEMENTED | NOT IMPLEMENTED | R17DESKTOP | Ø |
| MA-17-0119 | 3426 | Ukončit engine jako samostatná akce s bezpečnými možnostmi | NOT IMPLEMENTED | NOT IMPLEMENTED | R17DESKTOP | Ø |
| MA-17-0120 | 3428 | Znovuotevření aplikace reconnect k úloze nebo stopped result | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0121 | 3428 | Pád/PC shutdown použije poslední bezpečný stav a Recovery Draft | PARTIAL | PARTIAL | TK §8 | Ø |
| MA-17-0122 | 3428 | Typy automatického resume po restartu odloženy | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0123 | 3432 | Nejvýše jedna běžná autoritativní Run simulace současně v PA | PARTIAL | PARTIAL | TK | Ø |
| MA-17-0124 | 3432 | Lab batching samostatný (není výjimka pro běžný Run) | IMPLEMENTED | IMPLEMENTED | R17CB | Ø |
| MA-17-0125 | 3436 | Candidate Auto schedule z hardware, mimo povinnou PA concurrency | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CB | Ø |
| MA-17-0126 | 3437 | Candidate Sequential | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CB | Ø |
| MA-17-0127 | 3438 | Candidate Lockstep by Week | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CB | Ø |
| MA-17-0128 | 3439 | Candidate Lockstep by Season | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CB | Ø |
| MA-17-0129 | 3441 | Candidate concurrency 1/2/4/Auto a queue | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CB | Ø |
| MA-17-0130 | 3443 | Candidate scheduling mění jen pořadí/čas/zdroje, sportovní výsledky stejné | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CB | Ø |
| MA-17-0131 | 3447 | Auto a Intervene stejný engine a scope, Auto provádí podporované AI volby | PARTIAL | PARTIAL | NF IV | Ø |
| MA-17-0132 | 3447 | Intervene pozastaví na vybraném decision pointu, volba či AI | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0133 | 3449 | Filtr hráči/turnaje/typy/stop podmínky | NOT IMPLEMENTED | NOT IMPLEMENTED | R17IV | Ø |
| MA-17-0134 | 3449 | Ostatní volby automaticky, při pause lze filtr změnit/vypnout | NOT IMPLEMENTED | NOT IMPLEMENTED | R17IV | Ø |
| MA-17-0135 | 3449 | Branch uchová intervenční nastavení po zavření | NOT IMPLEMENTED | NOT IMPLEMENTED | R17IV | Ø |
| MA-17-0136 | 3449 | Přesný katalog, četnost a UI otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0137 | 3451 | Pending volba, skutečné podklady a AI kontext uchovány po restartu | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0138 | 3451 | Engine bez uživatele pending volbu neudělá | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0139 | 3451 | Read/restart nemění nabídku a nespotřebuje sportovní RNG | PARTIAL | PARTIAL | IV DET | Ø |
| MA-17-0140 | 3451 | Změna relevantních vstupů zneplatní nabídku | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0141 | 3451 | Filter/navigace samy nemění podklady | PARTIAL | PARTIAL | R17IV | Ø |
| MA-17-0142 | 3453 | Intervene ponechávající AI volbu stejný sportovní výsledek jako Auto | NOT IMPLEMENTED | NOT IMPLEMENTED | R17IV DET | Ø |
| MA-17-0143 | 3453 | Pause/read/explain nerandomizuje současné události | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0144 | 3453 | Současné volby čtou stejný pre-slot snapshot | PARTIAL | PARTIAL | §15 PRT | Ø |
| MA-17-0145 | 3455 | Override konkrétní rozhodnutí, ne automaticky preference/osobnost | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0146 | 3455 | Skutečné kauzální následky ovlivní další rozhodnutí | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0147 | 3455 | Trvalá změna profilu explicitní samostatný zásah | PARTIAL | PARTIAL | §11 §25 | Ø |
| MA-17-0148 | 3459 | Skutečně zvažované možnosti, důvody, informace v době volby | PARTIAL | PARTIAL | IV §15 | Ø |
| MA-17-0149 | 3459 | Volba/původ AI či Admin dohledatelný | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0150 | 3459 | Explain ze skutečného výpočtu, ne generativní příběh | PARTIAL | PARTIAL | IV | Ø |
| MA-17-0151 | 3459 | Historie filtry hráč/turnaj/typ/čas/zachovaný kontext | PARTIAL | PARTIAL | R17AI | Ø |
| MA-17-0152 | 3459 | Novější AI nepřepočítá historické vysvětlení | PARTIAL | PARTIAL | R17AI | Ø |
| MA-17-0153 | 3461 | Nabídka seřazená podle pravděpodobné volby tehdejší AI | PARTIAL | PARTIAL | R17AI | Ø |
| MA-17-0154 | 3461 | Pro/proti a context realism | NOT IMPLEMENTED | NOT IMPLEMENTED | R17AI | Ø |
| MA-17-0155 | 3461 | Pokud model probability není, pouze relative score/order (ne falešné procento) | PARTIAL | PARTIAL | R17AI | Ø |
| MA-17-0156 | 3461 | Pravděpodobnost AI volby není pravděpodobnost výhry | PARTIAL | PARTIAL | R17AI | Ø |
| MA-17-0157 | 3463 | Yellow/orange/red realism warning s kalibrací | NOT IMPLEMENTED | NOT IMPLEMENTED | R17AI | Ø |
| MA-17-0158 | 3463 | Nerealistická ale proveditelná červená volba potvrditelná s auditem | NOT IMPLEMENTED | NOT IMPLEMENTED | R17AI | Ø |
| MA-17-0159 | 3463 | Fyzicky/technicky nemožná akce blokuje právě dotčenou operaci | PARTIAL | PARTIAL | GS IV | Ø |
| MA-17-0160 | 3463 | UI odlišuje překonatelné varování od tvrdé chyby | PARTIAL | PARTIAL | R17AI | Ø |
| MA-17-0161 | 3465 | Player vs omniscient Admin přepínač mimo PA | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0162 | 3465 | Podporovaná AI situace kopie do odpovídajícího Labu vyžadována v81 | PARTIAL | PARTIAL | R17AI LAB | Ø |
| MA-17-0163 | 3465 | AI pořadí a rozhodnutí jen oprávněné tehdejší informace | PARTIAL | PARTIAL | §15 IV | Ø |

## Druhá dílčí dávka §17.7–17.9 · sportovní model a rekonstrukce

- ME · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/match_engine.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py); `_base_strength` sedm obecných agregátů, form/sharpness/fatigue/health/travel modifiers. `_game_probability` logistic strength delta, stamina penalties, close-endgame clutch/mental, consistency. `_opening_control_state`, `_next_control_state`, `_segment_closure_probability`, `_terminal_control_probability`, `_simulate_hidden_control_rally`, `_control_terminal_detail`. Pět control states, vrstvené opening/segments/closure, skutečný shot/time/load a společný průběh. Toto je víc než OVR hod, ale ne ještě kontextová Primary/Supporting/Constraint směs 57 atributů. §11 dříve prokázal ztrátu rozlišení dovedností v projekci a slabé provázání carried stamina. Obecný `travel_modifier` má váhu 0.1 v _base_strength; zda byl na konkrétní path již materializován ve fatigue/health a přičten znovu nedoloženo. Neoznačovat za jistý double count bez konkrétního vstupu.
- GP · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/gameplans.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/gameplans.py), ME `_prepare_rally_gameplans/_review_player_gameplan/_select_rally_effort`, oddělené plans/effects, kontext situace, změny herních strategií. Omezený modelovaný opposing estimate a skutečné execution, výstup nikoli automatická výhra. Nevydávat existence typed gameplan za plnou mentální individualitu nebo všechny M3512 atributové role.
- CP · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/control.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/control.py). `RallyCalibrationProfile.v1`, jediný Literal `elite_men/pre_alpha_control_v1`, frozen per-model numeric fields, 24 hard cap, opening probability, closure profile, CDF 1–5 shots per segment a pace-derived duration ranges. Generic authoritative services konstruují `RallyCalibrationProfile()` do MatchInputSnapshot; nativní whole-match runner implicitní current defaults, viz §16 NAT. Verzovaný typ je pozitivní, nikoli plná Run-level policy registry pro simulation detail nebo historické cohort policy. Nikde audit nepovoluje odstraňovat D07 logs.
- CT/ST/TL/RR · §16 stejné klíče, navazujeme bez opakovaného přiřazení ID přesným shodným povinnostem. `RallyControlTrace` workload, segment tempo a closure evidence. Timeline objective delay uses max; actual stamina recovery přes transitions. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/rally_rules.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rally_rules.py) typed facts a deterministický `RallyRulesResolver`, same initial/final call. `_resolve_rally_situation` vytváří interference/BallHit/external facts z control pressure, pohybu, seed a situačních údajů. Běžný terminal mechanismus může být přidělen na základě provisional winner; není samostatně modelovaná sportovní trajektorie/úloha. Resolve z facts je deterministický, ale nejde o úplný model všech typů fyzické příčiny. Interference flags existují, ne všechny mají doloženou automatickou generaci (např. excessive swing), ball-hit deliberate interception model ví, generátor zatím některé bere default. Health/Conduct/Procedural stops unsupported podle snapshotu (viz §16). Nepřebíráme nové verze reálných sportovních pravidel bez schválení.
- SV · ME `_opening_control_state` serve_execution z technique consistency mental, return_execution z technique movement consistency; jejich rozdíl, base edge, gameplan a RNG→opening control. Serve effects v opening, žádný persistent serve modifier v `_next_control_state`. Zvláštní `safe/normal/aggressive` serve choice v typed inputs/rally setup, gameplans ani opening engine není, nedoloženy sportovní fault/attackable tradeoffs těchto tří voleb. Serve fault je zde stochastický terminální trigger (při opening loser server a cause RNG<0.22), ne explicitní taktické menu s vlastními effects. Frozen set/game context a service box §16.
- RE · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/timing.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/timing.py), ME `_sample_between_rally_interval/_sample_restart_intent/_player_ready_seconds`. Profile per player má separate serve/return tendency, default oba NATURAL, optional manuální override; žádná automatická derivace z roster individuality v audited constructors. Restart intent weights z tendency, aggregate previous rally load (elapsed>=16s nebo shots>=24) a close endgame; ne skutečný stav obou hráčů, individuální workload/Health/mental state, pattern/expectation/penalty. Readiness je range podle role + aggregate load capped 3s + intent adjustment, max 22s. Official/court readiness jsou vždy uniform sampled 5.5–9.5 a 4–8.5 i bez konkrétní překážky. Max není součet; ObjectiveDelay uses max skutečné interruption, readiness. TL conduct literal NONE a explicit unsupported medical breaks, conduct escalation, restart rhythm effects aj. T17-2 nový counterfactual. Výsledný time fit neprokazuje plnou kauzalitu.
- BENCH · [B test_rally_control](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_rally_control.py#L220-L245) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_rally_control.py#L220-L245): syntetický test 1200 control rallies obsahuje median 11–13, P75 19–23, local_share≥0.93, reversal≤0.005. Pouze statická evidence testu, ne nový běh ani profesionální reprezentativní vzorek. Kalibrační provenance podle Master M3524/26/3574 ponechána beze změny. Už schválené Master benchmarky se v tomto auditu nekalibrují znovu. Data o moderním elite vs historické hranici nejsou povinnou distribucí.
- RCN · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py), `MatchReconstructionConstraints`, `_build_match_reconstruction_preview`, `preview_match_reconstruction/commit_match_reconstruction`. Generic typed catalog winner/score/per-game only; adjustable count 1–20, default10 (konkrétní praktický range, přezkoumat později), deterministic seed attempts max min(400,max(40,count*20)); každý attempt staged nested transaction rollback, preview rollback celé session. Filters odmítají retired a nevyhovující score; hash včetně frozen slot, seed, attempt and result. Commit re-derives entire preview, ověří selected candidate fingerprint/stale guard, vykoná právě zvolený seed, ověří exact result, zapisuje audit evidence a posun. Actual native Run path nedoložena; API generické authoritative routes a [Admin UI C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AuthoritativeSimulationPanel.tsx#L3132-L3290), vstupy winner/match score/game scores, společný kandidátní přehled a výběr. Detailní sort/retention/progress smooth UI/timing no-effects acceptance neověřeny; not found není nemožnost. T17-3 prevalidation neřeší tvrdé kontradikce a catalog chybí length/form.
- UI · Funkční důkaz UI stále oddělený od typed API.

### T17-2 · readiness counterfactual (nová úzká sonda)

Python 3.12 izolované kopie, B/C `timing.py` shodný blob `95b9a0acae375228bd61b2d1087f70acf4c49377`; MatchEngine bloby jako v §16. Vytvořen skutečný krátký zápas BO1 do 2 o 1, match_id=audit-readiness, dva hráči A/B base85, seed1617. První rally měla 23.712s/25 odhadovaných shots. Default timing snapshot pro A/B poskytne NATURAL v obou rolích obou hráčů. Fixována přesná první rally, role/profile, rng seed20000 a formát pro izolování přímých kauzálních vstupů. `_sample_between_rally_interval` jednou s původním contextem, podruhé A base35/retrieving/fatigue a health modifier −0.35, B base90. Nejde o celé opakované zápasy ani tvrzení, že se při změně hráče nemůže změnit předchozí rally či celkový čas.

| B/C, shodné výsledky | elapsed | server_ready | receiver_ready | official | court | intents |
|---|---:|---:|---:|---:|---:|---|
| původní zdravý kontext |14.813|14.813|14.655|8.560|7.463|DELAY / NATURAL|
| výrazně odlišné attributes, styl, fatigue a health |14.813|14.813|14.655|8.560|7.463|DELAY / NATURAL|

Max a deterministic structure jsou správně; konkrétní ready výpočet ignoruje uvedené přímé kontextové změny. Official/court bez externího incidentu nejsou nulové; jsou vždy losované role-independent složky. To je implementované chování, nikoli nový požadavek na kalibrační čísla.

### T17-3 · constraints prevalidation (nová úzká sonda)

Stejné oba piny, volán `MatchReconstructionConstraints.model_validate` s Python tuple tam, kde schema striktně vyžaduje tuple. Žádné generování kandidátů ani DB write – staticky kontrolován navazující builder, který validuje winner membership a dosažitelný **match score** (needed sets), ale nekontroluje vzájemnou shodu winner a game scores ani legálnost každého game před attempt loop.

| Vstup | B | C |
|---|---|---|
| exact_game_scores=(0:0,) | přijato | přijato |
| winner=A, player_a_sets_won=0, player_b_sets_won=3 | přijato | přijato |
| winner=A, duration_seconds_min=1000 | extra_forbidden | extra_forbidden |

0:0 game není normální dokončený game, A nemůže vyhrát match s 0:3. Kandidátní matcher bezpečně nepřijme nesplněná fakta, proto nejde o důkaz neplatného sportovního commitu. Pro platný BO5 A/B s konfliktními constraints builder bez dalších guardů vstoupí do omezeného hledání 40–400 attemptů a vrátí nedostatek, typická chyba bude zbytečně drahá a vysvětlená jako search failure, nikoli společná prevalidation. Duration constraint jako minimální příklad M3592 chybí v katalogu. Závazné oddělení formy tak také chybí.

## FIND-17-003 · P1 · Chybí autoritativně odvozená readiness a tempo model

T17-2 prokazuje stejný interval při fixování předchozí rally a výrazné změně přímých stavů, RE potvrzuje absenci individuální workload/health/mental/fatigue v readiness, default restart profiles neutral, chybí rhythm disruption a time-wasting resolver. Oba piny přesto mají skutečné max readiness, skutečné recovery v timeline a různé intents. Dopad: unavený či zraněný hráč nemusí dostat odpovídající změnu doby přípravy z vlastního stavu; preference se ve standardním runneru nativně nemusí rozlišit. Nejde o důkaz špatného celkového match time nebo že fatigue nemá žádný jiný sportovní vliv. Doplňovat až s verzovaným causal profile a prokázaným příspěvkem jednotlivých vstupů, kalibrační hodnoty neměnit v auditní větvi.

## FIND-17-004 · P1 · Kontextově různá rally práce není plná mapa 57 skills ani Serve Intent

ME a §11 dřívější prokázaná kolize projekce, SV chybějící safe/normal/aggressive. Existuje skutečný dynamický control model, midpoint transitions, timing a workload, ale sportovní task většinou vychází ze sedmi agregátů + omezené kontextové korekce. Není prokázáno kontextové rozlišení Primary/Supporting/Constraint pro všech 57; schválená variabilita podání není jen kalibrační fault rate. Nativní default calibration je pouze elite_men profile, není dokazováno přenesení cohort profile do různých soutěží. Nepřidávat umělé OVR nebo ranking bonusy; lepší je ověřit konkrétní rozdíly v uvedených kontextech. Nevyžadovat extrémní detail mimo PA.

## FIND-17-005 · P1 · Rekonstrukce umí výběr a exact commit, ale chybí společná constraint prevalidation a povinné vrstvy formy

T17-3 ukazuje validní typed model s nesmyslnými kombinacemi; RCN navazující kod není plný společný validator před náročným search. Navíc explicitní duration/range a pre-match form vs performance constraints nejsou v minimálním katalogu. Samotný warning při nenalezení je správný a nevytváří nevalidní forced výsledek; nepočítat ho za fail-closed před search. M3606 forcing odložený, proto jej nenavrhovat jako opravu. Kritérium: syntaktická i společná sportovní kontrola score vs winner vs format a min/max, no trials při nemožné kombinaci, read-only valid preview, pouze explicitní výběr a stejné consequences/replay na nativním Runu.

**PROPOSAL-17-003 · vlastní doporučení:** nejdřív zafixovat sportovní invarianty a přidat lehké kontrafaktuální testy po jedné vstupní dimenzi (serve/return, primary skill, readiness, Health), teprve potom měřit větší reprezentativní cohort kalibraci. Zachovat aktuální sportovní výsledky jako referenční historii. Pro rekonstrukci oddělit hard prevalidation, bounded candidate search a pozdější probability model; neprovádět plnou lineární 400pokusovou search pro nemožný tvar zadání, ani nevydávat null search za p=0. Architektonický názor, ne nové rozhodnutí.

## Inventura (druhá dílčí dávka §17.7–17.9)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-17-0164 | 3469 | První funkční verze smí být jednodušší; další detail dlouhodobý cíl | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0165 | 3471 | Každý Run verzovaný simulation detail profil | NOT IMPLEMENTED | NOT IMPLEMENTED | R17PROFILE | Ø |
| MA-17-0166 | 3471 | Úroveň určuje skutečně používané modely/výpočty | NOT IMPLEMENTED | NOT IMPLEMENTED | R17PROFILE | Ø |
| MA-17-0167 | 3471 | Použitý profil a verze zachovány pro historii | PARTIAL | PARTIAL | CP §16 IN | Ø |
| MA-17-0168 | 3473 | Směr zjednodušení bulk a odložení nepotřebné analytiky | PARTIAL | PARTIAL | §17 NF §13 | Ø |
| MA-17-0169 | 3475 | Přesné profily, hierarchie, cache a scope override otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0170 | 3479 | Výsledek z reálných vstupů obou hráčů, ne OVR/ranking comparison | IMPLEMENTED | IMPLEMENTED | ME | Ø |
| MA-17-0171 | 3481 | Jednotlivé atributy skutečně použity dle kontextu, ne pouze OVR | PARTIAL | PARTIAL | ME §11 | Ø |
| MA-17-0172 | 3481 | Forma, únava, zdraví, styl, gameplan, matchup, adaptace a náhoda | PARTIAL | PARTIAL | ME GP | Ø |
| MA-17-0173 | 3483 | AI volba omezeným odhadem, fyzické provedení samostatná vrstva | PARTIAL | PARTIAL | GP ME | Ø |
| MA-17-0174 | 3483 | Správná taktická volba negarantuje realizaci, chybný odhad mění taktiku | PARTIAL | PARTIAL | GP | Ø |
| MA-17-0175 | 3489–3491 | Rally Setup server/box, volba podání/return a počáteční stav | PARTIAL | PARTIAL | ME SV | Ø |
| MA-17-0176 | 3492 | Control/Pressure Development skryté kontroly, tlak/effort/workload | IMPLEMENTED | IMPLEMENTED | ME | Ø |
| MA-17-0177 | 3493 | Terminal Incident jako fyzický event ukončení/přerušení | PARTIAL | PARTIAL | ME RR | Ø |
| MA-17-0178 | 3494 | Official Resolution a consequences samostatně | PARTIAL | PARTIAL | RR §16 | Ø |
| MA-17-0179 | 3496 | Pět stavů strong/slight A, neutral, slight/strong B | IMPLEMENTED | IMPLEMENTED | ME CP | Ø |
| MA-17-0180 | 3496 | Více transitions dle skills/style/gameplan/stav/effort/RNG | PARTIAL | PARTIAL | ME | Ø |
| MA-17-0181 | 3498 | Lokální setrvačnost, obvykle stay nebo posun o 1 | IMPLEMENTED | IMPLEMENTED | ME CP | Ø |
| MA-17-0182 | 3498 | Dva a více kroků významný zlom, přímá reversal vzácně | PARTIAL | PARTIAL | ME CP | Ø |
| MA-17-0183 | 3498 | Relevantní attributes/style/gameplan/fatigue/physical/mental mění získání a udržení | PARTIAL | PARTIAL | ME | Ø |
| MA-17-0184 | 3498 | Není vynuceno střídání hráčů, malá náhoda | IMPLEMENTED | IMPLEMENTED | ME | Ø |
| MA-17-0185 | 3498 | Přesná transition matrix kalibrace otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0186 | 3500 | Opening ukončení 0 segmentů, 1–2 odhadované shots | IMPLEMENTED | IMPLEMENTED | ME CT | Ø |
| MA-17-0187 | 3500 | Převážně 1–10 control segments (pracovní acceptance) | PARTIAL | PARTIAL | CP | Ø |
| MA-17-0188 | 3500 | Closure pressure roste po 10 a 24 tvrdý strop | IMPLEMENTED | IMPLEMENTED | ME CP | Ø |
| MA-17-0189 | 3500 | Na stropu kontextový terminal, ne mechanický 50:50 | IMPLEMENTED | IMPLEMENTED | ME | Ø |
| MA-17-0190 | 3500 | Segment sportovní fáze, nikoli jeden shot | IMPLEMENTED | IMPLEMENTED | ME CT | Ø |
| MA-17-0191 | 3504 | Setup skóre, server, box, efektivní pravidla | IMPLEMENTED | IMPLEMENTED | ME §16 | Ø |
| MA-17-0192 | 3505 | Setup čas/recovery předchozí rally | PARTIAL | PARTIAL | RE §16 | Ø |
| MA-17-0193 | 3506 | Setup relevantní jednotlivé attributes, Form a Match Sharpness | PARTIAL | PARTIAL | ME §11 | Ø |
| MA-17-0194 | 3507 | Setup Fatigue, aktivní Health omezení | PARTIAL | PARTIAL | ME §11 | Ø |
| MA-17-0195 | 3507 | Setup tři physical a dva mental bary | PARTIAL | PARTIAL | ME §11 | Ø |
| MA-17-0196 | 3508 | Setup style/matchup/gameplan/effort/serve-return volba | PARTIAL | PARTIAL | GP SV | Ø |
| MA-17-0197 | 3509 | Tlak aktuálního gamu/zápasu | PARTIAL | PARTIAL | ME | Ø |
| MA-17-0198 | 3510 | Model identity/verze RNG potřebná pro přesný replay | PARTIAL | PARTIAL | §16 IN NAT | Ø |
| MA-17-0199 | 3512 | Každý abstraktní kontext vlastní vážené individuální Primary attributes | PARTIAL | PARTIAL | ME §11 | Ø |
| MA-17-0200 | 3512 | Supporting attributes stabilita/kvalita | PARTIAL | PARTIAL | ME §11 | Ø |
| MA-17-0201 | 3512 | Constraint attributes omezí provedení při zjevné slabině | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CAUSE | Ø |
| MA-17-0202 | 3512 | Různé sportovní úlohy aktivují různé kombinace skills | PARTIAL | PARTIAL | ME §11 | Ø |
| MA-17-0203 | 3512 | Fyzický/mentální stav až na provedení relevantní aktivity | PARTIAL | PARTIAL | ME | Ø |
| MA-17-0204 | 3512 | Kauzální vstup/následek nikdy dvakrát v témž výpočtu | PARTIAL | PARTIAL | R17CAUSE | Ø |
| MA-17-0205 | 3514 | OVR/rank bez opakovaného přímého bonusu | IMPLEMENTED | IMPLEMENTED | ME | Ø |
| MA-17-0206 | 3514 | Travel Load/Financial Level bez opakovaného přímého bonusu | PARTIAL | PARTIAL | ME §11 §19 | Ø |
| MA-17-0207 | 3514 | Financial delší přestávka pouze recovery dle §19.2 | NOT IMPLEMENTED | NOT IMPLEMENTED | R17CAUSE §19 | Ø |
| MA-17-0208 | 3516 | Control/pressure interní, není OVR/Surprise Score nebo default public stat | PARTIAL | PARTIAL | ME §2 | Ø |
| MA-17-0209 | 3518 | V každém segmentu jednotlivý vývoj a load pro oba hráče | IMPLEMENTED | IMPLEMENTED | ME CT | Ø |
| MA-17-0210 | 3520 | Stejný shot count může různý čas/workload dle kontextu | IMPLEMENTED | IMPLEMENTED | ME CT | Ø |
| MA-17-0211 | 3520 | 2–5 shots per segment pouze aproximace, ne invariant | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0212 | 3522 | Verzovaný RallyCalibrationProfile pro soutěž/cohort a model | PARTIAL | PARTIAL | CP | Ø |
| MA-17-0213 | 3522 | Profil opening-end, shot/pace dist, closure a tail | IMPLEMENTED | IMPLEMENTED | CP | Ø |
| MA-17-0214 | 3522 | Profil medián/percentile/korelace, ne nezávislé post-hoc hodnoty | PARTIAL | PARTIAL | CP CT | Ø |
| MA-17-0215 | 3522 | Kontext skills/style/retrieval/gameplan/matchup/score/fatigue posouvá model | PARTIAL | PARTIAL | ME CP | Ø |
| MA-17-0216 | 3524 | Pracovní mužský elite median 11–13 a P75 19–23 | PARTIAL | PARTIAL | CP BENCH | Ø |
| MA-17-0217 | 3524 | Ne univerzální cíl každého hráče nebo zápasu | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0218 | 3526 | 2016 benchmark jen historická kontrola, moderní P95 neuzamčeno | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0219 | 3526 | Extrémy nad 100 shots velmi vzácně možné | PARTIAL | PARTIAL | CP | Ø |
| MA-17-0220 | 3526 | Nový kalibrační profil/version nemění starou rally | PARTIAL | PARTIAL | CP §16 IN | Ø |
| MA-17-0221 | 3530 | Setup server a service box uložen | IMPLEMENTED | IMPLEMENTED | SV | Ø |
| MA-17-0222 | 3530 | AI volí safe/normal/aggressive podání | NOT IMPLEMENTED | NOT IMPLEMENTED | SV | Ø |
| MA-17-0223 | 3530 | Safe sníží fault a tlak, aggressive zvyšuje obojí, normal mezi | NOT IMPLEMENTED | NOT IMPLEMENTED | SV | Ø |
| MA-17-0224 | 3530 | Přesné probabilities podání otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0225 | 3532 | Bez obecného server bonusu, serve×return opening state | IMPLEMENTED | IMPLEMENTED | SV | Ø |
| MA-17-0226 | 3532 | Běžný opening nejvýše slight, strong/direct konec vzácné | PARTIAL | PARTIAL | SV CP | Ø |
| MA-17-0227 | 3532 | Serve modifier jen opening, získaná kontrola smí přetrvat | IMPLEMENTED | IMPLEMENTED | SV | Ø |
| MA-17-0228 | 3532 | Silnější efekt podání proti slabému returnu | PARTIAL | PARTIAL | SV | Ø |
| MA-17-0229 | 3538 | Terminal actor/subtype, situační fakta a dostupné terminal shot metadata | PARTIAL | PARTIAL | RR | Ø |
| MA-17-0230 | 3538 | Rules 2025 V1.2.2 a verzovaný resolver / historická provenance | PARTIAL | PARTIAL | RR §16 | Ø |
| MA-17-0231 | 3540 | Interference podle tlaku, pohybu, clearing; rozhodčí správný | PARTIAL | PARTIAL | RR | Ø |
| MA-17-0232 | 3542 | No Let pro no interference/unplayable/self-created path | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-17-0233 | 3543 | Yes Let pro skutečnou interference, good return, přiměřený clearing | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-17-0234 | 3544 | Stroke pro nedostatečný clearing, blocked swing, winning return prevented | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-17-0235 | 3546 | Facts view/direct access/reasonable swing/front wall | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-17-0236 | 3546 | Facts good/winning return, clearing/striker effort/path | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-17-0237 | 3546 | Facts minimal, played-through, excessive swing, turning, further attempt | PARTIAL | PARTIAL | RR | Ø |
| MA-17-0238 | 3548 | Pravdivá nezávislá situační fakta nejprve, deterministický call | PARTIAL | PARTIAL | RR | Ø |
| MA-17-0239 | 3548 | Initial a final call stejný, oddělené fieldy, bez náhodné chyby | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-17-0240 | 3548 | Budoucí review nemění ground truth | PARTIAL | PARTIAL | R17RULES | Ø |
| MA-17-0241 | 3550 | BallHit: striker/non-striker, inbound/outbound, good/winning, direct/via wall | IMPLEMENTED | IMPLEMENTED | RR | Ø |
| MA-17-0242 | 3550 | BallHit: first/further attempt, turning, deliberate interception | PARTIAL | PARTIAL | RR | Ø |
| MA-17-0243 | 3552 | Po dokončené rally external incident neruší bod | NOT IMPLEMENTED | NOT IMPLEMENTED | R17RULES | Ø |
| MA-17-0244 | 3552 | Player-caused incident podle jeho vlastních pravidel, ne external | PARTIAL | PARTIAL | RR | Ø |
| MA-17-0245 | 3554 | Časová hranice short interruption→Suspended otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0246 | 3560 | Server/receiver readiness z individuální workload, health, physical/mental state, role | PARTIAL | PARTIAL | RE T17-2 | Ø |
| MA-17-0247 | 3560 | Official/court readiness pouze skutečné objektivní/procedural překážky | INCORRECT | INCORRECT | RE T17-2 | Ø |
| MA-17-0248 | 3560 | Stejný max elapsed interval pro oba individuálně účinné recovery jednou | PARTIAL | PARTIAL | RE ST | Ø |
| MA-17-0249 | 3562 | Odvozený stabilní individuální Between-Rally Restart Profile | PARTIAL | PARTIAL | RE T17-2 | Ø |
| MA-17-0250 | 3562 | Zvlášť serve a return tendency | IMPLEMENTED | IMPLEMENTED | RE | Ø |
| MA-17-0251 | 3562 | Odvození individuality/mental/tactical/style/variation seed, není 58. atribut | PARTIAL | PARTIAL | RE | Ø |
| MA-17-0252 | 3562 | Restart preference jiná osa než vnitřní Tempo | PARTIAL | PARTIAL | RE | Ø |
| MA-17-0253 | 3564 | AI před další rally role-specific accelerate/natural/delay | IMPLEMENTED | IMPLEMENTED | RE | Ø |
| MA-17-0254 | 3564 | Taktika zrychlit recovery limit/momentum, zpomalit own reset/momentum disruption | PARTIAL | PARTIAL | RE | Ø |
| MA-17-0255 | 3564 | Rozhodnutí z nedokonalého odhadu únavy obou, preferencí, minulosti a skóre | PARTIAL | PARTIAL | RE T17-2 | Ø |
| MA-17-0256 | 3564 | Gameplan, mental state, vzorec, prompts/penalties zohledněny | PARTIAL | PARTIAL | RE | Ø |
| MA-17-0257 | 3564 | Intent může selhat a oba hráči těží ze stejného času individuálně | PARTIAL | PARTIAL | RE | Ø |
| MA-17-0258 | 3566 | Žádný magický přímý bonus za restart intent | IMPLEMENTED | IMPLEMENTED | RE | Ø |
| MA-17-0259 | 3566 | Účinek přes recovery/readiness a krátkodobý rhythm disruption | PARTIAL | PARTIAL | RE | Ø |
| MA-17-0260 | 3566 | Rhythm závisí na expectation/adaptability/Focus/Composure/Self Control a slábne | NOT IMPLEMENTED | NOT IMPLEMENTED | RE | Ø |
| MA-17-0261 | 3568 | Rozlišit přirozeně delší reset versus time-wasting | NOT IMPLEMENTED | NOT IMPLEMENTED | RE | Ø |
| MA-17-0262 | 3568 | Verzovaný conduct resolver objektivní evidence a zásahy, ne čtení myšlenek | NOT IMPLEMENTED | NOT IMPLEMENTED | RE | Ø |
| MA-17-0263 | 3568 | Tempo eskalace none→prompt→Warning→Stroke a mutations | NOT IMPLEMENTED | NOT IMPLEMENTED | RE | Ø |
| MA-17-0264 | 3570 | Review/court-clean/ball/medical/procedure samostatné časové události | PARTIAL | PARTIAL | TL RE | Ø |
| MA-17-0265 | 3570 | Po objective delay nepřipočíst novou plnou interval/recovery podruhé | PARTIAL | PARTIAL | TL RE | Ø |
| MA-17-0266 | 3572 | Pracovní běžná mezera 8–18s, mean kolem13 | PARTIAL | PARTIAL | RE BENCH | Ø |
| MA-17-0267 | 3572 | Krátká 5–9s, fyzický reset 15–25s, >30s objective/call nikoli hard cap | PARTIAL | PARTIAL | RE | Ø |
| MA-17-0268 | 3574 | Kalibrační provenance 392 gap sample omezený a directive bez univerzálního cap | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0269 | 3576 | Referee errors/profiles/VAR/higher conduct/geometry odloženy | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0270 | 3578 | Přesné transition matrix, sampling, pravděpodobnosti a conduct prahy otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0271 | 3582 | Game break i podporované zdravotní přestávky mezi rally | PARTIAL | PARTIAL | §16 TL ST | Ø |
| MA-17-0272 | 3582 | Stamina recovery elapsed-based bez resetu | PARTIAL | PARTIAL | ST §11 | Ø |
| MA-17-0273 | 3586 | Ruční výsledek Match Reconstruction, zdánlivá fakta hard constraints | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0274 | 3586 | Více skutečných validních full-match průběhů namísto hrubého dopočtu | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0275 | 3588 | Admin nastaví počet kandidátů pro každou rekonstrukci | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0276 | 3588 | Všechny splní hard facts, mohou se lišit time/rallies/performance/stamina | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0277 | 3590 | Nevybrané kandidáty preview nikdy nemění formu/stamina/health/stats/history | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0278 | 3590 | Explicitní výběr jednoho kandidáta commit s právě vlastními následky | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0279 | 3592 | Builder přesné hodnoty/ranges/min/max rozsáhlého podporovaného katalogu | PARTIAL | PARTIAL | RCN T17-3 | Ø |
| MA-17-0280 | 3592 | Vedle score/winner může constraint duration/forma/výkon | NOT IMPLEMENTED | NOT IMPLEMENTED | RCN T17-3 | Ø |
| MA-17-0281 | 3592 | Úplný katalog proměnných otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0282 | 3594 | Pre-match Form samostatně zadaná | NOT IMPLEMENTED | NOT IMPLEMENTED | RCN | Ø |
| MA-17-0283 | 3594 | Match Performance samostatný constraint | NOT IMPLEMENTED | NOT IMPLEMENTED | RCN | Ø |
| MA-17-0284 | 3594 | Post-match Form odvozená až z vybraného průběhu | PARTIAL | PARTIAL | RCN §11 | Ø |
| MA-17-0285 | 3596 | Společná prevalidace všech podmínek před hledáním | INCORRECT | INCORRECT | RCN T17-3 | Ø |
| MA-17-0286 | 3596 | Orange/red vysvětlení cause/impact/fix, hard error blokuje jen operační scope | PARTIAL | PARTIAL | RCN UI | Ø |
| MA-17-0287 | 3596 | Přesné náročnostní/pravděpodobnostní warning thresholds otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0288 | 3598 | Společný kompaktní přehled X kandidátů | PARTIAL | PARTIAL | RCN UI | Ø |
| MA-17-0289 | 3598 | Read-only detail s rally/timeline/stamina/form/health/decisions | PARTIAL | PARTIAL | RCN UI | Ø |
| MA-17-0290 | 3598 | Otevření detailu necommitne | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0291 | 3600 | Řaditelný seznam, default v pořadí nalezení | PARTIAL | PARTIAL | RCN UI | Ø |
| MA-17-0292 | 3600 | Další řazení p/alpha/time/performance a katalog otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0293 | 3602 | Významová editace nepřepisuje existing path, nová explicitní generate constraint | PARTIAL | PARTIAL | RCN UI | Ø |
| MA-17-0294 | 3602 | Původní preview historie k porovnání do potvrzení | INCORRECT | INCORRECT | R17RCN | Ø |
| MA-17-0295 | 3604 | Po potvrzení jen selected v autoritativní historii | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0296 | 3604 | Ostatní preview zahodit, samostatné uložení pouze explicitní | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0297 | 3606 | Průběžný progres a warning během hledání | PARTIAL | PARTIAL | RCN | Ø |
| MA-17-0298 | 3606 | Neforce, hard facts nezměnit; commit validního kandidáta | IMPLEMENTED | IMPLEMENTED | RCN | Ø |
| MA-17-0299 | 3606 | Nenalezení v omezeném search není důkaz nemožnosti | IMPLEMENTED | IMPLEMENTED | RCN | Ø |
| MA-17-0300 | 3606 | Forcing/fail-search policy otevřená (v71/v73) | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0301 | 3610 | p přirozená probability/frequency odlišná od delta/alpha | PARTIAL | PARTIAL | R17PROB | Ø |
| MA-17-0302 | 3611 | delta −1..+1 směr a vzdálenost od typické distribuce | NOT IMPLEMENTED | NOT IMPLEMENTED | R17PROB | Ø |
| MA-17-0303 | 3612 | alpha 0..1 magnitude, odlišná od p | NOT IMPLEMENTED | NOT IMPLEMENTED | R17PROB | Ø |
| MA-17-0304 | 3614 | Reference simulation distribution nenutit do Gaussu | PARTIAL | PARTIAL | R17PROB | Ø |
| MA-17-0305 | 3614 | Normalizace delta/alpha/multidimension/multimodal otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0306 | 3616 | Pracovní default 10, není pevný produktový count | IMPLEMENTED | IMPLEMENTED | RCN | Ø |
| MA-17-0307 | 3618 | Pamatuje naposled zvolený candidate count jako user default | NOT IMPLEMENTED | NOT IMPLEMENTED | R17RCN | Ø |
| MA-17-0308 | 3620 | Směr Validate/Calculate Probability/Generate Matching Scenarios oddělené | PARTIAL | PARTIAL | R17RCN R17PROB | Ø |
| MA-17-0309 | 3620 | k/N, interval uncertainty, nulový nález ne důkaz nulové probability | PARTIAL | PARTIAL | RCN §22 | Ø |
| MA-17-0310 | 3620 | Počet simulací/rare event/stat architecture otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0311 | 3622 | Směr early stop nevratně failnuté constraints a stále v denominatoru | NOT IMPLEMENTED | NOT IMPLEMENTED | R17RCN | Ø |
| MA-17-0312 | 3622 | Probability/candidate/landscape passes otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0313 | 3624 | Trvalá session přes zavření není povinná v PA | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0314 | 3626 | Kompaktní karta přesný obsah otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-17-0315 | 3628 | Další katalog, forcing, nearest-distance, probabilities, budgets, preview retention a UI detaily otevřené | UNDECIDED | UNDECIDED | M | Ø |

Dílčí vzorek celkem 315 ID, 282 účinných, 282 B / 282 C posouzených. M3487, M3536/3538, M3552/3556–58, M3520 základní joint load/time a M3570 navazují §16 (M3247–3274 a T/CT/RR), neopakujeme přesně identické položky. Další volné ID MA-17-0316. Pokryty výřezy §17.1–17.9, ne úplná atomární inventura; zbývá rozdělit složené podmínky, doložit U a reálné product paths. Navazuje §18 ranking.

## Residual R17SCOPE/STEP/EFFORT/TASK/DESKTOP/CB/IV/AI · §17.1–6.2 · 23.12. 18:34 CET

**R17SCOPE:** B/C [Admin authoritative simulation API](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_authoritative_simulation.py) exposes separately next match/slot/day/round/tournament/week/season previews and full target. GS selection within frozen slot positive; arbitrary union of selected objects and time range prerequisite graph is not a general Custom scope in either pin (grep custom.scope/custom_simulation and actual command catalog); P 0031. No need force prerequisite for unrelated future event, see §13 T13-5 and T17-1 product scheduler.

**R17STEP/EFFORT:** [Match Lab API](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_match_test_lab.py#L26-L120) read-only complete run/session/compare operations; [service](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/match_test_lab_service.py#L512-L567) runs full MatchEngine for each seed (max 100 unique seeds). No Lab live persistent rally step command (N 0038). Stock [AuthoritativeNextRallyCommand + LiveRange](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py#L310-L347) CAS exact group/revision/input, actual Next Rally/Simulate Game/Rest; UI explicit buttons, not automatic live per-rally playback scheduler. [SavedTourMatchDetailPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedTourMatchDetailPage.tsx#L118-L132) uses 1000/speed timer to next archived rally, pauses on game end, read failure or scope change; read-only archive and single actual step distinct, P 0045/46/48/49. No health/exception auto stop (N 0050, §16 R16HEALTH). Replay changes presentation but not sport; do not treat as live Auto Play parity. No pre-rally manual effort or gameplan field in actual command API (grep override/lock names and runtime kernel), no one-shot/locked Admin provenance or resulting future transition in Lab or native stock Run, N 0051–56. Gameplan and effort calculation exists (§11/17), not a manual override. Recommend immutable contextual proposed action with one-rally scope or explicit lock; compare no-op intervention vs auto exact outcomes once implemented, no change to rules.

**R17TASK:** [GlobalSimulationTaskCenterPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/GlobalSimulationTaskCenterPage.tsx#L129-L261) persisted progress receipts, exact scope and recovery diagnostics, not actual important-sport-moment stream; [AdminSimulationMonitor](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AdminSimulationMonitor.tsx#L78-L97) observes terminal states with summary link and dismiss notices. No live result/record feed (073 N), monitor separate from World Event Log/Notification Center not full integrated feed (074 P). [FullSimulationSummary](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FullSimulationSummary.tsx#L7-L62) legacy frozen tournament IDs/champion/finalist plus reason/target, explicitly missing ranking changes/watched/notifications. [NativeTaskSummary](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FullSimulationTasksNative.tsx#L132-L176) counts and IDs, explicitly lacks tournament names/winners/ranking changes/watched events. [TaskCard](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/FullSimulationServerTasks.tsx#L222-L224) terminal details close/reopen without confirmation, separate from Save; P 085/87. No digest of red/orange instances and Future Locks links (086 N; digest provisional direction M3380, not PA blocker). TaskCenter covers simulation, no unified import/export/validation task registry (104 N, §24 archive source separately). Branch-local pending guard [full_simulation_command_scope](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/full_simulation_command_scope.py#L22-L36) rejects restoring exact pending task branch; global all_runs lease guards execution only, not blanket proof of editing unrelated Runs while task holds writer lease. P 107, not confirmed concurrent edit end-to-end. Existing independent fork from Saved (§7), safe stop and cancel controls, but no combined conflict-aware fork/stop/cancel selection and revalidation of queued conflicting edit; 113 P/114 N, latter strong provisional direction. Do not equate SQLite single writer lock with conflict policy.

**R17DESKTOP/CB:** SPA [RunNavigationSafeguard](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunNavigationSafeguard.tsx#L138-L172) native browser unsaved beforeunload only; background task persistent backend and explicit safe stop exist, but no exact three-choice native Windows close dialog incl after-current-match Recovery Draft; P 117. No tray icon/status/system alert or dedicated safe terminate-engine action (N 118/119; §27.23 shell). Ordinary PA one all_runs execution lease [actual guard](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/full_simulation_execution_guard.py#L41-L72); Lab batching independent read-only full MatchEngine, I 124. No Candidate Branch scheduling Auto, sequential, lockstep by week/season, queue concurrency 1/2/4/Auto nor parity across these schedules (095,125–130 N; future scope per v81, not ordinary PA blocker). Individual deterministic process/slot evidence does not prove candidate scheduler parity; no reason to rerun big seasons.

**R17IV/AI:** C [native portfolio preferences](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_entry_portfolio.py#L700-L737): actual player/Edition score, interested and hashed evidence over original decision+observation; [resolve_entry_portfolio](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_portfolio.py#L145-L218) shared complete frozen choices, score order, locks/confirmed preserved. §15 R15A narrow per-slot lock; B older explicit entry review with operator+reason. No general player/event/decision stop filter or persistent branch setting and disable/resume (133–135 N). Saved/context guards and read-only navigation support part of 141, but no actual Filter setting; no generic auto vs intervene same-AI-choice equivalence (142 N, no claim of actual differing result). Actual score ranking and legacy entry_probability are distinct from win probability; no product-wide user option comparator. C [Saved Entry History](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_entry_history.py#L65-L140) public edition/time revision list only, no full Admin filters or explanatory historical scores/inputs. Frozen receipts support historical no-recalc, but hash of observation doesn't make explanation readable; P 151/52/53/55/56, not false percentages verified. No actual contextual alternatives pro/con and realism severity yellow/orange/red, explicit override of severe-but-possible choices (154/57/58 N); existing advisory vs blockers in driver separate (160 P, not that specific realism exception). [Match Lab saved player import](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_match_test_lab.py#L105-L119), Tournament Lab copy Saved Revision endpoint, Player Lab import provide partial copy path, not pending actual AI decision context with all eligible choices+seed, P 162. Dated v81 mandate remains. Recommendation: minimally freeze actual option evidence from feasible decision and expose at existing review point, not generic modal on every rally; add parity check when ordinary native Full Simulation works; do not change weights or invent explanations.

**Lokátory:** M3286 scope intro→0001–13; M3308/09 table header→0021–31; M3321 ranges intro→0035–38; M3357 progress intro→0068–73; M3404 allowed use intro→0105–07; M3434 scheduler intro→0125–30. Seven aliases; no new MA. 48 B/C U resolved, 267/282 assessed, U15/15. Remaining M §17.7–9, causal/probability and reconstruction next. No runtime tests, source evidence only.

## Residual R17PROFILE/CAUSE/RULES/RCN/PROB · §17.7–9 · 23.12. 18:38 CET

**R17PROFILE:** B/C production grep simulation_detail/detail_profile/simulation_level/fidelity plus actual Run policy and match setup: no named versioned Run detail-level configuration selecting supported model composition. [RallyCalibrationProfile](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/control.py#L10-L60), [EffectiveMatchStaminaSnapshot](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/stamina.py#L86-L110) and match model/RNG provenance exist for exact component, not a configurable detail profile of full Run (N 0165/66; 0167 P). No imposition of undecided named presets or reduced history; D07 complete match logs applies. Recommendation: versioned immutable model-composition manifest (initially one supported profile) before adding selectable speeds/fidelity; optimization preserving output distinct from reducing detail. Independent #2393–95 performance proposals do not establish changed approved sport model.

**R17CAUSE:** [MatchEngine base_strength](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L1882-L1901) weighted seven aggregate skills plus form/sharpness/fatigue/health/travel. [Opening control](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/match_engine.py#L2838-L2869) distinct serve and return role weights but adds role_edge alongside probability logit derived from broader strength. Thus several skill families causally enter both the base signal and role signal; not proof of prohibited actual double reward (intentional role-specific residual effects may be justified), but no explicit causal ledger or calibrated single-contribution decomposition. P 0204, recommend attribution trace and perturbation test before calibration of new weights. N 0201 explicit third role Constraint limiting achievable execution on weakness: weighted sum permits compensation, clamps on aggregate/effort are not per-context constraint-attribute caps, no such role found. §11 attribute projection collapse earlier finding, §17 T17-2 direct health/fatigue context doesn't propagate to readiness in probe, no new test. Generic canonical context [participant_with_state](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_match_state.py#L53-L62) maps form/sharpness/fatigue; health/travel bonus fields available but not automatically complete source (see §5/11). Financial Level explicitly unknown in [turn_pro_perception](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_perception.py#L150-L161), §19 T19-1; no longer-break recovery modifier (N 0207, not a claim that match engine incorrectly adds one). No invented weights.

**R17RULES:** [RallyRulesResolution](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rally_rules.py#L281-L326) frozen context, validates initial/final calls equal resolver derived ground truth; current no referee-error or review supported, so P 0240 current protection only, future review not required for PA. [ExternalInterruptionRuleContext](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/rally_rules.py#L129-L136) only during_live_rally=True and neither_player_at_fault=True; actual external live interruption and Yes Let modeled, after-normal-rally external incident separate path absent, N 0243. Not observed score rollback; §16 R16HEALTH same structural absence for late side incident, do not duplicate ID.

**R17RCN:** [AuthoritativeSimulationPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AuthoritativeSimulationPanel.tsx#L3250-L3275) actual "Edit constraints and regenerate" clears reconstructionReview and selected candidate; new preview success replaces current review (#L1334–1364). No locally available old candidate set for comparison until match confirmation, explicitly contradicts mandatory M3602 (INCORRECT 0294, UI working preview, not corruption of Saved match). Server regenerates deterministic prior candidate set on same exact scoped inputs but no user history UX; session durability after window close offscope. [State reset](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AuthoritativeSimulationPanel.tsx#L728-L736) sets candidate count to 10 on context reset; no saved last used user default (N 0307, provisional strong direction). [Actual builder](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py#L2980-L3101) 40–400 max scoped deterministic seeds, per try full staged match and rollback, then test constraints, stop on enough candidates; response attempted/found, explicit warning probability estimates unsupported. No separate Validate Constraints and Calculate Probability (T17-3 prevalidation gap), P 0308 because Generate Matching exists. N 0311 early stop on irreversible constraint failure within a match and proper probability denominator; future direction, not requirement to implement to first PA now. Never use count found/attempted from adaptive stopped candidate search as calibrated p without method. Preview remains isolated, confirm recomputes exact selected candidate. Recommendation: in-memory review stack bound to frozen match input; preserve old verified preview until explicit confirm, separate independent fixed-design probability analysis later. No need force impossible result.

**R17PROB:** B/C [MatchLabService.run](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/match_test_lab_service.py#L518-L567) actual independent specified seeds (max100), records all results including duplicates of outcome, wins count, retirement count, mean rally/time, distinct result fingerprints. Empirical sample not forced normal; but no reference distribution contract/uncertainty or full δ/α metrics in relevant production code or reconstruction result. P 0301/04 (actual counts/raw samples narrower than reference authority), N 0302/03. §22 full Forecast/Rare Event accelerator outside PA, M3614 calibration exact method explicitly open; no invented delta/alpha formula. Distinguish natural frequency from deviation and avoid treating sample zero as proof impossibility.

**Lokátory:** M3487 summary of rally model → 0175–82 and §16 log; M3502 Rally Setup list intro → 0191–98; M3536 mechanism/attribution → §16/0102–07 and §17/0229–30; M3556/58 → §16/0115–19/0130 and §17 readiness (T17-2); M3608 probability list intro → 0301–04. Six aliases, 13 physical locators reconciled across §17. No new MA/tests. All 282 recorded E B/C assessed, U0/0 (315 IDs), semantic complete inventory still open. Next §18.
