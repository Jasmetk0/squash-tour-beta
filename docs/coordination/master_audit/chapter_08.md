# §8 · Ukládání a ochrana neuložené práce

[Metodika](README.md) · [Index](chapter_index.md) · [Registr](source_registry.md) · [M 1431-L1487](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1431-L1487) · 23. 12. 2026

**Inventarizováno N = 87, účinné E = 73.** Audit B 73/73, C 73/73. Ověřená shoda B 2/73, C 2/73. Celý text této kapitoly v90 včetně výjimek a otázek. Počet požadavků celého produktu zůstává neznámý.

| Stav | B | C |
|---|---:|---:|
| IMPLEMENTED & VERIFIED | 2 | 2 |
| IMPLEMENTED | 13 | 12 |
| PARTIAL | 40 | 38 |
| INCORRECT | 0 | 5 |
| NOT IMPLEMENTED | 18 | 16 |
| UNDECIDED | 14 | 14 |
| SUPERSEDED | 0 | 0 |
| NOT YET AUDITED | 0 | 0 |

B = buuk [fa4cd02dc5227768f75b3d12d3501a40ded30a68](https://github.com/Jasmetk0/squash-tour-beta/commit/fa4cd02dc5227768f75b3d12d3501a40ded30a68). C = kandidát [ae7f73098186bfb709db4db2ce9c1b5c27e51ef3](https://github.com/Jasmetk0/squash-tour-beta/commit/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3). M = řádky shodného Masteru. Každá položka platí pro produkt obecně, pokud v oddílu nebo řádku není užší vymezení. Příklady jsou kontrolní případy příslušného pravidla. Otevřené technické volby a provizorní směry jsou UNDECIDED. Přesun schválené funkce na později ji ponechává v E. Ø značí chybějící přímý důkaz nebo nepřiřazený PR. Nehodnocené PR jsou NOT YET AUDITED. Klíče T označují společné testy spuštěné zvlášť na B i C, G pouze C. Pokud je důkaz společný, každý pin stojí na vlastním běhu nebo vlastním čtení zdroje. Jednotlivá selhání nebo rozpory platí pro pojmenovanou cestu.

**Rozsah** · Výsledky T se týkají existujících cest. Nové kariéry mají podle D05 z registru používat nativní Gen II. Převzetí těchto cest do nového Adminu nelze předpokládat. G označuje samostatný nativní důkaz.

**Výsledek pro uživatele** · Ruční Save má funkční cesty a kontrolu vybraných selhání. Na C v Managed Tour jde z tlačítka rovnou zápis. Kontrola simulačního příkazu probíhá dříve. Po pádu Admin na C otevřel obnovenou práci a nahlásil ji. Volbu mezi obnovením, pouhým prohlédnutím a zahozením tato cesta nedává.

[Důkazy](#důkazy) · [Nálezy](#nálezy) · [Společné testy](chapter_07.md#testy) · [Další PR](chapter_07.md#další-pr-a-měřítko). R, V, J, Z a T01–25, G1–5 odkazují na [§7](chapter_07.md#důkazy). §1/T1 a §1/G2–3 na [§1](chapter_01.md#důkazy). R76, R82, R89 jsou samostatné revize PR v §7. R86 níže.

## 8.1 · Ruční ukládání

[M 1433-L1457](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1433-L1457). Rozhodnuto. M1437 a M1455 invarianty, M1443 první verze a PAQ-014 [M 5913](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5913), M1447 princip. M1445 přepnutí po Save má již MA-07-0048–51 a PAQ-016 [M 5915](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5915). PAQ-015 [M 5914](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5914) ponechává otevřené vymezení balíčků. [M 6409](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6409) aktualizuje dřívější [M 6228](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6228). [M 6422](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6422) přesouvá pokročilý výběr do dalších verzí. Retence kandidátů je zvláštní výjimka MA-07-0225–32.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-08-0001 | 1435 | Poskytnout ruční tlačítko Uložit | IMPLEMENTED | IMPLEMENTED | S T07 T16 G1 | Ø |
| MA-08-0002 | 1437 | Při vzniku Runu atomicky založit první Saved Revision | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T01–02 §1/G3 | Ø |
| MA-08-0003 | 1437 | V téže operaci vytvořit čistý Working Draft | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T01–02 §1/G3 | Ø |
| MA-08-0004 | 1437 | Omezit bootstrap výjimku jen na vznik Runu | PARTIAL | PARTIAL | R08SAVE R ≠ všechny vstupy | Ø |
| MA-08-0005 | 1437 | Pozdější změny stavu ponechat do výslovného Save v draftu | PARTIAL | PARTIAL | T07 T16 T25 T29 G1 | Ø |
| MA-08-0006 | 1437 | Pozdější ruční editace do výslovného Save v draftu | PARTIAL | PARTIAL | T07 T16 T25 T29 G1 | Ø |
| MA-08-0007 | 1437,1439 | Neuložit automaticky ani dokončenou simulaci | PARTIAL | PARTIAL | §1/T1 T25 G2 G5 | Ø |
| MA-08-0008 | 1437,1439 | Její výsledky vést jako změny až do ručního Save | PARTIAL | PARTIAL | §1/T1 T25 G2 G5 | Ø |
| MA-08-0009 | 1441,1443 | Výchozí Viewer čte pouze poslední uložený stav i při další simulaci | PARTIAL | PARTIAL | V T08 T25–28 G5 | Ø |
| MA-08-0010 | 1441 | Nezobrazit neuložené změny | PARTIAL | PARTIAL | V T07–08 T25–28 G5 §1/G2 | Ø |
| MA-08-0011 | 1441 | Nezobrazit neuložené výsledky simulace | PARTIAL | PARTIAL | V T07–08 T25–28 G5 §1/G2 | Ø |
| MA-08-0012 | 1443 | Spustit validní simulaci i z neuloženého draftu aktivní větve | PARTIAL | PARTIAL | D T25 T30 | Ø |
| MA-08-0013 | 1443 | Výsledky takové simulace ponechat v témže draftu | PARTIAL | PARTIAL | D T25 T30 | Ø |
| MA-08-0014 | 1443 | Při zahození draftu zahodit všechny simulované následky jeho neuložených vstupů | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SAVE | Ø |
| MA-08-0015 | 1445 | Save vybrané větve zpřístupní uložený stav Vieweru automaticky | PARTIAL | PARTIAL | V T08 T25 T28 G5 | Ø |
| MA-08-0016 | 1445 | Nevyžadovat zvláštní Publikovat | PARTIAL | PARTIAL | V T08 T25 T28 G5 | Ø |
| MA-08-0017 | 1447 | Trvale dostupné SAVE v Adminu | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SAVE S ≠ globální dostupnost | Ø |
| MA-08-0018 | 1447 | Bez změn tlačítko deaktivovat | IMPLEMENTED | IMPLEMENTED | S T07 T16 T29 G1 | Ø |
| MA-08-0019 | 1447 | Při změnách v povoleném stavu aktivovat | IMPLEMENTED | IMPLEMENTED | S T07 T16 T29 G1 | Ø |
| MA-08-0020 | 1447 | Při změnách tlačítko zvýraznit | PARTIAL | PARTIAL | R08SAVE | Ø |
| MA-08-0021 | 1447 | Po kliknutí nejprve ukázat krátký srozumitelný diff | PARTIAL | INCORRECT | R08SAVE S | Ø |
| MA-08-0022 | 1447 | Vytvořit Saved Revision až po potvrzení uživatele | PARTIAL | INCORRECT | S T07 T16 T29 G1 | Ø |
| MA-08-0023 | 1447 | Po potvrzení vytvořit auditní událost | PARTIAL | PARTIAL | A T07 T10 T11 | Ø |
| MA-08-0024 | 1447 | Určit vizuální styl | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0025 | 1447 | Určit polohu tlačítka | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0026 | 1447 | Určit animaci | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0027 | 1449 | Výchozí Save zahrne všechny společně bezpečně zapisovatelné změny aktuální relace | PARTIAL | PARTIAL | A T07 T25 G1 | R76 |
| MA-08-0028 | 1451 | Umožnit výběr celých srozumitelných logických balíčků | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL A T16 ≠ výběr | Ø |
| MA-08-0029 | 1451 | Nedovolit vybírat jednotlivé interní řádky DB | PARTIAL | PARTIAL | R08SEL A T16 ≠ výběr | Ø |
| MA-08-0030 | 1451 | Předem ukázat obsah balíčku | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL A T16 ≠ výběr | Ø |
| MA-08-0031 | 1451 | Předem ukázat dopad balíčku | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL A T16 ≠ výběr | Ø |
| MA-08-0032 | 1453 | Nutnou neuloženou závislost automaticky přidat, nebo přesně vysvětlit neoddělitelnost | PARTIAL | PARTIAL | R08SEL | Ø |
| MA-08-0033 | 1453 | Zakázat nevalidní částečný Save | PARTIAL | PARTIAL | R08SEL | Ø |
| MA-08-0034 | 1453 | Nevybrané změny zachovat v neuloženém draftu | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL | Ø |
| MA-08-0035 | 1455 | Červená chyba v zamýšleném celku blokuje běžný Save | PARTIAL | PARTIAL | A T09 T29 | Ø |
| MA-08-0036 | 1455 | Výběrově povolit nezávislý validní balíček i při červené chybě jinde | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL | Ø |
| MA-08-0037 | 1455 | Vadný balíček ponechat neuložený | PARTIAL | PARTIAL | R08SEL | Ø |
| MA-08-0038 | 1455 | Vše závislé na vadném balíčku ponechat neuložené | PARTIAL | PARTIAL | R08SEL | Ø |
| MA-08-0039 | 1455 | Zabránit obejití červené chyby rozdělením práce | PARTIAL | PARTIAL | R08SEL | Ø |
| MA-08-0040 | 1455 | Neblokovat bez důvodu prokazatelně nezávislou platnou práci | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL | Ø |
| MA-08-0041 | 1457 | Potvrzený úplný Save je atomický | PARTIAL | PARTIAL | A T07 T10–11 T25 T29 G2 G4 | R76 |
| MA-08-0042 | 1457 | Vytvoří jedinou obnovitelnou verzi uloženého rozsahu | PARTIAL | PARTIAL | A T07 T10–11 T25 T29 G2 G4 | R76 |
| MA-08-0043 | 1457 | Zaznamená odpovídající auditní událost přesně pro uložený rozsah | PARTIAL | PARTIAL | A T07 T10–11 T25 T29 G2 G4 | R76 |
| MA-08-0044 | 1457 | Potvrzený výběrový Save je atomický | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL T16 ≠ výběr | Ø |
| MA-08-0045 | 1457 | Výběrový Save vytvoří jedinou obnovitelnou verzi uložené části | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL T16 ≠ výběr | Ø |
| MA-08-0046 | 1457 | Výběrový Save zaznamená auditní událost jen pro skutečně uloženou část | NOT IMPLEMENTED | NOT IMPLEMENTED | R08SEL T16 ≠ výběr | Ø |

## 8.2 · Varování při odchodu

[M 1459-L1477](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1459-L1477). Rozhodnuto, M1463–65 jsou výslovné příklady možností. Potvrzení odchodu a vymazání draftu jsou různé akce. M1477 a PAQ-019 [M 5918](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5918) odkládají konkrétní parametry. Zobrazení uloženého stavu viz MA-07-0051–52 a MA-01-0026–27.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-08-0047 | 1461 | S neuloženými změnami varovat při odchodu | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-08-0048 | 1461 | Varovat při přepnutí Runu | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-08-0049 | 1461 | Varovat při změně kontextu | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-08-0050 | 1461 | Varovat při zavření stránky | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-08-0051 | 1463 | Příklad volby · uložit a pokračovat přímo z výzvy | NOT IMPLEMENTED | NOT IMPLEMENTED | R08NAV N ≠ přímý Save | Ø |
| MA-08-0052 | 1464 | Příklad volby · odejít bez uložení | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-08-0053 | 1465 | Příklad volby · zůstat na stránce | IMPLEMENTED | IMPLEMENTED | N | Ø |
| MA-08-0054 | 1467 | Po pádu automaticky zachovat neuloženou práci | PARTIAL | PARTIAL | R08REC K G2 G3 | R86 |
| MA-08-0055 | 1467 | Po nechtěném zavření automaticky zachovat neuloženou práci | PARTIAL | PARTIAL | R08REC K G2 G3 | R86 |
| MA-08-0056 | 1467 | Recovery Draft oddělit jako dočasný stav | PARTIAL | PARTIAL | R08REC K V G2 G3 G5 | R86 |
| MA-08-0057 | 1467 | Nevydávat jej za uložení Runu | PARTIAL | PARTIAL | R08REC K V G2 G3 G5 | R86 |
| MA-08-0058 | 1467 | Nepřepsat poslední uložený stav | PARTIAL | PARTIAL | R08REC K V G2 G3 G5 | R86 |
| MA-08-0059 | 1467 | Nezveřejnit automaticky do Vieweru | PARTIAL | PARTIAL | R08REC K V G2 G3 G5 | R86 |
| MA-08-0060 | 1469,1471 | Při dalším spuštění nabídnout volbu obnovy práce jako neuložené | PARTIAL | INCORRECT | R08REC K G3 | R86 |
| MA-08-0061 | 1469,1472 | Před obnovou nabídnout samostatný read-only náhled | NOT IMPLEMENTED | INCORRECT | R08REC K G3 | R86 |
| MA-08-0062 | 1469,1473 | Nabídnout vědomé zahození Recovery Draftu | NOT IMPLEMENTED | INCORRECT | R08REC K G3 | R86 |
| MA-08-0063 | 1475 | Pouhá přítomnost recovery dat nezmění kanonický stav Runu | IMPLEMENTED | PARTIAL | K G2 G3 | R86 R89 |
| MA-08-0064 | 1475 | Viewer za přítomnosti recovery dat dál čte poslední skutečně uložený stav | IMPLEMENTED | IMPLEMENTED | K V G5 | R89 |
| MA-08-0065 | 1477 | Určit dobu uchování Recovery Draftů | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0066 | 1477 | Určit velikostní omezení | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0067 | 1477 | Určit postup při více pádech | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0068 | 1477 | Určit vztah k novější pracovní relaci | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0069 | 1477 | Určit technické spojení s dočasnými Candidate Branches | UNDECIDED | UNDECIDED | M | Ø |

## 8.3 · Undo potvrzených neuložených změn

[M 1479-L1487](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1479-L1487). Rozhodnuto. M1485 vymezuje hranici záruk, chybějící nekonečná historie sama není vada. Dlouhodobé mechanismy viz MA-07-0233–46 a 0088. Otevřené parametry souvisejí s PAQ-019.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-08-0070 | 1481 | Potvrzenou hromadnou operaci držet až do Save jako jediný krok Undo | NOT IMPLEMENTED | NOT IMPLEMENTED | R08UNDO U ≠ uložitelný krok | Ø |
| MA-08-0071 | 1481 | Příklad · více Tournament Editions vrátit najednou bez jednotlivých oprav | NOT IMPLEMENTED | NOT IMPLEMENTED | R08UNDO U ≠ uložitelný krok | Ø |
| MA-08-0072 | 1483 | Vícekrokové Undo v aktuální pracovní relaci | NOT IMPLEMENTED | NOT IMPLEMENTED | R08UNDO U | Ø |
| MA-08-0073 | 1483 | Vícekrokové Redo v aktuální pracovní relaci | NOT IMPLEMENTED | NOT IMPLEMENTED | R08UNDO U | Ø |
| MA-08-0074 | 1483 | Vrátit jednotlivé rozpracované editace | PARTIAL | PARTIAL | R08UNDO U | Ø |
| MA-08-0075 | 1483 | Vrátit rozpracované operace | PARTIAL | PARTIAL | R08UNDO U | Ø |
| MA-08-0076 | 1483 | Oddělit relaci Undo od trvalé historie Runu | PARTIAL | PARTIAL | R08UNDO U | Ø |
| MA-08-0077 | 1485 | Po ukončení relace není zaručeno neomezené Ctrl+Z | IMPLEMENTED | IMPLEMENTED | R08UNDO U | Ø |
| MA-08-0078 | 1485 | Po návratu na starší stav není zaručeno neomezené Ctrl+Z | IMPLEMENTED | IMPLEMENTED | R08UNDO U | Ø |
| MA-08-0079 | 1485 | Dlouhodobý návrat přes verze a checkpointy | PARTIAL | PARTIAL | J Z T11 T15 T17 T25 G4 | Ø |
| MA-08-0080 | 1485 | Prohlížení starší historie přes uložené body | PARTIAL | PARTIAL | J Z T11 T15 T17 T25 G4 | Ø |
| MA-08-0081 | 1485 | Dlouhodobá obnova přes verze a checkpointy | PARTIAL | PARTIAL | J Z T11 T15 T17 T25 G4 | Ø |
| MA-08-0082 | 1487 | Určit počet kroků v relaci | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0083 | 1487 | Určit dobu jejich retence | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0084 | 1487 | Navrhnout klávesové zkratky | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0085 | 1487 | Rozhodnout slučování rychlých editací | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0086 | 1487 | Určit chování Undo při částečném Save | UNDECIDED | UNDECIDED | M | Ø |
| MA-08-0087 | 1487 | Určit chování Redo při částečném Save | UNDECIDED | UNDECIDED | M | Ø |

## Důkazy

**Vazby na historické implementace.** [M 6651-L6667](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6651-L6667) IMP-002 souvisí s 0002–03. [M 6689-L6706](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6689-L6706) IMP-004 vymezuje první cyklus Viewer Draft a Save pro 0005, 0015–16, 0022–23, 0041–43. [M 6725-L6760](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6725-L6760) IMP-006/007 dokládá původ dlouhodobého návratu v 0079–81. [M 5785-L5787](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5785-L5787) rozlišuje potvrzený diff a obnovu od otevřených parametrů retence a výběrového ukládání.

**S · Ruční Save v Adminu.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RankingSavePanel.tsx#L12-L31) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RankingSavePanel.tsx#L12-L31) otevírá kontrolu před zápisem, při `can_save=false` blokuje tlačítko, po chybě obnoví náhled. T16 ověřil 201 a odmítnutí starého opakování. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunCalendarPopulationControls.tsx#L87-L108) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunCalendarPopulationControls.tsx#L87-L108) vyžaduje potvrzení před uložením populace. Na C [C 430-L442](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedTourCareer.tsx#L430-L442) vypíná Save pro uložený stav i probíhající kontrolu. Po neuloženém příkazu [C 257-L272](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedTourCareer.tsx#L257-L272) volá [saveManagedTour](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/api/gen2ManagedTour.ts#L188-L205) s verzí draftu, otiskem a snapshotem. Kontroluje přijatého rodiče i nové načtení HEAD. Mezi kliknutím a POST /save není samostatný diff ani potvrzení. Jde o staticky sledovanou cestu spolu s HTTP chováním G1/G3/G5, bez nového klikání v prohlížeči. Samostatné potvrzení patří příkazu. Rozsah ostatních Admin obrazovek je třeba ověřit po jedné.

**A · Rozsah a selhání.** `RunWorkingDraftService.save` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_working_draft_service.py#L74-L159) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_working_draft_service.py#L74-L159) při nezměněném označení Vieweru vyhodnotí Package, Tournament Lab a Health. Více než jedna změněná komponenta v této trojici vede k odmítnutí. Neověřuje se tak bezpečná oddělitelnost všech závislostí uživatelské relace. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_working_draft_service.py#L162-L190) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_working_draft_service.py#L162-L190) a T16 ukládají přípravu rankingu zvlášť. Chybí důkaz výběru balíčků z jednoho draftu a zachování zbytku, například kategorie se sezonní vazbou podle PAQ-015. T07 vytvoří jednu revizi s auditním ID, T09 odmítne archivovaný cíl, T10 vrací zápis po selhání auditu. T29 ověřil rollback při odmítnuté finální validaci. Z těchto chyb nelze vyvodit chování celého katalogu červených stavů v UI.

**A · Gen II.** `L5Runtime.save` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/runtime_l5.py#L1307-L1365) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L1965-L2035) hlídá očekávaný HEAD a konec žurnálu. V jedné transakci ukládá revizi, posouvá větev a odstraňuje zpracovaný draft. Seznam kroků nepovažujeme automaticky za samostatnou auditní událost. G2 přímo na [ManualRuntime.save](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L570-L595) omezil počet stránek SQLite na aktuální velikost. Po `SQLITE_FULL` zůstal stejný pohled i počty řádků. Po [opětovném otevření](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L490-L504) se získal stejný výsledek téhož příkazu, další Save změnil HEAD, audit 3 kroky, `integrity_check=ok`. Jde o test kapacity spojení na C, bez důkazu fyzického výpadku disku či chování všech větví.

**D · Simulace nad rozpracovaným stavem.** T25 provedl submit, approve a draw před společným Save. T30 spouští druhý next-slot po neuloženém prvním slotu a ukládá až potom. Kontroluje přesnou odpověď opakovaného příkazu, odlišný seed pod stejným ID 409, shodu s úplnou kontrolou a stav po restartu. Jde o přesně vymezený scénář W52. Na C [C 188-L215](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedTourCareer.tsx#L188-L215) váže část akcí včetně potvrzení výsledku a přechodu týdne na uložený stav. Povolení hraní závisí na dalším slotu, jeho konfliktech a rozsahu edice. §1/G3 má ruční zápas až po uložení soupisky. Další důkaz vyžaduje zahrát z platné ruční změny, draft zahodit a ověřit nepřítomnost všech jeho důsledků včetně bodů.

**V · Viewer.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L7464-L7498) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L7472-L7506) načítá v transakci uložený HEAD větve označené v Runu, na C také viz §7/V pro nativní čtení. T26 a tři případy T27 odmítly čtení `/viewer/runs/{run_id}/official-context` při porušení integrity revize nebo rankingu, simulace či wild cards, vždy 409. T28 ověřil shodu zveřejněného pole účastníků po novém spuštění. G5 na C ověřil, že rozpracované potvrzení nechalo GET `edition-scores` beze změny. Až explicitní Save změnil `confirmed`. Po restartu odpovídalo šest řádků skóre uloženým detailům Adminu, dřívější revize dále vracela původní stav. Ranking W10 se shodoval přesně a kontrola uložených bajtů po čtení prošla. Tím se neověřuje průběžné překreslení už otevřené záložky. Úmyslná volba starší uložené verze není únik draftu.

**N · Navigace, statická kontrola.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/Layout.tsx#L19-L26) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/Layout.tsx#L19-L26) připojí ochranu v kontextu Admin Runu. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunNavigationSafeguard.tsx#L77-L185) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunNavigationSafeguard.tsx#L77-L188) sleduje editované hodnoty a serverový draft, po Save mění výchozí hodnoty, při odchodu z dokumentu registruje `beforeunload`. C navíc sleduje `data-gen2-draft` z [ActiveTour](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ActiveTour.tsx#L93). [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/navigation/AdminTransitionBlocker.tsx#L14-L64) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/navigation/AdminTransitionBlocker.tsx#L14-L64) hlídá navigaci včetně změny cesty. Výjimky zahrnují shodnou adresu, pouhou změnu čtenářských filtrů a schválený přechod. `window.confirm` vede k reset nebo proceed, bez společné volby Save a pokračování. M1463 je příklad. Neověřeno pro všechny editory, systémové vypnutí ani potlačené dialogy prohlížeče.

**K · Obnova.** `_journal` a `_recover_draft` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/runtime_l5.py#L1231-L1278) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L1886-L1934) zapisují zvlášť `l5_drafts`, při otevření s obnovou [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/runtime_l5.py#L355-L358) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L403-L406) kontrolují řetězec a znovu provádějí příkazy. G3 na C ukončil skutečný proces Managed s neuloženým přechodem W2. Další GET měl stejný otisk Tour, `saved=false`, původní HEAD a `verified_working_draft` o jedné položce. Po Save oznámení zmizelo. Po dalším přechodu a Save Replay bez kotvy ověřil dva kroky. [C 342-L347](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedTourCareer.tsx#L342-L347) zobrazuje stav po obnově nebo varování. [Ochrana zápisu](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L1452-L1463) odmítá neověřený draft. Pozorováno stejné sestavení a jeden příkaz po pádu, bez ověření neodeslaných formulářů, více pádů či výměny enginu. Pro samostatné zavření je dílčím důkazem G2 opětovné otevření SQLite, bez simulace odchodu celého GUI.

**U · Vrácení úprav.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSetupPanel.tsx#L405-L418) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L405-L418) uchová jediný předchozí náhled. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSetupPanel.tsx#L1126-L1142) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L1126-L1142) ověřuje otisk a verzi draftu a po návratu krok zruší. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/labAuthoring/LabScenarioAuthoring.tsx#L664-L730) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/labAuthoring/LabScenarioAuthoring.tsx#L664-L730) má jednu lokální opravu formuláře. Ani jeden případ nedokládá vrácení potvrzeného hromadného zápisu několika edic v draftu, více kroků nebo Redo. Pro M1481–85 otestovat dvě potvrzené dávky, další editaci, Undo dvakrát, Redo a návrat na starou verzi. Samotná omezenost těchto dvou editorů nestačí k závěru o celé aplikaci.

### Dodatečné testy §8

Stejná prostředí a příkaz jako u [společných testů](chapter_07.md#testy). T26–29 po 6/6 na obou pinech, T27 má tři varianty. T30 používá jen parametr `[False]` pro `inspection`, 1/1 na obou. T29 vynucuje chybu validační funkce bez změny uloženého zdroje. T30 porovnává dvě izolované kopie se stabilizovanými ID. Všechny výsledky platí pro lokální běhy, žádná nová Actions.

| Klíč | Pytest node | Zdroj |
|---|---|---|
| T26 | `tests/api/test_viewer_saved_revision_boundary_api.py::test_viewer_saved_revision_integrity_fails_closed` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_saved_revision_boundary_api.py#L85) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_saved_revision_boundary_api.py#L85) |
| T27 | `tests/api/test_viewer_saved_revision_boundary_api.py::test_viewer_component_corruption_fails_closed_without_live_fallback` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_saved_revision_boundary_api.py#L178) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_saved_revision_boundary_api.py#L178) |
| T28 | `tests/api/test_viewer_saved_revision_boundary_api.py::test_saved_sporting_projection_survives_api_process_reopen` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_saved_revision_boundary_api.py#L232) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_saved_revision_boundary_api.py#L232) |
| T29 | `tests/api/test_calendar_tour_save_fast_path.py::test_native_tour_save_validates_once_before_commit_and_rolls_back_on_error` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_tour_save_fast_path.py#L24) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_tour_save_fast_path.py#L24) |
| T30 | `tests/api/test_calendar_tour_appended_slot_verification.py::test_appended_slots_equal_the_full_postwrite_context_and_survive_restart[False]` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_tour_appended_slot_verification.py#L124) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_tour_appended_slot_verification.py#L124) |

## Samostatné důkazy a provoz

**R86 · [#2386](https://github.com/Jasmetk0/squash-tour-beta/pull/2386) · [624afd21b16f9e49d8d7bb0d870b6df7a357800e](https://github.com/Jasmetk0/squash-tour-beta/commit/624afd21b16f9e49d8d7bb0d870b6df7a357800e) · NOT YET AUDITED pro novou klasifikaci vlastního stromu PR.** [Nálezy 3–4](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L198-L220) popisují experiment se změnou enginu na jiném základu [84ddcd2d766e9634f12069e62759d7a99fd499e5](https://github.com/Jasmetk0/squash-tour-beta/commit/84ddcd2d766e9634f12069e62759d7a99fd499e5). Na B i C vlastní statická kontrola K potvrzuje u L5 uložení jmen komponent přes `sorted(digests)` a příkazu, bez porovnání původního výsledného otisku posledního kroku při obnově. G3 ověřil stejnou verzi. Dopad při změně verze nebyl znovu měřen. Kód C pro odmítnutý žurnál má zvláštní ochranu, proto nelze bez průchodu tvrdit shodné zablokování všech cest.

**Měřítko · 0027, 0041–46, 0054–64.** Viz [revize R76, R82 a R89](chapter_07.md#další-pr-a-měřítko), [FIND-01-001](chapter_01.md#zjištění) a MA-01-0016. R76 měřil krátké držení verzí před Save, R82 sleduje determinismus. R89 řeší fyzickou nedotčenost Windows DB a WAL při auditu, pouze na vlastním headu. Na C po 10 516 zápasech uvedeného běhu překročil následný úplný Replay 8 GiB. Ani úspěšný Save, ani shoda drobného Replay v G3 nepokrývají náklady obnovy celé kariéry. Při dalším měření zachovat kompletní historii a původní režim běhu, měřit zvlášť velikost žurnálu, Save, otevření, obnovu a úplný Replay.

## Nálezy

- **FIND-08-001 · P1 · 0021–22 · UX Admin.** V Managed Tour na C kliknutí přímo uloží práci bez samostatného souhrnu a následného potvrzení, viz S. Uživatel nemá poslední příležitost posoudit souhrnný rozsah všech příkazů v draftu. Po Save klient kontroluje novou revizi, což řeší jinou hranici.
- **FIND-08-002 · P1 · 0060–62 · UX Admin a ARCH.** G3 a K na C otevírají obnovený pracovní stav už prvním čtením. V této cestě hlášení následuje po obnově. Předem chybí možnost rozhodnout mezi třemi variantami M1471–73. Uživatel stále musí výslovně uložit. Neprokázalo se přepsání uložené verze. Na B je čitelný interní mechanismus K, ekvivalentní uživatelská cesta po restartu nebyla ověřena.
- **UX Viewer · 0009–11, 0015–16, 0059, 0064.** T26–28 a G5 ukazují chování při poškozeném podkladu, po novém spuštění a po uložení. Zbývá porovnat současně otevřený Viewer s obnovenou i odmítnutou pracovní verzí, včetně nepřístupného cíle. Odmítnutí není náhradou za dostupný správný veřejný stav.

## PROPOSAL · k posouzení Radimem

- **PROPOSAL-08-001** · V kontrolním dialogu 0021 zobrazit zdrojový HEAD, počet příkazů, dotčené edice a dopad na Viewer. Po změně draftu v druhém okně náhled zneplatnit. Je to další krok i při malé změně. Jak podrobný má být nejkratší souhrn?
- **PROPOSAL-08-002** · U 0060–62 ověřovat po obnově stejnou pracovní revizi současně z Adminu a z Vieweru před rozhodnutím, po zahození i po Save. Pomůže rozlišit obnovený draft od publikace, za cenu delšího scénáře. Má mít přednost test přerušeného zápisu, nebo přechod na novou verzi?


## §8 residual · společná Save autorita, Recovery, Undo

**R08SAVE (0004,0014,0017,0020,0021 B):** reuse §7 F/G1+ and §8 A/D/T30: ordinary work remains draft until Save on the supported paths. P 0004 because special explicit Fork/Restore create separate approved immutable revs, not ordinary autosave, no global proof of all bootstrap surfaces. **FIND-08-003 · P1 · 0014**: [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/run_containers.py#L667-L737) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/run_containers.py#L668-L738) Working Draft GET, Viewer selection and Save only. Search both pins for discard/reset/undo working draft found guard messages "Save or discard" but no general supported discard returning complete canonical sport draft to Saved. L5 DELETE journal statements occur in transactional Save (C continuation and initial/chain paths; [native_fork_chain L635–658](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fork_chain.py#L635-L658)), not user discard. Leaving page clears local editor tracking, not server draft. N for complete discard with dependent simulated consequences, rather than a reproduced loss/corruption. Cannot assume message implies action. No raw SQLite edits or rerun.

[AppShellHeader](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AppShellHeader.tsx#L18-L44) both pins includes Run/Branch/Time selectors and task link, no persistent Admin Save (N 0017). [RunWeekMatchCheckpointPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunWeekMatchCheckpointPanel.tsx#L272-L287) both pins displays unsaved status and enabled review/commit button, no universal dirty styling (P 0020); exact HEAD/version/fingerprint, affirmative checkbox, not comprehensible whole-session diff. [RankingSavePanel L21–31](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RankingSavePanel.tsx#L21-L31) review availability only, population L96–107 actual count+scope; P 0021 B, C previous INCORRECT in *Managed* direct Save unchanged. C native explicit Save button has no intervening review L430–432. No new UI click.

**R08SEL (0028–0046):** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_working_draft_service.py#L74-L190) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_working_draft_service.py#L74-L190) explicit multi-component guard counts Package, Lab draft, Health when Viewer unchanged, rejects >1 rather than computes dependency graph; separate Ranking and initial-world save with expected fingerprints. SaveWorkingDraftRequest version only, no logical selection or row IDs. P 0029 for no raw row selection, 0032/33 for narrow count/fingerprint rejection (not actual dependency closure); P 0037–39 for rejection of invalid scope and no partial commit in tested T09/T29, not per-packet retention/cascade or all bypass paths. N 0028/30/31/34/36/40/44–46 no advanced general selection/contents/impact/independently valid remainder, atomic exact selected bundle receipt. A separate narrow preparation Save is not a user-selected group of one mixed draft. M6422 explicitly defers advanced selected changes until later; avoid declaring these N as blocker of ordinary PA Save. Existing §25 validation and #2391 recovery changes independent.

**R08NAV (0051):** both pins [RunNavigationSafeguard L113–141](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunNavigationSafeguard.tsx#L113-L141) and AdminTransitionBlocker native browser confirm: stay or proceed, no direct Save-and-continue third action. N for example M1463; no false claim that leaving equals discard. C Managed shell separate guard (§17), avoid asserting same modal. P1 usability priority only after reliable Save, scope exact.

**R08REC (0054–0062 B):** [B L5Runtime._journal/_recover_draft](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/runtime_l5.py#L1231-L1278) exact branch/HEAD, authenticated sequence, replay scoped request, failure reloads HEAD; [B open L355–358](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/runtime_l5.py#L355-L358) recovery path when requested. P 0054–60: already journaled commands held independently of Saved pointer, recoverable in internal runtime, not unsent form edits or separate product choice on B. N 0061/62 B no read-only recovery choice/discard workflow identified; C prior G3/FIND-08-002 INCORRECT remains for automatic recovery before choice. B no equivalent HTTP experiment, no new V. R86 version mismatch concern remains conditional, do not claim corruption. Recovery metadata not implicit publishing (G5 separate C).

**R08UNDO (0070–0078):** [B/C initial-world editor L1126–42](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L1126-L1142) one-step verified preview revert with same HEAD/draft/source required and consumes undo entry; explicitly no Run write. [LabScenarioAuthoring L664–681](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/labAuthoring/LabScenarioAuthoring.tsx#L664-L681) one editor-only guided undo, clears on external source change, not Run rollback. Both pins search Undo/Redo across src/web found these limited UI actions, no general persisted draft undo command/stack or multi-step Redo. N 0070–73 (confirmed backend bulk Edition operation is not preview). P 0074–76 because these local actions are separated from Saved and reversible, not common session-level operations. I 0077/78 negative guarantee: existing one-step local history and explicit source/revision boundaries do not promise unlimited undo after session/restore; long-term history uses distinct Saved/Restore. Does not meet positive general Undo/Redo. Recommendation: command bundles with validation and inverse or base/after receipts while dirty, no destructive history operations; first support safe discard and re-review, then multi-step undo. No new scope/retention decision.

**§8 closure:** 87 IDs, E73, all 73/73 assessed B/C, V2/2 unchanged. 39 B /29 C last U resolved statically with earlier scoped tests; no new tests. Focus PA ordinary shared Save, explicit diff/confirm, recovery decision and discard, truthful Viewer boundary; selective Save explicitly future. 
