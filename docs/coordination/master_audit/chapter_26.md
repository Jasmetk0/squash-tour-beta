# §26 · Velké samostatné soutěže (dílčí audit)
[Osnova](chapter_index.md) · [Metodika](README.md) · [§15](chapter_15.md) · [§18](chapter_18.md)

23.12.2026 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. M4756–4881. Rozlišujeme obecný Finals kontrakt od konkrétního FAX reference D06; týmové/olympijské sportovní požadavky mimo první PA. 132 ID, 118 účinných, 118 B / 118 C posouzeno. Inventura zatím nezaručuje úplnou atomizaci odložených týmových pravidel. Stavy statické, žádné nové testy bez konkrétního důvodu.

## Evidence

- A · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/finals_race_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_race_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/finals_race_projection.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_race_projection.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/finals/race_configuration.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/finals/race_configuration.py). Konfigurace Run/Branch/season/Finals event/Best N/categories + cutoff publication, Ranking Transition a Calendar fingerprints. Zdroj bere skutečné canonical award/result, first publication <= cutoff, season a event.category; award.race_points_awarded je dle point_award_authority roven skutečným ranking points. Category-only whitelist sama neověřuje tour/individual scope. Cutoff validace pouze nezakazuje starší existující publikaci než poslední před Finals; ruční configure a build snapshot jsou samostatné API commands, nejsou důkaz automatické publication-triggered freeze. Finals samotné není explicitně odfiltrováno event ID, běžný časový cutoff ho vyloučí; design FAX v C navíc přesně ověřuje terminal před cutoff. Store freeze a fingerprint jsou významný základ, úplný workflow se Save/Restore zbývá doložit.
- K · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/finals/race.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/finals/race.py). Frozen typed Race input odmítá foreign Run/Branch/season/late/duplicate source a player/Edition duplicate; nezávislé Best N, descending point profile padded with zeros, stored unique tie_break_token; předchozí rank ani player ID v rozhodujícím sort key. Projection bere token z Ranking Transition. Nezaměňovat se starším RaceTable.
- S · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/finals/participant_selection.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/finals/participant_selection.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/finals_participant_selection.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_participant_selection.py). Explicitní calendar event IDs, strict len(direct events)<capacity, actual canonical champion/first publication/season kontrola; duplicate champion -> one slot, zbývající z Race, seeds jen podle Race. Kapacita 1–128 v canonical modelu, není forced8. Neprokazuje libovolnou konfiguraci bez workflow UI. Rule-based automatický výběr skupiny eventů nebyl doložen.
- R · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/finals/race_replacement.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/finals/race_replacement.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/finals_race_replacement.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_race_replacement.py). Nonblank reason, frozen selection/Race, vacancy-local declines, next ranked candidate, stale guard, no re-entry of withdrawn, seed ordered; generic draw cutoff kontroluje W/O a již eliminated, změna state/draw je audit autorita. **Domain candidate exclusion = již selected, withdrawn a declined. Input nemá health, retirement, suspension ani eligibility/availability snapshot.** Projection Race používá celý transition roster, ne eligibility list. Generic service preview pouze načte frozen Race/selection, effective state a případný draw cutoff. Ani C [Saved replacement verifier](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_fax_finals_replacements.py) nepřidává availability, deterministicky reprodukuje stejné offer/decision. Doložena absence tohoto guard v příslušném výběru, nikoli actual incident nabídnutí retired hráči po konkrétním Save (možné dodatečné enforcement jinde). Decline sám nevytváří sanction, neprokázána běžná povinnost účasti/health exceptions.
- V · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_finals_race_read_model.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_finals_race_read_model.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_finals_race.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_finals_race.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/viewer_finals_race.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/viewer_finals_race.py). Read side z vybrané Saved Revision, validates Race/selection/effective state lineage/scope, vrací rank, counted results, seed a qualification source. Pouze uložené Race snapshots; není důkaz rolling standings každý týden ani úplného seamless native Admin flow. Existující tests/application/test_world_tour_finals_race_authority.py, test_world_tour_finals_participant_selection_authority.py, test_world_tour_finals_race_projection.py, test_viewer_finals_race_read_model.py: statická evidence test fixtures, nikoli tento nový běh.
- L · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/finals/engine.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/finals/engine.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/finals_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_service.py). Legacy FinalsEngine qualifier_count 8, reserve_count 2, seed_groups pevně A/B, _simulate_group odmítá velikost mimo 4; vlastní standings sort match wins, 2-way H2H, raw set/game difference, seed, player ID (ne v68 ratios a explicit unresolved). Service stále konstruuje legacy engine. Je to odlišná cesta od canonical Race+generic tournament authorities, ne důkaz že tento legacy engine řídí C FAX nebo ordinary native Admin. Legacy default8 sám není chyba konkrétní D06 fixture, ale jeho pevný formát nesplní obecnou M4764.
- F · [C reference JSON](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/support/fax_reference_season_v03.json), [C adapter](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_reference_v03_finals_plan.py), [C contract](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/FAX_V03_FINALS_AUTHORITIES.md), [C integration report](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/FAX_V03_FULL_SEASON_INTEGRATION_REPORT.md), D06 a [PA přehled](prealpha_playability.md). Přesná reference WC MD128 (96 direct, 8 WC, 24 Q); Q192/24 spots, 168 Q +127 MD matches, shared KO. Finals: capacity8, Q0, Best15, cutoff SW55, all seven World Tour ordinary categories, WC/D01–03 direct (4<8); 2×4, 2 postupují, 12 group+3 KO matches, A1–B2/B1–A2, BO3 groups/BO5 KO; group win ranking 350 + terminal KO reward 900/1650/2450, group standings 4/0 či 3/1 je samostatná tabulka. Adapter používá shared selection, field, topology, schedule, standings, crossings a hybrid authority; normal component points preview výslovně neinstaluje ranking, abnormal group fail closed (nechybí schválené číslo). C navíc native Saved FAX source/adapters + skutečný interní FAX run dvou sezon z D06/§17; #2391 1201/1201 no-anchor Replay samostatný novější PR. Neznamená automaticky běžný produktový tournament setup, všechny formáty, všechny emergency scenarios nebo per-event samostatnou akceptaci. B společné kernel a reference scope, ne stejný native integration proof. M4778 Race seed viz MA-26-0038 bez duplicitního ID.
- T · Týmový scope M4796 výslovně mimo první PA, olympiáda M4876 post-PA. Hledání roster_capacity / roster_lock_week / TeamChampionship v B src bez hitu, ale není důkaz absence každé alternativní implementace. Nezapočítáváme jako pre-alpha blockers, stav U dokud neprojdeme týmový data model a scope. Obecné individual Q/KO/format/calendar mechaniky viz §13–16, Sporting Representation §10 a played-W/O evidence §21.

