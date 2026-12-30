# §3 · Run model

[Metodika](README.md) · [Index](chapter_index.md) · [Registr](source_registry.md) · [M 412-L627](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L412-L627) · 23. 12. 2026

**Inventarizováno N = 480, účinné E = 464.** Audit B 464/464, C 464/464. Ověřená shoda B 166/464, C 129/464. Celý text této kapitoly v90 včetně výjimek a otázek. Počet požadavků celého produktu zůstává neznámý.

| Stav | B | C |
|---|---:|---:|
| IMPLEMENTED & VERIFIED | 166 | 129 |
| IMPLEMENTED | 23 | 23 |
| PARTIAL | 174 | 217 |
| INCORRECT | 23 | 23 |
| NOT IMPLEMENTED | 78 | 72 |
| UNDECIDED | 16 | 16 |
| SUPERSEDED | 0 | 0 |
| NOT YET AUDITED | 0 | 0 |

B = buuk [fa4cd02dc5227768f75b3d12d3501a40ded30a68](https://github.com/Jasmetk0/squash-tour-beta/commit/fa4cd02dc5227768f75b3d12d3501a40ded30a68). C = kandidát [ae7f73098186bfb709db4db2ce9c1b5c27e51ef3](https://github.com/Jasmetk0/squash-tour-beta/commit/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3). M = řádky shodného Masteru. Každá položka platí pro produkt obecně, pokud v oddílu nebo řádku není užší vymezení. Příklady jsou kontrolní případy příslušného pravidla. Otevřené technické volby a provizorní směry jsou UNDECIDED. Přesun schválené funkce na později ji ponechává v E. Ø značí chybějící přímý důkaz nebo nepřiřazený PR. Nehodnocené PR jsou NOT YET AUDITED. Klíče V označují společné testy spuštěné zvlášť na B i C, G pouze C. Pokud je důkaz společný, každý pin stojí na vlastním běhu nebo vlastním čtení zdroje. Jednotlivá selhání nebo rozpory platí pro pojmenovanou cestu.

**Hranice.** §3 v90 je na B a C shodný. Překryvy uvádím s odkazy na [§1](chapter_01.md), [§2](chapter_02.md), [§7](chapter_07.md), [§8](chapter_08.md) a [§9](chapter_09.md). PA znamená první pre-alphu. Novější požadavky patří k řádkům, jejichž výklad mění. Viz R1–R4 a [registr D01, D04, D05, D09](source_registry.md).

**Co je prokázáno.** Hodnocení společné cesty vychází z běžného webu, Product Runu přes `/run-containers` a jeho SQLite. Používá i původní služby a Saved v2. Samostatné staré Simulation Runs přes `/runs` nejsou nová uživatelská cesta. Nativní sportovní komponenta sama nedokládá samostatnou kariéru Gen II. Pro Managed Gen II na C uvádím odděleně G, J a zdroj důkazu. Ověřená dílčí vlastnost běžného Runu nepřiděluje ověření celé migraci. PARTIAL označuje doloženou podmnožinu, včetně situací, kdy nový vstup nepokrývá celý kontrakt. NOT IMPLEMENTED se u chybějící správy vztahuje na dostupnou produktovou cestu. Neověřené podmínky chybějící operace nepovažuji za splněné.

## 3.1 · Co je Run

[M 414-L429](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L414-L429). Invariant kořene a jeho obsah v průběhu práce. Položky M418–429 nejsou povinnou náplní první revize.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0001 | 416 | Run zastřešuje vlastní historii světa | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V09 V34 §7/0001 G | Ø |
| MA-03-0002 | 416 | Alternativní časové linie náleží témuž Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V09 V34 §7/0001 G | Ø |
| MA-03-0003 | 416 | Run není omezen na jednu sezonu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V09 V17 V34 | Ø |
| MA-03-0004 | 416 | Run není omezen na jedinou větev | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V09 V17 V34 | Ø |
| MA-03-0005 | 416 | Sezona je časový úsek konkrétní branche | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V09 V17 V38 §7/0001 | Ø |
| MA-03-0006 | 416 | Branch je jedna časová linie Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V09 V17 V38 §7/0001 | Ø |
| MA-03-0007 | 418 | Vlastní strukturální kořen | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 G | Ø |
| MA-03-0008 | 420 | Vlastní interní ID | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 G | Ø |
| MA-03-0009 | 421 | Vlastní název | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V08 G05 | Ø |
| MA-03-0010 | 422 | Možnost uložit nepovinný popis | NOT IMPLEMENTED | NOT IMPLEMENTED | B0 L | Ø |
| MA-03-0011 | 423 | Nezávislý obsah | PARTIAL | PARTIAL | V09 V17 V34 §2/V18–19 | Ø |
| MA-03-0012 | 423 | Nezávislá konfigurace | PARTIAL | PARTIAL | V09 V17 V34 §2/V18–19 | Ø |
| MA-03-0013 | 423 | Obsah založený ručně | PARTIAL | PARTIAL | §1/T2 §2/V18–19,V36–37 V47 Q | Ø |
| MA-03-0014 | 423 | Konfigurace nastavená ručně | PARTIAL | PARTIAL | §1/T2 §2/V18–19,V36–37 V47 Q | Ø |
| MA-03-0015 | 423 | Obsah z balíčků | PARTIAL | PARTIAL | §1/T2 §2/V18–19,V36–37 V47 Q | Ø |
| MA-03-0016 | 423 | Konfigurace z balíčků | PARTIAL | PARTIAL | §1/T2 §2/V18–19,V36–37 V47 Q | Ø |
| MA-03-0017 | 423 | Kombinace zdrojů obsahu | PARTIAL | PARTIAL | §1/T2 §2/V18–19,V36–37 V47 Q | Ø |
| MA-03-0018 | 423 | Kombinace zdrojů konfigurace | PARTIAL | PARTIAL | §1/T2 §2/V18–19,V36–37 V47 Q | Ø |
| MA-03-0019 | 424 | Zachovat původ všech použitých balíčků | PARTIAL | PARTIAL | V47 §2/V19,V36–37 | R1 |
| MA-03-0020 | 424 | Uchovat nevyřešené reference | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V47 | Ø |
| MA-03-0021 | 425 | Vlastní časový rámec | IMPLEMENTED & VERIFIED | PARTIAL | V09–17 J G01–02 | Ø |
| MA-03-0022 | 425 | Vlastní kalendář | IMPLEMENTED & VERIFIED | PARTIAL | V09–17 J G01–02 | Ø |
| MA-03-0023 | 426 | Uchovat branche | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V09 V34 V36 §7/G1 | Ø |
| MA-03-0024 | 426 | Uchovat historii branchí | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V09 V34 V36 §7/G1 | Ø |
| MA-03-0025 | 427 | Pojmout hráče | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V32 V38 §2/G06 §1/T1 | Ø |
| MA-03-0026 | 427 | Pojmout turnaje | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V32 V38 §2/G06 §1/T1 | Ø |
| MA-03-0027 | 427 | Pojmout zápasy | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V32 V38 §2/G06 §1/T1 | Ø |
| MA-03-0028 | 427 | Pojmout rankingy | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V32 V38 §2/G06 §1/T1 | Ø |
| MA-03-0029 | 428 | Pojmout checkpointy | PARTIAL | PARTIAL | §2/V23–26 §7/0053–57 | Ø |
| MA-03-0030 | 428 | Pojmout metadata | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V07 V09 | Ø |
| MA-03-0031 | 429 | Uchovat nastavení | PARTIAL | PARTIAL | V09 V38 §2/G06 | R4 |
| MA-03-0032 | 429 | Uchovat simulační stav | PARTIAL | PARTIAL | V09 V38 §2/G06 | R4 |

## 3.2 · Vlastní kalendář a rozsah

[M 431-L445](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L431-L445). v82, PA. Prodloužení se týká horizontu Runu, změna sportovního rozvrhu v jedné branchi je jiná operace (M589). Viz [M 1236-L1244](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L1236-L1244). K posuzuje matematiku a skutečný rozsah operací zvlášť.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0033 | 433 | Každý Run má vlastní W | IMPLEMENTED & VERIFIED | PARTIAL | V09–13 J | Ø |
| MA-03-0034 | 433 | W kladné | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V11 K | Ø |
| MA-03-0035 | 433 | W celočíselné | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V11 K | Ø |
| MA-03-0036 | 433 | Rok má W týdnů | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V13–16 K | Ø |
| MA-03-0037 | 433 | Sezona má W týdnů | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V13–16 K | Ø |
| MA-03-0038 | 433 | Stejné W ve všech letech | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V13–16 K | Ø |
| MA-03-0039 | 433 | Stejné W ve všech sezonách | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V13–16 K | Ø |
| MA-03-0040 | 433 | Bez přestupného delšího roku | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V13–16 K | Ø |
| MA-03-0041 | 433 | Bez proměnné délky sezony | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V13–16 K | Ø |
| MA-03-0042 | 435 | Earth nabízí výchozí W52 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U K V13 | Ø |
| MA-03-0043 | 435 | Výchozí W52 i pro FIFA Earth | PARTIAL | PARTIAL | R03CAL | Ø |
| MA-03-0044 | 435 | Výchozí W52 i pro ATP Earth | PARTIAL | PARTIAL | K §2/V37 | R1 |
| MA-03-0045 | 435 | FAX nabízí W61 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V12–15 | Ø |
| MA-03-0046 | 435 | FAX začíná ročním týdnem 37 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V12–15 | Ø |
| MA-03-0047 | 435 | Earth 52 je simulační rok bez nutnosti civilní přesnosti | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V11 V13 K | Ø |
| MA-03-0048 | 435 | V něm bez 53. ISO týdne | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V11 V13 K | Ø |
| MA-03-0049 | 435 | Začátek Earth není univerzální | IMPLEMENTED & VERIFIED | PARTIAL | U V09 J | Ø |
| MA-03-0050 | 435 | Volí jej Run nebo předvolba | IMPLEMENTED & VERIFIED | PARTIAL | U V09 J | Ø |
| MA-03-0051 | 437 | Nastavit rok začátku | IMPLEMENTED & VERIFIED | PARTIAL | U V09–11 J | Ø |
| MA-03-0052 | 437 | Přiřadit Season Week 1 k ročnímu týdnu O | IMPLEMENTED & VERIFIED | PARTIAL | U V09–11 J | Ø |
| MA-03-0053 | 437 | Dodržet dolní mez O = 1 | IMPLEMENTED | IMPLEMENTED | K V09 V11 | Ø |
| MA-03-0054 | 437 | Dodržet horní mez O = W | IMPLEMENTED | IMPLEMENTED | K V09 V11 | Ø |
| MA-03-0055 | 437 | Zadat poslední sezonu | IMPLEMENTED & VERIFIED | PARTIAL | U V09–11 J | Ø |
| MA-03-0056 | 437 | Zadat kladný počet sezon | IMPLEMENTED & VERIFIED | PARTIAL | U V09–11 J | Ø |
| MA-03-0057 | 437 | Přepočítat počet na konec | IMPLEMENTED & VERIFIED | PARTIAL | U V09–11 J | Ø |
| MA-03-0058 | 437 | Přepočítat konec na počet | IMPLEMENTED & VERIFIED | PARTIAL | U V09–11 J | Ø |
| MA-03-0059 | 437 | Náhled ukáže rok začátku první sezony | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V10 | Ø |
| MA-03-0060 | 437 | Náhled ukáže týden začátku první sezony | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V10 | Ø |
| MA-03-0061 | 437 | Náhled ukáže rok konce první sezony | PARTIAL | PARTIAL | U K | Ø |
| MA-03-0062 | 437 | Náhled ukáže týden konce první sezony | INCORRECT | INCORRECT | U K | Ø |
| MA-03-0063 | 437 | Náhled ukáže rok začátku poslední sezony | PARTIAL | PARTIAL | U K | Ø |
| MA-03-0064 | 437 | Náhled ukáže týden začátku poslední sezony | INCORRECT | INCORRECT | U K | Ø |
| MA-03-0065 | 437 | Náhled ukáže rok konce poslední sezony | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V10 | Ø |
| MA-03-0066 | 437 | Náhled ukáže týden konce poslední sezony | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V10 | Ø |
| MA-03-0067 | 437 | O = 1 dovoluje jediné roční označení | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V09 V13 K | Ø |
| MA-03-0068 | 437 | O > 1 překročí kalendářní rok | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V09 V13 K | Ø |
| MA-03-0069 | 437 | Nepřepisovat historická technická ID kvůli označení | PARTIAL | PARTIAL | V07 V09 V14 V22 | Ø |
| MA-03-0070 | 439 | W52 O35 od 2000 na 50 sezon dává první označení 2000/2001 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U K | Ø |
| MA-03-0071 | 439 | První start je 2000 W35 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U K | Ø |
| MA-03-0072 | 439 | Poslední označení je 2049/2050 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U K | Ø |
| MA-03-0073 | 439 | První konec je 2001 W34 | IMPLEMENTED | IMPLEMENTED | K V13 U | Ø |
| MA-03-0074 | 439 | Pro O1 první označení 2000 | IMPLEMENTED | IMPLEMENTED | K V13 U | Ø |
| MA-03-0075 | 439 | Pro O1 rozsah 2000 W1–52 | IMPLEMENTED | IMPLEMENTED | K V13 U | Ø |
| MA-03-0076 | 439 | FAX může předvyplnit 2000/01–2049/50 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V12 V13 V22 U | Ø |
| MA-03-0077 | 439 | Může předvyplnit 50 sezon | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V12 V13 V22 U | Ø |
| MA-03-0078 | 439 | Padesát sezon není univerzální limit | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V12 V13 V22 U | Ø |
| MA-03-0079 | 441 | Před prvním týdnem upravit kalendář již založeného Runu | NOT IMPLEMENTED | NOT IMPLEMENTED | K L | Ø |
| MA-03-0080 | 441 | Při úpravě prověřit závislosti | NOT IMPLEMENTED | NOT IMPLEMENTED | R03CAL | Ø |
| MA-03-0081 | 441 | Zobrazit konflikty | NOT IMPLEMENTED | NOT IMPLEMENTED | R03CAL | Ø |
| MA-03-0082 | 441 | Zobrazit nutné návazné změny | NOT IMPLEMENTED | NOT IMPLEMENTED | R03CAL | Ø |
| MA-03-0083 | 441 | Nevynucovat další globální bránu Setup či Start | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V08 §1/T2,G3 U | Ø |
| MA-03-0084 | 441 | Po startu uzamknout W | PARTIAL | PARTIAL | K V16–22 V38 | Ø |
| MA-03-0085 | 441 | Po startu uzamknout O | PARTIAL | PARTIAL | K V16–22 V38 | Ø |
| MA-03-0086 | 441 | Po startu uzamknout základní rok | PARTIAL | PARTIAL | K V16–22 V38 | Ø |
| MA-03-0087 | 441 | Zpětný převod rozehraného kalendáře mimo PA | IMPLEMENTED | IMPLEMENTED | K L | Ø |
| MA-03-0088 | 443 | Po spuštění konec jen prodloužit | IMPLEMENTED & VERIFIED | PARTIAL | V17 V21 V24 V38 K J | Ø |
| MA-03-0089 | 443 | Explicitně prodloužit i po původním konci | IMPLEMENTED & VERIFIED | PARTIAL | V17 V21 V24 V38 K J | Ø |
| MA-03-0090 | 443 | Kratší test přes cíl simulace bez krácení Runu | PARTIAL | PARTIAL | V38 K | Ø |
| MA-03-0091 | 443 | Prodloužit všem branchím | PARTIAL | PARTIAL | V17–22 V38 K | Ø |
| MA-03-0092 | 443 | Zachovat pozici každé branche | PARTIAL | PARTIAL | V17–22 V38 K | Ø |
| MA-03-0093 | 443 | Zachovat historii každé branche | PARTIAL | PARTIAL | V17–22 V38 K | Ø |
| MA-03-0094 | 443 | Samotné prodloužení nic nesimuluje | PARTIAL | PARTIAL | K V17 V21 V38 | Ø |
| MA-03-0095 | 443 | Negeneruje hráče | PARTIAL | PARTIAL | K V17 V21 V38 | Ø |
| MA-03-0096 | 443 | Negeneruje výsledky | PARTIAL | PARTIAL | K V17 V21 V38 | Ø |
| MA-03-0097 | 443 | Nepřepsat zmrazené cíle | PARTIAL | PARTIAL | V23 V38 K | Ø |
| MA-03-0098 | 443 | Neobnovit skončenou úlohu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V38 K | Ø |
| MA-03-0099 | 445 | Povolit prázdný týden | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V38 §1/G1 | Ø |
| MA-03-0100 | 445 | Povolit vícetýdenní turnaj | PARTIAL | PARTIAL | R03CAL §13 | Ø |
| MA-03-0101 | 445 | Turnaj nesmí překročit sezonní hranici | PARTIAL | PARTIAL | R03CAL §13 | Ø |

## 3.3 · Vytvoření a zahájení

[M 447-L465](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L447-L465). Invariant, PA a odložené detaily. Pozdější [M 6377](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6377) ponechává přípravu světa dobrovolnou. Samostatný zápas dle [M 6415](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6415). Ověřený bootstrap níže se týká prázdného Runu, nikoli varianty s předem připravenou soupiskou.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0102 | 449 | Vytvořit zcela prázdný Run | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 U §1/G3 | Ø |
| MA-03-0103 | 449 | Bez World Package | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 U §1/G3 | Ø |
| MA-03-0104 | 449 | Bez Category Package | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 U §1/G3 | Ø |
| MA-03-0105 | 449 | Bez Series Package | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 U §1/G3 | Ø |
| MA-03-0106 | 449 | Bez Calendar Package | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 U §1/G3 | Ø |
| MA-03-0107 | 449 | Bez Setup Package | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 U §1/G3 | Ø |
| MA-03-0108 | 449 | Neúplnost sama je platný stav Working | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V08 U §1/G3 | Ø |
| MA-03-0109 | 451 | Jediný povinný ruční vstup je název | PARTIAL | PARTIAL | U V01–03 V08 G05–06 | Ø |
| MA-03-0110 | 451 | Zobrazovaný název musí být jedinečný | PARTIAL | PARTIAL | U V01–03 V08 G05–06 | Ø |
| MA-03-0111 | 451 | Při založení volitelně upravit kalendář | IMPLEMENTED & VERIFIED | PARTIAL | U V09 J | Ø |
| MA-03-0112 | 451 | Volitelně upravit rozsah | IMPLEMENTED & VERIFIED | PARTIAL | U V09 J | Ø |
| MA-03-0113 | 451 | Bez úpravy platné výchozí hodnoty | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 U V01 V08 V12 J | Ø |
| MA-03-0114 | 451 | Přidělit run_id automaticky | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 U V01 V08 V12 J | Ø |
| MA-03-0115 | 451 | Založit prázdný rámec z výchozích hodnot | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 U V01 V08 V12 J | Ø |
| MA-03-0116 | 451 | Založit prázdný rámec ze zadané konfigurace | IMPLEMENTED & VERIFIED | PARTIAL | U V09 J | Ø |
| MA-03-0117 | 451 | Doplnit později popis | NOT IMPLEMENTED | NOT IMPLEMENTED | B0 L | Ø |
| MA-03-0118 | 451 | Doplnit později balíčky | PARTIAL | PARTIAL | V39 V47 §1/T2,G3 §2/V36–37 | Ø |
| MA-03-0119 | 451 | Doplnit hráče | PARTIAL | PARTIAL | V39 V47 §1/T2,G3 §2/V36–37 | Ø |
| MA-03-0120 | 451 | Doplnit kalendář | PARTIAL | PARTIAL | V39 V47 §1/T2,G3 §2/V36–37 | Ø |
| MA-03-0121 | 451 | Doplnit pravidla | PARTIAL | PARTIAL | V39 V47 §1/T2,G3 §2/V36–37 | Ø |
| MA-03-0122 | 451 | Ostatní obsah lze doplnit později | PARTIAL | PARTIAL | §2/V10,V18–22 V47 | Ø |
| MA-03-0123 | 451 | Test Run platně vznikne i bez sportovních vstupů | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V01 V08 | Ø |
| MA-03-0124 | 453 | Založení je první Save | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V07–08 J | Ø |
| MA-03-0125 | 453 | Jeden atomický bootstrap | IMPLEMENTED & VERIFIED | PARTIAL | B0 V01 V04–09 §7/0039 J G07 | Ø |
| MA-03-0126 | 453 | Vytvořit identitu | IMPLEMENTED & VERIFIED | PARTIAL | B0 V01 V04–09 §7/0039 J G07 | Ø |
| MA-03-0127 | 453 | Vytvořit počáteční Viewer Branch | IMPLEMENTED & VERIFIED | PARTIAL | B0 V01 V04–09 §7/0039 J G07 | Ø |
| MA-03-0128 | 453 | Vytvořit neměnnou první revizi | IMPLEMENTED & VERIFIED | PARTIAL | B0 V01 V04–09 §7/0039 J G07 | Ø |
| MA-03-0129 | 453 | První revize bez rodiče | IMPLEMENTED & VERIFIED | PARTIAL | B0 V01 V04–09 §7/0039 J G07 | Ø |
| MA-03-0130 | 453 | Vytvořit čistý draft | IMPLEMENTED & VERIFIED | PARTIAL | B0 V01 V04–09 §7/0039 J G07 | Ø |
| MA-03-0131 | 453 | Jeho základ je právě první revize | IMPLEMENTED & VERIFIED | PARTIAL | B0 V01 V04–09 §7/0039 J G07 | Ø |
| MA-03-0132 | 453 | Při selhání nezůstane částečný Run | IMPLEMENTED & VERIFIED | PARTIAL | B0 V02 V04–05 G01 G07 J | Ø |
| MA-03-0133 | 453 | Nezůstane částečná branch | IMPLEMENTED & VERIFIED | PARTIAL | B0 V02 V04–05 G01 G07 J | Ø |
| MA-03-0134 | 453 | Nezůstane částečná revize | IMPLEMENTED & VERIFIED | PARTIAL | B0 V02 V04–05 G01 G07 J | Ø |
| MA-03-0135 | 453 | Nezůstane částečný draft | IMPLEMENTED & VERIFIED | PARTIAL | B0 V02 V04–05 G01 G07 J | Ø |
| MA-03-0136 | 455 | První revize zachytí prázdnou historii | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V07–08 B0 J §1/G3 | Ø |
| MA-03-0137 | 455 | Nevytvoří samostatnou simulaci | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V07–08 B0 J §1/G3 | Ø |
| MA-03-0138 | 455 | Nevytvoří automatický checkpoint | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V07–08 B0 J §1/G3 | Ø |
| MA-03-0139 | 455 | Nevymyslí Packages | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V07–08 B0 J §1/G3 | Ø |
| MA-03-0140 | 455 | Nevymyslí hráče | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V07–08 B0 J §1/G3 | Ø |
| MA-03-0141 | 455 | Nevymyslí obsah kalendáře | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V07–08 B0 J §1/G3 | Ø |
| MA-03-0142 | 455 | Nevymyslí obsah sezony | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V07–08 B0 J §1/G3 | Ø |
| MA-03-0143 | 455 | Počáteční název Timeline 1 · řada a vlastní názvy MA-07-0031–0034 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V08 U J | Ø |
| MA-03-0144 | 457 | Budovat ručně | PARTIAL | PARTIAL | V47 §1/T2,G3 §2/V18–19,V36–37 | Ø |
| MA-03-0145 | 457 | Jednotlivé balíčky přidat později | PARTIAL | PARTIAL | V47 §1/T2,G3 §2/V18–19,V36–37 | Ø |
| MA-03-0146 | 457 | Volitelně použít Setup Package | PARTIAL | PARTIAL | V47 §1/T2,G3 §2/V18–19,V36–37 | Ø |
| MA-03-0147 | 457 | Bez Setup Package Run založit | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V08 V09 §1/G3 | Ø |
| MA-03-0148 | 457 | Bez Setup Package Run otevřít | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V08 V09 §1/G3 | Ø |
| MA-03-0149 | 459 | Bez globálního blokujícího Start Run | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | §1/T2,G3 V09 V47 | Ø |
| MA-03-0150 | 459 | Postupně budovat Run | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | §1/T2,G3 V09 V47 | Ø |
| MA-03-0151 | 459 | Simulovat od prvních hráčů a zápasů | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | §1/T2,G3 | Ø |
| MA-03-0152 | 459 | Simulovat od prvních turnajů | PARTIAL | PARTIAL | V38–39 §2/G07 | Ø |
| MA-03-0153 | 459 | Nevyžadovat hotový svět | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | §1/T2,G3 | Ø |
| MA-03-0154 | 459 | Nevyžadovat celou první sezonu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | §1/T2,G3 | Ø |
| MA-03-0155 | 459 | Nevyžadovat všechny budoucí systémy | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | §1/T2,G3 | Ø |
| MA-03-0156 | 461 | Spustitelnost hodnotit lokálně podle operace | PARTIAL | PARTIAL | §1/T2,G3 §2/V27–32 V38 | Ø |
| MA-03-0157 | 461 | Samostatný zápas funguje bez zbytku kalendáře | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | §1/T2,G3 | Ø |
| MA-03-0158 | 461 | Ověřit vstupy pro celé kolo | PARTIAL | PARTIAL | §2/V20–22,V27–32 V38–39 §1/F | Ø |
| MA-03-0159 | 461 | Pro celý turnaj | PARTIAL | PARTIAL | §2/V20–22,V27–32 V38–39 §1/F | Ø |
| MA-03-0160 | 461 | Pro týden | PARTIAL | PARTIAL | §2/V20–22,V27–32 V38–39 §1/F | Ø |
| MA-03-0161 | 461 | Pro sezonu | PARTIAL | PARTIAL | §2/V20–22,V27–32 V38–39 §1/F | Ø |
| MA-03-0162 | 461 | Pro Full Simulation | PARTIAL | PARTIAL | §2/V20–22,V27–32 V38–39 §1/F | Ø |
| MA-03-0163 | 463 | Chybějící data mimo rozsah neblokují nezávislou operaci | PARTIAL | PARTIAL | §1/T2,G3 V47 | R1 |
| MA-03-0164 | 463 | Nevalidní data mimo rozsah neblokují nezávislou operaci | PARTIAL | PARTIAL | R03SCOPE §17 V47 | Ø |
| MA-03-0165 | 463 | Admin předem přesně pojmenuje chybějící povinné vstupy dané operace | PARTIAL | PARTIAL | §2/V09,V28–30 U | R1 |
| MA-03-0166 | 465 | Úplná matice předpokladů | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0167 | 465 | Detaily UX postupného zakládání nad M6377 | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0168 | 465 | Volitelný onboarding či checklist | UNDECIDED | UNDECIDED | M | Ø |

## 3.4 · Počet a názvy

[M 467-L475](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L467-L475). Rozhodnuto. Jedinečnost se týká jmen Runů, nikoli názvů jejich větví. Ořezání mezer nemění velikost písmen.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0169 | 469 | Nezavádět produktový limit počtu Runů | IMPLEMENTED | IMPLEMENTED | B0 U J | Ø |
| MA-03-0170 | 471 | Jedinečný název mezi aktivními Runy | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V08–09 B0 G06 | Ø |
| MA-03-0171 | 471 | Jedinečnost zahrnuje archivované Runy | IMPLEMENTED & VERIFIED | PARTIAL | V03 B0 G06 L | Ø |
| MA-03-0172 | 471 | Archiv rezervuje jméno i během odložení | IMPLEMENTED & VERIFIED | PARTIAL | V03 B0 G06 L | Ø |
| MA-03-0173 | 471 | Obnova bez nového konfliktu jména | PARTIAL | PARTIAL | R03L V03 | Ø |
| MA-03-0174 | 471 | Stabilní run_id určuje technickou identitu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V09 V34 G05 | Ø |
| MA-03-0175 | 473 | Popis nevyžadovat · možnost zápisu M422 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V08 G05 | Ø |
| MA-03-0176 | 475 | Kopie při kolizi navrhne nové jedinečné pracovní jméno | NOT IMPLEMENTED | NOT IMPLEMENTED | L V45 | Ø |
| MA-03-0177 | 475 | Import při kolizi navrhne nové jedinečné pracovní jméno | NOT IMPLEMENTED | NOT IMPLEMENTED | L V45 | Ø |
| MA-03-0178 | 475 | Návrh u kopie lze před dokončením upravit | NOT IMPLEMENTED | NOT IMPLEMENTED | L V45 | Ø |
| MA-03-0179 | 475 | Návrh u importu lze před dokončením upravit | NOT IMPLEMENTED | NOT IMPLEMENTED | L V45 | Ø |
| MA-03-0180 | 475 | Neuložit kolidující název kopie | PARTIAL | PARTIAL | R03L V45 | Ø |
| MA-03-0181 | 475 | Neuložit kolidující název importu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V45 L | Ø |

## 3.5 · Lokální a vestavěné Runy

[M 477-L503](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L477-L503). M479 rozhodnutí, M481–489 cíl. Vestavěný Match Test Lab od M493 je princip a cíl. M497 upřesňuje PA v69. Zabudovaný scénář, zdrojový balíček a kompletní vestavěný Run jsou různé objekty.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0182 | 479 | Běžný Run se ukládá lokálně u uživatele | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | B0 V01 V09 G05 J | Ø |
| MA-03-0183 | 481,483 | Podporovat Run jako vestavěný zdroj projektu či GitHubu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03BUILT | Ø |
| MA-03-0184 | 485 | Viditelný ve Vieweru | NOT IMPLEMENTED | NOT IMPLEMENTED | R03BUILT | Ø |
| MA-03-0185 | 486 | Viditelný v Adminu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03BUILT | Ø |
| MA-03-0186 | 487 | Zakázat přímou editaci originálu v enginu | PARTIAL | PARTIAL | R03BUILT | Ø |
| MA-03-0187 | 488 | Úpravy verzovat zdrojovým kódem či daty v GitHubu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03BUILT | Ø |
| MA-03-0188 | 489 | Vysvětlit dostupný postup v Adminu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03BUILT | Ø |
| MA-03-0189 | 489 | Např. vést ke kopii či exportu a úpravě mimo originál | NOT IMPLEMENTED | NOT IMPLEMENTED | R03BUILT | Ø |
| MA-03-0190 | 491 | Detailní UX práce s vestavěným Runem | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0191 | 495 | Vestavěný GitHub Run pro rychlý jednotlivý zápas | PARTIAL | PARTIAL | R03LAB | Ø |
| MA-03-0192 | 495 | Na něm rychle zkoušet Match Engine | PARTIAL | PARTIAL | R03LAB | Ø |
| MA-03-0193 | 495 | Jeho zdrojová baseline jen pro čtení | PARTIAL | PARTIAL | R03LAB | Ø |
| MA-03-0194 | 497 | PA · nevyžadovat vestavěný Run jako jediný zdroj | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T U V25–31 | Ø |
| MA-03-0195 | 497 | Globální Match Lab bez zvoleného Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T U V25–31 | Ø |
| MA-03-0196 | 497 | Globální Tournament Lab bez zvoleného Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T U V25–31 | Ø |
| MA-03-0197 | 497 | Globální Player Lab bez zvoleného Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T U V25–31 | Ø |
| MA-03-0198 | 497 | Izolovaná session nevyžaduje kopii vestavěného Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | T U V25–31 | Ø |
| MA-03-0199 | 499 | New Test Session vytvoří oddělenou kopii | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V26–27 T | Ø |
| MA-03-0200 | 499 | Kopie je editovatelná | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V26–27 T | Ø |
| MA-03-0201 | 499 | Umožnit návrat session k baseline | PARTIAL | PARTIAL | R03LAB | Ø |
| MA-03-0202 | 499 | Editace nezmění vestavěný zdroj | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V26 T | Ø |
| MA-03-0203 | 499 | Výsledky nezmění vestavěný zdroj | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V26 T | Ø |
| MA-03-0204 | 501 | Převzít hráče z jiného Runu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V28 V32–33 T | Ø |
| MA-03-0205 | 501 | Vázat verzi na zvolený Run | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V28 V32–33 T | Ø |
| MA-03-0206 | 501 | Vázat verzi na branch | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V28 V32–33 T | Ø |
| MA-03-0207 | 501 | Vázat historickou verzi na zvolený týden | PARTIAL | PARTIAL | V32 T | Ø |
| MA-03-0208 | 501 | Samostatný snapshot | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V32–33 T | Ø |
| MA-03-0209 | 501 | Uchovat dohledatelný původ | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V32–33 T | Ø |
| MA-03-0210 | 501 | Bez živé vazby | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V32–33 T | Ø |
| MA-03-0211 | 501 | Úpravy nemění zdrojového hráče | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0212 | 501 | Úpravy nemění jeho ranking | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0213 | 501 | Úpravy nemění jeho H2H | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0214 | 501 | Úpravy nemění jeho statistiky | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0215 | 501 | Úpravy nemění původní Run | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0216 | 501 | Testovací zápasy nemění zdrojového hráče | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0217 | 501 | Testovací zápasy nemění jeho ranking | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0218 | 501 | Testovací zápasy nemění jeho H2H | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0219 | 501 | Testovací zápasy nemění jeho statistiky | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0220 | 501 | Testovací zápasy nemění původní Run | PARTIAL | PARTIAL | T V26 V32 | Ø |
| MA-03-0221 | 501 | Více historických verzí téhož zdrojového hráče v Labu | PARTIAL | PARTIAL | T V32 | Ø |
| MA-03-0222 | 503 | Přesné obrazovky | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0223 | 503 | Volby importu | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0224 | 503 | Úplný rozsah kopírovaného stavu | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0225 | 503 | Detailní lifecycle sessions | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0226 | 503 | Povinná funkční základna globálního Labu dle §31.25 | PARTIAL | PARTIAL | U T V25–33 | Ø |
| MA-03-0227 | 503 | Povinné scénáře dle §31.25 | PARTIAL | PARTIAL | U T V25–33 | Ø |
| MA-03-0228 | 503 | Programové ovládání dle §31.25 | PARTIAL | PARTIAL | U T V25–33 | Ø |

## 3.6 · Kopírování Runu

[M 505-L523](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L505-L523). Rozhodnuto, viz také [M 5405-L5406](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5405-L5406). Kopie musí získat nové run_id. L odděluje export, obnovu a Fork. U detailů bez dosažitelného dialogu ponechávám otevřený důkaz.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0229 | 507 | Vytvořit jednorázový nezávislý snapshot zvoleného stavu jako Run | NOT IMPLEMENTED | NOT IMPLEMENTED | L V34–37 | Ø |
| MA-03-0230 | 507 | Při kopii přidělit nové run_id | NOT IMPLEMENTED | NOT IMPLEMENTED | L V34–37 | Ø |
| MA-03-0231 | 507 | Nepřenášet pozdější změny do kopie | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0232 | 507 | Nepřenášet je z kopie do originálu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0233 | 509 | Při neuložené práci nikdy tiše nevybrat zdroj | PARTIAL | PARTIAL | R03COPY V35 V37 | Ø |
| MA-03-0234 | 509 | Nabídnout dialog pro volbu zdroje při neuložené práci | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-03-0235 | 511 | Kopírovat poslední Save | PARTIAL | PARTIAL | R03COPY V34 | Ø |
| MA-03-0236 | 512 | Uložit a poté zkopírovat | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0237 | 513 | Založit kopii přímo z draftu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0238 | 513 | Přitom neuložit draft do originálu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0239 | 514 | Zrušit kopírování | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0240 | 516 | Nabídnout dva režimy skutečné kopie | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-03-0241 | 518 | Úplná kopie je výchozí jednoduchá volba | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0242 | 518 | Zahrne všechna data | PARTIAL | PARTIAL | R03COPY V34 | Ø |
| MA-03-0243 | 518 | Zahrne nastavení | PARTIAL | PARTIAL | R03COPY V34 | Ø |
| MA-03-0244 | 518 | Zahrne všechny branche | PARTIAL | PARTIAL | R03COPY V34 | Ø |
| MA-03-0245 | 518 | Zahrne historii | PARTIAL | PARTIAL | R03COPY V34 | Ø |
| MA-03-0246 | 518 | Zahrne checkpointy | PARTIAL | PARTIAL | R03COPY V34 | Ø |
| MA-03-0247 | 519 | Pokročile vybrat podporované branche | PARTIAL | PARTIAL | R03COPY V36 | Ø |
| MA-03-0248 | 519 | Vybrat hloubku historie | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0249 | 519 | Vybrat checkpointy | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0250 | 519 | Vybrat nastavení | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0251 | 519 | Vybrat další oddělitelné oblasti | NOT IMPLEMENTED | NOT IMPLEMENTED | R03COPY | Ø |
| MA-03-0252 | 521 | Doplnit všechny nutné závislosti | PARTIAL | PARTIAL | R03COPY V36 V37 V46 | Ø |
| MA-03-0253 | 521 | Zakázat nevalidní kombinaci | PARTIAL | PARTIAL | R03COPY V36 V37 V46 | Ø |
| MA-03-0254 | 521 | Před potvrzením vypsat přesný obsah | PARTIAL | PARTIAL | R03COPY V36 V37 V46 | Ø |
| MA-03-0255 | 521 | Vypsat vynechané části | PARTIAL | PARTIAL | R03COPY V36 V37 V46 | Ø |
| MA-03-0256 | 521 | Ukázat odhad velikosti | PARTIAL | PARTIAL | R03COPY V36 V37 V46 | Ø |
| MA-03-0257 | 523 | Konečný seznam volitelných skupin | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0258 | 523 | Nejjemnější granularita | UNDECIDED | UNDECIDED | M | Ø |

## 3.7 · Archivace a odstranění

[M 525-L533](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L525-L533). Rozhodnuto kromě výslovně prozatímních M529 a M533. Odložení kariéry je změna lifecycle.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0259 | 527 | Aktivní Run nejdříve odložit do archivu | NOT IMPLEMENTED | NOT IMPLEMENTED | L V03 | Ø |
| MA-03-0260 | 527 | Kdykoliv jej obnovit mezi aktivní | NOT IMPLEMENTED | NOT IMPLEMENTED | L V03 | Ø |
| MA-03-0261 | 529 | Skrýt archivovaný Run ve Vieweru až do obnovy | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0262 | 531 | Umožnit trvale odstranit archivovaný lokální Run | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-03-0263 | 531 | Odstranění v enginu pouze z archivu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03ARCH | Ø |
| MA-03-0264 | 531 | Pouze pro lokální Run | NOT IMPLEMENTED | NOT IMPLEMENTED | R03ARCH | Ø |
| MA-03-0265 | 531 | Pouze po výslovném potvrzení | NOT IMPLEMENTED | NOT IMPLEMENTED | R03ARCH | Ø |
| MA-03-0266 | 531 | Připustit ruční odstranění lokálního souboru mimo engine | NOT IMPLEMENTED | PARTIAL | R03ARCH | Ø |
| MA-03-0267 | 533 | Zatím neskrývat vestavěné Runy | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0268 | 533 | Neodkládat vestavěné Runy do archivu | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0269 | 533 | Neskrývat vestavěné balíčky | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0270 | 533 | Nearchivovat vestavěné balíčky | UNDECIDED | UNDECIDED | M | Ø |

## 3.8 · Dokončený Run a lifecycle

[M 535-L551](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L535-L551). Rozhodnuto, v82 zohledňuje prodloužení. M539 pro první verzi. Z vyplněné databázové hodnoty samotné neplyne dokončení úlohy. E sleduje společnou cestu na obou pinech.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0271 | 537 | Po posledním týdnu aktuálního horizontu bez prodloužení nepokračovat | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38 | Ø |
| MA-03-0272 | 537 | Hotový Run zůstane dostupný v Adminu | PARTIAL | PARTIAL | E V38 | Ø |
| MA-03-0273 | 537 | Zůstane dostupný v rozsahu Vieweru | PARTIAL | PARTIAL | E V38 | Ø |
| MA-03-0274 | 537 | Dokončení automaticky nearchivuje | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38 | Ø |
| MA-03-0275 | 537 | Výslovné prodloužení dovolí pokračovat po konci | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38 | Ø |
| MA-03-0276 | 539 | Poslední uzávěrka vytvoří Season Closing Ranking | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38–39 | Ø |
| MA-03-0277 | 539 | Vytvoří sezonní souhrn | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38–39 | Ø |
| MA-03-0278 | 539 | Vytvoří Season Closure Marker | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38–39 | Ø |
| MA-03-0279 | 539 | Až poté označit Run Completed | IMPLEMENTED | IMPLEMENTED | E V38 | Ø |
| MA-03-0280 | 539 | Za koncem nevytvořit Week 1 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38 | Ø |
| MA-03-0281 | 539 | Nevytvořit k němu Official Ranking | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38 | Ø |
| MA-03-0282 | 539 | Původní uzávěrku zachovat i po prodloužení | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38 | Ø |
| MA-03-0283 | 539 | Nepřepsat ji | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | E V38 | Ø |
| MA-03-0284 | 541 | Z dřívějšího uloženého bodu dokončeného Runu založit branch | PARTIAL | PARTIAL | R03DONE V22 | Ø |
| MA-03-0285 | 541 | Odehrát z ní alternativní vývoj | PARTIAL | PARTIAL | R03DONE V22 V38 | Ø |
| MA-03-0286 | 543 | Používat tři neblokující lifecycle stavy | PARTIAL | PARTIAL | B0 L E | Ø |
| MA-03-0287 | 545 | Working od založení | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V08 §1/T2,G3 | Ø |
| MA-03-0288 | 545 | Dovoluje neúplnou tvorbu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V08 §1/T2,G3 | Ø |
| MA-03-0289 | 545 | Dovoluje simulaci při postupném budování | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V01 V08 §1/T2,G3 | Ø |
| MA-03-0290 | 546 | Completed na konci právě nastavené poslední sezony | IMPLEMENTED | IMPLEMENTED | E V38 | Ø |
| MA-03-0291 | 546 | Dokončený zůstává přístupný | PARTIAL | PARTIAL | E V38 | Ø |
| MA-03-0292 | 546 | Zůstává větvitelný z historie | PARTIAL | PARTIAL | R03DONE V22 | Ø |
| MA-03-0293 | 547 | Archived vyžaduje výslovné odložení | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-03-0294 | 547 | Odložit mimo aktivní nabídky | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-03-0295 | 547 | Umožnit obnovu | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-03-0296 | 549 | Bez blokujícího přechodu Setup → Active | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | V08 §1/T2,G3 | Ø |
| MA-03-0297 | 549 | Smazání nepatří mezi stavy | IMPLEMENTED | IMPLEMENTED | B0 L | Ø |
| MA-03-0298 | 549 | Smazání jako potvrzená operace nad archivovaným lokálním Runem · M531 | NOT IMPLEMENTED | NOT IMPLEMENTED | L | Ø |
| MA-03-0299 | 551 | Původ Built-in / Local oddělit od lifecycle | IMPLEMENTED | IMPLEMENTED | B0 | Ø |
| MA-03-0300 | 551 | Oprávnění Read-only / Editable oddělit od lifecycle | IMPLEMENTED | IMPLEMENTED | B0 | Ø |
| MA-03-0301 | 551 | Valid / Warnings / Errors oddělit od lifecycle | PARTIAL | PARTIAL | §2/V09 V47 E | Ø |

## 3.9 · Výchozí Run a globální přepínání

[M 553-L579](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L553-L579). Rozhodnutí a principy. Přepínání módů je cílové dle [M 6055-L6056](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6055-L6056) a [M 6322](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6322). Přepínání Runů v Adminu posuzuji zvlášť. Vazby [M 5433-L5434](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5433-L5434). U = browser běžné aplikace, J = odlišný vstup Managed C.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0302 | 555 | Běžný start na neutrální Squash Engine Home | IMPLEMENTED & VERIFIED | PARTIAL | U S J | Ø |
| MA-03-0303 | 555 | Vstup Runs | IMPLEMENTED & VERIFIED | PARTIAL | U S J | Ø |
| MA-03-0304 | 555 | Vstup Packages | IMPLEMENTED & VERIFIED | PARTIAL | U S J | Ø |
| MA-03-0305 | 555 | Vstup do globálního Test Labu | IMPLEMENTED & VERIFIED | PARTIAL | U S J | Ø |
| MA-03-0306 | 555 | Stručné souhrny | IMPLEMENTED & VERIFIED | PARTIAL | U S J | Ø |
| MA-03-0307 | 555 | Nedávno otevřené Runy | IMPLEMENTED & VERIFIED | PARTIAL | U S J | Ø |
| MA-03-0308 | 555 | Bez rozcestníku Viewer / Admin | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S J | Ø |
| MA-03-0309 | 555 | Neotevřít automaticky Run | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S J | Ø |
| MA-03-0310 | 557 | Runs otevře Všechny Runy | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | S U | Ø |
| MA-03-0311 | 557 | Globální stránka mimo Viewer | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | S U | Ø |
| MA-03-0312 | 557 | Mimo Runový Admin | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | S U | Ø |
| MA-03-0313 | 557 | Neodvozovat obsah od posledního módu | IMPLEMENTED | IMPLEMENTED | S U | Ø |
| MA-03-0314 | 557 | Neodvozovat filtry od posledního módu | IMPLEMENTED | IMPLEMENTED | S U | Ø |
| MA-03-0315 | 557 | Neodvozovat základní layout od posledního módu | IMPLEMENTED | IMPLEMENTED | S U | Ø |
| MA-03-0316 | 559 | Admin · stálý Run switcher na stránkách s Runem | PARTIAL | PARTIAL | U S J | Ø |
| MA-03-0317 | 559 | Admin · vpravo nahoře | PARTIAL | PARTIAL | U S J | Ø |
| MA-03-0318 | 559 | Admin · nabízet Runy dostupné v daném módu | PARTIAL | PARTIAL | U S J | Ø |
| MA-03-0319 | 559 | Admin · přepnout zvolený Run | IMPLEMENTED & VERIFIED | PARTIAL | U S J | Ø |
| MA-03-0320 | 559 | Viewer · stálý Run switcher na stránkách s Runem | PARTIAL | PARTIAL | U S J | Ø |
| MA-03-0321 | 559 | Viewer · vpravo nahoře | PARTIAL | PARTIAL | U S J | Ø |
| MA-03-0322 | 559 | Viewer · nabízet Runy dostupné v daném módu | PARTIAL | PARTIAL | U S J | Ø |
| MA-03-0323 | 559 | Viewer · přepnout zvolený Run | IMPLEMENTED & VERIFIED | PARTIAL | U S J | Ø |
| MA-03-0324 | 559 | Squash Engine Home bez Run switcheru | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0325 | 559 | Squash Engine Home bez branch selectoru | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0326 | 559 | Squash Engine Home bez sezonního a týdenního ovladače | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0327 | 559 | Globální Packages bez Run switcheru | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0328 | 559 | Globální Packages bez branch selectoru | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0329 | 559 | Globální Packages bez sezonního a týdenního ovladače | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0330 | 559 | Další globální stránky bez Runu bez Run switcheru | PARTIAL | PARTIAL | U S | Ø |
| MA-03-0331 | 559 | Další globální stránky bez Runu bez branch selectoru | PARTIAL | PARTIAL | U S | Ø |
| MA-03-0332 | 559 | Další globální stránky bez Runu bez sezonního a týdenního ovladače | PARTIAL | PARTIAL | U S | Ø |
| MA-03-0333 | 561 | Kompaktní rychlý volič | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0334 | 561 | Maximálně pět Runů včetně aktuálního | INCORRECT | INCORRECT | U S | Ø |
| MA-03-0335 | 561 | Aktuální Run je zahrnut | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0336 | 561 | Aktuální Run jednoznačně označit | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0337 | 561 | Upřednostnit hvězdičky | INCORRECT | INCORRECT | U S | Ø |
| MA-03-0338 | 561 | Doplnit podle nedávného otevření | INCORRECT | INCORRECT | U S | Ø |
| MA-03-0339 | 561 | Z rychlého panelu otevřít plné Všechny Runy | NOT IMPLEMENTED | NOT IMPLEMENTED | U S | Ø |
| MA-03-0340 | 561 | V rychlém panelu nevytvářet | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-03-0341 | 561 | Neimportovat | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-03-0342 | 561 | Nemazat | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-03-0343 | 561 | Neprovádět komplikovanou správu | IMPLEMENTED | IMPLEMENTED | S | Ø |
| MA-03-0344 | 563 | Široké řádky pod sebou místo mřížky | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0345 | 563 | Z řádku nabídnout tři různé vstupy | INCORRECT | INCORRECT | U S | Ø |
| MA-03-0346 | 565 | Otevřít v Adminu nastaví Run | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0347 | 565 | Otevře jeho Home | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0348 | 565 | Bez mezilehlého rozcestníku | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U S | Ø |
| MA-03-0349 | 565 | Předvolit současnou Viewer Branch | PARTIAL | PARTIAL | U S | Ø |
| MA-03-0350 | 566 | Otevřít úplnou správu branchí daného Runu | IMPLEMENTED | IMPLEMENTED | U S | Ø |
| MA-03-0351 | 566 | Zobrazit mapu větví | IMPLEMENTED | IMPLEMENTED | R03NAV §7 | Ø |
| MA-03-0352 | 567 | Vstup do Vieweru z řádku Runu | NOT IMPLEMENTED | NOT IMPLEMENTED | S §2/W2 | Ø |
| MA-03-0353 | 567 | Otevřít tam vybraný Run | PARTIAL | PARTIAL | R03NAV | Ø |
| MA-03-0354 | 567 | Na jeho Viewer Branch | PARTIAL | PARTIAL | R03NAV | Ø |
| MA-03-0355 | 569 | Přesná grafická podoba nabídky | UNDECIDED | UNDECIDED | M | Ø |
| MA-03-0356 | 569 | Nevybírat potichu jednu z akcí | PARTIAL | PARTIAL | U S | Ø |
| MA-03-0357 | 571 | Viewer vždy na Viewer Branch daného Runu | PARTIAL | PARTIAL | U §7/0048–0052 §8/0009–0016 | Ø |
| MA-03-0358 | 571 | Jinou Viewer Branch smí určit pouze Admin | PARTIAL | PARTIAL | U §7/0048–0052 §8/0009–0016 | Ø |
| MA-03-0359 | 573 | Při změně módu nejprve hledat přesnou stránku či objekt | INCORRECT | INCORRECT | S §2/K,W2,W4 | Ø |
| MA-03-0360 | 573 | Přenést Run | PARTIAL | PARTIAL | S §2/W2 | Ø |
| MA-03-0361 | 573 | Přenést sezonu | INCORRECT | INCORRECT | S §2/K,W2 | Ø |
| MA-03-0362 | 573 | Přenést týden | INCORRECT | INCORRECT | S §2/K,W2 | Ø |
| MA-03-0363 | 573 | Přenést objekt | INCORRECT | INCORRECT | S §2/K,W2 | Ø |
| MA-03-0364 | 573 | Podle možností podstránku | INCORRECT | INCORRECT | S §2/K,W2 | Ø |
| MA-03-0365 | 573 | Podle možností záložku | INCORRECT | INCORRECT | S §2/K,W2 | Ø |
| MA-03-0366 | 573 | Mapovat hráče | INCORRECT | INCORRECT | S §2/K,W2,W4 | Ø |
| MA-03-0367 | 573 | Mapovat turnaj | INCORRECT | INCORRECT | S §2/K,W2,W4 | Ø |
| MA-03-0368 | 573 | Mapovat zápas | INCORRECT | INCORRECT | S §2/K,W2,W4 | Ø |
| MA-03-0369 | 573 | Mapovat zemi | INCORRECT | INCORRECT | S §2/K,W2,W4 | Ø |
| MA-03-0370 | 573 | Mapovat rankingový pohled | INCORRECT | INCORRECT | S §2/K,W2,W4 | Ø |
| MA-03-0371 | 575 | Admin → Viewer nesmí automaticky změnit Viewer Branch | PARTIAL | PARTIAL | R03NAV §2 | Ø |
| MA-03-0372 | 575 | Z jiné branche použít stávající Viewer Branch | PARTIAL | PARTIAL | R03NAV §2 | Ø |
| MA-03-0373 | 575 | Hledat tam stejný objekt | NOT IMPLEMENTED | NOT IMPLEMENTED | R03NAV §2 | Ø |
| MA-03-0374 | 575 | Hledat odpovídající čas | NOT IMPLEMENTED | NOT IMPLEMENTED | R03NAV §2 | Ø |
| MA-03-0375 | 577 | Chybějící protějšek nahradit nejbližším přehledem | PARTIAL | PARTIAL | R03NAV §2 | Ø |
| MA-03-0376 | 577 | Stejně postupovat pro neveřejný cíl v daném týdnu | PARTIAL | PARTIAL | R03NAV §2 §13 | Ø |
| MA-03-0377 | 577 | Vysvětlit nepřenesený kontext | NOT IMPLEMENTED | NOT IMPLEMENTED | R03NAV | Ø |
| MA-03-0378 | 577 | Hlavní stránku MSA použít až poslední | PARTIAL | PARTIAL | R03NAV | Ø |
| MA-03-0379 | 577 | Hlavní stránku Adminu použít až poslední | PARTIAL | PARTIAL | R03NAV | Ø |
| MA-03-0380 | 577 | Neukázat tiše cizí data | PARTIAL | PARTIAL | R03NAV §2 | Ø |
| MA-03-0381 | 579 | Při změně Runu zachovat dostupný typ stránky | PARTIAL | PARTIAL | S U | Ø |
| MA-03-0382 | 579 | Pokusit se zachovat dostupnou sezonu | INCORRECT | INCORRECT | S | Ø |
| MA-03-0383 | 579 | Pokusit se zachovat dostupný týden | INCORRECT | INCORRECT | S | Ø |
| MA-03-0384 | 579 | Respektovat oprávnění cílového režimu | PARTIAL | PARTIAL | R03NAV | Ø |
| MA-03-0385 | 579 | Při chybějícím objektu otevřít nejbližší přehled | PARTIAL | PARTIAL | S U | Ø |
| MA-03-0386 | 579 | Při chybějícím čase použít nejbližší dostupný bod | NOT IMPLEMENTED | NOT IMPLEMENTED | R03NAV §6 | Ø |
| MA-03-0387 | 579 | Viditelně vysvětlit náhradní kontext | INCORRECT | INCORRECT | U S | Ø |
| MA-03-0388 | 579 | Nezobrazit tiše neodpovídající data | PARTIAL | PARTIAL | U S | Ø |

## 3.10 · Konfigurace Runu a Official Run defaulty

[M 581-L627](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L581-L627). Invariant M583–594, produktová pravidla M596–612, PA kontrakt M614–627. M627 zpřesňuje rozsah zdroje a lock. M624 má výslovnou výjimku dle [M 3139-L3145](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3139-L3145). Q je HTTP sonda W61, F užší kontrakt formátu.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-03-0389 | 583 | Vlastní sportovní policy každého Runu | PARTIAL | PARTIAL | Q J V09 V39 §9/0064 | R1 |
| MA-03-0390 | 583 | Vlastní konfigurovatelné hodnoty | PARTIAL | PARTIAL | Q J V09 V39 §9/0064 | R1 |
| MA-03-0391 | 583 | Různý retirement věk | PARTIAL | PARTIAL | §9/T F | Ø |
| MA-03-0392 | 583 | Různé Best N | PARTIAL | PARTIAL | V39 Q | Ø |
| MA-03-0393 | 583 | Různá platnost bodů | PARTIAL | PARTIAL | R03POL §18 | Ø |
| MA-03-0394 | 583 | Různé kategorie | PARTIAL | PARTIAL | §2/V36 V47 | Ø |
| MA-03-0395 | 583 | Různý kalendář | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | U V09 V12 | Ø |
| MA-03-0396 | 583 | Různý formát zápasu | PARTIAL | PARTIAL | F V41–42 | Ø |
| MA-03-0397 | 583 | Různá Protected Ranking Policy | NOT IMPLEMENTED | NOT IMPLEMENTED | R03POL §18 | Ø |
| MA-03-0398 | 585 | Předvyplnit oficiální hodnoty Runu | PARTIAL | PARTIAL | K V12 | Ø |
| MA-03-0399 | 585 | Předvyplnit hodnoty sezony | PARTIAL | PARTIAL | V42 V48–50 F | Ø |
| MA-03-0400 | 585 | Předvyplnit hodnoty kategorie | PARTIAL | PARTIAL | V42 V48–50 F | Ø |
| MA-03-0401 | 585 | Předvyplnit hodnoty turnaje | PARTIAL | PARTIAL | V42 V48–50 F | Ø |
| MA-03-0402 | 585 | Předvyplnit jinou konfiguraci | PARTIAL | PARTIAL | V42 V48–50 F | Ø |
| MA-03-0403 | 585 | Oficiální default neomezí jiné Runy | PARTIAL | PARTIAL | U V09 V39 Q | Ø |
| MA-03-0404 | 585 | Admin může hodnoty v podporovaném rozsahu měnit | PARTIAL | PARTIAL | U V09 V39 Q | Ø |
| MA-03-0405 | 587 | Uložit skutečně použité hodnoty | PARTIAL | PARTIAL | V07 V09 V22 V38–39 Q J | R1 R4 |
| MA-03-0406 | 587 | Zachovat historické verze | PARTIAL | PARTIAL | V07 V09 V22 V38–39 Q J | R1 R4 |
| MA-03-0407 | 587 | Nepřepočítat skrytě dle posledního defaultu | PARTIAL | PARTIAL | V07 V09 V22 V38–39 Q J | R1 R4 |
| MA-03-0408 | 589 | Po Forku vázat časově platnou konfiguraci k branchi | PARTIAL | PARTIAL | V09 V22 §7/G1 Q | Ø |
| MA-03-0409 | 589 | Nepřepsat změnou pravidla jinou branch od vybraného týdne | PARTIAL | PARTIAL | R03ISO §7 | Ø |
| MA-03-0410 | 589 | Totéž pro sportovní kalendář | PARTIAL | PARTIAL | R03ISO §7 | Ø |
| MA-03-0411 | 589 | Totéž pro jinou hodnotu | PARTIAL | PARTIAL | R03ISO §7 | Ø |
| MA-03-0412 | 589 | Změna více branchí výslovně | PARTIAL | PARTIAL | R03ISO §7 | Ø |
| MA-03-0413 | 589 | Provést ji jako samostatnou operaci | PARTIAL | PARTIAL | R03ISO §7 | Ø |
| MA-03-0414 | 589 | Provést validaci jednotlivých cílů | PARTIAL | PARTIAL | R03ISO §7 | Ø |
| MA-03-0415 | 591 | Každá hodnota má dva rozlišitelné režimy | INCORRECT | INCORRECT | Q | Ø |
| MA-03-0416 | 593 | Inherited čerpá efektivní hodnotu z rodiče | PARTIAL | PARTIAL | Q V50 F | Ø |
| MA-03-0417 | 594 | Override nastaví hodnotu objektu ručně | PARTIAL | PARTIAL | V39 V41 V48 Q | Ø |
| MA-03-0418 | 596,627 | Admin ukáže efektivní hodnotu | PARTIAL | PARTIAL | Q V48 | Ø |
| MA-03-0419 | 596,627 | Admin ukáže správný režim | INCORRECT | INCORRECT | Q | Ø |
| MA-03-0420 | 596,627 | Admin ukáže přesný zdroj dědění | PARTIAL | PARTIAL | Q V50 F | Ø |
| MA-03-0421 | 598 | Změnou rodiče automaticky aktualizovat závislé Inherited hodnoty | PARTIAL | PARTIAL | R03INH Q | Ø |
| MA-03-0422 | 598 | Nezměnit explicitní overrides | PARTIAL | PARTIAL | R03INH Q | Ø |
| MA-03-0423 | 600,627 | Shodná explicitní hodnota stále Override | INCORRECT | INCORRECT | Q | Ø |
| MA-03-0424 | 600 | Zpět na Inherited jen výslovnou akcí Obnovit dědění | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH Q | Ø |
| MA-03-0425 | 602,627 | Před obnovením rychlý náhled | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH Q | Ø |
| MA-03-0426 | 604 | Ukázat současnou hodnotu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH Q | Ø |
| MA-03-0427 | 604 | Ukázat nově zděděnou hodnotu | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH Q | Ø |
| MA-03-0428 | 605 | Ukázat zdroj nové hodnoty | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH Q | Ø |
| MA-03-0429 | 606,627 | Ukázat navazující dopady obnovení | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH Q | Ø |
| MA-03-0430 | 608 | Před uložením změny rodiče ukázat dopad na všechny závislé objekty | PARTIAL | PARTIAL | R03INH Q | Ø |
| MA-03-0431 | 608 | Označit nedotčené overrides | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH Q | Ø |
| MA-03-0432 | 610 | Centrální přehled aktivních overrides pro Run | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH | Ø |
| MA-03-0433 | 610 | Filtr sezony | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH | Ø |
| MA-03-0434 | 610 | Filtr kategorie | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH | Ø |
| MA-03-0435 | 610 | Filtr Tournament Series | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH | Ø |
| MA-03-0436 | 610 | Filtr Tournament Edition | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH | Ø |
| MA-03-0437 | 610 | Odkaz na přesné nastavení | NOT IMPLEMENTED | NOT IMPLEMENTED | R03INH | Ø |
| MA-03-0438 | 612 | Viditelně označit každý override | PARTIAL | PARTIAL | R03INH §25 | Ø |
| MA-03-0439 | 612 | Nepovažovat platný override sám o sobě za varování | PARTIAL | PARTIAL | R03INH §25 | Ø |
| MA-03-0440 | 612 | Oranžová jen pro odpovídající riziko či neobvyklost dle §25.6 | PARTIAL | PARTIAL | R03INH §25 | Ø |
| MA-03-0441 | 612 | Červená jen pro odpovídající neplatnost dle §25.6 | PARTIAL | PARTIAL | R03INH §25 | Ø |
| MA-03-0442 | 614 | Jednotné pořadí dědičnosti PA | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER | Ø |
| MA-03-0443 | 616 | Pořadí 01 · Official engine default → relevantní Package | PARTIAL | PARTIAL | R03HIER | Ø |
| MA-03-0444 | 616 | Pořadí 02 · relevantní Package → Run | PARTIAL | PARTIAL | R03HIER | Ø |
| MA-03-0445 | 616 | Pořadí 03 · Run → sezona | PARTIAL | PARTIAL | R03HIER | Ø |
| MA-03-0446 | 616 | Pořadí 04 · sezona → Competition System | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER §4 | Ø |
| MA-03-0447 | 616 | Pořadí 05 · Competition System → volitelný Tour | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER §4 | Ø |
| MA-03-0448 | 616 | Pořadí 06 · volitelný Tour → Category | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER §4 | Ø |
| MA-03-0449 | 616 | Pořadí 07 · Category → Tournament Series | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER §4 | Ø |
| MA-03-0450 | 616 | Pořadí 08 · Tournament Series → Edition Plan | NOT IMPLEMENTED | PARTIAL | R03HIER §13 | Ø |
| MA-03-0451 | 616 | Pořadí 09 · Edition Plan → Tournament Edition | PARTIAL | PARTIAL | R03HIER §13 | Ø |
| MA-03-0452 | 616 | Pořadí 10 · Tournament Edition → fáze | PARTIAL | PARTIAL | R03HIER §16 | Ø |
| MA-03-0453 | 616 | Pořadí 11 · fáze → kolo | PARTIAL | PARTIAL | R03HIER §16 | Ø |
| MA-03-0454 | 616 | Pořadí 12 · kolo → zápas | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER | Ø |
| MA-03-0455 | 616 | Tour lze v řetězci vynechat | PARTIAL | PARTIAL | R03HIER | Ø |
| MA-03-0456 | 618 | Na každém poli vítězí nejbližší povolený explicitní override | PARTIAL | PARTIAL | F V40–44 | Ø |
| MA-03-0457 | 618 | Ne všechna pole podporují všechny úrovně | PARTIAL | PARTIAL | F V44 | Ø |
| MA-03-0458 | 618 | Registr po polích určí povolené zadání | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER | Ø |
| MA-03-0459 | 618 | Určí dědění | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER | Ø |
| MA-03-0460 | 618 | Určí lock | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER | Ø |
| MA-03-0461 | 618 | Určí pouze čtení | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER | Ø |
| MA-03-0462 | 618 | Při doplňování katalogu zachovat pořadí | NOT IMPLEMENTED | NOT IMPLEMENTED | R03HIER | Ø |
| MA-03-0463 | 618 | Nevytvořit skrytou úroveň | PARTIAL | PARTIAL | R03HIER §16 | Ø |
| MA-03-0464 | 620 | Respektovat užší rozsah jednotlivých polí | PARTIAL | PARTIAL | F V44 | Ø |
| MA-03-0465 | 622 | Bodová tabulka vychází z Category × sezona | PARTIAL | PARTIAL | V48–50 F | Ø |
| MA-03-0466 | 622 | Výjimka na Tournament Edition | PARTIAL | PARTIAL | R03FIELD §14 | Ø |
| MA-03-0467 | 622 | Zakázat výjimku na jednotlivém zápase | IMPLEMENTED | IMPLEMENTED | R03FIELD §18 | Ø |
| MA-03-0468 | 623 | Výchozí název ze Series | NOT IMPLEMENTED | PARTIAL | R03FIELD §13 | Ø |
| MA-03-0469 | 623 | Výchozí místo ze Series | NOT IMPLEMENTED | PARTIAL | R03FIELD §13 | Ø |
| MA-03-0470 | 623 | Upravit název v Edition Planu | NOT IMPLEMENTED | PARTIAL | R03FIELD §13 | Ø |
| MA-03-0471 | 623 | Upravit místo v Edition Planu | NOT IMPLEMENTED | PARTIAL | R03FIELD §13 | Ø |
| MA-03-0472 | 623 | Upravit název v Tournament Edition | PARTIAL | PARTIAL | R03FIELD §13 | Ø |
| MA-03-0473 | 623 | Upravit místo v Tournament Edition | PARTIAL | PARTIAL | R03FIELD §13 | Ø |
| MA-03-0474 | 624 | Formát používá vlastní užší hierarchii §16.1 | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | F V40–44 | Ø |
| MA-03-0475 | 624 | Neprotahovat formát celou hierarchií PA | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | F V40–44 | Ø |
| MA-03-0476 | 625 | Uživatelská rychlost zobrazení neleží ve sportovní hierarchii | IMPLEMENTED | IMPLEMENTED | R03FIELD §17 | Ø |
| MA-03-0477 | 627 | Sledovat časově platný zdroj do locku | PARTIAL | PARTIAL | R03FIELD §13 | Ø |
| MA-03-0478 | 627 | Po locku již zdroj nesledovat | PARTIAL | PARTIAL | R03FIELD §16 | Ø |
| MA-03-0479 | 627 | Změnou rodiče nepřepsat uzamčenou historii | PARTIAL | PARTIAL | V22 V38 V43 F Q | Ø |
| MA-03-0480 | 627 | Nepřepsat odehranou historii | PARTIAL | PARTIAL | V22 V38 V43 F Q | Ø |

## Důkazy

### U · uživatelská cesta na B i C

Lokální Playwright, Chromium 140.0.7339.0 (headless, 1400 × 960), Vite 6.4.6, EN, skutečné FastAPI a oddělená dočasná SQLite na každém pinu. Povolen jen lokální frontend a API. Vlastní sondy z 23. 12., bez GitHub run ID. Následující kroky a výsledky platí zvlášť pro oba piny.

1. S prázdnou DB otevřít `/`. Přesměrování na `/admin`, Squash Engine Home, 0 Runů. Přímo `/admin/labs/match`, `/admin/labs/player` a `/admin/labs/tournament` ukázaly příslušné laboratoře. `/admin/packages` otevřelo zdroje. V hlavičce na těchto globálních stránkách jen jazykový select.
2. `/admin/runs/new`. Prázdný formulář má zakázané potvrzení. Běžné psaní ani Playwright fill neudržely změněnou hodnotu. V opakovaném průchodu jsem použil nativní setter `HTMLInputElement.prototype.value` a bublající událost `input` pro textová a číselná pole. Checkbox, selecty, náhled, odeslání a odkazy přes UI. **Samotné psaní v běžném prohlížeči neověřeno.** Příčina nerozlišena. Nezměněná aplikace přijala `Test Run`, otevřela jeho Home, GET vrátil Working, vlastní ID a kalendář 61/37/2000/50.
3. Založit `Earth 52`. Earth nastaví 52/1. Vložit O35, počet 51, přepnout na konec → 2050. Rok konce 2049 a zpět na počet → 50. Review calendar ukáže `2000/2001 · year 2000, week 35` a `2049/2050 · year 2050, week 34`, plus omezení na plánování. SQL před a po náhledu totožné. Roky dalších hranic lze vyčíst z názvů sezon, týdny 34 a 35 u vnitřních hranic náhled neuvádí. Po potvrzení druhý Run s 52/35/2000/50. Pozorované zápisy z browseru byly dva POST `/run-containers`, mezi nimi pouze POST náhledu.
4. Doplnit pět prázdných Runů POSTem jen se jménem, poslední `Extra 6`. Znovu `/`, kliknout Runs. Sedm řádků pod sebou (šířka přibližně 1 063 px). Rozbalit Test Run → Timeline 1. Open Run vede přímo na vlastní Home, čas Present. V Adminu i Vieweru sedm položek v rychlém voliči, v obou zvolen Test Run. Admin `/calendar` po změně na Extra 6 zůstane na kalendáři nového ID. Z `/people/P1` bez ověřené identity přejde na Home nového Runu. Viewer `/viewer/runs/{id}/players` po výběru Extra 6 zachová stránku hráčů a ukáže nový Run a jeho Timeline 1. Po návratu na `/` zůstane globální Home s nedávnými Test Run a Earth 52.
5. Po doplnění pěti Runů a po navigaci stejný SQL výpis přes [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_player_generation_calendar_gate.py#L1-L70) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_player_generation_calendar_gate.py#L1-L70) (`_dump`). Neporovnával jsem stránky souboru ani WAL. Bez výjimky stránky, u prázdného obsahu zachyceny i HTTP 404 a 409. Při prvním čtení bez čekání se ještě zobrazoval předchozí obsah. Klasifikace používá opakování po ustálení sítě, nikoli přechodné snímky. Sonda neprokazuje výběr na jiné než jediné větvi.

### B0 · identita, první Save a trvanlivost

[B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunCreatePage.tsx#L66-L110) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunCreatePage.tsx#L66-L110) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunCreatePage.tsx#L161-L187) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunCreatePage.tsx#L161-L187) → [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/schemas.py#L171-L179) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/schemas.py#L171-L179) → [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/run_containers.py#L447-L480) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/run_containers.py#L447-L480) → [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_container_creation_service.py#L60-L162) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_container_creation_service.py#L60-L162) → [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L2372-L2502) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L2372-L2502). [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/run_containers.py#L9-L50) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/run_containers.py#L9-L50) odděluje statusy od historického active, ořezává okraje jmen bez změny velikosti písmen. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/models.py#L1112-L1143) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/models.py#L1112-L1143) vynucuje jedinečnost neprázdného identifikátoru jména i mimo Working. Původ, read_only, status a kalendářní metadata jsou samostatné sloupce či data. Samostatné pole popisu není ve formuláři, požadavku ani zde. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py#L2518-L2533) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L2518-L2533) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/run_containers.py#L573-L582) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/run_containers.py#L573-L582) neomezují inventář produktovým počtem.

V01 a V08 čtou zpět jedinou Timeline 1, bez světa, vazby na Simulation Run či checkpointu. Ověřená první revize sekvence 1, parent null, čistý draft verze 0 na ní a opětovné otevření. V02 prázdné jméno, V03 název Reserved po **přímém** nastavení archived v testovací DB, V04 kolize větve a V05 chyba až při vkládání draftu. Nezůstala neúplná nová sestava. V06 odhalil zásah do revize. V07 zachovává původní obálku bez kalendáře a kontroluje nový časový základ. V09 stejný název s odlišným kalendářem 409 bez změny seznamu. Archivace uživatelem tím doložena není.

### K · kalendář, prodloužení a rozsah

[B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/RunCalendarCreationForm.tsx#L43-L103) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunCalendarCreationForm.tsx#L43-L103), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/schemas.py#L130-L169) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/schemas.py#L130-L169), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/calendar/run_calendar.py#L43-L115) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/calendar/run_calendar.py#L43-L115) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/calendar/run_calendar.py#L126-L221) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/calendar/run_calendar.py#L126-L221). Obousměrná transformace pevného W. V09–12 HTTP, W52 O1 a O35, od 2030 tři sezony, původní revize zůstala shodná po Forku, změně Viewer Branch a Save, obě větve přečteny po restartu. Zadání počtem a posledním rokem má stejný náhled, bez zápisu. Neplatný typ včetně bool, nulové W či počet, O53 při W52, kolidující zadání a přetečení odmítnuty 422. V13 testuje každý týden pro 52/1, 52/35, 61/37 i 7/3, V14–16 metadata a zachování pozic. Z toho plyne i výpočet konkrétního příkladu M439, nepovažuji jej za samostatný browser test každého roku.

Po založení jsou v [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/run_containers.py#L482-L572) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/run_containers.py#L482-L572) readiness, náhled, review a prodloužení přes Save. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_calendar_extension_commit.py#L152-L209) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_calendar_extension_commit.py#L152-L209) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_calendar_extension_commit.py#L378-L542) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_calendar_extension_commit.py#L378-L542) mění konec. V17 dvě větve W52 ze tří na šest sezon, +156 týdnů, rodiče zachováni, stejná odpověď po opakování a restartu. V18–20 nová větev, staré review, dirty draft a vynucené selhání druhé větve neprovedou poloviční změnu. V21 W80 O40, stav Completed zůstal a simulace se nespustila. V22 po Restore a Forku aktuální rámec 52 sezon, historická revize stále 50. V23 blokuje čekající příkaz, V24 odmítá nerostoucí konec. Zůstává důkaz souběhu se všemi typy živých úloh. Založení a prodloužení neřeší změnu W/O/roku v již rozpracovaném Runu před W1.

### E · terminální týden

V38 jen parametr `short-original`, čtyři hráči, W4 O2 od 2040, jedna sezona. Cíl otevření posledního týdne se zastaví před přihláškami. Samostatný průchod ukončí tři zápasy. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_full_simulation_closure.py#L48-L110) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_full_simulation_closure.py#L48-L110) připravuje marker, [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_full_simulation_closure.py#L207-L252) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_full_simulation_closure.py#L207-L252) při Save uloží revizi, audit, status completed a čistý draft. Před schválením 409. Pozdní chyba při Save 409 se shodným SQL, po opravě 201, přesné opakování se stejným výsledkem. Po restartu dostupný souhrn a uzavírací body 30, 30, 60, 100 včetně Viewer API, tři týdenní rankingy a žádný otisk následující W1. Po výslovném prodloužení na dvě sezony původní úloha zůstala dokončená. Následující přechod vyžadoval vlastní kontrolu. V39 W5 O3, dvě edice, šest zápasů, 440 bodů a Best N = 1 po jednom započteném výsledku na hráče. Ani jeden případ neměří plný FAX nebo samostatný Managed Gen II. V38 nepokrývá parametr short-fork.

### T · laboratoře

[B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/TestLabHomePage.tsx#L6-L21) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/TestLabHomePage.tsx#L6-L21) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_match_test_lab.py#L46-L96) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_match_test_lab.py#L46-L96). V25 přenosný scénář bez Runu, tři seedy 42–44 na MatchEngine. V26 read-only scénáře, nová session z `standard-even-match`, vazba na otisk, editace v1 → v2 a dvě simulace. Původní seznam po operacích identický. V27–28 stará session 409, nedostupná revize 404. V29–31 Player a Tournament Lab otevřely a zpracovaly vlastní vstupy. V32 import hráče z W3 s 57 atributy, nejnovější jiná verze, větev vlastníka i sdílený předek, dvě strany zápasu a čtyři hráči turnaje. Po běhu a restartu stejné řádky mimo Lab. V33 upravený původ a chybějící závislost 409. Chybí úplný výběr libovolného týdne, souběžné uložení verzí téhož hráče a samostatný důkaz resetu. Scénář read-only sám nedokládá vestavěný GitHub Run.

### L · kopie, transport a archivace

Prošel jsem Home, Runs, založení, [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunManagementPage.tsx#L1-L60) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunManagementPage.tsx#L1-L60), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/SavedBranchArchiveExportPanel.tsx#L257-L322) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedBranchArchiveExportPanel.tsx#L257-L322), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/SavedBranchArchiveImportPage.tsx#L103-L160) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/SavedBranchArchiveImportPage.tsx#L103-L160), HTTP seznam cest obou aplikací Product Run, zvlášť J a zápisové cesty kontejneru. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_run_archives.py#L74-L158) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_run_archives.py#L74-L158) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/run_branch_archive_service.py#L236-L286) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/run_branch_archive_service.py#L236-L286) zachovávají původní run_id i jméno. Kolize blokuje obnovu. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/run_containers.py#L122-L160) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/run_containers.py#L122-L160) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/pre_alpha_fax_reference_materialization.py#L190-L218) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/pre_alpha_fax_reference_materialization.py#L190-L218) zakládají ze zvláštních referenčních vstupů, nekopírují libovolný vybraný Run. Fork dle MA-07-0001 zůstává uvnitř stejného Runu.

V34 plný export tří větví a obnova v oddělené DB, stejné identity a Replay. V35 dirty či nový stav brání použití starého review. V36 výběrový export s vynechanou větví, velikost shodná s výstupem, po obnově vynechaná větev 404. V37 odmítá cizí ID, neuložené změny a starý náhled. V45 obsazení jména po náhledu → 409, poté `run_name_exists` a stejný výpis cíle. V46 vyžádá i třetí větev potřebnou k doložení výběru Viewer Branch. V47 zachová unresolved po aplikaci, uložení a obnově balíčku.

V seznamu OpenAPI jsou u kontejneru založení, čas, čtení, větve a úlohy. Archivní router nabízí export, kontrolu a import. DELETE pro sledování a návrhy generování neodstraňuje Run. Kontrola alternativních cest včetně API `/runs`, akcí Runs, Run Management a registru Managed neukázala podporovanou operaci nové nezávislé kopie, přejmenování při importu, zápisu popisu, odložení, reaktivace ani potvrzeného smazání Runu. Není bezpečné odvozovat ruční odstranění jednoho Runu z možnosti smazat sdílenou SQLite. U Managed existuje vedle kariér také katalog. Zkouška mazání se neprováděla.


### S · nabídky a zachování kontextu

[B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/App.tsx#L140-L151) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/App.tsx#L143-L154), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/AdminHomePage.tsx#L52-L77) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/AdminHomePage.tsx#L52-L77), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AppShellHeader.tsx#L18-L44) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AppShellHeader.tsx#L18-L44). Na Runové cestě [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AdminRunSelector.tsx#L21-L56) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AdminRunSelector.tsx#L21-L56) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/ViewerRunSelector.tsx#L21-L39) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/ViewerRunSelector.tsx#L21-L39) používají celý seznam, současnou hodnotu a název. Nemají výběr pěti podle hvězdiček ani odkaz na plnou globální stránku v rychlém voliči. Odkaz nekompaktního Vieweru vede do prohlížeče Vieweru. U prokázal 7/7 místo maxima pěti.

[B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunsPage.tsx#L146-L203) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunsPage.tsx#L146-L203) má přímé Home, History & Branches a rozbalení seznamu větví. Značka Shown in Viewer není třetí akce. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/admin/AdminBranchContext.tsx#L71-L95) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/admin/AdminBranchContext.tsx#L71-L95) při výběru řadí požadovanou, zapamatovanou, Viewer a první dostupnou branch. U netestoval konflikt více větví. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/navigation/adminRunSwitchTarget.ts#L1-L29) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/navigation/adminRunSwitchTarget.ts#L1-L29) přenese povolenou koncovku, nepřenáší query, záložku ani vybraný čas, jinak bez vysvětlení zvolí Home. Viewer přenese cestu a query po vyřešení kontextu, nedokládá nejbližší dostupný bod. Pro změnu režimu platí přesná kontrola [§2/K, W2 a W4](chapter_02.md#důkazy), MA-02-0160–0197. Ztráta celé cesty za ID platí i pro objekty odlišné od hráče. Kliknutí bylo ověřeno na P1, ostatní typy jsou statický závěr.

### Q a F · dědění

**Q · vlastní HTTP kontrola na B i C.** V každé dočasné SQLite spustit ApiServer z V08, vložit přes [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_season_transition_configuration.py#L89-L106) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_season_transition_configuration.py#L89-L106) `_install_boundary(session)` v transakci (běžná hranice W61). POST `/admin/runs/run/branches/branch/authoritative-simulation/season-transition/configuration/preview`. Do druhé varianty vložit JSON z `official.policy` a `sporting.effective_development_policy`. Třetí použije stejné struktury s novými ID `season-incoming-ranking` a `development-incoming`, Best N 12.

| Vstup | HTTP | ranking_policy_inherited | development_policy_inherited | configuration_fingerprint na B i C |
|---|---:|---|---|---|
| Prázdný objekt | 200 | true | true | `aa9f15ab49ee0faf32dec368a240ca8c4500f21585d9669b17844ad5b974859e` |
| Obě policy výslovně zadané se stejnými hodnotami | 200 | true | true | Shodná celá odpověď s prvním řádkem |
| Obě policy změněné | 200 | false | false | `dc67203c5a2a8c41e60de26f1aac4fb9ebf727dccad4d1efb8ddcb8377781880` |

Ve všech případech shodný SQL obsah před a po. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_authoritative_simulation.py#L194-L231) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_authoritative_simulation.py#L194-L231) přijme oba cíle. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_transition_configuration.py#L106-L158) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_transition_configuration.py#L106-L158) volí dodanou hodnotu či předchůdce. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/season_transition_configuration.py#L58-L111) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/season_transition_configuration.py#L58-L111) odvozuje režim porovnáním otisků. Shodná explicitní volba je nerozlišitelná už v odpovědi. Důkaz se týká náhledu těchto dvou politik. Nedokládá přepsání uložené historie ani tutéž chybu v Gen II.

**F · omezené kontrakty.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/formats.py#L109-L164) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/formats.py#L109-L164) a V40–44. Neúplný formát selže, main:2 vyhraje celý 5/15/2 před fází 3/9/2 i edicí 1/7/1. Bez override kvalifikace přímo 5/11/2, neplatná fáze, kolo a změna snapshotu jsou odmítnuty. V48–50 a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_category_points_service.py#L49-L105) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_category_points_service.py#L49-L105) ověřují globální registr podle sezony a kategorie. Ruční 0 uložena, boolean odmítnut 422 se stejnými bajty. PLATINUM 1234 z 2000/2001 předvyplní 2001/2002 se zdrojem a otiskne se do edice. Neprokazuje živou dědičnost či režim každého pole Runu. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/official.py#L53-L76) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/official.py#L53-L76) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/official.py#L107-L113) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/official.py#L107-L113) odlišují Best N od platnosti. [§9/T](chapter_09.md#důkazy) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/players/lifecycle.py#L27-L41) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/players/lifecycle.py#L27-L41) dokládají konkrétní lifecycle policy. Bez závěru o kompletním editoru. Řetězec M616 nelze potvrdit výjimkou pro formát.

### J · hranice nativního Gen II na C

[Managed API](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_admin.py#L117-L162) a [katalog a potvrzení](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_admin.py#L223-L292) jsou samostatná aplikace. Při obsluze balíku [vstup](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_admin.py#L551-L561) převádí `/`, `/admin`, `/admin/runs` a `/admin/runs/new` na `/admin/gen2` (307). Nejde o Home z U. [CreateCareer](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedGen2Pages.tsx#L47-L126) pracuje s profilem a plánem. [Profily](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_profiles.py#L239-L283) rozlišují prázdný a vygenerovaný kořen. [Prázdný původ](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L63-L142) odvozuje ID z verze a jména, nese Timeline 1, Working a rámec 61/37/2000/50. [Založení](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_empty.py#L209-L232) kontroluje potvrzený otisk, založí první revizi a zkontroluje ji před zveřejněním. Neodvozuji z toho libovolný W nebo plný produktový draft. [§1/G1 a G3](chapter_01.md#důkazy) zahrnují skutečný samostatný zápas a otevření kariéry, nikoli úplnou shodu obou vstupů.

G01 odmítnuté plány a změna potvrzení nezanechaly kariéru ani rezervaci. G02 `synthetic-w52-plan-v1-s05-x10` po restartu zachová plán, stav i uloženou hlavu, opakované potvrzení vrátí tentýž Run. G03 rozliší otevření W1, rozpracovaný W2 a Save přes restart. G04 pro interní CLI potvrzuje default v2, rozdílný otisk v1, odmítnuté záměny a neznámý režim beze vzniku souboru. [Tour default](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/native_creation.py#L584-L606). Ani G04 ani §7/G1 jednotlivě neprokazují všechny kombinace obou RNG s Replay, Restore a Fork.

[ManagedRegistry](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_registry.py#L23-L42) a [rezervace a zveřejnění](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_registry.py#L434-L539). G05 skutečný prázdný soubor, Žlutý squash po restartu, cizí větev odmítnuta. G06–07 používají testovací inicializátor. Dva souběžné pokusy vracejí jedno vytvoření, Case a case jsou podle současné normalizace rozdílné. Selhání před publikací dovoluje přesné opakování nebo zrušení rezervace. Stavy creating/ready/cancelled nejsou produktové Working/Completed/Archived.

### Další revize a rozhodnutí k 23. 12. 2026

| Klíč | Přesný zdroj | Co lze přenést |
|---|---|---|
| R1 | [#2256](https://github.com/Jasmetk0/squash-tour-beta/pull/2256) · [a0f19c7eec16f34934017f5c7bae97e42838821e](https://github.com/Jasmetk0/squash-tour-beta/commit/a0f19c7eec16f34934017f5c7bae97e42838821e) · [ATP](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/SQUASH_ENGINE_MASTER_VISION.md#L6425) · [nastavit později](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/SQUASH_ENGINE_MASTER_VISION.md#L4758-L4766) · [Gen II](https://github.com/Jasmetk0/squash-tour-beta/blob/a0f19c7eec16f34934017f5c7bae97e42838821e/SQUASH_ENGINE_MASTER_VISION.md#L7346-L7348) | Zdroj rozhodnutí, implementace tohoto PR NOT YET AUDITED. Samotný text §3 v něm nemá věcnou změnu. [L 7-L12](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md#L7-L12) zpřesňuje ATP 2000–2026, 27 sezon, konkrétní schvalované verze a edice. Nové kariéry přímo Gen II, dočasně uchovat důkazy Gen I. Po ověření logical-week.v2 pro nové nativní Tour, stávající včetně chybějícího pole v1 zachovat při Replay, Restore i Fork. Mechanismus otisků dle L9 je prozatímní. |
| R2 | [#2383](https://github.com/Jasmetk0/squash-tour-beta/pull/2383) · [cdff9eb79b5c517f6ecf9bdb442831cb73a2a246](https://github.com/Jasmetk0/squash-tour-beta/commit/cdff9eb79b5c517f6ecf9bdb442831cb73a2a246) · [Runbook](https://github.com/Jasmetk0/squash-tour-beta/blob/cdff9eb79b5c517f6ecf9bdb442831cb73a2a246/docs/coordination/INTEGRATION_RUNBOOK_2026_12_22.md#L1-L15) | Integrační postup k jinému základu. Implementace NOT YET AUDITED. Neuděluje C akceptaci. |
| R3 | [#2386](https://github.com/Jasmetk0/squash-tour-beta/pull/2386) · [624afd21b16f9e49d8d7bb0d870b6df7a357800e](https://github.com/Jasmetk0/squash-tour-beta/commit/624afd21b16f9e49d8d7bb0d870b6df7a357800e) · [rozsah](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L59-L77) · [vstup a ATP](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L238-L255) · [revize a historie](https://github.com/Jasmetk0/squash-tour-beta/blob/624afd21b16f9e49d8d7bb0d870b6df7a357800e/docs/coordination/INDEPENDENT_ARCHITECTURE_AUDIT_2026_12_22.md#L278-L299) | Podněty z jiných verzí, implementace NOT YET AUDITED. U, G01–05 a J rozlišují funkční části obou aplikací od neprokázaného úplného přechodu. |
| R4 | [#2389](https://github.com/Jasmetk0/squash-tour-beta/pull/2389) · [20560a34cb09146e6f880b583cd6fb0ed93ef836](https://github.com/Jasmetk0/squash-tour-beta/commit/20560a34cb09146e6f880b583cd6fb0ed93ef836) · [test](https://github.com/Jasmetk0/squash-tour-beta/blob/20560a34cb09146e6f880b583cd6fb0ed93ef836/tests/api/test_gen2_audit_pending_wal.py#L19-L47) · [kontrola C](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51286447412/job/158426530218) · [oprava W](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51286447412/job/158426530712) | IMPLEMENTED & VERIFIED pouze pro kontrolovaný Windows audit s pending WAL na W podle registru. Soubor a WAL zachovány. C měl shodný logický obsah, fyzicky se změnil. Oprava není přičtena C ani použita jako ověření všech Save. |

[L 29-L33](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/docs/coordination/GEN2_COORDINATION_CHECKPOINT_2026_12_22.md#L29-L33) zachycuje samostatné experimenty, [N 66](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L66) a §1/F dvě sportovní sezony C se 76 turnaji včetně Finals na sezonu, 10 516 zápasů. Následující Full Replay překročil 8 GiB. Starší případ s 80 edicemi [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_pre_alpha_fax_reference_preview_api.py#L10-L46) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_pre_alpha_fax_reference_preview_api.py#L10-L46) je jiný test s chybějícími body, zde pouze čtený. Žádný z těchto důkazů neověřuje dostupnost každého Runu v běžném Adminu.

### Přesné uzly a výsledek

V01–50 na B a zvlášť C, G01–07 jen C. Linux x64, Python 3.12.16, pytest 9.2.0. Na izolovaných kopiích po skupinách `PYTHONPATH=src:tests/api python -B -m pytest -p no:cacheprovider --tb=short --disable-warnings -v` s níže uvedenými uzly. V09 má dvě varianty, V13 čtyři. V38 omezen na jeden parametr. Všechny vybrané případy prošly, **54 na B, 61 na C**. Varování nebyla samostatně hodnocena. U a Q jsou vlastní sondy mimo tyto počty. Nepřičítám převzaté testy ani nový velký běh.

| Klíč | Test a přesný výběr | Definice |
|---|---|---|
| V01 | `tests/application/test_empty_run_creation.py::test_empty_run_is_a_durable_product_root_with_one_viewer_branch` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L56) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L56) |
| V02 | `tests/application/test_empty_run_creation.py::test_blank_name_is_rejected_without_writing_any_aggregate_member` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L168) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L168) |
| V03 | `tests/application/test_empty_run_creation.py::test_archived_run_still_reserves_its_display_name` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L184) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L184) |
| V04 | `tests/application/test_empty_run_creation.py::test_identity_conflict_rolls_back_the_complete_new_run` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L210) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L210) |
| V05 | `tests/application/test_empty_run_creation.py::test_late_draft_insert_failure_rolls_back_every_aggregate_member` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L241) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L241) |
| V06 | `tests/application/test_empty_run_creation.py::test_saved_revision_tampering_is_detected_before_state_is_returned` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L282) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L282) |
| V07 | `tests/application/test_empty_run_creation.py::test_persisted_calendar_is_locked_into_the_first_revision_and_legacy_payload_remains_unchanged` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_empty_run_creation.py#L543) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_empty_run_creation.py#L543) |
| V08 | `tests/api/test_simulation_api.py::test_create_empty_product_run_api_requires_only_a_unique_display_name` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_simulation_api.py#L160) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_simulation_api.py#L160) |
| V09 | `tests/api/test_run_calendar_creation_api.py::test_real_custom_calendar_create_save_fork_and_runtime_restart` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_calendar_creation_api.py#L32) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_calendar_creation_api.py#L32) |
| V10 | `tests/api/test_run_calendar_creation_api.py::test_pure_creation_preview_end_year_and_count_are_equivalent_without_writes` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_calendar_creation_api.py#L97) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_calendar_creation_api.py#L97) |
| V11 | `tests/api/test_run_calendar_creation_api.py::test_invalid_calendar_requests_never_silently_fall_back_or_create_a_run` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_calendar_creation_api.py#L121) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_calendar_creation_api.py#L121) |
| V12 | `tests/api/test_run_calendar_creation_api.py::test_name_only_creation_stays_default_fax_and_same_clock_is_supported` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_calendar_creation_api.py#L143) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_calendar_creation_api.py#L143) |
| V13 | `tests/domain/calendar/test_run_calendar.py::test_all_week_round_trips_and_season_boundary` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/calendar/test_run_calendar.py#L25) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/calendar/test_run_calendar.py#L25) |
| V14 | `tests/domain/calendar/test_run_calendar.py::test_fax_legacy_read_semantics_without_retagging_historical_payloads` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/calendar/test_run_calendar.py#L42) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/calendar/test_run_calendar.py#L42) |
| V15 | `tests/domain/calendar/test_run_calendar.py::test_explicit_defaults_and_metadata_round_trip` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/calendar/test_run_calendar.py#L55) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/calendar/test_run_calendar.py#L55) |
| V16 | `tests/domain/calendar/test_run_calendar.py::test_extension_only_changes_the_end_and_old_week_positions` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/calendar/test_run_calendar.py#L66) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/calendar/test_run_calendar.py#L66) |
| V17 | `tests/api/test_run_calendar_extension_commit_api.py::test_http_two_branches_review_save_history_retry_and_cold_restart` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_calendar_extension_commit_api.py#L32) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_calendar_extension_commit_api.py#L32) |
| V18 | `tests/api/test_run_calendar_extension_commit_api.py::test_http_late_branch_invalidates_old_review_and_is_not_dropped` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_calendar_extension_commit_api.py#L97) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_calendar_extension_commit_api.py#L97) |
| V19 | `tests/application/test_run_calendar_extension_commit.py::test_stale_review_and_dirty_draft_have_no_partial_effect` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_calendar_extension_commit.py#L86) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_calendar_extension_commit.py#L86) |
| V20 | `tests/application/test_run_calendar_extension_commit.py::test_injected_second_branch_failure_rolls_back_everything` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_calendar_extension_commit.py#L158) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_calendar_extension_commit.py#L158) |
| V21 | `tests/application/test_run_calendar_extension_commit.py::test_w80_completed_run_preserved_and_not_started` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_calendar_extension_commit.py#L197) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_calendar_extension_commit.py#L197) |
| V22 | `tests/application/test_run_calendar_extension_commit.py::test_historical_restore_and_fork_keep_old_revision_immutable` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_calendar_extension_commit.py#L222) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_calendar_extension_commit.py#L222) |
| V23 | `tests/application/test_run_calendar_extension_commit.py::test_pending_legacy_authoritative_command_blocks_even_without_server_task` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_calendar_extension_commit.py#L262) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_calendar_extension_commit.py#L262) |
| V24 | `tests/application/test_run_calendar_extension_preview.py::test_extension_preview_rejects_non_growth_and_historical_legacy` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/application/test_run_calendar_extension_preview.py#L51) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/application/test_run_calendar_extension_preview.py#L51) |
| V25 | `tests/api/test_match_test_lab_api.py::test_match_lab_api_runs_portable_batch_without_run_scope` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_match_test_lab_api.py#L60) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_match_test_lab_api.py#L60) |
| V26 | `tests/api/test_match_test_lab_api.py::test_match_lab_api_built_ins_and_new_test_session_are_isolated` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_match_test_lab_api.py#L112) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_match_test_lab_api.py#L112) |
| V27 | `tests/api/test_match_test_lab_api.py::test_match_lab_api_rejects_stale_session_mutation_and_run` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_match_test_lab_api.py#L177) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_match_test_lab_api.py#L177) |
| V28 | `tests/api/test_match_test_lab_api.py::test_match_lab_api_saved_revision_import_requires_reachable_validated_source` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_match_test_lab_api.py#L213) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_match_test_lab_api.py#L213) |
| V29 | `tests/api/test_player_test_lab_api.py::test_player_lab_api_lists_builtin_and_runs_shared_kernel_scenario` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_player_test_lab_api.py#L11) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_player_test_lab_api.py#L11) |
| V30 | `tests/api/test_tournament_test_lab_api.py::test_tournament_lab_api_lists_built_ins_and_inspects_without_run_scope` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_tournament_test_lab_api.py#L66) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_tournament_test_lab_api.py#L66) |
| V31 | `tests/api/test_tournament_test_lab_api.py::test_tournament_lab_api_persistent_test_session_roundtrip_and_stale_guard` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_tournament_test_lab_api.py#L152) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_tournament_test_lab_api.py#L152) |
| V32 | `tests/api/test_historical_lab_copies.py::test_historical_lab_native_copies_replay_isolation_and_restart` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_historical_lab_copies.py#L28) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_historical_lab_copies.py#L28) |
| V33 | `tests/api/test_historical_lab_copies.py::test_historical_import_rejects_rehashed_provenance_and_missing_dependency` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_historical_lab_copies.py#L212) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_historical_lab_copies.py#L212) |
| V34 | `tests/api/test_full_run_archive_api.py::test_full_archive_cold_roundtrip_saved_v2_includes_every_branch` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_full_run_archive_api.py#L57) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_full_run_archive_api.py#L57) |
| V35 | `tests/api/test_full_run_archive_api.py::test_full_export_rejects_new_branch_or_dirty_branch_without_affecting_branch_mode` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_full_run_archive_api.py#L137) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_full_run_archive_api.py#L137) |
| V36 | `tests/api/test_custom_run_archive_api.py::test_custom_archive_deduplicates_shared_history_and_cold_restores` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_custom_run_archive_api.py#L38) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_custom_run_archive_api.py#L38) |
| V37 | `tests/api/test_custom_run_archive_api.py::test_custom_export_binds_other_selected_head_and_rejects_foreign_ids` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_custom_run_archive_api.py#L96) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_custom_run_archive_api.py#L96) |
| V38 | `tests/api/test_native_final_week_closing.py::test_real_final_week_edition_closing_save_restart_and_extension[short-original]` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_native_final_week_closing.py#L56) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_native_final_week_closing.py#L56) |
| V39 | `tests/api/test_native_final_week_closing.py::test_real_two_editions_outgoing_best_one_counts_one_result_per_player` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_native_final_week_closing.py#L260) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_native_final_week_closing.py#L260) |
| V40 | `tests/domain/test_match_formats.py::test_override_requires_the_complete_atomic_format` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_match_formats.py#L18) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_match_formats.py#L18) |
| V41 | `tests/domain/test_match_formats.py::test_effective_format_uses_only_the_nearest_whole_override` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_match_formats.py#L23) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_match_formats.py#L23) |
| V42 | `tests/domain/test_match_formats.py::test_effective_format_falls_back_directly_to_official_bo5` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_match_formats.py#L37) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_match_formats.py#L37) |
| V43 | `tests/domain/test_match_formats.py::test_effective_format_snapshot_rejects_tampering` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_match_formats.py#L44) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_match_formats.py#L44) |
| V44 | `tests/domain/test_match_formats.py::test_invalid_override_scope_fails_closed` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/domain/test_match_formats.py#L53) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/domain/test_match_formats.py#L53) |
| V45 | `tests/api/test_run_branch_archive_boundaries.py::test_name_collision_and_identity_occupied_after_preview_invalidate_confirmation` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_branch_archive_boundaries.py#L233) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_branch_archive_boundaries.py#L233) |
| V46 | `tests/api/test_run_branch_archive_boundaries.py::test_actual_viewer_selection_saved_by_third_branch_is_a_required_dependency` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_branch_archive_boundaries.py#L455) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_branch_archive_boundaries.py#L455) |
| V47 | `tests/api/test_run_branch_archive_boundaries.py::test_unresolved_package_reference_survives_without_claiming_sporting_readiness` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_branch_archive_boundaries.py#L506) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_branch_archive_boundaries.py#L506) |
| V48 | `tests/api/test_admin_season_category_points_api.py::test_get_is_read_only_initialize_and_update_round_trip` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_season_category_points_api.py#L9) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_season_category_points_api.py#L9) |
| V49 | `tests/api/test_admin_season_category_points_api.py::test_invalid_update_is_controlled_and_atomic` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_season_category_points_api.py#L24) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_season_category_points_api.py#L24) |
| V50 | `tests/api/test_admin_season_category_points_api.py::test_long_labels_prefill_edited_previous_season_and_snapshot_target_season` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_season_category_points_api.py#L40) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_season_category_points_api.py#L40) |
| G01 | `tests/api/test_gen2_managed_calendar_plan.py::test_invalid_calendar_and_changed_confirmation_cannot_create_managed_run` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_calendar_plan.py#L9) |
| G02 | `tests/api/test_gen2_managed_calendar_plan.py::test_exact_reviewed_calendar_survives_managed_restart` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_calendar_plan.py#L25) |
| G03 | `tests/api/test_gen2_managed_opening_status.py::test_opening_status_is_read_only_scoped_and_contains_no_command_authority` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_opening_status.py#L7) |
| G04 | `tests/api/test_gen2_weekly_rng_v2.py::test_weekly_rng_default_is_review_bound_and_unknown_version_is_rejected` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_weekly_rng_v2.py#L529) |
| G05 | `tests/experiment_gen2/test_managed_registry.py::test_owned_native_file_and_exact_root_survive_registry_restart` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/experiment_gen2/test_managed_registry.py#L78) |
| G06 | `tests/experiment_gen2/test_managed_registry.py::test_name_reservation_exact_case_package_and_concurrent_retry` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/experiment_gen2/test_managed_registry.py#L119) |
| G07 | `tests/experiment_gen2/test_managed_registry.py::test_pending_before_publication_requires_exact_retry_or_cancel` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/experiment_gen2/test_managed_registry.py#L148) |

## Nálezy a doporučení

Vlastní návrhy jsou mimo požadavky a počty. Priority vyjadřují riziko v posuzované oblasti.

| Oblast | Důkaz, dopad a hranice | Neodsouhlasený návrh |
|---|---|---|
| ARCH · 0389–0480 | **FIND-03-001 · P1.** MA-03-0423, Q. Shodný explicitní vstup ztratí rozlišení původu. Pozdější nechtěná změna při aktualizaci rodiče je riziko, nikoli pozorovaný zápis. | **PROPOSAL-03-001** Ukládat režim odděleně od hodnoty a vázat jej k verzi zdroje. Přínos je přesný návrat na dědění, cena je verzování. Jak označit staré údaje bez důkazu úmyslu? |
| UX Admin · 0033–0168 | **FIND-03-002 · P2.** U a K, chybějí vnitřní mezní týdny náhledu. Uživatel nemá úplnou kontrolu intervalu před založením. J nabízí jiný rozsah voleb. | **PROPOSAL-03-002** Zobrazit obě hranice obou sezon i dostupnost plánování a simulace. Přibudou údaje v krátkém formuláři. Jak sloučit popis jediné sezony? |
| Správa Runu · 0169–0301 | **FIND-03-003 · P1.** L, soubor pro obnovu zachová identity a při kolizi se zastaví. Nelze jej považovat za nezávislou kopii. | **PROPOSAL-03-003** Odlišit v nabídkách kopii, obnovu souboru a odložení Runu. Ukázat zdroj, cílové ID a dopad na draft. Vyšší cena kontroly závislostí. Jak velký náhled zobrazit před potvrzením? |
| UX Viewer a Admin · 0302–0388 | **FIND-03-004 · P2.** MA-03-0334, U a S. Oba rychlé voliče ukázaly sedm Runů. Při změně Runu z detailu může zmizet kontext bez vysvětlení. | **PROPOSAL-03-004** Sdílet výběr aktuálního, oblíbených a nedávných, dostupnost počítat pro daný režim. Cena je stav preferencí. Jak vysvětlit neveřejný cíl bezpečně? |
| Dlouhodobý provoz · 0001–0032, 0271–0301 | **FIND-03-005 · P2.** Neomezený počet Runů s úplným seznamem v hlavičce není měřením škálování. Náklad úplného Replay z nočního běhu nelze přenést na obyčejné otevření. | **PROPOSAL-03-005** Odděleně sledovat přístup do katalogu, otevření revize, načtení historie a úplný Replay při zachování kompletní historie. Vyžaduje dlouhodobé vzorky. Jaký rozpočet pro jednotlivé operace schválit? |

**Meze tohoto vydání.** Otevřené zůstávají zejména vestavěné celé Runy, pokročilá kopie z draftu, změna kalendáře před startem, alternativní historie po dokončení, kompletní registr polí a časové locky. Stav NOT YET AUDITED není důkazem absence. Pokrytí celého produktu se z této kapitoly neodvozuje.

## Residual R03CAL/SCOPE/L/BUILT/LAB/COPY/ARCH/DONE · 23.12. 19:03 CET

**R03CAL/SCOPE:** stock [RunCalendarCreationForm](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/RunCalendarCreationForm.tsx#L77-L84) generic Earth·52 O1, no FIFA Earth bound explicit preset; source FIFA world.json does not specify W. P 0043, general W52 previously V13. Creation preview pure without Run [route](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/run_containers.py#L476-L478), after creation extension/readiness only (V17–24, §6). No edit of W/O/start in already populated prestart Run; hence no actual dependency/preflight/required changes preview for that edit (0080–82 N, mirrors 0079; not error in extension). Multieweek generic calendar range and source-bound same-season [CalendarImportReview](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_import_review.py#L61-L76) and C native Q/Main same-season validation #L181/193 in native_qmain, #2292 separate actual probes §13; B generic fixed 61 end guard not universal W52/W arbitrary. P 0100/101, do not overclaim tested on all formats and clock combinations. V47 preserves unresolved package reference, not actually running independently of irrelevant invalid data; §17 GS selected group may execute from same frozen slot independently but whole prerequisite matrix U/P, thus P 0164.

**R03L/BUILT:** V03 name reserved after direct DB archived flag, but not actual restore API; V45 conflicting import name rejected and existing list unchanged; P 0173/180. No built-in full product Run registry from GitHub, no dedicated Viewer/Admin navigation or explanatory copy/export flow for read-only built-in original (0183–85/187–89 N); actual read_only flag in generic repository [fork guard](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L3537-L3550), P 0186 without proving complete built-in mutation matrix. C ManagedRegistry create/list/open/recover/cancel is career store, not embedded repository Run. Versioned reference fixtures/World packages not full Run.

**R03LAB:** reuse V25–26 and §17 R17STEP; [MatchTestLabService.create_session](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/match_test_lab_service.py#L404-L455) copies builtin scenario with own session id, source ref/fingerprint, updates CAS controlled session isolated. Built-in read-only scenarios and actual MatchEngine quick tests without selected Run, not dedicated GitHub full Run (191–193 P; v69 source optional, global Lab actual separate). Can open new session from unchanged baseline; no exact reset existing session to source baseline command, P 0201. No need create new Run to validate current Match Engine.

**R03COPY/ARCH:** previous direct evidence L and V34/35/36/37/45/46, later §24 exact archive scope. [Actual archive API](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_run_archives.py#L74-L164) export/preview, export, import/preview and confirm preserve original IDs, reject collisions/dirty/stale; no new run_id copy action. N 231/32 (no independent Run copy propagation contract), P 233 explicit rejecting dirty state of export not 4-choice copy dialog. Full/export supports Saved source (235 P), not save-then-copy/current draft new Run/no source Save/cancel dialogue 236–239 N; full-copy default absent (241 N), V34 exact cold roundtrip active branches/history/checkpoints/settings subset P 242–246; archive excludes archived Branch and Task history, §24. Custom selects branches with required dependencies, content/omissions/size preview and rejects invalid combination (247,252–256 P via V36/37/46), not a new independent Run copy. No arbitrary history depth, checkpoints subset, settings/data group granular selection (248–251 N). Do not increase V from transport to copy. No engine archive/unarchive/delete workflow in router, only model lifecycle flag and name reservation, N 263–65. Stock B shared SQLite not single Run removal; C [ManagedRegistry](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/experiment_gen2/managed_registry.py#L333-L395) career private path+identity registry exists, but manually deleting file could leave catalog entry; P on C 266 physical per-Run storage not verified supported remove-one, N B. No deletion performed. Recommendation: dedicated clone with re-ID across owned graph, separate reviewed Saved vs draft source and complete dependencies, no overwrite original; leave archive/transport as is until actual product copy.

**R03DONE:** [repository branch fork](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/infrastructure/db/repositories.py#L3535-L3578) checks read-only, scoped lineage and revision, no obvious completed status rejection; V22 restores/forks across extension proving immutable historical revision, V38 actual completion and extension tested, not completed-Run historical fork and alternate sporting continuation in same run. P 284/285/292 (exact completed status scenario not proven; don't rerun full season; targeted short completed fork only if it becomes implementation issue).

## Residual R03NAV/POL/ISO/INH/HIER/FIELD · 23.12. 19:11 CET

**R03NAV:** [SavedBranchMap](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedBranchMap.tsx) B/C read-only lineage lanes with exact parent, Saved revision/checkpoint differentiation, unresolved/cycle/foreign-scope guard, local selection, Saved HEAD, depth indentation. [SavedRevisionHistoryPanel](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/SavedRevisionHistoryPanel.tsx#L473-L484) mounts in Branches page. I 0351 as map visible, not interactive timeline/zoom/time axis (latter future §7). Stock [RunsPage](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunsPage.tsx#L173-L203) direct Admin Home + branches + expand, no third viewer action; branch page [Open official Viewer](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AdminRunBranchesPage.tsx#L148) link rankings of same Run, no mutation. ViewerRankingsPage resolves selected public branch via context and validates before rendering. P 0353/54,371/72: actual scoped path, not universal direct action/transition contract. [ModeSwitcherRoutes](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/viewer/modeSwitcherRoutes.ts#L25-L68) maps entire viewer Run to Admin branches; legacy admin route only exact active identity or Viewer Runs, drops object/query/time (N 0373/74). [AdminRunSwitchTarget](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/navigation/adminRunSwitchTarget.ts#L1-L29) safe suffix, otherwise Home; no nearest-time computation or explicit explanation for discarded context, N 0377/86. P 0375/76/78/79/80/84 because partial safe mapping/guard and separate context exists, not complete nearest allowed parent route or publicly visible at given historical time (see §13 audience leaks on generic route, C native notice guard; §2 W2/4). Do not claim all mode switching is implemented merely because pointer nonmutating. Crosslink MA-02-0187–91 remaining U, retain their own scope for §2 later.

**R03POL/ISO:** B/C [CalendarRankingResult](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/calendar_official.py#L39-L57) supports explicit validity; default validity uses Run weeks. [Native calendar authority](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py#L305-L309) still binds selected legacy projection validity to calendar W, §18 actual generic per-Edition path and no broad policy editor, P 0393. PR policy absent (N 0397, §18). Scope guards and actual Saved branch identities/provenance exist via §7 V09/22 and selected package apply §4; post-fork sport config separate, C immutable root/receipt guard. P 0409–11, not proven general effective-week changes for every field. Multi-Branch explicit reviewed extension V17–23 atomic with per-branch heads, but calendar horizon global exception, not ordinary policy mutation across chosen branches; P 0412–14, no general multi-target policy operation. Do not equate safe all-branch calendar extension with bulk overwriting history.

**R03INH:** Q actual isolated HTTP 200 on explicit identical ranking/development policy produces identical fingerprint and inherited=true on both pins; [SeasonTransitionConfiguration](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/season_transition_configuration.py#L96-L111) computes inherited by fingerprint equality; Q not actual corruption of Saved history. §14 T14-1 predecessor materialized table, source edit leaves initialized successor unchanged. §18 next season Best N proposal copies prior effective, no future-plan propagation. P 0421/22/430: selected frozen/season materialization and preview exists, not generic live update of only inherited or protected identical-value overrides. N 0424–29 specific Restore Inheritance action/preview current→new/source/impacts and 0431 unchanged-override disclosure; no central Run override list filter linking season/category/series/edition (0432–37 N). ManualPlayerOverridesRegistry is source player generation dataset, not config registry. P 0438–41 because particular effective Match Format source markers and review blockers/advisories exist, explicit identical override still wrong (§3 Q) and general semantic orange/red exception incomplete (§18 10–18, §17 realism). Recommendation: field identity + explicit mode and source policy hash separate from equality, resolve once at lock, retain inherited parent edges for impact preview and only update unlocked dependent inherited. No changes to approved scope or weights.

**R03HIER/FIELD:** §4 R4H no stable Competition System → Tour → Category graph, §13 R13I/P no general stable series/plan materializer; source packages and Run copies real, Category×season registry exists globally and native finite source fixture; §14 actual source T14-1 and §18 policy inheritance. Thus generic hierarchy and field-specific registry absent (0442,0446–49,0454,0458–62 N), selected source/default/package/Run/season relationships and typed optional Tour exist partially (0443–45,0451/55 P). C [FAX second season fixture](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/fax_second_season.py#L46-L98) explicit Series and edition_plan_id, not universal plan authoring; B no that fixture (0450 N/P). [MatchFormat resolver](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/formats.py#L116-L164) correctly nearest round/phase/Edition fallback with provenance, explicitly special narrower §16 contract, hence P 0452/53/63 for smaller path not general hierarchy proof. CalendarEvent explicit point table and ranking disposition, legacy category season resolution; P 0466, I 0467 ranking authority uses tournament awards and explicit phase/stage, not a match-level point table (note T18-1 value validation gap, not new level). C fixture keeps prior event host/name and assigns explicit Series/Plan IDs, prior not generic derived Series sharing, B no such actual fixture; N/P 0468–71. Generic edition config source payload can carry name/host, C reviewed dates, but no universal effective source/inheritance lock, P 0472/73. SavedTourMatchDetailPage presentation playback speed local to read-only timer §17 R17STEP (I 0476; exact UI only). Actual source fingerprints, frozen match/tournament authorities and notice/lock boundaries partly protect locked state; no full field-by-field dependency live tracking before lock or detachable parent edge after (P 0477/78, not evidence that Saved history mutates).
All 464 recorded effective §3 B/C assessed, U0/0. N480 (8 previously fully inventoried chapters' denominator 2645 unchanged). No new MA/tests/V. Next §7.
