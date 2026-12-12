# Player Package a bezpečný hromadný import — schválený kontrakt V0.1

**Stav: APPROVED V0.1 — Radim schválil doporučenou variantu D1–D5 a pokračování implementace.**
Schválení v navazujícím chatu dne 11. 12. 2026: po vysvětlení doporučené V0.1
Radim výslovně požádal „takže můžeš pokračovat v programování?“. Implementace
pokračuje na stejné větvi. Schválení smluvního obsahu není důkaz dokončení runtime ani testů.
Historický audit níže stále popisuje pin b23afeb8; nové důkazy se zapisují samostatně.

- Datum auditu: 11. 12. 2026, Europe/Prague.
- Repozitář: `Jasmetk0/squash-tour-beta`.
- Výchozí integrační větev: `buuk`.
- Ověřený commit: `b23afeb8f98c57fa02907094b2f16fa046cfddc5`.
- Poslední merge na tomto pinu: #2049, Working JSON / Save.
- Kanonický Master: v90, blob `a339fda9e2c66952f3bd60b0e49b83bc1773e394`.
- Návrhová/pracovní větev: `feat/player-package-import-20261211`.
- Poslední schválený Player kontrakt: V0.1, doporučená varianta D1–D5; obecná pravidla Masteru platí.
- Produkční implementace: probíhá; CI a merge nejsou tímto dokumentem deklarovány.

## 1. Doporučení a rozhodnutí pro Radima

Doporučuji Player Package jako přenosný soubor **definic hráčů a jednoho výslovně
časově ukotveného počátečního stavu**. Při použití vznikne nezávislá Runová kopie.
Původní balíček není živý hráč a následný vývoj v Runu se do zdroje nevrací.

Není potřeba znovu schvalovat již rozhodnuté principy: šestý typ Player, CSV/XLSX
staging, nedestruktivní import, zdrojové identity, nezávislé kopie, měkké závislosti,
preview/confirm, explicitní Save a ochranu historie.

Schválená rozhodnutí (bez znovuotevření v průběhu implementace):

| ID | Doporučené rozhodnutí | Praktický dopad |
| --- | --- | --- |
| D1 | V1 přenáší profil, přesné narození, země, 57 atributů, potenciál, vývojový typ, šest existujících behaviorálních traitů a jeden počáteční stav k `as_of`. | Přenášíme konkrétního hráče, ne recept závislý na pořadí CSV; nevzniká falešná minulost. |
| D2 | Přenést i zadané `current_form`, `long_term_form_norm`, `match_sharpness` a `long_term_fatigue`. Počáteční status může být `prospect` nebo doložený `tour_player`. První řez podporuje pouze výslovnou inicializaci zdraví `fresh_without_imported_history`. | Nevynulujeme potichu přenesenou formu či únavu. Profesionální status je počáteční předpoklad, ne vymyšlená historická událost. Dřívější zranění ani aktivní zdravotní omezení tato první verze nepřenáší. |
| D3 | Imported Player je ve výchozím stavu `Locked Player`. | Generování/regenerace ho nepřepíše. Nejde o uzamčení atributů; normální vývoj pokračuje. |
| D4 | První hratelný PR pokryje přípravu před prvním týdnem na podporovaných W52 a W61 kořenech Runu. | Dodáme celý průchod včetně skutečných hráčů, zápasu, Save a restartu. Přidávání nového hráče do běžícího Runu a podpora nyní blokovaných native forků zůstanou výslovným dalším řezem tohoto úkolu; obecný rozsah Masteru se tím neruší. |
| D5 | Při rozdílném časovém základu přijmout jen výslovně upravené cílové narození a `as_of`, bez automatického vývoje či přepočtu atributů. | Preview ukáže zdrojový i cílový věk. Jde o vědomé nové zasazení profilu, ne tvrzení, že W61 a W52 jsou totožná data. |

Schválení bylo zaznamenáno výše; další technické kroky nevyžadují nový souhlas.

### Hranice první verze

D1/D2 nejsou schválením nových AI mechanik, změny kalibrace nebo pevných
potenciálových stropů. Přebírají podporované současné hodnoty a oddělují je od historie.
Uživatel může neúplný profil ponechat jako Draft. Chybějící údaje nesmějí být
potichu vygenerovány, nahrazeny nulou ani vydávány za známé.

Předstartovní první řez není tvrzením, že veškeré zadání nebo první pre-alpha jsou hotové.
Vlastnictví tohoto dlouhodobého úkolu zahrnuje i další schválené řezy a jejich důkazy.

## 2. Co audit skutečně ověřil

### 2.1 Autority a rozsah

Byly přečteny AGENTS.md, CURRENT_STATE.md, ROADMAP.md, testovací politika, kanonický
Master §§4.2, 4.7–4.11, 9.3, 31.6, 31.41 a pro nezbytné souvislosti také §§3.2,
6.11, 9.1–9.2, 10.1–10.3, 11.1–11.3 a 31.37. Úplný Master je nadřazený starším
poznámkám, které ještě mluví o pěti typech Packages.

Master v90 výslovně schvaluje Player Package, ale ponechává přesný obsah k návrhu.
§9.3 už požaduje CSV/XLSX staging. §10.1 a §11.1 vyžadují plný hráčský model a
57 atributů 0–200; sedm starších agregátů ho nenahrazuje.

Zdroj: [Master v90](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/SQUASH_ENGINE_MASTER_VISION.md),
[AGENTS](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/AGENTS.md),
[testovací politika](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/docs/PRE_ALPHA_TEST_POLICY.md).

### 2.2 Přehled skutečné implementace

