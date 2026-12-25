# §13 · Turnaje, identity a kalendář — rozpracováno

[Osnova](chapter_index.md) · [Metodika](README.md) · [§4](chapter_04.md) · [§6](chapter_06.md) · [Pre-alpha](prealpha_playability.md)

23. 12. 2026. B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. Částečný soupis; rozlišit generickou cestu Product Run, nativní Gen II a referenční fixture, historické metadata a sportovní autoritu. §13.2 mimořádný event lifecycle byl výslovně odložen v M2302 (v72/PAQ-080) i pro ruční akce v první PA. Tyto starší schválené budoucí kontrakty neodstranit, ale **nepovažovat za release blocker**; běžné editace před oznámením, RET/W/O/DQ jednotlivce a krátké pauzy zůstávají. Prestige §13.7 je prozatímní, nikoli nově rozhodnuté hodnoty.

## FIND-13-001 · P1 · Uložený soukromý plán je dostupný v obecném Viewer kalendáři

**T13-1, reprodukováno B i C.** Vytvořen prázdný Product Run W61/O37, 2000, dvě sezony; Calendar Package s jediným eventem cup-one, plánovaný SW10, Year 2000/W46, explicitní budoucí notice SW7 ve věrohodném native_announcement_week override (stejný Run clock, season_index 0). Jméno PRIVATE-PREANNOUNCEMENT-CUP. Preview a confirm úspěšně, Save do r1 v dosud nepřehrávaném Runu; neexistuje sportovní Week Transition, který by otevřel SW7. Z autentického Saved snapshotu Viewer branche volána skutečná resolver funkce resolve_viewer_run_calendar. V obou pinech vrátí event_id, jméno soukromého plánu, planned, SW10. Není pouze statický odhad. [B/C Viewer calendar resolver](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_calendar_read_model.py#L72-L160) a [B/C HTTP boundary](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/viewer_calendars.py#L22-L47) jsou shodné. Resolver čte všechny event entities z uloženého Package bez času announcement či veřejné verze. To, že data byla uložena, není samo o sobě announcement.

**T13-2:** druhá varianta se stejnými vstupy, ale ranking_status=ranked a ranking_points_table={} (bez bodové autority), také Save a generic Viewer projekce vrátí planned cup-one. Přesně toto je porušení inženýrské části M2504/2520: neúplný Ranked může existovat interně, Viewer nesmí znát skrytou existenci. Není tím prokázáno, že hráčská AI použije neúplný event, ani že se tento event dá odehrát. Nativní odlišný [C viewer_calendar_tour](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_viewer_projection.py#L36-L83) má kontrolu ordinal a skutečné notice evidence; výsledek staré obecné trasy jí nepřisuzujeme.

| Sonda | B | C |
|---|---|---|
| T13-1, planned před SW7, status unranked | Saved r1, public list 1 event | Saved r1, public list 1 event |
| Shodný state fingerprint T13-1 | 4065d5cad7c… | 4065d5cad7c… |
| T13-2, planned před SW7, Ranked bez bodové tabulky | Saved r1, public list 1 event | Saved r1, public list 1 event |
| Shodný state fingerprint T13-2 | 4c92cfd4cc1… | 4c92cfd4cc1… |

Reprodukce 23. 12. 2026 Linux, Python 3.12.16; izolovaný dočasný SQLite. newrepo: SimulationPersistenceRepository(create_sqlite_engine), bootstrap_schema, RunContainerCreationService(... ids run,a,r0,d0). Dokument CanonicalPackageDocument(category Calendar), metadata z SeasonCalendarMetadata(season 2000/2001, season_start_calendar_year 2000, total_season_weeks 61, season_start_year_week 37, event_count=1, dry_run=False), event z SeasonCalendarEvent(event_id=cup-one, event_name dle výše, template_id=cup-test, region Europe, country CZE, MD2, planned, SW10, Y2000/W46). Override native_announcement_week s RunWeekPosition(clock,0,7). Pro druhou sondu změnit ranking_status/points (v1 compatibility model default toleruje chybějící tabulku). RunPackageService.preview a confirm s expected HEAD r0, draft 0, state None, preview hash. RunWorkingDraftService.save(expected_draft_version=1), repo.get_viewer_saved_revision_snapshot(product_run_id=run), resolve_viewer_run_calendar(snap.run_package_state,run_id=run,branch_id=a). Bez HTTP serveru, žádný plošný test. Jde o veřejnou znalost herního světa v rámci Vieweru, ne bezpečnostní únik soukromých osobních dat.

**Doporučení PROPOSAL-13-001:** Viewer i entry decision musí číst autoritativně publikovanou verzi (ne Saved Admin Draft). Oznámení je historicky platná událost, ne boolean uloženého objektu. Sjednotit společný public projection contract a při přechodu na Gen II nebýt nuceni udržovat nesourodé legacy route. Nejdříve negativní test před/po announcement plus historický bod a Ranked bez tabulky. Změny engine mimo tento PR, není nové sportovní rozhodnutí.

## FIND-13-002 · P1 · Dílčí Series identity nejsou stejná věc jako univerzální Edition Plan

Staticky B generic CalendarEvent používá string event_id, template_id a category/name. TournamentMasterService odvozuje identitu z názvu; §4/T04-2 již reprodukoval změnu ID při rename (neopakovat). C přidává [fax_second_season.py](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_second_season.py#L30-L209): samostatný Series dokument, source reference na něj, odlišné event_id a edition_plan_id v event_level_overrides pro přesně definovaný S2 FAX fixture, přenáší pořadatele a název, pro cílovou kategorii bere S2 points a validuje chybějící autoritu. Produktový přínos; nejde o obecný CRUD Edition Plan, lazy inheritance libovolného horizontu nebo číslování actual-first-rally. Git grep edition_plan_id v B nemá výsledek, v C jediný výskyt v tomto fixture; edition_number v obou nemá výsledek. Pouhé hledání názvu neprokazuje absenci všech alternativ; stav číslování v běžné Admin cestě zůstává otázkou cíleného došetření. C speciální fix nezaměňovat za obecnou Series identitu. Navazuje §4/FIND-04-006.

**PROPOSAL-13-002:** společný stabilní Series ID, odlišná plánová a mater. Edition ID, explicitní valid time a source provenance, lehký lazy plan až při potřebě runtime. Číslování actual-first-rally implementovat historicky jako odvozenou, auditovanou událost, ne od termínu nebo jména. Náklady: starší source IDs a příkazové schema se nesmějí změnit v uložených hrách ani replayi. Nepřepisovat pravidla.

## Podklady a hranice

- I · §4/C2 a §4/T04-2; [B/C CalendarEvent model](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py#L190-L247). [C/B] [CalendarTourEdition B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py#L65-L154) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py) má edition_id, name, clock, notice, ranked, point_table; typed, frozen, validace kompletní descending tabulky před announcement u příslušného schema; v4 přesná source binding validation. Neznamená Series+Plan+career numbering ve všech route.
- PL · [B/C SeasonCalendarService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_calendar_service.py) je file-backed calendar build/read/persist s kategorickými body prerequisites. [C FAX S2](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_second_season.py#L130-L209) je explicitně review-hash řízený fixture, ne obecný inherited scheduler. Pro §4 a §6 již ověřené preview/confirm, read-only, branch a time transformation. Nativní C interní dlouhý běh 2 sezony neprokazuje běžný plánovací Admin.
- SC · [B/C authoritative_schedule](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py#L11410-L11566): vyžaduje feeder dřívější Match Day, zakáže přímo známému hráči shodný den, sort dle nejpozdější feeder pozice a deterministického hash tie-break. Implementuje konkrétně aproximaci priority 3, ne obecně všech sedm lexikografických fair-rest kritérií. U C native round/slot scheduling další cesta [native canonical binding](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/native_canonical_knockout.py) ověřuje cross-week source schedule. Neočekávat od staršího Week Tournament Locku závaznou PA sportovní politiku po v70.
- QX · [#2292](https://github.com/Jasmetk0/squash-tour-beta/pull/2292) head 3e9b8683 je skutečný předek C. [Připnutý focused run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50471336899/attempts/2) 16 passes/263 s na workflow-only potomku, 18 FAX geometrií kompilováno, reálné neutrální W61 auto-entry same-week a cross-week Q/Main 35/39 zápasů, ranking/restart/root audit. Ne actual FAX/ATP install. Starší #2079 W52 35 matches same-week a úmyslně odmítnutá cross-week adoption na tehdejším headu není blanket absence cross-week; [C cross-week test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_native_qmain_cross_week.py) popisuje Q W4→MD W5→ranking W6, restart/Fork/Restore. Není čerstvě spuštěným C testem. [#1894 Dallas/Rotterdam](https://github.com/Jasmetk0/squash-tour-beta/pull/1894) diverguje od C, nesmí se započítat jako C ATP coverage. [#2260](https://github.com/Jasmetk0/squash-tour-beta/pull/2260) a pozdější [C test](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_native_sporting.py#L99-L164): oddělený fikční ranked Main-only (3 matches a body 100/60/30/30, původní běh 88579ca4).
- LC · [B/C SeasonEventLifecycleService](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_event_lifecycle_service.py) odvozuje read stage z file-backed artifacts (planned, entries_generated, ... ranking_snapshot_published), ne úplnou třívrstvou state machine Masteru. [B/C calendar_tour](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py) a C nový nativní průchod řídí typed commands; full emergency lifecycle mimo PA M2302.
- PUB · T13-1/2, M2520, §2/V08 a §6, nativní C projection kontroluje skutečný notice transition nebo prestart notice; [C automatic_entry_plan](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/automatic_entry_plan.py#L164-L190) vyžaduje native_announcement_week a plný týden před Main open. Doložení v kódu nestačí pro celou historickou public version editaci.
- PRT · [C EntryPortfolio._attention](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_portfolio.py#L222-L242): match_collision, still_competing, travel infeasible/unresolved jako attention, nikoli automatická procedura disciplinárního rozhodnutí. B nemá stejnou portfolio cestu, nejde o definitivní důkaz absence všech alternativních route.
- MEM · [#2391 66e8b99e](https://github.com/Jasmetk0/squash-tour-beta/blob/66e8b99e83e2922310db34bf927dca763dfdb5e8/docs/testing/GEN2_LONG_CAREER_MEMORY_20261223.md#L107-L170): obě varianty samostatného dvousezonního Replay 1201/1201 exact, bez anchor, nově regenerovaný běh 10 516 zápasů, RAM 6677→3872 MiB, elapsed 4705→4231 s souběžně na stejném stroji. Starý combined simulation-parent+replay 8199,96 MiB nezrušen. S3 live 5258 zápasů 4177 MiB, ne S3 full Replay. Růst disk 0,9→1,89→3,01 GB; 25 sezon 63 GB a limit kolem S7 projekce, nikoli měření. Navržené odstranění starých entries z výsledku rozhodnutí může měnit čísla priorit; odlišné od čisté úspory storage. Preserve sport priority nejdřív, vyžaduje vlastní rozhodnutí formátu a pravidla. Uložení validačního výsledku Finals mění trust model. Draft #2391 není C/B ani ordinary Admin acceptance.


## Inventura (dílčí průřez podkapitol)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-13-0001 | 2200 | Trvalá Series identita společné historie mezi sezonami | PARTIAL | PARTIAL | I PL | Ø |
| MA-13-0002 | 2202 | Změna názvu nemění stejný historický turnaj | PARTIAL | PARTIAL | I T04-2 | Ø |
| MA-13-0003 | 2204 | Změna kategorie nemění Series | PARTIAL | PARTIAL | I PL | Ø |
| MA-13-0004 | 2206 | Změny města či země nemění Series | PARTIAL | PARTIAL | R13I reference vs authority | Ø |
| MA-13-0005 | 2206 | Změna weeku/formátu nemění Series | PARTIAL | PARTIAL | I | Ø |
| MA-13-0006 | 2206 | Stejná historie podle series_id a ne shody jména | PARTIAL | PARTIAL | I T04-2 | Ø |
| MA-13-0007 | 2208 | Series bez vlastní přímé Tour vazby | PARTIAL | PARTIAL | R13I reference vs authority | Ø |
| MA-13-0008 | 2208 | Edition používá sezonní kategorii a její hierarchii | PARTIAL | PARTIAL | I PL | Ø |
| MA-13-0009 | 2208 | Staré edice zachovají tehdy platnou hierarchii | PARTIAL | PARTIAL | R13I reference vs authority | Ø |
| MA-13-0010 | 2210 | Plánovaný výskyt má stabilní edition_plan_id | NOT IMPLEMENTED | PARTIAL | R13I plan identity absent | Ø |
| MA-13-0011 | 2210 | Inherited Plan virtuální bez uloženého ID | PARTIAL | PARTIAL | PL §4/R4S-3 | Ø |
| MA-13-0012 | 2210 | Inherited Plan složený klíč series+season+occurrence | PARTIAL | PARTIAL | PL §4/R4S-3 | Ø |
| MA-13-0013 | 2210 | Plán lze před materializací editovat | PARTIAL | PARTIAL | PL | Ø |
| MA-13-0014 | 2210 | Plán lze před materializací přesunout | PARTIAL | PARTIAL | PL | Ø |
| MA-13-0015 | 2210 | Plán lze před materializací zrušit | PARTIAL | PARTIAL | R13I editable planning | Ø |
| MA-13-0016 | 2212 | Edition vlastní odlišné ID od plan ID | NOT IMPLEMENTED | PARTIAL | R13I plan identity absent | Ø |
| MA-13-0017 | 2212 | Edition zachová odkaz na plan jako provenance | NOT IMPLEMENTED | PARTIAL | R13I plan identity absent | Ø |
| MA-13-0018 | 2214 | Z jednoho plánu nejvýše jedna Edition | NOT IMPLEMENTED | INCORRECT | R13I T13-3 plan uniqueness | Ø |
| MA-13-0019 | 2214 | Více edic téže Series mají své vlastní identity | PARTIAL | PARTIAL | R13I reference vs authority | Ø |
| MA-13-0020 | 2214 | Postponement nezaloží další uskutečnění | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0021 | 2218 | Jedinečné edition_id | PARTIAL | PARTIAL | I | Ø |
| MA-13-0022 | 2220 | Odkaz na series_id | PARTIAL | PARTIAL | R13I reference vs authority | Ø |
| MA-13-0023 | 2221 | Přiřazená sezona season_id | PARTIAL | PARTIAL | I | Ø |
| MA-13-0024 | 2222 | Qualification Weeks a Main Draw Weeks | PARTIAL | PARTIAL | QX | Ø |
| MA-13-0025 | 2223 | Provisional číslo před startem | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0026 | 2223 | Oficiální číslo uzamčené první rally | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0027 | 2224 | Ranked/Unranked explicitně | IMPLEMENTED | IMPLEMENTED | I | Ø |
| MA-13-0028 | 2224 | Původ defaultu/override ranked status | PARTIAL | PARTIAL | LC | Ø |
| MA-13-0029 | 2224 | Provenance efektivní bodové tabulky Kategorie×sezona | PARTIAL | PARTIAL | PL QX | Ø |
| MA-13-0030 | 2225 | Prize-money konfigurace úplná, částečná nebo chybějící | PARTIAL | PARTIAL | I | Ø |
| MA-13-0031 | 2226 | Sezonní parametry Edition neovlivní jiné ročníky | PARTIAL | PARTIAL | PL | Ø |
| MA-13-0032 | 2228 | Sezonu a rok získat z umístění v kalendáři | PARTIAL | PARTIAL | §6 | Ø |
| MA-13-0033 | 2230 | Automaticky generovat pořadí skutečně uskutečněných edic | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0034 | 2230 | Před startem ukázat jen provisional number | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0035 | 2230 | Nezamykat číslo plánem ani announcement | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0036 | 2232 | Aktivní termíny stejné Series ve stejné sezoně bez překryvu | INCORRECT | INCORRECT | R13I T13-3 overlap | Ø |
| MA-13-0037 | 2232 | Zrušení/W/O/DQ bez startu číslo nespotřebují | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0038 | 2232 | První rally číslo uzamkne i při RET/DQ po startu | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0039 | 2232 | První rally číslo uzamkne i při Suspended/Abandoned | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0040 | 2234 | Předstartovní odklad změní jen provisional pořadí | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0041 | 2234 | Po startu Suspended nezmění uzamčené číslo | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0042 | 2234 | Oprava čísla jen explicitní auditovaná | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0043 | 2234 | Opravené číslo kladné a unikátní | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0044 | 2234 | Pozdní import historie vyvolá konflikt, ne renumber | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0045 | 2236 | Edition uchovává a ukáže dobový název | PARTIAL | PARTIAL | I PL | Ø |
| MA-13-0046 | 2236 | Series může užívat současné jméno, ne přejmenovat historii | PARTIAL | PARTIAL | R13I reference vs authority | Ø |
| MA-13-0047 | 2238 | Globální vyhledávání podle současných a historických názvů | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I search missing | Ø |
| MA-13-0048 | 2238 | Vyhledávání otevře tutéž Series historii | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I search missing | Ø |
| MA-13-0049 | 2242 | Series může vynechat sezonu a vrátit se | PARTIAL | PARTIAL | R13I reference vs authority | Ø |
| MA-13-0050 | 2244 | Předstartovní mimořádné zrušení | PARTIAL | PARTIAL | R13L planned status only | Ø |
| MA-13-0051 | 2246 | Zrušení historicky s důvodem | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0052 | 2248 | Vynechaná sezona či zrušená edice bez zápasu nezvýší číslo | NOT IMPLEMENTED | NOT IMPLEMENTED | R13I numbering missing | Ø |
| MA-13-0053 | 2250 | Zahájená edice započtená i při nedokončení | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0054 | 2252–2261 | Matice před startem Postponed/Cancelled, po startu Suspended/Abandoned | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0055 | 2261 | Terminální Completed/Cancelled/Abandoned znovu neotevírat | PARTIAL | PARTIAL | LC | Ø |
| MA-13-0056 | 2263–2265 | Cancelled bez bodů, prize money a titulu | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0057 | 2265 | Cancelled uvolní závazky bez sankce, další turnaj jen normální workflow | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0058 | 2269–2278 | Postponed stejné identity a audit, Preserve Field & Draw nebo Reopen Entry Process | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0059 | 2282–2288 | Suspended zachová zápas, recovery, dostupnost a RET/Default při obnovení | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0060 | 2292–2296 | Abandoned uchová ukončené zápasy, odemčené body, loser payout, ABN log bez vítěze | NOT IMPLEMENTED | NOT IMPLEMENTED | R13L v72 later lifecycle | Ø |
| MA-13-0061 | 2298 | Krátké vnější přerušení stejný Match Day Slot, Yes Let, pozdější slot Suspended | PARTIAL | PARTIAL | §16; Suspended mimo PA | Ø |
| MA-13-0062 | 2300 | Detailní mimořádné kompenzace přes sezonu otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-13-0063 | 2302 | v72 odložené mimořádné lifecycle nejsou povinnou první PA funkcí | UNDECIDED | UNDECIDED | M scope, ne chyba | Ø |
| MA-13-0064 | 2302 | Před veřejným oznámením zůstává kalendář editovatelný | PARTIAL | PARTIAL | PL | Ø |
| MA-13-0065 | 2302 | RET/W/O/DQ jednotlivce a krátké přestávky zůstávají v PA | PARTIAL | PARTIAL | §16 | Ø |
| MA-13-0066 | 2304 | Kalendář podle zadaných plánů, Series opakování a explicitních změn | PARTIAL | PARTIAL | PL | Ø |
| MA-13-0067 | 2304 | Automatický vznik/zánik a minimum přihlášených není povinný nový mechanismus | UNDECIDED | UNDECIDED | M scope | Ø |
| MA-13-0068 | 2310 | Kalendář vytvořit ručně | PARTIAL | PARTIAL | PL R13P/R13B | Ø |
| MA-13-0069 | 2311 | Kalendář vytvořit ze šablony | PARTIAL | PARTIAL | PL R13P/R13B | Ø |
| MA-13-0070 | 2312 | Kalendář vytvořit kopírováním sezony | PARTIAL | PARTIAL | PL R13P/R13B | Ø |
| MA-13-0071 | 2314 | Plánovat všechny sezony Run horizontu bez plné předmaterializace | PARTIAL | PARTIAL | PL §6 R13P/R13B | Ø |
| MA-13-0072 | 2316 | Opakující Series do budoucna jako virtuální Inherited Plans | PARTIAL | PARTIAL | PL §4/R4S-3 | Ø |
| MA-13-0073 | 2316 | Zobrazit návrh odlišeně od fyzických Editions | PARTIAL | PARTIAL | PL §4/R4S-3 | Ø |
| MA-13-0074 | 2316 | Inherited Plan nemá edition_plan_id ani staré výsledky/přihlášky/los | PARTIAL | PARTIAL | PL §4/R4S-3 | Ø |
| MA-13-0075 | 2320 | Materializovat při individuální editaci/override | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0076 | 2321 | Materializovat při výslovném potvrzení | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0077 | 2322 | Materializovat při importu | PARTIAL | PARTIAL | §4 PL | Ø |
| MA-13-0078 | 2323 | Materializovat při announcement/publication | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0079 | 2324 | Materializovat při entries/AI/reference/simulaci/Season Transition | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0080 | 2326 | Pouhé zobrazení/filtr/vyhledání/preview nevytváří objekty ani ID | PARTIAL | PARTIAL | PL §4 R13P/R13B | Ø |
| MA-13-0081 | 2326 | Před materializací znovu vyřešit dědičnost a validaci | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0082 | 2326 | Materializace atomická; žádné ID/číslo spotřebováno při chybě | INCORRECT | INCORRECT | R13P T13-4 invalid materialization | Ø |
| MA-13-0083 | 2326 | Chyba přesně vysvětlí opravu | PARTIAL | PARTIAL | PL | Ø |
| MA-13-0084 | 2326 | Následná Edition odlišné ID dle lifecycle prerequisites | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0085 | 2328 | Hromadný preflight rozliší platné návrhy a konflikty | PARTIAL | PARTIAL | PL §4 R13P/R13B | Ø |
| MA-13-0086 | 2328 | Nezávislé platné návrhy se materializují každý atomicky | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0087 | 2328 | Konfliktní plány zůstanou virtuální a viditelné | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0088 | 2328 | Stale inheritance přepočet/diff/nové potvrzení | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0089 | 2330 | Materializace nezamkne všechna zděděná sportovní pole | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0090 | 2330 | Každé pole má svůj lock a historický snapshot | PARTIAL | PARTIAL | I LC | Ø |
| MA-13-0091 | 2332 | Plán uloží cílovou sezonu, weeks a jen explicitní overrides | PARTIAL | PARTIAL | §4 PL R13P/R13B | Ø |
| MA-13-0092 | 2332 | Nezměněné hodnoty děděné, ne duplikace celého eventu | NOT IMPLEMENTED | NOT IMPLEMENTED | R13P no lazy sparse override | Ø |
| MA-13-0093 | 2334 | Další sezona z poslední existující efektivní edice stejné Series | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0094 | 2334 | Návrat po mezeře dědí skutečně poslední existující edici | NOT IMPLEMENTED | NOT IMPLEMENTED | R13P no lazy sparse override | Ø |
| MA-13-0095 | 2336 | Category×target season, ne slepé kopírování bodů | PARTIAL | PARTIAL | PL R13P/R13B | Ø |
| MA-13-0096 | 2340 | Edition čte konfigurační parametry dřívějšího ročníku nebo šablony | PARTIAL | PARTIAL | PL R13P/R13B | Ø |
| MA-13-0097 | 2341 | Ranked body podle konfigurace cílové sezony | PARTIAL | PARTIAL | PL R13P/R13B | Ø |
| MA-13-0098 | 2342 | Edition season a rok z cílové sezony | PARTIAL | PARTIAL | PL §6 R13P/R13B | Ø |
| MA-13-0099 | 2343 | Stejné series_id, nové edition_id | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0100 | 2344 | Nová Edition nezačíná starými entries/losy/výsledky | PARTIAL | PARTIAL | PL SE | Ø |
| MA-13-0101 | 2346 | Více samostatných Edition Plans a Editions v jedné sezoně | PARTIAL | PARTIAL | R13P T13-3 occurrence | Ø |
| MA-13-0102 | 2348 | Season Transition materializuje jen aktivní opakující Series dle inherited plan | NOT IMPLEMENTED | PARTIAL | R13P transition fixture | Ø |
| MA-13-0103 | 2352–2356 | Admin vytvoří/edituje/přesune/vynechá/rozhodne později | PARTIAL | PARTIAL | PL R13P/R13B | Ø |
| MA-13-0104 | 2358 | Bulk potvrzení nezměněných návrhů s preview/konflikty | PARTIAL | PARTIAL | R13P generic create/preview | Ø |
| MA-13-0105 | 2362 | Only this Edition scope | PARTIAL | PARTIAL | PL | Ø |
| MA-13-0106 | 2363 | From this season onward scope | NOT IMPLEMENTED | NOT IMPLEMENTED | R13P no lazy sparse override | Ø |
| MA-13-0107 | 2365 | Změnit jen dosud děděné hodnoty a zachovat explicitní override | NOT IMPLEMENTED | NOT IMPLEMENTED | R13P no lazy sparse override | Ø |
| MA-13-0108 | 2365 | Impact preview změněných sezon, override a konfliktů | NOT IMPLEMENTED | NOT IMPLEMENTED | R13P no lazy sparse override | Ø |
| MA-13-0109 | 2367 | Budoucí část aktivní sezony editovatelná | PARTIAL | PARTIAL | PL | Ø |
| MA-13-0110 | 2367 | Minulost pouze branch/history | PARTIAL | PARTIAL | §7 | Ø |
| MA-13-0111 | 2369 | Přesné workflow/UI/versioning builderu odloženy | UNDECIDED | UNDECIDED | M | Ø |
| MA-13-0112 | 2373 | Výchozí úprava jen konkrétní edice | PARTIAL | PARTIAL | PL R13P/R13B | Ø |
| MA-13-0113 | 2375 | Admin Series přehled všech Editions | NOT IMPLEMENTED | NOT IMPLEMENTED | R13B series bulk absent | Ø |
| MA-13-0114 | 2377 | Bulk výběr a úprava ročníků | NOT IMPLEMENTED | NOT IMPLEMENTED | R13B series bulk absent | Ø |
| MA-13-0115 | 2378 | Kopírovat vybrané vlastnosti do jiných Editions | NOT IMPLEMENTED | NOT IMPLEMENTED | R13B series bulk absent | Ø |
| MA-13-0116 | 2379 | Přesný výběr cílů a vlastností | NOT IMPLEMENTED | NOT IMPLEMENTED | R13B series bulk absent | Ø |
| MA-13-0117 | 2381 | Editovatelný preview, vyřadit/změnit cíle a přepočítat validaci | NOT IMPLEMENTED | NOT IMPLEMENTED | R13B series bulk absent | Ø |
| MA-13-0118 | 2383 | Kopie hodnot jednorázová, ne živé propojení | PARTIAL | PARTIAL | R13B template snapshot | Ø |
| MA-13-0119 | 2387 | Turnaj může přes více weeků | PARTIAL | PARTIAL | QX | Ø |
| MA-13-0120 | 2391 | Samostatné Qualification Weeks | PARTIAL | PARTIAL | QX | Ø |
| MA-13-0121 | 2392 | Samostatné Main Draw Weeks | PARTIAL | PARTIAL | QX | Ø |
| MA-13-0122 | 2394 | Main může výjimečně více než dva weeky | PARTIAL | PARTIAL | R13SC schedule span | Ø |
| MA-13-0123 | 2396 | MD >2 týdny pouze neblokující varování, Q se nepočítá | INCORRECT | INCORRECT | R13SC duration warning | Ø |
| MA-13-0124 | 2398 | Kvalifikace dokončena před MD | PARTIAL | PARTIAL | QX SL | Ø |
| MA-13-0125 | 2398 | Q a MD mohou sdílet stejný week | PARTIAL | PARTIAL | QX | Ø |
| MA-13-0126 | 2398 | Q+MD mohou probíhat v oddělených weecích | PARTIAL | PARTIAL | QX | Ø |
| MA-13-0127 | 2405 | Ve sdíleném weeku Q, Q winners/LL, až pak MD | PARTIAL | PARTIAL | QX | Ø |
| MA-13-0128 | 2407 | Match Day Slot bez skutečného času, ne fixně 7 | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0129 | 2409 | Každá Edition Round Schedule i Match Schedule | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0130 | 2411 | Každé kolo jeden nebo souvislý rozsah slotů | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0131 | 2412 | Jedno kolo může trvat více dní | PARTIAL | PARTIAL | R13SC schedule span | Ø |
| MA-13-0132 | 2413 | Zápasy mají den a pevné zveřejněné pořadí | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0133 | 2414 | Feedery a Q→MD pořadí | PARTIAL | PARTIAL | SC QX | Ø |
| MA-13-0134 | 2414 | Minimální potřebný odpočinek | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0135 | 2415 | Autogenerace dle draw/kol/weeků/délky | PARTIAL | PARTIAL | SC QX | Ø |
| MA-13-0136 | 2416 | Ruční úprava, nevalidní schedule nelze potvrdit | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0137 | 2418 | Postupnost zápasů dne podle uloženého pořadí | PARTIAL | PARTIAL | SC SL | Ø |
| MA-13-0138 | 2418 | Pozdější zápas čte fatigue/stamina/health z dřívějšího | PARTIAL | PARTIAL | SL §11 | Ø |
| MA-13-0139 | 2420 | Automaticky hledat platné a férové rozložení | PARTIAL | PARTIAL | SC R13SC | Ø |
| MA-13-0140 | 2424 | Placeholder lze plánovat, zápas jen po vyřešení feederů a obou hráčů | PARTIAL | PARTIAL | SC QX | Ø |
| MA-13-0141 | 2425 | Nejvýše jeden zápas hráče za Match Day Slot | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0142 | 2426 | Další zápas nejdříve příští denní slot | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0143 | 2427 | Q hotová než začne Main | PARTIAL | PARTIAL | QX | Ø |
| MA-13-0144 | 2428 | Všechna kola ve weeks a Round Schedule | PARTIAL | PARTIAL | SC QX | Ø |
| MA-13-0145 | 2430 | Neproveditelnost vrátí konkrétní chybu a návrh opravy | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0146 | 2434 | Fair-rest priorita 1 maximalizovat minimum recovery | NOT IMPLEMENTED | NOT IMPLEMENTED | R13SC no optimizer | Ø |
| MA-13-0147 | 2435 | Fair-rest priorita 2 minimalizovat rozdíl recovery | NOT IMPLEMENTED | NOT IMPLEMENTED | R13SC no optimizer | Ø |
| MA-13-0148 | 2436 | Fair-rest priorita 3 pozdější předchozí zápas | PARTIAL | PARTIAL | SC R13SC | Ø |
| MA-13-0149 | 2437 | Fair-rest priorita 4 Q/LL přiměřený odpočinek | PARTIAL | PARTIAL | R13SC min-day and fixed schedule | Ø |
| MA-13-0150 | 2438 | Fair-rest priorita 5 hráč po finále předchozího weeku co nejpozději | NOT IMPLEMENTED | NOT IMPLEMENTED | R13SC no optimizer | Ø |
| MA-13-0151 | 2439 | Fair-rest priorita 6 zachovat zveřejněný schedule | PARTIAL | PARTIAL | R13SC min-day and fixed schedule | Ø |
| MA-13-0152 | 2440 | Fair-rest priorita 7 deterministická náhodnost pouze při rovnosti | PARTIAL | PARTIAL | SC R13SC | Ø |
| MA-13-0153 | 2442 | Ranking/seed/národnost/popularita nevytvářejí rest výhodu | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0154 | 2444 | Potvrzené pořadí se znovu nehází | PARTIAL | PARTIAL | SC R13SC | Ø |
| MA-13-0155 | 2444 | Viewer pořadí bez slibu přesných hodin | PARTIAL | PARTIAL | SC | Ø |
| MA-13-0156 | 2446 | Schedule zveřejnit po potvrzení | PARTIAL | PARTIAL | SC PUB | Ø |
| MA-13-0157 | 2446 | Změny viditelně označit a jen nutný dotčený rozsah | NOT IMPLEMENTED | NOT IMPLEMENTED | R13SC no minimal reflow | Ø |
| MA-13-0158 | 2448 | Budoucí zápasy s feeder placeholders | PARTIAL | PARTIAL | SC QX | Ø |
| MA-13-0159 | 2448 | Po určení hráčů potvrdit či minimálně přesunout | PARTIAL | PARTIAL | R13SC min-day and fixed schedule | Ø |
| MA-13-0160 | 2450 | Match Day Slot není globální Simulation Slot ani Entry okno | PARTIAL | PARTIAL | SL §6 | Ø |
| MA-13-0161 | 2452 | Přesné hodiny/kapacita/venue a mimořádné změny odloženy | UNDECIDED | UNDECIDED | M | Ø |
| MA-13-0162 | 2456 | Podmínky kurtů a jejich stylový matchup mimo první verzi | UNDECIDED | UNDECIDED | M scope | Ø |
| MA-13-0163 | 2460 | Wi s více současnými turnaji bez pevného maxima | PARTIAL | PARTIAL | SL QX | Ø |
| MA-13-0164 | 2462 | Neplošný zákaz dvou turnajů ve weeku | PARTIAL | PARTIAL | PRT R13AV | Ø |
| MA-13-0165 | 2462 | Rozhoduje reálná kolize dostupnosti a travel | PARTIAL | PARTIAL | PRT R13AV | Ø |
| MA-13-0166 | 2462 | Nedořešené vícenásobné závazky disciplinary | PARTIAL | PARTIAL | R13AV §20 discipline | Ø |
| MA-13-0167 | 2464 | Rychlé vyřazení a druhý turnaj automaticky prověřit, ne automatická vina | NOT IMPLEMENTED | NOT IMPLEMENTED | R13AV §20 no investigation | Ø |
| MA-13-0168 | 2464 | Nenastoupení kvůli kolizi závažnější | NOT IMPLEMENTED | NOT IMPLEMENTED | R13AV §20 no investigation | Ø |
| MA-13-0169 | 2466 | Still Competing podmíněný stav Entry | NOT IMPLEMENTED | PARTIAL | R13AV concrete availability | Ø |
| MA-13-0170 | 2466 | Včasné označené podmíněné odstoupení omluvené | NOT IMPLEMENTED | NOT IMPLEMENTED | R13AV §20 no investigation | Ø |
| MA-13-0171 | 2468 | Přesun dle místa a Match Day/Simulation Slot | NOT IMPLEMENTED | PARTIAL | R13AV concrete availability | Ø |
| MA-13-0172 | 2468 | Stejná země neznamená automaticky travel feasible | NOT IMPLEMENTED | PARTIAL | R13AV concrete availability | Ø |
| MA-13-0173 | 2468 | Detailní lety/trasy/víza mimo simulaci | UNDECIDED | UNDECIDED | M scope | Ø |
| MA-13-0174 | 2468 | Proveditelný přesun vytváří Travel Load | PARTIAL | PARTIAL | §5 AG R13AV | Ø |
| MA-13-0175 | 2468 | Turnaj nepřesouvá kola kvůli individuálnímu programu automaticky | PARTIAL | PARTIAL | R13AV schedule immutability | Ø |
| MA-13-0176 | 2468 | Admin výjimka konzistentní a auditovaná | PARTIAL | PARTIAL | R13AV schedule immutability | Ø |
| MA-13-0177 | 2470 | Přesné travel prahy, sankce a důkaz podezření otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-13-0178 | 2470 | Migrace nepřepíše starší pravidla a výsledky | PARTIAL | PARTIAL | §7 §6 | Ø |
| MA-13-0179 | 2474–2486 | Prestige Score, Category default, vývoj, modifier, Appeal a přesná škála prozatímní | UNDECIDED | UNDECIDED | M | Ø |
| MA-13-0180 | 2490 | Lifecycle vychází ze skutečné historie událostí | PARTIAL | PARTIAL | LC R13LC | Ø |
| MA-13-0181 | 2492 | Hlavní lifecycle Draft→Scheduled→In Progress→Completed | PARTIAL | PARTIAL | LC R13LC | Ø |
| MA-13-0182 | 2492 | Nepoužitý soukromý Draft odstranit; nepoužitý Scheduled může zpět | PARTIAL | PARTIAL | R13LC draft lifecycle | Ø |
| MA-13-0183 | 2492 | Veřejná nebo použitá Edition se nesmí vrátit do Draftu | PARTIAL | PARTIAL | R13LC draft lifecycle | Ø |
| MA-13-0184 | 2492 | Terminální verleden jen branch/history | PARTIAL | PARTIAL | LC §7 | Ø |
| MA-13-0185 | 2493 | Entries komponentní stavy Not Open až Finalized | PARTIAL | PARTIAL | LC §15 | Ø |
| MA-13-0186 | 2493 | Entry List Not Published→Published | PARTIAL | PARTIAL | LC | Ø |
| MA-13-0187 | 2493 | Draw Not Created→Draft→Published→Locked | PARTIAL | PARTIAL | LC §15 | Ø |
| MA-13-0188 | 2493 | Q Not Applicable/Not Started→In Progress→Completed | PARTIAL | PARTIAL | QX LC | Ø |
| MA-13-0189 | 2493 | MD Not Started→In Progress→Completed | PARTIAL | PARTIAL | QX LC | Ø |
| MA-13-0190 | 2493 | Fáze/kolo/zápas mají vlastní stav | PARTIAL | PARTIAL | QX LC | Ø |
| MA-13-0191 | 2494 | Public Hidden→Announced | INCORRECT | PARTIAL | T13-1 PUB R13LC | Ø |
| MA-13-0192 | 2494 | Public Entries Open→Closed→List Published→Draw Published→Q→MD→Completed | PARTIAL | PARTIAL | PUB | Ø |
| MA-13-0193 | 2496 | Viewer srozumitelně Qualification entries only v Q entry okně | NOT IMPLEMENTED | NOT IMPLEMENTED | R13LC no Q-only stage | Ø |
| MA-13-0194 | 2496 | Viewer jen veřejně známý stav v prohlíženém weeku | INCORRECT | PARTIAL | T13-1 PUB R13LC | Ø |
| MA-13-0195 | 2496 | Admin přesné entry stavy, deadline/freezes/dependency warnings | PARTIAL | PARTIAL | LC R13LC | Ø |
| MA-13-0196 | 2496 | Stav pouze explicitní doménovou akcí, ne raw dropdown | PARTIAL | PARTIAL | LC | Ø |
| MA-13-0197 | 2496 | Přesné délky entry windows otevřené | UNDECIDED | UNDECIDED | PAQ-083 | Ø |
| MA-13-0198 | 2498 | Uložit neúplný Draft s označením chybějících dat | PARTIAL | PARTIAL | §4 LC R13LC | Ø |
| MA-13-0199 | 2498 | Nesouvisející operace neblokovat | PARTIAL | PARTIAL | §4 LC | Ø |
| MA-13-0200 | 2498 | Schedule/entry/los/sim až po relevantních prerequisites | PARTIAL | PARTIAL | LC QX R13LC | Ø |
| MA-13-0201 | 2498 | Červená operation-scoped chyba, příčina a oprava | PARTIAL | PARTIAL | LC R13LC | Ø |
| MA-13-0202 | 2500 | Nepoužitý interní Plan/Draft odstranit, změnu auditovat | PARTIAL | PARTIAL | R13LC draft lifecycle | Ø |
| MA-13-0203 | 2500 | Veřejná/již použitá Edition nemizí bez stopy | PARTIAL | PARTIAL | LC R13LC | Ø |
| MA-13-0204 | 2502 | Každá Edition Ranked či Unranked | IMPLEMENTED | IMPLEMENTED | I | Ø |
| MA-13-0205 | 2502 | Běžný Ranked default, Unranked výslovně | IMPLEMENTED | IMPLEMENTED | I R13LC | Ø |
| MA-13-0206 | 2502 | Kategorie sama neurčuje Ranked status | PARTIAL | PARTIAL | I | Ø |
| MA-13-0207 | 2502 | Unranked Only typ bez možnosti Ranked změny | NOT IMPLEMENTED | NOT IMPLEMENTED | R13LC Unranked Only absent | Ø |
| MA-13-0208 | 2504 | Ranked před announcement/entries/sim má kompletní Q a MD points | PARTIAL | PARTIAL | I QX R13LC | Ø |
| MA-13-0209 | 2504 | Neúplný Ranked pouze interní Draft, Viewer ho nesmí použít | INCORRECT | PARTIAL | T13-2 PUB R13LC | Ø |
| MA-13-0210 | 2504 | Neúplný Ranked nesmí použít hráčská AI | PARTIAL | PARTIAL | R13LC T13-5 points/notice | Ø |
| MA-13-0211 | 2504 | Prize money není povinné PA prerequisite | PARTIAL | PARTIAL | I R13LC | Ø |
| MA-13-0212 | 2506 | Před announcementem Draft ranked status lze změnit oběma směry | PARTIAL | PARTIAL | LC R13LC | Ø |
| MA-13-0213 | 2506 | Oznámený Unranked nesmí přejít na Ranked | PARTIAL | PARTIAL | R13LC status guards | Ø |
| MA-13-0214 | 2506 | Oznámený Ranked před startem jen výslovně s preview na Unranked | NOT IMPLEMENTED | NOT IMPLEMENTED | R13LC no public status change | Ø |
| MA-13-0215 | 2508 | Od první skutečné Q/MD rally normální status lock | PARTIAL | PARTIAL | R13LC status guards | Ø |
| MA-13-0216 | 2508 | Mimořádná Ranked→Unranked jen důvod, public update, audit a přepočet | NOT IMPLEMENTED | NOT IMPLEMENTED | R13LC no public status change | Ø |
| MA-13-0217 | 2508 | Po zahájení Unranked→Ranked zakázán | PARTIAL | PARTIAL | R13LC status guards | Ø |
| MA-13-0218 | 2510 | Pozdější odebrání Ranked zachová historické snapshoty, draw a rozhodnutí | PARTIAL | PARTIAL | R13LC result correction boundary | Ø |
| MA-13-0219 | 2510 | Body odstranit z nového rankingu od účinného bodu rozhodnutí | PARTIAL | PARTIAL | R13LC result correction boundary | Ø |
| MA-13-0220 | 2512 | Unranked nepotřebuje bodovou tabulku | IMPLEMENTED | IMPLEMENTED | I | Ø |
| MA-13-0221 | 2512 | Unranked výsledek nevstupuje do rankingu/Best N | PARTIAL | PARTIAL | LC | Ø |
| MA-13-0222 | 2512 | Unranked plnohodnotné fatigue/stamina/health/form/development | PARTIAL | PARTIAL | §11 LC | Ø |
| MA-13-0223 | 2512 | Unranked v stats/titulech/rekordech/H2H/historii | PARTIAL | PARTIAL | LC | Ø |
| MA-13-0224 | 2514 | Admin explicitní doménová lifecycle akce, validace, audit a dopad | PARTIAL | PARTIAL | LC | Ø |
| MA-13-0225 | 2516 | Rozběhnutý turnaj nelze beze stopy přeskočit | PARTIAL | PARTIAL | SE QX | Ø |
| MA-13-0226 | 2520 | Uložený přesný announcement_week | PARTIAL | PARTIAL | PUB | Ø |
| MA-13-0227 | 2520 | Před announcementem Viewer nevidí interní Draft | INCORRECT | PARTIAL | T13-1 PUB R13PUB | Ø |
| MA-13-0228 | 2520 | Před announcementem AI nesmí použít interní Draft | PARTIAL | PARTIAL | R13LC T13-5 points/notice | Ø |
| MA-13-0229 | 2522 | Viewer i hráči stejné veřejné datum | INCORRECT | PARTIAL | R13PUB T13-1/2 native notice | Ø |
| MA-13-0230 | 2524 | Announcement přes Week Transition cílového W | PARTIAL | PARTIAL | PUB R13PUB | Ø |
| MA-13-0231 | 2524 | Autoritativní veřejný World Event | PARTIAL | PARTIAL | PUB R13PUB | Ø |
| MA-13-0232 | 2524 | Viewer a AI vědí až od události | INCORRECT | PARTIAL | T13-1 PUB | Ø |
| MA-13-0233 | 2527 | Explicitní Edition override první priorita notice | PARTIAL | PARTIAL | PUB | Ø |
| MA-13-0234 | 2528 | Series default/lead time druhá priorita | NOT IMPLEMENTED | NOT IMPLEMENTED | R13PUB lead priority absent | Ø |
| MA-13-0235 | 2529,2530 | Category fallback třetí priorita | NOT IMPLEMENTED | NOT IMPLEMENTED | R13PUB lead priority absent | Ø |
| MA-13-0236 | 2532 | Announcement nejméně plný week před nejčasnější provozní událostí | PARTIAL | PARTIAL | PUB R13PUB | Ø |
| MA-13-0237 | 2532 | Interní Draft edit není provozní událost | PARTIAL | PARTIAL | PUB R13PUB | Ø |
| MA-13-0238 | 2532 | Nevalidní kombinace operation-scoped blocker a nejbližší povolený week | PARTIAL | PARTIAL | PUB R13PUB | Ø |
| MA-13-0239 | 2534–2539 | Before Announcement zůstává pouze první veřejná verze | PARTIAL | PARTIAL | R13PUB initial notice only | Ø |
| MA-13-0240 | 2534–2539 | Publication week pro pozdější změny a Tournament Update | NOT IMPLEMENTED | NOT IMPLEMENTED | R13PUB no update clock | Ø |
| MA-13-0241 | 2534–2539 | Pending změny pouze Admin, společný update možný, individuální audit | NOT IMPLEMENTED | NOT IMPLEMENTED | R13PUB no update clock | Ø |
| MA-13-0242 | 2541 | Po actual announcementu Before Announcement zakázáno bez historie | PARTIAL | PARTIAL | R13PUB initial notice only | Ø |
| MA-13-0243 | 2541 | Emergency Update během týdne účinný na bezpečné hranici s důvodem | NOT IMPLEMENTED | NOT IMPLEMENTED | R13PUB no update clock | Ø |
| MA-13-0244 | 2541 | Změna nepřepočítá dřívější rozhodnutí a historii | PARTIAL | PARTIAL | PUB | Ø |
| MA-13-0245 | 2543 | Historický Viewer právě tehdy známá public verze | INCORRECT | PARTIAL | T13-1 PUB R13PUB | Ø |
| MA-13-0246 | 2543 | Admin obnoví interní pending verze, public timing, event, audit | PARTIAL | PARTIAL | R13PUB initial notice only | Ø |
| MA-13-0247 | 2545 | Alternativa bez oznámeného turnaje pouze branch/history a regenerace následků | PARTIAL | PARTIAL | §7 LC | Ø |
| MA-13-0248 | 2545 | Původní branch zachovaná nebo obnovitelná | PARTIAL | PARTIAL | §7 | Ø |
| MA-13-0249 | 2547 | AI plánuje jen tehdy skutečně veřejně potvrzené turnaje | PARTIAL | PARTIAL | R13LC T13-5 points/notice | Ø |
| MA-13-0250 | 2547 | AI nečte skryté plány či budoucí announcement | PARTIAL | PARTIAL | R13LC T13-5 points/notice | Ø |
| MA-13-0251 | 2549 | Predikce budoucího opakování turnaje z veřejné historie pozdější směr | UNDECIDED | UNDECIDED | M scope | Ø |

Dílčí vzorek 251 ID, 240 účinných (včetně stále rozhodnutých budoucích kontraktů mimo PA); audit B 240, C 240; zbývá U 0/0 v evidovaném vzorku. Žádná celková shoda §13 netvrzena; další volné ID MA-13-0252. Kombinované řádky, budoucí odložené podrobnosti a překryvy §4/§6/§15 doplnit/dedup. Prioritně §14–18.

**Residual reuse §4/R4S-3:** MA-13-0011/12/0072/73/74 přehodnoceny P na obou pinech. Dry-run candidate ID/key deterministic/read-only, obsahuje ale name/category/week a ne obecný stabilní Series+season+occurrence; C má fixture-specific S2 materialization. Ne nový runtime důkaz.

## Residual R13I/L · trvalé identity a budoucí mimořádný lifecycle · 23.12. 17:38 CET

**R13I – Series a skutečná historie (P1).** B/C [TournamentMasterService](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/tournament_master_service.py) shodný slug/name grouping, tour_levels/countries jen odvozené množiny, ne explicitní immutable Series; T04-2 již doložil rename mění derived ID, ne Saved sportovní záznam. [B/C SeasonCalendarService](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_calendar_service.py#L505-L533) konstruuje EVT-year-W-template, takže v běžné file-backed cestě přesun týden/template při rebuild vyrobí jiný ID; netvrdíme, že změní dříve uložené sportovní Edition. [ATP source adapter](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/atp_reference_package_adapter.py#L61-L105) vyžaduje dated category history a přesné Category references, pouze opaque source ne sporting; known-not-held a datované návraty existují v historických podkladech. C [S2 fixture](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_second_season.py#L46-L98) vytvoří separátní Series {series_id,name}, explicitní odkaz, event ID odlišné od plan ID v overrides, category/termín podle S2 delta, host/název podle předchozího. S1 vazba jen evidence map, ne obecný typed Series record. Dva sezony fixture nejsou 76×25 acceptance, všeobecná architektura R4H/R4S stále P. B [generic CalendarEvent](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py#L190-L247) plan ID nemá, C [CalendarTourEdition](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L73-L112) typed edition_id, name, clock, points but not series_id/plan/edition_number as independent sporting fields. Generic Run Calendar projekce ověřuje event_id proti source_entity_id, ne plan uniqueness. B/C [PlanningSeasonCalendar](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/planning_season_calendar_service.py#L166-L180) kontroluje unikátní event ID, před materializací je whole planning list editovatelný (save_calendar#L253-L274), nikoli obecný audited cancellation Plan. P pro bez-startu editable removal; mimořádný post-announcement cancellation níže.

### FIND-13-003 · P1 · Generic kalendář nechrání Series overlap ani jedinečnou materializaci plánu (T13-3)

Na B i C **přímo ověřeno** v SeasonCalendarService.validate_calendar_events (#L402–455 [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_calendar_service.py#L402-L455) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_calendar_service.py#L402-L455)). Python 3.12.16; izolovaný archive src z obou pinů, žádná databáze nebo Save. Použity skutečné SeasonCalendarEvent, season 2000/2001, unranked, CZE/Europe, template cup-template, MD8, duration2, explicit event_level_overrides {series_id,edition_plan_id} podle tvaru C S2, ne skutečný imported fixture. Všechny případy C/B identické:

| Vstup | Výsledek errors |
|---|---|
| Cup-1 SW10–11, Cup-2 SW11–12, stejná Series A, různý plan | [] |
| Cup-1 SW10–11, Cup-2 SW12–13, stejná Series A, různý plan | [] (pozitivní kontrola) |
| Cup-1 SW10–11, Cup-2 SW11–12, odlišná Series A/B | [] (pozitivní kontrola) |
| Stejné event_id, různé SW | duplicate_event_id |
| Odlišné event_id, SW10–11 a SW12–13, stejný edition_plan_id plan-1 | [] |

Všechny hlásí pouze běžné nesouvisející warnings (no_*_tour_events, no_events_first_4_weeks/final_4_weeks, ranking_race_not_integrated), bez Series overlap/conflict. MA-13-0036 výslovný PA invariant, generic validátor jej nedodržuje ani s explicitním Series override. MA-13-0018 na B absence typed Plan, na C validátor nepoužije plan ID, jehož tvar fixture skutečně zapisuje; chyba hranice validation, ne prokázaný skutečně Saved duplicate/match ani chyba pevně reviewovaného S2 fixture. [ATP source mapper](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/atp_earth_week_mapping.py#L175-L202) naopak duplicate source_identity year+series odmítá, [source loader](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/atp_historical_calendar_source.py#L186-L199) zakáže druhou dated Series v témže roce. To je ochrana přesného současného source datasetu, nikoli universal occurrence contract: chybí occurrence_key a podpora dvou uskutečnění stejné Series v roce. Neodstraňovat source-only guard bez explicitního zdrojového schématu. 

**FIND-13-004 · P1 – chronologické číslo Edition neexistuje jako sportovní autorita.** Prohledány exact oba src+web (edition_number, edition_no, edition_index, edition_ordinal, edition_sequence, provisional edition, series ordinal/counter/number). Kandidáti jen counts celých season/summary, nikoli permanentní pořadí Series. [CalendarTourEdition](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L73-L112) nemá typed number, ani [season summary](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_season_summary.py#L96-L155) nepočítá pořadí podle skutečného startu, ale jen result_confirmed entries a count. Tím není implementován first-rally lock, provisional display, audited explicit correction/positive uniqueness nebo late-history conflict workflow. [B/C Search](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/explore/ViewerSearchPage.tsx#L90-L107) otevírá event_id, filtrování event fields #L269-L275, copy na L46 výslovně říká earlier Series names nepokryty. Current-name grouping a Saved Edition name snapshots ještě nejsou jednotná Series historie, tedy MA-13-0046 P, 0047–48 N. Není zapotřebí znovu provádět existující rename test ani dlouhou simulaci.

**R13L – v72 odložený mimořádný lifecycle, ne PA blocker.** [Lifecycle service B/C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_event_lifecycle_service.py#L18-L48) odvozuje stage z uložených artifact layers; pouze generic CalendarEventStatus zná cancelled, ne důvod/historickou nonplayed authority. Nativní state result_confirmed vyžaduje tournament fingerprint, běžný confirm result po platném dokončení; žádný published cancellation/reopen, Suspended, Abandoned, partial ABN log nebo exceptional title/payout contract v examined authority. §6/R6H a §16 odlišují RET/W/O/DQ jednotlivce. Starší explicitní budoucí rozhodnutí M2252–2298 zůstávají N (50 P jen status); M2302/PAQ-080 je novější výslovný scope override, **tyto N nepřidávat do PA block listu**. Naproti tomu numbering actual-start, stabilita Series a same-season overlap jsou nezávislé již potvrzené požadavky, nejsou automaticky odloženy společně s mimořádnými stavy.

**Doporučení (nikoli rozhodnutí):** zavést jednu explicitní authority Series → plan (season_id + occurrence_key) → Edition. Při materializaci ověřit unique plan receipt a interval konflikt jen uvnitř Series; parallel různých Series ponechat. Historické číslo odvodit z audit event prvního skutečného rally v chronologickém slotu, nikoli count ukončených turnajů nebo termínu; zachovat původní Saved ID a Replay. Pro PA nejprve stabilní identity běžných opakování a neduplicitní plány FAX+ATP, číslování a common-history reads; budoucí emergency workflow zvlášť. Nevyžaduje nyní implementaci, refactor nebo schema migration v tomto PR.

**Lokátory §13.1:** M2216 souhrnný úvod k Edition (MA-13-0021–31), M2219 source plan provenance již MA-13-0017. M2196 scope celé kapitoly, nikoli samostatný požadavek; žádné nové MA. Dále §13.3 inheritance/bulk. 

## Residual R13P/B · plánování a hromadná správa · 23.12. 17:48 CET

**R13P – rozlišit tři různé mechanismy.** §4/R4S-3 read-only Season Builder candidate key není celý Season Builder. B/C stejný [real create-only endpoint](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_seasons.py#L1440-L1660) přijímá **pouze season_template a neexistující cílový kalendář**, explicitní confirm/audit reason/mutation_scope=create_only, recomputed preflight/dry-run/identity references; stale candidate fingerprint selže. UI [SeasonBuilderPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SeasonBuilderPage.tsx#L433-L443) má skutečnou explicitní create mutation, nikoli jen disabled preview. Pro celý target season vytváří plné event řádky s novými ID podle season/week/index (ne canonical Series+occurrence), ne nezávislé lazy materializace každého platného návrhu. [Testy create-only](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_season_builder_apply_create_only_command_api.py#L252-L289) již pokrývají success a persisted events, identity guard, duplicate target a audit fail closed před zápisem; nebudeme opakovat. Níže specifická odlišná kontrola skutečného data a bodové autority, kterou tento existující success test nekontroluje.

Druhý, [PlanningCalendarApplyTemplatePlanService](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/planning_calendar_apply_template_service.py#L119-L188) porovná zvolená template event IDs a target fingerprint, recomputes reviewed diff, planned/skipped/rejected rows. [Identity matching](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/planning_calendar_apply_template_service.py#L249-L305) preference source template+event provenance, název/kategorie je detection-only, lock zachován; odmítá více vybraných zdrojových eventů se stejným normalized name/category i když mají různé termíny a source IDs. Toto je template planner omezení, ne prokázaný zákaz v každé sportovní authority. Real [apply](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/planning_calendar_apply_template_service.py#L530-L620) pouze copy_missing_only, vyžaduje clean celý plán, žádné update; backup + recheck target fingerprint po audit reservation a [materializuje list](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/planning_calendar_apply_template_service.py#L653-L706) kopíruje konkrétní hodnoty a provenance do nové celé planning season, nikoli sparse inherited overrides. Template source changes automaticky neupraví již uložený kopírovaný event. Není sportovní Saved Run/Branch authoring. Třetí je C [reviewed S2](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_second_season.py#L130-L218), má Series+plan reference, prior fixture a S2 category points, ale hardcoded prior S1, nikoli univerzální nearest-existing Edition/skip-gap mechanismus. Native notice/due entry používá Saved materialized bindings (§6, §13/PUB), current transition blokuje chybějící due prerequisite; nepřečte libovolný vzdálený lazy plan. Proto P pro dílčí preview, confirm, edit/import, recompute identity, výběr/konflikty; úplná atomika **jednotlivých** propojených/nezávislých virtual plans a živá dědičnost do konkrétních locků neprokázána. Změna From this season onward a zachování explicitně override s per-field impact diff nemají nový obecný authority contract (N).

### FIND-13-005 · P1 · Create-only Season Builder může označit kalendář za čistý, přesto nenese platný clock ani explicitní Ranked points (T13-4)

**Přímo ověřeno B/C na izolované aplikační hranici, ne HTTP ani Gen II kariéra.** [Exact route construction](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_seasons.py#L1779-L1804) B=C dává calendar_year=None, year_week=season_week, default legacy ranking config bez explicitní Category×target season table. [Persisted validator](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_calendar_service.py#L300-L380) neověřuje year mapping ani explicitní points; na rozdíl od validate_calendar_events#L402–455. Endpoint až po create_calendar_if_absent a audit reservation volá validate_persisted_calendar, response applied=True nezávisle na reported status. Není transaction pro úplný valid sportovní objekt. Final audit failure po Save vrací HTTP500 s applied=True (explicitně, ne tajný rollback).

Reprodukce Python 3.12.16: izolovaný src z B/C, AST vyňatý **skutečný** blok post_season_builder_apply_create_only_command od assignment persisted_events po created, bez změny kódu či mocku konstrukce. Synthetic candidate cup-slot, 2000/2001 FAX SW25–26, WORLD_TOUR Gold MD8, CZE/Europe, duration2. Exact route construction + SeasonCalendarService.create_calendar_if_absent na temp JSON, čteno novou service instancí, oba validátory. Záměrně se neprovádí preflight HTTP, důkaz pouze downstream konstrukce/persistence pro typed candidate.

| Výstup B/C | Skutečná hodnota |
|---|---|
| Saved event_id | EVT-2000-2001-W25-001 |
| calendar_year / year_week | None / 25 (FAX SW25 má 2000/W61) |
| ranking_configuration_legacy / points_table_complete / ranking_points_table | True / True / {} |
| validate_persisted_calendar | clean, 0 errors |
| validate_calendar_events na témže objektu | calendar_year_missing |
| pozitivní control: explicitní date 2000/W61 v kopii | 0 low-level errors |

Není důkaz, že běžný nativní C builder použil toto staré schema nebo že konkrétní ranked zápasy z tohoto kalendáře již chybně přidělily body. Je to prokázaná nekonzistence stock legacy authoring po materializaci, independent of downstream point authority. MA-13-0082 INCORRECT v této hranici (ne pouze neexistující lazy commit), MA-13-0095/97/98 zůstávají širší P (SeasonCalendarService._build_events a C reviewed S2 umí vyřešit target season table a clock), zpřesněný evidence. §4/§6/§18 již doložily jiné cesty date-review a explicit points guard. Doporučení (není rozhodnutí): nikdy neoznačit preview za validní jen proto, že je syntakticky čisté. Ordinary Admin materialization před uložením vyžaduje jednu RunCalendar-aware validation authority, explicit ranked config a target points receipt, ne legacy default; safe atomic rejection bez consuming identity. Oddělit planning-only draft od sport-ready Edition. Není potřeba nové globální CI nebo velký run k důkazu této chyby.

**R13B – hromadná práce s Series.** Planning template import umí explicitní source event IDs, copy missing po preflight, backup, provenance a explicitní confirmation, ale ne výběr existujících ročníků vybrané Series napříč sezonami ani per-property target edit/copy set. B/C search a TournamentMasterService §13/R13I opakovaný current derived name, special ATP reference viewer a C S2 snapshot nikoli Admin Series editor. Proto MA-13-0113–17 N, i když planning template preview existuje, nejde o zaměnitelný mechanismus. MA-13-0118 P pro snapshot kopií v planning template (jednorázový přečtený source object, pozdější registry změna jej nepřepíše), ale cross-Edition property-copy workflow neexistuje. 

**Lokátory §13.3:** M2308 intro k 0068–70; M2318 spouštěče 0075–79; M2338 souhrn vlastností 0096–0100; M2350 intro k volbám 0103; M2360 scopes 0105–08. Všech pět aliasy, žádný nový MA. 

## Residual R13SC/AV · Match Day, fair-rest a souběhy · 23.12. 17:52 CET

**R13SC – časový rozsah.** [B/C SeasonCalendarService persisted validation](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_calendar_service.py#L326-L340) dovolí víceweekové duration uvnitř sezony, ale warning duration_unusually_long vyvolá až celková duration **>3**, další warning event_spans_many_weeks při end-start>=3. Rozhodnutí M2396 je **Main Draw >2 týdny** nezávisle na Q. Tři týdny čistého MD tedy nevygenerují požadovaný duration warning, zatímco čtyři týdny celkem včetně Q mohou upozornit i pro dvoutýdenní MD. Statický přímý rozpor, MA-13-0123 X B/C, ne tvrzení o nové sportovní chybě C. [KnockoutRunSchedule](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/knockout_run_schedule.py) domain umožňuje rozložit různé rounds do více weeků jedné sezony, exact chronological keys, explicit round counts per physical bracket, každý round má jedinou pozici; C [configured_qmain](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/configured_qmain.py#L215-L270) explicit schedule source lineage, datum první Q a poslední MD, old pilot restricted consecutive W52 Q/MD and 4/4/1 shape; C nové versioned geometry podporuje libovolné validní W52/W61 rounds within season, nikoli libovolný ATP profile ani Team WC. ATP [schedule preview](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/atp_knockout_schedule_preview.py#L35-L84) validuje výslovný návrh proti exact source Q/Main weeks, read-only sporting_execution_ready=False. B generic scheduler manual day positions může rozdělit jednotlivé zápasy kola, auto plan mapuje round→jeden day; C canonical scheduler vždy jedna pozice round, bez obecného rozsahu více dnů. P pro víceweekové Main a rozdělení round, žádný důkaz celého Admin tříweekového Main play-through. §6/§15 QX důkazy 35/39 games neutral (§13/QX), nikoli další nový test.

### FIND-13-006 · P1 · Fair-rest scheduler neoptimalizuje rozhodnutou lexikografickou sadu

[B implementation](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/authoritative_run_simulation_driver.py#L11506-L11574) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py#L11575-L11640): přiřadí day=round, pro MD posun o Q rounds, zkontroluje feeder earlier day a známého hráče jen jednou/den. Sort klíč max(feeder day,within-day order), deterministic hash, group id. First-round/direct-only matches mají (0,0) bez ohledu na carryover minulého týdne. C native používá explicit round positions, místo optimalizace těchto sedmi priorit. Samotný provenance text driveru uvádí carryover/minimal-reflow/travel optimization remains follow-up. Není sedmikriteriální lexicographic optimizer. Priority 1/2 N; 3 P (heuristika later feeder); 4 P (po Q přísně později, ne maximalizace rozumného rest); 5 N carryover; 6 P immutable layout, ne minimal reflow; 7 P deterministický tie-break pouze mezi rovnostmi této heuristiky, ne všech 6 priorit. [C adopt_schedule](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py#L11764-L11835) přes request/revision fingerprint writer lock, exact retry, jinak **week schedule is already adopted and immutable**, stejný guard na preview. [Saved Match Schedule read model](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_saved_tour_match_schedule.py#L81-L138) promítne přesný původní schedule/group a teprve existující match_id, ne auto minimální přesun po vyřešení hráčů, nezobrazí v1 jako v2. Chybí obecná živá oprava publikovaného pořadí při replacement, venkovní změny mimo PA M2302 ale běžné změny a fair-rest contract M2446 v PA zůstávají. MA-13-0157 N pro change/reflow workflow, ne odsouzení bezpečné immutability.

**Doporučení (nikoli rozhodnutí):** ponechat explicitní time authority, nejdřív validní deterministic scheduler s měřitelnými hard constraints a zveřejnit fairness diagnostics (min rest gap, imbalance, earlier feeder pos, Q/LL, carryover, moved slots). Pak lexicographic score pro porovnání platných schedule variant; zachovat původní verified schedule a auditované minimální změny, ne přeházet aktivní slot po tichém no-show. Pro PA testovat neutrální bracket s konkrétním feeder gap a následným turnajem (bez dlouhé simulace) při implementaci, nikoli znovu všechny stávající regression.

### FIND-13-007 · P1 · Entry portfolio upozornění není obecná skutečná travel availability/discipline

C [EntryObligation/EntryTravelCheck](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_portfolio.py#L48-L88) umí explicitní match_positions, still_competing_from a feasible/infeasible/unknown; _attention#L219–242 čte tyto vstupy. Důležité zpřesnění: skutečné volání [native_entry_portfolio.py#L852-L862](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_entry_portfolio.py#L852-L862) předává life, schedules, slot, public_ids, prior, **ne obligations/travel** (default prázdné). Stejný [FAX v0.3 first entry caller](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fax_v03_first_entry.py#L117-L128); second reuse _freeze_main. Proto typed _attention existuje, ale nelze jej vydat za produkci všech takových signálů ve skutečném automatickém Entry slotu. Alternativní **skutečně zapojená** concrete availability _review_cutoffs [C native_entry_portfolio#L1060-L1077](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_entry_portfolio.py#L1060-L1077) a [native_commitment_review](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_commitment_review.py): warning based on actual signed cuts plus package round schedule; ReviewedTransfer je explicitní directional site certificate pro whole-Edition gap, ne producer vzdálenosti, ani airline; _check_pair#L1106–1143 dovolí overlap potential same-site fields a nechá actual slot conflict na global authority, separate site vyžaduje reviewed certificate jinak ValueError. Obě cesty review_cutoffs a _check_pair nejprve testují průnik **week sets**, nikoli obecnou adjacent-week transfer availability. Příklad: final W20 slot poslední a druhý venue W21 slot1 bez společného weeku zde review přeskočí (statická inference, ne konkrétní odehraný incident). V rámci týdne může conservative whole-Edition gap odmítnout skutečně dosažitelný transfer po časné prohře. §5/R4 travel_modifier consumer existuje, zdroj travel load chybí, §20 už doložil, že warning != disciplinary case. B nenašel obdobnou still_competing ani ReviewedTransfer authority, starší legacy Week Lock/commitment nepokrývá v70 travel. 
MA-13-0166 P pro dílčí detection a explicit disciplinární zero; 0167/68/70 N pro automatické investigation rychlého vyřazení, skutečné závažnější no-show a omluvené conditioned WD; neimplikovat úmysl z rychlé prohry. 0169/71/72 B N (specializovaný contract), C P konkrétní portfolio/site certificate, 0175/76 P immutable schedule a explicit auditovaný initial adopt, ne sportovní recovery/reflow exception. Všechna numerická pravidla kalibrace zůstávají otevřená, nic nově neschvalujeme. Doporučení (nikoli rozhodnutí): producer actual obligation facts z Saved match positions a výsledků/withdrawal, directional travel evidence od skutečného last played slotu k next commitment (včetně season/week hranic), action attention→review→historically versioned policy, ne tvrdá vina nebo stejný-week blanket lock. Později Travel Load zavést jako explicitní state effect, ne podruhé do výkonu. Bez nového runtime testu nyní.

**Lokátory §13.4:** M2389 intro → 0120–21; M2400,2402,2403 příklad legální překrývající chronologie již 0125–27; M2422 hard-rule intro → 0140–45; M2432 lexicographic intro → 0146–52. Šest lokátorů reconciled aliasy. §13.6 všechny recorded U posouzeny; další §13.8/9.

## Residual R13LC/PUB · lifecycle, ranked status a skutečná veřejná verze · 23.12. 17:57 CET

**R13LC – soukromé Drafty a stav.** C [EditionDraft](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/edition_draft.py) D09 private incomplete input, operation findings po polích, [book/execute](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/edition_drafts.py#L203-L266) auditable upsert a fingerprint, runtime.pending + explicitní Save; data nejsou předávána Tour, AI nebo Viewer. DraftBook consistency vyžaduje, aby všechny receipt edition IDs stále existovaly; neobsahuje samostatnou delete action/archival tombstone. _require_unused_id chrání active/reviewed/historical Edition ID, [promotion](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/edition_promotion.py#L172-L235) ověřuje exact Saved private Draft match reviewed ranked synthetic source, future notice, explicit source digest; odlišná Scheduled authority a archive private editor, ne obecný návrat přechodu Scheduled → Draft při ztrátě prerequisites. B generic file-backed planning list umí odstranění před použitím (R13I/P), ne úplný audit Plan delete. Generic [RunPackageService.edit_entity](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_package_service.py#L749-L815) nahrazuje payload pod exact state/draft CAS, ne typed Edition/public timing transition; native fork root v2 tuto cestu fail-closed zakazuje (#L112–115). Není důkaz ztracené skutečné sportovní historie. MA-13-0182/83/0202 P. Viewer generický Q-only public stage chybí (nativní detail label application origin není globální stav Qualification entries only); no explicit Unranked Only category/type policy v B/C modelu, jen ranked flag a point table, C draft opraví ranked/unranked. MA-13-0193/0207 N.

[B/C HTTP ranking PATCH](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_seasons.py#L495-L505) kontroluje derived lifecycle.current_stage == planned, [file service](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_calendar_service.py#L154-L174) event.status == planned, nikoli actual public notice / first-rally lock. Blokuje re-ranking po vzniku entry/draw artefaktů i před prvním zápasem, ale explicit public Ranked→Unranked předstartovní impact flow chybí. Native frozen CalendarTourEdition/owned binding point_table jsou invarianty; není nový normal edit/re-rank command po notice. Generic edit payload není proper binding. MA-13-0213/15/17 P pro ochranné guards, ne celé timing contract. 0214/16 N pro veřejný impact update a výjimečné odebrání Ranked. [CalendarRankingResultVersion](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/calendar_source_history.py#L30-L88) a resolver #L135–152 odděluje efektivní korekce od historických snapshotů, zachovává origin timing; §18 korekční pathway nejsou důkaz orchestrace remove Ranked status všech účinků. P pro as-of/versioned correction, nikoli revocation mechanismus nebo kompletní PA compensation.

### FIND-13-008 · P1 · Generic Entry guard má odlišné chování explicitní a legacy Ranked konfigurace (T13-5)

B/C [SeasonEntryBatchService](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_entry_batch_service.py#L90-L153) kontroluje same season/pairwise overlap a event.points_table_complete. [Single Entry](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_entry_list_service.py#L158-L186) stejný points check. Není tu notice guard; authoritative Entry batch path _generate_authoritative_entry_batch bere requested event IDs ze Saved Run Calendar a vrací snapshot-backed proposal (ne native automatic path). C [CalendarTourEdition](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L120-L162) zase striktně kontroluje point table před announcement a canonical binding; native phase konkrétní Q/Main. T13-4 ukázala, jak reálná legacy create-only conversion vytvoří implicitně Ranked/legacy flag s empty table a points_table_complete=True. T13-2 prokázala pouze generic Viewer disclosure, nikoliv AI. T13-5 záměrně izoluje další operation gate: B/C, Python3.12.16; skutečný SeasonEntryBatchService s event_snapshots typed CalendarEvent SW10, notice budoucí SW7, status planned, MD8, FAX W61/O37, dry_run=True; jediný explicitní test double EmptyRoster vrátí players=[] a spočítá volání get_active_players; žádný reálný roster, DB ani simulated decision. Výsledky identické:

| Vstup | points_table_complete | Roster read | Výsledek |
|---|---|---:|---|
| explicit Ranked + {} | False | 0 | Ranked incomplete points guard, named required stages |
| default legacy Ranked + {} | True | 1 | No active season players |
| explicit Unranked před notice | True | 1 | No active season players |

Pozitivní kontrola explicit incomplete guard funguje. Legacy implicitní incomplete projde kontrolou do získání autoritativního hráčského vstupu a future notice se zde neověří ani u Unranked. To je přesný rozdíl validation boundary, **ne prokázaná dokončená AI volba, uložený entry list, skutečný neplatný sportovní start či únik native D09 draftu**. Proto P pro celkový AI safety contract a praktické P1 doporučení: native product entry čte pouze authenticated public-version receipt s complete exact Ranked points, ne kompatibilní legacy boolean. Staré nerelevantní legacy cesty po přechodu na Gen II spíše oddělit/archivovat; žádná změna runtime v tomto PR.

**R13PUB – announcement versus veřejná editace.** B má také CalendarTourService transition announced_edition_ids a actual notice guard pro sporting command (B L1700/L1792; C [L1735–1770/L1834–1851](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1735-L1851)), C [CalendarAnnouncementBatch](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_announcement_batch.py) ověřuje skutečnou one-time publication v přesném transition/rankingu, ne plán, as_of nemůže být budoucí. C [native Viewer projection](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_viewer_projection.py#L36-L83) filtruje ordinal a actual announced IDs nebo prestart notice; C native portfolio _announced guard/freeze actual public_ids (§6/R6H), timing.main_open notice +1 v [automatic_entry_plan](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/automatic_entry_plan.py#L165-L190). Oddělit skutečnou public autoritu od samotného explicitního future notice v source. B/C T13-1/2 generic Saved Viewer nezná tento filtr, B/C T13-5 generic Entry route neověřuje notice, C nativní dílčí guard je pozitivní, nikoli celý PA historický public contract. MA-13-0229 B X, C P, explicit scope. Series default lead a Category fallback chybí: C [ATP source](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/atp_sourced_edition.py#L109-L115) exact occurrence profile.native_announcement_lead_weeks, nikoli obecné rozhodnuté 3-level inheritance (MA-13-0234/35 N). D09 future private Draft může opravovat před první public událostí; po promotion identity chráněna, ale obecné Before Announcement/Publication Week/Emergency Update chain v src/web nezjištěny (grep before.announcement/emergency.update/tournament.update), generic raw edit version Saved != public change boundary. Native initial announcement a saved point projections nepokrývají oddělené pending public versions/aggregate World Event s individuálními edit audits. MA-13-0239/42/46 P pro private/published/history a guard, 0240/41/43 N pro explicitní public version/update clock. §7 branch/history existuje, nikoli automatická inverse causal regeneration skrytého turnaje.

**Lokátory:** M2526 intro k hierarchii 0233–35; M2530 Category fallback již 0235 (mechanical locator 2529 omylem ukazuje Series řádek; zachováno ID, přesný M2530 přidán); M2196 scope celé kapitoly, není nový požadavek. Tím všech 16 původních mechanicky neadresovaných řádků crosslinked. 251 MA, 240 účinných, B240/C240 posouzených v recorded sample, U0/0; žádné nové MA ani nové V. Neznamená úplný sémantický denominator, ani první PA fully implemented. Mimořádný v72 lifecycle odložený a není další PA gate; běžná public version, ranked config, same-Series identity, entry guards, fair-rest zůstávají. Další §15.