## FIND-26-001 · P1 · Způsobilost náhradníka není součástí frozen Race offer

R a A: Race pořadí není totožné s roster eligibility. Candidate selection pracuje i s hráči s nulou bodů a s Transition rosterem; neporovnává jejich aktuální eligibility/available state. Nezavádět nový sportovní katalog důvodů. Doložit příslušnou autoritu pro aktuální způsobilost k nabídce i přijetí, důvody přeskočení a jejich Saved/Replay fingerprint; pro případy retired/injured/disqualified zvolit přesně schválené pravidlo M4774, případně předat PO otevřenou část. Teprve cílený product witness potvrzuje end-to-end dopad.

## FIND-26-002 · P1 · Legacy Finals vs společná sportovní autorita

L vs F: starší separátní Finals implementace má pevné skupiny a seed-first tie-breaking při shodě, zatímco konkrétní FAX C jde přes společné autority a explicitní unresolved. Nelze dobrý FAX demo-run zaměnit za obecný Finals workflow. A zároveň připouští explicitně zvolený starší published cutoff. Potřebujeme doložit normální Admin config→správná poslední ranking publikace→freeze→entry→draw→matches→single official award, historický Viewer a replacement replay, nikoli znovu opakovat dva dlouhé interní runy. Při pozdějším odstranění legacy zachovat source identity a D06, ne měnit formát nebo body.

