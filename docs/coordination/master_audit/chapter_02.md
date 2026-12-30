# §2 · Viewer a Admin mód

[Metodika](README.md) · [Index](chapter_index.md) · [Registr](source_registry.md) · [M 326-L408](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L326-L408) · 23. 12. 2026

**Inventarizováno N = 218, účinné E = 195.** Audit B 195/195, C 195/195 (R02, audit ≠ shoda). Ověřená shoda B 10/195, C 9/195. Celý text této kapitoly v90 včetně výjimek a otázek. Počet požadavků celého produktu zůstává neznámý.

| Stav | B | C |
|---|---:|---:|
| IMPLEMENTED & VERIFIED | 10 | 9 |
| IMPLEMENTED | 6 | 6 |
| PARTIAL | 145 | 150 |
| INCORRECT | 23 | 19 |
| NOT IMPLEMENTED | 11 | 11 |
| UNDECIDED | 23 | 23 |
| SUPERSEDED | 0 | 0 |
| NOT YET AUDITED | 0 | 0 |

B = buuk [fa4cd02dc5227768f75b3d12d3501a40ded30a68](https://github.com/Jasmetk0/squash-tour-beta/commit/fa4cd02dc5227768f75b3d12d3501a40ded30a68). C = kandidát [ae7f73098186bfb709db4db2ce9c1b5c27e51ef3](https://github.com/Jasmetk0/squash-tour-beta/commit/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3). M = řádky shodného Masteru. Každá položka platí pro produkt obecně, pokud v oddílu nebo řádku není užší vymezení. Příklady jsou kontrolní případy příslušného pravidla. Otevřené technické volby a provizorní směry jsou UNDECIDED. Přesun schválené funkce na později ji ponechává v E. Ø značí chybějící přímý důkaz nebo nepřiřazený PR. Nehodnocené PR jsou NOT YET AUDITED. Klíče V označují společné testy spuštěné zvlášť na B i C, G pouze C. Pokud je důkaz společný, každý pin stojí na vlastním běhu nebo vlastním čtení zdroje. Jednotlivá selhání nebo rozpory platí pro pojmenovanou cestu.

**Rozsah.** [§1](chapter_01.md#důkazy) MA-01-0025–0029 stanoví cíle obou prostředí. Tady posuzuji jejich provedení a hranice. [§7](chapter_07.md) MA-07-0048–0052 řeší výběr publikované větve a [§8](chapter_08.md) MA-08-0009–0016 odděluje Save od draftu. Odkazy na jejich testy níže nepřidávají další běhy. Nové důkazy nemění počty již vydaných kapitol.

**Jak číst závěry.** W1–W3 jsou lokální browser/API průchody, V a G jsou lokální testy, K, A, H, D, R označují čtené cesty a jejich meze. Původní Simulation Run, Product Run a samostatný Managed Gen II mají odlišné zdroje pravdy. Výsledek jednoho nepřenáším na jiný. U zákazu značí PARTIAL, že zákaz prokazatelně platil v části cest a ostatní nemají dostatečný důkaz. U cíle hodnoceného mimo první pre-alphu není odchylka sama o sobě překážkou jejího vydání. Další PR nedostávají zápočet ani v jednom sloupci.

## 2.1 · Dvě části jednoho produktu

Rozhodnuto [M 328-L337](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L328-L337). Značka PA vymezuje první pre-alphu. Dva průchody v66 viz [M 5610](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5610), aktuální rozsah navíc zahrnuje ATP dle [M 6407-L6415](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6407-L6415). PAQ-120/121 a PAQ-150 viz [M 6055-L6056](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6055-L6056), [M 6096](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6096). Výklad v66 v podmínkách ověřuji na dostupných cestách Adminu. Samotné vypuštění Vieweru z akceptace neprokazuje dokončení průchodů.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-02-0001 | 330 | Rozdělit jeden produkt na rozpoznatelný Viewer a Admin | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K W2 | Ø |
| MA-02-0002 | 330 | Oba režimy opřít o tatáž data Runu, s příslušným časem a publikací | PARTIAL | PARTIAL | W2 V01–08 §8 D | Ø |
| MA-02-0003 | 332 | Dát Vieweru podobu veřejného webu | PARTIAL | PARTIAL | K W1–2 | Ø |
| MA-02-0004 | 332 | Viewer jen pro čtení → podrobně 2.2 | PARTIAL | PARTIAL | W1–3 V01–08 | Ø |
| MA-02-0005 | 332 | Nabídnout několik samostatných fiktivních webů · MA-01-0028 | PARTIAL | PARTIAL | R02PA + K | Ø |
| MA-02-0006 | 332 | Jako hlavní současný web použít MSA Squash | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K W2 | Ø |
| MA-02-0007 | 333 | Admin generuje obsah | PARTIAL | PARTIAL | A V10–22 V29–32 §1/T1 | Ø |
| MA-02-0008 | 333 | Admin simuluje | PARTIAL | PARTIAL | A V10–22 V29–32 §1/T1 | Ø |
| MA-02-0009 | 333 | Admin upravuje data | PARTIAL | PARTIAL | A V10–22 V29–32 §1/T1 | Ø |
| MA-02-0010 | 333 | Admin spravuje svět v celém rozsahu | PARTIAL | PARTIAL | A V10–22 V29–32 §1/T1 | Ø |
| MA-02-0011 | 335 | Přípustné samostatné cesty pro oba režimy, bez povinného konkrétního prefixu | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K W2 | Ø |
| MA-02-0012 | 335 | Oddělit i obsah stránek nad rámec skrytí editace | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K W1–2 | Ø |
| MA-02-0013 | 337 | PA · provést FAX v Adminu | PARTIAL | PARTIAL | R02PA + A §1/G1,F V09 | Ø |
| MA-02-0014 | 337 | PA · zkontrolovat tam celý FAX | PARTIAL | PARTIAL | R02PA + A §1/G1,F V09 | Ø |
| MA-02-0015 | 337 | PA · provést prázdný Run se dvěma hráči v Adminu | PARTIAL | PARTIAL | R02PA + A §1/T1 | Ø |
| MA-02-0016 | 337 | PA · zkontrolovat tam jeho zápas a uložení | PARTIAL | PARTIAL | R02PA + A §1/T1 | Ø |
| MA-02-0017 | 337 | PA · provést později doplněný ATP průchod v Adminu | PARTIAL | PARTIAL | M6413 A V36–37 | Ø |
| MA-02-0018 | 337 | PA · zkontrolovat sportovní průchod ATP v Adminu | PARTIAL | PARTIAL | R02PA + M6413 A V36–37 | Ø |
| MA-02-0019 | 337 | PA · nepodmínit průchod samostatně funkčním Viewerem | PARTIAL | PARTIAL | K W2 A §1/T1 | Ø |
| MA-02-0020 | 337 | PA · nevyžadovat konkrétní stránky Vieweru | PARTIAL | PARTIAL | K W2 A §1/T1 | Ø |
| MA-02-0021 | 337 | PA · nevyžadovat mapování protějšků | PARTIAL | PARTIAL | K W2 A §1/T1 | Ø |
| MA-02-0022 | 337 | PA · nevyžadovat ovladač odhalení | PARTIAL | PARTIAL | K W2 A §1/T1 | Ø |
| MA-02-0023 | 337 | PA · nevyžadovat ovladač soukromí | PARTIAL | PARTIAL | K W2 A §1/T1 | Ø |
| MA-02-0024 | 337 | PA · zachovat dosavadní vrstvu Vieweru | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K W1–3 | Ø |
| MA-02-0025 | 337 | PA · ponechat oddělení režimů jako cíl | IMPLEMENTED | IMPLEMENTED | K M6322 | Ø |
| MA-02-0026 | 337 | PA · i existující veřejné údaje musí odpovídat skutečnosti | PARTIAL | PARTIAL | V03–08 W2 D | Ø |
| MA-02-0027 | 337 | PA · i existující Viewer dodržuje hranici zveřejnění | INCORRECT | PARTIAL | R W1–3 G01–05 | Ø |
| MA-02-0028 | 337 | PA · hráčská AI nedostane budoucí informace | PARTIAL | PARTIAL | R02PA + D | Ø |
| MA-02-0029 | 337 | První verzi Vieweru vztahovat k vydání vrstvy, bez automatického termínu PA | PARTIAL | PARTIAL | R02PA + M6055 K | Ø |

## 2.2 · Viewer

Rozhodnuto [M 339-L351](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L339-L351). Výčet zákazů rozvíjí MA-01-0027. Předmětem je chování ve Vieweru včetně požadavků na server. Vědomé otevření Adminu mění režim. Negativní HTTP sondy neověřují oprávnění všech klientů.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-02-0030 | 341,343 | Trvale omezit Viewer na čtení, včetně chybových stavů | PARTIAL | PARTIAL | W1–3 V01–08 D | Ø |
| MA-02-0031 | 345 | Nepovolit editaci | PARTIAL | PARTIAL | K W1–3 V01–08 §8 D | Ø |
| MA-02-0032 | 346 | Nespustit simulaci | PARTIAL | PARTIAL | K W1–3 V01–08 §8 D | Ø |
| MA-02-0033 | 347 | Neimportovat obsah | PARTIAL | PARTIAL | K W1–3 V01–08 §8 D | Ø |
| MA-02-0034 | 347 | Neregenerovat obsah | PARTIAL | PARTIAL | K W1–3 V01–08 §8 D | Ø |
| MA-02-0035 | 348 | Neměnit Run | PARTIAL | PARTIAL | K W1–3 V01–08 §8 D | Ø |
| MA-02-0036 | 348 | Neměnit branch | PARTIAL | PARTIAL | K W1–3 V01–08 §8 D | Ø |
| MA-02-0037 | 348 | Neměnit historii | PARTIAL | PARTIAL | K W1–3 V01–08 §8 D | Ø |
| MA-02-0038 | 349 | Neprovádět ani jiné Admin mutace | PARTIAL | PARTIAL | K W1–3 V01–08 §8 D | Ø |
| MA-02-0039 | 348 | Povolit prostou změnu zobrazovaného kontextu bez mutace světa | PARTIAL | PARTIAL | V05 W2 §7 D | Ø |
| MA-02-0040 | 351 | Chybějící data nikdy nedopočítat jako skutečnost | PARTIAL | PARTIAL | V04 V07 W2–3 D | Ø |
| MA-02-0041 | 351 | Nedostupné výsledky ponechat prázdné nebo je přiznat jako nedostupné | PARTIAL | PARTIAL | V06–07 D G04–05 | Ø |
| MA-02-0042 | 351 | Totéž pro ranking | PARTIAL | PARTIAL | V03–05 W2 | Ø |
| MA-02-0043 | 351 | Totéž pro H2H | PARTIAL | PARTIAL | W2–3 | Ø |
| MA-02-0044 | 351 | Totéž pro predikci | PARTIAL | PARTIAL | W2–3 | Ø |
| MA-02-0045 | 351 | Totéž pro rekord | PARTIAL | PARTIAL | W2 R | Ø |

## 2.3 · Admin

Cíle [M 353-L364](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L353-L364), invarianty [M 366-L368](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L366-L368), rozhodnutí v66 [M 370-L374](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L370-L374), Home [M 376](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L376). Pravidla M370 se týkají výjimky nebo zásahu do AI. Běžné povolené odhlášení, Wild Card či oprava zdraví samy o sobě tyto případy nedokládají. PAQ-119, 122–124 a 144 viz [M 6054-L6059](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6054-L6059), [M 6090](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6090).

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-02-0046 | 355,357 | Spravovat Runy | PARTIAL | PARTIAL | A H V09 V23–26 §7 | Ø |
| MA-02-0047 | 355,357 | Spravovat branche | PARTIAL | PARTIAL | A H V09 V23–26 §7 | Ø |
| MA-02-0048 | 355,357 | Spravovat checkpointy | PARTIAL | PARTIAL | A H V09 V23–26 §7 | Ø |
| MA-02-0049 | 358 | Spravovat místní World Packages | PARTIAL | PARTIAL | A V18–19 | Ø |
| MA-02-0050 | 358 | Spravovat místní Category Packages | PARTIAL | PARTIAL | A V36–37 | Ø |
| MA-02-0051 | 358 | Spravovat místní Series Packages | PARTIAL | PARTIAL | A V36–37 | Ø |
| MA-02-0052 | 358 | Spravovat místní Calendar Packages | PARTIAL | PARTIAL | A V36–37 | Ø |
| MA-02-0053 | 358 | Spravovat místní Setup Packages | PARTIAL | PARTIAL | A V36–37 | Ø |
| MA-02-0054 | 359 | Generovat hráče | PARTIAL | PARTIAL | A V16–17 | Ø |
| MA-02-0055 | 359 | Editovat hráče | PARTIAL | PARTIAL | A V16–17 | Ø |
| MA-02-0056 | 359 | Zamykat hráče | PARTIAL | PARTIAL | A V16–17 | Ø |
| MA-02-0057 | 359 | Regenerovat hráče | PARTIAL | PARTIAL | A V16–17 | Ø |
| MA-02-0058 | 360 | Připravovat sezony | PARTIAL | PARTIAL | A V29–30 | Ø |
| MA-02-0059 | 360 | Připravovat kalendáře | PARTIAL | PARTIAL | A V29–30 | Ø |
| MA-02-0060 | 361 | Spravovat turnaje | PARTIAL | PARTIAL | A V34–35 | Ø |
| MA-02-0061 | 361 | Spravovat kategorie | PARTIAL | PARTIAL | A V34–35 | Ø |
| MA-02-0062 | 361 | Spravovat přihlášky | PARTIAL | PARTIAL | A V20–22 G07 | Ø |
| MA-02-0063 | 361 | Spravovat kvalifikace | PARTIAL | PARTIAL | A V27–28 | Ø |
| MA-02-0064 | 361 | Spravovat losy | PARTIAL | PARTIAL | A V27–28 | Ø |
| MA-02-0065 | 362 | Simulovat v různých rozsazích | PARTIAL | PARTIAL | V31–32 §1/T1 A | Ø |
| MA-02-0066 | 363 | Ručně opravovat údaje | PARTIAL | PARTIAL | V10–17 A | Ø |
| MA-02-0067 | 363 | Přepsat budoucí vývoj | PARTIAL | PARTIAL | §7/0053–57 V20–22 A | Ø |
| MA-02-0068 | 364 | Importovat | PARTIAL | PARTIAL | V13–15 A | Ø |
| MA-02-0069 | 364 | Exportovat | PARTIAL | PARTIAL | V13–15 A | Ø |
| MA-02-0070 | 364 | Zajišťovat diagnostiku | PARTIAL | PARTIAL | V09 V20–21 V28 W2 | Ø |
| MA-02-0071 | 364 | Zajišťovat audit | PARTIAL | PARTIAL | V10 V17 V31 A | Ø |
| MA-02-0072 | 366 | Ručně zasáhnout do každého modelovaného pravidla | PARTIAL | PARTIAL | V27–28 A | Ø |
| MA-02-0073 | 366 | Ručně zasáhnout do každého modelovaného stavu | PARTIAL | PARTIAL | V10–12 V17 A | Ø |
| MA-02-0074 | 366 | Ručně přepsat každý autoritativní údaj | PARTIAL | PARTIAL | V10–12 V17 A | Ø |
| MA-02-0075 | 366 | Ručně změnit každé rozhodnutí hráčské AI | NOT IMPLEMENTED | NOT IMPLEMENTED | R02OVR + A | Ø |
| MA-02-0076 | 366 | Zásah omezit na vybraný Run | PARTIAL | PARTIAL | V10–12 V21 V28 | Ø |
| MA-02-0077 | 366 | Dodržet vybranou branch | PARTIAL | PARTIAL | V10–12 V21 V28 | Ø |
| MA-02-0078 | 366 | Dodržet časový bod | PARTIAL | PARTIAL | V10–12 V21 V28 | Ø |
| MA-02-0079 | 366 | Uchovat původ Manual nebo Manual Override | PARTIAL | PARTIAL | V17 A | Ø |
| MA-02-0080 | 366 | Dohledat zásah v Audit Logu | PARTIAL | PARTIAL | V10 V17 V31 A | Ø |
| MA-02-0081 | 366 | Neotevírat znovu oprávnění přepsat podporovanou hodnotu u každého dalšího systému | PARTIAL | PARTIAL | R02OVR + M366 | Ø |
| MA-02-0082 | 366 | Konkrétní workflow zásahů jednotlivých systémů | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0083 | 366 | Konkrétní UI zásahů | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0084 | 368 | Povolit vědomou odchylku od sportovního pravidla | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0085 | 368 | Povolit odchylku od sezonního pravidla | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0086 | 368 | Výjimku zřetelně označit | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0087 | 368 | Výjimku před provedením potvrdit | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0088 | 368 | Neuložit technicky nemožný stav | PARTIAL | PARTIAL | V11–12 V15 V21 V28 V32 | Ø |
| MA-02-0089 | 368 | Neuložit poškozený stav | PARTIAL | PARTIAL | V11–12 V15 V21 V28 V32 | Ø |
| MA-02-0090 | 368 | Nepřipustit dva autoritativní vítěze téhož zápasu | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0091 | 368 | Nepřipustit odkaz na chybějícího hráče | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0092 | 368 | Ukázat celý rozsah nutných souvisejících změn | PARTIAL | PARTIAL | V10 V19 A G07 | Ø |
| MA-02-0093 | 368 | Zapsat celý Manual Override atomicky | PARTIAL | PARTIAL | V10–12 V15 A | Ø |
| MA-02-0094 | 370 | Výslovně změnit rozhodnutí AI | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0095 | 370 | Vědomě udělit sportovní výjimku | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0096 | 370 | Vědomě udělit policy výjimku | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0097 | 370 | Umožnit např. pozdní přihlášku | NOT IMPLEMENTED | NOT IMPLEMENTED | R02OVR + A | Ø |
| MA-02-0098 | 370 | Zobrazit varování o mimořádnosti | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0099 | 370 | Vysvětlit příčinu | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0100 | 370 | Vysvětlit dopady | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0101 | 370 | Nabídnout možné řešení | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0102 | 370 | Vyžádat explicitní souhlas | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0103 | 370 | Zaznamenat důvod výjimky | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0104 | 370 | Zachovat její auditní původ | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0105 | 370 | Bezpečnou výjimku signalizovat oranžově | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0106 | 370 | Neproveditelnou navazující operaci blokovat červeně | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0107 | 370 | Stejně blokovat operaci ohrožující integritu | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0108 | 370 | Omezit blokaci právě na dotčenou operaci | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0109 | 370 | Prověřit návaznost přihlášek | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0110 | 370 | Prověřit návaznost fieldu | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0111 | 370 | Prověřit návaznost losu | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0112 | 370 | Prověřit návaznost zápasů | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0113 | 370 | Prověřit návaznost rankingu | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0114 | 370 | Nevytvořit napůl platný zápis výjimky | PARTIAL | PARTIAL | R02OVR + A | Ø |
| MA-02-0115 | 372 | Při mimořádně nepravděpodobném zásahu nabídnout také návrat ke vhodnému staršímu uloženému bodu | NOT IMPLEMENTED | NOT IMPLEMENTED | R02CAND + A §7 | Ø |
| MA-02-0116 | 372 | Umožnit zkoušet přirozenou cestu AI k žádanému rozhodnutí | NOT IMPLEMENTED | NOT IMPLEMENTED | R02CAND + A §7 | Ø |
| MA-02-0117 | 372 | Uvést původní bod | PARTIAL | PARTIAL | R02CAND + A §7 | Ø |
| MA-02-0118 | 372 | Popsat případné změny | PARTIAL | PARTIAL | R02CAND + A §7 | Ø |
| MA-02-0119 | 372 | Popsat nejistotu | NOT IMPLEMENTED | NOT IMPLEMENTED | R02CAND + A §7 | Ø |
| MA-02-0120 | 372 | Popsat přirozenost | NOT IMPLEMENTED | NOT IMPLEMENTED | R02CAND + A §7 | Ø |
| MA-02-0121 | 372 | Uvést možné dopady | PARTIAL | PARTIAL | R02CAND + A §7 | Ø |
| MA-02-0122 | 372 | Hledat v oddělené kandidátní větvi | NOT IMPLEMENTED | NOT IMPLEMENTED | R02CAND + A §7 | Ø |
| MA-02-0123 | 372 | Při hledání neměnit originál | PARTIAL | PARTIAL | R02CAND + A §7 | Ø |
| MA-02-0124 | 372 | Přijmout kandidáta jako autoritativní jen explicitní volbou | PARTIAL | PARTIAL | R02CAND + A §7 | Ø |
| MA-02-0125 | 372 | Nezaručit existenci přirozené cesty | PARTIAL | PARTIAL | R02CAND + A §7 | Ø |
| MA-02-0126 | 372 | Nezaměnit Match Reconstruction za rekonstrukci všech rozhodnutí AI | PARTIAL | PARTIAL | R02CAND + A §7 | Ø |
| MA-02-0127 | 372 | Práh mimořádné nepravděpodobnosti | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0128 | 372 | Metoda měření | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0129 | 372 | Algoritmus hledání | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0130 | 374 | PA · vybrat libovolný existující týden simulace | PARTIAL | PARTIAL | H V23–26 G06 | Ø |
| MA-02-0131 | 374 | PA · volbu vázat na vybraný Run | PARTIAL | PARTIAL | H V23–26 G06 | Ø |
| MA-02-0132 | 374 | PA · volbu vázat na vybranou branch | PARTIAL | PARTIAL | H V23–26 G06 | Ø |
| MA-02-0133 | 374 | PA · zahrnout minulé týdny | PARTIAL | PARTIAL | H V23–26 G06 | Ø |
| MA-02-0134 | 374 | PA · prohlížet dobový stav světa | PARTIAL | PARTIAL | H V23–26 | Ø |
| MA-02-0135 | 374 | PA · prohlížet tehdejší hráče | PARTIAL | PARTIAL | R02HIST + H G06 | Ø |
| MA-02-0136 | 374 | PA · prohlížet tehdejší soutěže | PARTIAL | PARTIAL | R02HIST + H G06 | Ø |
| MA-02-0137 | 374 | PA · prohlížet tehdejší výsledky | PARTIAL | PARTIAL | R02HIST + H G06 | Ø |
| MA-02-0138 | 374 | PA · prohlížet tehdejší losy | PARTIAL | PARTIAL | R02HIST + H V27 | Ø |
| MA-02-0139 | 374 | PA · prohlížet tehdejší rankingy | PARTIAL | PARTIAL | R02HIST + H G06 | Ø |
| MA-02-0140 | 374 | PA · prohlížet tehdejší historii | PARTIAL | PARTIAL | H V23 §1/T3 G06 | Ø |
| MA-02-0141 | 374 | PA · zpřístupnit Replay z daného týdne | PARTIAL | PARTIAL | R02HIST + H V33 §1/T1 G06 | Ø |
| MA-02-0142 | 374 | PA · prohlížet příslušný interní audit | PARTIAL | PARTIAL | R02HIST + H V33 §1/T1 G06 | Ø |
| MA-02-0143 | 374 | PA · samotná volba týdne nemění přítomnost | PARTIAL | PARTIAL | H V23–26 G06 | Ø |
| MA-02-0144 | 374 | PA · samotná volba týdne nemění historii | PARTIAL | PARTIAL | H V23–26 G06 | Ø |
| MA-02-0145 | 374 | PA · číst z časově příslušného stavu či snapshotu | PARTIAL | PARTIAL | H V23–26 V33 G06 | Ø |
| MA-02-0146 | 374 | PA · nenahrazovat minulost dnešní hodnotou | PARTIAL | PARTIAL | H V23–26 V33 G06 | Ø |
| MA-02-0147 | 374 | PA · nevymýšlet neuložené údaje | PARTIAL | PARTIAL | H V23–26 V33 G06 | Ø |
| MA-02-0148 | 374 | Přesný katalog obrazovek PAQ-119/124/144 | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0149 | 374 | Přesný katalog polí PAQ-119/124/144 | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0150 | 376 | Nazvat Runový vstup Home a vyhnout se názvu Dashboard | IMPLEMENTED | IMPLEMENTED | K H | Ø |
| MA-02-0151 | 376 | Umístit jej na vrchol souhrnu zvoleného Runu | PARTIAL | PARTIAL | H V09 W2 | Ø |
| MA-02-0152 | 376 | Ukázat souhrn vybrané branche | PARTIAL | PARTIAL | H V09 W2 | Ø |
| MA-02-0153 | 376 | Vést běžný vstup do Runu přes jeho Home | IMPLEMENTED | IMPLEMENTED | K H | Ø |
| MA-02-0154 | 376 | Oddělit tento vstup od globálního landing page | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | H W2 | Ø |
| MA-02-0155 | 376 | Zachovat specializované stránky | IMPLEMENTED | IMPLEMENTED | K H | Ø |
| MA-02-0156 | 376 | Ukázat přehled Runu | PARTIAL | PARTIAL | H W2 V09 | Ø |
| MA-02-0157 | 376 | Postupně ukázat i náhledy hlavních oblastí | PARTIAL | PARTIAL | H W2 V09 | Ø |
| MA-02-0158 | 376 | Řízení simulace soustředit hlavně do Simulation | IMPLEMENTED | IMPLEMENTED | K H | Ø |
| MA-02-0159 | 376 | Zbývající detailní skladba Home po schválených blocích §27.17 · M5845 | UNDECIDED | UNDECIDED | M | Ø |

## 2.4 · Kontextové přepínání Viewer ↔ Admin

Rozhodnutí a pozdější možnost [M 378-L392](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L378-L392), přesnost a pořadí náhradních cílů [M 5007-L5009](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5007-L5009). Řádky o přepínači měří **cílový** kontrakt. V první pre-alphě je jeden Admin bez přepínače schválený dle [M 6322](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L6322) a PAQ-121. INCORRECT v rozboru W2 popisuje odchylku dostupného přechodu. Nepřístupný opačný přechod nemá domýšlený výsledek. M386 je jeden kontrolní scénář rozložený na jednotlivé souřadnice.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-02-0160 | 380 | Zachovat co nejpřesnější dostupný kontext | INCORRECT | INCORRECT | K W2 | Ø |
| MA-02-0161 | 382 | Aktivní přepínač na všech stránkách Vieweru s Runem | PARTIAL | INCORRECT | K W2 D | Ø |
| MA-02-0162 | 382 | Aktivní přepínač na všech stránkách Adminu s Runem | INCORRECT | INCORRECT | K W2 | Ø |
| MA-02-0163 | 382 | Používat jedno hlavní okno aplikace | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K W2 | Ø |
| MA-02-0164 | 382 | Standardní přepnutí zůstane v témže okně bez povinného dalšího okna | PARTIAL | PARTIAL | K W2 | Ø |
| MA-02-0165 | 384 | Bez aktivního Runu nepovažovat globální Admin za stránku s platným Viewer protějškem | IMPLEMENTED | IMPLEMENTED | K | Ø |
| MA-02-0166 | 384 | Zachovat na ní viditelnou volbu Viewer | INCORRECT | INCORRECT | K W2 | Ø |
| MA-02-0167 | 384 | Zobrazit ji v neaktivním stavu | INCORRECT | INCORRECT | K W2 | Ø |
| MA-02-0168 | 384 | Vysvětlit „Nejdříve otevři Run“ | INCORRECT | INCORRECT | K W2 | Ø |
| MA-02-0169 | 384 | Při přechodu bez Runu nepoužít potichu naposledy otevřený Run | PARTIAL | PARTIAL | R02MODE + K W2 | Ø |
| MA-02-0170 | 384 | Vést z globálního scope přes Runs a konkrétní volbu Runu | PARTIAL | PARTIAL | K W2 | Ø |
| MA-02-0171 | 384 | Nabídnout u něj Otevřít ve Vieweru | INCORRECT | INCORRECT | K W2 | Ø |
| MA-02-0172 | 386 | Viewer → Admin zachová konkrétní Run v cestě /viewer/runs/... | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K W2 | Ø |
| MA-02-0173 | 386 | Viewer → Admin převezme branch | INCORRECT | INCORRECT | K | Ø |
| MA-02-0174 | 386 | Viewer → Admin převezme sezonu | INCORRECT | INCORRECT | K | Ø |
| MA-02-0175 | 386 | Viewer → Admin převezme turnaj | INCORRECT | INCORRECT | K | Ø |
| MA-02-0176 | 386 | Viewer → Admin převezme kolo | INCORRECT | INCORRECT | K | Ø |
| MA-02-0177 | 386 | Viewer → Admin převezme zápas | INCORRECT | INCORRECT | K | Ø |
| MA-02-0178 | 386 | Viewer → Admin otevře stránku téhož konkrétního objektu | INCORRECT | INCORRECT | K W2 | Ø |
| MA-02-0179 | 386 | Admin → Viewer zachová Run | PARTIAL | PARTIAL | R02MODE + K W2 | Ø |
| MA-02-0180 | 386 | Admin → Viewer použije příslušnou Viewer Branch dle M390 | PARTIAL | PARTIAL | R02MODE + K W2 | Ø |
| MA-02-0181 | 386 | Admin → Viewer zachová sezonu | INCORRECT | INCORRECT | R02MODE + K W2 | Ø |
| MA-02-0182 | 386 | Admin → Viewer zachová turnaj | INCORRECT | INCORRECT | R02MODE + K W2 | Ø |
| MA-02-0183 | 386 | Admin → Viewer zachová kolo | INCORRECT | INCORRECT | R02MODE + K W2 | Ø |
| MA-02-0184 | 386 | Admin → Viewer zachová zápas | INCORRECT | INCORRECT | R02MODE + K W2 | Ø |
| MA-02-0185 | 386 | Admin → Viewer otevře týž konkrétní objekt | INCORRECT | INCORRECT | R02MODE + K W2 | Ø |
| MA-02-0186 | 388 | Existuje-li přesný protějšek, neskončit na obecném hubu | INCORRECT | INCORRECT | K W2 W4 | Ø |
| MA-02-0187 | 390 | Běžné přepnutí z Adminu nikdy samo nemění Viewer Branch | PARTIAL | PARTIAL | R02MODE + K §7 | Ø |
| MA-02-0188 | 390 | Z jiné Admin branche hledat objekt na stávající Viewer Branch | NOT IMPLEMENTED | NOT IMPLEMENTED | R02MODE + K §7 | Ø |
| MA-02-0189 | 390 | Na stávající Viewer Branch hledat také odpovídající week | NOT IMPLEMENTED | NOT IMPLEMENTED | R02MODE + K §7 | Ø |
| MA-02-0190 | 390 | Při chybějícím protějšku zvolit nejbližší smysluplný cíl | PARTIAL | PARTIAL | R02MODE + K §7 | Ø |
| MA-02-0191 | 390 | Náhradní cíl vysvětlit | NOT IMPLEMENTED | NOT IMPLEMENTED | R02MODE + K §7 | Ø |
| MA-02-0192 | 390 | Určovat zobrazovanou branch oddělenou výslovnou akcí Adminu | IMPLEMENTED & VERIFIED | PARTIAL | §7/0048–52 §8/0009–16 | Ø |
| MA-02-0193 | 392 | Pozdější možnost druhého okna Vieweru | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0194 | 392 | Souběžné sledování posledního Save při simulaci jako příklad užití | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0195 | 392 | Přesná synchronizace oken | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0196 | 392 | Ovládání druhého okna | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0197 | 392 | Nevyžadovat druhé okno v základním workflow | IMPLEMENTED & VERIFIED | IMPLEMENTED & VERIFIED | K W2 | Ø |

## 2.5 · Zobrazování skrytých informací

Rozhodnutí, cíl a otevřené příklady [M 394-L408](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L394-L408). Oddělení herního ratingu od vnitřního potvrzuje [M 3872-L3874](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L3872-L3874). Názvy a rozsah příkladů zůstávají otevřené dle [M 5846](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/SQUASH_ENGINE_MASTER_VISION.md#L5846). Závazný výchozí stav posuzuji samostatně.

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-02-0198 | 396 | Ve výchozím Vieweru skrýt interní informace | INCORRECT | PARTIAL | R W1–3 G01–03 | Ø |
| MA-02-0199 | 396 | Skrýt skutečný potenciál | PARTIAL | PARTIAL | R W1 G02–03 | Ø |
| MA-02-0200 | 396 | Skrýt skutečné OVR | INCORRECT | PARTIAL | R W1–2 G01–03 | Ø |
| MA-02-0201 | 396 | Skrýt detailní schopnosti | INCORRECT | PARTIAL | R W3 G02 | Ø |
| MA-02-0202 | 398 | Globálním ovladačem v navbaru či jinde měnit rozsah odhalení | NOT IMPLEMENTED | NOT IMPLEMENTED | R02PUB + K R | Ø |
| MA-02-0203 | 400 | Vždy začínat se skrytými interními údaji nezávisle na názvu režimu | INCORRECT | PARTIAL | R W1–3 | Ø |
| MA-02-0204 | 400 | Pracovní stupeň Public | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0205 | 401 | Pracovní stupeň Ratings | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0206 | 401 | V něm případně odhalit OVR | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0207 | 401 | V něm případně odhalit atributy | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0208 | 402 | Pracovní stupeň Full Reveal | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0209 | 402 | V něm případně odhalit pravý potenciál | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0210 | 402 | V něm případně odhalit další interní hodnoty | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0211 | 404 | Přesné názvy úrovní | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0212 | 404 | Přesný obsah každé úrovně | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0213 | 406 | Výslovně přeskočeno 5. 8. 2026, příklady nepovažovat za schválené režimy | UNDECIDED | UNDECIDED | M | Ø |
| MA-02-0214 | 408 | Ani při reveal nevydávat interní zdravotní pravdu bez oddělení za veřejnou | PARTIAL | PARTIAL | R02PUB + R | Ø |
| MA-02-0215 | 408 | Viewer pracuje jen s veřejným či odhadovaným zdravím | PARTIAL | PARTIAL | R02PUB + R W1 | Ø |
| MA-02-0216 | 408 | Autoritativní zdravotní stav zpřístupnit Adminu | PARTIAL | PARTIAL | A V10–12 | Ø |
| MA-02-0217 | 408 | Zachovat významový rozdíl skutečného a veřejného zdraví | PARTIAL | PARTIAL | R02PUB + R A | Ø |
| MA-02-0218 | 408 | Konkrétní zdravotní debug/reveal UX | UNDECIDED | UNDECIDED | M | Ø |

## Důkazy

### W1–W4 · skutečný prohlížeč a HTTP

23. 12. lokálně na oddělených exportech B a C. Vite 6.4.6, Playwright, dočasný headless Chromium 140.0.7339.0 z balíčku `@sparticuz/chromium`, 1400 × 960, FastAPI, lokální SQLite. Výchozí Chromium se nepodařilo spustit. Pro W1 na B byl při volání launch dodán pouze jiný executable_path, na C přepínač `--chromium-executable`. Bez úprav zdrojů. Uvedená shoda SQL je porovnání obsahu přes `_dump` před a po, ne binární kontrola WAL. Žádný GitHub run pro W1–W4. U vlastních sond uvádím vstupy a výstupy pro zopakování.

**W1 · seznam prošel B i C.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/acceptance/viewer_saved_public_roster_browser.py#L53-L223) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/acceptance/viewer_saved_public_roster_browser.py#L54-L230). Uložit dva hráče v Product Runu, nastavit `beta_engine:viewer_active_product_run_id` na jeho ID, otevřít `/viewer/players`. EN i CS zobrazily oba. Vždy pouze GET vůči API po přípravě, beze změny SQL a bez chyby stránky. V testu postupně podvrženy `potential_ovr`, forma, ostrost a dlouhodobá únava i při hodnotě 0, tři neplatné varianty vstupu na Tour a nakonec potenciál 199. Varování místo tabulky. Po opravě odpovědi fungoval explicitní Retry read (GET). Test B přímo očekává celočíselné OVR, jeho úspěch proto odhaluje nesoulad s M396.

**W2 · navigace.** Vlastní sonda na SQLite backup W1, nový kontext, aktivní Product Run, EN, povolen pouze lokální frontend a API. OpenAPI hlavní aplikace uvádí pod `/viewer/` výhradně GET (B 20 cest, C 21). Mimo browser poslat POST s `{}` na `/viewer/runs/{run}/players` a `…/countries`, čtyřikrát 405. V každém browseru 23 API požadavků do přechodu a celkem 56 včetně Adminu, vše GET, žádná chyba stránky, shodné SQL. Toto není test autentizace ani důkaz nemožnosti volat jinou cestu mimo Viewer.

| Vstup postupně | B | C |
|---|---|---|
| `/viewer/players` + přímý GET zemí | P1 CZE 141 a P2 EGY 142. Průměr i maximum pro každou jednočlennou zemi odpovídají. | Obě OVR i agregáty null, v tabulce dvě pomlčky. |
| `/viewer/rankings` | Chybějící ranking component, bez náhradního pořadí. | Totéž. |
| `/viewer/records` | Šablona uvádí Viewer context 2004/05 W10 vedle Runu ze S0 W1. | Totéž. Doložena dvojznačnost času, nikoli vymyšlený rekord. |
| `/viewer/predictions` a `/viewer/h2h` | Neaktivní náhled bez dat. | Pro vybraný týden nedostupný seznam, bez kurzu či skóre. |
| `/viewer/runs/{run}/players/P1/career`, kliknout Admin / Engine | Jedno okno, `/admin/runs/{run}/branches`. | Totéž, bez hráče, weeku a vysvětlení. |
| `/admin/runs/{run}` | Vybraná Timeline 1, Present, čistá volba Viewer Branch, neustavená pozice, 50 sezon a 61 týdnů. | Totéž. Čistota se výslovně netýká ostatních draftů. |
| `/admin/runs` a `/admin` | Runs a Squash Engine Home, stejně jako u Run Home bez ovladače Viewer. | Totéž. |

**W3 · dvě různé implementace porovnání.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/acceptance/viewer_exact_player_compare_browser.py#L161-L196) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/acceptance/viewer_exact_player_compare_browser.py#L64-L101) a [C · odeslání](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/acceptance/viewer_exact_player_compare_browser.py#L171-L185). Ani jednomu původnímu scénáři nepřiděluji úspěch. B zobrazil pár, potom vypršelo čekání na GET neexistujícího hráče na L193. C prošel přípravou včetně odmítnutí staré revize a chybějícího Runu, ale tlačítko na L180 zůstalo neaktivní. Při opakování se po fill neudržela změna ID. Příčina mezi prostředím a UI nerozlišena.

Nezávisle otevřít na kopiích jejich dat `/viewer/players/compare?playerA=…&playerB=…`. B · aktivní legacy Simulation Run se 68 hráči, `CCC-00005` a `AAA-00019`. GET `/runs/{run}/players/{id}`, Power Rating 76 a 68, technika 73 a 68, pohyb, fyzické a mentální schopnosti. C · Saved Product Run 64 hráčů W1, `P-2000-BOG-0001` a `P-2000-HUN-0004`. GET `…/public-comparison-players?expected_saved_revision_id=…`. Věk 23 a 45, rozdíl −22, výslovně nedostupné schopnosti. Na obou pinech změnit B v URL na `definitely-not-a-real-player`, výsledkem je alert a žádný pár. Bez mutačních požadavků, chyb stránky či změny SQL. Předmětem je přesná URL, ne dokončení formuláře. Nejde o srovnání stejných populací.

**W4 · existující protějšek a odolnost klienta.** Čerstvá kopie W1, přímo `/admin/runs/{run}/people/P1` a poté profil z W2. Oba zobrazí Initial One, CZE, stejný Run, jedna větev. Admin ukazuje Saved Player Profile, chybějící oficiální ranking. Viewer ukazuje S0 W1, Power Rating na B 141, na C pomlčku. Samostatně v Playwright zachytit GET `/viewer/runs/{run}/players`, do reálné odpovědi vložit pouze `players[0].current_ovr = 199` a vrátit HTTP 200. Na `/viewer/players` oba klienti ukázali 199 bez výstrahy. Na pin 14 požadavků z browseru, jen GET, shoda SQL. U C jde výlučně o syntetické porušení vstupního kontraktu, žádný důkaz úniku této hodnoty z jeho serveru.

### Výklad a meze důkazů

**K · režimy a směrování.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/Layout.tsx#L14-L40) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/Layout.tsx#L14-L40), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/navigation/appShellMode.ts#L24-L34) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/navigation/appShellMode.ts#L24-L34), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/App.tsx#L191-L220) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/App.tsx#L194-L223), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/App.tsx#L239-L306) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/App.tsx#L242-L309). MSA má vlastní stránky a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/ViewerTopbar.tsx#L78-L114) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/ViewerTopbar.tsx#L78-L114) s hledáním a časem. Admin má vlastní navigaci a kontext. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AppShellHeader.tsx#L18-L45) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AppShellHeader.tsx#L18-L45) vykreslí přepínač jen mimo Admin. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/ModeSwitcher.tsx#L11-L25) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/ModeSwitcher.tsx#L11-L25) používá NavLink v okně. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/viewer/modeSwitcherRoutes.ts#L22-L82) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/viewer/modeSwitcherRoutes.ts#L22-L82) převádí *každý* `/viewer/runs/<id>/…` na branches pouze dle ID. Žádný vstup pro branch, sezonu, kolo či zápas, stejný výsledek pro dvě různé podstránky. Globální players vede na globální Admin players. Skrytá pravidla pro opačný směr v helperu nejsou dostupným tlačítkem. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunsPage.tsx#L146-L201) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunsPage.tsx#L146-L201) má příznak zobrazení a cíle do Adminu. V této navigaci není doložen vstup do druhého fiktivního webu ani globální změna odhalení. Rozsah vyhledávání neuzavírá všechny alternativy.

**R · data a skrytí.** B [mapování](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_people_read_model.py#L171-L179) a [země](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_people_read_model.py#L204-L230) přebírají interní hodnotu. C [router](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/viewer_people.py#L118-L156) před vrácením používá [hráče](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_people_read_model.py#L48-L109) a [země](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_people_read_model.py#L135-L184) s omezeným výčtem polí. Na obou [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/people/viewerPlayerDirectory.ts#L61-L78) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/people/viewerPlayerDirectory.ts#L61-L78) připouští číslo OVR, [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/people/ViewerPlayersPage.tsx#L235-L255) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/people/ViewerPlayersPage.tsx#L235-L255) nabízí řazení a vykreslení, [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/ViewerRunPlayersCountriesPage.tsx#L548-L598) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/ViewerRunPlayersCountriesPage.tsx#L548-L598) profil. B [detail](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/explore/ViewerPlayerComparePage.tsx#L99-L145) a [atributy](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/viewer/explore/viewerComparisonRender.tsx#L68-L79) proti C [kontrola revize a null](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/explore/ViewerPublicComparisonPage.tsx#L128-L159) a [výsledek](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/viewer/explore/ViewerPublicComparisonPage.tsx#L267-L280). G01 zachová skrytí OVR přes restart, stará revize 409 bez hráčů, chybějící 422, SQL stejné. G02–03 nepustí dodatečná interní pole ani text interní chyby přes tři cesty (404/409). Odmítnutí únavy ve W1 nedokazuje veřejnou vrstvu diagnóz. Pro dvojí čas W2 viz [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/viewer/ViewerContext.tsx#L17-L54) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/viewer/ViewerContext.tsx#L17-L54) s výchozím týdnem 10 a pevným limitem 61 a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/viewer/ViewerShellPage.tsx#L13-L33) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/viewer/ViewerShellPage.tsx#L13-L33). Chybí kontrola změny Runu při již uloženém čase.

**D · co se publikuje.** V01–02 ověřují Saved kontext nezávislý na živé pozici. V03–05 odlišují současný, budoucí a historický ranking, při nekonzistenci 409. V06–08 vydají výsledek jen z uložené rankingové komponenty (jinak 404) a kalendář z uložených balíčků. Nezkoušejí rozhodování AI. C odděluje [nativní vstupy](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/browserRoutes.ts#L4-L25) od obecného App. [Šest GET](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_admin.py#L300-L337) omezuje profily a odmítá vadné volby 422. [_saved_view](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/gen2_managed_viewer.py#L194-L234) váže historii. [Stránka](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedViewerEntries.tsx#L341-L368), [log 51193126299/158117026201](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51193126299/job/158117026201), [scénář](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/scripts/gen2-managed-viewer-entries-browser.mjs#L23-L158) a [§1/G2](chapter_01.md#důkazy) dokládají zvláštní vstup přes Published entries v `/admin/gen2` a jen GET na současných i historických stránkách. §1/G2 navíc pokrývá 404/422/405 a otisky SQLite i WAL. Viz též §8/G5. G04–05 zachovají skutečnou nulu a nevytvoří ji z nedoloženého skóre. Žádná z těchto kontrol nezaručuje veřejnou bezpečnost všech obecných cest.


**A · Admin a ruční změny.** V10–12 · změna zranění přes preview, commit s důvodem, přesné opakování, Save s čistým draftem. Neplatný rozsah, vznik v budoucím týdnu, cizí kalendář nebo staré potvrzení selžou bez změny výpisu. Souběh zapíše jednou, výjimka po zápisu potvrzení se vrátí zpět. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/PlayerHealthAdminPanel.tsx#L540-L581) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/PlayerHealthAdminPanel.tsx#L540-L581) vyžaduje přezkoumání, před/po, zvlášť souhlas se zásahem a Save. Klikání ani dostupnost kompletního Audit Logu neověřena. V13–15 · globální CRUD ručních hráčských přepisů, filtr, export a zkušební i skutečný import. Neplatná země, duplicita a vadné hodnoty zanechají právě původní položku. V16–17 · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/AdminPlayersPage.tsx#L65-L107) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/AdminPlayersPage.tsx#L65-L107), 24 hráčů v náhledu, zámek přežije regeneraci, vlastní hráč `manual` a `manual_override`, změna schopnosti v auditu. Tato globální práce neprokazuje ruční založení dvou hráčů v prázdném Runu. §1/T1 je kalendářní zápas, §1/F interní benchmark FAX. Ani §1/G1 s Admin API nedokládá oba uživatelské scénáře.

V18–19 · Run Package a výběr World položek přes konkrétní rozdíl, potvrzení, konflikt, Save a restart. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/PackagesHomePage.tsx#L80-L124) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/PackagesHomePage.tsx#L80-L124) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/packageCatalog.ts#L10-L30) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/packageCatalog.ts#L10-L30) mají obecný registr světů a zvlášť historické zdroje. V36–37 · v existujícím Runu 11 Category a 164 Series jako Setup, v kalendářní variantě navíc 2 444 kalendářních entit a sportovní profily. Náhled nepřidal stav, nepovolený prázdný výběr 409, opakované potvrzení kalendáře již aplikováno, po Save a restartu položky přetrvají. Jde o referenční zdroje 1990–2026 v kódu. Nevypovídá to o schválení edic, cílových datech ATP, importu při založení ani odehrání osmi Grand Slamů.

V20–22 · odhlášení před losem, pole ze čtyř na tři a jedno volno. Konflikt rozsahu či změny po losu 409. Náhradní WC pro PROSPECT přes preview a opakování. V27–28 · generovaný los a oddělená konfigurace oken kvalifikace a hlavní části, opakování shodné. Konflikt otisku, rozsahu či chybějící konfigurace 409, příliš málo oken 422. V29–30 · sezona 2000/01, dvě akce, dry run bez uložení, před zápisem vyžadována inicializace bodů. V31–32 · další kolo, opakování zachová stejný checkpoint a jediný záznam, změněný důvod 409, vynucená chyba persistence 500 se shodným snapshotem. V34–35 · dvakrát stejná neprázdná odpověď `read_only_foundation`. Pokrývá prohlížení, editace kategorií a turnajů tím prokázána není.

C · [odhlášení](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedPreDrawWithdrawal.tsx#L19-L62), [C 236-L260](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedTourCareer.tsx#L236-L260), [C 430-L442](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedTourCareer.tsx#L430-L442) vyžadují výběr a důvod, kontrolu preview a explicitní Execute do draftu. G07 doložil změnu hlavní části i kvalifikace před losem, neměnnost původního stavu při preview, nástup náhradníků podle zmrazeného pořadí, shodu při opakování, šest zápasů a absenci odhlášených mezi oceněnými. Výběr důvodu je zde jiný údaj než pevný `audit_reason` příkazu. Přesné opakování operace není rozhodnutím hráčské AI.

**Hranice A.** V API a UI obou stromů prověřeny také alternativy přes pozdní vstup, výjimku z politiky, změnu rozhodnutí, naturalness, counterfactual a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/api/routers/admin_authoritative_simulation.py#L843-L909) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/api/routers/admin_authoritative_simulation.py#L843-L909) pro Match Reconstruction. Zpracování zápasu a [historický Fork](chapter_07.md) MA-07-0053–0057 samy neukazují hledání přirozené varianty AI. Chybí důkaz celé výjimky od uzávěrky po ranking, včetně záměrného pokusu uložit druhého vítěze či neexistujícího hráče. Obecný neúspěch při hledání jedné cesty nepřevádím na NOT IMPLEMENTED.

**H · Home a čas.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/navigation/adminNavigation.ts#L7-L53) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/navigation/adminNavigation.ts#L7-L53), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AdminNavigation.tsx#L37-L59) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AdminNavigation.tsx#L37-L59) a K vedou z Runs do `/admin/runs/:runId` pod Home. Nadpis stránky používá název Runu. Simulation má samostatnou stránku. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunPage.tsx#L364-L407) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunPage.tsx#L364-L407) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/RunPage.tsx#L535-L568) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/RunPage.tsx#L535-L568) oddělují současnost od historických lokátorů, přidávají historii simulace, revize a checkpointy. V09 izoluje změnu připravenosti po uložení draftu mezi větvemi.

[B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AdminTimeControl.tsx#L5-L24) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AdminTimeControl.tsx#L5-L24), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/admin/AdminTimeContext.tsx#L41-L99) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/admin/AdminTimeContext.tsx#L41-L99) mění lokální výběr checkpointu ve zvolené větvi. Při změně Runu či branche výběr ruší. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/admin/historicalAdminTimeRoutes.ts#L1-L8) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/admin/historicalAdminTimeRoutes.ts#L1-L8) a [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/HistoricalAdminTimeBoundary.tsx#L7-L26) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/HistoricalAdminTimeBoundary.tsx#L7-L26) omezují historické stránky na Home, simulaci, kalendář, week a událost. V23–26 · sezona 2005 bez změny Runu, branche, stavu i checkpointu, cizí identity 404, chybějící, poškozený nebo cizí obsah 409, platná větev jen pro čtení přístupná. V33 změnil uložený seed, Replay i kurzor 400 a soubor zůstal bajtově shodný se stavem po zásahu. Jde o ochranu zdroje, ne důkaz historického Replay v UI.

C · [výběr revize](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedSavedHistory.tsx#L42-L71) a [sportovní historie](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/gen2/ManagedSavedSport.tsx#L95-L194). G06 porovnává W1 a W5, všech 16 pořadí po stránkách, edici a 9 zápasů, vítěze a výměny včetně pokračování po 50, body a příspěvky, Fork, paralelní čtení a restart s neuloženým W6. Neexistující dřívější výsledek 409, opakované ID 422. Hlava uložení zůstala původní a draft na W6. Přítomnost revize ani seznam výměn nedokládají volbu každého existujícího týdne a krokování Replay oběma směry.

### Přesné lokální testy

Linux x64, Python 3.12.16, pytest 9.2, izolované zdroje, dočasné soubory a databáze. Spouštěno po skupinách přes `PYTHONPATH=src:tests/api python -B -m pytest -p no:cacheprovider --tb=short --disable-warnings -v` s uvedenými uzly. V01–37 prošly na obou pinech, V25 má čtyři varianty. V19 v první izolaci neměl adresář `config/world_packages/real_world`, po doplnění z odpovídajícího pinu samostatně prošel na obou. G01–07 pouze C, G03 šest variant a G05 tři. Úspěšných unikátních případů **40 na B a 54 na C** včetně parametrizací. Varování pytest bez samostatného hodnocení. Bez plošného CI a bez nové kariérní simulace.

| Klíč | Přesný uzel pytest | Definice |
|---|---|---|
| V01 | `tests/api/test_viewer_official_run_context_api.py::test_viewer_context_resolves_canonical_saved_head_without_legacy_and_is_pure` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_official_run_context_api.py#L53) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_official_run_context_api.py#L53) |
| V02 | `tests/api/test_viewer_official_run_context_api.py::test_viewer_context_ignores_live_branch_position` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_official_run_context_api.py#L76) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_official_run_context_api.py#L76) |
| V03 | `tests/api/test_viewer_official_ranking_api.py::test_viewer_current_ranking_uses_public_world_head_and_ignores_future_publication` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_official_ranking_api.py#L49) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_official_ranking_api.py#L49) |
| V04 | `tests/api/test_viewer_official_ranking_api.py::test_viewer_current_ranking_does_not_fallback_to_incoherent_live_publication` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_official_ranking_api.py#L138) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_official_ranking_api.py#L138) |
| V05 | `tests/api/test_viewer_official_ranking_api.py::test_viewer_ranking_history_lists_only_public_branch_publications_and_detail_is_historical` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_official_ranking_api.py#L176) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_official_ranking_api.py#L176) |
| V06 | `tests/api/test_viewer_tournament_result_api.py::test_viewer_tournament_result_is_published_only_from_saved_ranking_component` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_tournament_result_api.py#L29) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_tournament_result_api.py#L29) |
| V07 | `tests/api/test_viewer_tournament_result_api.py::test_viewer_tournament_result_returns_not_found_when_saved_branch_has_no_result` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_tournament_result_api.py#L119) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_tournament_result_api.py#L119) |
| V08 | `tests/api/test_viewer_calendar_api.py::test_viewer_calendar_is_published_only_from_saved_run_package_state` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_viewer_calendar_api.py#L51) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_calendar_api.py#L51) |
| V09 | `tests/api/test_run_home_readiness_api.py::test_real_http_readiness_tracks_explicit_draft_save_without_leaking_across_branches` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_home_readiness_api.py#L74) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_home_readiness_api.py#L74) |
| V10 | `tests/api/test_admin_player_health_api.py::test_admin_health_http_preview_commit_retry_and_save` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_player_health_api.py#L78) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_player_health_api.py#L78) |
| V11 | `tests/api/test_calendar_health_edit.py::test_reject_invalid_scope_time_and_stale_proofs_without_writes` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_health_edit.py#L268) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_health_edit.py#L268) |
| V12 | `tests/api/test_calendar_health_edit.py::test_concurrent_commit_once_and_rollback_after_receipt_flush` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_calendar_health_edit.py#L345) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_calendar_health_edit.py#L345) |
| V13 | `tests/api/test_manual_player_overrides_api.py::test_manual_overrides_crud_and_filters` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_manual_player_overrides_api.py#L92) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_manual_player_overrides_api.py#L92) |
| V14 | `tests/api/test_manual_player_overrides_api.py::test_manual_overrides_export_import_and_dry_run_flow` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_manual_player_overrides_api.py#L289) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_manual_player_overrides_api.py#L289) |
| V15 | `tests/api/test_manual_player_overrides_api.py::test_manual_overrides_import_validation_and_no_partial_writes` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_manual_player_overrides_api.py#L349) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_manual_player_overrides_api.py#L349) |
| V16 | `tests/api/test_admin_initial_player_pool_api.py::test_generate_preview_dry_run_and_lock_workflow` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_initial_player_pool_api.py#L94) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_initial_player_pool_api.py#L94) |
| V17 | `tests/api/test_admin_initial_player_pool_api.py::test_custom_update_and_audit_api_workflow` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_initial_player_pool_api.py#L228) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_initial_player_pool_api.py#L228) |
| V18 | `tests/api/test_run_package_api.py::test_run_package_http_preview_confirm_conflict_save_and_reopen` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_run_package_api.py#L22) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_run_package_api.py#L22) |
| V19 | `tests/api/test_selective_world_package_api.py::test_selected_world_items_exact_diff_no_implicit_changes_and_saved_restart` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_selective_world_package_api.py#L12) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_selective_world_package_api.py#L12) |
| V20 | `tests/api/test_admin_tournament_entry_fields_api.py::test_canonical_entry_field_warning_tracks_post_withdrawal_underfill` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_tournament_entry_fields_api.py#L429) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_tournament_entry_fields_api.py#L429) |
| V21 | `tests/api/test_admin_tournament_entry_fields_api.py::test_canonical_entry_field_http_rejects_stale_scope_and_post_draw_mutation` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_tournament_entry_fields_api.py#L586) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_tournament_entry_fields_api.py#L586) |
| V22 | `tests/api/test_admin_tournament_wild_cards_api.py::test_canonical_wc_preview_commit_and_exact_retry_over_http` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_tournament_wild_cards_api.py#L212) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_tournament_wild_cards_api.py#L212) |
| V23 | `tests/api/test_admin_historical_season_state_api.py::test_historical_season_state_is_typed_read_only_and_identity_scoped` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_historical_season_state_api.py#L16) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_historical_season_state_api.py#L16) |
| V24 | `tests/api/test_admin_historical_season_state_api.py::test_historical_season_state_fails_closed_without_canonical_state` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_historical_season_state_api.py#L35) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_historical_season_state_api.py#L35) |
| V25 | `tests/api/test_admin_historical_season_state_api.py::test_historical_season_state_fails_closed_for_invalid_checkpoint_content` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_historical_season_state_api.py#L54) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_historical_season_state_api.py#L54) |
| V26 | `tests/api/test_admin_historical_season_state_api.py::test_valid_historical_season_state_reads_on_read_only_branch_and_is_exactly_scoped` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_historical_season_state_api.py#L77) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_historical_season_state_api.py#L77) |
| V27 | `tests/api/test_admin_tournament_draw_process_api.py::test_canonical_draw_process_configuration_over_http` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_tournament_draw_process_api.py#L85) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_tournament_draw_process_api.py#L85) |
| V28 | `tests/api/test_admin_tournament_draw_process_api.py::test_canonical_draw_process_configuration_fails_closed` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_tournament_draw_process_api.py#L153) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_tournament_draw_process_api.py#L153) |
| V29 | `tests/api/test_admin_season_calendar_api.py::test_post_dry_run_and_persist_calendar` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_season_calendar_api.py#L103) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_season_calendar_api.py#L103) |
| V30 | `tests/api/test_admin_season_calendar_api.py::test_persisted_build_requires_explicit_points_initialization_without_mutation` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_season_calendar_api.py#L123) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_season_calendar_api.py#L123) |
| V31 | `tests/api/test_admin_branch_next_round_api.py::test_admin_branch_next_round_success_replay_and_conflicts` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_branch_next_round_api.py#L47) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_branch_next_round_api.py#L47) |
| V32 | `tests/api/test_admin_branch_next_round_api.py::test_admin_branch_next_round_internal_failure_rolls_back` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_branch_next_round_api.py#L123) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_branch_next_round_api.py#L123) |
| V33 | `tests/api/test_admin_matches_api.py::test_replay_rejects_tampered_stored_snapshot_over_http` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_matches_api.py#L151) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_matches_api.py#L151) |
| V34 | `tests/api/test_admin_categories_api.py::test_admin_categories_response` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_categories_api.py#L6) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_categories_api.py#L6) |
| V35 | `tests/api/test_admin_tournaments_api.py::test_admin_tournaments_response` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_admin_tournaments_api.py#L6) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_admin_tournaments_api.py#L6) |
| V36 | `tests/api/test_atp_reference_run_packages.py::test_atp_reference_http_atomic_preview_apply_save_restore` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_atp_reference_run_packages.py#L58) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_atp_reference_run_packages.py#L58) |
| V37 | `tests/api/test_atp_reference_calendar_run_packages.py::test_source_calendar_preview_confirm_save_reopen_and_idempotence` | [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/tests/api/test_atp_reference_calendar_run_packages.py#L69) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_atp_reference_calendar_run_packages.py#L69) |
| G01 | `tests/api/test_viewer_public_comparison_roster_api.py::test_bound_comparison_roster_withholds_ovr_and_rejects_stale_actual_saved_revision` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_public_comparison_roster_api.py#L19) |
| G02 | `tests/api/test_viewer_public_comparison_roster_api.py::test_public_comparison_wire_ignores_future_internal_roster_and_player_fields` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_public_comparison_roster_api.py#L133) |
| G03 | `tests/api/test_viewer_public_comparison_roster_api.py::test_public_people_errors_do_not_echo_internal_saved_values` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_viewer_public_comparison_roster_api.py#L243) |
| G04 | `tests/api/test_gen2_managed_viewer_score_guard.py::test_two_actual_player_totals_including_a_recorded_zero_are_preserved` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_viewer_score_guard.py#L11) |
| G05 | `tests/api/test_gen2_managed_viewer_score_guard.py::test_unverified_score_is_never_translated_to_a_public_zero` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_viewer_score_guard.py#L17) |
| G06 | `tests/api/test_gen2_managed_sport_history.py::test_managed_sport_history_pages_are_revision_bound_even_during_draft` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_managed_sport_history.py#L35) |
| G07 | `tests/api/test_gen2_auto_pre_draw_withdrawal.py::test_actual_pre_draw_withdrawal_promotes_frozen_reserve_and_replays` | [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/api/test_gen2_auto_pre_draw_withdrawal.py#L22) |

## Nálezy a další důkaz

- **FIND-02-001 · P1 · 0027, 0198–0201, 0203.** B v běžném Vieweru zpřístupňuje interní OVR i přes jednu zemi a jednotlivé atributy v legacy porovnání. Důkaz R, W1–4. C odstraňuje hodnoty z testovaných odpovědí. Zbývá projít další veřejné detaily, vyhledávání a výstupy po změně větve. W4 navíc ukazuje odlišnou obranu adresáře a porovnání na C.
- **FIND-02-002 · P2 pro první vydání Vieweru · 0160–0197.** W2 a W4 dokazují ztrátu dosažitelného objektu. Pouhá shoda Runu vrací uživatele do správy větví. C navíc načítá nativní stránku D mimo sdílenou hlavičku. Pro opačný směr ověřit po zpřístupnění přepínače zejména jinou větev, neveřejný zápas a týden chybějící v cíli.
- **FIND-02-003 · P2 · 0130–0147.** H rozlišuje bezpečné čtení uloženého bodu od úplné časové navigace. Historický Home záměrně ukazuje jen lokátory. Prověřit týden mezi dvěma Save a týden se dvěma checkpointy, potom přechod k hráči, losu a Replay se stejnou identitou.
- **FIND-02-004 · P2 · 0050–0053.** [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/pages/admin/PackagesHomePage.tsx#L115-L121) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/pages/admin/PackagesHomePage.tsx#L115-L121) říká, že datovány jsou 2025 a 2026 a starší čekají. V37 úspěšně vyžaduje v témže zdrojovém katalogu `dated_years` 1990–2026 a prázdné `undated_years`. Text ztěžuje posouzení dostupnosti. Datování samo neurčuje schválení ani hratelnost.

## Kvalita a návrhy mimo počty

Každý PROPOSAL je námět k rozhodnutí, bez schválení nebo změny sportovních pravidel.

| Oblast a ID | Pozorování | Návrh, přínos, cena a otázka |
|---|---|---|
| ARCH · 0030–0045, 0198–0218 | Shodné GET v síti neřeší obsah. W4 ukazuje mezeru při změně kontraktu. | **PROPOSAL-02-001** Zavést jednotnou kontrolu veřejných polí včetně agregátů, odkazu a chyby. Zabrání záměně interního a veřejného OVR, vyžádá si migraci klientů. Odmítnout celý výsledek, nebo pouze sporné pole? |
| UX Admin · 0046–0129 | V10 a G07 ukazují různé typy důvodů a potvrzení. Viz také [§8](chapter_08.md) MA-08-0021–0022 a 0047–0053. | **PROPOSAL-02-002** Ukázat vedle sebe změnu, navazující dopady, důvod člověka a cíl zápisu do draftu či Save. Omezí omyly, prodlouží rutinní práci. Které opravy potřebují rozbalený dopad hned? |
| UX Viewer · 0160–0203 | W2 zaměnitelný čas, W3 neuzavřený formulář, W4 existující detail. | **PROPOSAL-02-003** Náhled cíle s názvem větve, týdnem a důvodem náhrady. Snazší orientace za cenu dalšího čtení. Jak označit nepublikovaný cíl bez prozrazení skrytého objektu? |
| Dlouhodobý provoz · 0130–0159 | G06 má malý vzorek. [§1/F](chapter_01.md#důkazy) a [N 66](https://github.com/Jasmetk0/squash-tour-beta/blob/bb75d533845bf3863c2318c6d0d444701c3a9203/docs/coordination/GEN2_OVERNIGHT_RESULTS_2026_12_23.md#L66) oddělují 10 516 zápasů na C od nedokončeného následného Full Replay bez kotvy (8 199,96 MiB překročilo limit 8 GiB). Není to měření času Vieweru ani všech kariér. | **PROPOSAL-02-004** Sledovat první stránku, přechod do dávné revize, změnu větve i souběh se Save na trvalé historii bez mazání. Odhalí drahá čtení, vyžádá si uložené kontrolní vzorky. Které časy načtení a paměť jsou přijatelné? |

**Zbývající důkaz.** Prioritou jsou skutečný průchod výjimkou po uzávěrce s ověřením rollbacku všech pěti vazeb, chování AI bez budoucích informací, přirozená alternativa mimo originál a oddělený veřejný zdravotní stav. Zopakovat W3 na standardním desktopovém Chromium se sledováním změny vstupu a přepnutí Runu. U obecné a nativní cesty vždy evidovat zvlášť zvolenou větev, uloženou revizi, historický týden a výsledky po restartu.

## R02 · Došetření všech zbývajících pravidel Viewer/Admin

**R02PA.** Scope v66/v75, ordinary Admin musí umožnit FAX a empty two-player plus doplněný D01 ATP; first Viewer edition není first pre-alpha. K/W1–4 a §23 mají konkrétní MSA + rozdělené cesty, další samostatné veřejné weby jen dílčí (0005 P); zachování kódu Viewer a nezávislost plné simulace na jeho pokrytí je správný směr, ne doklad kompletních release gates. §1 T1/T2 a C G3 skutečné dva hráče/zápas/Save, ale HTTP/narrow routes a separate Managed shell nelze vydávat za obyčejný Admin UI průchod, P oba 0015/16. §1 G1/F a §31.41 plný FAX 25/50 a ATP 27 seasons distinct, aktuální C 2 internal sport seasons a failed long Replay memory guard. Native profile catalog G1 nenabízí D06 fixture, ATP package bindings/rights/approval a W52 actual play nedokončeny (§4, current #2398 geometry a #2399 integration separate). P 0013/14/18 za skutečné dílčí schopnosti, ne completed or validated career. §11 R11AI/G actual turn-pro perception, explicit unknown Financial Level, opaque engine truth boundary/forecast necertifikována; 0028 P, nepřipisovat futuro leak z pouhého použití historického score. 0029 P pro zachovaný oddělený release scope a actual route boundaries; ne otevřený nový termín Vieweru.

**R02OVR.** A actual V10–12 transactional Admin health edit, V13–17 manual pool/CSV, V27–28 exact scoped source, §15 R15EDIT frozen replacement preview + commit with 409/422, R15A Manual next-slot entry portfolio (C) a §13 D09 typed draft repair. To dokládá meaningful narrow scope/approval/reason/impact/atomicity, nikoliv právo kdykoliv přepsat každé AI rozhodnutí v každém sportovním systému: 0075 N pro obecné rozhraní, 0094 P pro jednotlivou explicitní authored entry volbu a jiné narrower commands (not whole AI intervention). M366 nevyžaduje znovu schvalovat právo Admina, ale skutečné supported values/action per subsystem jsou dnes fragmentované; P 0081. M368/370 sport/policy výjimka na obecnou příčinu, audit a související entity není všeobecná authority, jednotlivé overrides s explicitním review jsou P. §16 T16-2 generic format override vs native default guard a §15 timing checks; běžná pozdní přihláška po cutoff zcela chybí jako explicitní reviewed late exception, N 0097, ne zaměňovat posunutí policy před notice. D09 scope a §25 readiness typed missing/invalid/unresolved optional, V10–12 actual guard bez write, stale/fingerprint errors v AP/G1, §4 T04-1 unresolved dependency nebyla vidět v preview, T13-4 legacy bad date+empty Ranked points validation clean. P pro výstrahy, reason/impact/options/consent/provenance, red/orange scope a komplexní návaznost, ne tvrzení že jsou skutečně pokryty všechny affected entry/field/draw/match/rank relationships. 
[MatchResult B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/matches/models.py#L205-L239) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/matches/models.py#L205-L239) konkrétně validuje set winner/loser odlišné v actual pair, counted_sets odpovídají sets_won, match winner/loser rozdílní patří pair, completed winner vyhrál potřebný počet sets. §16 native input receipt plus T16-1/2 rozlišení typed result a native acceptance; §17 T17-3 reconstruction constraints mohou obsahovat rozpor ale nepřijímají jej jako match. V10–12 a §3/4 foreign identity/ref guards, jeden známý dependency preview gap. P 0090/91 pro konkrétní integrity checks a chybějící full exception graph, žádný nový pokus o duplicitního vítěze nebo claim actual Saved corruption. 0114 P pro atomicity narrow actual commands, ne celé hypotetické sportovní výjimky.

**R02CAND.** §7 R07PAST/HARD/CAND a §17 R17RCN: Restore/Fork explicitní vybraný zdroj, immutable origin, Save boundaries a candidate review v isolated match reconstruction, případně nepovede. P pro origin/změny/impact/explicit volbu a safety, ale ne obecný naturalness workflow: N automatická nabídka staršího vhodného bodu na nepravděpodobný zásah, isolated candidate Branch search všech AI rozhodnutí (not same as single-match replay), nejistota/naturalness estimate. Same origin not mutated v konkrétním isolated match test, ne universální search integrity. 0124 explicitní Fork/Save samy o sobě nejsou candidate promotion authority. 0125 P omezený candidate search s honest no-match, 0126 P jednotlivá Match Reconstruction je explicitně omezený match model bez širší AI reconstruction, ne hotová ochranná mechanika choice panelu. M372 precise threshold/model otevřený; nevymýšlet nový statistický limit. 
**R02HIST.** H/V23–26 a C G06 skutečně W1/W5 native exact Saved rankings/event/nine matches/rally detail, restart a silent readonly, ne celý libovolný week; V33 corrupted seed Replay odmítnut 400, ne průkaz historical player/tournament Replay UI. B historical navigation limited Home/Simulation/calendar/week/edition; §27 R27WORLD historical roster explicit unavailable, §21 canonical Q/MD and Unranked mismatch, §10/11 history typed profile incomplete. P pro 0135–39/141/142 na chybějících pinech: available source subset/guard, ne kompletní historical view. C dříve P zachovány. D07 neztratit skutečné rally logy, společný exact Saved source; pravdivě unavailable při mezeře.

**R02MODE.** W2 actual Viewer→Admin lands branches and loses player/time, Admin header in both [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/components/AppShellHeader.tsx#L26-L45) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/components/AppShellHeader.tsx#L26-L45) deliberately has no ModeSwitcher in Admin (v75 deferred). Target helper [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/web/src/viewer/modeSwitcherRoutes.ts#L22-L82) · [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/web/src/viewer/modeSwitcherRoutes.ts#L22-L82) /admin/runs/:id/branches → viewerRankingsPath(productRunId), generic legacy path only exact active legacy ID and active product mapping else /viewer/runs, global /admin → viewerHomePath. ModeSwitcher NavLink no mutation. P Run/Viewer Branch lookup (source guard in §7 and D), no explicit preservation of current branch because read authority should use configured Viewer Branch, P 187 ordinary navigation observed no writes. 0169 P fallback /viewer/runs on generic unmatched path, PA no Admin mode switch but global fallback viewer home may use active context; not all cases proven. 0181–85 INC as helper doesn't include season/round/match/object and loses context, even though reverse UI not rendered PA. No explicit search for same object/week on configured Viewer Branch, N 188/189, fallback rankings/list P for safety not nearest exact contextual object; N 191 missing explanation. Cross-link §3 R03NAV. These are future full Viewer target, don't suggest enabling disabled v75 mode control to meet PA.

**R02PUB.** R/W1–4 documented specific internal OVR exposure B (real), C suppression on tested roster and comparison, W4 synthetic intercepted response accepted 199 on both, no proof C server leak. §10/11 actual health records and typed provenance, public roster fields deliberately exclude them in tested routes; no actual public health announcement/estimated projection with source time or universal separate truth/reveal modes (R11H). N 0202 global Reveal not implemented (future, v66). P 0214/15/17 for meaningful separation known health truth via Admin H/A and no explicit public truth in checked routes, not comprehensive historical confidentiality nor tested Reveal. §9 prospect test failed 409 before asserting privacy and did not verify leak or safe-pass. Do not equate revealing generic internal number with authorized health public fact.

**All original atomized chapters now assessed:** §2 195/195 E both, V10/9 unchanged. No new tests, no new IDs. Together original 8/36 = 2 961 IDs, 2 645 E assessed each, 267/225 Verified, not whole Master denominator and not readiness.
