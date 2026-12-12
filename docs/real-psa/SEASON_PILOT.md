# Real PSA Squash – návrh skladby a syntetická sezona

Interní technický návrh z 12. 12. 2026. Audit vychází z `buuk`
`0c9ef125058b7420446e82f941ac0171b889d916` po #2087, [Masteru v90](../../SQUASH_ENGINE_MASTER_VISION.md)
§§4.1–4.12, 5, 6, 9.2, 31.28, 31.41 a 36. Původní FAX, ATP Earth a Real World
zůstávají samostatné. Pilot nemění kritéria pro vydání pre-alphy. Volba
historické sezony, sportovních adaptací a oprávnění zůstává otevřená.

## Co se importuje a co lze převzít

Jeden Setup připne konkrétní verze listových dokumentů včetně otisků. Každý
má vlastní `package_id`, verzi, původ a u dalších verzí odkaz na předchůdce.
Vazba míří na dvojici zdrojový balíček a entita. Shoda názvů, kódů nebo let
nestačí. Import může ponechat nevyřešenou vazbu. Operace, která ji potřebuje,
musí počkat na kontrolu nebo mapování. Převzetí změny vyžaduje nový náhled,
potvrzení a Save. Hra i restart čtou kopii v Runu.

| Vrstva | Návrh pro budoucí zdroj | Co skutečně používá test |
| --- | --- | --- |
| Geografie | Samostatný World v adresářovém formátu v1. Vlastní ID země, územní období, případné nástupnictví, region, cestovní region a časová oblast zvlášť. | Dočasný svět XAA a XBB, oddělené registry, vlastní číselné ID po importu. |
| Vývoj zemí | Časové řady populace oddělit od šesti odhadů squashových podmínek. Každá řada má období, metodu, pozorování, míru jistoty a datum uzávěrky. Sestavit do stejné verze World až po validaci. | Umělá populace 1955–2050, dva umělé kotevní roky 1955 a 2020, stupnice v2 a odvození lineárním resolverem v3. |
| Hráči | Samostatný Player s datovaným počátečním stavem, původem a reprezentací. Neznámé údaje nevyplňovat odhadem ani převodem z pořadí. | Generátor InitialWorld se seedem 802, čtyři hráči ve věku 26–30, kontrola stavu profesionála podle v87. Žádné skutečné osoby nebo importované kariéry. |
| Kategorie | Category pro dlouhodobou sportovní taxonomii bez vazby na konkrétní stát. | Jeden záznam mužské dvouhry. |
| Série | Stabilní Series s referencí na kategorii. Neměnit její identitu při změně termínu. | Jedna fiktivní série ve v1, druhá přibude ve v2. |
| Kalendář | Calendar pro konkrétní ročník, hostitele, původní data, oznámení, fáze a schválenou projekci na čas Runu. | První plán má oznámení W51 a hru W52. Druhý přidává W3 a W4. Test odmítá změnu offsetu. |
| Pravidla | Samostatně verzovaný profil v Category po vzoru oddělených ATP profilů. Doložit účinnost a výjimky pro přihlášky, los, kvalifikaci, formát a zápas. | Testovací profil pro čtyři účastníky podle stávajícího nativního testu. Obě umělé edice sdílejí stejnou verzi. |
| Body a ranking | Zvlášť verzovat tabulku odměn, platnost, okamžik publikace a politiku výpočtu pořadí. Uchovat sezonní změny. | Samostatný dokument Category pro odměny. Výchozí tabulka 100/60/30 z testu nativního Tour, platnost 52 týdnů. Publikaci určuje engine. |
| Skladba | Setup připíná listy přímo, bez vnořeného Setupu. Zdroj je po importu odpojitelný. | Šest listů, sedm původních verzí včetně Setupu, čtyři nové při aktualizaci. Generování hráčů je oddělená operace po Save. |