| Oblast | Co již existuje | Co z toho nelze vyvozovat |
| --- | --- | --- |
| PackageType | World, Category, Series, Calendar, Setup. | Player ještě není implementovaný typ. |
| Obecný Package dokument | Stabilní package/source identita, verze, fingerprint, plné Setup child dokumenty. | Opaque payload není validovaný hráč. |
| Preview/Confirm | Read-only preview; nové ověření pod SQLite writer lockem; kontrola HEAD/draft/obsahu; výběr entit; receipt a idempotentní retry. | Confirm zatím nevytváří hráčský runtime. |
| Run Package state | Nezávislé kopie, číselná Run-local ID, provenance, source baseline, unresolved reference, Saved komponenta. | Žádná automatická inicializace InitialWorld či Match Enginu. |
| ManualPlayerOverridesService | CSV export/import, řádkové chyby a dry-run. | Není to import konkrétních hráčů do Runu ani XLSX staging. |
| Současná ruční tvorba | Globální initial pool, sedm atributů, FAX W61/O37; automatický lock. | Není univerzální W52/W61 Run-local tvorba podle Masteru. |
| Kalendářní hráči | Explicitní W/O, datum narození, výpočet věku, review/adopt/Save. | Vstup stále předpokládá generovanou populaci a sedm atributů. |
| Aktivní sportovní model | Přesných 57 atributů, Potential OVR, timing, form/norm/sharpness/fatigue. | Dnešní bootstrap těchto 57 hodnot neumí beze změny převzít jako authored vector. |
| Global Admin | Kategorie Players v Packages UI. | Jde o placeholder; Player registry/editor/import není hotový. |

Zdroj: [run_packages.py](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/run_packages.py),
[RunPackageService](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/application/run_package_service.py),
[specifikace dnešního Package backbone](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/docs/RUN_PACKAGE_SNAPSHOT_V1.md).

### 2.3 Kritický rozdíl současného CSV

`ManualPlayerOverridesService.import_overrides_csv`:

- čte/zapisuje globální `config/player_generation/manual_player_overrides.json`;
- požaduje všech 27 názvů sloupců, byť mnoho hodnot je volitelných;
- při jediné chybě neuloží žádný řádek;
- při úspěchu **nahradí celý registr** importovaným seznamem;
- souhrn new/updated/unchanged přitom neukazuje odstraněné položky;
- dry-run nevytváří autoritativně navázanou revizi preview;
- API má `dry_run=False` jako výchozí hodnotu;
- UI nabízí oddělené Validate a Apply, nikoli povinný opravovatelný potvrzený staging.

Přenášená pole jsou:

| Skupina | Přesná dnešní pole |
| --- | --- |
| Identita receptu | override_id, player_slug, player_id |
| Generování | season, country_code, age, profile_tier, quality_band_override, is_exceptional, enabled |
| Popis | player_name, notes |
| Sedm atributů | attribute_technique, attribute_movement, attribute_physical, attribute_mental, attribute_consistency, attribute_clutch, attribute_recovery |
| Traity | trait_potential_ceiling, trait_growth_curve, trait_professionalism, trait_ambition, trait_travel_tolerance, trait_schedule_aggression, trait_injury_proneness, trait_resilience |

Generation seed zde závisí i na pořadí override. CSV je recept pro budoucí generování,
nikoli úplný stabilní hráčský snapshot. Nové řešení tento endpoint nepoužije jako
autoritu a nebude v rámci tohoto úkolu měnit jeho dosavadní význam.

Zdroj: [služba](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/application/manual_player_overrides_service.py),
[tabulkové sloupce](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/infrastructure/world_config.py),
[router](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/api/routers/world_manual_player_overrides.py),
[generation integrace](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/application/api_services.py),
[současná UI stránka](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/web/src/pages/ManualPlayerOverridesPage.tsx).

### 2.4 Skrytá integrační mezera 7 → 57

`InitialPlayerPoolService.create_custom_player` nepřebírá run_id/branch_id a
používá implicitní FAX převod narození. Kalendářní InitialWorld v2 má vlastní
časový základ, ale `source_kind` zatím přijímá generovaný pool.

`derive_bootstrap_record` odvozuje 57 atributů ze sedmi agregátů, přidává
deterministický jitter a přepočítává potential z legacy škály. Jeho výstup znovu
kontrolují i `calendar_canonical_match.py` a `calendar_sporting_checkpoint.py`.
Proto je nutný nový **verzovaný zdroj počátečního hráčského stavu** a jeho skuteční
spotřebitelé. Na nové cestě nesmí nastat ztrátový převod 57 → 7 → 57.

Existují dvě vstupní Setup cesty: přesné legacy FAX nastavení W61/O37/start2000/50
a ostatní vlastní kalendáře. W61 důkaz proto musí obsahovat i přesnou referenční
geometrii, nejen jednodušší W61 custom Run, který projde jiným adaptérem.

Zdroj: [ruční tvorba](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/application/initial_player_pool_service.py),
[model kalendářního poolu](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/players/calendar_initial_pool.py),
[canonical sporting model](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/players/sporting.py),
[7→57 bootstrap](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/players/sporting_bootstrap.py),
[adoption service](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/application/calendar_initial_world_adoption_service.py).

## 3. Přesná hranice přenosného obsahu

### 3.1 Obálka — využití existujícího formátu

| Pole | Návrh |
| --- | --- |
| schema_version | 1; stejné technické schéma obálky. |
| package_type | Nová hodnota Player. |
| package_id | Stabilní identita balíčku, existující ID syntaxe. |
| source_version | Kladná celočíselná verze obsahu. |
| parent_source_fingerprint | Fingerprint předchozí verze; null pro první verzi. |
| provenance | Přenášená původní provenance dokumentu; import ji sám nepřepisuje. |
| explicit_scope | Pro tento leaf typ ["players"]. |
| entities | Vybrané definice hráčů. |
| children | Prázdné; Player není kompoziční typ. |

Entity používá `source_entity_id`, `entity_kind="player.definition.v1"`,
`entity_schema_version=1`, `scope="players"`, typovaný payload a deklarované
`references`. Dosavadní `valid` není důvěryhodné klientské potvrzení správnosti:
server provede semantic validation i při `valid=true`.