## PROPOSAL-26-001 · Návrh auditora, ne rozhodnutí

Preferuji jeden společný Edition lifecycle s typovanou kvalifikační autoritou Race a odděleným eligibility attestem k dané nabídce. Snapshot Race se nemění při withdrawal, nově se uloží immutable offer/decision a effective field. Nemít druhý special-purpose simulátor Finals. Nejprve ověřit D06 v běžném Adminu, poté jinou explicitně nakonfigurovanou kapacitu/formát; týmové soutěže až po PA. Cena je migrace/izolace staršího service a více receiptů, ne nové sportovní mechaniky.

## Ledger

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-26-0001 | 4758 | Soutěže jsou konfigurovaným obsahem Official Runu, ne povinné ve všech světech. | PARTIAL | PARTIAL | F,L | NOT YET AUDITED |
| MA-26-0002 | 4758 | Jiný Run smí měnit jejich názvy, cykly, formát a kvalifikace. | PARTIAL | PARTIAL | F,L | NOT YET AUDITED |
| MA-26-0003 | 4764 | Official PA obsahuje individuální sezonní Finals. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0004 | 4764 | Finals je běžná Tournament Edition, nikoli oddělená sportovní autorita. | PARTIAL | PARTIAL | F,L | NOT YET AUDITED |
| MA-26-0005 | 4764 | Kapacitu určuje Edition. | PARTIAL | PARTIAL | S,F,L | NOT YET AUDITED |
| MA-26-0006 | 4764 | Kalendář určuje Edition. | IMPLEMENTED | IMPLEMENTED | A,S | NOT YET AUDITED |
| MA-26-0007 | 4764 | Přihlašovací týdny a uzávěrky patří běžnému Edition workflow. | PARTIAL | PARTIAL | F,L,§13 | NOT YET AUDITED |
| MA-26-0008 | 4764 | Formát není univerzální pevná osmička. | PARTIAL | PARTIAL | F,L | NOT YET AUDITED |
| MA-26-0009 | 4764 | Race kvalifikace a přímé vstupy vedou do MD bez kvalifikačního pavouku. | IMPLEMENTED | IMPLEMENTED | S,F | NOT YET AUDITED |
| MA-26-0010 | 4764 | Pouze schválené obecné turnajové formáty. | PARTIAL | PARTIAL | F,§15 | NOT YET AUDITED |
| MA-26-0011 | 4766 | Season config určuje Best N Race. | IMPLEMENTED | IMPLEMENTED | A,K | NOT YET AUDITED |
| MA-26-0012 | 4766 | Season config vybere způsobilé kategorie. | IMPLEMENTED | IMPLEMENTED | A | NOT YET AUDITED |
| MA-26-0013 | 4766 | Výchozí FAX zahrnuje jen bodované individuální World Tour. | PARTIAL | PARTIAL | A,F | NOT YET AUDITED |
| MA-26-0014 | 4766 | World Championship v nejvyšší Tour zahrnut. | PARTIAL | PARTIAL | R26WC | NOT YET AUDITED |
| MA-26-0015 | 4766 | Elite/Challenger/Development a týmové soutěže mimo FAX Race. | PARTIAL | PARTIAL | R26WC | NOT YET AUDITED |
| MA-26-0016 | 4766 | Výsledky patří do stejné sezony. | IMPLEMENTED | IMPLEMENTED | A,K | NOT YET AUDITED |
| MA-26-0017 | 4766 | Race zachová skutečně přidělené ranking body. | IMPLEMENTED | IMPLEMENTED | A | NOT YET AUDITED |
| MA-26-0018 | 4766 | Finals nemění zpětně vlastní cutoff Race. | PARTIAL | PARTIAL | A,F | NOT YET AUDITED |
| MA-26-0019 | 4766 | Jiné sezony/Run mají vlastní scope. | IMPLEMENTED | IMPLEMENTED | A | NOT YET AUDITED |
| MA-26-0020 | 4766 | Změny nepřepisují starší Race snapshots. | PARTIAL | PARTIAL | A,V | NOT YET AUDITED |
| MA-26-0021 | 4768 | Admin vybere poslední publikovaný WT ranking před Finals. | PARTIAL | PARTIAL | A | NOT YET AUDITED |
| MA-26-0022 | 4768 | Publikace spustí pevný dohledatelný Race snapshot. | PARTIAL | PARTIAL | A | NOT YET AUDITED |
| MA-26-0023 | 4768 | Jen způsobilé dokončené a publikované bodované výsledky k cutoff. | IMPLEMENTED | IMPLEMENTED | A | NOT YET AUDITED |
| MA-26-0024 | 4768 | Snapshot určuje účast a náhradníky. | IMPLEMENTED | IMPLEMENTED | S,R | NOT YET AUDITED |
| MA-26-0025 | 4768 | Snapshot určuje nasazení. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0026 | 4768 | Official Ranking je časová hranice, nikoli náhrada Race pořadí. | IMPLEMENTED | IMPLEMENTED | A,K | NOT YET AUDITED |
| MA-26-0027 | 4768 | Pozdější ranking/výsledky automaticky nemění potvrzenou účast. | IMPLEMENTED | IMPLEMENTED | S,R | NOT YET AUDITED |
| MA-26-0028 | 4768 | Pozdější ranking/výsledky automaticky nemění potvrzený los. | PARTIAL | PARTIAL | S,R,F | NOT YET AUDITED |
| MA-26-0029 | 4768 | Locks, přihlášky a korekce v běžném Edition workflow. | PARTIAL | PARTIAL | F,R,§13 | NOT YET AUDITED |
| MA-26-0030 | 4770 | Admin může vybrat konkrétní přímý champion event. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0031 | 4770 | Admin může definovat pravidla výběru přímých vítězství. | PARTIAL | PARTIAL | S | NOT YET AUDITED |
| MA-26-0032 | 4770 | Diamond/MS není univerzální mandatory seznam. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0033 | 4770 | Možné odlišné direct slots striktně menší než capacity. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0034 | 4770 | Více vítězství jednoho hráče znamená pouze jedno místo. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0035 | 4770 | Duplicitní přímý vstup nepřechází na finalistu ani jiného hráče. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0036 | 4770 | Zbylá místa se plní v pořadí Race. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0037 | 4770 | Direct entry nezlepšuje nasazení. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0038 | 4770 | Seed všech selected výhradně podle Race. | IMPLEMENTED | IMPLEMENTED | S | NOT YET AUDITED |
| MA-26-0039 | 4772 | První tie-break součet Best N. | IMPLEMENTED | IMPLEMENTED | K | NOT YET AUDITED |
| MA-26-0040 | 4772 | Dále lexikografický nejvyšší jednotlivý výsledek, postupně další. | IMPLEMENTED | IMPLEMENTED | K | NOT YET AUDITED |
| MA-26-0041 | 4772 | Úplná shoda jednou uložený deterministic token. | IMPLEMENTED | IMPLEMENTED | K,A | NOT YET AUDITED |
| MA-26-0042 | 4772 | Bez výhody minulého ročníku nebo Official Ranking order. | IMPLEMENTED | IMPLEMENTED | K | NOT YET AUDITED |
| MA-26-0043 | 4772 | Vlastní pořadí a veřejné průběžné pořadí v Adminu. | PARTIAL | PARTIAL | V | NOT YET AUDITED |
| MA-26-0044 | 4772 | Budoucí Viewer respektuje historickou hranici bez future leak. | PARTIAL | PARTIAL | V | NOT YET AUDITED |
| MA-26-0045 | 4774 | Kvalifikovaní mají povinnou účast. | PARTIAL | PARTIAL | R26FIN | NOT YET AUDITED |
| MA-26-0046 | 4774 | Odstoupení vyžaduje uvedený důvod. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-26-0047 | 4774 | Nevzniká automatický trest ani definitivní katalog omluv. | IMPLEMENTED | IMPLEMENTED | R26FIN | NOT YET AUDITED |
| MA-26-0048 | 4774 | Vacancy i po direct entrant nabídne další Race kandidát. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-26-0049 | 4774 | Kandidát musí být způsobilý a dostupný. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-26-0050 | 4774 | Náhradník před přijetím nemá povinnou účast. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-26-0051 | 4774 | Náhradník smí odmítnout bez sankce. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-26-0052 | 4774 | Odmítnutí pokračuje dalším v Race. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-26-0053 | 4774 | Přijetí potvrzuje účast a další odstoupení běžnými pravidly. | IMPLEMENTED | IMPLEMENTED | R | NOT YET AUDITED |
| MA-26-0054 | 4774 | Předběžná oznámení rezerv jsou otevřená. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0055 | 4774 | Počet formálně vedených rezerv je otevřený. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0056 | 4776 | Automatická příprava účastníků podle schválené konfigurace. | PARTIAL | PARTIAL | S,F | NOT YET AUDITED |
| MA-26-0057 | 4776 | Automatická příprava losu stejně jako u ostatních turnajů. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0058 | 4776 | Explicitní ruční změna účasti a náhradníků. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-26-0059 | 4776 | Explicitní ruční změna seedů a losu. | PARTIAL | PARTIAL | R26FIN §15 | NOT YET AUDITED |
| MA-26-0060 | 4776 | Nestandardní zásah viditelný, auditovaný. | PARTIAL | PARTIAL | R,V | NOT YET AUDITED |
| MA-26-0061 | 4776 | Validace kapacity, uzávěrek a návazností. | PARTIAL | PARTIAL | R | NOT YET AUDITED |
| MA-26-0062 | 4776 | Kontrola odehraných výsledků a běžná history/branch repair. | PARTIAL | PARTIAL | R,§7 | NOT YET AUDITED |
| MA-26-0063 | 4776 | Bez tichého přepisu locked/played historie. | PARTIAL | PARTIAL | R,§7 | NOT YET AUDITED |
| MA-26-0064 | 4778 | Finals obecné Skupiny/Skupiny+pavouk/Pavouk. | PARTIAL | PARTIAL | F,L,§15 | NOT YET AUDITED |
| MA-26-0065 | 4778 | Navazující KO vychází z dosaženého pořadí ve skupině. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0066 | 4778 | Předem určené křížení bez nového Race reseed. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0067 | 4780 | Finals vlastní konfigurovaná Official Ranking point table. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0068 | 4780 | Hybrid má samostatnou phase tabulku group wins a KO stage. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0069 | 4780 | Jeden agregovaný turnajový výsledek v Best N. | PARTIAL | PARTIAL | F,§18 | NOT YET AUDITED |
| MA-26-0070 | 4780 | Group table points nejsou Official Ranking points. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0071 | 4780 | Explicitní kombinace nepřičítá dvakrát stejnou odměnu. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0072 | 4780 | Konkrétní kombinace exceptional results zůstává otevřená. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0073 | 4782 | Pevná osmička, ladder a dva čtyřčlenné group jako univerzální pravidlo nahrazeny; D06 konkrétní konfigurace může být 8. | SUPERSEDED | SUPERSEDED | M,F | NOT YET AUDITED |
| MA-26-0074 | 4784 | Finals capacity, Best N, značka a čísla table: původně otevřeno; D06 konkrétní reference, ne invariant. | UNDECIDED | UNDECIDED | D06 | NOT YET AUDITED |
| MA-26-0075 | 4784 | Sankce neodůvodněného withdrawal a reserve workflow otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0076 | 4788 | Individuální MS součást první PA jako Tour event. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0077 | 4788 | MS KO s kvalifikací sdílí společný engine. | PARTIAL | PARTIAL | F | NOT YET AUDITED |
| MA-26-0078 | 4790 | Default MD128 pro Official Run. | NOT IMPLEMENTED | PARTIAL | R26WC | NOT YET AUDITED |
| MA-26-0079 | 4790 | Q kapacita a uspořádání mohou měnit mezi ročníky. | PARTIAL | PARTIAL | §15,F | NOT YET AUDITED |
| MA-26-0080 | 4790 | Bez národních kvót pro individuální MS. | PARTIAL | PARTIAL | R26WC | NOT YET AUDITED |
| MA-26-0081 | 4792 | W48–50 a vysoká tabulka starší návrh, ne invariant. | SUPERSEDED | SUPERSEDED | M | NOT YET AUDITED |
| MA-26-0082 | 4796 | Mužský Team WC je budoucí obsah Official Runu mimo PA. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0083 | 4798 | Team WC každý lichý kalendářní rok. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0084 | 4800 | Mezistátní duel přesně šest individuálních zápasů. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0085 | 4800 | Každý BO5, do 11, rozdíl dvou. | PARTIAL | PARTIAL | R26TEAM §10/16/18/21 | NOT YET AUDITED |
| MA-26-0086 | 4804 | Jediný neměnný ranking snapshot pro celý Team WC. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0087 | 4804 | Poslední dokončený Official MSA ranking před roster lockem. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0088 | 4804 | Pozdější ranking nemění soupisky ani pozice. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0089 | 4806 | Neklasifikovaný hráč k locku nesmí být nominován ani později nahrazen. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0090 | 4808 | Pouze platné Country sporting representation k locku a daná země. | PARTIAL | PARTIAL | R26TEAM §10/16/18/21 | NOT YET AUDITED |
| MA-26-0091 | 4808 | World a FAX Neutral nelze nominovat, nemají vlastní tým. | PARTIAL | PARTIAL | R26TEAM §10/16/18/21 | NOT YET AUDITED |
| MA-26-0092 | 4808 | World Select pouze samostatná exhibice mimo Team WC statistiky. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0093 | 4810 | Roster capacity děděná/override pro každou team Edition. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0094 | 4810 | Validace kapacity podle konkrétního formátu, ne globální minimum. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0095 | 4812 | Roster lock week konfigurovatelný s default poslední dokončený week. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0096 | 4812 | Ranking snapshot k roster lock dohledatelný Adminem. | PARTIAL | PARTIAL | R26TEAM §10/16/18/21 | NOT YET AUDITED |
| MA-26-0097 | 4814 | Výběr až šesti dostupných hráčů z uzamčené soupisky pro duel. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0098 | 4814 | Sestavu mezi duely lze měnit. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0099 | 4816 | Engine řadí šestici podle pevného snapshotu, ne takticky. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0100 | 4816 | #1 proti #1 až #6 proti #6. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0101 | 4820 | Náhrada po lock pouze doložená vážná událost, ne taktika/form/ranking. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0102 | 4822 | Každou náhradu jednotlivě schvaluje FAX. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0103 | 4822 | Replacement splní representation a je klasifikován už v snapshotu. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0104 | 4824 | Trvalá náhrada jedna za jednoho, původní hráč se nevrátí. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0105 | 4824 | Roster nikdy nepřekročí kapacitu. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0106 | 4826 | Bez pevného počtu náhrad, individuální rare approval. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0107 | 4830 | Neúplná sestava obsadí nejvyšší místa podle snapshotu. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0108 | 4830 | Chybí nejnižší pozice, např. #6 W/O. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0109 | 4832 | Technické W/O nevytváří individuální win/loss/H2H/duration. | PARTIAL | PARTIAL | R26TEAM §10/16/18/21 | NOT YET AUDITED |
| MA-26-0110 | 4834 | Týmový tie-break technické W/O 3:0 sety a 33:0 míče. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0111 | 4834 | W/O viditelný, ne played match. | PARTIAL | PARTIAL | R26TEAM §10/16/18/21 | NOT YET AUDITED |
| MA-26-0112 | 4836 | Budoucí pokuta za neúplnou sestavu, nezavádět ekonomiku nyní. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0113 | 4840 | Při 3:3 rozhodne set difference všech šesti. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0114 | 4841 | Druhý tie-break point difference. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0115 | 4842 | Při úplné shodě vítěz #1 singles. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26TEAM | NOT YET AUDITED |
| MA-26-0116 | 4844 | W23–24, 32/48 field starší nezávazný návrh; biennial zachován samostatně. | SUPERSEDED | SUPERSEDED | M | NOT YET AUDITED |
| MA-26-0117 | 4846 | Počet zemí, kvalifikace, formát, týdny, roster cap, důkazy a workflow otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0118 | 4846 | Pořadí šest dvouher otevřené, povinně #6→#1 odmítnuto. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0119 | 4850 | Official individuální continental championship pro každý kontinent. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26FUT | NOT YET AUDITED |
| MA-26-0120 | 4852 | Official týmové continental championship pro každý kontinent. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26FUT | NOT YET AUDITED |
| MA-26-0121 | 4854 | Bez univerzální periodicity; Run Series/Edition konfigurovatelná historie. | PARTIAL | PARTIAL | §13,T | NOT YET AUDITED |
| MA-26-0122 | 4856 | Periodicitou rozhoduje tvorba obsahu, ne nové engine pravidlo. | PARTIAL | PARTIAL | R26FUT §13 | NOT YET AUDITED |
| MA-26-0123 | 4858 | Formát, kvalifikace, field, roster, body, week, tie-break otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0124 | 4862 | Národní MS jako postupně rozšiřovaný obsah Official Runu. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26FUT | NOT YET AUDITED |
| MA-26-0125 | 4864 | Prozatím největší země, později menší. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26FUT | NOT YET AUDITED |
| MA-26-0126 | 4866 | Seznam zemí, termíny, eligibility, formát, kapacita, body, prize a kalendář otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0127 | 4870 | Klubový/ligový squash až později. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26FUT | NOT YET AUDITED |
| MA-26-0128 | 4872 | Starší návrh týmová remíza neimplikuje remízu dvouhry. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0129 | 4876 | Olympijské hry součást budoucí veřejné simulace Official Runu. | NOT IMPLEMENTED | NOT IMPLEMENTED | R26FUT | NOT YET AUDITED |
| MA-26-0130 | 4876 | Stejný Match Engine a Scores, statistik a Match Replay. | PARTIAL | PARTIAL | R26FUT §16/21 | NOT YET AUDITED |
| MA-26-0131 | 4878 | Olympijská periodicita, eligibility, kvalifikace, data, formát, field, body, značka otevřené. | UNDECIDED | UNDECIDED | M | NOT YET AUDITED |
| MA-26-0132 | 4878 | Olympiáda není nucena ve všech Run. | PARTIAL | PARTIAL | R26FUT | NOT YET AUDITED |