Na tomto pinu zná [model](../../src/beta_engine/domain/run_packages.py)
World, Category, Series, Calendar a Setup. [Player #2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081)
byl při auditu otevřený na `f90728c5735415a0607256cd9cb283e2e4312d64`.
Jeho V0.1 počítá s úplným profilem 57 atributů a opravou CSV/XLSX/JSON
před vydáním zdroje, použitím před startem a samostatným zápasem. Důkaz
o pokračování takto vytvořené populace do týdenní Tour musí vzniknout zvlášť.

[ATP Earth](../EARTH_SPORT_HISTORY_V1.md) nabízí vzor pro původ pozorování a
časový vývoj, [sportovní adaptér](../../src/beta_engine/application/atp_sporting_package_adapter.py)
pro oddělení profilů. Tenisové odhady, identifikátory a pravidla se nepřenášejí.
[Proces FAX](../PRE_ALPHA_FAX_REFERENCE_PREPARATION.md) ukazuje kontrolu
úplnosti bodů před materializací a práci s kopií. Jeho W61, data a výchozí
sportovní volby nejsou podkladem pro PSA.

## Evidence před použitím skutečných dat

Podklady pro společný registr Work podle [release gate](../PRODUCT_RELEASE_COMPLIANCE_GATE.md).
Kontrola 12. 12. 2026. Správce Work, zamýšlený účel interní výzkum a případná
simulace mužské sezony. Území a distribuční kanály nejsou určeny. Pro skutečný
obsah platí NO-GO. Do tohoto PR patří pouze metadata zdrojů, návrh a umělý test.

| ID a stav | Zdroj a čas | Oprávnění, mezera a další krok |
| --- | --- | --- |
| PSA-GEO-01 · UNKNOWN | [Real World v1](../../config/world_packages/real_world/world.json) deklaruje world-countries 5.1.0 a UN WPP 2024 přes OWID, 1955–2050, od 2024 projekce. | Metadata existujícího zdroje nedokládají podmínky převzetí. Ověřit každou vstupní verzi, podmínky úprav, atribuci a územní platnost v daném roce. Nepřebírat hodnoty ani vlajky. |
| PSA-RULE-01 · BLOCKED | Professional Squash Association, [PSA Squash Tour Rule Book, srpen 2024](https://psa-images.ptsportsuite.media/wp-content/uploads/2024/08/PSA-Squash-Tour-Rule-Book-August-24.25.pdf), titulní strana. | Vydavatel si vyhrazuje práva. Není doloženo oprávnění k vytěžení, transformaci nebo distribuci. Datum vydání samo nevymezuje účinnost. Ověřit dodatky, přesné období a právní základ ještě před převodem pravidel nebo tabulek. |
| PSA-DATA-01 · BLOCKED | Kalendář, přihlášky, výsledky a týdenní pořadí. Konkrétní licencovaný archiv ani časový rozsah nejsou doloženy. | Chybí zdroj, podmínky přístupu a oprávnění k užití databáze. Žádný systematický sběr. Pro každou edici rozlišit plán, skutečnost a opravu. |
| PSA-PERSON-01 · EXCLUDED | Skuteční hráči, osobní údaje, podoby, názvy soutěží a loga mimo pilot. | Chybí datované zdroje, rozsah užití, posouzení soukromí, jmen a značek. Zachovat vyloučení i z exportů, logů a ukázek. |

### Kontrola verzí pravidel a zdrojů žebříčku

Dne 12. 12. 2026 jsme porovnali údaje o vydání na titulních stranách.
[Červenec 2024](https://d2h2jicm4ii9y.cloudfront.net/wp-content/uploads/2024/07/PSA-Squash-Tour-Rule-Book-_July_2024-2-1.pdf)
má 116 stran PDF, výše uvedený srpen 124. Oba dokumenty uvádějí PSA
a výhradu práv. Vést jako dvě vydání. Přesná účinnost pro daný turnaj
i oprávnění k převodu zůstávají nedoložené. Měsíc vydání ani jméno
souboru neurčují použitelnou verzi.

[Zásady PSA Group z 16. 2. 2026, §1.1](https://worldsquashofficiating.com/privacy-policy/)
označují PSA za vydavatele týdenních žebříčků a Squash Media & Marketing
Limited za provozovatele webu a aplikace. To dokládá role k datu dokumentu.
Licence k historickému archivu, čas vydání každého snímku a opravy
po zveřejnění zůstávají otevřené.

[Podmínky SquashInfo, Use of Content](https://www.squashinfo.com/terms-conditions.php)
pro projektové vytěžování a předávání odvozených údajů vyžadují předchozí
písemný souhlas. Výjimka pro jednotlivou stránku k soukromému osobnímu
užití nepokrývá tento import. Souhlas nemáme doložený. Datum počátku
účinnosti znění není ověřeno. Zdroj pro import vyřazen, bez sběru dat.

### Doplňující kontrola PSA-DATA-01 a PSA-PERSON-01 dne 12. 12. 2026

[SquashLevels](https://squashlevels.com/partners/) uvádí spolupráci s PSA
na profilech a zápasových údajích. [Popis Power Ratings](https://app.squashlevels.com/how)
datuje začátek této iniciativy do roku 2020 a popisuje model herní úrovně.
Jeho výstup nelze použít jako doklad oficiálního týdenního pořadí,
rozhodné publikace pro přihlášky ani jednotlivých hráčských atributů.

[Případová studie z 24. 5. 2023](https://blog.squashlevels.com/case-study-squash-bond-nederland-sbn-the-adoption-of-squashlevels-in-the-netherlands/)
dokládá zvláštní napojení nizozemského svazu v sezoně 2022/23. Data
výsledků v tomto příkladu směřují od svazu do SquashLevels.
Není doloženo, že by projekt směl odebírat archiv PSA, odvozovat
simulace a šířit uložené kopie. Neověřeny jsou i rozsah historie,
čas vydání a opravy. Zdroj zůstává mimo import. Žádné získávání
hráčských záznamů, objednávka nebo žádost poskytovateli neproběhly.

### Původ geografie a populačních řad

[Manifest world-countries 5.1.0](https://app.unpkg.com/world-countries@5.1.0/files/package.json)
uvádí [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). U konkrétního
výstupu včetně exportu a Saved kopie posoudit zejména §§2.4 a 4.2–4.6
(oznámení, označení původu, sdílení za stejných podmínek a zpřístupnění
odvozené databáze podle povahy užití). Ověřit shodu vstupu s uvedenou verzí.

[Generátor Real World](../../scripts/generate_real_world_package.py) očekává
[populační řady s projekcí](https://ourworldindata.org/grapher/population-with-un-projections).
[OWID](https://ourworldindata.org/faqs) odkazuje u cizích dat na původní
poskytovatele. Poznámku CC BY 3.0 IGO pro tabulky a grafy v
[UN WPP 2024 Data Sources](https://population.un.org/wpp/assets/Excel%20Files/4_Metadata/WPP2024_Data_Sources.pdf)
nelze bez ověření vztáhnout na konkrétní vstupní CSV. Dohledat původní otisk
a podmínky souboru. Generátor rozlišuje odhady do roku 2023 a výhled od roku 2024.
Definuje také 13 náhradních postupů pro území včetně umělého minima populace.
Jednotné výchozí herní hodnoty v generátoru nedokládají squashovou historii.

Před převzetím jednotlivé skutečnosti zaznamenat vydavatele, přesný odkaz a
místo v edici, datum přístupu, období platnosti a známé změny, povolené operace,
kanál, území, konec licence, podmínky a odkaz na posouzení. Současně zachovat
jistotu, rozpor a případnou transformaci. Neznámá hodnota zůstává neznámá.
Oprávnění pro přístup, použití ve hře a další šíření posuzovat odděleně.
Citlivé podklady patří mimo veřejný repozitář. Před externím vydáním je nutná
kontrola skutečného obsahu sestavení a samostatný souhlas vlastníka.

#### PSA-GEO-01 · Opravy v rámci jednoho vydání

Ověřeno 12. 12. 2026. Zdrojová metadata [odhadů 1950–2023](https://github.com/owid/etl/blob/95487bf0931b27b0e7fadcd8f67fa854e77f2497/snapshots/un/2024-07-12/un_wpp_population_estimates.csv.dvc)
a [střední projekce 2024–2100](https://github.com/owid/etl/blob/95487bf0931b27b0e7fadcd8f67fa854e77f2497/snapshots/un/2024-07-12/un_wpp_population_medium.csv.dvc)
u OWID uvádějí vydání 11. 7. 2024 a CC BY 3.0 IGO. Jde o označení
konkrétních vstupů u zprostředkovatele. Otisk ani podmínky původního
souboru použitého pro sestavení Real World tím nejsou ověřené.

- [UNdata, Togo, poznámka b](https://data.un.org/legacy/en/iso/tg.html)
  uvádí opravu odhadů a střední projekce vydanou 19. 1. 2026 v rámci
  WPP 2024. Profil aktualizoval některé ukazatele 12. 2. 2026.
  [Samostatný záznam OWID](https://github.com/owid/etl/blob/95487bf0931b27b0e7fadcd8f67fa854e77f2497/snapshots/un/2024-07-12/un_wpp_interim_20260119_togo.zip.dvc)
  uvádí přístup 31. 3. 2026 a stejný název licence.
- [Tabulka UNdata pro Togo](https://data.un.org/Data.aspx?d=PopDiv&f=variableID%3A12%3BcrID%3A768)
  uvádí poslední aktualizaci 16. 10. 2024. Z novější poznámky na profilu
  nelze usuzovat na opravu této tabulky. [Podmínky UNdata](https://data.un.org/Host.aspx?Content=UNdataUse)
  povolují kopírování a další šíření tamních dat a metadat s odkazem na
  UNdata. Nedokládají podmínky jiného exportu ani oprávnění k celé hře.
- [Stávající záznam TGO](../../config/world_packages/real_world/countries/TGO/country.json)
  nerozlišuje obě vydání. U budoucího balíčku uchovat zvlášť rok hodnoty,
  vydání, opravu, datum dostupnosti, zdrojový soubor a otisk. Při rekonstrukci
  stavu známého před 19. 1. 2026 opravu nepoužít. Pro pozdější stav doložit,
  kterou verzi obsahuje konkrétní vstup. Původní verzi neodhadujeme.

Stav zůstává UNKNOWN. Ověřili jsme popisy zdrojů. Pilot nepřebírá
populační řadu ani nepřepisuje starší balíček.

## První překážka a přesný rozsah testu

Na uvedeném pinu má `real_world` 250 adresářů zemí a tři geografické registry.
Chybí registr časových oblastí a hlavně `generation/player_identity.json`.
[World adaptér](../../src/beta_engine/application/world_package_run_adapter.py)
umí import bez identity. [Kalendářní generátor](../../src/beta_engine/application/run_calendar_initial_pool_preview_service.py)
ji při projekci vyžaduje. Záporný test reprodukuje právě tuto mezeru na syntetickém
světě a kontroluje HTTP 409 a nezměněný obsah SQLite. Neimportuje
skutečný World. Cílem je nová nezávislá konfigurace generování, nikoli doplnění
souborů do původního balíčku.

Spuštění z kořene s Pythonem 3.11 a testovacími závislostmi projektu

```sh
python -m pytest -s -ra tests/api/test_synthetic_squash_season.py
```

- Prázdný Run vytváří produkční služba s pevnými technickými ID. Import používá
  HTTP Preview, kontrolu zastaralého otisku, Confirm do Working, samostatný
  Save a opakovaný náhled. Dočasný adresář zaniká ještě před Preview.
- Neúplný Setup bez dokumentu bodů lze uložit. Opakované Preview musí stále
  ukázat přesný chybějící odkaz. Převodník z takové kopie turnaj nesestaví.
  Nikde se nedoplní náhradní bodová tabulka. Změna bodů pod stejnou verzí má
  vyvolat konflikt u zdroje bodů i Setupu. Při zamítnutí se kontroluje zachování
  obsahu SQLite a původní hodnoty v Saved.
- W52 s počátečním rokem 2020 a offsetem 1 je umělá časová osa. Druhý rok
  v horizontu umožní ověřit uzavření první sezony a první publikaci bodů.
  Úvodní knockout W1 je samostatná exhibice nutná pro zvolenou cestu.
  Test ověří omezení inicializace Tour před W2.
- Pouhý import kalendáře nevytvoří nativní turnaj. Malý převodník v testu čte
  odkazy z uložené kopie a explicitně sestaví příkaz `create-edition`. Je omezený
  na obě verze testovací skladby. Produkční převodník, automatická vazba na
  provenienci edice a uživatelský průchod Adminem jsou otevřené.
- Po skutečných přechodech až do W52 následují přihlášky, schválení, los,
  Save, odehrání a potvrzení výsledku. Druhý proces načte stejnou SQLite,
  zkontroluje shodu a uzavře sezonu. Třetí ověří uložený archiv, zápasy,
  žebříček, historii a pohled Viewer. Kontrola historie projde všechny stránky,
  ověří každý rodičovský odkaz a shodu předchozí historie po přidání jedné revize.
  Po druhém restartu navíc ověří hash každé revize v úložišti.
  Výsledek běhu dokládá výhradně log
  na příslušném SHA. Test není měřítkem realismu ani rozsahu skutečné Tour.

### První dokončený průchod

[Běh na de00caa9](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48965349469/job/150603752810)
dokončil 52 týdnů a přechod do S2 W1. Procesy 2509, 2570 a 2645 postupně
pracovaly nad stejnou SQLite. Před přechodem obsahovala historie 61 revizí,
po něm 62. Tři bodované zápasy měly rozehry a výsledky 4 účastníků nesly
celkem 220 bodů. Shoda otisků se vyžaduje při obnovení téhož Runu.
Nezávisle založené Runy se tímto testem neporovnávají. První pokus
na `3ab0ce5d` skončil na nesprávném počítání jedné stránky historie.
Doklad o každé další verzi je v příslušném běhu PR.

## Druhá verze a místní úprava

`python -m pytest -s -ra tests/api/test_synthetic_squash_updates.py`

V samostatné syntetické variantě je vítězství původně za 100 bodů. Před
zahájením Tour se přes `RunPackageService.edit_entity` upraví na 110 a uloží.
Setup v2 odkazuje na otisk verze 1. Přidává novou sérii a edici ve W4 vedle
původní W52. Vítězství ve zdrojovém balíčku bodů v2 má hodnotu 120. Ostatní
profily se nezmění. Důkaz používá skutečnou službu pro místní editaci,
HTTP pro Preview, Confirm a Save a fyzickou SQLite.

| Rozhodnutí | Co test ověřuje |
| --- | --- |
| Chybný předek Setupu nebo chybějící rozhodnutí | HTTP 409, shodný obsah databáze včetně historie. |
| `keep_run` | Zůstane 110 a původní zdrojová základna. Pro sestavení příkazu vyžaduje test přesný otisk zkontrolované místní hodnoty. |
| `use_source` | 120 se stane novou základnou. Obě edice používají stejný profil. |

Obě volby musí zachovat Run-local ID, původní Saved včetně mezikroku se 110,
záznam rozhodnutí a verze vnořených zdrojů. Opakování potvrzeného požadavku
po Save nesmí vytvořit změnu. Teprve poté test znovu otevře databázi.

Dlouhá varianta používá `use_source`. Dvě samostatné databáze se stejnými
vstupy projdou do W5. U W4 porovnáváme vstupy zápasů, seed, skóre, každou
rozehru bez dvou polí hashového řetězce, účastníky a body bez otisků jejich
zdroje. Celý otisk evidence zůstává samostatný. `continuation_anchor`
zahrnuje výchozí Saved a `edition_results` používá otisk odehraného turnaje.
Při obnově stejného Runu vyžadujeme shodu úplné evidence včetně původu.
Jedna databáze pokračuje do W52 a do S2 W1. Kontroly zahrnují obě publikace
bodů, dvě započítaná umístění každého hráče, archiv zemí a historii. V této
variantě se restartuje API nad souborem, původní kontrola se třemi nezávislými
procesy běží dál zvlášť. Žádné body, termíny ani pravidla zde nepopisují PSA.

### Měření po restartu

[Pokus na a460b0e6](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48968139529/job/150612613440)
ověřil shodu 194 rozeher W4 ve dvou samostatných databázích. Po druhém
turnaji a Save ve W52 vypršel při prvním GET Tour po restartu limit klienta
120 s. Kontrolu archivu proto tento pokus nedokončil. Příčina prodlevy
uvnitř služby není doložená. Jen první GET po otevření W52 a S2 W1
v rozšířeném testu má nyní limit 600 s a výpis měření `SAMPLE_COLD_INSPECT`.
Bez opakování požadavku, předchozího zahřátí Tour nebo změny produkce.
Jde o diagnostiku, která neuděluje výkonnostní akceptaci.

[Dokončený běh 0f988abd](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48969848301/job/150617927828)
změřil 162,218 s ve W52 a 166,467 s v S2 W1. Funkční kontrola dvou edic
a 68 revizí prošla. Obě načtení překračují běžných 120 s. Výkonnostní
problém tím zůstává otevřený.

## Změna po publikaci W5

`python -m pytest -s -ra tests/api/test_synthetic_squash_midseason.py`

Samostatná odbočka scénáře používá stejnou syntetickou sezonu do W5.
Zde končí shoda se scénářem výše. Podle Masteru §§4.7–4.11 může Setup v3
obsahovat jen tři změny. Přináší novou verzi sdílené bodové tabulky
s hodnotou 130 pro vítěze, novou sérii a nový plán. Předchozí série,
plány, svět a pravidla zůstávají mimo rozsah změn. Čísla a termíny slouží
jen k rozlišení zdrojových verzí při testu.

Krátký test převezme nejdřív pouze nový plán. Bez série ho nelze připravit.
Po výslovném doplnění série používá stávající Runovou tabulku se 120 body.
Až další převzetí tabulky má změnit návrh na 130. Mezi kroky se vyžaduje
čerstvé Preview. Test sleduje původní lokální identity, tři oddělené volby
a úplnost verzí po jejich uložení.

Dlouhý test přebírá všechny tři změny najednou v aktivním Runu. Těsně před
tím pořídí Preview přechodu do W6. Po potvrzení a Save balíčku se musí
změnit Saved HEAD, zatímco sportovní stav včetně žebříčku a výsledků musí
zůstat shodný. Starý příkaz nesmí projít. Po novém otevření SQLite se
ověřují tři odlišné situace.

| Stav edice v okamžiku aktualizace | Očekávaná kontrola |
| --- | --- |
| Odehraná W4, zveřejněná W5 | Zůstanou původní zápasy, otisky původu i 120 bodů vítěze. Historický termín nelze znovu založit. |
| Založená W52, oznámení teprve W51 | Uložená edice má stále 120 bodů. Opakované založení téže identity s novou tabulkou se odmítne. |
| Nový plán W7 | Teprve samostatný příkaz Tour a Save vytvoří edici se 130 body. Oznámení W6, hra W7, první publikace W8. |

Převodník čte aktuální odkazy v Runu. U starého plánu proto může navrhnout
jiné body, než má už založená edice. Jako důkaz skutečně přidělených bodů
se musí použít uložená edice a její výsledky. Test páruje každou započtenou
položku podle hráče, edice, otisku zdroje, bodů a týdne publikace. Po druhém
restartu API kontroluje celou evidenci, historii a obsah balíčků. Končí ve W8.
O změně podmínek existující budoucí edice tento test nerozhoduje.

### Preview přesného výběru před Confirm

Nad původním HTTP náhledem přibyla [kontrola výběru](../../tests/support/synthetic_squash_selection.py).
Je součástí syntetického pilotu, používá skutečný Run a vyžaduje uložené
výchozí balíčky. Produkční API a rozhraní Adminu zůstávají beze změny.

1. Získat Preview celého dokumentu a ověřit otisk balíčků proti konkrétnímu
   Saved HEAD. Zobrazit zvlášť položky mimo dokument a položky, které
   obsahuje, ale uživatel je nevybral.
2. Do výpočtu zahrnout pouze vybrané entity. Nevybraný cíl zůstává ve verzi
   z Runu, pokud existuje. Místní úprava tabulky vyžaduje při konfliktu
   explicitní volbu. Projít odkazy všech dotčených plánů včetně návaznosti
   plán → série → kategorie. Shoda vyžaduje obě zdrojová ID, druh entity
   a podporovanou verzi schématu.
3. U chybějící vazby ukázat přesnou dvojici zdrojů. Lze doplnit cíl,
   ponechat neúplný plán nebo zrušit import. Neúplný plán nemá nabídku
   bodů pro vytvoření turnaje. Nekompatibilní výběr nelze potvrdit.
4. Porovnat návrh s tabulkou přímo v uložené edici. Návrh pro starší
   plán nepředstavuje příkaz ke změně edice.
5. Zahrnout do otisku náhled dokumentu, seřazený výběr, rozhodnutí
   a vypočtený dopad. Těsně před potvrzením výsledek přepočítat.
   Změna vyžaduje nový náhled. HTTP Confirm dál kontroluje verzi draftu,
   HEAD, obsah a Preview uvnitř vlastní transakce. Následuje samostatný Save.

Pro Setup v3 se testuje všech osm podmnožin tří položek. Prázdný výběr
je pouze pro čtení. U ostatních se předpověď porovnává se skutečným
uloženým stavem po restartu API. Příklady při výchozích 120 bodech ve v2:

| Vybrané položky | Výsledek pro novou W7 |
| --- | --- |
| Pouze plán | Chybí `sample_series/summer`. Lze uložit, nelze založit turnaj. |
| Plán a série | Vítěz má podle stávající tabulky 120 bodů. |
| Plán, série i tabulka | Návrh přidělí vítězi 130 bodů. |
| Libovolný výběr bez plánu | Nový plán W7 nevznikne. |

Ve W5 se zvlášť ověřuje, že W4 a W52 zůstávají na 120 i při návrhu
130. Následující příkaz spustí pouze rychlé kontroly této části.

```sh
python -m pytest -s -ra tests/api/test_synthetic_squash_midseason.py -m pr_critical
```

Hranicí důkazu je pilot. Obecný endpoint pro potvrzení dosud nepřijímá
otisk konkrétního výběru. Přímý klient může tuto vrstvu pilotu obejít.
Případné zavedení stejné kontroly na serveru by vyžadovalo samostatně
ověřit ostatní typy balíčků, kompatibilitu příkazů a souběh s Player Package.


## Přenos mezi dvěma Runy podle §§4.10, 4.11 a 24.3

Příkaz pro samostatné spuštění v testovacím prostředí repozitáře:

```sh
python -m pytest -s -ra tests/api/test_synthetic_squash_transfer.py
```

Pilot rozlišuje dvě operace. Obě probíhají jen v dočasných souborech.

- **Přenos původní verze.** Z ověřené revize Saved sestavit přesně jeden
  `CanonicalPackageDocument` se stejnou identitou, verzí, předchůdcem,
  rozsahem, původem, entitami a externími odkazy. Vyžadovat shodu výsledného
  otisku s uloženým zdrojem. Chybějící obsah, místní změna nebo neshoda
  pořadí vyžadují původní soubor či jinou revizi. Samotný záznam o aplikaci
  může být jen částečný, ačkoli obsahuje otisk celého zdroje.
  Test načítá dvě série po jedné v obou pořadích. Seřazená množina
  aplikovaných ID nedokládá původní pořadí entit. Při opačném pořadí
  přidělení lokálních ID se otisk neshoduje ani po doplnění druhé série.
- **Nová kopie po místní úpravě.** Pouze výslovně vybraná tabulka bodů
  má novou identitu `synthetic_local_points/opening-awards` a verzi 1.
  Původní číslo entity, Run, větev, revize a zdroj jsou v údajích o původu.
  Po návratu původního Runu na 120 bodů zůstává kopie na 110. V druhém
  Runu se po přidání kopie oba plány dál odkazují na původní tabulku.

Zdrojový Run načte Setup v1 a pak v2. Cílový Run v jiné databázi dostane
šest souborů samostatně přes HTTP Preview, Confirm a Save. Nepřenáší se
Setup, historie revizí ani lokální číslování. Soubor s kalendářem obsahuje
jen dva plány. Při načtení kalendáře, sérií, kategorie, pravidel, bodů
a světa má být postupně otevřeno 8, 8, 6, 4, 2 a 0 vazeb. Ve druhém kroku
přibudou dvě vazby na kategorii a vyřeší se dvě vazby na série. Test
porovnává přesná ID na obou koncích a blokuje použití neúplného plánu.

Po restartu se opakování beze změny zastaví po Preview a porovnání zdroje
se Saved. Porovná se úplný SQL výpis. Samostatný test měří také přímý
Confirm s novým ID příkazu a opakování stejného příkazu. Při místní změně
se vyžaduje rozhodnutí i pro shodné číslo verze. Před generováním hráčů
se smažou dočasné soubory včetně zdrojové databáze. Kontrolní Run sestavený
ze Setup a přenesený Run potom nezávisle odehrají W4. Test porovná herní
vstupy, výměny bez řetězových otisků, skóre a body, publikaci ve W5
a obnovení stavu cílového Runu.

**Hranice ověření.** Skript používá důvěryhodné lokální cesty a odděleně
uchovaný otisk souboru i dokumentu. SHA-256 kontroluje integritu, původce
neověřuje. Obecný export ze Saved a distribuce balíčků zůstávají otevřené.
`WorldPackageService.export_package_text` pracuje s konfigurací světa.
V tomto testu zajišťuje exportní krok pouze pomocný kód pilotu. Produkční
API a knihovna balíčků se nemění.


## Pořadí zdrojových entit po dílčím importu

Pro nový přenos pilot při Preview jediného souboru zachytí otisk dokumentu
a uspořádaná zdrojová ID. Tento pomocný údaj zůstává u importéra mimo Saved,
neobsahuje payloady a neodchází se znovu vytvořeným balíčkem. Při exportu:

1. Ověřit neměnnou revizi a zvolit konkrétní zdrojovou verzi.
2. Vyžadovat shodu otisku záznamu s pomocným údajem a přesně stejnou množinu
   ID včetně počtu. Každá položka musí stále odpovídat zdrojovému obsahu.
3. Sestavit dokument z entit Saved v doloženém pořadí a znovu porovnat
   úplný otisk s uloženou verzí. Teprve pak nabídnout samostatný soubor.

Test uloží nejprve druhou sérii a poté první. Po restartu ověří opačné
lokální pořadí, pokusy o podvržení, neměnnost databáze při výpočtu i nový
import do druhého Runu bez pomocného údaje. Původní test bez tohoto údaje
zůstává v platnosti. Neúplný obsah se nikdy nedoplňuje z pořadí ID.
Pro rutinní použití bude potřeba trvanlivě uchovat důkaz pořadí nebo přesný
původní dokument. Starou historii nelze dodatečně přepsat.

## Rozdílné kalendáře v syntetickém pilotu podle Masteru §6.11

Test přijímá explicitní metadata obou kalendářů. Cílový čas se čte pomocí
`resolve_saved_run_calendar` a ověřuje se vůči uložené hlavní revizi větve.
U vybraných plánů se do přehledu a kontrolního otisku zahrnou sezona,
oznámení, začátek, ekvivalentní rok a týden v roce v původním kalendáři,
odlišné parametry cíle, termíny mimo rozsah a odkazy. Jakákoli odlišnost
v tomto úzkém scénáři vyžaduje kontrolu, i když týden číselně vyhovuje.

- Výběr se střetem se před odesláním Confirm zastaví jako celek. Nový
  náhled umí položku vynechat a převzít pouze nezávislou kategorii.
- Pro opravu termínu jediného plánu vzniká samostatná syntetická kopie.
  V původu nese ID a otisk dokumentu, zdrojový termín i výslovně zvolené
  cílové termíny. Původní reference se zachovají. Změny zdroje, výběru,
  termínu či uloženého stavu vyžadují nový náhled. Kopie může použít pouze
  volné cílové ID a její vazby včetně série a kategorie musí být vyřešeny.
- Testovací volba pro W61 s počátkem v týdnu 37 přenáší oznámení a hru
  z týdnů sezony 57 a 58 (týdny roku 2021 číslo 32 a 33) do týdnů
  sezony 3 a 4 ve W52 s počátkem v prvním týdnu roku 2020. Jde o nezávislou
  ruční volbu testu. Pro opačný směr se ověřuje uložení a restart.
  Délka, začátek ani rozsah cílového Runu se nemění.

Tato ukázka má dvě časové položky v jedné sezoně a první slot. Neznámá
pole včetně zvláštního týdne kvalifikace se při opravě odmítají. Obecné
časování přihlášek a kvalifikace je otevřené. Zůstává také samostatná
diagnostika [#2105](https://github.com/Jasmetk0/squash-tour-beta/pull/2105)
pro produkční `source-calendar`. Zde jde o kontrolu při přípravě a výběru
syntetického plánu nad obecným API. Přímý klient může kontrolu obejít.

```sh
python -m pytest -s -ra tests/api/test_synthetic_squash_transfer.py tests/api/test_synthetic_squash_calendar.py
```


## Přihlášky při změně kalendáře

Pilot rozšiřuje test podle Masteru §§6.11, 13.9, 15.1 a 18.1.
Využívá produkční `EditionEntryTiming`, `resolve_entry_timing`
a `entry_window_at`. Zdroj obsahuje samostatný plán s odkazy
a přesné nastavení oken. Volba pro druhý Run obsahuje jeho vlastní
termíny i časovou osu. Obě strany se ověří ještě před potvrzením.

| Událost v první sezoně | Zdroj W61, začátek v týdnu 37 | Cíl W52, začátek v týdnu 35 |
| --- | --- | --- |
| Veřejné oznámení | W51 | W3 |
| Hlavní přihlašovací okno | W52–W53 | W4–W5 |
| Poslední dokončený týden pro žebříček | W52 | W4 |
| Požadovaná publikace žebříčku | W53 | W5 |
| Kvalifikační přihlašovací okno | W54 | W6 |
| Konečný závazek | W54 | W6 |
| Začátek turnaje | W58 | W8 |

Jde o uměle zvolené termíny. Výchozí délky oken jsou ze stávajícího
modelu enginu. Dřívější ukázka W3 → W4 slouží jen pro hlavní soutěž.
Po doplnění přihlášek se mezi oznámení a hru nevejdou obě okna.
Zvolené W8 slouží pouze pro tento test. V opačném směru se záměrně
zadávají dva týdny kvalifikačních přihlášek a závazek ve W56.

Před potvrzením se porovnají původní i nové termíny, odkazy, úplné vstupy
a stav cílového Runu. Jediný Setup zahrnuje kopii plánu a standardní
Calendar s metadaty a událostí `calendar.event.v1`. Záznam odkazuje na
konkrétní plán a jeho otisk. Nastavení přihlášek je přímo v
`event_level_overrides.entry_timing`. Při potvrzení se obnoví náhled
a uloží se celá skupina přes HTTP Confirm a oddělený Save. Samostatně
se ověřuje i standardní editace přes `entry-timing` a opakování příkazu.

### Rozsah diagnostiky

- Výchozí Earth používá označení sezony `2020`. Služba pro časování
  vyžaduje zápis dvou sousedních roků. Test zachová skutečné označení
  a kontroluje odmítnutí čtení i náhledu bez dalšího zápisu.
- Ve W52 s posunem 35 je platné označení `2020/2021`. Konfiguraci lze
  uložit, ale služba pro převzetí žebříčku předpokládá původní kalendář
  FAX. Test odlišuje týden požadované publikace, existenci žebříčku
  v nativní Tour a vazbu konkrétní edice na jeho otisk.
- Dlouhý test spustí nativní Tour se čtyřmi vygenerovanými profesionály.
  Ověří oznámení a nad stejným hráčem porovná okno z uloženého nastavení
  s odpovědí skutečného náhledu `submit` ve W4 až W8. Při každém pokusu
  porovná obsah SQLite. Zaznamenává současný nesoulad mezi službami.
  Změna jejich chování vyžaduje přezkoumat očekávané odpovědi.
  Pozdní přihlášku neprovede, nevytváří náhradní žebříček ani výsledky.
  Kvalifikační okno zde označuje dobu pro podání přihlášek. Los, zápasy
  kvalifikace a postup do hlavní soutěže zůstávají mimo tento důkaz.

```sh
python -m pytest -s -ra tests/api/test_synthetic_squash_timing.py
```

## Výběr účastníků podle uloženého pořadí a společný los

Další samostatná kontrola používá šest vygenerovaných profesionálů v87.
Termíny a kapacity jsou vstupy pilotu podle Masteru v90 §§13.9, 15.1,
15.2, 15.6, 15.10 a 18.1. Neurčují skutečnou sezonu PSA.

### Co jde přes API a co se pouze počítá

Import, Preview, Confirm, explicitní Save, nativní Tour, týdenní přechody
a oba kontrolní turnaje běží nad produkčním HTTP a dočasnou SQLite.
Standardní Calendar má ID z `CalendarPackageRunAdapter.package_id_for_season`.
Dřívější vlastní ID lze importovat a číst, ale služba pro přípravu turnaje
u něho nedokáže převzít kapacitu. Záporný test zachovává původní případ.
U nové kopie se ověřuje verze i otisk balíčku a samotné události.
Přidání kvalifikace vyžaduje nový náhled před potvrzením.

Pro zkoumanou W8 existují dva odlišné záznamy. Standardní událost nese
nastavení přihlášek a kvalifikace. Běžná nativní edice se stejným ID
slouží k ověření skutečného oznámení a termínu. Umí zde pouze hlavní
soutěž. Návrhy přihlášek, výběr účastníků a los W8 vznikají vedle ní
v paměti testu. Výpočet používá existující doménové třídy enginu.
Do Runu se tyto návrhy nezapisují. Každý návrh má odkaz na revizi
příslušného týdne. Při opakování se kontroluje návaznost historie,
otisk revize a balíčků, oznámení, přihlašovací okno a stav profesionála
k okamžiku přihlášky. Výběr hráčů je testovací vstup bez simulace jejich AI.

| Týden | Kontrola |
| --- | --- |
| W2–W3 | Před oznámením ani před otevřením nelze zařadit návrh přihlášky. |
| W4 | Dva hráči mimo první kontrolní turnaj vstupují do Main. Zbývající čtyři skutečně odehrají turnaj. Žebříček W5 dosud nelze použít. |
| W5 | Uložený žebříček po W4 určí pořadí. Hráči na místech 2 až 4 doplní Main. |
| W6 | Vedoucí hráč využije až okno kvalifikace. Původní přihlášky platí dál. |
| W7 | Po uzavření oken se rozdělí tři přímá místa, dvě místa v kvalifikaci a jedno místo pod čarou. Oba losy vzniknou společně s odkazem Q1. Samostatná varianta ověří posun při odhlášení. Poté se skutečně odehraje druhý kontrolní turnaj. |
| W8 | Po novém vydání pořadí a restartu se znovu spočítá původní návrh z uložených podkladů. Musí souhlasit otisky výběru, vstupu losu i losu samotného. Záměna pořadí za W8 musí selhat. |

### Hranice ověření

Nativní pořadí je součástí ověřené historie Tour. Samostatná služba
pro uložení rozhodného pořadí vyžaduje záznam ve svém registru publikací.
Test zkouší převzetí uvnitř vrácené databázové transakce. Sleduje také
kontrolu týdne v běžné nativní edici. Nezakládá chybějící publikaci,
nepřepisuje historii a porovnává výpisy SQLite před kontrolou a po ní.

Tabulka pro hlavní soutěž nemá hodnotu `qualification_winner`. Pilot
tuto mezeru výslovně kontroluje. Q1 zůstává volným místem pro vítěze.
Neprobíhá zápas kvalifikace, přidělení chybějících bodů ani start W8.
Uložené výsledky a body pocházejí výhradně z kontrolních turnajů.

```sh
python -m pytest -s -ra tests/api/test_synthetic_squash_entry.py
```

## Obnova návrhu pouze z databáze Runu

První část testu `plan` spouští šest procesů Pythonu pomocí `spawn`. Každý
dostane jen cestu k dočasné SQLite a číslo kroku. Mezi procesy se
nepředává seznam hráčů, pořadí, obsazení ani los. Test používá stejnou
syntetickou situaci jako `entry` a vlastní prázdnou databázi.

| Verze dílčího balíčku Calendar | Obsah nového záznamu |
| --- | --- |
| 1 ve W4 | Dva návrhy do Main z jednoho společného okamžiku bez budoucího pořadí |
| 2 ve W5 | Tři návrhy do Main a celá vazba edice na právě vydané pořadí W5 |
| 3 ve W6 | Jeden návrh do kvalifikace s otiskem vazby z W5 |
| 4 ve W7 | Obsazení, vstup losování a návrhy obou losů včetně Q1 |

Každá verze `sample_spring_review` přidává jedinou entitu s vazbami na
plán a edici kalendáře. Nese účel `proposal_only`, předchozí otisk,
zdrojovou revizi, čas a otisky Tour a balíčků. Preview a Confirm proběhnou
přes Admin API. Teprve samostatný Save připojí revizi. Původní historie,
stav Tour, sportovní checkpoint a důkazy edic musejí zůstat stejné.
Opakované potvrzení stejného příkazu nesmí přidat další revizi.

Obnova projde ověřenou historii aktuální větve. Pro každou verzi znovu
použije tehdejší životní cyklus hráčů, kalendář i dostupné pořadí.
Zkontroluje otisk celého dokumentu a přesný přírůstek v bezprostředně
následující revizi. Tento úzký scénář odmítá změny jiných balíčků mezi
kroky. Po obnovení ve W7 i po další publikaci ve W8 ověří oba losy
proti uloženému návrhu. Kontrolní změna pořadí míst v hlavním losu
probíhá jen v kopii dokumentu.

Formát je interní testovací rozšíření obsahu balíčku. Samotný import
nezaloží platnou přihlášku, publikaci v registru ani schválený los.
Zůstávají otevřené stejné překážky jako v testu `entry`. Uložená historie končí
kontrolou ve W8. Celé W52 se samostatně ověřuje v testech bez kvalifikace.

### Čas přihlášek a vazba na W5

V původní zkoušce měl každý návrh pro výběr hráčů pořadové číslo 1.
Všech šest hráčů už mělo v žebříčku pozici, takže tento případ nebyl
schopen zachytit chybu v pořadí hráčů bez klasifikace (NR). I hráč
s nulou bodů může mít pořadí. Master §9.2 ponechává pod v87 režim NR
do příští publikace jako předběžné pravidlo.

[Projekce do výběru](../../tests/support/synthetic_squash_slots.py)
přebírá datový formát `TournamentApplicationSubmissionBatchAuthority.v2`
s původním kalendářem Runu. V pilotu jde o model návrhu po kontrole
oznámení, termínu, identity a přechodu mezi profesionály. V každém z týdnů
W4, W5 a W6 se pro tuto edici používá jeden společný okamžik. Žádné
rozhodnutí nezakládá nové členství na Tour. Ukládají se jen dílčí
dokumenty s typem entity `sample.calendar.entry_proposal.v2` do nového
testovacího Runu. Staré testovací databáze se nepřevádějí.

Při výběru účastníků se dvojice týden a pořadí uvnitř týdne seřadí
chronologicky. Výsledný vstup pro šest hráčů má pořadová čísla
`1, 1, 2, 2, 2, 3`. Původní čísla uvnitř týdnů se nemění. Shodu v čase
u NR rozhodne stabilní klíč svázaný s edicí a hráčem. Odmítnou se dvě
oddělené dávky na stejný okamžik, nesouhlas zdroje, cizí větev, jiná edice
i odlišný začátek sezony se stejným číslem týdne.

Samostatná výpočetní zkouška nechává nativní žebříček zařadit jednoho
hráče s nulou bodů. Další vstupuje mezi profesionály právě v týdnu
publikace, a proto mu ještě pozice chybí. Pro dvě kvalifikační místa
se porovná dřívější žádost z Main s pozdějšími žádostmi z kvalifikace.
Druhý slot v jednom týdnu je zde zvolený pouze pro kontrolu řazení.

| Vstup do stejného výběru | Postup do kvalifikace | Co se ověřuje |
| --- | --- | --- |
| Všechny časy sloučené | `last`, `beta` | Záměrně vadná kontrola přidělí místo pozdějšímu hráči s výhodnějším klíčem. |
| Zachované týdny a sloty | `early`, `beta` | Starší žádost si zachová přednost. Ve společném slotu předčí `beta` hráče `alpha` podle klíče. |

W5 obsahuje úplný `TournamentRankingSnapshotAuthority.v2`. Při obnově
se dokument přepočte z původní revize a obsah pořadí se ověří ještě
samostatným načtením proti otisku nativní publikace. W6 a W7 uvádějí
pouze otisk celé vazby. Změna okamžiku u všech členů skupiny i změna
ID příkazu při ponechání všech bodů musí selhat. Kopie v návrhu
nenahrazuje publikaci v registru. Předstartovní řešení pro kopii FAX
v [#2124](https://github.com/Jasmetk0/squash-tour-beta/pull/2124)
bylo posouzeno odděleně na `ad8646d6`.

### Kontrola návaznosti na ostatní větve dne 12. 12. 2026

V `buuk` po #2113 a v pilotu na `f8893635` se shodují celé stromy
`src` a `config`. Strom původního Real World má v obou případech otisk
`0af18a3e1f90eee07eb62e9e2797622b1fbdfa20`. Obsahuje 250 adresářů
zemí a tři geografické registry. [Příprava Player Package v #2081](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/application/player_package_runtime.py)
vrací `tour_or_week_progression=False`. Tuto větev jsme četli odděleně.
Všechny zdejší týdenní průchody používají generovanou populaci.

### Závislosti pro přechod ke hře

Na `buuk` `423242ea` vyžaduje [registr publikací](../../src/beta_engine/infrastructure/db/tournament_ranking_snapshot_authority.py)
vlastní zdrojový záznam. [Běžná edice](../../src/beta_engine/domain/tournaments/calendar_tour.py)
váže pořadí při schválení na týden hry. Pro tento pilot je potřeba uchovat
původní publikaci W5 pro W8 i čas jednotlivých rozhodnutí. Samostatnou
pozdější překážkou je [kontrola bodování Q/Main](../../src/beta_engine/domain/tournaments/native_canonical_knockout.py)
na W52. [Návrh #2079](https://github.com/Jasmetk0/squash-tour-beta/pull/2079)
na `8b50026f` rozšiřuje tuto cestu pro hru ve stejném týdnu. Předpokládá
dříve uložený schválený los. Přenos návrhu na oficiální přihlášky,
vazbu na starší pořadí ani chybějící hodnotu bodů tím pilot nezískává.
Větve byly posuzovány odděleně.

```sh
python -m pytest -s -ra tests/api/test_synthetic_squash_plan.py
```

## Zkušební zápasy podle obnoveného losu ve W8

Druhá část testu `plan` čte stejnou SQLite ve dvou dalších oddělených
procesech. Každý si obnoví návrh W7, ověří rozhodné pořadí W5 a načte
sportovní stav a životní cyklus z W8. Tato větev stále používá
uložené výchozí zdraví W1. Neodvozuje průběh zdravotního stavu do W8.
Kontroluje totožnost původní šestice v populaci, sportovním stavu,
životním cyklu a zdravotních profilech. Pět účastníků zápasů musí
patřit do této množiny. Pořadí W8 nesmí změnit los. Test odmítá
předčasné spuštění ve W7.

[Zkušební výpočet](../../tests/support/synthetic_squash_rehearsal.py)
přebírá vazby z `project_canonical_draw_nodes` a pořadí kol z
`plan_knockout_run_matches`. Tři výslovně zvolené testovací sloty
a samostatné odvození seedu z kořene losu a ID zápasu slouží jen pro
tento syntetický příklad. Formát zápasu pochází z uloženého pravidla.
Hráče projektuje `continuation_projections` stejně jako při pokračování
s původní populací. Výměny počítá `MatchEngine`.
Po každém kole se v paměti přenesou změny formy, rozehranosti a únavy.

| Slot | Očekávaná kontrola |
| --- | --- |
| 1 | Kvalifikaci hrají přesně dva hráči z návrhu. Vítěz obsadí vyhrazenou stranu konkrétního semifinále přes Q1. |
| 2 | Obě semifinále čtou stejný stav po kvalifikaci. Druhý proces je vypočítá v opačném pořadí. Hráč pod čarou nenastoupí. |
| 3 | Ve finále se potkají oba vítězové semifinále. Navazují na svůj stav po semifinále. |

Každý průběh má řetězený otisk všech čtyř zápasů včetně výměn, časové
osy, výdrže, změn hráčů a stavu po každém kole. Rodič ověří opačné
pořadí semifinále a shodu souhrnného otisku přes všechny průběhy,
výpočty W9 a oba navazující výběry. Mezi procesy se žádný výsledek
nepředává jako vstup. Oba porovnají úplný SQL výpis před otevřením
a po zavření aplikace.

Jde o izolovanou zkoušku zápasů. Nevzniká schválený los, zápis do
soutěžní historie, přidělení bodů do Runu ani publikace W9. Hodnoty
pro skutečnou kvalifikaci PSA zůstávají neznámé. Tento test nepoužívá označení
kopie FAX ani sportovní profil ATP pro jiný zdroj. Ke zkoušce se
nepřidávají žádné údaje ze skutečné sezony PSA ani nové závislosti.


## Kontrola bodování kvalifikace a výpočet W9

V pilotu má kvalifikace dva účastníky a jedno postupové místo. Její jediný
zápas je zároveň finále. Na `buuk` `423242ea` uvádí
[CalendarEvent](../../src/beta_engine/domain/tournaments/models.py)
při této velikosti ze složky Q jen `qualification_winner`. Po zadání
samotného vítěze proto může vrátit `points_table_complete=True`.
[Výpočet bodů](../../src/beta_engine/application/canonical_tournament_points.py)
pro skutečně odehraný pavouk ale vyžaduje také `qualification_final` pro
poraženého. Test reprodukuje oba kroky. Změnu sdíleného formátu Calendar
neprovádí. Jeho dopočítaná pole mohou být součástí dříve uložených dat.

### Samostatný vstup

V testu `plan` se před generováním hráčů přes Preview, Confirm a Save
přidá samostatná verze 1 balíčku Category `sample_spring_q_points`.
Odkazuje na plán edice a bodování Main. Kontroluje se otisk události
Calendar i obsah bodové tabulky. Původní Calendar, kontrolní turnaje
a jejich tabulky se nemění. Test `entry` dál běží bez doplňku.

Čísla 17 a 11 pocházejí výhradně z umělého příkladu
[`authored_source` na daném pinu](https://github.com/Jasmetk0/squash-tour-beta/blob/423242eaa1f41991f7365f48de759251e5da34aa/tests/api/test_native_canonical_knockout.py).
Používáme jen hodnoty pro vítěze kvalifikace a poraženého ve finále Q.
Pro jiné fáze zde v pavouku není žádný zápas. Tyto hodnoty nemají
platnost pro skutečnou sezonu PSA. Změna testovacího zdroje, cizí edice,
překrytí Main, neplatná čísla, chybějící nebo nadbytečné fáze se odmítají.
Výslovná nula je odlišná od chybějícího údaje.

### Dva výpočty nad stejným stavem W8

[Kontrola](../../tests/support/synthetic_squash_awards.py) čte skutečné
výsledky zkušebních zápasů v paměti. Používá společné funkce pro sestavení
pavouka, určení fáze prohry, souhrn výsledků a výpočet bodů. Při chybějícím
zápasu nebo záměně jeho ID výpočet skončí. Ve shodě s Masterem se obě
složky kvalifikanta sčítají v jediné položce turnaje pro Best N.

| Výpočet | Očekávaná kontrola |
| --- | --- |
| W9 pouze z výsledků W4 a W7 | Přesná shoda se společnou funkcí `calculate_tour_ranking` na stejných vstupech. Součet 480. |
| W9 s návrhem W8 | Main 120 + 60 + 30 + 30, Q 17 + 11. Pět nových výsledků pro šest profesionálů, součet 748. |
| Pořadí operací | Opačné pořadí semifinále ve druhém procesu musí dát totožný otisk zápasů i celého návrhu W9. |

Pro srovnání dopadu na další výběr se všech šest hráčů hypoteticky
uchází o Main v jediném okamžiku. Oba výpočty používají shodné
přihlášky a původní kapacitu. Mění se pouze vstupní žebříček. Test
porovná změny pozic, obsazení tří přímých míst, dvou míst v kvalifikaci
a hráče pod čarou. Nová edice ani skutečné přihlášky v Runu nevzniknou.

Do výpočtu vstupují všechny potvrzené události z kontrolního sportovního
stavu, politika pro W9, původní publikace W8 a stejných šest profesionálů.
Hráč pod čarou nezíská žádný nový výsledek. Každý nový výsledek nese
dokončení ve W8, první možnou publikaci W9 a platnost z balíčku Main.
Oba procesy porovnávají výpisy SQLite před otevřením a po zavření.

Výpočet ponechává populaci z W8. Neprovádí týdenní změny v životním
cyklu, simulaci dalších rozhodnutí, oficiální přechod do W9 ani zápis
výsledků do historie. Otevřené zůstávají živé přihlášky ve W4–W6,
převzetí pořadí W5 pro jiný týden hry a schválený los.

### Citlivost na průběh zápasů

V [prvním průchodu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49006165660/job/150734244852)
změnily výsledky W8 součet bodů, ale žádný ze šesti hráčů nezměnil
pozici. Tento případ zůstává jako varianta 0. Před dalším spuštěním
jsme stanovili sedm dalších variant číslovaných 1 až 7. Při odvození
seedu zápasu připojují k původním vstupům značku `sensitivity` a číslo
varianty. Test spustí celou sadu v obou procesech bez ohledu na výsledky.

Každá varianta vychází ze stejného výchozího stavu W8. Nemění se hráči,
zdraví, los, formát, tabulka odměn, jejich platnost ani přihlášky.
Výsledky různých variant se nesčítají. Řádky `SAMPLE_W9_CUT` uvádějí
počet změněných pořadí a počty nově obsazených míst v Main a Q oproti
kontrolnímu výpočtu. Druhý proces ověřuje stejné varianty s opačným
pořadím semifinále. Osm průběhů není odhad pravděpodobnosti ani osm
sezon.

## Uložení návrhu W9 a obnova ze SQLite

Po dvou průchodech beze změny databáze spustí tentýž dlouhý test ještě
dva samostatné procesy. Každý dostane jen cestu k databázi a svou úlohu.
[Uložení a přepočet](../../tests/support/synthetic_squash_projection.py)
používají pro všechny varianty stejný výchozí stav ve W8.

1. První proces přepočítá všechny varianty a předloží jediný částečný
   dokument Calendar `sample_spring_w9_review` v1. Odkazuje na edici,
   návrh losů z W7 a samostatný doplněk bodování kvalifikace. Obsahuje
   kontrolní pořadí a osm oddělených sad výsledků, seedů, počtů výměn,
   bodů, pořadí a návrhů obsazení. Úplné záznamy výměn kryjí otisky
   zápasů. Do balíčku se nekopírují.
2. Admin Preview musí vyhodnotit jediný přírůstek a všechny odkazy.
   Chybný otisk neprojde. Confirm vytvoří pracovní verzi. Teprve Save
   přidá jednu revizi a uchová dřívější balíčky i sportovní stav.
   Opakované potvrzení nesmí přidat další revizi.
3. Po restartu určí čtečka původní revizi W8 z přímého rodiče v historii
   větve. Ověří podpisy uložených vstupů a přehraje návrhy W4 až W7.
   Znovu vypočítá všechny zápasy s opačným pořadím semifinále. Kontroluje
   celý dokument včetně původu. Záměna revize i změna jediného bodu
   v kopii musí selhat i při nezměněném souhrnném otisku variant.
4. Výpis SQLite musí být po kontrole stejný. Před uložením a po restartu
   musí zůstat oficiální pořadí ve Vieweru shodné, nativní Tour ve W8
   se součtem 480 bodů a Preview přechodu do W9 musí vrátit HTTP 409
   s důvodem `edition_not_terminal:sample-spring-01`.

Dokument slouží k porovnání variant uvnitř testovacího Runu. Žádná
varianta nemůže nahradit chybějící potvrzený výsledek edice. Zůstává
otevřená vazba živých přihlášek a losu na dřívější publikaci W5.

[První ověření na d9d9c7a0](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49010220987/job/150747319515)
prošlo za 418,40 s včetně přípravy. JSON dokumentu před uložením
i po restartu měl 100 477 bajtů a stejný otisk. Jde o velikost samotného
dokumentu. V osmi variantách bylo celkem 32 zápasů a 1 702 výměn.
U variant 2 a 4 si dva hráči vyměnili místa mezi přímým postupem do Main
a kvalifikací. V ostatních se složení nezměnilo. Oba náhledy přechodu
skončily očekávaným odmítnutím kvůli nedokončené edici.

## Zápis přihlášek do SQLite v transakci s návratem změn

[Kontrola úložiště](../../tests/support/synthetic_squash_submission_probe.py)
probíhá vždy po restartu v původním týdnu rozhodnutí a před přechodem dál.
Čte podepsanou revizi před importem návrhu a porovná životní cyklus a Tour
s aktuální uloženou revizí. Znovu ověří zveřejnění turnaje, otevřené okno,
hráče a jejich dřívější vstup mezi profesionály podle v87. Jakmile je
k dispozici pořadí W5, porovná je s přesnou publikací.

Pro každou dávku se nad stejným stavem zkoušejí dvě oddělené transakce.

| Cesta v [úložišti](../../src/beta_engine/infrastructure/db/tournament_application_submissions.py) | Ověřovaná vlastnost |
| --- | --- |
| `record_valid_application_submission_batch` | Zda vzniká i záznam prvního vstupu z přihlášky, pokud hráč takový záznam nemá. Již existující záznam musí zůstat přesně stejný. |
| `TournamentApplicationSubmissionStore.append` | Zda lze uložit samotné přihlášky v obráceném pořadí, načíst je v kanonickém pořadí a stejný zápis zopakovat bez změny záznamů o vstupu. |

U obou cest test načte řádky z databáze a použije produkční zápis a čtení
komponenty přihlášek nad dočasným objektem v paměti. Otisky načtených
dávek W4, W5 a W6 předá pouze rodičovskému procesu, který je porovná
s nezávislou obnovou návrhů pro los ve W7 i po další publikaci ve W8.
V obou pozdějších týdnech test odmítne pokus znovu zapsat přihlášky
ještě před otevřením zapisovací transakce.

Samotná tabulka přihlášek nemůže nahradit příkaz v historii Tour.
[Kontrola Tour](../../src/beta_engine/application/calendar_tour_service.py)
musí stav s přihláškami navíc v obou případech odmítnout. Transakce
se vždy vrátí zpět. Po každém pokusu se ověří shoda celého výpisu SQLite.
Záznam vstupu z přihlášky je jiný údaj než skutečný týden Turn Pro.
Ani jedna zkouška nemění členství, oficiální přihlášky nebo uložené revize.

Tři kratší kontroly záměrně vyvolají konflikt druhého člena dávky.
Jde o změněný obsah pod stejným ID, pozdější uložený vstup a jiné
rozhodnutí ve stejném slotu. Už uvnitř transakce musí být ověřitelné,
že se neuložil ani první člen nebo jeho záznam vstupu.

## Přihlášky ve třech týdnech přes testovací Admin

[Scénář live](../../tests/api/test_synthetic_squash_live.py) používá jiný
dočasný Run než zkouška vracení transakcí. Příkaz `sample-submit-window`
existuje pouze na dvou [testovacích trasách](../../tests/support/synthetic_squash_live.py)
přidaných k místnímu serveru v prvních třech procesech. Běžný Admin
`submit` ve všech třech termínech stále vrací 409. Žádná úprava
produkčních tras, typů balíčků, schématu SQLite ani dat Real World.

```sh
python -m pytest -s -ra tests/api/test_synthetic_squash_live.py
```

| Proces | Operace v samostatném testovacím Runu |
| --- | --- |
| 1 | Import a Save kalendáře, šest vygenerovaných hráčů, ohlášení W3, dvě přihlášky do Main ve W4 bez znalosti bodů z W4. |
| 2 | Obnova W4. Po kontrolním turnaji W4 další tři přihlášky do Main ve W5. Stejný příkaz připne právě vydaný žebříček. |
| 3 | Obnova W5. Odmítnutí opakované přihlášky hráče Main. Jedna přihláška do kvalifikace ve W6. |
| 4 | Běžný server bez doplněných tras. Obnova W6 a kontrola uzávěrky. Ve W7 výpočet obsazení i losu, odehrání druhého kontrolního turnaje a přechod do W8. |
| 5 | Běžný server nad stejným souborem. Po publikaci W8 opětovné sestavení obsazení a losu z W5 bez zápisu. |

Testovací služba odvozuje termíny ze Saved balíčku, kontroluje oznámení,
hráče a jejich Turn Pro k datu dané přihlášky. Přijímá jeden celý slot
na týden. Výběr hráčů dělá test. Nejde o rozhodování AI ani o pravidla PSA.
Pro každou dávku používá kontrolu Preview, transakci Execute, potvrzenku
a kontrolu výsledné Tour z `CalendarTourService`. Ve stejné transakci
přidá řádky v2 do úložiště přihlášek a příslušné edice. Nevytváří
další první vstup na Tour. Po chybě vložené až za zápis Tour se musí
shodovat celý výpis SQLite. Po úspěchu zůstává Viewer až do běžného
ručního Save stejný. Opakování potvrzeného požadavku nesmí měnit stav.

[Kontrola historie](../../tests/support/synthetic_squash_live_replay.py)
projde uložené revize. Z rodiče každého příkazu znovu sestaví náhled
a porovná otisk, dávku, výsledek, celý následující stav Tour, balíčky,
životní cyklus a záznamy o vstupu. Přihlášky v edici musí souhlasit
s komponentou Save a živou tabulkou SQLite. Kontrolu významu testovacího
příkazu provádí test. Běžný engine zná jeho uložené komponenty.

**Další překážka** nastává u schválení pole. Validátor uložené
`CalendarEditionAuthority` vyžaduje žebříček z týdne hry W8.
Vazbu na W5 s připojeným polem odmítne. Nativní kapacita edice navíc
neobsahuje postupové místo z kvalifikace. Tři přímá místa, dva hráči
v kvalifikaci, jeden pod čarou a los s Q1 proto zůstávají výpočtem
v paměti. Test pro tuto edici neukládá los, výsledky ani body.

### Náhled běžného schválení

Na stejných šesti přihláškách test posílá pouze `approve` Preview.
Ve W7 očekává odmítnutí kvůli týdnu hry. Ve W8 porovná celou odpověď
`approved_field` se samostatným výpočtem pro W8 a nativní kapacitu.
K oddělení obou vlivů opakuje výběr se stejnými řádky pro každou kombinaci
žebříčku W5 nebo W8 a kapacity kalendáře nebo nativní edice. Všech šest
hráčů má pořadí, takže výsledek nezávisí na řešení shod u nezařazených.
Řádky `SAMPLE_APPROVAL` obsahují pozice ve W5 ve třech skupinách
(Main, kvalifikace, pod čarou). Uložené přihlášky ani žebříček se
po těchto náhledech nesmějí změnit.

[Výsledek čtyř variant](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49018331514/job/150773768390)
se vztahuje pouze k tomuto syntetickému obsazení. V tabulce jsou čísla
hráčů podle W5, nikoli počty míst.

| Zdroj kapacity | Žebříček | Přímo v Main | Kvalifikace | Pod čarou |
| --- | --- | --- | --- | --- |
| Kalendář | W5 | 2, 3, 4 | 1, 5 | 6 |
| Nativní edice | W5 | 2, 3, 4, 5 | nikdo | 1, 6 |
| Kalendář | W8 | 2, 3, 4 | 1, 5 | 6 |
| Nativní edice, běžný Preview | W8 | 2, 3, 4, 5 | nikdo | 1, 6 |

Hráč č. 1 se přihlásil jen v kvalifikačním termínu. Bez kvalifikace
nemá kudy postoupit. Hráč č. 5 má přihlášku do Main a získal by čtvrté
přímé místo. Rozdíl ve výběru v této zkoušce vysvětluje kapacita.
Ke změně žebříčku v běžném náhledu skutečně došlo, jak dokládá jiný
otisk zdrojové publikace. Shoda jmen při stejné kapacitě proto sama
o sobě nestačí jako kontrola správnosti výběru.