Existující source fingerprint je vypočtený z kanonického dokumentu včetně defaultů;
nevkládáme do něj další pole obsahující hash sebe sama. Package verze, technická
verze obálky, verze hráčského payloadu a verze runtime adaptéru jsou oddělené.

### 3.2 Pole payloadu navržená pro V1

V tabulce „povinné“ znamená povinné pro skutečné vytvoření hratelného hráče.
Chybějící známé pole lze zachovat v neúplné Draft definici; chybný typ, neznámý
runtime klíč či rozporná identita zůstávají chybou k opravě.

| Pole | Přesný význam / validace | Přenos |
| --- | --- | --- |
| time_basis.schema_version | player_time_basis.v1 | Ano |
| time_basis.weeks_per_year | Kladné celé W; ne bool. | Ano |
| time_basis.season_start_year_week | Celé O v 1..W. | Ano |
| given_name, family_name | Oddělené neprázdné části jména; jméno není klíč. | Ano |
| nickname | Text nebo null. | Volitelné |
| birth_year | Podepsaný integer; nevynucovat legacy interval 1900–2100. | Ano |
| birth_year_week | Celé Year Week v 1..zdrojové W. | Ano |
| origin_country_ref | Stabilní source reference původu; oddělená od reprezentace. | Ano |
| sporting_representation.kind | Country / World / FAX Neutral. | Ano |
| sporting_representation.country_ref | Povinná právě pro Country; u World/Neutral null. | Podmíněné |
| sporting_representation.reason_code | U World/Neutral doložený podporovaný důvod; Country může null. | Podmíněné |
| handedness | right / left / ambidextrous. | Ano |
| height_cm, weight_kg | Kladné konečné hodnoty v uvedených jednotkách; platné k baseline.as_of. | Ano |
| play_style, archetype | Existující popisné/runtime vstupy; žádná nová AI pravidla. Neznámé hodnoty neprohlašovat za podporovanou simulaci. | Ano |
| baseline.as_of.year, year_week | Jediný okamžik platnosti celého přenášeného počátečního stavu. | Ano |
| baseline.attributes | Přesných 57 canonical názvů a integer hodnot 0–200, pro runtime canonical pořadí. | Ano |
| baseline.potential_label | Jedna z 24 tříd L/S/A/B/C/D/E/F, vždy + / bez znaménka / −. | Ano |
| baseline.potential_ovr | Integer 0–200, samostatná hodnota; měkký potenciál. | Ano |
| baseline.development_timing | Early Bloomer / Standard / Late Bloomer. | Ano |
| baseline.current_form | Integer 0–200. | Ano, D2 |
| baseline.long_term_form_norm | Integer 0–200. | Ano, D2 |
| baseline.match_sharpness | Integer 0–100. | Ano, D2 |
| baseline.long_term_fatigue | Integer 0–100. | Ano, D2 |
| baseline.lifecycle_status | prospect / tour_player jako počáteční předpoklad, nikoli dějinný event. | Ano, D2 |
| baseline.behaviour_traits.professionalism | Konečné číslo 0–1. | Ano |
| baseline.behaviour_traits.ambition | Konečné číslo 0–1. | Ano |
| baseline.behaviour_traits.travel_tolerance | Konečné číslo 0–1. | Ano |
| baseline.behaviour_traits.schedule_aggression | Konečné číslo 0–1. | Ano |
| baseline.behaviour_traits.injury_proneness | Konečné číslo 0–1. | Ano |
| baseline.behaviour_traits.resilience | Konečné číslo 0–1. | Ano |
| baseline.health_initialization | První řez: fresh_without_imported_history; výslovný startovní stav, ne smazání existujícího zdraví. | Ano, D2 |
| definition_provenance | Nevykonatelná metadata původu konkrétní definice; např. synthetic, origin, zdrojové doklady. | Ano |

Potenciálový label a Potential OVR se nesmějí tiše přepočítávat podle aktuální
defaultní tabulky. Mapa label → OVR v Masteru je prozatímní; podporovaný
případný převod musí uvést svou policy/verzi a ukázat výsledek před potvrzením.
Nelze zavést legacy omezení `current_ability <= potential + 4` jako nové
univerzální pravidlo 57-atributového hráče.

Časově verzované body/reprezentace v cílovém Runu začnou tímto jediným doloženým
baseline. Balíček V1 neobsahuje jejich předchozí časové řady. World a FAX Neutral
se nesmějí vytvořit jako falešné Country entity. Pokud některý cílový runtime
konkrétní reprezentaci bezpečně nepodporuje, definice zůstane Draft a blokuje
se pouze její materializace; Country cesta je povinná v prvním funkčním řezu.

### 3.3 Přesný katalog atributů

| Skupina | Pole |
| --- | --- |
| Technical | Forehand, Backhand, Volley, Drop Shot, Lob, Boast, Precision, Variability, Power, Control |
| Move | Footwork, Range, Positioning, Efficiency, Balance, Explosiveness, Hustle, Court Dominance, Blocking |
| Tactics | Anticipation, Shot Selection, Pace, Adaptability, Analysis, Offense, Defense, Listening, Vision |
| Mental | Focus, Composure, Consistency, Patience, Aggressiveness, Confidence, Self Control, Discipline, Motivation, Toughness |
| Physical | Speed, Stamina, Endurance, Strength, Flexibility, Reflexes, Coordination, Agility, Durability |
| Creativity | Improvisation, Risk Taking, Unpredictability, Flair, Winner, Deception, Trick shots, Racket skill, Spin, Touch |

Zdroj: [jediný canonical katalog](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/players/attribute_catalog.py).
Názvy a jejich velikost písmen odpovídají současnému katalogu. Nevytváříme novou
paralelní 57-položkovou taxonomii ani neukládáme OVR jako další ručně nezávislou pravdu.

