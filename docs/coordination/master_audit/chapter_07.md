# §7 · Branch a checkpoint model

[Metodika](README.md) · [Index](chapter_index.md) · [Registr](source_registry.md) · [M 1258-L1427](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1258-L1427) · 23. 12. 2026

**Inventarizováno N = 349, účinné E = 317.** Audit B 317/317, C 317/317. Ověřená shoda B 17/317, C 13/317. Celý text této kapitoly v90 včetně výjimek a otázek. Počet požadavků celého produktu zůstává neznámý.

| Stav | B | C |
|---|---:|---:|
| IMPLEMENTED & VERIFIED | 17 | 13 |
| IMPLEMENTED | 26 | 30 |
| PARTIAL | 138 | 138 |
| INCORRECT | 3 | 3 |
| NOT IMPLEMENTED | 133 | 133 |
| UNDECIDED | 32 | 32 |
| SUPERSEDED | 0 | 0 |
| NOT YET AUDITED | 0 | 0 |

B = buuk [fa4cd02dc5227768f75b3d12d3501a40ded30a68](https://github.com/Jasmetk0/squash-tour-beta/commit/fa4cd02dc5227768f75b3d12d3501a40ded30a68). C = kandidát [ae7f73098186bfb709db4db2ce9c1b5c27e51ef3](https://github.com/Jasmetk0/squash-tour-beta/commit/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3). M = řádky shodného Masteru. Každá položka platí pro produkt obecně, pokud v oddílu nebo řádku není užší vymezení. Příklady jsou kontrolní případy příslušného pravidla. Otevřené technické volby a provizorní směry jsou UNDECIDED. Přesun schválené funkce na později ji ponechává v E. Ø značí chybějící přímý důkaz nebo nepřiřazený PR. Nehodnocené PR jsou NOT YET AUDITED. Klíče T označují společné testy spuštěné zvlášť na B i C, G pouze C. Pokud je důkaz společný, každý pin stojí na vlastním běhu nebo vlastním čtení zdroje. Jednotlivá selhání nebo rozpory platí pro pojmenovanou cestu.

**Termíny** · [M 6409](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6409) mění starší rozsah [M 6228](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6228). Podle [M 6421](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6421) zůstávají pro první pre-alpha seznam, bezpečné přepnutí, založení z uloženého bodu a ruční alternativní simulace při zachování původní historie podle [M 6175](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6175). Mapa, porovnání mezi Runy a dávkové alternativy patří do dalších verzí. Mění se termín, nikoli existence cíle. D05 v registru vyžaduje nativní Gen II pro nové kariéry. T dokládá jednotlivé existující cesty a není důkazem jejich nativní náhrady.

**Hlavní rozdíl** · Stejný sportovní okamžik nemusí mít stejnou identitu uložené revize. Jednoduchý fork T03/T15 sdílí vybraný HEAD. Některé cesty materializují další revizi. Tato odchylka a podoba ochrany před obnovou vyžadují samostatné posouzení i při úspěšném Replay.

[Důkazy](#důkazy) · [Testy](#testy) · [PR a měřítko](#další-pr-a-měřítko) · [Nálezy](#nálezy) · [Ukládání](chapter_08.md). §1/T1 a §1/G2 označují dřívější měření [první kapitoly](chapter_01.md#důkazy). Ostatní klíče T a G jsou společné jen pro §7–8.

## 7.1 · Branch

[M 1260-L1276](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1260-L1276). Rozhodnuto. M1264–66 jsou invarianty, M1274 první verze. Vazby MA-01-0022–23, §3 a §6. „Vlastní“ níže znamená časovou platnost od rozdělení uvnitř jednoho Runu.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0001 | 1262 | Samostatná časová linie uvnitř Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T03 T15 T25 G1 | Ø |
| MA-07-0002 | 1264 | Vlastní kalendář bez dalšího Runu | PARTIAL | PARTIAL | T25 | Ø |
| MA-07-0003 | 1264 | Vlastní edice turnajů | PARTIAL | PARTIAL | T25 | Ø |
| MA-07-0004 | 1264 | Vlastní účastníci | PARTIAL | PARTIAL | T25 | Ø |
| MA-07-0005 | 1264 | Vlastní losy | PARTIAL | PARTIAL | T25 | Ø |
| MA-07-0006 | 1264 | Vlastní výsledky | PARTIAL | PARTIAL | T25 | Ø |
| MA-07-0007 | 1264 | Vlastní rankingy | PARTIAL | PARTIAL | T25 | Ø |
| MA-07-0008 | 1264 | Vlastní statistiky | PARTIAL | PARTIAL | R07ISO §21 | Ø |
| MA-07-0009 | 1264 | Vlastní stav populace hráčů | PARTIAL | PARTIAL | T24 T25 | Ø |
| MA-07-0010 | 1264 | Jiné atributy hráče bez nového Runu | PARTIAL | PARTIAL | R07ISO §3 §11 | Ø |
| MA-07-0011 | 1264 | Vlastní forma | PARTIAL | PARTIAL | R07ISO §3 §11 | Ø |
| MA-07-0012 | 1264 | Vlastní únava | PARTIAL | PARTIAL | R07ISO §3 §11 | Ø |
| MA-07-0013 | 1264 | Vlastní zdraví | PARTIAL | PARTIAL | R07ISO §3 §11 | Ø |
| MA-07-0014 | 1264 | Pozdější pravidla jen v dané větvi | PARTIAL | PARTIAL | R07ISO §3 §11 | Ø |
| MA-07-0015 | 1264 | Pozdější konfigurace jen v dané větvi | PARTIAL | PARTIAL | R07ISO §3 §11 | Ø |
| MA-07-0016 | 1264 | Jiný vývoj světa bez nového Runu | PARTIAL | PARTIAL | T25 G1 | Ø |
| MA-07-0017 | 1266 | Shodné run_id | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T03 T05–06 T15 G1 | Ø |
| MA-07-0018 | 1266 | Jedinečné branch_id | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T03 T05–06 T15 G1 | Ø |
| MA-07-0019 | 1266 | Jediné fyzické uložení společné minulosti | PARTIAL | PARTIAL | R T03 T25 F | R76 |
| MA-07-0020 | 1266 | Větev ukládá vlastní rozdíly proti základu | PARTIAL | PARTIAL | R T03 T25 F | R76 |
| MA-07-0021 | 1266 | Stejný hráč si mezi větvemi ponechá player_id | PARTIAL | PARTIAL | T24 T25 | Ø |
| MA-07-0022 | 1266 | Verzovat stav hráče podle větve | PARTIAL | PARTIAL | T24 T25 | Ø |
| MA-07-0023 | 1266 | Verzovat stav hráče podle weeku | PARTIAL | PARTIAL | T24 T25 | Ø |
| MA-07-0024 | 1268 | Rovnocenná historie běžných větví | PARTIAL | PARTIAL | T15 T25 G1 | Ø |
| MA-07-0025 | 1268 | Rovnocenná možnost další simulace | PARTIAL | PARTIAL | T15 T25 G1 | Ø |
| MA-07-0026 | 1268,1284 | Viewer neurčuje vítěze ani vyšší sportovní význam | PARTIAL | PARTIAL | R07VIEW | Ø |
| MA-07-0027 | 1268,1284 | Viewer nepřidává simulační prioritu | PARTIAL | PARTIAL | R07VIEW | Ø |
| MA-07-0028 | 1268,1284 | Viewer nepřidává technickou prioritu | PARTIAL | PARTIAL | R07VIEW | Ø |
| MA-07-0029 | 1270 | Prozatímní neomezený počet větví | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0030 | 1272 | V témže Runu vyloučit duplicitní jména | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T03–06 G1 | Ø |
| MA-07-0031 | 1274 | Automaticky pojmenovat první větev Timeline 1 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T01 G1 | Ø |
| MA-07-0032 | 1274 | Předvyplnit první volné Timeline N v daném Runu | IMPLEMENTED | IMPLEMENTED | J T03 G1 | Ø |
| MA-07-0033 | 1274 | Dovolit vlastní unikátní jméno před vytvořením | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | J T03–05 G1 | Ø |
| MA-07-0034 | 1274 | Bez náhrady uložit nabídnuté jméno | IMPLEMENTED & VERIFIED | PARTIAL | J T03 T05 G1 | Ø |
| MA-07-0035 | 1274 | Rozhodnout citlivost na velikost písmen | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0036 | 1274 | Určit ovládání pozdějšího přejmenování | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0037 | 1276 | Nevyžadovat popis větve | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T01 T03 T05 G1 | Ø |

## 7.2 · Viewer Branch

[M 1278-L1288](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1278-L1288). Rozhodnuto, §3.3, §8.1, [M 5915](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5915) PAQ-016. Správa označení a skutečné čtení mají různé vstupy. Viz MA-01-0026–27.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0038 | 1280 | Nepřetržitě právě jedna Viewer Branch na Run | PARTIAL | PARTIAL | R T01–02 T07–12 G1 V | Ø |
| MA-07-0039 | 1282 | Už při atomickém založení vybrat jedinou počáteční větev | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T01–02 T07 G1 | Ø |
| MA-07-0040 | 1282 | Navázat ji přímo na první Saved Revision | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | R T01–02 T07 G1 | Ø |
| MA-07-0041 | 1284 | Označení vybírá jen uloženou linii daného Runu pro čtení | PARTIAL | PARTIAL | T07–08 T25 V | Ø |
| MA-07-0042 | 1284 | Porovnávat nezávisle na označení | PARTIAL | PARTIAL | T13–15 T25 G1 | Ø |
| MA-07-0043 | 1284 | Pokračovat i mimo Viewer Branch | PARTIAL | PARTIAL | T13–15 T25 G1 | Ø |
| MA-07-0044 | 1284 | Zpřístupnit archivní historii nezávisle na označení | PARTIAL | PARTIAL | R07VIEW | Ø |
| MA-07-0045 | 1284 | Zpřístupnit další Admin operace bez zvláštního privilegia Viewer Branch | PARTIAL | PARTIAL | R07VIEW | Ø |
| MA-07-0046 | 1286 | Archivaci zvolené větve podmínit předchozí volbou jiné aktivní větve | NOT IMPLEMENTED | NOT IMPLEMENTED | R07VIEW T09 | Ø |
| MA-07-0047 | 1286 | Technický ukazatel pojmenovat viewer_branch_id místo official_branch_id | PARTIAL | PARTIAL | V T07 M6645 M6697 | Ø |
| MA-07-0048 | 1288,1445 | Změnu označení vést jako neuloženou Admin změnu | IMPLEMENTED & VERIFIED | PARTIAL | T07–10 T25 V | Ø |
| MA-07-0049 | 1288,1445 | Přepnout až po potvrzeném Save | IMPLEMENTED & VERIFIED | PARTIAL | T07–10 T25 V | Ø |
| MA-07-0050 | 1288,1445 | Rozpracované označení nesmí změnit Viewer | IMPLEMENTED & VERIFIED | PARTIAL | T07–10 T25 V | Ø |
| MA-07-0051 | 1288,1441 | Číst poslední platný uložený stav cíle, i když se liší od revize editora | PARTIAL | PARTIAL | T08 T25 V G5 | Ø |
| MA-07-0052 | 1288,1441 | Nepropustit ostatní data Working Draftu | PARTIAL | PARTIAL | T08 T25 V G5 | Ø |

## 7.3 · Vytvoření branche

[M 1290-L1308](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1290-L1308). Rozhodnuto, M1294 invariant. PAQ-017/018 [M 5916-L5917](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5916-L5917) ponechávají technické hranice a katalog otevřené. M1298 opakuje založení z historie, M1302 obnovitelnost viz §7.7. Vazba MA-01-0024. Hranice M1300 jsou příklady uložených událostí. T19–22 zachycují technické body, samy neprokazují jejich otevření, obnovu a fork.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0053 | 1292,1298 | Založit větev z každého podporovaného uloženého bodu | PARTIAL | PARTIAL | T03 T15 T25 G1 §1/T1 | Ø |
| MA-07-0054 | 1294 | Sdílet neměnnou historii včetně vybraného bodu | PARTIAL | PARTIAL | R T03 T15 T25 F G1 | Ø |
| MA-07-0055 | 1294 | Počáteční uložený HEAD je přesně vybraná revize | INCORRECT | INCORRECT | R F T03 T15 T25 G1+ | Ø |
| MA-07-0056 | 1294 | Vlastní čistý Working Draft | PARTIAL | PARTIAL | R T03 T25 G1+ | Ø |
| MA-07-0057 | 1294 | Základ draftu je přesně vybraná revize | INCORRECT | INCORRECT | R T03 F G1+ | Ø |
| MA-07-0058 | 1294,1266 | Při založení nekopírovat společnou historii | PARTIAL | PARTIAL | R T03 T25 F | Ø |
| MA-07-0059 | 1294 | Nevytvářet při tom nový checkpoint | PARTIAL | PARTIAL | R T03 F G1 | Ø |
| MA-07-0060 | 1294 | Neměnit přitom výběr Viewer Branch | PARTIAL | PARTIAL | T03 T07 T25 V G1 | Ø |
| MA-07-0061 | 1296 | Založit větev uprostřed turnaje | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0062 | 1296 | Založit ji po konkrétním zápase | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0063 | 1298,1302 | Kdykoli pojmenovat ruční záložku podporovaného bodu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07BOUND | Ø |
| MA-07-0064 | 1298 | Připravit automatický technický bod obnovy | PARTIAL | PARTIAL | T11 T17 T25 G4 Z | Ø |
| MA-07-0065 | 1298 | Otevřít platný uložený bod bez předchozího checkpointu | PARTIAL | PARTIAL | T03 T11 T15 G1 G4 | Ø |
| MA-07-0066 | 1298 | Obnovit jej bez předchozího checkpointu | PARTIAL | PARTIAL | T03 T11 T15 G1 G4 | Ø |
| MA-07-0067 | 1298 | Vytvořit z něj větev bez předchozího checkpointu | PARTIAL | PARTIAL | T03 T11 T15 G1 G4 | Ø |
| MA-07-0068 | 1300 | Uložený bod před zápasem | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0069 | 1300 | Uložený bod po zápase | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0070 | 1300 | Uložený bod před kolem | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0071 | 1300 | Uložený bod po kole | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0072 | 1300 | Uložený bod před turnajem | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0073 | 1300 | Uložený bod po turnaji | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0074 | 1300 | Uložený bod před weekem | PARTIAL | PARTIAL | T25 G1 G4 | Ø |
| MA-07-0075 | 1300 | Uložený bod po weeku | PARTIAL | PARTIAL | T25 G1 G4 | Ø |
| MA-07-0076 | 1300 | Uložený bod před sezonou | PARTIAL | PARTIAL | R07BOUND | Ø |
| MA-07-0077 | 1300 | Uložený bod po sezoně | PARTIAL | PARTIAL | T25 | Ø |
| MA-07-0078 | 1300 | Uložený bod před importem | NOT IMPLEMENTED | NOT IMPLEMENTED | R07BOUND §24 | Ø |
| MA-07-0079 | 1300 | Uložený bod po importu | PARTIAL | PARTIAL | R07BOUND §24 | Ø |
| MA-07-0080 | 1300 | Uložený bod před ruční změnou | PARTIAL | PARTIAL | T07 T11 T15 | Ø |
| MA-07-0081 | 1300 | Uložený bod po ruční změně | PARTIAL | PARTIAL | T07 T11 T15 | Ø |
| MA-07-0082 | 1300 | Na vyžádání připravit checkpoint nebo rekonstruovat stav z autoritativní historie | PARTIAL | PARTIAL | T11 T15 T17 G4 | Ø |
| MA-07-0083 | 1300 | Uvnitř počítané neuložené události připustit návrat jen při skutečně uloženém mezistavu dané úrovně detailu | PARTIAL | PARTIAL | R07BOUND §16 | Ø |
| MA-07-0084 | 1302,1308 | Bez automatického checkpointu jen kvůli každému zápasu | PARTIAL | PARTIAL | R07CHECK | Ø |
| MA-07-0085 | 1302,1308 | Bez automatického checkpointu jen kvůli každému weeku | PARTIAL | PARTIAL | R07CHECK | Ø |
| MA-07-0086 | 1302,1308 | Bez automatického checkpointu jen kvůli každé sezoně | PARTIAL | PARTIAL | R07CHECK | Ø |
| MA-07-0087 | 1304,1308 | Automatické bezpečnostní checkpointy pouze před rizikem ztráty či náhrady stavu nebo budoucnosti | PARTIAL | PARTIAL | Z T11 T17 T25 | Ø |
| MA-07-0088 | 1304,1385 | Před obnovou starší verze automaticky založit samostatný obnovitelný checkpoint dosavadního stavu | INCORRECT | INCORRECT | Z T11–12 T17 T25 G4 | Ø |
| MA-07-0089 | 1304 | Ochrana před regenerací minulosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R07RISK | Ø |
| MA-07-0090 | 1304 | Ochrana před tvrdým přelosováním | NOT IMPLEMENTED | NOT IMPLEMENTED | R07RISK §15 | Ø |
| MA-07-0091 | 1304 | Ochrana před obnovou importované verze existujícího Runu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07RISK §24 | Ø |
| MA-07-0092 | 1306 | Převést neuložené změny do nové větve z draftu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DRFT | Ø |
| MA-07-0093 | 1306 | Původní větev ponechat na poslední Saved Revision | PARTIAL | PARTIAL | R07DRFT | Ø |
| MA-07-0094 | 1306 | Začít na stejném uloženém základu | PARTIAL | PARTIAL | R07DRFT | Ø |
| MA-07-0095 | 1306 | Převzít práci do odděleného draftu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DRFT | Ø |
| MA-07-0096 | 1306 | Do historie převést až potvrzeným Save | PARTIAL | PARTIAL | R07DRFT | Ø |
| MA-07-0097 | 1308 | Uzavřít katalog rizikových operací | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0098 | 1308 | Zvolit technický formát bodu bezpečného pro odvětvení | UNDECIDED | UNDECIDED | M | Ø |

## 7.4 · Změna minulosti

[M 1310-L1343](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1310-L1343). M1312–18 princip, M1320–27 tvrdý zásah Adminu, M1329–39 první verze včetně tří režimů, M1341 invariant. Samostatné Fork a Restore v T11, T15, G1 a G4 řeší uložené verze. Neprokazují integrovanou volbu při zásahu do odehraného zápasu ani solver. [Stav vývoje](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/CURRENT_STATE.md#L2847) nedokládá stav jednotlivých omezení. Pro každý řádek Ø chybí průchod editorem s pozorováním důsledku na daném pinu.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0099 | 1312 | Před zásahem do odehrané minulosti vyžádat potvrzení | PARTIAL | PARTIAL | R07PAST | Ø |
| MA-07-0100 | 1314 | Nabídnout novou větev právě z dotčeného bodu | PARTIAL | PARTIAL | R07PAST | Ø |
| MA-07-0101 | 1314 | Při této volbě zachovat původní budoucnost | PARTIAL | PARTIAL | R07PAST | Ø |
| MA-07-0102 | 1315 | Nabídnout smazání navazující budoucnosti současné větve od bodu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07PAST | Ø |
| MA-07-0103 | 1315 | Po smazání ji přegenerovat | PARTIAL | PARTIAL | R07PAST | Ø |
| MA-07-0104 | 1316 | Nabídnout zrušení zásahu | PARTIAL | PARTIAL | R07PAST | Ø |
| MA-07-0105 | 1318 | Nenechat neplatnou budoucnost potichu působit jako platnou | PARTIAL | PARTIAL | R07PAST | Ø |
| MA-07-0106 | 1320,1322 | Při změně hráče v odehraném zápase nabídnout vynulování dotčených zápasů | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0107 | 1320,1322 | U vynulování umožnit odstranění budoucnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0108 | 1320,1322 | U vynulování umožnit regeneraci budoucnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0109 | 1320,1323 | Alternativně vědomě zachovat a převést na náhradníka skóre | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0110 | 1320,1323 | Alternativně vědomě zachovat a převést na náhradníka výhry | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0111 | 1320,1323 | Alternativně vědomě zachovat a převést na náhradníka prohry | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0112 | 1320,1323 | Alternativně vědomě zachovat a převést na náhradníka postup | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0113 | 1325 | Při převodu automaticky nahradit hráče ve všech jeho dalších zápasech téhož turnaje | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0114 | 1325 | Při převodu přepočítat H2H | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0115 | 1325 | Při převodu přepočítat statistiky | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0116 | 1325 | Při převodu přepočítat rankingové dopady | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0117 | 1325 | Při převodu přepočítat prize money | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0118 | 1325 | Při převodu přepočítat ostatní odvozená data | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0119 | 1327 | Do volby strategie ukazovat červený kritický stav | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0120 | 1327 | Vypsat všechny dopady | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0121 | 1327 | Silně doporučit regeneraci od změny | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0122 | 1327 | Vždy nabídnout novou větev | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0123 | 1327 | Nevynucovat novou větev | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0124 | 1327 | Vyžádat výslovné potvrzení podporované strategie | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0125 | 1327 | Dokončit jen po úspěšné validaci výsledku | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HARD | Ø |
| MA-07-0126 | 1329 | U velké změny atributu nabídnout okamžitou změnu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0127 | 1329 | U okamžité změny oranžově varovat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0128 | 1329 | Nabídnout dopočet historického vývoje | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0129 | 1329 | Pro dopočet umožnit novou větev | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0130 | 1329 | Pro dopočet umožnit regeneraci současné větve od vybraného dřívějšího bodu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0131 | 1329 | Rozložit změnu po uvěřitelné vývojové cestě | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0132 | 1329 | V cílovém weeku přesně dosáhnout požadované hodnoty | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0133 | 1331,1333 | Přirozená regenerace dovoluje změnu kauzálně navazujících výsledků | PARTIAL | PARTIAL | R07ATTR | Ø |
| MA-07-0134 | 1331,1333 | Přirozená regenerace dovoluje změnu navazující historie | PARTIAL | PARTIAL | R07ATTR | Ø |
| MA-07-0135 | 1334 | Přesný režim uzamkne celý potřebný soutěžní skelet | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0136 | 1334 | Uzamkne všechna oficiální výsledková fakta včetně dalších nad minimum M1337 | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0137 | 1335 | Podobná historie chrání vybraná základní fakta | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0138 | 1335 | Minimalizuje odchylky v povolených měkkých cílech | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0139 | 1337 | Přesný režim pevně zachová přihlášky | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0140 | 1337 | Přesný režim pevně zachová účast | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0141 | 1337 | Přesný režim pevně zachová odhlášení | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0142 | 1337 | Přesný režim pevně zachová los | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0143 | 1337 | Přesný režim pevně zachová soupeře | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0144 | 1337 | Přesný režim pevně zachová vítěze | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0145 | 1337 | Přesný režim pevně zachová RET | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0146 | 1337 | Přesný režim pevně zachová W/O | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0147 | 1337 | Přesný režim pevně zachová ABN | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0148 | 1337 | Přesný režim pevně zachová celkové skóre | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0149 | 1337 | Přesný režim pevně zachová přesná skóre jednotlivých gamů | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0150 | 1337 | Přesný režim pevně zachová postup | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0151 | 1337 | Přesný režim pevně zachová body | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0152 | 1337 | Přesný režim pevně zachová rankingy odvozené z bodů | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0153 | 1337 | Cíl podobnosti přesného režimu · délka zápasu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0154 | 1337 | Cíl podobnosti přesného režimu · odhad rally | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0155 | 1337 | Cíl podobnosti přesného režimu · odhad úderů | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0156 | 1337 | Cíl podobnosti přesného režimu · Form | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0157 | 1337 | Cíl podobnosti přesného režimu · první stamina bar | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0158 | 1337 | Cíl podobnosti přesného režimu · druhý stamina bar | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0159 | 1337 | Cíl podobnosti přesného režimu · třetí stamina bar | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0160 | 1337 | Cíl podobnosti přesného režimu · Fatigue | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0161 | 1337 | Cíl podobnosti přesného režimu · Health | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0162 | 1337 | Cíl podobnosti přesného režimu · další navazující stavy | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0163 | 1337 | Oficiální fakta mají absolutní přednost | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0164 | 1337 | Minimalizovat souhrnnou odchylku měkkých cílů | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0165 | 1337 | Vypsat každou skutečnou odchylku | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0166 | 1339 | Nabídnout více kandidátních cest | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0167 | 1339 | Měnit počáteční week mezi kandidáty | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0168 | 1339 | Měnit průběh mezi kandidáty | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0169 | 1339 | Řadit podle realističnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0170 | 1339 | Zohlednit v pořadí zachování historie | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0171 | 1339 | Povolit pevný počáteční week | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0172 | 1339 | Povolit rozsah počátečních weeků | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0173 | 1339 | Před potvrzením ukázat proveditelnost | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0174 | 1339 | Před potvrzením ukázat odhad realističnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0175 | 1339 | Před potvrzením ukázat dostupné p | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0176 | 1339 | Před potvrzením ukázat dostupné α | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0177 | 1339 | Před potvrzením ukázat počet vzorků nebo nejistotu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0178 | 1339 | Před potvrzením ukázat nejproblematičtější zápasy | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ATTR | Ø |
| MA-07-0179 | 1339 | Určit přesné vzorce pro cesty | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0180 | 1339 | Kalibrovat hodnocení cest | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0181 | 1341 | Zakázat účelové kličkování atributů bez sportovní příčiny | PARTIAL | PARTIAL | R07DEV | Ø |
| MA-07-0182 | 1341 | Připustit přirozený růst | IMPLEMENTED | IMPLEMENTED | R07DEV | Ø |
| MA-07-0183 | 1341 | Připustit přirozený pokles | IMPLEMENTED | IMPLEMENTED | R07DEV | Ø |
| MA-07-0184 | 1341 | Připustit plateau | IMPLEMENTED | IMPLEMENTED | R07DEV | Ø |
| MA-07-0185 | 1341 | Jako faktor vývoje zohlednit věk | IMPLEMENTED | IMPLEMENTED | R07DEV | Ø |
| MA-07-0186 | 1341 | Jako faktor vývoje zohlednit trénink | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DEV | Ø |
| MA-07-0187 | 1341 | Jako faktor vývoje zohlednit vytížení | PARTIAL | PARTIAL | R07DEV | Ø |
| MA-07-0188 | 1341 | Jako faktor vývoje zohlednit zdraví | PARTIAL | PARTIAL | R07DEV | Ø |
| MA-07-0189 | 1341 | Jako faktor vývoje zohlednit náhodnost | IMPLEMENTED | IMPLEMENTED | R07DEV | Ø |
| MA-07-0190 | 1341 | Použít vývojovou ochranu při běžné simulaci | PARTIAL | PARTIAL | R07DEV | Ø |
| MA-07-0191 | 1341 | Použít tutéž ochranu při rekonstrukci | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DEV | Ø |
| MA-07-0192 | 1341 | Oranžově označit extrémní ještě možný vývoj | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DEV | Ø |
| MA-07-0193 | 1341 | Červeně označit překročení absolutního limitu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DEV | Ø |
| MA-07-0194 | 1341 | Změnu nad limitem zablokovat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DEV | Ø |
| MA-07-0195 | 1341 | Nepřipustit ani ruční vynucení nad limitem | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DEV | Ø |
| MA-07-0196 | 1341 | Kalibrovat číselné meze vývoje | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0197 | 1343 | Později samostatně nastavit rozsah regenerace | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DEV | Ø |
| MA-07-0198 | 1343 | Později samostatně nastavit míru zachování | NOT IMPLEMENTED | NOT IMPLEMENTED | R07DEV | Ø |
| MA-07-0199 | 1343 | Stanovit úplný katalog kombinací | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0200 | 1343 | Určit výchozí kombinace | UNDECIDED | UNDECIDED | M | Ø |

## 7.5 · Archivace branche

[M 1345-L1351](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1345-L1351). Rozhodnuto, včetně obecného pravidla pro důležité objekty. T09 mění stav cíle před Save. Export souboru Runu podle §24 ani simulovaná archivace cíle nedokazují správu životního cyklu.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0201 | 1347 | Archivovat větev | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ARCH | Ø |
| MA-07-0202 | 1347 | V archivu zachovat její historii | PARTIAL | PARTIAL | R07ARCH | Ø |
| MA-07-0203 | 1347 | V archivu zachovat checkpointy | PARTIAL | PARTIAL | R07ARCH | Ø |
| MA-07-0204 | 1349 | Každý archivovaný objekt lze znovu aktivovat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ARCH | Ø |
| MA-07-0205 | 1351 | Aktivní důležitý objekt nejprve archivovat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ARCH | Ø |
| MA-07-0206 | 1351 | Trvalé mazání povolit pouze z archivu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ARCH | Ø |
| MA-07-0207 | 1351 | Před trvalým smazáním získat výslovné potvrzení | NOT IMPLEMENTED | NOT IMPLEMENTED | R07ARCH | Ø |

## 7.6 · Více alternativních simulací

[M 1353-L1369](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1353-L1369). Rozhodnuto. [M 6421](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6421) odkládá hromadné varianty s porovnáním. Jednotlivý ruční scénář zůstává v první pre-alpha. PAQ-019/020 [M 5918-L5919](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5918-L5919) ponechávají otevřené podrobnosti retence a převzetí. Vlastní seed alternativního pokusu nemění pravidlo D04 z registru pro režim existujícího Runu. Běžný fork v T25/G1 není automatická Candidate Branch.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0208 | 1355 | Z téhož uloženého platného bodu ručně spouštět další scénáře se stejným počátkem | PARTIAL | PARTIAL | T25 G1 | Ø |
| MA-07-0209 | 1355 | Podle potřeby automaticky připravit technický checkpoint pro kandidáty | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0210 | 1355 | Nevyžadovat předem pojmenovaný checkpoint pro kandidáty | PARTIAL | PARTIAL | R07CAND | Ø |
| MA-07-0211 | 1355 | Každé simulaci jiný náhodný seed | PARTIAL | PARTIAL | R07CAND | Ø |
| MA-07-0212 | 1355 | Pro každý výsledek samostatná Candidate Branch | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0213 | 1355 | Kandidáty ponechat v témže Runu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0214 | 1355 | Nezměnit zdrojovou větev | PARTIAL | PARTIAL | R07CAND | Ø |
| MA-07-0215 | 1357 | Uživatel nastaví počet kandidátů | PARTIAL | PARTIAL | R07CAND | Ø |
| MA-07-0216 | 1357 | Před startem odhadnout čas | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0217 | 1357 | Před startem odhadnout úložiště | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0218 | 1359 | Po dokončení nikoho automaticky nevybrat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0219 | 1359 | Po dokončení nikoho automaticky nesmazat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0220 | 1361 | Každého kandidáta lze zachovat jako běžnou větev | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0221 | 1362 | Každého kandidáta lze nastavit jako Viewer Branch | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0222 | 1363 | Každého kandidáta lze dále simulovat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0223 | 1364 | Každého kandidáta lze archivovat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0224 | 1365 | Každého kandidáta lze odstranit | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0225 | 1367 | Dokončený kandidát se nejprve uchová dočasně a obnovitelně | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0226 | 1367 | Přežije běžný pád | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0227 | 1367 | Přežije zavření aplikace | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0228 | 1367 | Bez automatické publikace do Vieweru | PARTIAL | PARTIAL | R07CAND | Ø |
| MA-07-0229 | 1367 | Bez automatické kanonické změny Runu | PARTIAL | PARTIAL | R07CAND | Ø |
| MA-07-0230 | 1367 | Pro běžnou větev vyžadovat výslovné zachování | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0231 | 1367 | Pro běžnou větev vyžadovat i Save | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |
| MA-07-0232 | 1369 | Výjimku z ručního ukládání omezit na ochranu náročného výpočtu, bez náhrady Save | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CAND | Ø |

## 7.7 · Obnovitelné verze po uložení

[M 1371-L1387](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1371-L1387). Rozhodnuto, M1387 princip s vazbou na §25.3. Bezpečnostní checkpoint před obnovou má ID v §7.3 na M1304/1385. Vazba na atomický rozsah a audit v [§8](chapter_08.md).

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0233 | 1302,1373 | Po každém Save automaticky obnovitelná verze Runu | PARTIAL | PARTIAL | T07 T11 T16–18 T25 G4 | Ø |
| MA-07-0234 | 1302,1373 | Současně obnovitelný stav dotčené větve | PARTIAL | PARTIAL | T07 T11 T16–18 T25 G4 | Ø |
| MA-07-0235 | 1302,1373 | Obnovitelnost i při malé změně | PARTIAL | PARTIAL | T07 T11 T16–18 T25 G4 | Ø |
| MA-07-0236 | 1375 | Automaticky sestavit stručný souhrn změn | PARTIAL | PARTIAL | Z T07 | Ø |
| MA-07-0237 | 1375 | Povolit vlastní název verze | NOT IMPLEMENTED | NOT IMPLEMENTED | R07VERS | Ø |
| MA-07-0238 | 1375 | Povolit vlastní poznámku | NOT IMPLEMENTED | NOT IMPLEMENTED | R07VERS | Ø |
| MA-07-0239 | 1375 | Bez názvu Save neblokovat | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T07 T16 T25 G1 G3 | Ø |
| MA-07-0240 | 1375 | Bez poznámky Save neblokovat | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T07 T16 T25 G1 G3 | Ø |
| MA-07-0241 | 1377,1379 | Otevřít starší verzi nejdříve v read-only náhledu | PARTIAL | PARTIAL | J T15 G4 | Ø |
| MA-07-0242 | 1377,1379 | Umožnit pouze prohlížení | PARTIAL | PARTIAL | J T15 G4 | Ø |
| MA-07-0243 | 1380 | Z náhledu nabídnout novou větev | IMPLEMENTED | IMPLEMENTED | J T05 T15 G1 | Ø |
| MA-07-0244 | 1381 | Z náhledu nabídnout obnovu současné větve s výrazným potvrzením | IMPLEMENTED | IMPLEMENTED | J T11 G4 | Ø |
| MA-07-0245 | 1383 | Pouhým otevřením nic nepřepsat | PARTIAL | PARTIAL | T13–15 G4 V | R89 |
| MA-07-0246 | 1385 | Zachovat možnost návratu do stavu bezprostředně před obnovou | PARTIAL | PARTIAL | Z T11 T17 T25 G4 | Ø |
| MA-07-0247 | 1387 | Nevytvářet úplnou fyzickou kopii Runu na každou verzi | PARTIAL | PARTIAL | R T03 T15 T25 G4 F | R76 |
| MA-07-0248 | 1387 | Sdílet minulost mezi verzemi | PARTIAL | PARTIAL | R T03 T15 T25 G4 F | R76 |
| MA-07-0249 | 1387 | Ukládat rozdílově | PARTIAL | PARTIAL | R07VERS F G1 G4 | R76 |
| MA-07-0250 | 1387 | Deduplikovat | PARTIAL | PARTIAL | R07VERS F G1 G4 | R76 |
| MA-07-0251 | 1387 | Komprimovat bezztrátově | PARTIAL | PARTIAL | R07VERS | Ø |
| MA-07-0252 | 1387 | Vybrat algoritmus až podle skutečné velikosti a rychlosti enginu | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0253 | 1387 | Kalibrovat jej na měření fungujícího enginu | UNDECIDED | UNDECIDED | M | Ø |

## 7.8 · Compare States

[M 1389-L1406](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1389-L1406). M1391–93 princip, M1395–1400 silný prozatímní směr. M1404 a PAQ-021 [M 5920](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5920) stanovují minimum. M1406 přetrvává jako pozdější cíl po [M 6421](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6421). Q rozlišuje API, komponenty a konkrétní pole. Samotný fingerprint neprokazuje hodnotu atributu.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0254 | 1391,1393 | Porovnat dvě podporované větve | PARTIAL | PARTIAL | Q T13–15 T23 | Ø |
| MA-07-0255 | 1391,1393 | Porovnat dvě podporované uložené verze | PARTIAL | PARTIAL | Q T13–15 T23 | Ø |
| MA-07-0256 | 1391 | Porovnat dva checkpointy | PARTIAL | PARTIAL | R07CMP | Ø |
| MA-07-0257 | 1391,1404 | Umět omezit zobrazení na rozdíly | IMPLEMENTED | IMPLEMENTED | Q T15 | Ø |
| MA-07-0258 | 1391,1404 | Rozdíly zobrazit jako výchozí | IMPLEMENTED | IMPLEMENTED | Q T15 | Ø |
| MA-07-0259 | 1393 | Zahrnout další změněné objekty nad doménové minimum | PARTIAL | PARTIAL | Q T13 T15 T23 | Ø |
| MA-07-0260 | 1395,1397,1400 | Při rozdílném čase nabídnout společný zvolený week | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0261 | 1395,1397,1400 | Doporučit společný week jako výchozí | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0262 | 1398,1400 | Nabídnout režim přesně zvolených bodů v jejich vlastních weecích | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0263 | 1398,1400 | V tomto režimu výrazně označit rozdíl časů | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0264 | 1398,1400 | Oddělit pouhý běh času od divergence větví | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0265 | 1402 | Stanovit přesné filtry | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0266 | 1402 | Stanovit agregace | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0267 | 1402 | Stanovit pravidla rozlišení časového vývoje od divergence | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0268 | 1402 | Navrhnout detail obrazovky | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0269 | 1393,1404 | Ukázat rozdíly hráče pro atributy | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0270 | 1393,1404 | Ukázat rozdíly hráče pro potenciál | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0271 | 1393,1404 | Ukázat rozdíly hráče pro formu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0272 | 1393,1404 | Ukázat rozdíly hráče pro únavu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0273 | 1393,1404 | Ukázat rozdíly hráče pro zdraví | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0274 | 1393,1404 | Ukázat rozdíly hráče pro kariérní stav | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0275 | 1393,1404 | Ukázat rozdíly turnajů | IMPLEMENTED | IMPLEMENTED | Q | Ø |
| MA-07-0276 | 1404 | Ukázat rozdíly účastníků | PARTIAL | PARTIAL | R07CMP Q ≠ úplná účast | Ø |
| MA-07-0277 | 1393,1404 | Ukázat rozdíly publikovaných výsledků | IMPLEMENTED | IMPLEMENTED | Q | Ø |
| MA-07-0278 | 1393,1404 | Ukázat rozdíly vítězů | IMPLEMENTED | IMPLEMENTED | Q | Ø |
| MA-07-0279 | 1393,1404 | Ukázat rozdíly rankingových bodů | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0280 | 1393,1404 | Ukázat rozdíly pořadí | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0281 | 1393,1404 | Ukázat rozdíly účinných pravidel | PARTIAL | PARTIAL | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0282 | 1393,1404 | Ukázat rozdíly nastavení | PARTIAL | PARTIAL | R07CMP Q T23 ≠ hodnoty | Ø |
| MA-07-0283 | 1404 | Otevřít podklad rozdílu | IMPLEMENTED | IMPLEMENTED | Q T15 | Ø |
| MA-07-0284 | 1404 | Umožnit různé weeky | PARTIAL | PARTIAL | R07CMP | Ø |
| MA-07-0285 | 1404 | Jasně označit čas obou stavů | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP | Ø |
| MA-07-0286 | 1404 | Nevyžadovat automatické kauzální vysvětlení | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | Q T13 T15 | Ø |
| MA-07-0287 | 1404 | Doladit úrovně po funkčním porovnání, tři úrovně nejsou schválené | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0288 | 1404 | Doladit seznam položek | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0289 | 1404 | Doladit ovládání | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0290 | 1406 | Porovnat podporované uložené stavy různých Runů | PARTIAL | PARTIAL | Q T13–14 | Ø |
| MA-07-0291 | 1406 | Zachovat viditelný Runový původ | PARTIAL | PARTIAL | Q T13–14 | Ø |
| MA-07-0292 | 1406 | Nespojovat identity podle podobného jména | PARTIAL | PARTIAL | R07CMP | Ø |
| MA-07-0293 | 1406 | Zachovat viditelný čas mezi Runy | NOT IMPLEMENTED | NOT IMPLEMENTED | R07CMP | Ø |
| MA-07-0294 | 1406 | Zviditelnit rozdíly konfigurací | PARTIAL | PARTIAL | R07CMP | Ø |
| MA-07-0295 | 1406 | Nezmapovatelné objekty označit jako nesrovnatelné nebo jednostranné | PARTIAL | PARTIAL | R07CMP | Ø |
| MA-07-0296 | 1406 | Nikdy tiše nespárovat nezmapovatelné objekty | PARTIAL | PARTIAL | R07CMP | Ø |
| MA-07-0297 | 1406 | Při porovnání neměnit uložená ID | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | Q T13–14 | Ø |
| MA-07-0298 | 1406 | Zvolit technické mapování identit mezi Runy | UNDECIDED | UNDECIDED | M | Ø |

## 7.9 · Mapa branchí a Historie Runu

[M 1408-L1421](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1408-L1421). M1410–15 cílový princip. Interaktivní mapa později podle [M 6421](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6421). Detail na M1417 a ochrana čitelnosti M1419 rozhodnuty. Seznam s rodičem v G1 ještě neprokazuje mapu.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0299 | 1410 | Centrální interaktivní Historie Runu v Adminu | PARTIAL | PARTIAL | R07MAP | Ø |
| MA-07-0300 | 1412 | Propojit mapu všech větví s historií | PARTIAL | PARTIAL | R07MAP | Ø |
| MA-07-0301 | 1413 | Navázat detailní časovou osu na vybranou větev v mapě | PARTIAL | PARTIAL | R07MAP | Ø |
| MA-07-0302 | 1415 | Na mapě zobrazit jméno | IMPLEMENTED | IMPLEMENTED | R07MAP | Ø |
| MA-07-0303 | 1415 | Na mapě zobrazit vztah k ostatním větvím | IMPLEMENTED | IMPLEMENTED | R07MAP | Ø |
| MA-07-0304 | 1412,1415 | Na mapě zobrazit bod odvětvení | IMPLEMENTED | IMPLEMENTED | R07MAP | Ø |
| MA-07-0305 | 1415 | Na mapě zobrazit dosažený week | NOT IMPLEMENTED | NOT IMPLEMENTED | R07MAP | Ø |
| MA-07-0306 | 1415 | Na mapě zobrazit relevantní stav | IMPLEMENTED | IMPLEMENTED | R07MAP | Ø |
| MA-07-0307 | 1412,1415 | Jasným odznakem označit vybranou Viewer Branch | NOT IMPLEMENTED | NOT IMPLEMENTED | R07MAP | Ø |
| MA-07-0308 | 1415 | Na mapě nezvýhodnit Viewer Branch hodnotově ani sportovně | IMPLEMENTED | IMPLEMENTED | R07MAP | Ø |
| MA-07-0309 | 1415 | Topologii odvodit od reálného původu | IMPLEMENTED | IMPLEMENTED | R07MAP | Ø |
| MA-07-0310 | 1415 | Topologii odvodit od reálných bodů divergence | PARTIAL | PARTIAL | R07MAP | Ø |
| MA-07-0311 | 1417 | V detailu procházet sezony | PARTIAL | IMPLEMENTED | R07HIST J | Ø |
| MA-07-0312 | 1417 | V detailu procházet weeky | PARTIAL | IMPLEMENTED | R07HIST J | Ø |
| MA-07-0313 | 1417 | V detailu procházet turnaje | PARTIAL | IMPLEMENTED | R07HIST J | Ø |
| MA-07-0314 | 1417 | V detailu procházet kola | PARTIAL | PARTIAL | R07HIST | Ø |
| MA-07-0315 | 1417 | V detailu procházet zápasy | PARTIAL | IMPLEMENTED | R07HIST J | Ø |
| MA-07-0316 | 1417 | V detailu procházet simulace | PARTIAL | PARTIAL | R07HIST | Ø |
| MA-07-0317 | 1417 | V detailu procházet importy | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HIST | Ø |
| MA-07-0318 | 1417 | V detailu procházet ruční změny | PARTIAL | PARTIAL | R07HIST | Ø |
| MA-07-0319 | 1417 | V detailu procházet checkpointy | PARTIAL | PARTIAL | J T11 | Ø |
| MA-07-0320 | 1417 | Kliknutím na bod otevřít read-only náhled | IMPLEMENTED | IMPLEMENTED | J T11 T15 G1 G4 | Ø |
| MA-07-0321 | 1417 | Podle kontextu nabídnout vytvoření větve | IMPLEMENTED | IMPLEMENTED | J T11 T15 G1 G4 | Ø |
| MA-07-0322 | 1417 | Podle kontextu nabídnout bezpečnou obnovu současné větve | IMPLEMENTED | IMPLEMENTED | J T11 T15 G1 G4 | Ø |
| MA-07-0323 | 1417 | Podle kontextu nabídnout porovnání | IMPLEMENTED | IMPLEMENTED | R07HIST J Q | Ø |
| MA-07-0324 | 1419 | Nezobrazit všechny zápasy najednou | IMPLEMENTED | IMPLEMENTED | R07HIST | Ø |
| MA-07-0325 | 1419 | Použít úrovně přiblížení | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HIST | Ø |
| MA-07-0326 | 1419 | Umožnit sbalení | NOT IMPLEMENTED | NOT IMPLEMENTED | R07HIST | Ø |
| MA-07-0327 | 1419 | Odlehčit mapu přesunem detailu do vybrané větve | IMPLEMENTED | IMPLEMENTED | R07HIST | Ø |
| MA-07-0328 | 1419 | Zachovat čitelnost u dlouhé historie s mnoha větvemi | PARTIAL | PARTIAL | R07HIST | Ø |
| MA-07-0329 | 1421 | Určit přesné rozložení grafu | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0330 | 1421 | Určit orientaci | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0331 | 1421 | Určit jemné chování zoomu | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0332 | 1421 | Určit seskupování technických bodů | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0333 | 1421 | Stanovit filtry mapy | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0334 | 1421 | Stanovit barvy | UNDECIDED | UNDECIDED | M | Ø |
| MA-07-0335 | 1421 | Stanovit výkon pro extrémní počet větví | UNDECIDED | UNDECIDED | M | Ø |

## 7.10 · Oddělení historií

[M 1423-L1427](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1423-L1427). Invariant po divergenci. Dovolené operace z M1427 jsou rozepsané v §7.1–3 a §7.8. T25 a G1 dokládají oddělené pokračování, nikoli vyloučení všech cest mísení včetně importu.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-07-0336 | 1425 | Zakázat automatické sloučení kauzálně odlišných historií | PARTIAL | PARTIAL | T25 G1 | Ø |
| MA-07-0337 | 1425,1427 | Nesmíchat výsledky zápasů ani při přenosu změny | PARTIAL | PARTIAL | R07SEP | Ø |
| MA-07-0338 | 1425,1427 | Nesmíchat rankingy ani při přenosu změny | PARTIAL | PARTIAL | R07SEP | Ø |
| MA-07-0339 | 1425,1427 | Nesmíchat stav hráčů ani při přenosu změny | PARTIAL | PARTIAL | R07SEP | Ø |
| MA-07-0340 | 1425,1427 | Nesmíchat únavu ani při přenosu změny | PARTIAL | PARTIAL | R07SEP | Ø |
| MA-07-0341 | 1425,1427 | Nesmíchat zdraví ani při přenosu změny | PARTIAL | PARTIAL | R07SEP | Ø |
| MA-07-0342 | 1425,1427 | Nesmíchat navazující události ani při přenosu změny | PARTIAL | PARTIAL | R07SEP | Ø |
| MA-07-0343 | 1425,1427 | Nesmíchat statistiky ani při přenosu změny | PARTIAL | PARTIAL | R07SEP | Ø |
| MA-07-0344 | 1425,1427 | Nesmíchat simulovanou budoucnost ani při přenosu změny | PARTIAL | PARTIAL | R07SEP | Ø |
| MA-07-0345 | 1427 | V principu přenést kompatibilní nastavení | NOT IMPLEMENTED | NOT IMPLEMENTED | R07SEP | Ø |
| MA-07-0346 | 1427 | V principu přenést jednotlivou ruční změnu | NOT IMPLEMENTED | NOT IMPLEMENTED | R07SEP | Ø |
| MA-07-0347 | 1427 | Přenos vést jako novou výslovnou operaci | NOT IMPLEMENTED | NOT IMPLEMENTED | R07SEP | Ø |
| MA-07-0348 | 1427 | Před přenosem vyžadovat preview | NOT IMPLEMENTED | NOT IMPLEMENTED | R07SEP | Ø |
| MA-07-0349 | 1427 | Přenos validovat | NOT IMPLEMENTED | NOT IMPLEMENTED | R07SEP | Ø |

## Důkazy

**Vazby §35.** [M 6632-L6667](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6632-L6667) IMP-001/002 → 0031, 0038–40, 0047 a MA-08-0002–03. [M 6669-L6687](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6669-L6687) IMP-003 → 0017–20, 0030–34 a 0053–60. [M 6689-L6706](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6689-L6706) IMP-004 → 0048–52 a §8.1. [M 6708-L6723](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6708-L6723) IMP-005 → 0241–42. [M 6725-L6760](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6725-L6760) IMP-006/007 → 0088, 0244–46 a 0319. Historické hranice jednotlivých změn nepřenášet beze zkoušky na celý dnešní produkt. Otevřené parametry jmen, checkpointů a retence viz [M 5782-L5787](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5782-L5787).

**R · Run a jednoduchý fork.** `create_empty_run_container_atomically` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L2271) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L2271), `create_branch_from_saved_revision_atomically` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L3483) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L3483). T01 otevřel po založení jedinou Timeline 1 s první revizí a čistým draftem. T02 při pozdním selhání zápisu neuchoval část agregátu. T03 založil více větví včetně vnořené, automaticky Timeline 2–4 a vlastní Alternative. Po načtení zůstala jediná společná revize, žádný vlastní záznam revize potomka, HEAD beze změny, oddělený čistý draft verze 0, bez nového checkpointu. T04 odmítl duplicitu. T05 ověřil preview, povinné potvrzení, starý požadavek a trvalost, T06 souběžné totožné potvrzení s jediným výsledkem. T15 stránkuje obě revize, ukazuje vlastníka sdílené revize a zakládá další větev ze staršího bodu. Hranice u samostatného zápasu viz [FIND-01-003](chapter_01.md#zjištění).

**F · Další cesty forku.** Materializace [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L3588-L3634) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L3588-L3634) a volba `fork_head_revision_id` pro větev i draft [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L3788-L3855) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L3788-L3855). T24 přes HTTP ověřil identitu hráče před vstupem prospektu, po něm, při vnoření a restartu, také neznámé ID a cizí Run. T25 používá původní HTTP `/run-containers/run/branches` s vlastním runtime pro potomka. Existující řádky při vytvoření zůstaly, nová větev začala se stejnými hráči. Po vstupu pátého hráče, Save a obnově W3 → W2 založila vlastní fork-cup, přijala čtyři hráče, vylosovala je, odehrála tři zápasy, zopakovala příkaz, ověřila přesný Replay jednoho zápasu a přidělila 30/30/60/100 bodů. Druhá linie zůstala ve W4, potomek přešel do další sezony. Obě přežily restart. To pokrývá konkrétní vývoj a turnaj. Změna všech pravidel, ruční změna atributů a fyzická deduplikace celé historie zůstávají k ověření.

