# 09 · Generování hráčů

[Rejstřík](chapter_index.md) · [Metodika](README.md) · [Piny a rozhodnutí](source_registry.md) · [Master v90 §9](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1491-L1703) · [§1](chapter_01.md)

**23. 12. 2026 · první průchod.** Admin na obou revizích přijal čtyři hráče, oddělil potvrzení od Save a po restartu vrátil stejný stav. Při kombinaci zámku pole a regenerace jsem u stejného ID naměřil změnu uzamčené hodnoty z 99 na 60. V odděleném starším registru se navíc ztrácí omezení země u prázdné sezony. Startovní generátor používá pevný počet a přímý odhad schopnosti. V prozkoumané nativní cestě C se další ročníky samy nedoplňují.

**N = 542 · E = 484.** Audit B 484/484 (100,0 %), C 484/484 (100,0 %). Ověřeno B 1/484 (0,2 %), C 1/484 (0,2 %). Ověřená výjimka 0010 říká jen to, že Run může mít méně než tisíc hráčů. Všech 484 evidovaných účinných položek posouzeno na obou pinech; nejde o odhad připravenosti.

| Stav | B | C |
|---|---:|---:|
| IMPLEMENTED & VERIFIED | 1 | 1 |
| IMPLEMENTED | 63 | 65 |
| PARTIAL | 328 | 330 |
| INCORRECT | 24 | 25 |
| NOT IMPLEMENTED | 68 | 63 |
| UNDECIDED | 56 | 56 |
| SUPERSEDED | 2 | 2 |
| NOT YET AUDITED | 0 | 0 |

ID 0001–0542 jsou souvislá, další volné 0543. Kontrola jako v metodice, sedm buněk, prefix `| MA-09-`, B/C ve čtvrté a páté buňce. E vynechává otevřené a nahrazené. Audit zahrnuje prvních pět stavů.

## Jak číst rozsah