### 3.4 Co vznikne až v Runu

| Hodnota | Pravidlo |
| --- | --- |
| run_local_id | Existující monotónní číselný alokátor Runu. |
| Runtime player_id | Jednou přidělený a uložený mapping; stabilní pro hráče a jeho branche. |
| Ranking tie-break token | Vytvoří cílová uložená policy z Run-local identity, nikoliv zdrojový token. |
| creation_origin | Imported; původní Manual/Generated/externí původ zůstává v provenance. |
| Locked Player | Default true podle D3; samostatný stav od attribute locks. |
| Věk | Vypočtený z cílového narození, okamžiku a W. |
| OVR a další derived hodnoty | Z přesných 57 hodnot a zaznamenané modelové verze. |
| potential_identity / runtime potential_provenance | Odvodí importní adaptér a uloží je s původním zdrojem; žádné nové losování talentu. |
| Effective week | Cílový baseline okamžik; v prvním řezu opening Week 1. |
| Potřebná kompatibilní legacy projekce | Verzovaný technický výstup, nikdy autorita pro zpětné přegenerování 57 hodnot. |
| Lifecycle, health a perception inicializace | Výslovně uložená současná policy/adaptér a případné seed vstupy; žádná nová AI mechanika. |
| Importní audit a receipt | Zdrojový hash/verze, selection, mapování, cílové identity, verze adaptéru a potvrzený cílový stav. |

Šest behaviorálních hodnot se přenáší přímo. Legacy `potential_ceiling` a
`growth_curve` se nezavádějí jako konkurenční produktová pole vedle Potential OVR
a development_timing. Pokud je současný compatibility consumer vyžaduje, jeho
projekce musí být verzovaná, uložená a oddělená od autoritativního hráčského jádra.

Doplnění chybějících dat je explicitní authoring krok: nabídnout konkrétní
existující verzovanou šablonu/policy, ukázat vyplněné hodnoty a ty zmrazit do nové
definice. Potvrzení importu samo chybějící schopnosti nevylosuje. Nutné runtime RNG
je odvozeno ze stabilní identity a uložené policy, nikdy z pořadí CSV či selection.

### 3.5 Co patří do historie Runu a nepřenáší se

- zápasy, rally logy, replay a turnajové výsledky;
- tituly, statistiky, rekordy, medaile, prize money a kariérní souhrny;
- rankingové snapshoty, pořadí, body, Race a Protected Ranking;
- přihlášky, WC, výsledné losy a skutečné Turn Pro/retirement události;
- historie reprezentace, výšky/hmotnosti, atributů, formy, únavy a zdraví;
- zranění, léčba a jejich historické důkazy; první řez neobsahuje ani jejich
  označený předstartovní import;
- Branch/Saved/checkpoint ID, command ID, cílové lokální zámky a cizí runtime RNG state;
- plánované vítězství, budoucí kariérní křivka nebo hráčská rozhodnutí.

Zdrojový Run/Branch/Saved ID se smí objevit pouze jako doklad původu při výslovném
vytvoření nového balíčku ze Saved profilu. Nesmí se stát cílovou identitou.

Import `tour_player` doloží počáteční profesní stav. Nevytvoří zápas, přihlášku,
WC ani falešnou historickou Turn Pro událost. Způsob uložení opening evidence musí
respektovat zvolenou historickou/v87 lifecycle policy a dnešní autoritu.

## 4. Identity, verze, provenance a kolize

### 4.1 Tři odlišné identity

1. **Balíček:** package_id; nová verze nemění identitu.
2. **Zdrojový hráč:** (source_package_id, source_entity_id); stejná dvojice znamená
   stejnou definici napříč verzemi.
3. **Hráč v Runu:** (run_id, run_local_id) a trvalý runtime player_id v uloženém mappingu.

Dva Runy mohou mít oba lokální číslo 1. Jde o dvě různé kopie díky Run scope.
Branch stejného Runu naopak zachová identitu společného hráče a vytvoří samostatný
další vývoj. Jméno, datum narození, country code ani pořadí tabulky nejsou deduplikační klíč.

### 4.2 Verze

- Save editovatelného zdroje vytvoří novou immutable verzi stejného package_id.
- Export/import beze změn zachová package_id, source_version i obsah.
- Duplikace vytvoří nové package_id, verzi 1 a provenance původu.
- Stejná verze s odlišným fingerprintem se odmítne jako divergence.
- Nová verze doloží ancestry vůči podporovanému známému předchůdci.
- Příchozí divergentní větev lze zachovat jen jako výslovný nový Package.
- Obnova starého zdroje vytváří novou nejnovější verzi; nevymaže mezilehlé verze.
- Předchozí verze jsou read-only dostupné; archive/restore zdroje nemění Runy.

Dnešní generic služba nemá doložený samostatný zákaz aplikace staré známé verze.
Player cesta proto musí navíc odlišit vědomou obnovu od nechtěného návratu zpět;
nelze existující ochranu proti downgrade předstírat.

### 4.3 Tabulka kolizí

| Situace | Výsledek návrhu |
| --- | --- |
| Nová source dvojice a validní závislosti | Přidání vybraného hráče. |
| Stejná source dvojice/verze/obsah a stejný potvrzený mapping | Already imported, no-op; žádná duplicita. |
| Živý hráč mezitím normálně zestárl či změnil atributy | Stejný import zůstává no-op; vývoj se neresetuje. |
| Runová definice byla ručně změněna | Diff vůči uloženému source baseline; žádné tiché přepsání. |
| Novější zdroj, hráč ještě není použit v runtime | Preview; vybrané safe update/keep přes existující authority. |
| Změna již materializovaného profilu | První řez nabízí keep nebo odmítnutí; use_source nesmí resetovat runtime. Budoucí aktualizace vyžaduje vlastní doloženou operaci. |
| Stejný source klíč, jiný kalendářní/country mapping nebo initializer | Explicitní konflikt; ne druhý hráč. |
| Stejné jméno, jiná source dvojice | Různí hráči; případné upozornění, žádný automatický merge. |
| Dva řádky se stejnou source dvojicí | Skupinový konflikt; první/poslední řádek nesmí automaticky vyhrát. |
| Stejný package_id + source_version, jiný obsah | Hard conflict; samostatný nový Package pouze výslovnou akcí. |
| Hráč/řádek nebyl zahrnut | Beze změny; nikoliv odstranění. |
| Chybějící země | Zachovaná Unresolved reference; definici lze uchovat, hratelná materializace potřebující zemi neprojde. |