**G1 · Gen II na C.** Managed HTTP, syntetický profil `synthetic-w52-w4-v1`. Rodič W2, cíl W1. Dirty draft, starý snapshot, cizí revize, chybějící souhlas a odlišné opakování skončily 409. Stejný příkaz po restartu vrací tentýž výsledek. Potomek má jinou větev téhož Runu, W1 → W2, rodič W2 → W3. Tři větve po restartu včetně vnuka ze sdíleného předka. Dvě samostatné kontroly `audit` bez kotvy dosáhly odpovídajících HEAD. Záměrné vynechání automatického převodu špinavého draftu v této akci samo nerozhoduje o M1306.

**G1+ · Doplňující vlastní HTTP kontrola C.** Stejné kroky jako G1 až po první GET potomka před jeho prvním příkazem, poté porovnat `target_revision_id`, `from_revision_id` v adresáři a `saved_head_revision_id` z `calendar-tour`. První dvě hodnoty shodné `saved-revision-ae87ec9a73b591486a223a05c996583a`, třetí `fork-saved-2d8f3bc07f9825e32b83643ea136a263`. `saved=true`, `draft_version=0`, W1. Identifikátory vznikají při běhu. `L5Runtime.fork` na [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/runtime_l5.py#L1409-L1430) interně z čistého HEAD, na [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L2097-L2153) i z ověřeného předka, zapisuje `g2_ledger_fork` bez kroků se zvolenou revizí jako rodičem. B nemá z této kontroly žádný výsledek Managed HTTP.

**V · Výběr a čtení.** `stage_viewer_branch_selection` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L5030) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L5030) a `save_viewer_branch_selection_atomically` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L6568) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L6576). T07 přešel clean → dirty, nenahradil Viewer, odmítl starou verzi, při Save 201 vytvořil revizi č. 2 s auditním ID a čistý draft, opakovaný prázdný Save 409. T08 ověřil uloženou revizi cíle. T09 odmítl již archivovaný cíl, T10 vrací celou transakci při pozdní chybě auditu. T25 publikoval teprve po Save druhé větve její ranking. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/models.py#L1139) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/models.py#L1139) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L2418) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L2418) stále ukládají `official_branch_id`. [M 6645](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6645) a [M 6697](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6697) jej výslovně připouštějí pro přechodnou kompatibilitu. V T07 je produktový pojem zaveden, rozsah všech veřejných rozhraní nebyl prověřen. Na C [_saved_view](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer.py#L194-L230) povolí jen registrovanou otevírací větev, při smíšené linii nebo jiném označení odmítne čtení. G5 ověřuje výchozí větev, nikoli přepnutí nativních potomků. Další průchod má ověřit odlišnou aktivní větev i pokus o archivaci právě zobrazované.