## Residual R26WC/FIN/TEAM/FUT · 23.12. 18:53 CET

**R26WC — individual MS and Race.** B [stock catalogue](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/tour/tournamentCategoryCatalog.ts#L48-L60) has category WORLD_CHAMPIONSHIP assigned World Tour, but exact B FAX reference helper is world-package source only, not the C actual reference v0.3 calendar. [B/C Race configuration](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/finals/race_configuration.py#L20-L60) explicit eligible_categories, allows including WC or excluding lower categories, but no verified default B World Tour team/individual membership guard. P B 0014/15 matches C existing P; C reviewed FAX reference exact list. No B WC-specific MD128 default source found (N B 0078, C remains P for concrete reviewed reference); generic engine capacity ability not actual default. B generic entry resolver uses actual rank, no national quota rule, but no actual B configured MS field (P 0080, C P concrete no national cap). D06 category list and count are concrete test settings, no new sport policy or global WC requirement.

**R26FIN — mandatory and manual.** [Race replacement domain](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/finals/race_replacement.py#L168-L177) demands nonblank withdrawal reason, confirms selected field, explicit candidate decision; no mandatory participation state/policy enforcement across actual ordinary native workflow, P 0045. Same domain and [service](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_race_replacement.py#L188-L339) does not impose automatic sanctions or fixed excuses list when declining/withdrawing, I 0047 within that authority (no synthetic sanction, not proof completeness of other general discipline). Replacement recomputes contiguous Race-ordered seeds [actual domain](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/finals/race_replacement.py#L342-L369); pre-draw field staging vs post-draw repair uses process ordinal and explicit repair seed, [service](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_race_replacement.py#L288-L337). P 0059 actual reviewed replacement repair not arbitrary manual seed/draw override (§15 R15EDIT). Existing missing eligibility/availability filter remains critical for next reserve offer; no rerun. Recommend use individual canonical draw/group/closure authorities instead of maintaining the obsolete separate legacy 2×4 standings contract for new Runs; preserve original history and explicit approved format per Edition.

**R26TEAM — future scope, no separate team hierarchy today.** Static B/C exact tree list and production search roster_capacity/roster_lock_week/team_championship/team duel/World Select/olympic/continental/national championship found no product team roster, team fixture/result/score authority or team approval API. False matches world-selection (package/roster initial world) are not World Select exhibition. [Current generic format](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/format_authority.py#L142-L220) individual KO/group/hybrid and [WalkoverResult](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/walkover_authority.py) individual nonplayed; not six-position national duel. N 0082–115 where no corresponding team authority (same underlying future gap, not 30 independent incidents); P 0085 common individual format default, 0090/91 general partial representation source (§10), 0096 actual standalone immutable ranking snapshots/Admin visibility not team lock, 0109/111 generic W/O nonplayed separation but no team position. Team-specific 3:0/33:0 exists as Master rule only, not played individual scores. No simulated team fine (0112 N as explicitly deferred future feature, current absence correct), no need expand economic model. Section heading M4796 excludes Team WC from first PA despite wording of representation rule M4808; do not throw away representation requirements for existing individual sport (§10). Suggest future layer composing six actual individual matches and a separately typed technical W/O team-score contribution, frozen roster lock + rank reference and replacement ledger, dual result aggregation cannot add fabricated H2H/duration. No implementation here.

**R26FUT:** no explicit Official continental or national championship catalogue, team continental authority, league/club or Olympic mode in B/C actual product configuration. Individual calendar has generic Edition capacity and scheduling; absent dedicated content not grounds to invent fixed annual periods (0122 P for general configurable series, no dedicated team model). N 0119/120/124/125/127/129 (future content or provisional direction, not first PA). P 0130 shared match engine, Scores and replay components exist, no actual Olympics integration; P 0132 no forced Olympic event in general Run but Olympics content still unavailable. Scope M4878 owner content decision later. No request for new sport decisions today. Keep team/national/continental/Olympic and juniors future requirements outside PA gate, separate from actual WC/Finals.

**Lokátory:** M4760 intro of decided vs deferred → whole chapter scope/MA-26-0001/2; M4838 tie-break intro → 0113–115. Two aliases, no new IDs. 118/118 recorded effective B/C assessed, U0/0 (PR column intentionally independently unaudited); 132 IDs, incomplete semantic denominator remains. No new runtime tests. Next previously atomized §3/7/8 and residual §24/25.