No-op se posuzuje vůči zaznamenanému zdroji, baseline a mappingu, nikoli porovnáním
původního balíčku s právě vyvinutými živými atributy. Exact command retry navíc
vrací svůj původní receipt, nikoli dnešní živý stav.

## 5. Země a měkké závislosti

Použije se stávající SourceReference:

```json
{
  "source_package_id": "synthetic-world-demo",
  "source_entity_id": "TST",
  "expected_entity_kind": "world.country.v1",
  "minimum_schema_version": 1
}
```

Source ID země odpovídá skutečnému World adaptéru: `TST`, nikoli automaticky
`country.TST`. Payload role origin/representation odkazují na stejné deklarované
reference. Validator kontroluje soulad rolí s `references`; nesmí být možné
obejít dependency kontrolu skrytým druhým country odkazem.

- Přesná dvojice a kompatibilní kind/schema dovolí navržené propojení.
- Shodný kód nebo jméno v jiném World Package k automatickému propojení nestačí.
- Pozdější přesný World import může Unresolved vazbu po preview/confirm vyřešit.
- Nesouvisející validní hráči/komponenty mohou pokračovat.
- V1 nepřidává neomezené heuristické přemapování zemí ani kanonické slučování.
- Skutečná použitá verze a hash Run-owned World entity se zaznamenají do receipt.
  SourceReference nevytváří živý odkaz na poslední globální verzi země.

Zdroj: [World adaptér](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/application/world_package_run_adapter.py).

## 6. Narození a čas W52/W61

### 6.1 Co je autoritativní datum

Narození je `birth_year + birth_year_week` ve výslovně uvedeném zdrojovém
časovém základu. `birth_year_week` je Year Week, nikoli Season Week.
Případné civilní datum je samostatný zdrojový údaj v provenance. Earth W52
neznamená automatický gregoriánský nebo ISO-53 kalendář.

Ve stejném W se změna O promítne přes existující kalendářní helper do Season Week;
samotné Year Week narození se tím nemění. Změna cílového počátku však může změnit věk.

### 6.2 Pravidlo první materializace

Po potvrzeném mapování musí `target as_of` přesně odpovídat opening Week 1
cílového Runu. Uvedené schopnosti a stavy se použijí jako tento počáteční snapshot.
Mezidobí se nesimuluje a atributy se automaticky nepřizpůsobí věku.

Při rozdílném W nebo nekompatibilním časovém základu ukáže preview:

- zdrojový W/O, narození a as_of;
- cílový W/O, navržené narození a as_of;
- výsledný věk v obou interpretacích;
- výslovně změněná pole a důvod;
- možnosti opravit cílové datum, vynechat hráče nebo zrušit operaci.

Takové mapování se ukládá do Runové provenance, nemění zdrojový balíček.
I Week 17, který se vejde do W52 i W61, není důvod k tichému přijetí jiného základu.
Week 58 z W61 se nesmí automaticky změnit na Week 6, 52 ani poměrně zvolený týden.

Příklad: narození 1980/YW17 a stav 2000/YW37 ve W61 znamenají věk 20 let + 20 týdnů.
Převzetí stejného textového narození do W52 Runu začínajícího 2000/YW1 by znamenalo
19 let + 36 týdnů. Preview tento rozdíl musí ukázat; nejde o bezvýznamný formát data.

### 6.3 Hranice 15. narozenin

Počáteční pool používá hráče, kteří dosáhli 15 let **před** opening Week 1.
Hráč s 15. narozeninami přesně při otevření Week 1 patří do běžného intake.
Budoucí definice smí existovat v Global Adminu, ale první initial-pool materializace
z ní nevytvoří předčasně aktivního nebo veřejného hráče. Výběr validních ostatních
řádků pokračuje.

