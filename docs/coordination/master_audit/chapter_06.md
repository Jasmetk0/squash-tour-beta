# §6 · Čas, sezony a aktuální bod historie — rozpracováno

[Osnova](chapter_index.md) · [Metodika](README.md) · [§3](chapter_03.md) · [§4](chapter_04.md) · [Zdroje](source_registry.md)

**23. 12. 2026 · dílčí inventura prioritních časových typů a vstupů.** B fa4cd02dc5227768f75b3d12d3501a40ded30a68; C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. Oddělit Run matematiku, obecný Product Run, nativní Gen II a úplný sportovní průchod. W je délka roku/sezony, O offset, week logický týden. Nepřičítat opakování §3 jako nové požadavky celkového Masteru. Dvě nové úzké sondy v existující službě; V09–24 ze §3 neopakovány.

## Evidence a nálezy

### FIND-06-001 · P1 · Platný Earth roční štítek blokuje běžný Entry Timing

**Reprodukováno B/C; T06-1.** Clock W52 O1, start 2000, dvě sezony. RunCalendar.label(0) vrací 2000. Založen prázdný Product Run s tímto clockem; přímo přes generickou Package service importován validní Calendar Package s metadata.season=2000 a jednou Edition cup-one (week 10, year 2000/week 10, unranked, MD2). Preview bez invalid/conflicts (B bez date-review, C úspěšný date-review); potvrzení úspěšné. RunEditionEntryTimingService.inspect na obou pinech vyhodí ValueError **Entry timing requires an explicit year/year season**, protože _context rozděluje projekci na dva celočíselné roky a vyžaduje následující rok +1. Přímý [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_edition_entry_timing.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_edition_entry_timing.py#L70-L94); [C HTTP](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_run_packages.py#L60-L101) mapuje ValueError na 409. Jde o problém vstupní souhry, nikoli tvrzení, že konkrétní nativní ATP profil používá tutéž cestu nebo že W52 aritmetika nefunguje. Dlouhý label v druhé sondě inspect projde, ale nezaručuje stejný season identifier jako jednoletý Run label.

### FIND-06-002 · P1 · Explicitní konverze v C opraví event, projekce stále nese původní clock

**Reprodukováno B/C; T06-2.** Stejný cílový W52 O1, import zdrojového W61 O37 a dlouhého štítku 2000/2001. Source Edition SW10 = Year 2000/W46. V B celé preview bez konfliktů, confirm uloží původní W46. V C explicitní correction {"calendar-probe/cup-one":10} ukáže původní W46 -> cílový W10 a uspěje. Oba project_calendar vrátí calendar.metadata.total_season_weeks=61 a season_start_year_week=37 v Run-owned kalendářním objektu; event C již year_week=10 (správně), B year_week=46 (nesoulad vůči cílovému clocku). Save + znovu otevřená fyzická SQLite oba stavy zachová, fingerprint shodný. Metadata jsou původní zdrojová; správná provenance je důležitá, ale projekce je nerozlišuje jako samostatnou source vs effective metadata. [C projection](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_package_run_adapter.py#L155-L244) vytváří SeasonCalendar z původní metadata entity. [C entry timing](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_edition_entry_timing.py#L70-L94) naproti tomu řeší Saved Run clock; nevydáváme nález za prokázaný chybný sportovní výsledek. Zkontrolovat spotřebitele kalendářní projekce a UI, nikoli tiše upravit zdrojový dokument.

| Probe / pozorování | B | C |
|---|---|---|
| T06-1 clock.label(0) | 2000 | 2000 |
| Import validního jednoletého labelu | OK | OK |
| Entry timing inspect | ValueError | týž ValueError |
| T06-2 source SW10/W46 -> target SW10/W10 | review chybí, přijato beze změny | explicitní review a potvrzení W46 -> W10 |
| Target W/O | 52/1 | 52/1 |
| Projektovaná metadata W/O | 61/37 | 61/37 |
| Projektovaný event year_week | 46 | 10 |
| Save/reopen fingerprint | shodný | shodný |

23. 12., Python 3.12.16 Linux, dočasná SQLite, žádné runtime změny. Reprodukční postup: repo a RunContainerCreationService s RunCalendar(52,1,2000,2), CanonicalPackageDocument id calendar-probe typu Calendar, dvě entities: calendar.metadata s season a SeasonCalendarMetadata(source W/O,event_count=1), cup-one jako calendar.event.v1 se SeasonCalendarEvent payload (template_id cup-test, CZE, Europe, MD2, unranked). Service.preview a service.confirm s přesnými head/draft/state/preview fingerprints. T06-1 label 2000, source 52/1 a year_week 10; T06-2 label 2000/2001, source 61/37 a year_week 46. C předat uvedenou calendar_weeks correction do obou metod, v B parametr neexistuje. Projekce CalendarPackageRunAdapter.project_calendar; inspect RunEditionEntryTimingService; Save přes RunWorkingDraftService a reopen repo ze stejné SQLite. Sonda se liší od dřívější C test_calendar_import_target_guard: ten ověřil přemapované event fields po reopen, nikoli W/O projekce ani jednoletý štítek. B/C je ověřen přímo ve službě, ne novým browser testem.

### FIND-06-003 · P1 · Boční omezení společného SeasonCalendar u obecného W

**Statický známý limit, nikoli nová regrese.** [RunCalendar](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/calendar/run_calendar.py#L20-L115) dovolí kladné W bez FAX stropu; [CalendarEvent B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py#L190-L220) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/models.py#L190-L220) nese le=61 pro týden; C date review explicitně blokuje end>61 a roky mimo 1900..2100. §3 V21 ověřil prodloužení W80 O40, ne odehraný turnaj od W62. Produkt nepotvrdil univerzální maximum W. Korektní bezpečný blocker je lepší než tichý posun, ale podporovaný Run rozsah a podporovaný sportovní rozsah musí být uživateli oddělené. Pro PA prioritně skutečný W52 a W61, bez slibu univerzální W80 hratelnosti. Nezvyšovat stropy prostou globální náhradou čísla.

## Podklady pro hodnocení

- K · §3/K a V09–24: aritmetika 52/1, 52/35, 61/37, 7/3 všech týdnů; metadata, odmítnutí chybných, W80 prodloužení metadat; ne plná simulace. [B/C RunCalendar](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/calendar/run_calendar.py#L126-L221). V07 a V14–16 doložily explicitní legacy metadata a selhání vadného pole.
- VW · [§2](chapter_02.md), V01–08, W2, H, FIND-02-003; starší bezpečné čtení Saved historie není plný time machine libovolného W. [B/C RunPage](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunPage.tsx#L364-L407), Managed Viewer na C samostatný.
- WK · [B/C Week command](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_week_transition.py), [B/C DB readiness/preview](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/authoritative_week_transition.py). Legacy RankingWeek command vyžaduje stejnou sezonu a consecutive, výslovně zmiňuje W61; neprokazuje obecnou nativní W52/61 kauzalitu.
- SL · [B freeze/accept slot](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_global_slots.py#L1120-L1380), [C modul](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_global_slots.py), [B apply_global_slot](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_global_slot_service.py#L181-L265), [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_global_slot_service.py). Freeze slot, accept next-match nebo skupina, persistence checkpoint a fault injection existují; neprokazují celý katalog entry/freeze/publication ani všechny batch hranice. Detail navázat v §13/15/17.
- SE · [B/C ordinary season transition](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/ordinary_season_transition.py#L440-L489) stage closure ranking, closure package, sporting, lifecycle, health, ranking a fault after_staging; [B/C final closure](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/final_season_transition.py#L211-L332), [C L5 blockers](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L1387-L1460). C [N](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L64-L76) dvě sezony 10 516 zápasů, Replay memory guard neprošel. Není kompletní runtime důkaz každé vrstvy.
- RI · [B RunPackageService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_package_service.py#L199-L312), C [date review](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_import_review.py#L25-L193), C [guard tests](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_import_target_guard.py). #2378 import correction na C byte-identická s odděleným headem 68083d4d, #2377 Saved blocker obdobně s 1dd348fa (viz §4); přímý fb734d9d má pouze bounds guard, B jej nemá, #2107 otevřen. Výslovný přesun validuje entry_timing, neexistující explicit timing u Q blokuje přesun, existující entry review/fixovaný reference fixture se nepřesouvá. Nezaměnit kód a napsané testy za vykonaný výsledek.
- AG · §9–11: korektní věk != kalibrovaná roční změna development. Dosud neprokázané společné jednotky a plná slotová návaznost.
- EX · §3/V17–24: extension metadata, atomická aktualizace víc branchí, starý replay, čekající příkaz, odmítnutí stale review, bez nové simulace. Completed Run vyžaduje výslovné pokračování; existenci všech následných hranic na novém nativním writeru nelze odvodit z metadata extension.

## Doporučení (nikoli rozhodnutí vlastníka)

PROPOSAL-06-001: normalizovat identity časových bodů z RunCalendar (season_index + season_week) namísto parsování zobrazovacího labelu v entry service. Pro UI label nechat samostatně, explicitně udržet staré YYYY/YY a YYYY/YYYY; testovat W52 O1, W52 O35 a FAX O37. Výhoda: sjednocení ATP/FAX, cena: řízená kompatibilita uložených Package a entry identity, žádná skrytá migrace. PROPOSAL-06-002: oddělit immutable source calendar evidence od effective Run clock v projekci. Preview dosahuje explicitního přemapování, export/Viewer a downstream služby musejí číst jasně označenou efektivní polohu. Zachovat source metadata i audit korekce; testovat T06-2 přes skutečný Viewer/entry. PROPOSAL-06-003: P0 nejprve situace, jež blokují celý sportovní průchod (transition order, slot dependencies, časový offset a přihlášení) před barvami a formátováním. Ověřit konkrétní W52/O1 a W61/O37 nativní Admin kariéry s uložením, další sezonou a úplnou historií.


## Inventura (dílčí průřez podkapitol)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-06-0001 | 1031 | Čas vyjádřen rokem a týdnem bez civilních dnů | IMPLEMENTED | IMPLEMENTED | K | Ø |
| MA-06-0002 | 1031 | Year Week platný dle Run W | PARTIAL | PARTIAL | K F3 R6G | Ø |
| MA-06-0003 | 1031 | Season Week platný dle Run W | PARTIAL | PARTIAL | K F3 R6G | Ø |
| MA-06-0004 | 1033 | Dopředná transformace Y+floor(k/W), 1+k mod W | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V13 | Ø |
| MA-06-0005 | 1033 | Inverzní převod podle téhož W/O | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V13 | Ø |
| MA-06-0006 | 1033 | Absolutní týdenní vzdálenost ze stejného clocku | PARTIAL | PARTIAL | K WK | Ø |
| MA-06-0007 | 1033 | Bez globálních konstant v časových spotřebitelích | PARTIAL | PARTIAL | F1 F2 F3 WK R6G | Ø |
| MA-06-0008 | 1035 | FAX výchozí W61 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V07 V12 V13 | Ø |
| MA-06-0009 | 1035 | FAX výchozí O37 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V07 V13 | Ø |
| MA-06-0010 | 1037 | FAX SW1 -> Y2000/W37 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V13 | Ø |
| MA-06-0011 | 1038 | FAX SW25 -> Y2000/W61 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V13 | Ø |
| MA-06-0012 | 1039 | FAX SW26 -> Y2001/W1 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V13 | Ø |
| MA-06-0013 | 1040 | FAX SW61 -> Y2001/W36 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V13 | Ø |
| MA-06-0014 | 1042 | Uložit birth_year | PARTIAL | PARTIAL | §10 | Ø |
| MA-06-0015 | 1042 | Uložit birth_year_week | PARTIAL | PARTIAL | §10 AG | Ø |
| MA-06-0016 | 1042 | Platnost narození dle Run clocku | PARTIAL | PARTIAL | §10 AG | Ø |
| MA-06-0017 | 1042 | Sezonu a SW narození dopočítat z identity | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0018 | 1042 | Nepoužívat přesné datum narození | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0019 | 1042 | Import identity bez skryté změny pořadí/datu narození | NOT IMPLEMENTED | NOT IMPLEMENTED | R6F §4/F2 R4P | Ø |
| MA-06-0020 | 1042 | Import identity bez skryté změny věku | NOT IMPLEMENTED | NOT IMPLEMENTED | R6F §4/F2 R4P | Ø |
| MA-06-0021 | 1042 | Transformace identity viditelná a potvrzená nebo nekompatibilní | NOT IMPLEMENTED | NOT IMPLEMENTED | R6F §4/F2 R4P | Ø |
| MA-06-0022 | 1046 | Viewer libovolný dokončený vygenerovaný week | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0023 | 1048 | Viewer právě probíhající aktuální week | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0024 | 1048 | Aktuální week ukáže dokončené uložené zápasy/kola/turnaje | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0025 | 1048 | Nedokončené části označit ongoing/pending | PARTIAL | PARTIAL | R6G current week | Ø |
| MA-06-0026 | 1050 | Budoucí nezahájený week nelze otevřít jako Viewer stav | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0027 | 1052 | Dokončený week reprezentuje stav před dalším weekem | PARTIAL | PARTIAL | VW WK | Ø |
| MA-06-0028 | 1052 | Výsledky/ranking/statistiky/záznamy do konce týdne | PARTIAL | PARTIAL | VW WK | Ø |
| MA-06-0029 | 1054 | Week bez turnaje/zápasu zpracovat | PARTIAL | PARTIAL | WK SE | Ø |
| MA-06-0030 | 1054 | Prázdný week stárnutí podle birth week | PARTIAL | PARTIAL | WK AG | Ø |
| MA-06-0031 | 1054 | Prázdný week vznik nových 15letých prospectů | PARTIAL | PARTIAL | §9 AG | Ø |
| MA-06-0032 | 1054 | Prázdný week vývoj hráčů | PARTIAL | PARTIAL | WK AG | Ø |
| MA-06-0033 | 1054 | Prázdný week nový Official snapshot i beze změny pořadí | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0034 | 1058–1067 | Historický Viewer nezobrazuje pozdější výsledky/vygenerované informace | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0035 | 1060–1065 | Historický ranking k vybranému týdnu | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0036 | 1060–1065 | Historické statistiky k vybranému týdnu | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0037 | 1060–1065 | Historické H2H k vybranému týdnu | PARTIAL | PARTIAL | R6C §21/HC | Ø |
| MA-06-0038 | 1060–1065 | Historický profil k vybranému týdnu | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0039 | 1069 | Výchozí nejnovější uložený bod Viewer Branch | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0040 | 1069 | Historický week volený ručně | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0041 | 1071 | Budoucí Edition viditelná pouze pokud tehdy oznámena | INCORRECT | PARTIAL | R6C §13/T13-1 PUB | Ø |
| MA-06-0042 | 1071 | Ukázat jen tehdy známé veřejné údaje | INCORRECT | PARTIAL | R6C §13/T13-1 PUB | Ø |
| MA-06-0043 | 1071 | Neukázat interní plán/neoznámené změny/později odvozená data | INCORRECT | PARTIAL | R6C §13/T13-1 PUB | Ø |
| MA-06-0044 | 1071 | Přesný layout veřejných budoucích detailů odložený | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0045 | 1075 | Společný season/week ovladač na každé Run stránce | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0046 | 1075 | Globální stránky bez Runu žádný ovladač | INCORRECT | INCORRECT | R6G ViewerTopbar | Ø |
| MA-06-0047 | 1075 | Kompaktní popisek respektuje formát | PARTIAL | PARTIAL | R6G display fixed | Ø |
| MA-06-0048 | 1077 | Ovladač pouze prohlížení, bez mutace/přepočtu | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0049 | 1079 | Výběr sezon a 1..W podle Run clocku | PARTIAL | PARTIAL | K VW | Ø |
| MA-06-0050 | 1079 | Označit skutečný aktuální bod | PARTIAL | PARTIAL | VW R6G | Ø |
| MA-06-0051 | 1079 | Významové stavy dostupných weeků | PARTIAL | PARTIAL | VW R6G | Ø |
| MA-06-0052 | 1079 | Viewer povolí jen veřejně dostupné body | PARTIAL | PARTIAL | VW R6G | Ø |
| MA-06-0053 | 1079 | Admin může do podporovaného budoucího plánování bez simulace | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0054 | 1083 | Viewer nejnovější PRESENT, starší PAST | PARTIAL | PARTIAL | VW R6G | Ø |
| MA-06-0055 | 1084 | Admin PRESENT aktuální, PAST starší, FUTURE plán | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0056 | 1086 | Kliknutím PAST/FUTURE návrat prohlížení do PRESENT | PARTIAL | PARTIAL | R6G selectPresent | Ø |
| MA-06-0057 | 1088–1094 | Viewer volba Roční/Sezonní/Obojí | NOT IMPLEMENTED | NOT IMPLEMENTED | R6G no format preference | Ø |
| MA-06-0058 | 1094 | Formát nemění historický bod ani data | NOT IMPLEMENTED | NOT IMPLEMENTED | R6G no format preference | Ø |
| MA-06-0059 | 1096 | Výchozí Viewer Roční | NOT IMPLEMENTED | NOT IMPLEMENTED | R6G no format preference | Ø |
| MA-06-0060 | 1096 | Uložit globální preferenci Viewer formátu | NOT IMPLEMENTED | NOT IMPLEMENTED | R6G no format preference | Ø |
| MA-06-0061 | 1098 | PA Admin primárně sezona+SW | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0062 | 1098 | PA Admin sekundárně rok+YW, není třeba duplikovat | PARTIAL | PARTIAL | VW | Ø |
| MA-06-0063 | 1098 | Kalendář/plánování sezonní i roční pohled | PARTIAL | PARTIAL | K RI F1 F2 | Ø |
| MA-06-0064 | 1102 | Samostatný automatický Week Transition | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0065 | 1102 | Week Transition není Simulation Slot ani se do nich počítá | PARTIAL | PARTIAL | WK SL | Ø |
| MA-06-0066 | 1104 | Transition staging před validací a jediným commitem | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0067 | 1104 | Pozdní chyba nepropustí částečný development/recovery/lifecycle/body/ranking | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0068 | 1108 | Preflight ověří uzavření dokončovaného týdne/prerequisites | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0069 | 1108 | Izolovaný kandidátní stav | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0070 | 1109 | Development podle policy dokončeného týdne | PARTIAL | PARTIAL | WK AG | Ø |
| MA-06-0071 | 1109 | Použije konečnou Form před návratem k normálu | IMPLEMENTED | IMPLEMENTED | R6A §11/D | Ø |
| MA-06-0072 | 1110 | Form se vrací dle mezi-týdenní policy | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0073 | 1110 | Případný decay Match Sharpness dle odchozí policy | IMPLEMENTED | IMPLEMENTED | R6A §11/D | Ø |
| MA-06-0074 | 1110 | Recovery Fatigue dle odchozí policy | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0075 | 1110 | Průběžné hojení zdraví | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0076 | 1110 | Žádný reset krátkodobých stavů | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0077 | 1111 | Nové konfigurace/policy aktivovat až po odchozím update | PARTIAL | PARTIAL | R6A §11/D §17 | Ø |
| MA-06-0078 | 1112 | Narozeniny při otevření cílového W | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0079 | 1112 | Noví 15letí prospecti při otevření cílového W | PARTIAL | PARTIAL | §9 | Ø |
| MA-06-0080 | 1112 | Další lifecycle změny při otevření W | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0081 | 1113 | Expirace starých výsledků atomicky | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0082 | 1113 | Aktivace splatných výsledků | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0083 | 1113 | Účinné disciplinární a korekční události | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0084 | 1114 | Právě jeden Official Ranking pro cílový W podle účinné policy | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0085 | 1115 | Vznik veřejných událostí a počátečního stavu | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0086 | 1116 | Závěrečná validace a commit, jinak nic | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0087 | 1118 | Zveřejnit až po úspěšném commitu, žádné candidate do Vieweru/Logu | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0088 | 1120 | Jediné týdenní vyhodnocení Financial Levelu | NOT IMPLEMENTED | NOT IMPLEMENTED | R6A §19/T19-1 | Ø |
| MA-06-0089 | 1120 | Přesné umístění Financial Level v rámci vrstev otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0090 | 1122 | Development update všech evidovaných hráčů | PARTIAL | PARTIAL | WK AG | Ø |
| MA-06-0091 | 1122 | Měnitelné sportovní hodnoty se mohou změnit či zůstat | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0092 | 1124 | Nevzít budoucí události do development | PARTIAL | PARTIAL | R6A §11/D §17 | Ø |
| MA-06-0093 | 1124 | Nové hodnoty účinné otevřením dalšího W | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0094 | 1124 | První současné události čtou společný nový stav | PARTIAL | PARTIAL | WK SL | Ø |
| MA-06-0095 | 1126 | Policy W21 neovlivní development W20, projeví se W22 | PARTIAL | PARTIAL | R6A §11/D §17 | Ø |
| MA-06-0096 | 1126 | Ranking policy W21 již v Official W21 | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0097 | 1126 | Dřívější bodová hodnota zachována podle pravidel vzniku | PARTIAL | PARTIAL | WK §18 | Ø |
| MA-06-0098 | 1128 | Recompute z autoritativních výsledků/platnosti/policy/korekcí | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0099 | 1128 | Nesouhlas snapshotu blokuje celý transition | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0100 | 1128 | Snapshot/points nelze ručně přepsat jako primární data | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0101 | 1130 | Krátkodobé stavy se mění i uvnitř weeku | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0102 | 1130 | Matematika a pořadí nezávislých podkroků odložené | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0103 | 1134 | Week obsahuje chronologicky uspořádané sloty | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0104 | 1134 | Jedna společná slotová osa světa/branche | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0105 | 1134 | Počet slotů od skutečné potřeby, ne fixní | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0106 | 1136 | Simulation Slot se nezaměňuje za fyzický/Q/seed slot | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0107 | 1138 | Souběžné události z různých turnajů ve slotu | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0108 | 1138 | Souběžné události stejný freeze slot-start snapshot | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0109 | 1138 | Výsledek jedné nemění vstupy jiné ve stejném slotu | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0110 | 1138 | Technické pořadí výpočtu nezvýhodňuje hráče | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0111 | 1140 | Los před svými zápasy | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0112 | 1140 | Feeder dříve než další kolo | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0113 | 1140 | Kvalifikace před potřebnými částmi main draw | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0114 | 1140 | Closure turnaje před návaznou operací | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0115 | 1140 | Přesný scheduler/katalog typů zaležitostí otevřen | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0116 | 1142 | Další slot až po všech povinných událostech | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0117 | 1142 | Konečný stav může být W/O | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0118 | 1142 | Konečný stav může být zrušení/přesunutí | PARTIAL | PARTIAL | R6H status/terminal | Ø |
| MA-06-0119 | 1144 | Atomická jednotka událost nebo kauzální/konfliktní skupina | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0120 | 1144 | Uložená nezávislá skupina přežije chybu jiné skupiny | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0121 | 1144 | Nevyřešené skupiny stále slot-start snapshot | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0122 | 1150 | Pouze už účinné změny při Slot-Start Activation | PARTIAL | PARTIAL | R6H due freeze | Ø |
| MA-06-0123 | 1151 | Freeze ověří prerequisites a splatné události | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0124 | 1152 | Výpočet staging bez přímého autoritativního zápisu | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0125 | 1153 | Konfliktní skupina společně vyřešena | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0126 | 1154 | Validovaný batch atomicky commit a nezávislé již potvrzené zachovány | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0127 | 1155 | Publish jen od již úspěšného commitu | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0128 | 1156 | Close Slot pouze po terminálních povinných událostech | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0129 | 1158 | Entry rozhodnutí stejný snapshot, atomický field batch | PARTIAL | PARTIAL | R6H frozen entry | Ø |
| MA-06-0130 | 1158 | Los z field až v následujícím slotu | PARTIAL | PARTIAL | R6H frozen entry | Ø |
| MA-06-0131 | 1160 | Sdílený zdroj/konflikt jeden atomický batch | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0132 | 1162 | Po skupině aktualizovat jen její vlastní výsledky/H2H | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0133 | 1162 | Agregát čeká na celý relevantní batch | PARTIAL | PARTIAL | R6H result closure | Ø |
| MA-06-0134 | 1162 | Známý feeder okamžitě doplnit, neznámý placeholder | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0135 | 1162 | Navazující zápas vyžaduje prerequisites a uzavření slotu | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0136 | 1164 | Retry stejných vstupů/modelu zachová seed i kandidátní výsledek | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0137 | 1164 | Nový seed jen relevantní změna či Resimulate | PARTIAL | PARTIAL | R6H seed | Ø |
| MA-06-0138 | 1164 | Hotové nezávislé skupiny při retry znovu neházet | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0139 | 1166 | Žádné přesné hodiny, jedna autoritativní osa | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0140 | 1168 | Procesní okno účinné na konkrétní slot hranici | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0141 | 1170 | Match Day Slot na jeden či více po sobě jdoucích globálních slotů | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0142 | 1170 | Pořadí zápasů dne určuje závislost | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0143 | 1170 | Pozdější zápas hráče v pozdějším slotu, čte fatigue/health | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0144 | 1170 | Další Match Day až po vyřešení potřebných předchozích zápasů | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0145 | 1172 | Globální scheduler topologicky respektuje dependencies | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0146 | 1172 | Nezávislé turnaje mohou sdílet slot, závislý až později | PARTIAL | PARTIAL | SL | Ø |
| MA-06-0147 | 1176 | Procesní okna mohou být sloty či jejich skupiny | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0148 | 1176 | Změny dostupnosti, přihlášení/odhlášení v oknech | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0149 | 1178 | Dřívější Q/MD okna před Redraw Cutoff dovolují celý redraw | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0150 | 1179 | Předposlední Q/MD okno Redraw Cutoff, seed cascade | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0151 | 1180 | Poslední Q/MD okno Draw Freeze, jen přímá náhrada slotu | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0152 | 1182 | Main Entry Window a Qualification Entry Window měřené ve weecích | PARTIAL | PARTIAL | RI F1 | Ø |
| MA-06-0153 | 1182 | Přihlašovací fáze nejsou jedno interní okno | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0154 | 1184 | AI smí měnit přihlášky v každém skutečném entry decision slotu | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0155 | 1184 | Každé okno mapovat k hranici globálního slotu | PARTIAL | PARTIAL | R6C §15/DP DR | Ø |
| MA-06-0156 | 1186 | Počet/názvy/délky časných oken, pravděpodobnosti otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0157 | 1190 | Season Transition z W na W1, nikoli další nezávislé hodiny | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0158 | 1190 | Season Transition zahrnuje běžné týdenní operace i closure | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0159 | 1192 | Všechny povinné události a závislosti terminální | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0160 | 1192 | Neuzavřené finále či prerequisite zablokují přechod | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0161 | 1192 | Červená chyba označí přesně blokující objekt | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0162 | 1192 | Turnaj se nesmí přeskočit při closure | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0163 | 1194 | Edition nesmí překročit Season W→W1 | PARTIAL | PARTIAL | RI F3 | Ø |
| MA-06-0164 | 1194 | Nepovolit potvrzení ani uložení přeshraničního plánu | PARTIAL | PARTIAL | RI | Ø |
| MA-06-0165 | 1196 | Atomicky aktivovat časově verzované policy nové sezony | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0166 | 1196 | Atomicky aktivovat Category a formát nové sezony | PARTIAL | PARTIAL | R6B §14/R4H | Ø |
| MA-06-0167 | 1196 | Dokončenou sezonu nepřepočítat pozdější policy | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0168 | 1196 | Zpětná změna skrze history/branch workflow | PARTIAL | PARTIAL | §7 | Ø |
| MA-06-0169 | 1198 | Předvyplnit body pokračujících Category z minulé sezony | PARTIAL | PARTIAL | §4 C2 | Ø |
| MA-06-0170 | 1198 | Tabulka nové sezony upravitelná bez změny staré | PARTIAL | PARTIAL | §4 C2 | Ø |
| MA-06-0171 | 1200 | Žádný univerzální reset světa/hráčů | PARTIAL | PARTIAL | SE AG | Ø |
| MA-06-0172 | 1200 | Reset pouze season-scoped Race či čítačů | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0173 | 1200 | Zachovat výsledky a platnost rankingu | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0174 | 1200 | Zachovat atributy/formu/únavu/zdraví/lifecycle | PARTIAL | PARTIAL | SE AG | Ø |
| MA-06-0175 | 1200 | Zachovat rivality a kontinuální stavy | PARTIAL | PARTIAL | R6B §21/RV | Ø |
| MA-06-0176 | 1202 | Season statistiky zmrazit před resetem | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0177 | 1202 | Kariérní statistiky bez resetu | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0178 | 1202 | Disciplinární postih pokračuje přes hranici | PARTIAL | PARTIAL | R6B §18/zero | Ø |
| MA-06-0179 | 1204 | Lehký Season Closure Marker, ne další úplný svět | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0180 | 1204 | Marker označí sezonu, branch a konečný uložený bod | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0181 | 1204 | Marker odkazuje na Season Closing Ranking | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0182 | 1204 | Marker uchová verze pravidel | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0183 | 1204 | Výsledky/statistiky/stavy z existující historie | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0184 | 1208 | Season staging ověří úplnost W a zákaz přeshraniční Edition | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0185 | 1209 | Closing Ranking podle odcházející policy včetně W | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0186 | 1210 | Zmrazit season summary a Closure Marker | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0187 | 1211 | Development a Between Week podle odcházející policy | PARTIAL | PARTIAL | SE AG | Ø |
| MA-06-0188 | 1212 | Aktivovat novou policy a výslovně season-scoped reset | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0189 | 1213 | Narozeniny/lifecycle/prospecti při W1 | PARTIAL | PARTIAL | SE AG | Ø |
| MA-06-0190 | 1214 | Official Ranking W1 podle nové policy | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0191 | 1215 | Vznik veřejných událostí a nového stavu | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0192 | 1216 | Zvalidovat a atomicky commit, jinak nic | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0193 | 1218 | Poslední sezona Completed po closure a validaci | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0194 | 1218 | Na poslední hranici neotevírat W1 ani další sezonu | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0195 | 1218 | Neprovést development/recovery pro neexistující další W | IMPLEMENTED | IMPLEMENTED | R6B final closure | Ø |
| MA-06-0196 | 1218 | Nevytvářet Official Ranking další sezony | PARTIAL | PARTIAL | SE | Ø |
| MA-06-0197 | 1220 | Budoucí vzdálená neúplnost neblokuje přechod | PARTIAL | PARTIAL | R6H transition scope | Ø |
| MA-06-0198 | 1220 | Materializovat plány nové sezony podle prerequisites | PARTIAL | PARTIAL | R6B §13/PL R4S | Ø |
| MA-06-0199 | 1222 | Schéma markeru a detailní season scope/UX odloženy | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0200 | 1228 | Jeden týden pro age/development = 1/W roku | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0201 | 1228 | Earth 52 a FAX 61 každý jeden rok věku | PARTIAL | PARTIAL | AG K | Ø |
| MA-06-0202 | 1228 | Více týdnů neznamená nechtěně více ročního development | PARTIAL | PARTIAL | R6A annual model | Ø |
| MA-06-0203 | 1230 | Společná age křivka, individuální odlišnosti | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0204 | 1230 | Roční trénink nenásobit W | PARTIAL | PARTIAL | R6A annual model | Ø |
| MA-06-0205 | 1230 | Historicky verzovaný model a korektní jednotky | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0206 | 1230 | Akutní zátěž/explicitní týdenní pravidla nedělit plošně W | PARTIAL | PARTIAL | R6A annual model | Ø |
| MA-06-0207 | 1232 | Default platnost bodů W týdnů s výslovným override | PARTIAL | PARTIAL | WK §18 | Ø |
| MA-06-0208 | 1232 | Default entry lhůty týdny stejné napříč W | PARTIAL | PARTIAL | RI F1 | Ø |
| MA-06-0209 | 1232 | Default disciplinární trest v týdnech stejné napříč W | PARTIAL | PARTIAL | R6B §18/zero | Ø |
| MA-06-0210 | 1232 | Neměnit bodové přidělení/okamžik první publikace | PARTIAL | PARTIAL | WK | Ø |
| MA-06-0211 | 1232 | Zvláštní PR politika rozhoduje o vlastní jednotce | NOT IMPLEMENTED | NOT IMPLEMENTED | R6B §18/PR | Ø |
| MA-06-0212 | 1234 | Vývojové koeficienty/kalibrace/deload otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0213 | 1234 | Kalendář nemůže přidat národní DNA ani obcházet potenciál | PARTIAL | PARTIAL | R6A annual model | Ø |
| MA-06-0214 | 1238 | Prodloužení rozšíří horizont všech branchí téhož Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | EX §3/V17 | Ø |
| MA-06-0215 | 1238 | Nemění aktuální bod ani minulost | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | EX §3/V17–22 | Ø |
| MA-06-0216 | 1238 | Nemění pevný W/O | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | EX §3/V17–22 | Ø |
| MA-06-0217 | 1238 | Samo nevytvoří sportovní hráče/výsledky/edice | PARTIAL | PARTIAL | EX | Ø |
| MA-06-0218 | 1238 | Plánování lazy inherited plans | PARTIAL | PARTIAL | R6B §13/PL R4S | Ø |
| MA-06-0219 | 1240 | Běžící/pozastavená úloha zachová původní cíl po prodloužení | NOT IMPLEMENTED | NOT IMPLEMENTED | R6E frozen target | Ø |
| MA-06-0220 | 1240 | Změna cíle pouze explicitní akcí | PARTIAL | PARTIAL | R6E retarget & terminal | Ø |
| MA-06-0221 | 1240 | Terminální úloha se neotevře a nespustí | PARTIAL | PARTIAL | EX | Ø |
| MA-06-0222 | 1240 | Další simulace novým příkazem | PARTIAL | PARTIAL | EX | Ø |
| MA-06-0223 | 1240 | Neterminální pozastavená úloha jen explicitní resume | PARTIAL | PARTIAL | R6E retarget & terminal | Ø |
| MA-06-0224 | 1242 | Prodloužení auditované validované metadata | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | EX §3/V17–24 | Ø |
| MA-06-0225 | 1242 | Prodloužení chrání read-only zdroje | PARTIAL | PARTIAL | EX | Ø |
| MA-06-0226 | 1242 | Prodloužení používá očekávanou přesnou verzi | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | EX §3/V18–20 | Ø |
| MA-06-0227 | 1242 | Prodloužení nesmí závodit se simulací | PARTIAL | PARTIAL | EX | Ø |
| MA-06-0228 | 1242 | Staré revize, fingerprinty a tehdejší rozsah neměnné | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | EX §3/V22 | Ø |
| MA-06-0229 | 1242 | Staré Closure Markers/rankingy/příkazy neměnné | PARTIAL | PARTIAL | R6E retarget & terminal | Ø |
| MA-06-0230 | 1242 | Completed explicitně otevře novou sezonu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R6E §3/V38 | Ø |
| MA-06-0231 | 1242 | Prodloužení Completed nezopakuje closure/body/development/recovery | PARTIAL | PARTIAL | R6E retarget & terminal | Ø |
| MA-06-0232 | 1242 | Metadata extension neznamená implicitní sportovní Save/resume | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | EX §3/V21 | Ø |
| MA-06-0233 | 1246 | Balíček poskytne kalendář/předvolbu nového Runu | PARTIAL | PARTIAL | §4 | Ø |
| MA-06-0234 | 1246 | Zkopírování vytvoří nezávislý snapshot s provenance | PARTIAL | PARTIAL | §4 | Ø |
| MA-06-0235 | 1246 | Earth balíček nepřepne rozehraný FAX clock | PARTIAL | PARTIAL | K RI | Ø |
| MA-06-0236 | 1248 | Konfliktní termíny a návaznosti viditelné před confirm | INCORRECT | PARTIAL | T06-2 RI | Ø |
| MA-06-0237 | 1248 | Week 58 nelze přímo importovat do W52 bez review | INCORRECT | IMPLEMENTED | RI §4 | Ø |
| MA-06-0238 | 1248 | Admin může vybrat platný nový termín | NOT IMPLEMENTED | PARTIAL | RI | Ø |
| MA-06-0239 | 1248 | Admin může vynechat postiženou položku | PARTIAL | PARTIAL | RI §4 | Ø |
| MA-06-0240 | 1248 | Znovu validovat závislosti entry a Q | PARTIAL | PARTIAL | R6C RI §4 | Ø |
| MA-06-0241 | 1248 | Nezávislý validní výběr může pokračovat | PARTIAL | PARTIAL | RI §4 F1 | Ø |
| MA-06-0242 | 1248 | Žádný skrytý modulo převod/ořez/poměrové roztažení | PARTIAL | IMPLEMENTED | RI | Ø |
| MA-06-0243 | 1248 | Nevyřešený konflikt blokuje jen relevantní operaci/skupinu | PARTIAL | PARTIAL | RI | Ø |
| MA-06-0244 | 1248 | Provázaný batch zůstává atomický | PARTIAL | PARTIAL | RI | Ø |
| MA-06-0245 | 1248 | Přesný původní→nový náhled před výslovným souhlasem | INCORRECT | PARTIAL | T06-2 RI | Ø |
| MA-06-0246 | 1248 | Efektivní datum po potvrzení odpovídá cílovému clocku | INCORRECT | PARTIAL | T06-2 jen event SW10 O1 | Ø |
| MA-06-0247 | 1248 | Run-owned kalendářní projekce rozliší zdrojový i efektivní clock | INCORRECT | PARTIAL | T06-2 F2 | Ø |
| MA-06-0248 | 1252 | Starý Run zachová původní W/O/rozsah | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V07 V14–16 | Ø |
| MA-06-0249 | 1252 | Nenačítat původní Run s novým Earth defaultem | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V07 V14–16 | Ø |
| MA-06-0250 | 1252 | Nepřepsat původní revize | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V07 V22 | Ø |
| MA-06-0251 | 1252 | Replay zachová původní význam | PARTIAL | PARTIAL | K SE | Ø |
| MA-06-0252 | 1252 | Chybějící metadata explicitní kompatibilní legacy cesta | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V07 V14–16 | Ø |
| MA-06-0253 | 1252 | Vadné přítomné metadata nevydávat za chybějící | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K §3/V14–16 | Ø |
| MA-06-0254 | 1254 | Časové operace používají Run clock v domain/persistence/bootstrap | PARTIAL | PARTIAL | K F1 F2 F3 R6G | Ø |
| MA-06-0255 | 1254 | Birth/age/generation/development prověřit podle W/O | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0256 | 1254 | Roční World data z mapovaného Year ne index+2000 | PARTIAL | PARTIAL | AG | Ø |
| MA-06-0257 | 1254 | Interpolation/fallback populace a ratingu nezměněny | PARTIAL | PARTIAL | R6C §5/R T05-3 | Ø |
| MA-06-0258 | 1254 | Termíny a entries používají Run clock bez rozporných labelů | INCORRECT | PARTIAL | T06-1 T06-2 | Ø |
| MA-06-0259 | 1254 | Ranking expiry/transitions používají Run clock | PARTIAL | PARTIAL | WK SE | Ø |
| MA-06-0260 | 1254 | Full Simulation cíle používají Run clock | PARTIAL | PARTIAL | EX | Ø |
| MA-06-0261 | 1254 | Historie/importy/UI časově konzistentní | INCORRECT | PARTIAL | T06-2 F2 R6G | Ø |
| MA-06-0262 | 1254 | Nepoužívat pouhou globální náhradu 61 | PARTIAL | PARTIAL | K F3 | Ø |
| MA-06-0263 | 1254 | Neoznačit planning-only W52 za hratelný | PARTIAL | PARTIAL | F1 | Ø |
| MA-06-0264 | 1256 | Přesná migrace/jednotky/koeficienty otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0265 | 1256 | Univerzální produktové min/max W neurčeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-06-0266 | 1256 | Backend bezpečně validuje podporovaný rozsah | PARTIAL | PARTIAL | K F3 | Ø |

Dílčí vzorek 266 ID, 257 účinných; audit B 257, C 257; verified B 21, C 21 včetně přesných převzatých důkazů §3. Zbývá U B 0/C 0 v evidovaném vzorku; další volné ID MA-06-0267. Nepřičítat souhrn uzavřených kapitol bez deduplikace a jemnější atomizace. §6.5–8 především statická mapa; pro PA nejprve §13–18 a konkrétní sportovní dependency důkazy.

## Residual R6A–E · 23.12., 17:26 CET · znovupoužití důkazů a hranice přechodů

**R6A – vývoj a policy.** [Legacy stage B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/player_sporting_state.py#L302-L360) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/player_sporting_state.py#L302-L360) stejný: terminal_players a completed context, predecessor policy pro development/recovery, target policy až v následném target state. §11/MA-11-0243–46 již staticky posoudily Form a Sharpness. Nativní [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_sporting_week.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_sporting_week.py#L172-L295) develop_and_recover odmítá skipped/future week mismatch, použije konečnou Form, roční threshold dělí 10000×W (18 bp ×61 → 1098 ročně, Form influence 244); až poté týdenní regrese Form, decay Sharpness při 0 zápasech a recovery Fatigue bez dělení W. C umí logical-week.v2 RNG, B starší source fingerprint. Základ přesně odpovídá jednotkám ročního očekávání, nikoli celý kalibrovaný model. OVR/potential gate nastává před výpočtem jednotlivých attributes, nikoli samostatná hard per-attribute cap; není prokázána stejná vývojová distribuce W52/61 ani celý lifecycle nových policy. Legacy [sporting.py](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/sporting.py#L565-L606) používá provisional weekly rate a RankingWeek. Aktivace všech policy není totéž co tento development adapter; proto P u širších invariantů. Financial Level zůstává explicitně unknown, §19/T19-1, žádný producent týdenního stavu; není zaměněn s prize money (mimo PA).

**R6B – hranice sezony.** [Ordinary staging](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/ordinary_season_transition.py#L440-L489) a [final closure](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/final_season_transition.py#L271-L332) B=C: final pouze closure a capture existing lifecycle/health, bez nového development/recovery. Nezobecňovat na každou native flavour; V38 exact short-original W4 potvrzuje bez následujícího W1/rankingu. [Season transition ranking](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_transition_ranking.py#L159-L211) načítá zeros k target week a [native CalendarDisciplinaryZero](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/calendar_official.py#L248-L265) měří duration v ordinals, ne resetem sezony; §18/T18-3 však prokázala chybějící zero v native Closing Ranking, ne chybějící týdenní expiry. Další disciplinární lifecycle a konkrétní default policy neprokázány. PR policy/absence/entry cases chybí (MA-18-0086–0115), proto N u zvláštní PR časové autority. Category a formát season activation má dílčí season tables/profiles, nikoli atomickou historickou hierarchii §14/R4H. Rivality mechanika nedoložená, kontinuita sportingu existuje §21/RV a SE. Lazy candidate plánování a explicitní C S2 fixture viz §4/R4S + MA-13-0072–79, ne obecný lazy materializer.

**R6C – již známé public/detail a procesní hranice.** T13-1 skutečně zveřejní neveřejnou budoucí Edition na obou pinech v generic Vieweru; C native už má notice předpoklady, tedy širší C P (ne V). MA-13-0191/0194/0227/0232/0245, žádné opakování sondy. §21/HC selected H2H omezený max8 Saved publikací ve W61 a zahrnuje W/O jako published outcome; ne historická bilance ke každému týdnu. §15 DP/DR MA-15-0222–35: Q/MD fáze, poslední dvě okna v domain, full redraw/cascade/frozen repair, ale nikoli důkaz plného mapování všech procesních oken na globální osu, ani opakovaných AI rozhodnutí v každém skutečném slotu; MA-06-0140/0147–55 P. B Package preview (§4/F1) validuje generic references, nikoli source→target termín či celý Q schedule; C explicitní correction vyžaduje valid timing a Q dependency, není plná coverage. §5/R,T05-3: interpolace existuje, native receipt provenance neúplná, legacy annual scalar path odlišné, proto P pro celkovou kompatibilitu.

**R6E – extension vs úloha, P1 omezení, nikoli poškození uložené historie.** [B extension guard](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_calendar_extension_commit.py#L283-L327) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_calendar_extension_commit.py#L283-L327) B=C, blokuje **každou neterminální FullSimulationTask i pending command**, tedy bezpečně neumožní požadovaný případ extension při paused/running, nikoli že by tiše změnil cíl. V23 již ověřil pending command guard. MA-06-0219 N pro souběžnou schopnost; Master M1240 ji předpokládá. [Task projection B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/full_simulation_tasks.py#L398-L432) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/full_simulation_tasks.py#L398-L432) používá pro historické úlohy **původní verified_revision_calendar**, ne aktuální rozsah; terminální summary fixní a continuation vyžaduje explicitní resume pod writer lock (§17, full_simulation_tasks.py#L604-L695). Legacy explicit retarget zachová původní command hash; nativní v4 target zatím frozen. Extension vytvoří nové parent-linked Saved revize, staré zůstanou (V17–22), V38 prokázala dokončení a zachování původní closure po extension i pokračování přes samostatný transition; není důkaz všech starých commands, rankingů a právě-jednou development/recovery při dlouhé nativní kariéře (P). Doporučení (není rozhodnutí): nejprve oddělit bezpečný pause-at-Saved boundary od změny horizontu, původní command clock nesmí být přepsán, auditovat exact old target i nové explicitní retarget. Do hratelné PA je bezpečný blocker lepší než automatické prodloužení živé úlohy.

**Lokátory:** M1027 scope a v82 již K/MA-06-0001 ff a §3; M1081 nadpis stavu → 0054–56; M1106 pořadí → 0068–87; M1146 šest vrstev → 0123–27 a 0119–21; M1148 sedm vrstev → 0122–28; M1206 devět vrstev → 0184–92. Všech šest dosud nezapsaných substantive řádků jsou úvodní/souhrnné aliasy, ne šest nových mechanik. M1146 explicitní validace skupiny již 0126; nepřidáváme duplicitní MA. R6 je statická kontrola/reuse, žádný nový runtime test nebo změna kódu.


## Residual R6F–H · 23.12., 17:29 CET · zbývající zaznamenané body

**R6F – import identity.** §4/F2, R4P a MA-04-0030/0045/0050/0051: Player Package typ chybí, canonical manual player create/import UI §27 není připojen. Neexistuje tedy produktový cross-calendar identity import s náhledem a explicitní transformací birth_year / birth_year_week a věku; N pro schopnost, nikoli zpráva o již nastalém chybném přenosu. Calendar-native initial pool má validované birth datum na vlastním Run clocku, ne migraci identity. Fail-closed odmítnutí neexistujícího Player Package není kompletní bezpečný import.

**R6G – statická konkrétní odchylka Viewer clocku (FIND-06-004, P2, rozšířený Viewer nikoli plný PA gate).** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/viewer/ViewerContext.tsx#L71-L105) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/viewer/ViewerContext.tsx#L71-L105) shodný kód; výchozí lokální selected season 2004/05 W10, hard clamp na 61, bez Run ID/Saved identity nebo date-format state. Převod počítá rok z druhé části labelu +2000; po SW17 přepne rok a odečte 17, ale FAX W61/O37 potřebuje rollover až po SW25 (§3/V13, MA-06-0010–13). Přímým dosazením (statický výpočet, ne nový test):

| Season 2000/01, W61 O37 | Správně | Stock ViewerContext |
|---|---|---|
| SW17 | 2000/W53 | 2000/W53 |
| SW18 | 2000/W54 | 2001/W1 |
| SW25 | 2000/W61 | 2001/W8 |
| SW26 | 2001/W1 | 2001/W9 |
| SW61 | 2001/W36 | 2001/W44 |

One-year 2000 label navíc fallback druhé části '05', YYYY/YYYY se přičte k 2000, a W52 není limit. To je UI výpočet, nikoli změna skutečného uloženého sportovního týdne; přesný RunCalendar B/C je správný a oddělené Saved calendar pages mají vlastní clock. [ViewerContextControls](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/ViewerContextControls.tsx) a [display](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/viewer/viewerContextDisplay.ts) zobrazují odvozenou chybnou YearWeek ve summary, kompaktní label jen Week Wn; localStorage ukládá season/week, nikoli volbu Roční/Sezonní/Obojí. [Existující test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/ViewerContextControls.test.tsx#L22-L61) ověřuje W10→46 (shodné na obou vzorcích), W24 pouze selected SW/label, ne rollover správnost; test neopakován. Nelze vydávat za nový runtime bug v C native shellu, který stock Layout nemountuje (§27/N).

[Layout](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/Layout.tsx#L19-L39) mountuje ViewerTopbar pro Viewer bez kontroly Run; [ViewerTopbar](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/ViewerTopbar.tsx#L110-L113) vždy ViewerSeasonWeekSelector, včetně no-active-Run. Admin time selector jen scoped Run, skutečný present/checkpoint, selectPresent pouze stav UI (AdminTimeContext#L99). RunPage a některé historické calendar pages mají Return to Present button, ne globální Viewer PAST reset ani Admin FUTURE. Stock Viewer Current Week [source](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/tour/ViewerTourCurrentWeekPage.tsx#L63-L125) filtruje poslední Saved calendar, renderuje jméno/category ne ongoing/pending per match; samostatný tournament calendar umí planned/scheduled/active/completed/cancelled status. Proto P pro nedokončené části, nikoli plný live-scoring Viewer. Doporučení (není rozhodnutí): sdílet verified Saved Run clock s výběrem historie, oddělit UI formát od identity, nepřidávat druhý výpočet času. Přímý test rollover W52/O1 a W61/O37 + no active run až při řešení, nikoli plošný re-run.

**R6H – globální čas, entry a closure.** [C freeze_slot](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_global_slots.py#L1352-L1436) freeze nejbližší unresolved slot včetně exact Saved draw/head, health, projections, match seed; accept_slot#L1657–1712 kontroluje conflict/health a accepted vs W/O receipts; match_seed#L650–663 používá edition root/week/match (canonical vlastní feeder plan). Není obecná activation všech časově účinných konfigurací, policy, ani cancellation/postponement terminal receipts; generic SeasonCalendarEventStatus zná cancelled (models.py#L19), ne autoritativní globální slot zrušení/přesun. §13.2 v72 extraordinary lifecycle odloženy mimo první PA; P je existence obecného stavu, ne chybějící PA gate. Seed stabilní pro stejný frozen match, ne prokázaný univerzální Resimulate/change contract (§17 DET, §15 DR). [completed_tournaments](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_global_slots.py#L1160-L1200) odloží event dokud není úplný relevantní ledger, následné confirm-result vyžaduje played Edition a independent confirmation (CalendarTourService#L2120–2136); to není úplná vazba všech agregátů na batch. B entry slot preview/commit volá batch generation podle exact expected week/HEAD/position/seed a ověřuje fingerprint (authoritative_run_simulation_driver.py commit_entry_decision_slot); C navíc [freeze_calendar_entry_slot](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_entry_portfolio_slot.py#L62-L149) bere společné life/week/slot, všechna due a veřejná openings, prior applications/obligations/travel. [C portfolio pending](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_entry_portfolio.py#L498-L525) pořadí schedule → decide slots → draws → Finals, signed receipt před postupem; nejde o obecný scheduler mapující každé entry decision a draw na jedinou globální Simulation Slot osu. §15 DP/DR a §17 native planner omezení. Proto P pro atomický field batch a skutečný následující globální slot: jednotlivé authority pieces jsou implementované, úplná obecná integrace není prokázána.

[C transition guards](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1210-L1259) povinné current/past editions jen do dokončovaného týdne, cross-week Q explicitní due prerequisite; B bez nového cross-week rozšíření. C [finals_admission_blocker](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_entry_portfolio.py#L1347-L1360) přeskočí budoucí cutoff; opening missing_editions bere due týden. Dále source epoch, health a pending ranking guards; obecná invalid budoucí skeleton nesmí zablokovat nesouvisející transition, ale tento úplný D09/inherited plan/ATP contract není prokázán. Proto P, nikoli tvrzení, že distant defect již nastal.

**Stav evidovaného vzorku:** 266 stabilních MA, E257, B257/C257 posouzených, V21/21, U0/0 (v tomto vzorku). První mechanická kontrola všech substantive M řádků v §6 má crosslinks v R6A–E; stále partial denominator, sémantická atomizace/aliasy napříč §3/7/13/15/17/18/27 nejsou uzavřené. Žádné nové MA ani nové tests. Priorita další §13 (sportovní Edition životní cyklus a lazy plans). 