**Z · Verze a obnova.** Pro T07 [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L6991) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L6999) automaticky vytváří [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/run_revisions.py#L194-L212) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/run_revisions.py#L194-L212) souhrn s původní a novou větví. U ostatních typů změn ověřit srozumitelnost textu. `restore_branch_saved_revision_atomically` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L5478) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L5478). T11 po souhlasu vrátil samostatný checkpoint původního HEAD, novou revizi, obnovenou volbu Vieweru a auditní vazbu. T12 ověřil izolaci a rollback. T16 založil samostatnou revizi přípravy rankingu. T17 obnovil zachycený ranking na prázdné položky i zdroje, T18 nepovolil obnovu nezachyceného rankingu a zachoval historii i draft. T25 kontroluje ID checkpointu samostatně. `L5Runtime.restore` [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/runtime_l5.py#L1441-L1470) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L2168-L2196) zapíše novou revizi s rodičem ukazujícím zpět. G4 na C ověřil `authenticated_saved_parent`, obnovení W5 se dvěma uzavřenými edicemi na počáteční stav, návrat a restart, Replay bez kotvy 5 kroků / 7 revizí a závod s dalším zapisovatelem bez přepsání jeho draftu. Na C je oddělená cesta [ManualRuntime.restore_execute](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L633-L665), která naopak explicitně ukládá objekt checkpointu. Samostatné vytvoření checkpointu je jiná podmínka než dosažitelnost rodiče. L5 ukládá manifesty a kroky [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L1940-L1963), opakovaný obsah filtruje [_Sink.put_blob](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L185-L189). Pro 0249–50 je doložen dílčí mechanismus na použitých větvích, bez soupisu všech uložených bajtů.

**J · Admin, čtení kódu.** První volné jméno [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/run_branches.py#L36-L51) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/run_branches.py#L36-L51), kontrola názvu při zápisu viz R. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/SavedRevisionHistoryPanel.tsx#L620-L738) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx#L620-L738) vede z detailu k porovnání a k založení, [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/SavedRevisionHistoryPanel.tsx#L759-L799) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx#L759-L799) otevírá předchozí revizi z checkpointu. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/SavedRevisionHistoryPanel.tsx#L840-L891) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx#L840-L891) zobrazí návrh před souhlasem. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/SavedRevisionHistoryPanel.tsx#L916-L973) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx#L916-L973) vyžaduje přepis fráze RESTORE a zaškrtnutí. C [návrh jména](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/api/gen2ManagedFork.ts#L52-L57) a [C 294-L305](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedTourCareer.tsx#L294-L305) kontrolují adresář. G1 odmítl duplicitní název s okolními mezerami až při provedení. [Historie](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedSavedHistory.tsx#L42-L71) vede od uložené revize s časem k detailu, Fork a Restore vyžadují čistý stav. [Sportovní detail](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedSavedSport.tsx#L95-L194) čte dokončené sezony, týdenní údaje, edice a potvrzené zápasy. Potvrzení obnovy [C 456-L468](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedTourCareer.tsx#L456-L468). Tyto ovládací prvky nebyly v tomto bloku znovu proklikány v prohlížeči.

**Q · Porovnávání.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_cross_saved_comparison.py#L64-L88) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_cross_saved_comparison.py#L64-L88) a T13–14 prošly oba směry mezi Runy, totožný vstup a sdíleného předka s původním vlastníkem. Snapshot zůstal shodný. T15 ve větvi rozlišil změnu Vieweru a přidané komponenty. T23 je servisní test s vloženými záznamy, odlišil změněný ranking pomocí otisku. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedStatesComparePage.tsx#L25-L65) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedStatesComparePage.tsx#L25-L65) výchozím filtrem skryje nezměněné a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedStatesComparePage.tsx#L171-L230) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedStatesComparePage.tsx#L171-L230) otevře obě strany. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/savedEditionCompare.ts#L19-L74) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/savedEditionCompare.ts#L19-L74) páruje edice a porovnává i šampiona, [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedEditionCompareSection.tsx#L40-L124) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedEditionCompareSection.tsx#L40-L124) otevírá [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedMatchComparePanel.tsx#L45-L88) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedMatchComparePanel.tsx#L45-L88) s ID vítěze a skóre. Hodnoty jen pro zveřejněné zápasy, nezveřejněný výsledek není důkaz absence. Ještě ověřit dvě různé identity stejného jména a rozdíly po jednotlivých hráčích v UI.

**T19–22 · Hranice.** Starší rozhraní umí na výslovný požadavek zachytit `week_completed`, `admin_action_applied` a `season_rollover` s vazbou na rodiče. Next Match zopakovaný pod stejným příkazem vrátil tentýž nový checkpoint. Tím není rozhodnuto o periodických uživatelských záložkách. Pro M1300 ještě provést otevření, obnovu i fork kolem každého typu události a srovnat poslední neměnný výsledek.

## Testy

Vlastní izolované běhy 23. 12. 2026. Linux x86_64, Python 3.12.16, pytest 9.2.0, SQLAlchemy 2.1.6. Z každého pinu soubory zdrojů, testů a potřebné konfigurace, bez úprav. Z kořene takové kopie `PYTHONPATH=src:tests/api python -B -m pytest -p no:cacheprovider --tb=short --disable-warnings -vv` a přesné uzly níže po skupinách. T01–14, T15–23, T24–25 na B a C po 14/14, 9/9 a 2/2. Navíc na C G1–3 a G4–5 po 3/3 a 2/2. Testy vydaly varování. Jde o 25 a 30 společných testů. [§8](chapter_08.md) obsahuje ještě vlastní doplňkové testy, žádné dvojí započtení za kapitoly. G1+ navíc mimo pytest. Kladný test může potvrdit i omezení nebo odmítnutí.

| Klíč | Přesný pytest node | Odkaz na běžící variantu |
|---|---|---|
| T01 | `tests/application/test_empty_run_creation.py::test_empty_run_is_a_durable_product_root_with_one_viewer_branch` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L56) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L56) |
| T02 | `tests/application/test_empty_run_creation.py::test_late_draft_insert_failure_rolls_back_every_aggregate_member` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L241) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L241) |
| T03 | `tests/application/test_saved_revision_branch_creation.py::test_branch_from_saved_revision_shares_history_and_owns_clean_draft` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_saved_revision_branch_creation.py#L74) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_saved_revision_branch_creation.py#L74) |
| T04 | `tests/application/test_saved_revision_branch_creation.py::test_duplicate_custom_name_rejects_the_complete_branch_aggregate` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_saved_revision_branch_creation.py#L201) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_saved_revision_branch_creation.py#L201) |
| T05 | `tests/api/test_saved_revision_branch_review_api.py::test_reviewed_create_is_atomic_stale_safe_and_durable` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_branch_review_api.py#L37) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_branch_review_api.py#L37) |
| T06 | `tests/api/test_saved_revision_branch_review_api.py::test_concurrent_exact_confirmations_create_only_one_branch` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_branch_review_api.py#L210) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_branch_review_api.py#L210) |
| T07 | `tests/api/test_run_working_draft_api.py::test_viewer_branch_draft_and_save_api_boundary` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_working_draft_api.py#L70) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_working_draft_api.py#L70) |
| T08 | `tests/api/test_viewer_saved_revision_boundary_api.py::test_viewer_branch_switch_publishes_target_branch_saved_head_not_editor_revision` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_saved_revision_boundary_api.py#L107) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_saved_revision_boundary_api.py#L107) |
| T09 | `tests/application/test_run_working_draft_save.py::test_target_archived_after_staging_blocks_save_without_mutation` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_working_draft_save.py#L364) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_working_draft_save.py#L364) |
| T10 | `tests/application/test_run_working_draft_save.py::test_late_audit_failure_rolls_back_complete_save` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_working_draft_save.py#L402) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_working_draft_save.py#L402) |
| T11 | `tests/api/test_saved_revision_history_api.py::test_saved_revision_restore_api_requires_confirmation_and_returns_checkpoint` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_history_api.py#L281) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_history_api.py#L281) |
| T12 | `tests/application/test_saved_revision_restore.py::test_restore_is_scoped_and_rolls_back_a_late_write_failure` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_saved_revision_restore.py#L273) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_saved_revision_restore.py#L273) |
| T13 | `tests/api/test_admin_saved_cross_compare.py::test_cross_sources_same_source_swap_and_read_only` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_saved_cross_compare.py#L28) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_saved_cross_compare.py#L28) |
| T14 | `tests/api/test_admin_saved_cross_compare.py::test_shared_ancestor_requires_reachable_selected_branch` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_saved_cross_compare.py#L79) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_saved_cross_compare.py#L79) |
| T15 | `tests/api/test_saved_revision_history_api.py::test_saved_revision_history_api_supports_historical_branching` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_history_api.py#L93) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_history_api.py#L93) |
| T16 | `tests/api/test_saved_revision_history_api.py::test_independent_ranking_save_api` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_history_api.py#L568) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_history_api.py#L568) |
| T17 | `tests/api/test_saved_revision_history_api.py::test_saved_revision_restore_api_restores_captured_ranking_to_empty` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_history_api.py#L529) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_history_api.py#L529) |
| T18 | `tests/api/test_saved_revision_history_api.py::test_saved_revision_restore_api_rejects_uncaptured_ranking` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_saved_revision_history_api.py#L478) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_saved_revision_history_api.py#L478) |
| T19 | `tests/api/test_branch_checkpoints_api.py::test_capture_completed_week_branch_checkpoint_api` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_branch_checkpoints_api.py#L163) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_branch_checkpoints_api.py#L163) |
| T20 | `tests/api/test_branch_checkpoints_api.py::test_capture_admin_action_branch_checkpoint_api` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_branch_checkpoints_api.py#L189) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_branch_checkpoints_api.py#L189) |
| T21 | `tests/api/test_branch_checkpoints_api.py::test_capture_season_rollover_branch_checkpoint_api` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_branch_checkpoints_api.py#L209) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_branch_checkpoints_api.py#L209) |
| T22 | `tests/api/test_admin_branch_next_match_api.py::test_admin_branch_next_match_success_and_exact_replay` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_branch_next_match_api.py#L6) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_branch_next_match_api.py#L6) |
| T23 | `tests/application/test_saved_revision_history_comparison.py::test_comparison_classifies_component_and_metadata_changes` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_saved_revision_history_comparison.py#L98) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_saved_revision_history_comparison.py#L98) |
| T24 | `tests/api/test_native_fork_saved_player_identity.py::test_native_fork_saved_names_survive_birth_nested_fork_and_restart` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_native_fork_saved_player_identity.py#L42) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_native_fork_saved_player_identity.py#L42) |
| T25 | `tests/api/test_native_fork_public_continuation.py::test_public_native_fork_birth_matches_save_restore_restart_and_independence` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_native_fork_public_continuation.py#L147) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_native_fork_public_continuation.py#L147) |
| G1 | `tests/api/test_gen2_managed_fork.py::test_managed_historical_fork_exact_retry_and_independent_saved_play` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_fork.py#L33) |
| G2 | `tests/api/test_gen2_managed_recovery.py::test_sqlite_full_leaves_the_match_draft_retryable_and_old_save_intact` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_recovery.py#L141) |
| G3 | `tests/api/test_gen2_admin_draft_recovery_status.py::test_only_current_recovery_is_a_visible_redacted_admin_notice` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_admin_draft_recovery_status.py#L13) |
| G4 | `tests/api/test_gen2_admin_restore.py::test_gen2_http_restore_review_cache_and_competing_writer` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_admin_restore.py#L107) |
| G5 | `tests/api/test_gen2_managed_viewer_entries.py::test_actual_ranking_is_paginated_and_never_uses_future_awards` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_viewer_entries.py#L345) |