Zdroj: [Run calendar](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/calendar/run_calendar.py),
[věk a kalendářní převody](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/calendar/season_weeks.py),
[initial-pool boundary](https://github.com/Jasmetk0/squash-tour-beta/blob/b23afeb8f98c57fa02907094b2f16fa046cfddc5/src/beta_engine/domain/players/calendar_initial_pool.py).

## 7. CSV/XLSX staging, opravy a partial import

### 7.1 Dvě jasně oddělené operace

**Global Admin: vytvořit/změnit zdrojový Player Package.**
Načtení souboru, mapování sloupců a opravy pracují ve stagingu. Teprve explicitní
potvrzení publikuje novou verzi zdroje. Existující Runy se tím nemění.

**Run Admin: použít konkrétní verzi zdroje.**
Package preview a confirm pracují nad vybraným Runem a Branchí, vytvářejí Working
kopii a při zvolené podporované materializaci skutečné hráče. Uložení do Saved
zůstává samostatný explicitní Save.

Globální publikování souborového zdroje a SQLite zápis do Runu se nesmějí vydávat
za jednu transakci. Je to dvojice viditelných operací, i kdyby je UI vedlo za sebou.

### 7.2 Jeden normalizovaný model pro oba formáty

CSV i XLSX se mapují do stejného typovaného staging dokumentu. Každý záznam má:

- trvalé staging row ID a zdrojové umístění (soubor/list/logický záznam, případně
  fyzický rozsah řádků, sloupec/buňka);
- původní hodnotu, normalizovanou hodnotu a opravy;
- stabilní error code, field path, parametry a lokalizovanou CS/EN zprávu;
- source identity, potřebné reference a stav ready/draft/invalid/conflict;
- informaci, zda je řádek vybraný pro konkrétní potvrzení.

Úprava hodnoty, mapování, selection, cílového kalendáře nebo zdroje vytvoří novou
revizi a zneplatní původní souhlas. Stará opožděná odpověď nesmí obnovit platnost
starého preview.

### 7.3 Práce s validními řádky

Jeden hráč s jeho profilem a počátečními stavy je nejmenší logický bundle.
Řádky se společnou nejednoznačnou identitou či závislostí tvoří jednu konfliktní
skupinu. Neplatný selected bundle se nesmí vynutit.

Preview ukáže například „5 připravených, 2 chybné, 1 unresolved“ a nabídne
výslovné potvrzení zvolených 5 nezávislých hráčů. Zbylé řádky zůstanou opravitelné.
Syntakticky nečitelné souborové struktury nebo rozporný společný manifest mohou
blokovat celý postižený dokument; to je odlišné od chyby jedné hodnoty.

Vybraná validní množina se znovu společně ověří v autoritativní transakci.
Pokud selže jeden vybraný hráč při zápisu, rollback vrátí celou tuto potvrzenou
množinu. Nejde o neřízenou smyčku „zkus vložit všechny a něco snad zůstane“.

### 7.4 Identity v běžné uživatelské tabulce

Tabulka bez source ID neumožňuje bezpečně poznat tutéž osobu při pozdější změně.
První staging proto výslovně zvolí nový Package namespace, jednou přidělí stabilní
source_entity_id a nabídne export obohacené tabulky. Aktualizace používá tato ID.
Název souboru, pořadí řádku, shodné jméno ani stejné narozeniny neslouží jako skryté ID.

Přesné zopakování již potvrzeného požadavku používá receipt; nový import souboru
bez identit nesmí být potichu vydáván za bezpečný update existujícího hráče.

### 7.5 Parsování a limity

Pouze data: nevykonávat XLSX vzorce, makra ani externí odkazy; chybové buňky a
nepodporované formule lokalizovat. Textová ID zachovat jako text. Datum nevytvářet
ze sériového Excel čísla bez zvolené date mapping policy. Zachovat nulu odlišnou
od null a prázdného/chybějícího údaje. Odhalit duplicitní hlavičky a extra buňky.

Rozumné limity velikosti, počtu řádků a rozbaleného XLSX obsahu jsou technická
ochrana parseru, nikoli nová herní pravidla. Přesné hodnoty se zvolí a otestují
při implementaci. Export textu vypadajícího jako tabulkový vzorec vyžaduje
reverzibilní ochranu; nestačí spoléhat na CSV uvozovky.

## 8. Export a deterministický round-trip

### 8.1 Přenos stejného zdroje

Kanonický JSON export/import zachová úplný dokument, identitu, verzi, ancestry,
provenance, pořadí entit/referencí a vypočtený canonical fingerprint.
Čas posledního otevření/importu patří do lokálního auditu, nikoliv do přepisovaného
zdrojového dokumentu.

CSV/XLSX export V1 musí zachovat všechna podporovaná pole včetně 57 hodnot,
source ID a manifestu. Nesmí být jen exportem zobrazovaných jmen.

Doporučená technická tabulková reprezentace:

- XLSX: Manifest pro jednu autoritu package metadata, Players pro každý hráčský
  payload v explicitních sloupcích; strukturovaná neveřejná provenance jako
  deklarované JSON buňky, nikoliv druhá skrytá kopie celého hráče.
- CSV: stejná normalizovaná pole a explicitní manifest sloupce; opakovaná metadata
  musí být na všech řádcích shodná. Rozpor se odmítne.
- `entity_order` zachová kanonické pořadí exportovaného dokumentu, i když uživatel
  seřadí tabulku. U nového authored dokumentu se pořadí normalizuje podle stabilních ID.
- Optional fields mají jednu zdokumentovanou reprezentaci absent/null/empty.
- Každá hodnota má jednu autoritu; nesmí vzniknout rozpor mezi editovanou buňkou
  a skrytým „originálním JSONem“, který by import náhodně upřednostnil.

Při bezezměnovém round-trip musí být totožný normalizovaný dokument a fingerprint.
XLSX ZIP timestamps či fyzické pořadí XML součástí nejsou součástí tohoto slibu.
Editace hodnoty vytvoří novou navrhovanou source verzi; nesmí přepsat starou verzi
pod stejným číslem.

### 8.2 Nový Package ze Saved hráče

To je jiná operace než reexport původního zdroje:

- uživatel vybere přesný Saved bod a hráče;
- exportuje pouze výslovně vybraný Player rozsah, nikoliv World či historii navíc;
- vznikne nové package_id a nové source_entity_id;
- aktuální podporované hodnoty se stanou novým baseline s novým as_of;
- původní Run/Branch/Saved/player identity zůstanou pouze v provenance;
- chybějící nepodporovaná pole či zdravotní stav nelze nahradit vymyšlenými hodnotami:
  musí být viditelný Draft, nebo odmítnuta neproveditelná úplná materializace.

První funkční PR vyžaduje source JSON/CSV/XLSX round-trip. Export nového profilu
z již vyvinutého Saved Runu je další samostatný testovatelný řez, ne skrytý slib
byte-identické obnovy cizí kariéry. Přenos kompletní historie patří importu Run
archivů #2055 a toto zadání do něj nezasahuje.

## 9. Setup a transakční autorita

Player bude běžným leaf typem uvnitř Setupu. Setup nadále obsahuje přesné
payloady konkrétních verzí, ne odkazy na „latest“. Nezavádíme vnořené Setupy.

Příklady:

| Vybraný obsah | Očekávané chování |
| --- | --- |
| Player s již přítomnými kompatibilními zeměmi | Preview, Working kopie, nabídka podporované materializace. |
| World + Player | Viditelné přesné country vazby; oba vybrané obsahy se ověří společně. |
| Jen Player bez World | Uložitelná Draft/Unresolved definice; žádné vymyšlené země. |
| Setup bez Player | Bez vlivu na existující hráče. |
| Partial výběr hráčů | Neuvedení zůstávají beze změny. |
| Aktualizovaný globální Player zdroj | Existující Setup a Run se samy nezmění. |

Navržené řešení využije RunPackageService a nový Player semantic adapter:
předběžná validace → read-only preview → potvrzení přesné selection →
v jedné SQLite transakci Package snapshot, mapping, případný runtime baseline,
locky, provenance, audit a receipt → Working dirty.

Pokud uživatel vybírá pouze uložení neúplných definic, runtime hráči nevzniknou.
UI tento rozdíl ukáže. Pokud vybírá vytvoření hráčů, vznik skutečných hráčů nesmí
být dodatečný neatomický zápis po úspěšném generic Confirmu.

Současná source-specific InitialWorld autorita požaduje již Saved World a čistý
Working. Nový kombinovaný World+Player Setup nesmí tyto staré kontroly prostě
vypnout. Potřebuje výslovný nový versioned adapter, který ověří přesně tu
Run-owned World kopii, již v téže potvrzené transakci používá. Alternativní první
UI cesta může použít již Saved World; obě cesty musejí svůj scope pravdivě popsat.

Všechny vstupy použijí stejný Player validator: CSV, XLSX, JSON, generic Package
preview/confirm i Setup children. Klientské `valid=true`, ručně upravený JSON
ani vynechání staging UI nesmějí vytvořit nevalidního hráče.

## 10. Working, Saved a bezpečnost historie

Po potvrzení importu UI ukáže:

- zdrojový Package a konkrétní verzi;
- cílový Run a Branch;
- počet nových definic, připravených hráčů, Draftů a konfliktů;
- **Změny jsou ve Working; ještě nejsou v Saved**;
- samostatnou akci Save.

Save zachytí zvolený Runový stav a nové komponenty do nové immutable Saved revize.
Starší Saved data ani zdrojový dokument se nepřepisují. Pouhá návštěva detailu,
preview, restart nebo změna globálního zdroje neznamená další Save.

Doklad po restartu musí porovnat source fingerprint, hráčská ID, 57 hodnot,
provenance/mapping, locky a skutečný Saved obsah. Nestačí znovu ukázat soubor v UI.

Dnešní RunPackageService odmítá změny na `native_fork_saved_root.v2`.
Tuto ochranu první řez zachová; neposkytuje tedy nepravdivý univerzální import
do všech existujících native forků. Pozdější povolení vyžaduje samostatný
odsouhlasený bridge a skutečné testy.

## 11. Syntetický příklad

Úplný soubor je
[examples/synthetic-player-package-v1.proposed.json](examples/synthetic-player-package-v1.proposed.json).

Obsahuje jeden Player Package se dvěma smyšlenými hráči:

| Pole | demo-player-001 | demo-player-002 |
| --- | --- | --- |
| Jméno | Alex Ukázkový | Alex Ukázkový |
| Narození | 1980/YW17 | 1982/YW42 |
| Zdrojový čas | W61/O37 | W61/O37 |
| Baseline | 2000/YW37 | 2000/YW37 |
| Věk v tomto bodě | 20 let + 20 týdnů | 17 let + 56 týdnů |
| Stav | prospect | prospect |
| Atributy | 57 přesně vyplněných hodnot 100–104 | 57 přesně vyplněných hodnot 110–114 |
| Potenciál | C−, OVR 180 | D+, OVR 179 |
| Země | synthetic-world-demo / TST | synthetic-world-demo / TST |

Shodné jméno je záměrné: musí vzniknout dva odlišní hráči. Hodnoty slouží pouze
syntetickému příkladu a nepotvrzují FAX canon ani novou kalibraci.

Balíček zemí není do souboru skrytě přibalen. Reference na TST tak bude Unresolved,
dokud Run nezíská přesně příslušnou syntetickou World entitu. Soubor je kompletní
návrhový Player leaf; nejde o již hratelný samostatný Setup ani validaci současným
produkčním Player parserem, který na pinu neexistuje.

## 12. Implementační plán a zaměřené důkazy

### 12.1 První soudržný funkční PR po schválení

1. Nový Player dokument, validátor a source registry s verzemi.
2. CSV/XLSX staging, řádkové opravy, selection, explicitní source publikování.
3. Player část Global Admin, export a opakovaný import.
4. Player hook v existující Package authority; stejné kontroly přes JSON i Setup.
5. Versioned authored-player bootstrap pro podporované předstartovní W52 a W61.
6. Working/Saved UI, reálné uložení, restart, source independence.
7. Dva syntetičtí hráči skutečně použitelní v samostatném zápase, se zachováním
   zadaných 57 atributů v autoritativním vstupu.

Čisté přidání enum hodnoty, parseru nebo tabulky není dokončený funkční řez.
V průběhu implementace zůstane jeden společný Draft PR. Radim merguje teprve
dokončený a relevantně ověřený řez.

### 12.2 Testovací matice

| Vrstva | Nutný konkrétní důkaz |
| --- | --- |
| Parsery | CSV/XLSX ekvivalence; Unicode/BOM/uvozovky/multiline; chybné a duplicitní hlavičky; null vs 0; čísla/ID; vzorce; lokalizované field/row chyby. |
| Payload | Přesná sada 57 atributů, bool není integer; potential/timing; profile/time/reference validace; unknown pole; nekompletní Draft není playable. |
| Čas | W52/W61 a malý W80 kontrakt; stejný W s jiným O; narození v posledním weeku; jiný as_of/věk; žádné modulo/clamp; patnáctiny před/na opening Week 1. |
| Bypass | Stejný nevalidní payload nelze prosadit JSONem, Setup childem ani client valid=true. |
| Round-trip | Úplný dokument/provenance/source identita po JSON/CSV/XLSX; exportní pořadí; byte-independent XLSX; změna buňky znamená novou verzi. |
| Kolize | Shodné jméno odlišných ID; shodné ID s jiným obsahem; source divergence; odlišný mapping; nepřítomné entity se nemažou. |
| API/SQLite | Skutečný produkční server/DB; preview nemutuje; stale HEAD/draft/source/selection se odmítne; validní nezávislé řádky; rollback celé selection. |
| Runtime | Přesných 57 authored hodnot přežije bootstrap i match input; žádné zpětné 7→57 přegenerování; lock a skutečná identita. |
| Dva Runy | Stejný zdroj → oddělené kopie; změna A nemění B ani zdroj. |
| Historie | Původní Saved bytes/hash nezměněny; Working odlišen; explicitní Save; fyzické znovuotevření aplikace/SQLite; stejný profil/provenance. |
| Retry | Výpadek odpovědi po commitnutí → exact retry vrátí původní receipt; ne druhého hráče. |
| Opakovaný import po vývoji | No-op nevrátí hráče na původní atributy ani věk a nenulují se kariérní události. |
| Browser | Reálný Chromium + produkční API/SQLite: CSV i XLSX, oprava chyby, partial selection, potvrzení, Working, Save, restart a Saved profil. |
| Regrese | Relevantní stávající Package/Save/calendar/lifecycle/standalone cesty a capability guard; finální-head CI podle path filters a testovací politiky. |

Při auditu byly testy pouze čteny. Žádné parserové, API, SQLite, browserové ani CI
testy nové funkce se zatím nespustily a nic z výše uvedeného není tvrzením o passu.
V tomto tahu nebylo připojeno výpočetní prostředí; audit proběhl čtením přes GitHub.
Dokumenty a syntetický JSON se kontrolují strukturálně a zpětným čtením, nikoli
neexistujícím produkčním validátorem.

Před handoffem k merge musí relevantní joby skutečně projít na finálním SHA.
Draft skip není pass. Dlouhé nesouvisející testy se během iterací nespouštějí
jen pro úplnost; celá release akceptace z Masteru je oddělená.

## 13. Vlastnictví a koordinace

### Player-owned prostor

Nové dokumenty a příklady v `docs/player-package/`; nové Player-specific doménové
validátory, staging/source/run adaptery, DTO/API moduly, Global Admin stránky,
CSV/XLSX exporty a zaměřené testy. Jména nových kódových souborů se stanoví při
prvním implementačním řezu, nepředstavují již vytvořené soubory.

### Sdílené dotyky předem koordinovat

| Soubor/oblast | Player změna | Zjištěný souběh |
| --- | --- | --- |
| domain/run_packages.py | Pouze nový leaf typ a nezbytná kompatibilita. | Obecná Package autorita. |
| application/run_package_service.py | Player semantic validation/materialization v existující transakci. | Společné Package chování, zachovat dosavadní typy. |
| api/routers/admin_run_packages.py | Player handling a příslušné validace. | ATP #2073 upravuje tentýž router. |
| web/src/api/client.ts | Co nejmenší export/import; Player API v samostatném modulu. | ATP #2066, Work #2063. |
| App.tsx, router registration, deps, packageCatalog/PackagesHomePage | Pouze Player sekce/registrace. | Společná navigace. |
| InitialWorld / sporting bootstrap / match checkpoint adaptéry | Nový authored source contract; zachovat staré serialized verze. | Před změnou sladit s Workem a ATP runtime cestou. |
| saved_players_inventory.py, saved_player_profile.py | Pouze případná projekce nové Player source varianty. | Work #2070 mění tyto soubory; bez souběžného přepisování. |

Jde o připravený koordinační seznam, **nikoli tvrzení, že jiné chaty již přijaly
rezervaci nebo že jim byla odeslána zpráva**. Po schválení se před úpravou
sdílených souborů ověří aktuální buuk/PR diff a provede konkrétní koordinace.
Dosavadní návrhový commit mění pouze vlastní dokumentační prostor.

### Výslovně mimo tento úkol

Vyhrazená data a návrhy #2056, import Run archivů #2055, nativní editace
atributů (#2062/#2063), hráčská AI, Gen I/II optimalizace a existující FAX/ATP
šablony. Příklady a testovací data zůstávají syntetické. Toto není externí
distribuce historických dat ani release; nevznikl nový externí dataset, asset
nebo runtime dependency.

## 14. Pokračovací checkpoint

Aktuální implementaci a její důkazní hranici vede [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

- Auditní base: `b23afeb8f98c57fa02907094b2f16fa046cfddc5`.
- Pracovní větev: `feat/player-package-import-20261211`.
- Kontrakt: V0.1 APPROVED; D1–D5 platí bez dalšího schvalování.
- Produkční změny: šestý typ Player, staging/source registry, Global Admin a versioned předstartovní runtime.
- Draft PR funkčního řezu: [#2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081); merge vlastní Radim.
- Provedeno: zdrojový audit, tři nezávislé auditní oblasti, adversarial kontrola
  identity/času/round-trip/transaction hranic, úplný syntetický návrhový dokument.
- Další testovatelný řez: schválený payload/CSV/XLSX staging přes Package authority
  až po skutečný prestart authored-player bootstrap, Save/restart a standalone match.
- Při každém „pokračuj“ zachovat schválená rozhodnutí a tuto větev; nejdřív
  porovnat aktuální buuk a head práce, pokračovat od posledního ověřeného SHA.