- **B** je `buuk` `fa4cd02dc5227768f75b3d12d3501a40ded30a68`. **C** je společný kandidát `ae7f73098186bfb709db4db2ce9c1b5c27e51ef3`. M udává přesné řádky shodného blobu v90 `d06f5a96c7dde3f322270f3f9d94c0ddfaeed15c`. Metodika odpovídá [základu #2390](https://github.com/Jasmetk0/squash-tour-beta/blob/d465eb614c3d37ea80986dd33d22b9b48122791f/docs/coordination/master_audit/README.md#L1-L47). Prošel jsem včetně výčtů, souhrnů a výjimek M1491–1703, všech 11 nadpisů. Doplňkové výjimky jsou na konci inventury. Čísla bez prefixu odkazují na MA-09-NNNN. Čárky v M spojují výskyty téhož pravidla.
- Bez značky platí rozhodnutí v rozsahu oddílu. **~** je prozatímní směr nebo kalibrační cíl, **+** cílová či výslovně volitelná schopnost. Otevřené hodnoty a otázky k měření jsou UNDECIDED, stejně jako odložená volba 0494. Již rozhodnuté chování čekající na měření zůstává v E. Podle M1493 jsou věk, velikosti a vstup defaulty Official Runu v nastavitelné policy. Schopnosti enginu, pravidla dat a UI platí obecně. §9.1 M1499 je minimum jen pro testovací FAX, M1503–1509 jsou varianty k testování. M1511 v72 upřesňuje v83.
- §9.2 M1525–1557 je v87. M1533 a PAQ-042 M5950 zachovávají pro v87 ranking prozatímně, M1559 rozhoduje základní první verzi. V57 jako výchozí trigger nahradila 0056, původní historie je dál závazná v 0065–0070 a 0538. Ruční vytvoření v M1614 je rozhodnuté v principu. Otevřená je jen inicializace v mezích M1539. Zásahy do samotného přechodu zůstávají otevřené. Zdravotní výjimka v72 trvá podle M1567 a M6260. Juniorské MS je mimo první verzi. Plný Viewer není podmínkou první verze podle M6183.
- §9.3 import v70, §9.4–5 v77, §9.6 v78, §9.7 v79, §9.8 v83 a §9.9 v84 jsou kontrakty pro pre-alphu. M1654 je dočasné vývojové pravidlo. M1635 uvádí dříve otevřené Automatic, M1652, M1692 a M6391 otázku uzavírají. Obecné skupiny zůstávají otevřené. M1669 popisuje tehdejší omezení první kohorty, rozšíření transakce nemění sportovní pravidla. M6385 dovoluje konkrétní stav hráčů v Package, neřeší alternativní startovní recept. M1571 připouští jednoduchý první model. M1595 nepředepisuje mapování sloupců, M1654 globální registr ani M1658 konkrétní úložiště.
- Vazby na [PAQ-038–044](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5944-L5952), M5896/5899/5904, M6043, M6079, M6095 a [§27.19–21](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5124-L5154). Dále M5283, M5702, M5802, M6333/6340/6347, M6373–6387, M6391 a [§31.41](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6407-L6434). MA-01-0005/0008 jsou širší cíle. Zde se počítají jen dílčí pravidla §9. PAQ-044 pro zásah do odehrané minulosti není totéž co Undo náhledu. M1501 uvádí 1955–1985 pro start 2000 přibližně, věk se počítá z týdne. Kalibrace mimo tento audit.
- Důkazy mají společný klíč nebo pořadí **B / C**. Ø je bez přiřazeného důkazu, ≠ označuje související, nedostatečný podklad. Ve sloupci PR je Ø vždy NOT YET AUDITED. P5, P6, P8, P9 mají vlastní tabulku. U položek bez dostatečného důkazu zbývá provést podmínku i její výjimku ve vyznačené cestě včetně hranic, uložení a oprávnění. Statické závěry IMPLEMENTED platí jen pro definovanou kontrolu ve sledovaném toku. PARTIAL kredit omezuji na popsaný výsek. INCORRECT stačí protipříklad v uvedeném rozsahu, sám nevypovídá o všech cestách.

## Inventura

### 9.1 · Rozsah, počáteční pool a testovací ranking

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0001 | 1493 | Konfigurovat věkové hranice v Player Generation/Lifecycle Policy | PARTIAL | PARTIAL | A | Ø |
| MA-09-0002 | 1493 | Konfigurovat velikost generací | PARTIAL | PARTIAL | H | Ø |
| MA-09-0003 | 1493 | Konfigurovat pravidlo vstupu na Tour | PARTIAL | PARTIAL | T | Ø |
| MA-09-0004 | 1497,1499,1678 | Před S1 vytvořit pool dosud neukončených kariér | PARTIAL | PARTIAL | A | Ø |
| MA-09-0005 | 1497,1499,1678 | Věk ve výchozím poolu nejméně 15 let | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-09-0006 | 1497,1499,1678 | Věk ve výchozím poolu nejvýše 45 let | IMPLEMENTED | IMPLEMENTED | A | Ø |
| MA-09-0007 | 1499,1678,1680 | FAX vyžaduje ≥1 000 ne-retired s 15. narozeninami před W1 · PAQ-006/038 | PARTIAL | PARTIAL | R09OPEN Ø / N≠ | P6/P5 |
| MA-09-0008 | 1499,1678,1680 | Připustit v minimu vedle profesionálů i prospekty bez klasifikace | PARTIAL | PARTIAL | T | P6/P5 |
| MA-09-0009 | 1499,1678,1680 | Hráče s 15. narozeninami při otevření W1 přičíst zvlášť, nikdy do minima | PARTIAL | PARTIAL | A | Ø |
| MA-09-0010 | 1499,1678,1680 | Nevynucovat minimum FAX v každém Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | A | Ø |
| MA-09-0011 | 1501,1674,1676 | Použít stejný Country Model V1 pro start a intake · §5 | PARTIAL | PARTIAL | H | Ø |
| MA-09-0012 | 1501,1674,1676 | Použít populaci roku narození, nikoli pouze současnou · PAQ-039 | PARTIAL | PARTIAL | A | Ø |
| MA-09-0013 | 1501,1674,1676 | Použít historické generační vstupy dané kohorty | PARTIAL | PARTIAL | A | Ø |
| MA-09-0014 | 1501,1686 | Kalibrace věkového rozložení | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0015 | 1501,1686 | Kalibrace rozložení zemí | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0016 | 1501,1686 | Kalibrace rozložení potenciálu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0017 | 1501,1686 | Kalibrace vstupů na Tour | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0018 | 1501,1686 | Kalibrace dosavadního vývoje | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0019 | 1503,1511 | Před W1 porovnat tři varianty Official Rankingu nad stejným rosterem · PAQ-136 | NOT IMPLEMENTED | NOT IMPLEMENTED | R09OPEN R≠ | P6/P5 |
| MA-09-0020 | 1503,1511 | Volba FAX canonu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0021 | 1505 | Přenést výslovný základ bodů a pořadí | PARTIAL | PARTIAL | R09OPEN R≠ | P6/P5 |
| MA-09-0022 | 1505 | Uchovat původ tohoto základu | PARTIAL | PARTIAL | R09OPEN | Ø |
| MA-09-0023 | 1505 | Vázat jej na pravidla platnosti | PARTIAL | PARTIAL | R09OPEN | Ø |
| MA-09-0024 | 1505 | Nepřidat fiktivní výsledky | PARTIAL | PARTIAL | R09OPEN | Ø |
| MA-09-0025 | 1506 | Jednorázově vytvořit či simulovat předsezonní turnaje | NOT IMPLEMENTED | NOT IMPLEMENTED | R09OPEN R≠ | P6/P5 |
| MA-09-0026 | 1506 | Odvodit umístění a body | NOT IMPLEMENTED | NOT IMPLEMENTED | R09OPEN | Ø |
| MA-09-0027 | 1506 | Připustit vstupy podle tehdejší síly bez rekurze | NOT IMPLEMENTED | NOT IMPLEMENTED | R09OPEN | Ø |
| MA-09-0028 | 1506 | Viditelně označit předhistorii | NOT IMPLEMENTED | IMPLEMENTED | R09OPEN | Ø |
| MA-09-0029 | 1506 | Nezapočíst přípravu jako další sportovní sezonu | NOT IMPLEMENTED | PARTIAL | R09OPEN R≠ | P6/P5 |
| MA-09-0030 | 1507 | Přestávka se společnou výjimečnou policy zmrazení pořadí a bodů | NOT IMPLEMENTED | PARTIAL | R09OPEN | Ø |
| MA-09-0031 | 1507 | Přejít z ní na běžný režim | NOT IMPLEMENTED | PARTIAL | R09OPEN | Ø |
| MA-09-0032 | 1507 | Nepřidělovat všem individuální zdravotní PR | NOT IMPLEMENTED | PARTIAL | R09OPEN | Ø |
| MA-09-0033 | 1509 | Volit variantu jen před W1 | NOT IMPLEMENTED | NOT IMPLEMENTED | R09OPEN | Ø |
| MA-09-0034 | 1509 | Regenerovat variantu jen před W1 | NOT IMPLEMENTED | NOT IMPLEMENTED | R09OPEN | Ø |
| MA-09-0035 | 1509 | Po startu porovnávat z předstartovního bodu přes branch · §7 | PARTIAL | PARTIAL | R09OPEN | Ø |
| MA-09-0036 | 1509 | Začít Finals Race od nuly bez předsezonního přenosu | PARTIAL | IMPLEMENTED | R09OPEN R≠ | P6/P5 |
| MA-09-0037 | 1509 | Přesné body variant | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0038 | 1509 | Expirace variant | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0039 | 1509 | Matematika přechodu variant | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0040 | 1511,1633,1674 | Připravit svět i bez kompletní simulace minulosti | PARTIAL | PARTIAL | S / S+G | Ø |
| MA-09-0041 | 1511 | Zadat dřívější zranění | PARTIAL | PARTIAL | R09HEALTH | Ø |
| MA-09-0042 | 1511 | Zadat zhojení | PARTIAL | PARTIAL | R09HEALTH | Ø |
| MA-09-0043 | 1511 | Zadat trvalé omezení | PARTIAL | PARTIAL | R09HEALTH | Ø |
| MA-09-0044 | 1511 | Zadat vyšší riziko recidivy | PARTIAL | PARTIAL | R09HEALTH | Ø |
| MA-09-0045 | 1511 | Označit předstartovní zdravotní vstup se zdrojem | IMPLEMENTED | IMPLEMENTED | R09HEALTH | Ø |
| MA-09-0046 | 1511 | Nevydávat jej za odehraný zápas ani simulaci | IMPLEMENTED | IMPLEMENTED | R09HEALTH | Ø |
| MA-09-0047 | 1511 | Rozlišit ve statistikách historii Runu a předstartovní podklad · §21 | PARTIAL | PARTIAL | R09HEALTH | Ø |

### 9.2 · Zpřístupnění, vstup na Tour a historie

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0048 | 1515,1575,1577,1641 | Zpřístupnit nového hráče přesně v birth_year_week 15. narozenin · §6.5 | PARTIAL | PARTIAL | H | P9 |
| MA-09-0049 | 1517 | Vstup do světa jako junior/prospect | PARTIAL | PARTIAL | H | P9 |
| MA-09-0050 | 1519,1527 | Historický výchozí trigger v57 při první platné přihlášce bez nutnosti přijetí → 0056 | SUPERSEDED | SUPERSEDED | 0056 | Ø |
| MA-09-0051 | 1521,1527 | Historický výchozí trigger při definitivní platné WC do fieldu → 0056 | SUPERSEDED | SUPERSEDED | 0056 | Ø |
| MA-09-0052 | 1521,1527 | Definitivní WC implicitně přijata bez samostatného souhlasu až do odstoupení | PARTIAL | PARTIAL | R09MEM | Ø |
| MA-09-0053 | 1521,1527 | Předběžná nabídka nevytváří členství | PARTIAL | PARTIAL | R09MEM | Ø |
| MA-09-0054 | 1521,1527 | Rezerva WC nevytváří členství | PARTIAL | PARTIAL | R09MEM | Ø |
| MA-09-0055 | 1521,1527 | Účast na juniorském MS sama nevytváří členství | PARTIAL | PARTIAL | R09MEM | Ø |
| MA-09-0056 | 1525,1527,1541,1573 | Samostatná událost turn_pro zakládá Tour Player a členství v asociaci Runu · nahrazuje 0050–0051 | PARTIAL | PARTIAL | T | Ø |
| MA-09-0057 | 1525,1527,1541,1573 | Week přechodu volí hráčská AI | PARTIAL | PARTIAL | T | Ø |
| MA-09-0058 | 1525,1527,1541,1573 | Přihláška do kteréhokoli turnaje asociace jen od přechodu včetně, nikdy jako trigger | PARTIAL | PARTIAL | T | Ø |
| MA-09-0059 | 1525,1527,1541,1573 | Definitivní WC jen od přechodu včetně, nikdy jako trigger | PARTIAL | PARTIAL | T | Ø |
| MA-09-0060 | 1527,1563 | Zachovat status při neúspěchu pod cutem | IMPLEMENTED | IMPLEMENTED | R09MEM | Ø |
| MA-09-0061 | 1527,1573 | Bez licenčního poplatku · §12.5 | IMPLEMENTED | IMPLEMENTED | R09MEM | Ø |
| MA-09-0062 | 1527,1573 | Bez schválení licence | IMPLEMENTED | IMPLEMENTED | R09MEM | Ø |
| MA-09-0063 | 1527,1573 | Bez obnovování licence | IMPLEMENTED | IMPLEMENTED | R09MEM | Ø |
| MA-09-0064 | 1529 | Verzovat změnu Player Lifecycle Policy | PARTIAL | PARTIAL | T | Ø |
| MA-09-0065 | 1529 | Zachovat starší přihlášku jako zaznamenaný trigger | PARTIAL | PARTIAL | T | Ø |
| MA-09-0066 | 1529 | Zachovat starší WC jako zaznamenaný trigger | NOT IMPLEMENTED | NOT IMPLEMENTED | R09MEM | Ø |
| MA-09-0067 | 1529 | Zachovat původní week i decision slot | PARTIAL | PARTIAL | R09MEM | Ø |
| MA-09-0068 | 1529 | Nepřepsat dřívější snapshot | PARTIAL | PARTIAL | R09MEM | Ø |
| MA-09-0069 | 1529 | Nezměnit Replay staré historie | PARTIAL | PARTIAL | R09MEM | Ø |
| MA-09-0070 | 1529 | Nepřepsat uložené revize | PARTIAL | PARTIAL | R09MEM | Ø |
| MA-09-0071 | 1531 | ~ Rozhodnout při Week Transition do daného weeku | PARTIAL | PARTIAL | T | Ø |
| MA-09-0072 | 1531 | ~ Použít jen informace ke konci předchozího weeku | PARTIAL | PARTIAL | T | Ø |
| MA-09-0073 | 1531 | ~ Účinnost od otevření tohoto weeku | PARTIAL | PARTIAL | T | Ø |
| MA-09-0074 | 1531 | ~ Determinismus vůči stavu a injektovanému RNG | PARTIAL | PARTIAL | T | Ø |
| MA-09-0075 | 1533,1559 | ~ Vstoupit s nulou bodů | PARTIAL | PARTIAL | R09PRO T≠ | Ø |
| MA-09-0076 | 1533,1559 | ~ Nezařadit zpětně do vydaného Official snapshotu | PARTIAL | PARTIAL | T | Ø |
| MA-09-0077 | 1533,1559 | ~ Do dalšího snapshotu zobrazit NR | PARTIAL | PARTIAL | R09PRO T≠ | Ø |
| MA-09-0078 | 1533,1559 | ~ Zařadit do dalšího i bez hry a s nulou bodů | PARTIAL | PARTIAL | T | Ø |
| MA-09-0079 | 1535 | ~ Zveřejnit World Event v účinném weeku | PARTIAL | PARTIAL | T | Ø |
| MA-09-0080 | 1535 | ~ Viewer předem nezná plánovaný week · §23.3 | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0081 | 1535 | ~ Ostatní AI předem neznají přechod | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0082 | 1537,1545,1567 | Automaticky generovaný prospect má přejít prakticky vždy, bez záruky | PARTIAL | PARTIAL | R09PRO T≠ | Ø |
| MA-09-0083 | 1537 | Po vstupu volí turnaje běžná AI | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0084 | 1537 | Nevynucovat první přihlášku | IMPLEMENTED | IMPLEMENTED | R09PRO | Ø |
| MA-09-0085 | 1539 | Ručního hráče dále řídí vlastní AI | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0086 | 1539 | U ručního neprofesionála určí přechod AI | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0087 | 1539 | Zachovat vstupní stav a historii | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0088 | 1539 | Admin přebírá jen výslovně přes zásahy · §17.6.1 | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0089 | 1541 | Bez samostatného přechodu na plný úvazek | IMPLEMENTED | IMPLEMENTED | R09PRO | Ø |
| MA-09-0090 | 1541 | Intenzitu vyjadřuje frekvence přihlášek AI | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0091 | 1543 | Aplikovat v87 také na referenční FAX | PARTIAL | PARTIAL | T | P6/P5 |
| MA-09-0092 | 1543 | Uložená přihláška nedělá profesionála | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0093 | 1543 | Uložená WC nedělá profesionála | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0094 | 1543 | Nasazení nedělá profesionála | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0095 | 1543 | Místo v losu nedělá profesionála | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0096 | 1543 | Odmítnout převzetí Ranked losu s neprofesionálem | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0097 | 1543 | Odmítnout totéž u Unranked | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0098 | 1543 | Nový Admin Run má výchozí v87 | PARTIAL | PARTIAL | T / T+G | P6/P5 |
| MA-09-0099 | 1543 | Dřívější pravidlo je výslovně volitelné | PARTIAL | PARTIAL | T | P6/P5 |
| MA-09-0100 | 1543 | Neměnit existující Runy | PARTIAL | PARTIAL | R09PRO | Ø |
| MA-09-0101 | 1545,1547,1567 | Nevynucovat přechod věkem | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0102 | 1545,1547,1567 | Nevynucovat přechod délkou odkladu | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0103 | 1545,1547,1567 | Připustit výjimečný konec bez profesionalizace | PARTIAL | PARTIAL | T | Ø |
| MA-09-0104 | 1545,1547,1567 | Evidovat výjimku v historii | PARTIAL | PARTIAL | T | Ø |
| MA-09-0105 | 1545,1547,1567 | Evidovat ji v auditu | PARTIAL | PARTIAL | R09PRO T≠ | Ø |
| MA-09-0106 | 1545,1547,1567 | Zobrazit ji jako výjimku bez chyby a bez zamlčení | PARTIAL | PARTIAL | R09PRO T≠ | Ø |
| MA-09-0107 | 1547,1565,1569 | Umožnit přechod v libovolném weeku od 15. narozenin bez dalšího minima | INCORRECT | INCORRECT | T | Ø |
| MA-09-0108 | 1547,1565,1569 | Žádné pevné maximum prvního vstupu, ani 25 let | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0109 | 1547,1549,1571 | Rozhodovat týdenní šancí s kumulativním tlakem | PARTIAL | PARTIAL | T | Ø |
| MA-09-0110 | 1547,1549,1571 | Zvyšovat šanci s věkem a odkladem | PARTIAL | PARTIAL | T | Ø |
| MA-09-0111 | 1547,1549,1571 | Zohlednit vlastní nepřesně vnímanou připravenost | PARTIAL | PARTIAL | T | Ø |
| MA-09-0112 | 1547,1549,1571 | Zohlednit příležitost, např. blízký menší domácí turnaj | PARTIAL | PARTIAL | T | Ø |
| MA-09-0113 | 1549,1551 | Nečíst skutečnou skrytou sílu ostatních ani profesionálů · PAQ-111 | PARTIAL | PARTIAL | T | Ø |
| MA-09-0114 | 1549 | Deterministická hierarchie seedů | PARTIAL | PARTIAL | T | Ø |
| MA-09-0115 | 1549 | Převést roční základ podle W Runu | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0116 | 1551 | Umožnit přecenění i podcenění | PARTIAL | PARTIAL | T | Ø |
| MA-09-0117 | 1551 | Přiznat neznámé vstupy | PARTIAL | PARTIAL | T | Ø |
| MA-09-0118 | 1551 | Doložit rozhodnutí z tehdejších vstupů | PARTIAL | PARTIAL | T | Ø |
| MA-09-0119 | 1551 | Doložit tehdejší model bez dnešních defaultů | PARTIAL | PARTIAL | T | Ø |
| MA-09-0120 | 1553 | ~ Odhad vlastních skupin atributů | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0121 | 1553 | ~ Odhad jednotlivých atributů | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0122 | 1553 | ~ Relativní srovnání přesnější než celková úroveň | NOT IMPLEMENTED | NOT IMPLEMENTED | R09PRO | Ø |
| MA-09-0123 | 1553 | ~ Vliv sebereflexe | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0124 | 1553 | ~ Vliv sebevědomí | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0125 | 1553 | ~ Vliv nejsilnější stránky | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0126 | 1553 | ~ Vliv druhu atributu | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0127 | 1553 | ~ Vliv dostupného zázemí | NOT IMPLEMENTED | NOT IMPLEMENTED | R09PRO | Ø |
| MA-09-0128 | 1553 | ~ Porovnání s pevnou hranicí v zaznamenané policy | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0129 | 1553 | ~ Zohlednění povahy | PARTIAL | PARTIAL | T | Ø |
| MA-09-0130 | 1553 | ~ Neznámý Financial Level bez účinku · §19.2 | IMPLEMENTED | IMPLEMENTED | T | Ø |
| MA-09-0131 | 1553 | Číselná hranice | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0132 | 1553 | Rozptyl chyb | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0133 | 1555 | ~ Výchozí kalibrační cíl mediánu asi 17,5–19 let | PARTIAL | PARTIAL | R09PRO M≠ | P9 |
| MA-09-0134 | 1555 | ~ Většina do 19. narozenin | PARTIAL | PARTIAL | R09PRO M≠ | P9 |
| MA-09-0135 | 1555 | ~ Téměř všichni do 22. narozenin | PARTIAL | PARTIAL | R09PRO M≠ | P9 |
| MA-09-0136 | 1555 | Konkrétní roční základy a převod | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0137 | 1557,1573 | Přesné váhy faktorů | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0138 | 1557,1573 | Další proměnné modelu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0139 | 1557,1573 | Budoucí odhad soupeřů z tehdy veřejných informací | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0140 | 1557,1573 | Možnost přechodu existujícího Runu na v87 | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0141 | 1557,1573 | Okamžik případného přechodu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0142 | 1557,1573 | Pre-alpha zásah do turn_pro generovaného hráče | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0143 | 1557,1573 | Totéž pro ručně vytvořeného hráče | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0144 | 1561 | Dokončený Ranked výsledek jako autoritativní vstup dalšího výpočtu | IMPLEMENTED | IMPLEMENTED | R09RANK | Ø |
| MA-09-0145 | 1561 | Body a pozici materializovat až v dalším Official snapshotu bez mezikroku | PARTIAL | PARTIAL | R09RANK | Ø |
| MA-09-0146 | 1563 | Starší Tournament Ranking Snapshot znamená pro nováčka NR | PARTIAL | PARTIAL | R09RANK | Ø |
| MA-09-0147 | 1563 | NR pod každým klasifikovaným | IMPLEMENTED | IMPLEMENTED | R09RANK | Ø |
| MA-09-0148 | 1563 | Více NR podle dřívějšího entry decision slotu | IMPLEMENTED | IMPLEMENTED | R09RANK | Ø |
| MA-09-0149 | 1563 | Stejný slot rozhodne uložený reprodukovatelný turnajový token | PARTIAL | PARTIAL | R09RANK | Ø |
| MA-09-0150 | 1563 | Vyloučit vliv technického pořadí | IMPLEMENTED | IMPLEMENTED | R09RANK | Ø |
| MA-09-0151 | 1565 | Připustit současný juniorský věk a status Tour Player | IMPLEMENTED | IMPLEMENTED | R09RANK | Ø |
| MA-09-0152 | 1567 | Závažné zdravotní následky mohou ukončit kariéru automatického prospecta před vstupem | INCORRECT | INCORRECT | T | Ø |
| MA-09-0153 | 1567 | Nevytvořit proto falešnou přihlášku | PARTIAL | PARTIAL | R09EXC | Ø |
| MA-09-0154 | 1567 | Nevytvořit falešnou WC | PARTIAL | PARTIAL | R09EXC | Ø |
| MA-09-0155 | 1567 | Nevytvořit falešný vstup | PARTIAL | PARTIAL | R09EXC | Ø |
| MA-09-0156 | 1567 | Uchovat profil a identitu | PARTIAL | PARTIAL | R09EXC | Ø |
| MA-09-0157 | 1567 | Uchovat zdravotní historii | PARTIAL | PARTIAL | R09EXC | Ø |
| MA-09-0158 | 1567 | Uchovat kariérní historii | PARTIAL | PARTIAL | R09EXC | Ø |
| MA-09-0159 | 1567 | Četnost zdravotní výjimky | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0160 | 1567 | Zdravotní prahy | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0161 | 1567 | Ruční hráč smí mít jiný stav nebo historii | PARTIAL | PARTIAL | R09EXC | Ø |
| MA-09-0162 | 1571 | ~ Vliv ambicí | PARTIAL | PARTIAL | T | Ø |
| MA-09-0163 | 1571 | ~ Vliv očekávané šance na přidělení | PARTIAL | PARTIAL | R09VIS | Ø |
| MA-09-0164 | 1573 | Přesný vzorec AI | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0165 | 1573 | Typické a pozorované minimální věky bez další pevné brány | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0166 | 1573 | Postup kalibrace | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0167 | 1573 | První konkrétní turnaj | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0168 | 1575 | ~ Přípustná technická příprava celé generace na začátku sezony | PARTIAL | PARTIAL | H | Ø |
| MA-09-0169 | 1575 | Definitivní technika předgenerování | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0170 | 1577,1641 | Zpřístupnění při otevření weeku v samostatném Week Transition před prvním Simulation Slotem | PARTIAL | PARTIAL | H | P9 |
| MA-09-0171 | 1579,1591,1639 | Admin výchozí seznam a přehled až od zpřístupnění | PARTIAL | PARTIAL | R09VIS V≠ | Ø |
| MA-09-0172 | 1581 | Viewer před Tour v oddělené juniorské sekci | IMPLEMENTED | IMPLEMENTED | R09VIS V≠ | Ø |
| MA-09-0173 | 1581 | Vlastní omezený profil | PARTIAL | PARTIAL | R09VIS V≠ | Ø |
| MA-09-0174 | 1581 | Globálně dohledatelný prospect | NOT IMPLEMENTED | NOT IMPLEMENTED | R09VIS V≠ | Ø |
| MA-09-0175 | 1583 | Profesionální seznam až po vstupu | PARTIAL | PARTIAL | R09VIS | Ø |
| MA-09-0176 | 1583 | Po vstupu pokračuje stejný profil | PARTIAL | PARTIAL | R09VIS | Ø |
| MA-09-0177 | 1585,1589 | Bez běžné juniorské zápasové historie a okruhu | IMPLEMENTED | IMPLEMENTED | R09VIS | Ø |
| MA-09-0178 | 1587,1589 | + Juniorské MS jako výjimka mimo první pre-alphu | NOT IMPLEMENTED | NOT IMPLEMENTED | R09VIS | Ø |
| MA-09-0179 | 1587,1589 | ~ Pravděpodobně jediný juniorský turnaj | NOT IMPLEMENTED | NOT IMPLEMENTED | R09VIS | Ø |
| MA-09-0180 | 1591 | Oddělit pravděpodobnostní Talent Preview a skutečné hráče | PARTIAL | PARTIAL | R09VIS | Ø |
| MA-09-0181 | 1591 | Finální Expected vs Generated pro uzavřený ročník | PARTIAL | PARTIAL | R09VIS | Ø |
| MA-09-0182 | 1591 | Označit průběžný stav jako neúplný · §27.19 | PARTIAL | PARTIAL | R09VIS | Ø |

### 9.3 · Ruční vytvoření, import, lock a regenerace

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0183 | 1595 | Import hráčů vedle generování a ruční tvorby · PAQ-149 | PARTIAL | PARTIAL | R09IMPORT | P8 |
| MA-09-0184 | 1595 | CSV staging | PARTIAL | PARTIAL | R09IMPORT | P8 |
| MA-09-0185 | 1595 | XLSX staging | NOT IMPLEMENTED | NOT IMPLEMENTED | R09IMPORT | P8 |
| MA-09-0186 | 1595 | Náhled před importem | PARTIAL | PARTIAL | R09IMPORT | P8 |
| MA-09-0187 | 1595 | Validace importu | PARTIAL | PARTIAL | R09IMPORT | P8 |
| MA-09-0188 | 1595 | Zachování identity | PARTIAL | PARTIAL | R09IMPORT | P8 |
| MA-09-0189 | 1595 | Původ importu | PARTIAL | PARTIAL | R09IMPORT | P8 |
| MA-09-0190 | 1595 | Bezpečné řešení kolizí | PARTIAL | PARTIAL | R09IMPORT | P8 |
| MA-09-0191 | 1595 | Import nepřepíše uloženou historii | PARTIAL | PARTIAL | R09IMPORT | P8 |
| MA-09-0192 | 1597 | Trvalý Locked Player chráněný proti regeneraci | PARTIAL | PARTIAL | L | Ø |
| MA-09-0193 | 1599 | Ručně vytvořený hráč automaticky locked | PARTIAL | PARTIAL | L | Ø |
| MA-09-0194 | 1601 | Ruční odemknutí hráče | PARTIAL | PARTIAL | L | Ø |
| MA-09-0195 | 1603,1605 | Regenerace jednotlivého hráče | PARTIAL | PARTIAL | R09Q | Ø |
| MA-09-0196 | 1603,1606 | Regenerace ročníku narození | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0197 | 1603,1607 | Regenerace země | PARTIAL | PARTIAL | L | Ø |
| MA-09-0198 | 1603,1608 | Regenerace regionu | PARTIAL | PARTIAL | L | Ø |
| MA-09-0199 | 1603,1609 | Regenerace sezony či generace | PARTIAL | PARTIAL | R09Q | Ø |
| MA-09-0200 | 1603,1610 | Regenerace celého odemčeného poolu | PARTIAL | PARTIAL | L | Ø |
| MA-09-0201 | 1612 | + Bezpečný náhled před regenerací | PARTIAL | PARTIAL | K | Ø |
| MA-09-0202 | 1612 | + Editace před regenerací | PARTIAL | PARTIAL | K | Ø |
| MA-09-0203 | 1612 | + Uzamčení před regenerací | PARTIAL | PARTIAL | K | Ø |
| MA-09-0204 | 1612 | Přesné UX | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0205 | 1614 | Ruční tvorba v Adminu kdykoli v Runu · PAQ-003 | PARTIAL | PARTIAL | L / L+G3 | Ø |
| MA-09-0206 | 1614 | Věk ručně vytvářeného nejméně 15 let | PARTIAL | PARTIAL | L | Ø |
| MA-09-0207 | 1614 | Věk ručně vytvářeného nejvýše 45 let | PARTIAL | PARTIAL | L | Ø |
| MA-09-0208 | 1614 | Zadání minulosti ručního hráče | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0209 | 1614 | Jeho počáteční ranking | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0210 | 1614 | Přesný vstup ve vstupní historii, další AI viz M1539 | UNDECIDED | UNDECIDED | M | Ø |

### 9.4 · Jeden generátor a podmínky

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0211 | 1619 | Jedno Generovat bez rozdělení World/Custom · §27.19–20 | PARTIAL | PARTIAL | U | Ø |
| MA-09-0212 | 1619 | Bez zásahů postup podle světa | PARTIAL | PARTIAL | U | Ø |
| MA-09-0213 | 1619 | Podmínkami postupně omezit výsledek | PARTIAL | PARTIAL | U | Ø |
| MA-09-0214 | 1619 | Každé nastavení vrátit na Automaticky podle světa | PARTIAL | PARTIAL | U | Ø |
| MA-09-0215 | 1619,1684 | Přirozený roční intake pokračuje v simulaci bez ručního schválení každého ročníku | PARTIAL | INCORRECT | R09Q H≠ / G | P9 |
| MA-09-0216 | 1621 | Proveditelné neobvyklé zadání vysvětlit varováním | PARTIAL | PARTIAL | R09Q | Ø |
| MA-09-0217 | 1621 | Nemožné nebo rozporné zadání vrátí konkrétní konflikt | INCORRECT | INCORRECT | L | Ø |
| MA-09-0218 | 1621 | Neignorovat podmínky | INCORRECT | INCORRECT | L | Ø |
| MA-09-0219 | 1621 | Nenahrazovat zadané hodnoty | INCORRECT | INCORRECT | L | Ø |
| MA-09-0220 | 1621 | Zachovat individuální variabilitu volných vlastností | PARTIAL | PARTIAL | A | Ø |
| MA-09-0221 | 1621 | Zachovat konzistenci vztahů | PARTIAL | PARTIAL | R09Q | Ø |
| MA-09-0222 | 1623 | Společné podmínky pro celou dávku | PARTIAL | PARTIAL | A | Ø |
| MA-09-0223 | 1623 | Přidat volitelnou skupinu s děděním | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0224 | 1623 | Ukázat střet společné a skupinové podmínky | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0225 | 1623 | Výslovná skupinová výjimka | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0226 | 1623 | Základní podmínka počtu | PARTIAL | PARTIAL | A | Ø |
| MA-09-0227 | 1623 | Podmínka země | PARTIAL | PARTIAL | A | Ø |
| MA-09-0228 | 1623 | Podmínka regionu | PARTIAL | PARTIAL | A | Ø |
| MA-09-0229 | 1623 | Podmínka věku | PARTIAL | PARTIAL | A | Ø |
| MA-09-0230 | 1623 | Podmínka ročníku narození | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q U≠ | Ø |
| MA-09-0231 | 1623 | Podmínka potenciálu | PARTIAL | PARTIAL | R09Q U≠ | Ø |
| MA-09-0232 | 1623 | Podmínka vývojového typu | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q U≠ | Ø |
| MA-09-0233 | 1623 | Vyhledat další podporovanou vlastnost | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q U≠ | Ø |
| MA-09-0234 | 1623 | Pevná hodnota | PARTIAL | PARTIAL | A | Ø |
| MA-09-0235 | 1623 | Rozsah | PARTIAL | PARTIAL | A | Ø |
| MA-09-0236 | 1623 | Podmínka konkrétního atributu | PARTIAL | PARTIAL | R09Q | Ø |
| MA-09-0237 | 1623 | Podmínka výšky | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q U≠ | Ø |
| MA-09-0238 | 1623 | Podmínka hmotnosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q U≠ | Ø |
| MA-09-0239 | 1623 | Podmínka rukovosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q U≠ | Ø |
| MA-09-0240 | 1623 | OVR dosáhnout konzistentními atributy bez nezávislého přepisu | PARTIAL | PARTIAL | R09Q U≠ | Ø |
| MA-09-0241 | 1625 | Výchozí interval podle přirozeného podmíněného modelu | PARTIAL | PARTIAL | A | Ø |
| MA-09-0242 | 1625 | Výslovná rovnoměrná distribuce | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0243 | 1625 | Vlastní poměr jako pravděpodobnost s náhodným výsledkem | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0244 | 1625 | Vlastní přesné zastoupení, např. 20 ze 100 | PARTIAL | PARTIAL | R09Q | Ø |
| MA-09-0245 | 1625 | Kombinovat režimy po podmínkách | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0246 | 1625 | Při neceločíselném poměru nabídnout proveditelné počty | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0247 | 1625 | Vyžádat výslovný souhlas místo tichého zaokrouhlení, např. 3 při 50:50 | NOT IMPLEMENTED | NOT IMPLEMENTED | R09Q | Ø |
| MA-09-0248 | 1625 | Společné podmíněné vzorkování | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0249 | 1625 | Kalibrace vztahů a distribucí | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0250 | 1627,1667,1684 | Náhled před přidáním nemění Run | PARTIAL | PARTIAL | S | Ø |
| MA-09-0251 | 1627,1667,1684 | Změna Working Draftu pouze explicitním přidáním | PARTIAL | PARTIAL | S | Ø |
| MA-09-0252 | 1627,1667,1684 | Samostatný následný ruční Save | PARTIAL | PARTIAL | S | Ø |
| MA-09-0253 | 1627 | Ponechat celý profil v náhledu | PARTIAL | PARTIAL | K | Ø |
| MA-09-0254 | 1627 | Regenerovat vybrané | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0255 | 1627 | Regenerovat zbytek | PARTIAL | PARTIAL | K | Ø |
| MA-09-0256 | 1627 | Upravit jednotlivce | PARTIAL | PARTIAL | K | Ø |
| MA-09-0257 | 1627 | Po úpravách zachovat podmínky | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0258 | 1627 | Zachovat počty | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0259 | 1627 | Při střetu opravit hráče nebo podmínku | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0260 | 1627,1656 | Ponechat chrání při opakování v session bez trvalého Locked Player | PARTIAL | PARTIAL | K | Ø |
| MA-09-0261 | 1629,1684 | Tabulka konkrétních hráčů a aktuální stav | PARTIAL | PARTIAL | U | Ø |
| MA-09-0262 | 1629,1684 | Souhrn zemí | PARTIAL | PARTIAL | U | Ø |
| MA-09-0263 | 1629,1684 | Souhrn věku | PARTIAL | PARTIAL | U | Ø |
| MA-09-0264 | 1629,1684 | Souhrn síly či OVR | PARTIAL | PARTIAL | U | Ø |
| MA-09-0265 | 1629,1684 | Souhrn potenciálu | PARTIAL | PARTIAL | U | Ø |
| MA-09-0266 | 1629 | Souhrn vývojových typů | NOT IMPLEMENTED | NOT IMPLEMENTED | R09UI | Ø |
| MA-09-0267 | 1629 | Přehled plnění podmínek | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0268 | 1629 | Konkrétní vysvětlená varování | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0269 | 1629 | Přepínání dávky a skupiny | NOT IMPLEMENTED | NOT IMPLEMENTED | R09UI | Ø |
| MA-09-0270 | 1629 | Klik na souhrn filtruje tabulku | NOT IMPLEMENTED | NOT IMPLEMENTED | R09UI | Ø |
| MA-09-0271 | 1629 | Oddělit nezávislé očekávání, pokud existuje | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0272 | 1629 | Vazba náhledu a commitu na Run | PARTIAL | PARTIAL | S | Ø |
| MA-09-0273 | 1629 | Vazba na branch | PARTIAL | PARTIAL | S | Ø |
| MA-09-0274 | 1629 | Vazba na čas | PARTIAL | PARTIAL | S | Ø |
| MA-09-0275 | 1629 | Vazba na vstupy | PARTIAL | PARTIAL | S | Ø |
| MA-09-0276 | 1629 | Vazba na model | PARTIAL | PARTIAL | S | Ø |
| MA-09-0277 | 1629 | Vazba na seed | PARTIAL | PARTIAL | S | Ø |
| MA-09-0278 | 1629 | Doložit původ náhledu i commitu | PARTIAL | PARTIAL | S | Ø |
| MA-09-0279 | 1629 | Ochrana proti zastarání | PARTIAL | PARTIAL | S | Ø |
| MA-09-0280 | 1621,1629,1696 | Vynucené hodnoty označit, nevydávat za přirozenou frekvenci | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0281 | 1631 | Pojmenovaná předvolba společných podmínek | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0282 | 1631 | Uchovat skupinové podmínky | NOT IMPLEMENTED | NOT IMPLEMENTED | R09UI | Ø |
| MA-09-0283 | 1631 | Uchovat explicitní hodnoty | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0284 | 1631 | Uchovat volby Automatic | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0285 | 1631 | Automatic vyhodnotit v cílovém světě a čase včetně srovnání FAX/FIFA/ATP | NOT IMPLEMENTED | NOT IMPLEMENTED | R09UI | Ø |
| MA-09-0286 | 1631 | Přesné zopakování jen s konkrétními vstupy, seedem a verzí modelu, předvolba není snapshot | PARTIAL | PARTIAL | R09UI | Ø |
| MA-09-0287 | 1633 | Nejprve talentové předpoklady | PARTIAL | PARTIAL | M | Ø |
| MA-09-0288 | 1633 | Nejprve vývojový typ | PARTIAL | PARTIAL | M | Ø |
| MA-09-0289 | 1633 | Nejprve individuální vlastnosti | INCORRECT | INCORRECT | M | Ø |
| MA-09-0290 | 1633 | Zjednodušeně dopočítat staršího hráče stejným vývojovým modelem jako v simulaci | INCORRECT | INCORRECT | M | P9 |
| MA-09-0291 | 1633 | Zachovat ruční podmínky | PARTIAL | PARTIAL | R09PREH | Ø |
| MA-09-0292 | 1633 | Označit nepravděpodobné kombinace | NOT IMPLEMENTED | NOT IMPLEMENTED | R09PREH | Ø |
| MA-09-0293 | 1633 | Označit generační předhistorii | PARTIAL | PARTIAL | R09PREH | Ø |
| MA-09-0294 | 1633 | Nevydávat ji za zápasy | IMPLEMENTED | IMPLEMENTED | R09PREH | Ø |
| MA-09-0295 | 1633 | Nevydávat ji za tituly | IMPLEMENTED | IMPLEMENTED | R09PREH | Ø |
| MA-09-0296 | 1633 | Nevydávat ji za ranking | IMPLEMENTED | IMPLEMENTED | R09PREH | Ø |
| MA-09-0297 | 1633 | Nevydávat ji za celé odehrané sezony | IMPLEMENTED | IMPLEMENTED | R09PREH | Ø |
| MA-09-0298 | 1633 | Výsledkový podklad jen při odpovídající výslovné variantě §9.1 | PARTIAL | PARTIAL | R09PREH | Ø |
| MA-09-0299 | 1633 | Přesné křivky | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0300 | 1633 | Startovní stavy | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0301 | 1635,1648 | Libovolně hluboké vnoření skupin | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0302 | 1635,1648 | Obecný překryv nezávislých populačních skupin | UNDECIDED | UNDECIDED | M | Ø |

### 9.5 · Opt-in Adminu a ochrana budoucnosti

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0303 | 1579,1591,1639 | Admin výslovně zapne oddělenou budoucí vrstvu | PARTIAL | PARTIAL | R09FUT H≠ | Ø |
| MA-09-0304 | 1579,1591,1639 | Ukázat všechny připravené v dané branchi i před 15 lety | PARTIAL | PARTIAL | R09FUT H≠ | Ø |
| MA-09-0305 | 1579,1591,1639 | Zahrnout nenarozené | PARTIAL | PARTIAL | R09FUT H≠ | Ø |
| MA-09-0306 | 1579,1591,1639 | Čtení nevyžaduje generování dosud neexistujících hráčů | IMPLEMENTED | IMPLEMENTED | R09FUT H≠ | Ø |
| MA-09-0307 | 1641 | Rozlišit ještě nenarozeného | NOT IMPLEMENTED | NOT IMPLEMENTED | R09FUT | Ø |
| MA-09-0308 | 1641 | Rozlišit narozeného dosud nezpřístupněného | NOT IMPLEMENTED | NOT IMPLEMENTED | R09FUT | Ø |
| MA-09-0309 | 1641 | Po zpřístupnění zobrazit Prospect nebo Tour stav | PARTIAL | PARTIAL | R09FUT | Ø |
| MA-09-0310 | 1641 | Ukázat narození v čase světa | NOT IMPLEMENTED | NOT IMPLEMENTED | R09FUT | Ø |
| MA-09-0311 | 1641 | Ukázat plánované zpřístupnění | NOT IMPLEMENTED | NOT IMPLEMENTED | R09FUT | Ø |
| MA-09-0312 | 1641 | Uvést původ | PARTIAL | PARTIAL | R09FUT | Ø |
| MA-09-0313 | 1641 | Ukázat dostupná generační data | PARTIAL | PARTIAL | R09FUT | Ø |
| MA-09-0314 | 1641 | Nenarozenému nevymyslet dnešní OVR | IMPLEMENTED | IMPLEMENTED | R09FUT | Ø |
| MA-09-0315 | 1641 | Nevymyslet únavu | IMPLEMENTED | IMPLEMENTED | R09FUT | Ø |
| MA-09-0316 | 1641 | Nevymyslet výsledky | IMPLEMENTED | IMPLEMENTED | R09FUT | Ø |
| MA-09-0317 | 1641 | Neslibovat jistou kariéru | IMPLEMENTED | IMPLEMENTED | R09FUT | Ø |
| MA-09-0318 | 1641 | Označit hodnoty připravené pro věk 15 jejich budoucím časem | NOT IMPLEMENTED | NOT IMPLEMENTED | R09FUT | Ø |
| MA-09-0319 | 1641 | Opt-in nemění okamžik aktivace | IMPLEMENTED | IMPLEMENTED | R09FUT H≠ | Ø |
| MA-09-0320 | 1577,1591,1643 | Viewer nesmí znát budoucí profil ani při historickém pohledu | PARTIAL | PARTIAL | R09FUT V≠ | Ø |
| MA-09-0321 | 1577,1591,1643 | Hráčská AI jej nesmí znát | PARTIAL | PARTIAL | R09FUT | Ø |
| MA-09-0322 | 1643 | Neprozradit ve veřejných projekcích | PARTIAL | PARTIAL | R09FUT V≠ | Ø |
| MA-09-0323 | 1643 | Nezapočíst do skutečného průběžného intake | PARTIAL | PARTIAL | R09FUT H≠ | Ø |
| MA-09-0324 | 1643 | Nezapočíst do dnešní populace | PARTIAL | PARTIAL | R09FUT H≠ | Ø |
| MA-09-0325 | 1643 | Nezapočíst do historie | PARTIAL | PARTIAL | R09FUT | Ø |
| MA-09-0326 | 1643 | Označit dotčené při změně světa | PARTIAL | PARTIAL | R09FUT | Ø |
| MA-09-0327 | 1643 | Označit dotčené při změně generační konfigurace | PARTIAL | PARTIAL | R09FUT | Ø |
| MA-09-0328 | 1643 | Nabídnout výslovnou regeneraci | PARTIAL | PARTIAL | R09FUT | Ø |
| MA-09-0329 | 1643 | Nepřepsat existující hráče zpětně | IMPLEMENTED | IMPLEMENTED | R09FUT | Ø |
| MA-09-0330 | 1643 | Nevynucovat skrytě neslučitelnou budoucnost | PARTIAL | PARTIAL | R09FUT | Ø |

### 9.6 · Souběžné podmínky, jména, pole a návrhy

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0331 | 1635,1648 | Více současných podmínek pro část téže dávky či skupiny | PARTIAL | PARTIAL | R09NAM Q≠ | Ø |
| MA-09-0332 | 1635,1648 | Připustit sdíleného člena, např. S a levák | NOT IMPLEMENTED | NOT IMPLEMENTED | R09NAM Q≠ | Ø |
| MA-09-0333 | 1635,1648 | Počítat jej do celku jen jednou, např. 20 CZE včetně 2 S a 5 leváků | NOT IMPLEMENTED | NOT IMPLEMENTED | R09NAM Q≠ | Ø |
| MA-09-0334 | 1635,1648 | Ukázat plnění po hráči a podmínce | NOT IMPLEMENTED | NOT IMPLEMENTED | R09NAM Q≠ | Ø |
| MA-09-0335 | 1635,1648 | Konkrétní konflikt neproveditelné kombinace | PARTIAL | PARTIAL | R09NAM Q≠ | Ø |
| MA-09-0336 | 1635,1650 | Automaticky doplnit zbytek pevného součtu podle cílového světa | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0337 | 1635,1650 | Při doplnění dodržet společné podmínky | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0338 | 1635,1650 | Nepřekročit přesné kvóty zemí, např. 100 − 20 CZE − 10 SVK = 70 jiných | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0339 | 1635,1650 | Ukázat celkem, výslovně určené a automatické počty | PARTIAL | PARTIAL | U | Ø |
| MA-09-0340 | 1635,1650 | Nesčítat překryvy bez zjištění členství | NOT IMPLEMENTED | NOT IMPLEMENTED | R09NAM Q≠ | Ø |
| MA-09-0341 | 1635,1650 | Ohlásit chybějící způsobilou populaci | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0342 | 1635,1650 | Ohlásit rozporné kvóty | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0343 | 1652 | UI nesmí nabízet nepodporované podmínky jako funkční | IMPLEMENTED | IMPLEMENTED | R09NAM | Ø |
| MA-09-0344 | 1654 | Jméno nově generovaného podle názvu země a pořadí | INCORRECT | INCORRECT | H | Ø |
| MA-09-0345 | 1654 | Pořadí nezávislé na řazení tabulky | PARTIAL | PARTIAL | H | Ø |
| MA-09-0346 | 1654 | Navázat v další dávce | INCORRECT | INCORRECT | H | Ø |
| MA-09-0347 | 1654 | Ponechat nemění jméno | PARTIAL | PARTIAL | K | Ø |
| MA-09-0348 | 1654 | Prozatím bez vývoje a rešerše realistických jmenných databází | IMPLEMENTED | IMPLEMENTED | R09NAM | Ø |
| MA-09-0349 | 1654 | Jméno nenahrazuje player_id · PAQ-008/043 | PARTIAL | PARTIAL | H | Ø |
| MA-09-0350 | 1654 | Zdokumentovat a ověřit serializaci do jmenných polí | PARTIAL | PARTIAL | R09NAM | Ø |
| MA-09-0351 | 1654 | Zdokumentovat a ověřit rozsah čítače | IMPLEMENTED | IMPLEMENTED | R09NAM | Ø |
| MA-09-0352 | 1654 | Zdokumentovat a ověřit kolize | PARTIAL | PARTIAL | R09NAM | Ø |
| MA-09-0353 | 1654 | Zdokumentovat a ověřit deterministické větvení | PARTIAL | PARTIAL | R09NAM | Ø |
| MA-09-0354 | 1654 | Nepřepsat importovaná ani stávající jména | PARTIAL | PARTIAL | R09NAM | Ø |
| MA-09-0355 | 1656 | Zamknout jednotlivou vlastnost, např. 185 cm | PARTIAL | PARTIAL | K | Ø |
| MA-09-0356 | 1656 | Zamknout jednotlivý atribut | PARTIAL | PARTIAL | K | Ø |
| MA-09-0357 | 1656 | Regenerovat zbytek profilu | INCORRECT | INCORRECT | K2 | Ø |
| MA-09-0358 | 1656 | Viditelně označit lock | PARTIAL | PARTIAL | K | Ø |
| MA-09-0359 | 1656 | Jednotlivě odemknout | PARTIAL | PARTIAL | K | Ø |
| MA-09-0360 | 1656 | Jednotlivě vrátit na Automatic | PARTIAL | PARTIAL | K | Ø |
| MA-09-0361 | 1656 | Zachovat závazné podmínky | PARTIAL | PARTIAL | R09DRAFT K≠ | Ø |
| MA-09-0362 | 1656 | Zachovat konzistenci | PARTIAL | PARTIAL | R09DRAFT K≠ | Ø |
| MA-09-0363 | 1656 | Zachovat přesné počty | PARTIAL | PARTIAL | K | Ø |
| MA-09-0364 | 1656 | Ukázat konflikt a vyžádat opravu | INCORRECT | INCORRECT | K2 | Ø |
| MA-09-0365 | 1656 | Neodemknout tiše | INCORRECT | INCORRECT | K2 | Ø |
| MA-09-0366 | 1656 | Nepřepsat zamčenou hodnotu | INCORRECT | INCORRECT | K2 | Ø |
| MA-09-0367 | 1656 | Odlišit zámek pole, session Ponechat a trvalý Locked Player | PARTIAL | PARTIAL | K | Ø |
| MA-09-0368 | 1656 | Zámek pole ani Ponechat nezmrazí vývoj v simulaci | PARTIAL | PARTIAL | R09DRAFT K≠ | Ø |
| MA-09-0369 | 1658 | Uložit nedokončený návrh | PARTIAL | PARTIAL | D | Ø |
| MA-09-0370 | 1658 | Otevřít se stejnými hráči | PARTIAL | PARTIAL | D | Ø |
| MA-09-0371 | 1658 | Obnovit podmínky | PARTIAL | PARTIAL | D | Ø |
| MA-09-0372 | 1658 | Obnovit seed | PARTIAL | PARTIAL | D | Ø |
| MA-09-0373 | 1658 | Obnovit celé ponechané profily | PARTIAL | PARTIAL | R09DRAFT K≠ | Ø |
| MA-09-0374 | 1658 | Obnovit zamčená pole | PARTIAL | PARTIAL | R09DRAFT K≠ | Ø |
| MA-09-0375 | 1658 | Obnovit původ Runu a branche | PARTIAL | PARTIAL | D | Ø |
| MA-09-0376 | 1658 | Obnovit čas | PARTIAL | PARTIAL | R09DRAFT | Ø |
| MA-09-0377 | 1658 | Obnovit vstupy | PARTIAL | PARTIAL | D | Ø |
| MA-09-0378 | 1658 | Obnovit model | PARTIAL | PARTIAL | R09DRAFT | Ø |
| MA-09-0379 | 1658 | Otevření bez nového losování | PARTIAL | PARTIAL | D | Ø |
| MA-09-0380 | 1658 | Uložení návrhu nepřidá hráče | PARTIAL | PARTIAL | D | Ø |
| MA-09-0381 | 1658 | Změna světa, branche nebo HEAD vyvolá upozornění | PARTIAL | PARTIAL | R09DRAFT D≠ | Ø |
| MA-09-0382 | 1658 | Před přidáním nová validace bez tiché regenerace | IMPLEMENTED | IMPLEMENTED | R09DRAFT D≠ | Ø |
| MA-09-0383 | 1658 | Rozlišit návrh s výsledky a předvolbu zadání | PARTIAL | PARTIAL | R09DRAFT D≠ | Ø |
| MA-09-0384 | 1631,1658 | Player/Hybrid Package schema · §4.9 | UNDECIDED | UNDECIDED | M | Ø |

### 9.7 · Tabulka, hromadná úprava a přidání

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0385 | 1663 | Volba sloupců | PARTIAL | PARTIAL | U | Ø |
| MA-09-0386 | 1663 | Zapamatovat volbu | PARTIAL | PARTIAL | U | Ø |
| MA-09-0387 | 1663 | + Základ jméno | PARTIAL | PARTIAL | U | Ø |
| MA-09-0388 | 1663 | + Země | PARTIAL | PARTIAL | U | Ø |
| MA-09-0389 | 1663 | + Věk | PARTIAL | PARTIAL | U | Ø |
| MA-09-0390 | 1663 | + OVR | NOT IMPLEMENTED | NOT IMPLEMENTED | R09TABLE U≠ | Ø |
| MA-09-0391 | 1663 | + Potential OVR | NOT IMPLEMENTED | NOT IMPLEMENTED | R09TABLE U≠ | Ø |
| MA-09-0392 | 1663 | + Vývojový typ | NOT IMPLEMENTED | NOT IMPLEMENTED | R09TABLE U≠ | Ø |
| MA-09-0393 | 1663 | + Session Ponechat | PARTIAL | PARTIAL | K | Ø |
| MA-09-0394 | 1663 | Volitelná rukovost | NOT IMPLEMENTED | NOT IMPLEMENTED | R09TABLE U≠ | Ø |
| MA-09-0395 | 1663 | Volitelná výška | NOT IMPLEMENTED | NOT IMPLEMENTED | R09TABLE U≠ | Ø |
| MA-09-0396 | 1663 | Volitelné jednotlivé atributy | PARTIAL | PARTIAL | U | Ø |
| MA-09-0397 | 1663 | Indikátor ručních změn | IMPLEMENTED | IMPLEMENTED | R09TABLE | Ø |
| MA-09-0398 | 1663 | Indikátor zámků s rozpisem po kliknutí | IMPLEMENTED | IMPLEMENTED | R09TABLE | Ø |
| MA-09-0399 | 1663 | Nevydávat legacy 1–99 za OVR 0–200 | IMPLEMENTED | IMPLEMENTED | U | Ø |
| MA-09-0400 | 1663 | Nevymýšlet chybějící vlastnosti | IMPLEMENTED | IMPLEMENTED | R09TABLE | Ø |
| MA-09-0401 | 1663 | Otevřít postranní editor klikem | IMPLEMENTED | IMPLEMENTED | R09TABLE | Ø |
| MA-09-0402 | 1663 | Zachovat filtry | IMPLEMENTED | IMPLEMENTED | R09TABLE | Ø |
| MA-09-0403 | 1663 | Zachovat stránku | IMPLEMENTED | IMPLEMENTED | R09TABLE | Ø |
| MA-09-0404 | 1663 | Zachovat pozici | PARTIAL | PARTIAL | R09TABLE | Ø |
| MA-09-0405 | 1663 | Odlišit počty stránky, filtru a dávky | PARTIAL | PARTIAL | U | Ø |
| MA-09-0406 | 1665 | Explicitní výběr pro hromadnou úpravu, nikoli samotný filtr | PARTIAL | PARTIAL | U | Ø |
| MA-09-0407 | 1665 | Vybrat zobrazené s počtem | PARTIAL | PARTIAL | U | Ø |
| MA-09-0408 | 1665 | Vybrat všechny odpovídající s počtem | PARTIAL | PARTIAL | U | Ø |
| MA-09-0409 | 1665 | Hromadně nastavit podporovanou hodnotu | PARTIAL | PARTIAL | U | Ø |
| MA-09-0410 | 1665 | Hromadně vrátit na Automatic | PARTIAL | PARTIAL | U | Ø |
| MA-09-0411 | 1665 | Hromadně zamknout | PARTIAL | PARTIAL | U | Ø |
| MA-09-0412 | 1665 | Hromadně odemknout | PARTIAL | PARTIAL | U | Ø |
| MA-09-0413 | 1665 | Před potvrzením ukázat zasažené hráče | PARTIAL | PARTIAL | U | Ø |
| MA-09-0414 | 1665 | Ukázat před a po | PARTIAL | PARTIAL | U | Ø |
| MA-09-0415 | 1665 | Ukázat dostupné odvozené dopady | PARTIAL | PARTIAL | R09BULK | Ø |
| MA-09-0416 | 1665 | Zachovat podmínky | PARTIAL | PARTIAL | R09BULK | Ø |
| MA-09-0417 | 1665 | Zachovat přesné kvóty | PARTIAL | PARTIAL | R09BULK | Ø |
| MA-09-0418 | 1665 | Zachovat konzistenci | PARTIAL | PARTIAL | R09BULK | Ø |
| MA-09-0419 | 1665 | Při střetu výslovná oprava | PARTIAL | PARTIAL | R09BULK | Ø |
| MA-09-0420 | 1665 | Celá potvrzená operace jako jediný Undo v session | PARTIAL | PARTIAL | U | Ø |
| MA-09-0421 | 1665 | Undo nemění uložený Run ani historii | PARTIAL | PARTIAL | U | Ø |
| MA-09-0422 | 1667 | Přidat celou dávku | PARTIAL | PARTIAL | S | Ø |
| MA-09-0423 | 1667 | Přidat vybrané | PARTIAL | PARTIAL | J | Ø |
| MA-09-0424 | 1667 | Potvrzení s přesným počtem | PARTIAL | PARTIAL | S | Ø |
| MA-09-0425 | 1667 | Potvrzení s konkrétní množinou | PARTIAL | PARTIAL | J | Ø |
| MA-09-0426 | 1667 | Stránka ani filtr neurčí přidání | PARTIAL | PARTIAL | J | Ø |
| MA-09-0427 | 1667 | Nevybraný zbytek zůstane v návrhu | INCORRECT | INCORRECT | R09ADD J≠ | Ø |
| MA-09-0428 | 1667 | Při nesplnění původních podmínek či kvót výslovně změnit dílčí zadání | PARTIAL | PARTIAL | R09ADD J≠ | Ø |
| MA-09-0429 | 1667 | Nově validovat dílčí zadání | PARTIAL | PARTIAL | R09ADD J≠ | Ø |
| MA-09-0430 | 1667 | Zachovat stabilní identity | PARTIAL | PARTIAL | J | Ø |
| MA-09-0431 | 1667 | Zamezit duplicitnímu přidání | PARTIAL | PARTIAL | J | Ø |
| MA-09-0432 | 1667 | Samotný výběr nemění Run | PARTIAL | PARTIAL | J | Ø |
| MA-09-0433 | 1667 | Dílčí přidání neznamená připravenost celého světa | IMPLEMENTED | IMPLEMENTED | R09ADD | Ø |
| MA-09-0434 | 1669 | Verzovat rozšířený transakční kontrakt | PARTIAL | PARTIAL | R09ADD | Ø |
| MA-09-0435 | 1669 | Dokumentovat kontrakt | IMPLEMENTED | IMPLEMENTED | R09ADD | Ø |
| MA-09-0436 | 1669 | Ověřit kontrakt | PARTIAL | PARTIAL | J | Ø |

### 9.8 · Historické kohorty, příprava a přijetí

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0437 | 1674 | Stejný model patnáctiletých pro počáteční svět i pozdější intake | INCORRECT | INCORRECT | M / M+G | P9 |
| MA-09-0438 | 1674 | Připravit potřebné předchozí ročníky | INCORRECT | INCORRECT | M / M+G | P9 |
| MA-09-0439 | 1674 | Dopočítat individuální vývoj přesně ke startu místo nezávislého losování věku a atributů | INCORRECT | INCORRECT | M / M+G | P9 |
| MA-09-0440 | 1674 | Věk respektuje skutečné W | PARTIAL | PARTIAL | A | Ø |
| MA-09-0441 | 1674 | Vývoj respektuje skutečné W | INCORRECT | INCORRECT | M | P9 |
| MA-09-0442 | 1676 | Vývoj podle podmínek příslušných let | INCORRECT | INCORRECT | M | Ø |
| MA-09-0443 | 1676 | Šest Country ratingů ovlivňuje příležitosti | PARTIAL | PARTIAL | R09HIST | Ø |
| MA-09-0444 | 1676 | Ovlivňují objevení | PARTIAL | PARTIAL | R09HIST | Ø |
| MA-09-0445 | 1676 | Ovlivňují vývoj | PARTIAL | PARTIAL | M | Ø |
| MA-09-0446 | 1676 | Žádný národní vrozený potenciál | PARTIAL | PARTIAL | M | Ø |
| MA-09-0447 | 1676 | Žádná národní technická DNA | PARTIAL | PARTIAL | M | Ø |
| MA-09-0448 | 1676 | Žádná národní osobnostní DNA | PARTIAL | PARTIAL | M | Ø |
| MA-09-0449 | 1676 | Interpolovat chybějící roky podle §5 | PARTIAL | PARTIAL | A | Ø |
| MA-09-0450 | 1676 | Zachovat původ doplněných hodnot | PARTIAL | PARTIAL | A | Ø |
| MA-09-0451 | 1678 | Zohlednit předstartovní retirement | PARTIAL | PARTIAL | M | Ø |
| MA-09-0452 | 1678 | Vyřazené neukládat do výchozího světa | PARTIAL | PARTIAL | M | Ø |
| MA-09-0453 | 1678 | U aktivních zachovat výchozí stav | PARTIAL | PARTIAL | S | Ø |
| MA-09-0454 | 1678 | Zachovat identitu | PARTIAL | PARTIAL | S | Ø |
| MA-09-0455 | 1678 | Zachovat reprodukovatelné vstupy | PARTIAL | PARTIAL | S | Ø |
| MA-09-0456 | 1678 | Zachovat seed | PARTIAL | PARTIAL | S | Ø |
| MA-09-0457 | 1678 | Zachovat verzi modelu | PARTIAL | PARTIAL | R09HIST | Ø |
| MA-09-0458 | 1678 | Kdo skončí během Runu, zůstane v historii · §21 | PARTIAL | PARTIAL | R09HIST | Ø |
| MA-09-0459 | 1680 | Doporučit očekávaný počet současných hráčů z historických populací a Country podmínek | NOT IMPLEMENTED | NOT IMPLEMENTED | R09HIST M≠ | Ø |
| MA-09-0460 | 1680 | Přirozený počet plyne z generací, variability a kariér | INCORRECT | INCORRECT | M / M+G | P9 |
| MA-09-0461 | 1680 | Připustit přesný ruční počet | PARTIAL | PARTIAL | A | Ø |
| MA-09-0462 | 1680 | Nevydávat ruční počet za přirozený výsledek | PARTIAL | PARTIAL | R09HIST | Ø |
| MA-09-0463 | 1680 | Nedostatek k cíli přiznat a řešit konfigurací nebo kalibrací | PARTIAL | PARTIAL | R09HIST | Ø |
| MA-09-0464 | 1680 | Nedoplňovat umělé hráče potichu | PARTIAL | PARTIAL | R09HIST | Ø |
| MA-09-0465 | 1682 | Před W1 opakovaně měnit generační podmínky | PARTIAL | PARTIAL | S | Ø |
| MA-09-0466 | 1682 | Opakovaně regenerovat celý výchozí svět | PARTIAL | PARTIAL | R09REGEN | Ø |
| MA-09-0467 | 1682 | Vybrané země | PARTIAL | PARTIAL | L | Ø |
| MA-09-0468 | 1682 | Vybrané generace | NOT IMPLEMENTED | NOT IMPLEMENTED | R09REGEN | Ø |
| MA-09-0469 | 1682 | Vybrané hráče | PARTIAL | PARTIAL | R09REGEN | Ø |
| MA-09-0470 | 1682 | Zachovat zámky profilů | PARTIAL | PARTIAL | L | Ø |
| MA-09-0471 | 1682 | Zachovat zámky polí | INCORRECT | INCORRECT | K2 | Ø |
| MA-09-0472 | 1682 | Zachovat skupiny | NOT IMPLEMENTED | NOT IMPLEMENTED | R09REGEN | Ø |
| MA-09-0473 | 1682 | Zachovat session mechanismy | PARTIAL | PARTIAL | K | Ø |
| MA-09-0474 | 1682 | Ukázat neproveditelné vazby | PARTIAL | PARTIAL | R09REGEN | Ø |
| MA-09-0475 | 1682 | Pozdější změny pouze auditovaným zásahem | PARTIAL | PARTIAL | R09REGEN | Ø |
| MA-09-0476 | 1682,1694 | Náhled, diff a potvrzení dopadů na ranking | NOT IMPLEMENTED | NOT IMPLEMENTED | R09REGEN | Ø |
| MA-09-0477 | 1682,1694 | Totéž na přihlášky | NOT IMPLEMENTED | NOT IMPLEMENTED | R09REGEN | Ø |
| MA-09-0478 | 1682,1694 | Totéž na další závislosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R09REGEN | Ø |
| MA-09-0479 | 1684 | Přijetí přesně prohlédnutého výsledku bez přelosování | PARTIAL | PARTIAL | S | Ø |
| MA-09-0480 | 1684 | Odmítnutý výsledek není autoritativní | PARTIAL | PARTIAL | S | Ø |
| MA-09-0481 | 1684 | Nová varianta výslovně ruší starý souhlas | PARTIAL | PARTIAL | S | Ø |
| MA-09-0482 | 1684 | Změna podmínek ruší neplatný souhlas | PARTIAL | PARTIAL | S | Ø |
| MA-09-0483 | 1686 | Změřit dobu odhadu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0484 | 1686 | Změřit dobu přípravy populace | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0485 | 1686 | Změřit paměť | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0486 | 1686 | Správnost odhadu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0487 | 1686 | Přirozené kolísání | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0488 | 1686 | Shoda historických ročníků | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0489 | 1686 | Cena předgenerování | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0490 | 1686 | Automatický výpočet odhadu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0491 | 1686 | Interval odhadu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0492 | 1686 | Spouštění a cache | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0493 | 1686 | Kalibrace retirementu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0494 | 1688,1702 | Odložené použití ručních startovních pravidel na budoucí intake bez implicitní volby | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0495 | 1688 | Nepotvrzená alternativní výchozí volba konkrétních hráčů či receptu · viz M6385 | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0496 | 1688 | Zachovat verzovanou konfiguraci a původ Package | PARTIAL | PARTIAL | R09REGEN | Ø |

### 9.9 · Přesné kvóty, odchylky a místní regenerace

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0497 | 1635,1652,1692 | Při Automatic změnit přesně požadovanou část | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-09-0498 | 1635,1652,1692 | Přizpůsobit součet, např. Bogemie 40 → 80 přidá 40 | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-09-0499 | 1635,1652,1692 | Nepřerozdělit zbytek kvůli původnímu celku | NOT IMPLEMENTED | NOT IMPLEMENTED | U | Ø |
| MA-09-0500 | 1635,1652,1692 | Pevný celek jako samostatná společná podmínka | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0501 | 1635,1652,1692 | Ukázat řešení střetu pevného součtu s kvótami | PARTIAL | PARTIAL | Q | Ø |
| MA-09-0502 | 1635,1652,1692 | Ukázat řešení střetu se zámky či dalšími podmínkami | INCORRECT | INCORRECT | L | Ø |
| MA-09-0503 | 1635,1652,1692 | Nikdy tiše neměnit kvótu | INCORRECT | INCORRECT | L | Ø |
| MA-09-0504 | 1682,1694 | Zachovat přesně hráče mimo dotčenou oblast | PARTIAL | PARTIAL | L | Ø |
| MA-09-0505 | 1682,1694 | Zachovat přesně jejich atributy | PARTIAL | PARTIAL | L | Ø |
| MA-09-0506 | 1682,1694 | Regenerovat jen dotčenou část a nutné návaznosti | PARTIAL | PARTIAL | L | Ø |
| MA-09-0507 | 1682,1694 | Při blokující společné podmínce nejprve zobrazit konflikt | INCORRECT | INCORRECT | L | Ø |
| MA-09-0508 | 1682,1694 | Nabídnout výslovné řešení bez skrytého přelosování | PARTIAL | PARTIAL | R09REGEN | Ø |
| MA-09-0509 | 1682,1694 | Bez automatického zásahu do sportovní historie | PARTIAL | PARTIAL | R09REGEN | Ø |
| MA-09-0510 | 1696 | Porovnat skutečný návrh s přirozeným očekáváním téhož světa a modelu | NOT IMPLEMENTED | NOT IMPLEMENTED | R09NAT Q≠ | Ø |
| MA-09-0511 | 1696 | Zvýraznit velké odchylky | PARTIAL | PARTIAL | R09NAT | Ø |
| MA-09-0512 | 1696 | Nevydávat základ za jistotu ani povinný ideál | PARTIAL | PARTIAL | R09NAT | Ø |
| MA-09-0513 | 1696 | Odlišit Vynuceno zadáním od dalších neobvyklostí | PARTIAL | PARTIAL | R09NAT Q≠ | Ø |
| MA-09-0514 | 1696 | Neobvyklost sama není porušení, oddělit varování a tvrdou validaci | PARTIAL | PARTIAL | R09NAT | Ø |
| MA-09-0515 | 1698 | Kvóta nezmění retirement podle národnosti | PARTIAL | PARTIAL | M | Ø |
| MA-09-0516 | 1698 | Hledat přípustnou zjednodušenou minulost v platném modelu | NOT IMPLEMENTED | NOT IMPLEMENTED | R09NAT M≠ | P9 |
| MA-09-0517 | 1698 | Vysvětlit doložené atypické znaky | NOT IMPLEMENTED | NOT IMPLEMENTED | R09NAT | Ø |
| MA-09-0518 | 1698 | Netvrdit větší minulé ročníky či méně retirementů bez výpočtu | PARTIAL | PARTIAL | R09NAT | Ø |
| MA-09-0519 | 1698 | Změna generačních nebo kariérních pravidel je zvláštní vstup bez národního potenciálu | PARTIAL | PARTIAL | R09NAT | Ø |
| MA-09-0520 | 1700 | Zastavit dlouhý výpočet | NOT IMPLEMENTED | NOT IMPLEMENTED | R09STOP | Ø |
| MA-09-0521 | 1700 | Prohlédnout průběžné nejlepší návrhy | NOT IMPLEMENTED | NOT IMPLEMENTED | R09STOP | Ø |
| MA-09-0522 | 1700 | 73 z 80 označit jako nesplněno | PARTIAL | PARTIAL | R09STOP Q≠ | Ø |
| MA-09-0523 | 1700 | Nelze přijmout jako 80 | IMPLEMENTED | IMPLEMENTED | R09STOP Q≠ | Ø |
| MA-09-0524 | 1700 | Pokračovat s menším počtem jen po explicitní změně | PARTIAL | PARTIAL | R09STOP | Ø |
| MA-09-0525 | 1700 | Znovu validovat | PARTIAL | PARTIAL | R09STOP | Ø |
| MA-09-0526 | 1700 | Znovu přijmout | PARTIAL | PARTIAL | R09STOP | Ø |
| MA-09-0527 | 1700 | Částečný návrh není autoritativní | IMPLEMENTED | IMPLEMENTED | R09STOP | Ø |
| MA-09-0528 | 1700 | Zastavení samo nic nepřidá | PARTIAL | PARTIAL | R09STOP | Ø |
| MA-09-0529 | 1700 | Zastavení samo nic neuloží | PARTIAL | PARTIAL | R09STOP | Ø |
| MA-09-0530 | 1702 | Efektivní solver bez předepsaného rejection samplingu | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0531 | 1702 | Měření neobvyklosti | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0532 | 1702 | Limity výpočtu bez předepsaného počtu pokusů | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0533 | 1702 | Statistická nejistota bez předpokladu přesných pravděpodobností | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0534 | 1702 | Barevné prahy | UNDECIDED | UNDECIDED | M | Ø |
| MA-09-0535 | 1702 | Číselné koeficienty | UNDECIDED | UNDECIDED | M | Ø |

### Doplnění · Výjimky, meze a volitelné chování

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-09-0536 | 1497,1678 | Start bez nutnosti vytvářet již retired historické hráče | PARTIAL | PARTIAL | S | Ø |
| MA-09-0537 | 1511 | Spuštění bez ručně dopsaných souhrnů titulů či nejlepšího rankingu bez výsledků | PARTIAL | PARTIAL | S | Ø |
| MA-09-0538 | 1519,1527 | Historická policy ponechá status i při pozdějším odmítnutí pro kapacitu | PARTIAL | PARTIAL | R09TAIL | Ø |
| MA-09-0539 | 1539 | Aktivní řízení hráče nepřechází trvale na Admina ani po zásahu | PARTIAL | PARTIAL | R09TAIL | Ø |
| MA-09-0540 | 1639 | Není povinné předgenerovat všechny sezony | IMPLEMENTED | IMPLEMENTED | R09TAIL | Ø |
| MA-09-0541 | 1678 | + Volitelně zobrazit agregáty vyřazených | NOT IMPLEMENTED | NOT IMPLEMENTED | R09TAIL | Ø |
| MA-09-0542 | 1678 | Není nutno uchovat detail a profily předstartovních vyřazených | IMPLEMENTED | IMPLEMENTED | R09TAIL | Ø |

## Důkazy

### Vlastní krátké kontroly B a C

23. 12. 2026, oddělené pracovní kopie, Linux, Python 3.12.16, pytest 9.2.0, FastAPI 0.162.0, Pydantic 2.14.2, SQLAlchemy 2.1.6, SQLite 3.55.0. Přítomné soubory v src, tests, config a pyproject.toml jsem porovnal s Git bloby, bez rozdílu. Výřezy nejsou plnými checkouty. U obou 13 723 souborů z těchto stromů mimo výřez. Dočasné databáze, lokální Uvicorn, samostatné cílené kontroly bez nové Actions nebo dlouhé simulace. U vybraných testů `python -B -m pytest -p no:cacheprovider` na každém pinu 11/12 (B 5,80 s, C 5,42 s) plus 2/2 (B 5,43 s, C 5,83 s). 95 a 100 varování v příslušných skupinách na každém pinu, v první mj. zastarávající podpis SQLAlchemy reset. Níže jsou přesné testy a další malé sondy. Restart Uvicornu zde proběhl ve stejném procesu. Bez klikacího ověření desktopu, instalace nebo společného Gen II průchodu.

**A · Admin HTTP, vlastní sonda.** [_world, _generation a _dump B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_player_generation_calendar_gate.py#L24-L58) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_player_generation_calendar_gate.py#L24-L58), [preview_run_calendar_initial_pool B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_players.py#L991-L1007) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L991-L1007), [RunCalendarInitialPoolPreviewService.preview B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_calendar_initial_pool_preview_service.py#L26-L167) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_calendar_initial_pool_preview_service.py#L26-L173), [CalendarInitialPlayerPoolGenerator B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_initial_pool.py#L68-L226) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_initial_pool.py#L68-L226). Přes službu prázdný Run a uložená kopie `official_fax_world`, čistě syntetický kalendář `RunCalendar(2,2,2030,3)`, seed 802. POST `/admin/players/runs/run/branches/branch/initial-pool/world-package/calendar-preview`. Deset požadavků na pin, výchozí cíl 4. Výsledky B i C shodné.

| Vstup | Pozorování |
|---|---|
| 15–15, pak znovu po ostatních kontrolách | 200, čtyři narození 2015 W1. První W1 sezony je 2030 W2. Celá odpověď shodná. |
| 45–45 | 200, čtyři narození 1985 W1. |
| Minimum 14, maximum 46, rozsah 30–20 samostatně | Třikrát 422, včetně konkrétního konfliktu min/max. |
| Země BOG | 200, Bogemia 1–4, věky 21, 45, 23, 30. |
| Kvóta BOG 2, pak 5 | 200 se 2 BOG, 1 GER, 1 POL. Poté 409, součet kvót přes cíl. |
| Počet null, poté prázdný keep_player_ids | Dvakrát 422. Samo o sobě nedokazuje absenci jiné cesty. |

SQL výpis před a po shodný. Validátor odmítá stáří ≤15×W v dokončených týdnech. Při W=1 vyloučí věk 15. Věky filtruje přes podmíněné váhy stadií, regiony přes průnik geografického a cestovního filtru. Kontrola roku narození používá směs ročníků a označení zdroje. Pro ratingy u verzované historie 1954–2050 používá resolve_effective a uvádí druh i zdrojové roky podle prvního výsledku. Mimo rozsah vrací nejbližší pozorování. Jednotlivé osudy kohort nesimuluje. Další důkaz vyžaduje první skutečný W1 intake vedle startovního minima, W=1 a ověření interpolací. **0010** dokládá konkrétní přípustný Run pod 1 000 i po Save v S.

**S · Admin HTTP od přijetí po obnovu.** [test_review_adopt_save_reopen_and_materialized_fork_preserve_actual_clock a druhý test B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_initial_world_adoption.py#L17-L213) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_initial_world_adoption.py#L17-L213) (parametr `clock0`, druhý `test_mismatched_review_and_late_source_change_cannot_write`). [calendar-adoption B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_players.py#L1043-L1087) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L1043-L1087), [CalendarInitialWorldAdoptionService._candidate, review a confirm B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_initial_world_adoption_service.py#L138-L366) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_initial_world_adoption_service.py#L136-L317), [CalendarInitialWorldState a bootstrap_calendar_player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_initial_world.py#L42-L240) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_initial_world.py#L44-L267). W52, offset 35, start 2030, tři sezony, čtyři hráči. Náhled 0 → 4 bez zápisu, POST 201 se shodným otiskem světa a lifecycle. Opakování identické před i po Save, zvláštní Save 201, původní revize r0 a r1 i nová prošly kontrolou. Uložený seznam 4, fork se stejnými hráči, oba stavy shodné po opětovném spuštění serveru. Druhý test na Earth defaultu odmítl 409 odlišný HEAD, ID příkazu, seed 803 a verzi draftu bez změny výpisu. Zkontroloval také změnu zdroje po review. Při prvním potvrzení server deterministicky rekonstruuje kandidáta a ověří otisk, neprovádí nové náhodné hledání. Test nepokrývá souběžné potvrzení, všechny modely ani ruční odmítnutí v UI. Je to `population_only` bez Health a sportovního stavu. Klient testu nepředává v87. Nepotvrzuje profesionální členství.

**L · Původní registr, vlastní HTTP sonda.** [Server a syntetické země AAA, BBB B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_initial_player_pool_api.py#L18-L88) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_initial_player_pool_api.py#L18-L88), [custom_api_payload B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_initial_player_pool_api.py#L192-L225) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_initial_player_pool_api.py#L192-L225), [AdminPlayersPage B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/AdminPlayersPage.tsx#L44-L81) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AdminPlayersPage.tsx#L44-L81), [regenerate_initial_pool_unlocked, create_custom_player, lock a unlock B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_players.py#L1149-L1228) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L1149-L1228), [InitialPlayerPoolService B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_player_pool_service.py#L102-L224) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_player_pool_service.py#L102-L224), [generate B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L491-L546) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L491-L546) a [regenerate_unlocked B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L617-L681) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L617-L681). Vše pod `/admin/players` na dočasném JSON registru, odděleném od Runu.

1. Prázdná sezona 2000/2001, POST `initial-pool/regenerate-unlocked`, seed 7, země AAA, cíl 8, dry_run true. HTTP 200 s **6 AAA + 2 BBB**. Prázdná větev volá generate_pool bez země ani regionu. Totéž předání parametrů platí pro ostrý zápis, jeho variantu s prázdným poolem jsem nespouštěl.
2. Dvakrát POST `custom` s ID custom-A a custom-B. Oba 200 a locked. Regenerace AAA s cílem 1 a dry_run false vrátila 200, oba zůstali a metadata změnila cíl na 2. GET potvrdil oba. Počet volných míst se ořízne na nulu a výsledek přepíše cílový počet délkou seznamu.
3. POST `custom-B/unlock` vrátil false. Při regeneraci AAA na čtyři přežil custom-A, custom-B zmizel. Po POST `custom-A/lock` a regeneraci BBB na tři se seedem 8 zůstaly čtyři objekty AAA beze změny. Sedm hráčů shodných po restartu. Pro region je stejný výběr v kódu. Bez důkazu libovolného zásahu do rozehrané Tour. Konstrukce v [InitialPoolGeneratedPlayer B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L224-L234) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L224-L234) omezuje věk 15–45. Na C navíc [G3 v §1](chapter_01.md#důkazy) prokazuje ruční dvojici v prázdné nativní kariéře a [projekce](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/manual_exhibition_player.py#L28-L86) kontroluje věk pro samostatný zápas.

**Q · Pevné kvóty.** [Testy služby B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_world_exact_country_quotas.py#L25-L133) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_world_exact_country_quotas.py#L25-L133), [RunWorldInitialPoolPreviewRequest B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_world_initial_pool_preview_service.py#L204-L272) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_world_initial_pool_preview_service.py#L195-L263), [InitialPlayerPoolGenerator.generate B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L496-L615) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L496-L615). Prošly `test_exact_country_quotas_and_automatic_remainder_are_deterministic`, `test_keep_reroll_preserves_identity_and_exact_country_quota`, tři případy `test_impossible_quotas_fail_closed` a `test_kept_players_cannot_break_a_country_quota`. Z 50 hráčů 10 BOG, 15 GER, 25 ROU. Po Keep šesti hráčů a přechodu 802 → 803 stejné počty, stejné ponechané objekty bez trvalých zámků. Odmítnut součet 55/50, chybějící další země, nezpůsobilá země i dva ponechaní proti kvótě 1. Adaptér tří zemí a kalendářní kontrola jsou náhrady. Není prokázána kombinace s obecnými skupinami, vysvětlení odchylek ani Automatic total.

**K · Ochrana v session.** [test_keep_preserves_entire_real_source_player_objects_and_regenerates_remaining_slots B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_world_session_keep.py#L20-L91) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_world_session_keep.py#L20-L91), [test_field_locks_are_source_ability_edits_and_never_permanent_player_locks B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_world_session_keep.py#L161-L203) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_world_session_keep.py#L161-L203), [test_update_automatic_new_keep_seed_and_adoption_without_career_lock B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_world_verified_session_edits.py#L17-L126) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_world_verified_session_edits.py#L17-L126). Přes skutečnou službu se syntetickým adaptérem dvou zemí, bez DB a kontroly kalendáře. Ponecháni 3 ze 32, regenerováno 29 ve věku 18–25. Zámek techniky přešel do návrhu s manual_override, bez trvalého locku. V session v2 návrat clutch na Automatic obnovil původní hodnotu. Pokud se ponechal celý hráč, uzamčené pole přežilo další pokus. [_apply_preview_field_locks B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_world_initial_pool_preview_service.py#L23-L111) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_world_initial_pool_preview_service.py#L23-L111) přijímá dvě schopnosti a sedm atributů 1–99, nikoli výšku. Hlídá chybějící ID a neslučitelnost schopností. Simulace kariéry se zde neověřovala.

**K2 · Protipříklad ve stejné službě.** [regenerateAction B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSetupPanel.tsx#L273-L348) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L273-L348) ponechá ve v2 pouze zámky těch ID, kde je vybráno také celé Ponechat. [fieldPreviewAction B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSetupPanel.tsx#L351-L379) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L351-L379) po Keep vyloučí přímou regeneraci pole. [_preview_verified_session B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_world_initial_pool_preview_service.py#L724-L775) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_world_initial_pool_preview_service.py#L715-L766) vyžaduje právě takto zúžené zámky. Vlastní sonda použila pomocné funkce z testu K. Po `_after_two_keeps()` (802, 803, 804) zůstávají P-2000-BOG-0001 a 0003 v Keep. První jiný profil P-2000-BOG-0002 měl clutch 42. Přes `_v2` a edit uzamčeno na 99, přes `_continue` a keep se seedem 805 pro 0001 a 0003 předán stejný seznam polí jako v klientu, tedy prázdný. **Tentýž player_id má 60, zámky prázdné.** Předání původního zámku skončilo ValueError o nepřípustné změně locks. Bez výslovného odemknutí. Průchod v UI odvozen ze zdroje, služba spuštěna, žádný commit do Runu.

**D · Rozpracovaný návrh.** [test_actual_sqlite_proposal_save_list_reopen_without_regeneration_and_scope B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_generation_proposals.py#L19-L112) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_generation_proposals.py#L19-L112), [save_run_generation_proposal a read_run_generation_proposal B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_players.py#L640-L750) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L640-L750). Uložení 32 hráčů, vybraných ID a seedu 802, seznam bez těžkého obsahu, cizí Run 409, nová továrna relací nad stejným SQLite vrátila shodný objekt. Opakování idempotentní, jiný popisek téhož ID odmítnut. Náhradní repo bez možnosti instalace, vypnutá kontrola generačního kontextu. Chybí skutečná změna cíle, návrh s poli, nový proces a obnovení přes UI.

**J · Vybraní hráči.** [_prepared B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_selected_initial_world_append.py#L38-L86) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_selected_initial_world_append.py#L38-L86), [test_direct_preview_and_explicit_commit_use_same_production_generation_and_sqlite B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_selected_initial_world_append.py#L184-L220) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_selected_initial_world_append.py#L184-L220), [preview a commit B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_players.py#L475-L573) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L475-L573), [compose_selected_initial_world_append B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_world_initial_world_service.py#L194-L264) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_world_initial_world_service.py#L194-L264). Už uložené 3 BOG, nový zdroj 6 BOG, vybrána 2 nová ID. Náhled nezměnil stav, špatný otisk 409, správný přidal přesně tyto dva, opakování 409. Volání přímo na handler se skutečnou SQLite, nahrazená kontrola balíčku a kontextu. [Zdroj, výběr a potvrzení B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSelectedAppendPanel.tsx#L49-L216) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSelectedAppendPanel.tsx#L49-L216) vytváří samostatný zdroj bez obecných kvót, omezený na již uložený InitialWorld. Samotný výběr zdrojových dvou ze šesti nedokazuje obcházení závazné kvóty. Ověřit následné uchování zbytku a výslovně podmíněnou dílčí dávku.

**V · Viewer HTTP.** [test_viewer_next_gen_uses_lifecycle_visibility_and_never_future_pregeneration B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_visible_prospects_api.py#L128-L257) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_visible_prospects_api.py#L128-L257) vkládá W2 viditelný a W3 budoucí záznam. GET `/viewer/runs/run/prospects/next-gen` skončil na B i C již při prvním očekávání 200 na ř. 203. Odpověď 409, `prospect_read_model_unavailable`, `Viewer Branch has no Saved Revision boundary` z [kontroly Saved hranice B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L7482-L7497) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L7490-L7505). Test se nedostal ke kontrole výpisu, stránkování ani historického Adminu. Stejné ID uvádí [noční seznam](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L35-L45), příčina noční chyby z toho neplyne. Chybí pozitivní ověření nad skutečnou Saved revizí a samostatná kontrola nativního Vieweru.

### Statická kontrola na obou pinech

**U · Vstup uživatele a hranice podpory.** [RunPlayerGeneratorPage B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunPlayerGeneratorPage.tsx#L14-L64) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunPlayerGeneratorPage.tsx#L14-L64) volí podle kalendáře, Admin si nevybírá World/Custom. Pro (W61, offset 37, 2000, 50 sezon) [RunInitialWorldSetupPanel B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSetupPanel.tsx#L121-L193) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L121-L193) sestavuje požadavek s výchozím počtem 64, explicitním cílem 1–1 000, podmínkami a country_serial.v1. [Filtry a součet B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSetupPanel.tsx#L755-L865) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L755-L865) umožňují Automatic pro vybrané vlastnosti a ukazují doplněk do pevného součtu. V ostatních kalendářích [generate B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunCalendarPlayerPreviewPanel.tsx#L23-L103) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunCalendarPlayerPreviewPanel.tsx#L23-L103) posílá svět, seed, počet 1–10 000 (výchozí 128) a věkové meze. Kvóty dostupné v A zde formulář neposílá. [Kontrola a přijetí B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunCalendarPopulationControls.tsx#L19-L140) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunCalendarPopulationControls.tsx#L19-L140) váže aktuálnost na revizi a draft, vyžaduje souhlas a zvláštní Save. Označení `adoption_supported=false` samotného pool preview nevylučuje tuto samostatnou cestu S.

Oba požadavky světového generátoru (Q a A) vyžadují nebo doplní číselný cíl a vedou do alokace podle tohoto cíle. Vynechání hodnoty znamená 128. Také [zvláštní přidání B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSelectedAppendPanel.tsx#L37-L77) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSelectedAppendPanel.tsx#L37-L77) a na C G používají počet. L s chybějícím počtem zachová původní velikost výseku, neumí vzít kombinaci dílčích kvót nad přirozeným základem. Roční služba H není náhled výchozího světa. **0497–0499** tedy v prověřených vstupních cestách přípravy světa nemají režim Automatic s lokálním přepočtem dle v84. Částečné zachování nezasažených objektů v L se započítává jen u 0504–0506.

[Souhrny a sloupce B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/GeneratedPlayerReviewInspector.tsx#L43-L143) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GeneratedPlayerReviewInspector.tsx#L43-L143), [preference B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/GeneratedPlayerReviewInspector.tsx#L170-L202) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GeneratedPlayerReviewInspector.tsx#L170-L202) a [výběr B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/GeneratedPlayerReviewInspector.tsx#L266-L409) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GeneratedPlayerReviewInspector.tsx#L266-L409) rozlišují 1–99 od OVR, dostupná pole, jméno, zemi, věk, potenciál, přehled celé dávky, stránku a filtr, lokální uložení sloupců a zvlášť Keep. [Hromadné změny B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunInitialWorldSetupPanel.tsx#L1031-L1197) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L1031-L1197) ukazují před a po, Automatic pro pole, serverovou kontrolu a Undo předchozího náhledu s kontrolou otisku. Rozhraní A má pevné sloupce, stránku 50 a zdrojové schopnosti. Není prokázána shoda obou rozhraní, odvozené dopady ani zachování pozice. Otestovat více než 50 hráčů, skrytý výběr, návrat z editoru, nepřístupné úložiště prohlížeče a změnu HEAD během požadavku.

**H · Připravené ročníky.** [Admin preview a materialize B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_players.py#L1008-L1042) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L1008-L1042) → [build_native_calendar_cohort B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_calendar_cohort_service.py#L109-L218) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_calendar_cohort_service.py#L109-L218) → [NativeCalendarCohortService.materialize B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_calendar_cohort_service.py#L380-L493) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_calendar_cohort_service.py#L380-L493). Verze a otisk policy, roční základ upravitelný, W týdnů, rok populace odpovídá datu zpřístupnění minus 15. Generuje oddělené ID a připravený profil. Kontroluje HEAD, obsah a kolize, další kohorta vyžaduje čistý uložený zdroj. Tato cesta sama nedokládá automatický každoroční přísun. Na ř. 190–217 začíná číslování znovu po týdnech, uložené zobrazované jméno má tvar `BOG Prospect 03-0001`. To odporuje dočasné konvenci pro nové hráče i návaznosti pořadí podle M1654. V A naopak název a číslo fungují. Zvlášť prověřit čítač při větvení a případnou další transformaci jména ve Vieweru.

[_transition_candidate B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_service.py#L1322-L1377) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1350-L1405) → [prepare_native_tour_week B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_native_tour_week.py#L198-L265) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_native_tour_week.py#L240-L307) → [build_calendar_prospect_birth_event B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_prospect_birth.py#L117-L191) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_prospect_birth.py#L117-L191) a [advance_calendar_lifecycle_with_prospects B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_prospect_birth.py#L240-L268) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_prospect_birth.py#L240-L268). Vybírá se uložený zdroj pro následující ordinal, ověří se rok, week, věk 15 a vlastnictví. Do lifecycle přibude aktivní hráč bez Tour vstupu. Neprokazuje otevření vůbec prvního W1 ani pořadí všech slotů. [Test v87 B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_native_turn_pro_v87_birth.py#L23-L62) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_native_turn_pro_v87_birth.py#L23-L62) vkládá připravený záznam a používá přeladěný model, zde pouze čtený.

**T · Členství a hráčská AI.** [Volba a odeslání B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunCalendarPopulationControls.tsx#L19-L55) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunCalendarPopulationControls.tsx#L19-L55) má v87 a výslovnou historickou možnost na ř. 116–120. [Výchozí request B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_initial_world_adoption_service.py#L33-L46) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_initial_world_adoption_service.py#L27-L40) bez policy naopak ponechává historické chování podle [PlayerLifecyclePolicy B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/lifecycle.py#L24-L41) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/lifecycle.py#L24-L41). Z pohledu M1543 se počítá Admin, samotné API tento default nevyvrací. V cestě U pro původní FAX není v požadavku výběr pravidla. U zahájeného světa prokazuje [_turn_pro B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_player_career.py#L53-L82) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py#L53-L82) rozlišení výchozího členství, rozhodnutí AI a starší první přihlášky. Chybí důkaz dřívější WC, slotu, starých uložených revizí a úplné historie referenčního FAX.

- H používá [native_turn_pro_decisions B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_native_tour_week.py#L37-L98) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_native_tour_week.py#L37-L98), [výchozí v2 B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/turn_pro_model.py#L101-L121) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_model.py#L101-L121), [weekly_turn_pro_chance a decide_turn_pro B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/turn_pro_model.py#L159-L273) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_model.py#L159-L273) a [vlastní pozorování a traits_from_world B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/turn_pro_model.py#L544-L643) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_model.py#L549-L648). Podmíněný roční hazard podle věku je dělen skutečným W, po posledním věkovém bodě se použije poslední základ. Bez povinného přechodu v určitém věku či po určitém počtu odkladů. Porovnává se deterministický los pro hráče a cíl. Přímý efekt domácí příležitosti pro předem oznámené edice, bez záruky vážení velikostí. Žádné samostatné cíle pro D08.
- [perceive_self B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/turn_pro_perception.py#L140-L216) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_perception.py#L140-L216) bere vlastní atributy, chybu úrovně, skupin i atributů, sebereflexi, sebevědomí, nejsilnější skupinu a pevný práh. Financial Level zůstává None, zadaný je odmítnut. V2 nevyužívá větev relativní skutečné síly v1. Povaha a ambice působí jen při známých znacích. U hráčů přidaných po startu je tento zdroj z počátečního světa nemá. Chybí test izolace od všech informací soupeřů, reprodukce odhadu po změně defaultů i měření relativní přesnosti.
- [Validace B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_lifecycle.py#L122-L149) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py#L122-L149) a [advance_calendar_lifecycle B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_lifecycle.py#L190-L284) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py#L190-L284) vyžadují retirement právě podle uloženého věku. Tato nativní cesta nepřipustí dřívější zdravotní konec. Rozhodnutí turn_pro smí patřit jen předchozím identitám. Přidaný patnáctiletý může být kandidátem nejdřív další week. Viz nálezy. [player_turn_pro_history, turn_pro_public_fields, turn_pro_home_opportunities a professional_ranking_players B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py#L808-L937) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L942-L1075) rozlišují výjimku retired_without_turn_pro, zveřejní ID a berou do nového výpočtu členy s dřívějším vstupem i bez přihlášky. [Záznam přechodu B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_service.py#L1705-L1736) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1747-L1778) nese model, rozhodnutí a veřejná pole. Bez ověření veřejného zobrazení, nulových bodů, NR a samostatného auditu výjimky.
- [Submit B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_service.py#L1844-L1862) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1890-L1907) → [require_professional_for_entry B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/turn_pro.py#L113-L133) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro.py#L114-L142) porovnává týden včetně rovnosti. [Adopt saved draw B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_service.py#L1548-L1575) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1582-L1614) → [require_professional_saved_draw B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_canonical_draw_adoption.py#L32-L76) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_canonical_draw_adoption.py#L31-L75) kontroluje před vložením edice hlavní los, WC i kvalifikaci proti vlastněnému lifecycle bez ohledu na Ranked. Na C navíc kontrola historické účasti pro prestart. Toto je statický důkaz pro převzetí, samostatné nabízení a přidělování WC mimo tento tok zbývá projít.

**M · Mechanika počátečního světa.** V klíči důkazu znamená M u UNDECIDED pouze rozhodovací text z druhého sloupce. U posuzovaných implementací viz následující rozbor.

- A a Q vedou do [_generate_player B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L792-L899) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L792-L899). Větev RNG podle sezony, země a pořadí vybere stadium a věk, potom potenciál a růst, odhadne současnou sílu a teprve poté dotvoří archetyp, atributy, osobnost a přesné narození. [_current_ability B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L1047-L1078) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L1047-L1078) počítá přímo z věku v celých letech, potenciálu, křivky a prostředí v roce startu. Chybí vývoj předchozích ročníků ke konkrétnímu týdnu podle tehdejších podmínek. [Váhy zemí B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/initial_pool.py#L958-L997) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L958-L997) zohledňují ročníky pro výběr země. Potenciál a povaha nemají přímý koeficient národní síly. Kód země je ovšem částí seedu. Statistická nezávislost neověřena.
- H oproti tomu připravuje patnáctileté po týdnech přes `materialize_prospect_sporting_profile`. V živé simulaci [develop_and_recover B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/calendar_sporting_week.py#L162-L215) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_sporting_week.py#L172-L233) pracuje s dokončeným týdnem, W, konkrétními atributy a časováním vývoje. Rozpor s M1674–1676 je už v odlišném modelu a chybějících vstupech. Zjednodušení předstartovního období je dovoleno. Přesná velikost rozdílu, talent a bilance jsou předmětem D08.
- [Kontrola retirement B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_initial_world.py#L115-L128) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_initial_world.py#L118-L131) odmítá věk alespoň na hranici uložené policy. Neexistuje zde výběr přeživších z předchozích simulovaných ročníků. Kontrola při přijetí a samostatná alokace zemí v Q nedokládají dopočet odchodů před startem, přirozený počet ani současnou splnitelnost všech podmínek.

**G · Pouze C, nový nativní Run bez předpřipravených budoucích hráčů.** Statický průchod. [Číselný cíl](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_profiles.py#L83-L86) a [opening](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_profiles.py#L278-L284) → [NativeSetup](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_creation.py#L77-L92) (v87, fresh_without_history.v1, retirement 46) → [_prepare](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_creation.py#L361-L445) a [create](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_creation.py#L584-L621). Stejný vstupní model jako A, navíc sportovní kořen a Health. Počáteční obsah Saved tvoří pouze initial_world a run_package_state.

[_decode_head](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L576-L588) čte uložený zdroj budoucích hráčů. [Napojení](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l5.py#L658-L671) a [mirror_prospects](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/k27.py#L58-L85) pracují s již existujícím zdrojem. Přes [preview](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/runtime_l2.py#L954-L967) a [_transition_candidate](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1350-L1399) se v jeho nepřítomnosti použije prázdný snímek. [prepare_native_tour_week](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_native_tour_week.py#L253-L294) pro další týden bere jen záznamy ze zdroje, i přes změnu sezony. Bez externí přípravy není odkud vzít novou kohortu. Admin akce H vyžaduje samostatný příkaz. Proto 0215 na C v této cestě INCORRECT. Vliv ručně dodaných ročníků, jiných kořenů, starších uložení a skutečný počet hráčů po letech zůstává k ověření. Tento úsudek se na B nepřenáší.

### Rozhodnutí, noční měření a samostatná práce

Rozsah a odkazy D01–D09 viz [registr](source_registry.md#pozdější-rozhodnutí), zejména [pozdější závěr](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md#L197-L202). Pro 0007–0010, 0019–0036 a 0437–0461 platí D06. FAX W61 má 75 běžných edic + Finals, 25 sportovních sezon, rozšířeně 50, alespoň 1 000 dosud neukončených kariér s patnáctinami před W1. Dřívějších 80 edic je historická kontrola. W80 znamená jiný kalendář. D01 stanoví ATP 2000–2026, 27 sezon W52, dvě sousední jen jako mezikrok. D02 a D03 zachovávají zvláštní schválení obsahu a distribuce. Import 0183–0191 sám žádné nepřidává.

D04 zachovává původní režim RNG existujících kořenů i při Replay, Restore a Fork, včetně implicitní v1. Pro nové nativní Tour po ověření logical-week.v2. D05 vyžaduje nové kariéry přímo v Gen II. Výsledek L ani Q nenahrazuje důkaz nové nativní cesty. D07 vylučuje krácení historie kvůli výkonu. D08 odkládá kalibraci, neodstraňuje mechaniku. D09 připouští odložené nastavení, validace při operaci trvá i u 0217–0219.

**N · Převzaté měření C.** [Zpráva 23. 12.](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L64-L74) a [běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51194203175/job/158120678526), [agregát](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51282481501/job/158413292123), prostředí viz [§1](chapter_01.md#důkazy). Interní běh, seed 2030001, 1 040 hráčů, přípravná S0 a dvě sportovní sezony po 76 edicích, 10 516 zápasů. Časy S1 a S2 1 327,3465 a 1 986,0696 s. Replay přerušen, vzorkované maximum 8 199,96 MiB. Bez uložené kariéry k nezávislému rozboru věku a obměny. Nedokládá 0007, 0215, 25 sezon ani průchod standardním Adminem. Srovnávací základ #2388 má jiný pin než B. **R≠** je tento doklad přípravy a P5 F02. Chybí oddělené výsledky všech tří variant startovního rankingu na B i C.

**Samostatné PR k 23. 12. 2026.** Sloupec stav hodnotí implementaci pravidel §9 v daném PR. Všechny uvedené PR otevřené, s výjimkou P8 v režimu Draft. Uvedené vazby jsou mimo počty B/C.

| Klíč a PR | Revize | Stav | Rozsah a důkaz |
|---|---|---|---|
| P6 [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256) | `a0f19c7eec16f34934017f5c7bae97e42838821e` | NOT YET AUDITED | Text §9 beze změny. [Původní priority](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/docs/coordination/PHASE9.md#L27-L50), [§36.10.1](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/SQUASH_ENGINE_MASTER_VISION.md#L7346-L7348). D01, D05 a D09 mají vlastní zdroje. |
| P5 [#2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) | `53814bb3d563da2810004f0cb7cf44eaca27f28e` | NOT YET AUDITED | [G03, G06, G08 a F02](https://github.com/Jasmetk0/squash-tour-beta/blob/53814bb3d563da2810004f0cb7cf44eaca27f28e/docs/coordination/packages/PHASE9_GEN2_PACKAGE_ACCEPTANCE.md#L37-L55). Matice akceptace a HOLD. Starších 80 nepřebírá přednost před D06. |
| P9 [#2386](https://github.com/Jasmetk0/squash-tour-beta/pull/2386) | `624afd21b16f9e49d8d7bb0d870b6df7a357800e` | NOT YET AUDITED | [Nález 2](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L176-L194) a [nález 8](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L256-L276). Viz omezení níže. |
| P0 [#2380](https://github.com/Jasmetk0/squash-tour-beta/pull/2380) | `44eaba8f51da41dc61957492828913179bd2bcba` | NOT YET AUDITED | [#2081](https://github.com/Jasmetk0/squash-tour-beta/blob/44eaba8f51da41dc61957492828913179bd2bcba/docs/coordination/INTEGRATION_PR_TABLE_2026_12_22.md#L227) je podklad pro dohledání importu. |
| P3 [#2383](https://github.com/Jasmetk0/squash-tour-beta/pull/2383) | `cdff9eb79b5c517f6ecf9bdb442831cb73a2a246` | NOT YET AUDITED | [Postup integrace](https://github.com/Jasmetk0/squash-tour-beta/blob/cdff9eb79b5c517f6ecf9bdb442831cb73a2a246/docs/coordination/INTEGRATION_RUNBOOK_2026_12_22.md#L1-L14) pro jiný základ. |
| P8 [#2081](https://github.com/Jasmetk0/squash-tour-beta/pull/2081) | `7fa19b9fcff512856b337bd57471959353283590` | PARTIAL 0183–0187, 0190–0191 · NOT YET AUDITED 0188–0189 | [Staging a potvrzení](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/api/routers/admin_player_packages.py#L68-L124), [Scénář v prohlížeči](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/scripts/player_package_browser_acceptance.py#L249-L356). |

P8 · Přímo čtený [log 12. 12.](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48974565683/job/150632846362) z Linuxu, Chromium. Syntetický merge `126ae1b55046caaad43bbb0d5a26b2714c823430` s bází `e3bddaf57ad44ecbe6836d25d87809dd7f4e63f9`. Prošly cs-csv a en-xlsx, včetně chybné výšky, kolize a zastaralého požadavku 409. První proces 3227 skončil před startem 3604. Záznam PLAYER_PACKAGE_PROCESS_PROOF potvrzuje neměnnou historii osmi revizí. Mezi merge a hlavou PR shodné bloby scénáře, routeru a [služby](https://github.com/Jasmetk0/squash-tour-beta/blob/7fa19b9fcff512856b337bd57471959353283590/src/beta_engine/application/player_package_source_service.py#L1-L33). Bez důkazu shody celého stromu, migrace identity a původu do nativní kariéry nebo shodného provedení na B či C.

P9 · Měřený základ #2371 `84ddcd2d766e9634f12069e62759d7a99fd499e5`. Odhady 295 z 1 000 po 25 sezonách, 215 po 26 jsou projekce podle věku bez doplnění. Také vývoj zhruba +1,0 OVR za deset sezon u vzorku 120 s jedním zápasem týdně závisí na zvoleném scénáři. [Doporučení](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L574-L575) nepřejímám jako schválenou kalibraci. G a M hodnotím samostatně.

## Nálezy

Priority jsou hodnocení autora pro další kontrolu. P1 znamená riziko pro obsah uloženého světa nebo vůli uživatele, P2 omezení postupu či průkaznosti.

| ID | Priorita a rozsah | Projev, dopad a rozhodující další kontrola |
|---|---|---|
| FIND-09-001 | P1 · B/C · 0357, 0364–0366, 0471 · K2 | Samotný zámek pole nepřežil regeneraci zbytku. Stejné ID, 99 → 60. Uživatel může schválit změněný profil. V prohlížeči zopakovat bez Keep i s ním, ověřit viditelný konflikt, Undo a znovu otevřený návrh. |
| FIND-09-002 | P1 · B/C · 0217–0219, 0502–0503, 0507 · L | Prázdný registr ztrácí omezení země. Dva trvale uzamčení proti cíli jedna projdou i zápisem, cíl se tiše přepíše. Ověřit i region, hranici přesně dva a beze změny dat po odmítnutí. Výsledek se nevztahuje na pevné kvóty Q. |
| FIND-09-003 | P1 · B/C · 0289–0290, 0437–0442, 0460 · M | Výchozí generace a příchozí hráči nemají shodnou cestu od 15 let. Věk je správně ukotven do W v A, ale vývoj starších nevychází z jejich historického času. Porovnat mezivýsledky stejného hráče s totožnými historickými vstupy po změně W i po změně ratingu země. |
| FIND-09-004 | P1 · C · 0215 · G | Nová kariéra bez budoucího zdroje může pokračovat bez dalších ročníků. Při odchodech se zmenšuje okruh způsobilých hráčů. V čistém Managed Adminu projít poslední týden, první dva týdny další sezony, uložit, obnovit a srovnat příchozí s nezávislou evidencí očekávaných narozenin. Na B zůstává otázka otevřená. |
| FIND-09-005 | P1 · B/C · 0107, 0152 · H, T | Nově přidaný hráč není ve vstupní množině pro přechod ve stejném týdnu. M1565 je výslovná možnost, nikoli povinnost přejít. M1531 omezuje dostupné informace, neříká, že se musí týden čekat. Ověřit stejné narozeniny ve W1 a uprostřed sezony. Samostatně vyvolat již doložený zdravotní konec před vstupem, který aktuální validace podle věku nepřijme. Nezavádět nový zdravotní práh. |
| FIND-09-006 | P2 · B/C · 0497–0499 · U, Q | Automatický zbytek pevného součtu lze snadno zaměnit se změnou celkového počtu. Na příkladu 40 → 80 porovnat oba režimy, včetně identit všech ostatních hráčů a vlastního konfliktu při pevném cíli. |
| FIND-09-007 | P2 · B/C · 0171–0174, 0320, 0322 · V | Test viditelnosti se zastaví před kontrolou soukromí. Nelze potvrdit ani únik, ani jeho vyloučení. Zopakovat s platnou Saved hranicí, na druhé větvi a proti starému snapshotu. Kontrolovat i součty, hledání, přímý detail a export před i po okamžiku zveřejnění. |
| FIND-09-008 | P2 · B/C · 0344, 0346 · H | Různé konvence jmen pro úvodní a pozdější dávky komplikují rozpoznání hráče. Ověřit souvislé pořadí při přelomu sezony i po rozdělení větví. Rozlišit jméno od trvalé identity. |

## Kritické hodnocení

Následující úsudek včetně rizik neuděluje další stav implementace. Zahrnuje i dosud neprověřené vlastnosti v příslušném rozsahu.

| ID | ARCH | UX Admin | UX Viewer | Desítky sezon |
|---|---|---|---|---|
| 0001–0047, 0437–0461, 0536–0537, 0541–0542 | Otisky oddělují verzi vstupu od výsledku. Přímý odhad schopnosti znemožňuje vysvětlit vývoj konkrétní starší kohorty stejným postupem jako živý Run. | Uvádět odděleně počet před W1, nové narozeniny a profesionály. Součet v tabulce nevypovídá o připravenosti rankingu. | Předstartovní dopočet může být zaměněn za odehrané výsledky. U historie rozlišit existující sportovní důkaz od odhadu. | Oddělit cenu vytvoření světa od ceny týdne. Pro každý ročník potřebujeme počty příchozích, aktivních a odchozích i dostupnost pro los. S1 a S2 nestačí pro extrapolaci. |
| 0048–0182, 0215, 0303–0330, 0538–0540 | Výslovný lifecycle a v87 oddělují událost od přihlášky. Přechod vyhodnocený před přidáním hráče a prázdný zdroj vytvářejí mezery na hranicích. | Odlišit připravené, právě zpřístupněné a přijaté. Varovat před nepokrytým obdobím bez vyzrazení dalších osudů mimo oprávnění. | Záznam události nelze automaticky pokládat za veřejný před účinností. Chyba V brání kontrole skutečného výpisu. | Měřit prázdné zdroje, dvojí přidání a minulé snapshoty při každém prodloužení. Zkoumat načítání starých ročníků a paměť Replay při zachování D07. |
| 0183–0210, 0216–0302, 0331–0384, 0462–0496 | L, A, Q a J mají různé pojetí cíle, identity a transakce. K2 ukazuje, že ověření otisku nezaručuje zachování původního zámku. | Tři ochrany hráče vyžadují jasné rozdíly v trvání a rozsahu. Uložený návrh, přijetí a Save se mohou uživateli jevit jako stejná operace. | Ruční práce a zamítnuté varianty nesmějí ovlivnit seznam ani počty před Saved. P8 nedokládá toto chování v nativním Vieweru. | Ověřit opakovaná otevření starého návrhu po změně modelu nebo nachystání další sezony. Sledovat počet úplných kopií v historii návrhu a cenu porovnání. |
| 0211–0214, 0385–0436, 0497–0535 | Výběr ze seznamu, podmínky dávky a kvóty musejí být svázány i při změně kalendáře. J brání opakování, zbývá vazba na původní kvóty. | Odlišné rozsahy panelů podle hodin Runu zhoršují předvídatelnost. Nejvíce hrozí záměna viditelných, filtrovaných a závazně vybraných hráčů. | Případná projekce dávky má zobrazit až přijaté veřejné výsledky, bez interních diagnóz a skrytých atributů. | U velkých dávek odlišit čas filtrování na klientu, velikost požadavku, serverovou validaci a zápis. Stránkování samo nedokládá omezené náklady na paměť. |

## Návrhy k posouzení

Vlastní návrhy mimo rozhodnutí i počty. Nemění váhy, velikosti ročníků, pravděpodobnosti ani požadované délky běhů.

| ID | Návrh a přínos | Cena nebo riziko | Otázka k posouzení |
|---|---|---|---|
| PROPOSAL-09-001 | Pro K2 a L zobrazit před potvrzením rozdíl podle stabilního ID, chráněná pole, změnu počtu a blokující podmínku. Stejnou kontrolu opakovat při zápisu. Uživatel uvidí i chybu vzniklou změnou zdroje. | Porovnání velkého návrhu přidá práci a zobrazení všech změn může být nepřehledné. | Má první pohled ukázat jen střety s možností rozbalit kompletní rozdíl? |
| PROPOSAL-09-002 | Pro H a G oddělit evidenci pokrytých týdnů od samotných identit. Evidovat i vědomě nulovou kohortu. Chybějící zdroj pak bude odlišitelný od skutečné nuly. | Další verzovaný údaj a kontrola návaznosti při Restore a Fork. | Kde při přípravě sezony může Admin řešit nepokrytý interval bez ručního schvalování každého ročníku? |
| PROPOSAL-09-003 | Pro M porovnat minimální syntetický ročník dvěma cestami. Zaznamenat věk, použitý rok každého vstupu, verzi modelu a důvody odchylek při zjednodušeném vývoji. Zjistit nesoulad před kalibrací. | Vyžaduje rozlišení sdílených pravidel od přípustných zjednodušení. Přesná shoda všech atributů není předem schválenou podmínkou. | Jaké odchylky má budoucí kalibrační protokol vysvětlit zvlášť? |
| PROPOSAL-09-004 | Pro V a T porovnat pohledy na stejnou uloženou větev před narozeninami, po nich, po přechodu a po obnovení. Zahrnout vyhledávání a agregáty. To pomůže odlišit závadu přípravy dat od závady viditelnosti. | Více stavů a oprávnění v testovací sadě. | Lze v testu opakovaně použít jeden uložený svět bez sdílení proměnného stavu mezi rolemi? |
| PROPOSAL-09-005 | V budoucím schváleném měření D06 sledovat po sezonách počty a původ kohort, velikost uložené historie, pracovní paměť a náklady obnovy. Pomůže oddělit úbytek hráčů od nákladů ukládání. | Diagnostika může sama změnit čas a paměť. Nutné srovnání na stejném prostředí dle D08. | Které součty lze získat z existujících důkazů bez dalšího průchodu celou historií? |

**Další průchod.** Nejdříve ověřit G a V na společné uložené hranici, poté K2 přes Admin, varianty R a historické rozhodnutí AI. Ostatní neuzavřené testy vymezují řádky NOT YET AUDITED a omezení u důkazů. Podrobné měření na desítkách sezon ani změny produkce nebyly součástí tohoto průchodu.


## §9.1–2 residual · opening ranking, prestart health, Turn Pro a NR

**R09OPEN (0007–0036):** prior N references exact internal C 1040 population/two seasons, not proof ≥1000 **non-retired 15th birthday before** W1; P 0007, generic count configurable, not enforced FAX eligibility gate. §31 D06 25-year gate remains measured only partially. [Stock InitialWorld](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/initial_world.py#L168-L196) B/C initial ranking uses exact world-backed player IDs/tokens and single policy; rejects calendar initialization in this legacy function. [InitialOfficialRankingPublication](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_official_ranking_publication.py#L39-L95) exactly one W1 candidate, fingerprint and scope, stored publication. P 0021–24 zero baseline/separate ranking source, not approved explicit imported non-zero history variant, no false tournament results in zero baseline. C distinct [FAX opening history](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_opening_history.py#L347-L407) prestart dated publications, provenance explicitly zero baseline, no played result, rank tie-break prior position. [C native opening root](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_native_opening_root.py#L35-L88) carry YW31 ranks and zero points with Saved stable tokens, empty Race results and season_index0 W1; I C 0028/36 for explicit prehistory and empty initial Race, P C 0029–32 for a separate preparation with no extra played season and zero carry, not a fully configurable shared non-zero points freeze/unfreeze mechanism. B no equivalent reviewed native opening source in this path, N 0028–32, P 0036 general race target-season separation §26. Both N 0019/25–27/33–34 three comparable selectable variants, actual pre-season played tournaments with strength-based entry and derived points, switch/regenerate three modes before W1. C prestart proposal is separate reviewed entry/notice history not a played preseason tournament. P 0035 exact historical Saved Fork/Restore can support manual alternative (§7), not explicit variant comparison workflow. No alternative canon chosen. Recommendation: pair the same population/tokens across three small test variants once source implementations exist; distinguish rankings imported carry vs simulated match facts, preserve provenance and expiry. D06 final reference constraints remain separate.

**R09HEALTH (0041–47):** [B/C PlayerHealthRecord](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/health.py#L29-L95) explicit started_before_run with no onset date, Recovered typed, permanent consequence and recurrence source ID, provenance. [AdminHealthEditRequest](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/admin_health_edit.py#L68-L105) records/consequences/audit; [validation L284–292](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/admin_health_edit.py#L284-L292) pre_start_input requires opening W1 and marked pre-Run fact, preview/commit separate (§11 H previous read). P 0041–44 preinjury/healing/consequence supported narrow input, recurrence chain ≠ calibrated explicit higher recurrence risk, no evidence of complete native Managed editable history. I 0045–46 separate before_run provenance and non-match fact (not fictitious match), P 0047 separation in source but no comprehensive career/stat view of prehistory vs Run. No rerun.

**R09MEM (0052–70):** §15 canonical freeze/withdrawal and R15EDIT, §12 association source. [B/C advance_calendar_lifecycle](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/calendar_lifecycle.py#L190-L260) explicit v87 rejects pre-Tour submission and once entry stored carries it forward until retirement; legacy first uses application decision position and token, no new fee/license gate. I 0060–63 for unsuccessful cut not undoing professional status and absence of required fee/license/renewal in lifecycle path. P 0052–55: narrow definitive WC treated as field membership without accept workflow; no offer/reserve gives automatic v87 Tour status, junior WC participation path not implemented, independent sport rule unchanged. [Career source](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py#L53-L82) preserves old first valid application but no exact historic WC trigger in the old path (N 0066, no relabel as v87 trigger). P 0067–70 application slot/read provenance and immutable saved branch/replay versions exist, no cross-version historical WC preservation witness. No old W/O result reinterpretation.

**R09PRO (0075–0135):** [professional_ranking_players](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L1026-L1075) roster from earlier Tour entry even without application and only confirmed prior results, no extra points source. P 0075/77 zero and NR prior to next publication via roster scope, not full UI historical display. [Career _turn_pro](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py#L53-L82) gates decision by as_of, [turn_pro_candidates_for](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_model.py#L550-L648) reads prospect's own attributes/traits and previous public home opportunity, not precomputed future entry; P 0080/81 for no scheduled knowledge in model/public query but not all Viewer/AI routes. [default model](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_model.py#L101-L185) annual rates .05–.95, self-perception/ambition/professionalism/home multipliers and real W. [decision](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_model.py#L212-L273) keyed random draw compares finite probability, never forces entry/application. I 0084/89 no forced first entry or second full-time status. P 0082/83 and 0085–88/90: default AI rules and common lifecycle sufficient for prospective professional status, actual manual non-pro profile end-to-end/overrides and intensity from AI entries incomplete §17. P 0100 frozen older policy and old provenance, no full historical policy change Replay witness. [player_turn_pro_history/public fields](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L942-L999) explicit rare retired_without_turn_pro and explanation, P 0105/06 event payload/read but no all Audit/UI witness. [Perception](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/turn_pro_perception.py#L140-L216) estimate own 57 attributes/level, groups and confidence; v2 intentionally no relative opponent-strength estimate, not proof comparative perception more accurate (N 0122). Financial Level non-None rejected, home opportunity separate from actual funding/support (N 0127). P 0133–35 model provisional age hazard exists, no measured median 17.5–19/most by19/nearly all22. No new calibration or approved parameter.

**R09RANK (0144–0151):** B/C native calculate_tour_ranking reads confirmed prior-week results and computes snapshot only, I 0144, P 0145–46 correct source/eligibility statically, no full result+publication+UI witness. [B entry_field](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/entry_field.py#L634-L663) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_field.py#L636-L660) ranks present class ahead of NR, ordered decision slot then unique stored token, no technical order for this kernel (I 0147/48/50). [B manual admission](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_service.py#L1870-L1884) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_service.py#L1908-L1931) token hash uses Run/Branch/player **not Edition**. C [auto plan](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/automatic_entry_plan.py#L250-L270) persists player.tie_break_token in each validation and submission; P 0149 stable token stored for each Edition, same player tie order across editions with same decision slot. M1563 specifies stored reproducible token for turnament, not unambiguously independent randomization per Edition; no fabricated rule or corruption finding. Suggest explicitly decide whether independent tie-breaking per tournament is desired when calibrating, if yes domain-separate by Edition; until then preserve exact recorded tokens. I 0151 lifecycle decision accepts age≥15 and independent professional entry, no mutually exclusive junior age state.

**R09EXC (0153–0161):** §12 T12-1 native lifecycle retirement threshold-only rejects voluntary retirement below age, separate no-turn-pro exception. Positive no fake tour event on automatic never-pro retirement and same player/birth/source fields across transition, preserved health/career sources partial (§11 H, §21 projection finding), P 0153–58 and 0161; lack severe-health-driven early end remains actual missing path not evidence of false career creation. User-specific manual seeded different initial stage/override exists in stock prep, full canonical history/health input independent at any stage not proved. Prior G C lack automatic prepared future-player source is *specific native opening profile/root*, §5 T05-1/2 typed cohort planner actual generation not ordinary native scheduler production. Do not equate available planner with its materialization in that root. 

74 B/C formerly U assessed, verified unchanged; §9 next 0163 onwards, prioritize actual intake/generator and current Admin.


## §9.2–4 residual · viditelnost, import, podmínky, náhled

**R09VIS (0163–0182):** §9 T and [turn_pro_home_opportunities](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L1002-L1023) known upcoming announced home edition increases hazard, but does not calculate probability of acceptance (P 0163). Existing §9 V exact B/C attempted historical Viewer NextGen test stopped at 409 before checking no-future-pregeneration; no positive result. Static code below is separate evidence; [Admin historical visible prospect panel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AuthoritativeSimulationPanel.tsx#L2684-L2710) scoped to selected week/Branch, not all default roster paths. [ViewerNextGenPlayersPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/people/ViewerNextGenPlayersPage.tsx#L164-L234) distinct NextGen list, canonical page and lifecycle filter, name/ID/country/age/visible-since summary, no separate linked detailed profile (I 0172 separate junior section; P 0171/73). [Global search](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/explore/ViewerSearchPage.tsx#L38-L47) explicitly excludes young talents, N 0174; local current-page search not global. P 0175/76 pro status switches same ID by lifecycle; stock historical restrictions and native Managed public paths distinct, full nextgen→pro display not proven. I 0177 no ordinary junior circuit/history modeled; N 0178/79 junior WC not implemented, explicitly outside first PA, M1589 provisional only. Do not invent junior championship rule. [TalentPreviewPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/TalentPreviewPage.tsx#L60-L68) explicitly expected forecast and seeded mathematical preview does not create players; [legacy materialization service](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_prospect_materialization_service.py#L48-L66) expected/generated forecast comparison persists separate (§5 residual); not the native planner and no complete annual live cohort progress/read, P 0180–82. §5 T05-1/2 and T27 earlier unchanged. Both pins read same stock behavior.

**R09IMPORT (0183–0191):** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/world_manual_player_overrides.py#L44-L81) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/world_manual_player_overrides.py#L44-L81) CSV dry_run for legacy *manual override source registry*, country validation, new/updated/unchanged and row_number/field/message. [Import service](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/manual_player_overrides_service.py#L85-L269) duplicate override ID guard and no write on dry run; no reviewed canonical Player import staged into active Run with source identity/provenance collision UI. Existing narrow Lab import of saved player, package source conflict and V37 archive are separate, not product roster import. P 0183/84/86–91 because real legacy typed source/validation/identity and preliminary validation exists, not full canonical player import or proof against Saved overwrite across product; N 0185 XLSX staging no route. No new claim of data loss; T05-4 different country CSV import. P8 independent evidence not merged into B/C.

**R09Q (0195–0247):** [B/C existing legacy registry](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_player_pool_service.py#L102-L152) regenerates unlocked scope by season/country/region, not birth-year cohort; P 0199, P single by keeping complement in authenticated session, N dedicated birth cohort regenerate 0196. 0215 B P: H prepares source with explicit materialize and Save and transition admits already-prepared records; [C future cohort panel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/NativeProspectSourceEpochPanel.tsx#L39-L84) similarly requires explicit review/materialize/Save, no automatic annual catalog generation in C G root; C previous INCORRECT remains. Do not conflate automatic admission from existing receipts vs automatic birth cohort source materialization. D06 ordinary long career must replenish before calibration.

[RunWorldInitialPoolPreviewRequest](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_world_initial_pool_preview_service.py#L185-L247) flat country/region/age, target 128 default1–2000 and exact country quotas; field locks are on generated identities with authenticated preview. [UI L171–193 / L755–865](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L755-L865) exact country quotas, age min/max, source and seed, no independent general condition groups, inheritance, conflict override, birth cohort, named development type query, property search or stature/weight/handedness condition (N 0223–25/30/32/33/37–39). P 0216/221 limited source validation, inconsistent locked values known A/K2/L; not full warning of unusual feasible designs. P 0231/36 legacy potential and seven 1–99 fields post-preview locked, no pre-generation arbitrary constraints in all 57 canonical attributes. P 0240 canonical OVR derived (§11 K); no solver to reach desired canonical OVR by constraints in this initial generator. N 0242/43/45–47 separate selectable uniform/probability/exact proportions per property and explicit noninteger feasible alternatives; P 0244 exact country count (not general feature), don't confuse internal deterministic apportionment with explicit user approval for ratio rounding. Preserve prior lock regression T and legacy silent country conflict L. 

**R09UI (0254–0286):** [Keep regenerate](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L273-L348) changes seed and retains chosen subset, complement can represent selected regeneration (P 0254) but prior K2 lost locks on non-kept source, no new verification. [GeneratedPlayerReviewInspector summary](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GeneratedPlayerReviewInspector.tsx#L43-L59) whole batch actual country/age/stage/potential tiers, not developmental type; N 0266. [Summary + filters L252–329](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GeneratedPlayerReviewInspector.tsx#L252-L329) bars are div no click handler, stats always entire batch, table independently filters country/tier, no group tabs/click on summary (N 0269/70). P 0267/68 declared filtered restrictions and separate validation; not all condition actual vs requested/warning explanation. P 0271 external expected Talent Preview separate but not in same run/review. P 0280 per-field Lock and manual tags, summary not partitioned into constrained vs natural output. §9 D prior verified saved proposal reopen exact; named saved proposal preserves request+seed+explicit values/omissions/Automatic fields and source fingerprint, not reusable named cross-world conditional preset. P 0281/83/84/86, N 0282/85 group constraints and reevaluate preset Automatic in arbitrary new world/time. Recommend separate source-aware template vs frozen exact proposal.

**R09PREH (0291–0298):** initial gen metadata source seed/fingerprint/stage and direct ability estimation from age not actual historical development trace, earlier §9 M/N/LOCK and §11 D. P 0291 manual constraints retained where supported but prior lock repro, N 0292 no clear unusual-yet-possible whole profile warning separate from invalid inputs; P 0293 provenance of generated opening, no model of historical development per week. I 0294–97 actual initial pool source not fabricated match/title/ranking/played season, direct numeric ability is not sport history; distinct C opening zero-ranking publication and prestart notice history §9 R09OPEN. P 0298 no faked result on zero opening baseline, other variants not implemented. Don't promote absence of simulated past into confirmation of correct historical calibration. 

68 B/67 C U resolved; V unchanged. Continue §9.5 MA-09-0303 onward: opt-in future visibility source status and isolation, then table/bulk/append/prepared cohorts.


## §9.5–7 residual · future-layer, generation proposals, table and selected append

**R09FUT (0303–0330):** [PlayersPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/PlayersPage.tsx#L126-L168) actual Admin-only checkbox includePrepared, default/reset false, selected Saved HEAD and current-only boundary. It adds prepared rows to the same table, not a fully separate unborn/born/visible tab (P 0303–05). [B/C SavedPlayersInventory](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_players_inventory.py#L104-L149) reads only saved source records on opt-in, default generic stock may even exclude previously activated prospects if no lifecycle source in this read contract; [NativeFork roster L187–231](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/saved_players_inventory.py#L187-L231) derives actual active identities then opt-in adds unadmitted prepared IDs, null age/OVR/potential; does not create/admit. I 0306/0314–17/0319: read does not generate/activate or fabricate immediate OVR/fatigue/results/career guarantee, also §7 history exact. P 0309/0312–13 current scope/status, source identity tag in [SavedPlayerIdentityPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedPlayerIdentityPage.tsx#L109-L145), prepared metadata partially exposed by cohort Preview, but inventory status only raw and no birth/unborn/availability time. N 0307/08/10/11/18 separate unborn vs born-unrevealed, birth date/activation label and future-valued prepared fields in this actual opted-in inventory contract. Source itself preserves these dates; do not infer UI shows them. P 0320–25 scoped [visible prospect model](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/visible_prospect_read_model.py#L78-L155) requires exact lifecycle, selects only prospect identities then prevents future visible_since; [native intake](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_native_prospect_intake.py#L28-L45) only target ordinal source then current sporting/lifecycle controls. Viewer/AI future leak not established; **correction of R09VIS wording**: prior V B/C attempted test returned 409 missing Saved boundary before any visibility check (FIND-09-007); verdict I for existing separate UI not a successful runtime test. For next actual reproduction prepare valid Saved revision and signed source with visible and future IDs, test exact read subset, search/detail and historical branch separately; no rerun of already invalid fixture. P 0326–28/30 source drift and overwrite guard rather than automatic changed-world/condition flag on every prepared player and explicit dynamic regen plan; [cohort reconcile](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_prospect_cohort_reconcile.py#L97-L158) rejects reused foreign source, explicit overwrite only unsigned/unactivated, preserves all signed records incl unborn (I 0329 narrow). C new epoch review is append-only, not replacement of Saved history.

**R09NAM (0331–0354):** R09Q flat intersect country/region/age and verified exact country quotas; P 0331/35 narrow joint conditions/conflict, N 0332/33/34/340 arbitrary overlapping nonexclusive subsets, player-level membership proof and deduplicated constraint solver (not ordinary identity dedup in table). UI only advertises supported fields and source 1–99 (I 0343). [Country serial doc](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/PRE_ALPHA_COUNTRY_SERIAL_NAMES_V79.md) real scoped opt-in temporary name, explicitly no realistic databases in this implementation (I 0348); actual [initial_pool L875–894](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L875-L894) display country.name and sequence from stable ID, consumes original legacy RNG before assigning name. B/C source same. [Test source](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_world_country_serial_names.py#L30-L64) asserts deterministic replay and identical non-name data, old name fingerprint omitted; read only now. I 0351 explicit bounded season+country sequence, P 0350/52/53/54 docs/tests scoped initial display/naming, Keep preserves source incl name, no across future cohorts/cross-branch/new imported profiles/locale collision witness. Existing FIND-09-008 native later name format still distinct (H native country code/week/ordinal, not documented serial continuation). No new name rule or database search.

**R09DRAFT (0361–0383):** [field lock validator](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_world_initial_pool_preview_service.py#L55-L112) actual per-profile current≤potential+4 and potential ceiling, sets manual_override and locked false, new source fingerprint. P 0361–62 known hard-condition/field lock shortcomings L/K2, no claim proven solver, P 0368 Keep/field locks scope intermediate preview, ordinary development uses sporting records not preview lock (§11), no cross-path test all players. P 0373–74 prior D exact stored proposal (all reviewed profiles/request locks), no independent new correctness proof that materialized subsequent regenerations keep value (K2). P 0376/78 restore season/input+model source provenance, not full explicit historical model-version matrix. [Generation proposal historical read](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L751-L839) exact immutable source, owner and context drift flags HEAD/draft/package, existing InitialWorld, not a cross-Branch transfer (P 0381). [Revalidate L849–916](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L849-L916) explicit fresh preview, compare old/new/add/remove/changed/unchanged, never rewrites original proposal or auto-adopts; I 0382 supported path, no new test. P 0383 explicit distinction proposal vs missing reusable preset implementation R09UI. 

**R09TABLE/BULK (0390–0419):** [Inspector columns L67–104](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GeneratedPlayerReviewInspector.tsx#L67-L104) source abilities 1–99 not OVR/Potential OVR, stage not growth timing, no hand/height in supported preview (N 0390–92/94/95), I 0400 deliberately no fake fields. [L204–218 and L397–418](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GeneratedPlayerReviewInspector.tsx#L397-L418) pending vs server-verified lock icons and expandable details; I 0397/98. [Editor](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L1148-L1165) fixed side overlay CSS L2326–33, same Inspector instance, existing filter and page state not reset by selecting or closing (I 0401–03 on supported flow), P 0404 no explicit scroll anchor restoration. [Bulk preview L1031–1142](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L1031-L1142) before/after, field operation selection, exact review+Undo; P 0415–19 source-value and narrow consistency/untouched country/age quotas, not general derived canonical OVR, overlapping conditions or every edit consistency (K2 already reproduced). Conflict shown and repair via editing but no universal dependency solver. No new test.

**R09ADD (0427–0435):** [Selected Append UI](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSelectedAppendPanel.tsx#L85-L145) validates exact selected IDs/fingerprints, unchanged old player models, explicit consent; onSuccess L134–136 **clears source, candidate and selected list** rather than retaining unselected remainder of this preview. **FIND-09-009 · P1 · MA-09-0427 both pins INCORRECT (static)**; existing J exact accepted append not disputed. No silent loss of Saved player history; UI proposal-only unselected generated profiles no longer accessible from this in-session source, independent named proposal may exist. [Backend compose](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_world_initial_world_service.py#L194-L264) accepts full reviewed generation plus sorted selected IDs, foreign World/duplicates rejected, stores append provenance preserving incumbent bytes. Actual scope validates selected count/identity and exact source, not a separate amended subset quota/condition rule; P 0428–29. UI only creates new source seed/count, no arbitrary quota combination. Do not equate exact selected subset with proving revised constraints. I 0433 guard Week1 saved untouched no ranking activity, separate manual Save; does not declare overall readiness. P 0434 typed state/version/provenance, separate request not generic versioned expansion after start, I 0435 [F79-07 acceptance report](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/PRE_ALPHA_SELECTED_APPEND_BROWSER_ACCEPTANCE_V79.md) exact documented opening-only browser sequence; prior J test evidence scoped, not new execution. Recommendation (nonbinding): retain immutable source proposal and mark committed IDs unavailable; explicit revised subset scope and review counts/constraints incl shared memberships before confirmation; never overwrite existing player IDs. Keep this behind ordinary native generation reliability, but M1667 explicit PA requirement.

74 B/C U assessed, verified unchanged; §9 next final 44 B/C U §9.8–9.9.


## §9.8–9.9 residual · historické podmínky, místní změny, odchylky

**R09HIST (0443–0464):** [§5 G/I/N/T05-1/2](chapter_05.md) already checks actual B/C weights and difference of country-development rating input at materialization (11 identical canonical birth profiles under four ratings1→10; not lifelong model proof). [B/C weekly intake planner](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/weekly_intake.py#L97-L149) birth-year population+popularity/access, largest remainder; [initial_pool _current_ability](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L1047-L1077) country pipeline affects realised level, not potential; legacy four-weight environment, native birth profile not country-specific. P 0443/44 for some opportunity and discovery inputs, not six independently effective discovery/conversion/development channels through sport career; no new weight approval. [Native cohort source policy](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_calendar_cohort_service.py#L167-L219) freezes clock/profile/quality policy, source fingerprints and deterministic seeds; opening [InitialWorldState](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_world.py#L39-L95) versioned source kind, generation/source fingerprint, bootstrap seed, adoption and append lineage. P 0457 versioned model provenance not independent historical development of each cohort. P 0458 lifecycle retirement and career `retired_player_ids` history actual, not proven full canonical records (§21 T21-1). N 0459 expected current *surviving* population across historical cohorts absent: actual initial pool fixed target (metadata records target, generated/preserved counts) and cohort annual target=base×growth×variation, not estimate of active 15–45 at Run start. P 0462–64 explicit/manual request count label, mismatch conflicts, no separate recommended natural baseline and deficiency-calibration or general controlled rejection against FAX ≥1000. K2/L known counterexamples, no new unreported artificial-player incident. D08 calibration open; prioritize correct ordinary cohort lifecycle before increasing target.

**R09REGEN (0466–0496,0508/09):** existing §9 S/A/K/Q/J/L evidence and [RunInitialWorldSetupPanel L143–209](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L143-L209) actual repeated new preview resets approval/Keep before Adopt, requires clean saved source/no existing InitialWorld. P 0466/69 full unadopted regen and selectable complement via Keep (K2 known lock bug); N 0468 birth-generation subset and 0472 general inherited groups, not covered by season/country scoped legacy regeneration. P 0474 supported quota/age conflict and actual locked conflict bug L, no broad dependency planner. P 0475 after-start explicit reviewed health/other scoped edit and immutable Saved history (§7/8/11); not general player regenerate. N 0476–78 integrated future impact preview/diff/confirmation on entry/ranking/other causal dependencies after a player reroll, existing ordinary operation-specific gates not equivalent. P 0496 versioned package/seed evidence, automatic future use remains deferred M1688. P 0508/09 explicit review/accept and conflict messages with immutable old Saved, no general constraint-repair choice, no evidence of auto rewrite of sporting history; earlier L is unsupported scope/lock defect not historical sporting mutation. Recommendation: after start do not regenerate existing population as baseline; explicit typed effective-week amendment with dependency impact and optional branch, not silent seed change/rewriting result data.

**R09NAT (0510–0519):** [GeneratedPlayerReviewInspector](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/GeneratedPlayerReviewInspector.tsx#L43-L59) sums real preview counts; [TalentPreview](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/TalentPreviewPage.tsx#L60-L68) mathematical cohort expectation separate, legacy actual/intake confirmation in §5. N 0510 no paired unconditioned surviving opening population and actual proposal using same world/model; P 0511–14 earlier separate annual expected/generated and staged field indicators, not same baseline or complete classification unusual vs hard-invalid. No certainty claim in expected layer. N 0516/17 derive plausible prior cohort sizes/career/retirement path and explain atypical signs, absent actual historical solver R09OPEN/PREH and §11 D. P 0518/19 direct generator reports observed source count not fictional historical inference, separate config/source and no country-dependent innate potential observed in §5 T05-2, but no valid historical alternatives. No extra statistical target approved. Prefer compare initial and later cohort **same authoritative model** over ad hoc target-size smoothing; keep source/pop/year ambiguity explicit.

**R09STOP (0520–0529):** no search/cancel/best-so-far career generation controller found in B/C API/web; generation is synchronous preview service, separate simulation Task Center and single-match reconstruction not same solver. N 0520/21. [InitialPoolResult](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/initial_pool.py#L591-L614) actual generated/preserved count plus target and fingerprint; [proposal historical read](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_players.py#L771-L784) exact count vs target validation, UI [L191–202](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunInitialWorldSetupPanel.tsx#L191-L202) rejects inconsistent preview. P 0522 mismatch rejects but not display partial 73 of80 as failed candidate; I 0523 valid reviewed Run-owned exact preview gate, separate legacy L incorrect silent target override still recorded (do not claim all generation routes protected). P 0524–26 user can explicitly change target and regenerate then accept, not interrupted partial solver handoff. I 0527 read-only preview not authoritative; P 0528/29 preview no writes, no actual cancellation action to demonstrate. User-approved solver method and numeric thresholds remain open M1702. No new paid compute.

**R09TAIL (0538–0542):** P 0538 older first valid submission lifecycle preserves recorded entry even if later cut excludes, specific historical WC trigger absent (R09MEM). P 0539 normal AI not permanent Admin ownership, explicit manual intervention generic §17.6 incomplete. I 0540 no requirement to pre-generate all seasons: existing native epoch materialization per supported future cohort, C G inability to automatically create new source remains distinct gap. N 0541 no historical pre-start discarded population aggregates, no actual prior cohorts solver. I 0542 opening payload contains only active identities and no requirement to materialize already retired pre-Run biographies, [InitialWorld validator L70–83](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/initial_world.py#L70-L83); do not conflate pre-start excluded vs played careers later, D07 no deletion of actual history.

**§9 closure:** 542 stable IDs, E484, B/C 484/484 recorded effective assessed, V1/1 unchanged; 44 B/C last U resolved. Existing P1 generation locks (99→60) and actual silent target/constraint override, distinct opening vs intake models, missing automatic cohort materialization in C G, selected append clears unselected ephemeral remainder, and incomplete v87 birth/sport retirement/visibility evidence remain. No production changes, no new sports rule. For calibration and tests, first fix ordinary lifecycle and explicit validation/ownership, then compare actual small paired cohorts under same W52/W61 policy and long reference season, using existing witnesses. Next §10.