## Další PR a měřítko

Každý odkaz označuje vlastní důkaz k 23. 12. 2026. Otevřené Draft PR se nepočítají do B ani C. Stav se týká jen popsané vlastnosti, nikoli všech řádků s daným klíčem.

- **R76 · [#2376](https://github.com/Jasmetk0/squash-tour-beta/pull/2376) · [6ca5d94fb000d971505af52fa342b045504bdb22](https://github.com/Jasmetk0/squash-tour-beta/commit/6ca5d94fb000d971505af52fa342b045504bdb22) · PARTIAL vůči 0019–20, 0247–50.** Proti [84ddcd2d766e9634f12069e62759d7a99fd499e5](https://github.com/Jasmetk0/squash-tour-beta/commit/84ddcd2d766e9634f12069e62759d7a99fd499e5) ponechává [_set_window](https://github.com/Jasmetk0/squash-tour-beta/blob/6ca5d94fb000d971505af52fa342b045504bdb22/src/beta_engine/experiment_gen2/runtime_l5.py#L1560-L1572) živý neúplný konec slotu pro pozdější zápis. Převzaté měření z popisu PR, W52, 64 hráčů, dva sloty a 16 příkazů před Save. Při druhé hranici klesl počet čekajících objektů 32 → 18, objem 58 168 658 → 12 722 163 B, neodkazované verze 14 → 0. Replay 23 kroků. V [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L1656-L1667) je tento mechanismus čitelný také. Měření patří PR, nevypovídá o celé historii na C.
- **R82 · [#2382](https://github.com/Jasmetk0/squash-tour-beta/pull/2382) · [6dd254d9f0883bbd209c318e1b2d16c9b1005d6a](https://github.com/Jasmetk0/squash-tour-beta/commit/6dd254d9f0883bbd209c318e1b2d16c9b1005d6a) · NOT YET AUDITED pro funkce §7–8.** [Diagnostika](https://github.com/Jasmetk0/squash-tour-beta/blob/6dd254d9f0883bbd209c318e1b2d16c9b1005d6a/docs/testing/GEN2_DETERMINISM_TRACE.md) proti [004e4e7ac9e760e7ca394d47796548fb5435fe39](https://github.com/Jasmetk0/squash-tour-beta/commit/004e4e7ac9e760e7ca394d47796548fb5435fe39) nemění produkční Save. [L 28](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md#L28) popisuje 21/21 shodných pozorování Windows/Linux, 48 hráčů, W61, seed 2030001. Oddělený běh [51194380037](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194380037) viz [N 99](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L99). Tyto hranice nejsou uživatelské checkpointy. Výsledek není důkaz parity historických kariér.
- **R89 · [#2389](https://github.com/Jasmetk0/squash-tour-beta/pull/2389) · [20560a34cb09146e6f880b583cd6fb0ed93ef836](https://github.com/Jasmetk0/squash-tour-beta/commit/20560a34cb09146e6f880b583cd6fb0ed93ef836) · IMPLEMENTED & VERIFIED jen pro krátký Windows audit s čekajícím WAL.** [51286447412](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51286447412) má 3/3 úspěšné joby, včetně dvou kontrolních variant. Viz [registr, řádek #2389](source_registry.md) pro přesné logy, opravený reader a souborové rozdíly. Na C se při CLI auditu změnily bajty při shodném logickém otisku, opravená varianta zachovala DB a WAL. Oprava není na C. Otevření revize v Adminu, publikace ve Vieweru a interní CLI audit mají různé vstupy.

**Dlouhodobý provoz · 0019–20, 0245–51, 0324–28.** [F a FIND-01-001](chapter_01.md#zjištění), [N 64-L74](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L64-L74). Jen C, měřená FAX v0.3, v2, 1 040 hráčů, S0 příprava a dvě odehrané sezony po 75 + Finals. Po 10 516 zápasech následný Full Replay bez kotvy překročil 8 GiB (8 199,96 MiB, `full_replay=null`). Chybí úplný výsledek Replay. Nelze odtud dovodit ztrátu historie ani limit všech kariér. Viz MA-01-0016 a D04/D07 v registru. Doplnit ověření úplné historie, špičky paměti a nákladů otevření, forků, obnovy a stránkování samostatně.

## Nálezy

- **FIND-07-001 · P1 · 0055, 0057 · ARCH.** Na B i C služba [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_branch_creation_service.py#L89-L110) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_branch_creation_service.py#L89-L110) přidělí u větve vyžadující vlastní kořen nové ID. F ukazuje podmínky a vazbu na draft. G1+ potvrzuje rozdíl HEAD přes nativní HTTP na C. Odkaz na společný původ zůstane, ale spotřebitel spoléhající na totožnost HEAD dle M1294 nemůže porovnat ID přímo. Bez důkazu o změně výsledku nebo ztrátě dat.
- **FIND-07-002 · P1 · 0088, 0246 · ARCH a UX Admin.** Rozpor s požadavkem samostatného checkpointu je v implementaci L5 na B i C, na C navíc potvrzen typ ochrany G4. Návrat k rodiči fungoval. V seznamu samostatných bodů nelze předpokládat existenci stejné položky jako po T11. Ověřit chování po dalších obnovách a při exportu.
- **FIND-07-003 · P2 · 0047–52 · ARCH a UX Viewer.** Přechodný interní název ukazatele je doložená migrační výjimka. Samostatným omezením je odmítnutí neregistrované větve na C, viz V. Pro Admin je důležité poznat, kterou uloženou revizi veřejnost doopravdy dostane.

## PROPOSAL · k posouzení Radimem

- **PROPOSAL-07-001** · U 0055–57 při přejímce zobrazit zdrojové ID, HEAD a základ draftu vedle sebe. Odhalí záměnu původu za novou revizi. Přidává technické údaje. Stačí je zobrazovat jen v detailu kontroly?
- **PROPOSAL-07-002** · U 0088 prověřit jednoznačně pojmenovanou samostatnou záložku nad existujícím rodičem. Nevyžaduje kopii sportovních dat, vyžaduje konzistentní export a retenci vazby. Má být dostupná i po několika navazujících obnovách?

## Residual R07ISO/VIEW/BOUND/CHECK/RISK/DRFT · §7.1–3 · 23.12. 19:18 CET

**R07ISO:** reuse T24/T25 and G1 exact evidence of independent saved branch state/players and subsequent progression; C [native fork staging](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_fork_staging.py#L152-L160) retained nonplayed/group withdrawal receipts and separately scoped events; B/C [native fork runtime reducer](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_fork_runtime_reducer.py#L132-L173) restores Health root, player health source/edits, routes exact sporting context. Current player projections retain form, fatigue, skill, health authority state (§9/11), not evidence of full manual alternative attribute and Health evolution, or correct all career stats (T21-1). Policy/configuration branch source hashes and scoped operations partial (§3/R03ISO and explicit all-branch calendar extension exception). P 0008 and 0010–15. No new test or claim latest #2391–95 inheritance.

**R07VIEW:** existing V/T07–10/T25 explicit stage+Save for B/C stock Viewer and archive/cross-compare branch scope; C managed Viewer has separately authenticated lineage/pointer but parity incomplete. [FullSimulation global lease](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/full_simulation_execution_guard.py#L41-L72) scopes actual lease to Run/Branch/command and not Viewer designation; [task queue](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/full_simulation_tasks.py) explicit start/recover ownership, no Viewer-priority sort identified. Legacy official-branch labels/eligibility and public-vs-admin source not full equality of all operations. P 0026–28/44–45: narrow actual simulation/compare/history not determined by public selector, but broad invariant not exhaustively tested. No product Branch archive command in real router/UI; T09 rejects already archived target, does not verify active public branch must be replaced before archive. N 0046 scoped to absent archive operation; no actual forbidden archive proved. No archive/delete action performed.

**R07BOUND:** [Managed fork review](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_fork.py#L101-L128) requires clean saved source and exact authenticated lineage, accepts selected Saved revision ID regardless of week label; actual fork materializes new root (prior G1+ mismatch unchanged). [RunWeekMatchCheckpointPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunWeekMatchCheckpointPanel.tsx#L263-L283) real Save review can be done after schedule adoption or individual matches as necessary, saves all outstanding changes in Branch. §1 T1 native match save/reopen, T22 legacy Next Match checkpoint, §3 V38 actual completion/closure/save. P 0061/62 and 0068–73/76: existing saved before/after state around match, round/tournament range and season boundary, full supported open/restore/fork at every boundary not proven, including mid actual native match/turnament. [Legacy checkpoint routes](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/branch_checkpoints.py) explicit capture current/initial/event/week/rollover/admin-action, only simulation_run_id and command ID (no user-defined name). No manual named bookmark at any supported Saved position on stock or native path (N 0063), not same as named branch. §24 import creates standalone original IDs from archive, rejects existing Run collisions, no before-import snapshot of affected existing Run (N 0078), after import verified restored Saved revision(s) via V34/36, P 0079; no in-place replacement. §16 live return points and persisted CAS checkpoint only in legacy live service; whole native slot saves matches not arbitrary mid-computation state. P 0083 recovery tied to saved state for supported live path, not unpersisted half-rally.

**R07CHECK/RISK:** [checkpoint boundary declarations](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/checkpoint_boundaries.py) explicit capture-only event/week/season etc, match/round capture declared future; legacy command completion checkpoint after Next Match/Round/Week/Full Season separate from automatic period just for chronology. T19–22 do not prove global non-periodicity; modern Saved revision per Save, no explicit periodic named checkpoint path located. P 0084–86 (not confuse actual technical recovery anchors with user bookmarks D07). T11/G4 Restore guard and prior same-head checkpoint defect 0088 still incorrect. No generic historical regeneration/forced past draw override, no separate safety bookmark for those risk operations nor import-existing scenario (N 0089–91, §15 R15EDIT and §24). No fabricated safety checkpoint from generic immutable parent.

**R07DRFT:** [RunBranchCreationService](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_branch_creation_service.py#L76-L112) creates new branch and clean draft rooted on selected saved history; conditional materialized fork revision. C native actual review explicitly raises Save the Working Draft before reviewing a Fork, exact G1 dirty refusal; no separate fork-from-draft action. N 0092/95, P 0093/94/96 existing clean Saved fork leaves parent separate and future Save explicit, but no required transfer of the uncommitted changes or guarantee of exact initial Saved identity on special paths (§7 G1+). A draft transfer must validate source and new identity, preserve original Saved and require explicit Save only in target. Recommend lightweight new branch with cloned draft receipt rooted in immutable Saved predecessor, no hidden source Save. No implementation here.

First §7.1–3 recorded U reconciled; next §7.4. No duplicate test or new requirement IDs.


## §7.4 · zásah do odehrané minulosti, první residual

**R07PAST (0099–0105):** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/SavedRevisionHistoryPanel.tsx#L916-L975) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx#L916-L975) exact Restore dialog has expected source HEAD/draft/Viewer ID, typed phrase, separate confirmation and Cancel. It explicitly states later history is not deleted. Both pins have separate Fork review (L840–899), and C [ManagedManualHistory](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedManualHistory.tsx#L60-L80) explicitly preserves former history on Restore; earlier T/G1 and §3 V22/V38 establish selectable Saved alternatives and separate completed play, not a combined mutation+alternative witness. P for separate confirmation/cancel and manual continuation/fork from historical Saved, which can retain prior future rather than publish it as active HEAD. N 0102 for explicit *deletion* of downstream history; existing operation deliberately creates new revision and retains recoverability according to §7/8 evidence. This is not a request to physically erase immutable records; the product-level invalidate-and-regenerate choice M1312–18 is not a general Admin workflow and cannot be inferred from Restore. Existing safety checkpoint discrepancy FIND-07-002 remains.

**R07HARD (0106–0125):** reuse [§15 R15EDIT](chapter_15.md#důkazy) (both pins: canonical frozen Main replacement preview/commit, no arbitrary post-play rewrite). Actual [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/draw_revision_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/draw_revision_authority.py) builder methods cover frozen vacancies/WC/LL/ordinary fallback with exact phase and lineage validation. No strategy to transfer played match score/wins/losses/progress to new identity or to zero all causally affected matches; therefore N for associated cascade, critical state, full impact review and recomputation (even though ordinary projections exist). [§21 T21-1](chapter_21.md) already shows native career read not equivalent to canonical sporting facts when awards differ; [§18 T18-3](chapter_18.md) concerns distinct Disciplinary Zero, not hard replacement. No evidence that a hard override actually corrupts result history: missing supported operation, not a reproduced corruption. N for complete validated hard override, not for valid pre-play repair. Prize money remains outside near-term release scope M3918 but still part of the future approved hard override.

**R07ATTR (0126–0178):** [§11 MA-11-0323–0325 and evidence B](chapter_11.md#důkazy-a-reprodukce): initial pool edit in both pins is preparatory, canonical 57-attribute effective-week mutation / lock and historical solver absent. [ManualPlayerAttributeOverrides](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/talent_models.py#L98-L135) seven 20–99 generation override values, not weekly 0–200 canonical attribute change. [SavedPlayerIdentityPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedPlayerIdentityPage.tsx#L145-L160) explicitly marks historical attribute development unavailable. Same symbols on B/C. Cross-search for historical attribute, rewrite/regenerate history, and attribute backfill found only historical inspection/read, cohort/health initialization, qualifier backfill and a future diagnostic feed; none is a historical development command. P 0133–34 only because manual Restore/Fork and alternative simulation can create distinct future, no backwards solver. N 0126–32 and 0135–78: no orange warning + choose immediate/backfill for large canonical attribute change, exact/preserved-similar modes with locked entry/draw/score/RET/W/O/ABN/ranking and soft-state objective, or multiple candidate attribute paths parameterized by starting week. [§17 R17RCN](chapter_17.md) search generates single-match candidate outcomes from frozen input and stops when enough found, not historical attribute paths, cross-week joint constraints or calibrated p/alpha. Technical Replay with unchanged inputs is not solve-under-changed-input exact-sport-facts mode. Explicit M1329–39 says first version/pre-alpha; do not silently reclassify as future merely because hard to implement. M1343 defers only two independently configurable axes.

**Názor auditora (nezávazné):** resolve native ordinary simulation and correct historical Saved reads/identity before a full retroactive solver. The three historical attribute modes are an additional explicit Master requirement (M1329–39), not a newly invented PA gate; if scope must be staged, ask owner for a scope decision rather than mark missing feature complete. A safe architecture could start with an immutable correction plan bound to a source Saved revision, causal affected-fact set (including H2H, awards, health and ranking), separate optional alternate branch, invalidation of the active projection only and transparent provenance of preserved prior history. Never use raw match reassignment or SQL delete to emulate supported correction. Distinguish exact official facts from soft states without altering approved sports rules. Demonstrate one small end-to-end correction/fork with both parent and child visible before a historical optimization solver; no implementation or new test in this tranche.

80 B/80 C previously U assessed; 8 P, 72 N each, V unchanged. Continue 0181–0198 development protection then §7.5–10.


## §7.4–8 · development, archivace, kandidáti a porovnání

**R07DEV (0181–0198):** reuse §11 D and its exact previous synthetic growth probe (no rerun). [B develop_and_recover](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_sporting_week.py#L135-L241) and [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_sporting_week.py#L172-L293): actual direction based on age, development timing, OVR below potential, per-attribute group, deterministic rate/roll; decline and plateau explicit, clamp 0–200. I 0182–85,0189 for permitted directions, age and stochastic factor, not calibrated rates or verified all pathways. Match count influences recovery/sharpness, form enters rate; health and workload influence adjacent match/weekly state channels (§11 F/H) but not explicit growth-rate terms here (P 0187/88). Training producer absent (N 0186). P 0181/90: deterministic monotonic directions per week and bounded values exist, not an absolute change-speed constraint or anti-oscillation invariant spanning historical solver (absent). Model clamping absolute attribute range is not development velocity cap. No orange/red history warning, shared reconstruction validator or means to prevent manual above-limit historical edit (N 0191–95); no independent regen scope/preservation axes 0197–98, explicitly future. Do not equate RNG reassignment or changing an annual growth threshold with approved manual calibration.

**R07ARCH (0201–0207):** B/C search for branch archive/unarchive/delete/reactivate domain/API operations returned export/import and read-only season archive, not lifecycle transitions; existing archive status guards T09 are not an Admin Archive command. [Run branch archive transport](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/run_branch_archive.py) with [§24](chapter_24.md) V34–37/45–47 and legacy historical checkpoint API witness preserves scoped history/checkpoints through standalone export/import (P 0202/03), but rejects archived Branch and any Task-history row in v1; cannot reactivate current archived object or trunk state. N lifecycle archive, reactivate, enforce archive-first, permanent deletion with confirmation. Nonexistence of delete API is not implementation of archive-first + explicit-confirm delete. No actions taken on actual branch data.

**R07CAND (0209–0232):** M1355–69 batch alternate Branches is distinct from single-match Lab and reconstructions. [C staged single-match reconstruction](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/authoritative_run_simulation_driver.py#L2980-L3101) and B equivalent as read in §17 R17RCN: derived candidate seeds, full match rolled back, exact source receipt, count, private result. UI [L1334–1364](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AuthoritativeSimulationPanel.tsx#L1334-L1364) selects first candidate on preview success (not automatic commit); candidate count 1–20 and no named checkpoint. P 0210/11/14/15/28/29 for these narrower semantics, not an alternate career branch. N for technical batch checkpoint, durable independent same-Run Candidate Branches, time/storage estimate specific to this batch, retention, recovery after closing/crash, no auto-select/delete across candidate branches, adopt/Viewer/simulate/archive/delete/Save conversions. §17 edit/regenerate discards original match preview, distinct from required durable results. User explicitly deferred batch alternates from first PA M6421, so do not mark as a blocker of ordinary simulation. Architecture suggestion: ephemeral candidate results in a separate namespace tied to immutable start revision and deterministic per-candidate seed; retention and cost estimates before work; explicit adoption into ordinary branch and Save, not automatic publication.

**R07VERS (0237–0251):** B/C [SaveWorkingDraftRequest and SavedRevisionHistory schema](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/schemas.py#L266-L313) carries draft CAS, ID, kind, generated change_summary, timestamps; no user-assigned version title/note input. Restore reason or new Branch display name not same as named SavedRevision. N 0237/38. [B L5Store](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/l5store.py#L157-L228) and [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/l5store.py#L249-L266) content-addressed SHA256 PK plus INSERT OR IGNORE, compressed canonical bytes, verified inflation. B [window](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/experiment_gen2/runtime_l5.py#L1053) updates component manifest and C L1656–67 refinement, parent roots and segment pages reuse. P 0249/50 B (C P unchanged) and 0251 both: deltas/physical dedup/lossless compression actual native L5, not every stock version storage path and no new proof memory target or every record; cold compaction original failure pattern §25, independent #2392 entry compression not in pins. D07 history quantity unaffected by byte compression. No rerun.

**R07CMP (0256–0296):** B/C existing T13–15/T23 exact tests, not repeated. [Same-Branch comparison](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedStatesComparePage.tsx#L100-L154) selects arbitrary reachable revisions, not checkpoint IDs; checkpoint list opens corresponding revision (§7 J), P 0256/0284. Explicit notice saved timestamp is not simulation position; no clear exact sport-time label per selected state A/B (N 0285). [L226–248](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedStatesComparePage.tsx#L226-L248) explains hash rows are not semantic fields; N 0269–74/0279–80 (attribute/potential/form/fatigue/health/career/points/rank actual values). [Edition diff fields](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/savedEditionCompare.ts#L19-L75) ID map exact, counts and champion/finalist, [match comparison](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedMatchComparePanel.tsx#L45-L88). P 0276/81/82 limited participants/Edition-level fields/config metadata, not full roster/eff rules. No false reconstructed values. [Cross-Run UI](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedCrossRunComparePage.tsx#L75-L95) explicitly names not joined by similar name, [service](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_cross_saved_comparison.py#L64-L88) independently authenticates both revisions, joins top-level component keys only, marks added/removed and JSON metadata diff preserving missing/null. P 0292/94–96 because no name pairing and honest partial comparison, not full semantic object mapping or explicit each incomparable entity. [Cross source](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedCrossRunSource.tsx#L67-L68) timestamp explicitly not sport-time, N 0293. Both pins same read contracts in inspected files. Recommendation: bind both actual RunCalendar and branch/revision clocks, then optional explicit identity mapping with unmatched side list; do not infer identity or divergence from displayed names or hash alone. Cross-Run advanced comparison postponed per M6421, does not justify delaying PA basic history.

72 B / 70 C U assessed, V unchanged; next §7.9–10 remaining U38/35. 


## §7.9–10 · mapa, historie a nepřenositelné sportovní kauzální stavy

**R07MAP (0299–0310):** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/SavedBranchMap.tsx#L12-L147) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedBranchMap.tsx#L12-L147) actual read-only selectable metadata lineage: rejects duplicate/foreign IDs and cycles/self-links, depth traversal, name+ID sorting, distinguishes Saved fork revision vs legacy checkpoint, warns unresolved. Each lane shows name, ID, selected/readonly/status, recorded divergence ID and Saved HEAD; no sporting week label from HEAD (N 0305). **FIND-07-004** (P2 UX, static both pins): parent [SavedRevisionHistoryPanel L473–478](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx#L473-L478) passes viewerBranchId & officialBranchId, but SavedBranchMap destructures neither (L98–100), rendering only local selecting badge. Thus no designated Viewer badge *on map* (N 0307), not evidence of wrong public branch. Name sorting means no sport/value privilege in map (I 0308), real recorded topology (I 0309), no time-based divergence geometry (P 0310). I 0302–04/06 for exact depicted metadata, not visual/temporal timeline. P 0299–301: HistoryPanel uses selectBranch and exact paginated history of chosen Branch but not central integrated sport/technical timeline across all native/stock tasks. §3 R03NAV prior cross-reference preserved. This advanced map is later scope M6421; selected Branch vs public pointer still essential.

**R07HIST (0311–0328):** [B/C HistoryPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx#L509-L619) loads reachable revision pages, filters kind/origin/search over loaded subset explicitly, shows generated change summary and JSON read-only, separate close-detail. [B SavedTourCalendarPage](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedTourCalendarPage.tsx#L28-L60) actual season index and week filter and event links, [SavedTourEditionPage](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedTourEditionPage.tsx#L129-L146) match table actual round and link, but separate routes not full integrated History detail. P B 0311/12/13/15 and both 0314 (round labels/edition results, not full timeline traversal); C existing I 0311/12/13/15 J retained because [ManagedSavedHistory](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedSavedHistory.tsx#L48-L69) actually loads selected Saved revision with S/W and links exact scoped ManagedSavedSport seasons/publications/editions/matches, paginated match/rally detail. No implication of full native round grouping. P 0316/18 revision kind/change summary and separate Task history; no consolidated typed all simulation and manual-event timeline. N 0317 no import-specific navigable event layer in this view; standalone archive receipt is separate (§24). I C 0323 via same stock contextual Compare with recorded parent/selected Saved revisions L622–655, not a native Managed History semantic Comparison. I 0324/27 map shows branch metadata only and selected Branch detail separate, no all matches at once. N 0325–26 zoom levels and collapsible branch graph (closing a revision detail is not tree collapse). P 0328 iterative traversal and depth clamp18, paging histories, unmeasured readability of many branches and long timeline. No added test. Recommendation: preserve precise scope and add public badge/actual clock first, later query-backed viewport and type-based timeline.

**R07SEP (0337–0349):** T25/G1/G1+ remain narrow actual isolated continuation and identity evidence, not universal transfer invariant. Cross-state Comparison is read-only and the archive importer restores original exact IDs into standalone Run only, rejects collisions (§24). Search both pins for branch merge/transfer/cherry-pick operations found transport/archive strings and no explicit cross-branch setting/single manual-change transfer command. Thus P 0337–44 (isolated ordinary history for results/ranking/player state/fatigue/health/events/stats/future, not proof of safe explicit transfer) and N 0345–49 compatible settings/manual operation, explicit command, preview and validation specifically for this action. Existing scoped package apply/override preview (§3/4) is not cross-branch transfer even when source value coincides. No evidence that a transfer mixes facts; unsupported operation. Non-binding recommendation: transfer *new command*, not historical state: compare target policy/component base fingerprint, re-evaluate compatibility, show target impacts, explicit new revision retaining independent outcomes, reject changes whose target dependencies are invalid. Never merge divergent results, points, player or health histories, consistent with M1425–27.

**§7 closure of recorded inventory:** 349 unique IDs, E317, 317/317 assessed B/C, V17/13 unchanged. 38 B /35 C final U resolved. All recorded items considered; this is audit completeness of §7, not conformity. Future map/candidate branches and explicit first-version historical attribute requirements remain separately marked; no new sports decision. Next §8. 
