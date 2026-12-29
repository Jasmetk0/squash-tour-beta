# Proč uzavřený Admin dál držel historii kariéry

Po otevření vybrané větve má Admin k dispozici celé okno sportovních událostí. Po přepnutí potřebujeme nové okno a doloženou historii v souboru. Při prověřování [spravovaného Forku](GEN2_LAB_FORK_20261229.md) však zůstával v paměti i obsah již uzavřeného Adminu. Platilo to po návratu z měření, po zavření SQLite i po samostatném průchodu sběrače cyklického odpadu (GC).

## Jak jsme určili vlastníka

1. Vstupem je zavřená laboratorní kopie s jednou kariérou FAX v3. Pro každou aktivaci vznikne nová instance `create_gen2_admin_app`. Stejnou funkci používá [správce kariér](../../src/beta_engine/api/gen2_managed_admin.py) při změně klíče souboru či větve.
2. V čistém procesu po třech otevřeních nejmenšího počátečního stavu a dvou průchodech GC po každém zavření zůstaly živé tři runtime, tři checkpointy i tři úložiště. Totéž platilo při vynechání první projekce. Slabé odkazy v pozorovateli žádný z těchto objektů neudržují při životě.
3. Ve verzi FastAPI 0.162.0 z [projektových závislostí](../../.github/requirements/fast-ci-linux.lock.txt) drží tři cache pro klasifikaci funkcí obal `_CallIdentity` s odkazem na obslužnou funkci. Ta přes uzávěr dosáhne na aplikaci a její `state.gen2`. Limit je 4 096 položek v každé cache. Jde o limit počtu funkcí, který neomezuje velikost jejich nepřímých dat.
4. V jednorázovém diagnostickém procesu se dvěma otevřeními bylo v každé z těchto tří cache 34 položek. Po postupném vyprázdnění první a druhé zůstaly obě aplikace i obě čtečky živé. Po vyprázdnění poslední a GC nezůstala žádná. V oddělené kontrole jsme jen po uzavření odebrali `state.gen2`. Aplikace dál žily, čtečky a checkpointy se uvolnily. **Řešení v produktu nemění žádnou cache FastAPI a nevyžaduje ruční volání GC.**
5. Druhou cestu k modelům poskytoval objekt [LiveEvidence](../../src/beta_engine/application/calendar_tour_evidence.py) přímo v uzávěru routy. V položkách aktuální projekce si ponechává i sloty. Dále se ukládají dočasná data do `edition_history`, kterou Restore může vyměnit. Proto je potřeba prověřit i skutečné turnajové výsledky a životnost poslední používané cache.

[Všechny sondy se slabými odkazy](../../tools/gen2_perf_lab/results/20261229/recovery/admin-retention.json) mají oddělené výsledky. U W05 jsme touto první sondou naměřili po třech otevřeních a opakovaném GC 369,12 MiB na původním enginu a 279,45 MiB na zkušebním stromu. Srovnání má různé stromy enginu a souběžnou zátěž. Jeho účelem je lokalizovat vlastníka. V následujících časových sériích je rozdílem mezi rameny jen životnost Adminu.

## Rozsah úpravy

V [Adminu](../../src/beta_engine/api/gen2_admin.py) vzniká `LiveEvidence` při vstupu do konkrétního životního cyklu vedle čtečky edic. Po běžném ukončení, zrušení či chybě během inicializace uvolní `finally` odkazy na čtečku a její projekce. Uklidí i aktuální cache po Restore a za příslušného režimu navíc `active_read` nebo `ranking_version`. Kontroluje, že jde stále o stejnou instanci runtime. Nezasahuje do stavu jiného vlastníka. Původní zavření runtime a spojení zůstává na místě. Překrývání dvou aktivních životních cyklů téže aplikace tato úprava nepovoluje.

Změna se týká vyhrazeného Tour Adminu. Ruční kariéra používá vlastní aplikaci. Přepnutí na jinou větev nadále kontroluje vlastnictví, stav rozpracovaného konceptu i totožnost souboru. Při používání již otevřené kariéry se čtečky neodpojují. Odkazy v aplikaci se ukončují až na hranici jejího životního cyklu. Zbývající cykly může Python uvolnit při dalším běžném GC. Systémový alokátor nemusí všechny volné stránky vrátit operačnímu systému okamžitě.

## Měření během opakovaných otevření

[Sonda](../../tools/gen2_perf_lab/admin_cycles.py) pracuje v jednom procesu a jedné smyčce událostí. Nevynucuje GC mezi otevřeními. Zachovává běžné sběry uvnitř runtime. Po otevření a první projekci porovná celou odpověď přes kanonický otisk, přesnou pozici a původ každého stavu. Po každé aktivaci ukončí lifespan. Poslední samostatný GC probíhá až po skončení měření série. Používáme na něm stejné slabé odkazy a nedržíme kvůli měření žádný model ani aplikaci. Přenos po HTTP, výběr kariéry v katalogu a vykreslení webu nejsou součástí tohoto měření.

Čas série zahrnuje i kontrolní otisky. Čas do první projekce je součet neprotínajících se úseků vytvoření a otevření aplikace a vlastního volání `inspect`. Údaj za celý proces přidává inicializaci interpretu, kontrolu a kopii vstupu, závěrečný GC, ověření souboru a ukončení procesu. RSS uvádíme zvlášť jako dosavadní maximum procesu před dodatečným GC a aktuální hodnotu po něm. Různé metody měření `ru_maxrss` a `/proc` mohou u velmi blízkých hodnot vykázat drobný nesoulad.

### W05, opakované otevření stejné hlavy

[4 dvojice, 4 aktivace na proces](../../tools/gen2_perf_lab/results/20261229/recovery/admin-w05.json). Pořadí je A B B A B A A B. Hodnoty A a B jsou mediány z jednotlivých procesů. Procenta vycházejí z poměru mediánů.

| Metrika | A | B | Změna | Nižší B |
|---|---:|---:|---:|---:|
| Vrchol RSS před volitelným GC, MiB | 473,82 | 346,56 | −26,9 % | 4/4 |
| RSS po něm, MiB | 418,07 | 295,91 | −29,2 % | 4/4 |
| První otevření s projekcí, s | 5,40 | 5,21 | −3,4 % | 2/4 |
| Poslední otevření s projekcí, s | 2,97 | 3,45 | +15,9 % | 2/4 |
| Všechna otevření s projekcí, wall s | 15,15 | 14,80 | −2,4 % | 3/4 |
| Všechna otevření s projekcí, CPU s | 15,13 | 14,81 | −2,1 % | 3/4 |
| Zavření za všechny aktivace, wall ms | 9,12 | 12,43 | +36,2 % | 1/4 |
| Série včetně kontrol, wall s | 15,70 | 15,38 | −2,0 % | 3/4 |
| Série včetně kontrol, CPU s | 15,67 | 15,39 | −1,8 % | 3/4 |
| Dodatečný GC, wall s | 0,54 | 0,41 | −24,9 % | 4/4 |
| Celý proces, wall s | 24,14 | 22,26 | −7,8 % | 3/4 |
| Celý proces, CPU s | 23,89 | 22,17 | −7,2 % | 3/4 |
| Vrchol RSS celého procesu, MiB | 473,82 | 346,56 | −26,9 % | 4/4 |

Stav po návratu z každé aktivace před dodatečným GC. RSS je medián procesů daného ramene. Počet čteček je rozsah počtu dosažitelných runtime mezi opakováními.

| Rameno | Průběh RSS v MiB | Dosažitelné čtečky |
|---|---:|---:|
| A | 282,4 → 324,2 → 369,0 → 419,5 | 1 → 2 → 3 → 4 |
| B | 284,0 → 295,5 → 301,4 → 305,2 | 1 → 1 → 1 → 1 |

Po posledním GC zůstalo v A dosažitelných 4 z 4 čteček a 4 z 4 sledovaných výskytů událostí. V B byly oba počty nulové. V obou případech zůstalo dosažitelných 4 z 4 aplikací.

Vrchol před dodatečným GC v jednotlivých dvojicích vychází −26,9 %, −27,0 %, −26,8 %, −29,9 %.

Čas otevření s projekcemi za všechny aktivace v jednotlivých dvojicích vychází −3,8 %, −14,7 %, +18,2 %, −7,8 %.

### Po návratu do revize 95, střídání rodiče a dítěte

[4 dvojice, 4 aktivace na proces](../../tools/gen2_perf_lab/results/20261229/recovery/admin-branches-w05.json). Pořadí je A B B A B A A B. Hodnoty A a B jsou mediány z jednotlivých procesů. Procenta vycházejí z poměru mediánů.

| Metrika | A | B | Změna | Nižší B |
|---|---:|---:|---:|---:|
| Vrchol RSS před volitelným GC, MiB | 1 622,98 | 792,06 | −51,2 % | 4/4 |
| RSS po něm, MiB | 1 599,17 | 719,18 | −55,0 % | 4/4 |
| První otevření s projekcí, s | 16,67 | 18,60 | +11,6 % | 1/4 |
| Poslední otevření s projekcí, s | 20,62 | 19,57 | −5,1 % | 3/4 |
| Všechna otevření s projekcí, wall s | 71,67 | 71,45 | −0,3 % | 2/4 |
| Všechna otevření s projekcí, CPU s | 73,57 | 73,05 | −0,7 % | 2/4 |
| Zavření za všechny aktivace, wall ms | 10,93 | 11,85 | +8,4 % | 1/4 |
| Série včetně kontrol, wall s | 74,45 | 72,91 | −2,1 % | 2/4 |
| Série včetně kontrol, CPU s | 76,34 | 74,51 | −2,4 % | 2/4 |
| Dodatečný GC, wall s | 7,98 | 3,94 | −50,7 % | 4/4 |
| Celý proces, wall s | 124,31 | 83,78 | −32,6 % | 4/4 |
| Celý proces, CPU s | 125,93 | 85,16 | −32,4 % | 4/4 |
| Vrchol RSS celého procesu, MiB | 1 622,98 | 792,06 | −51,2 % | 4/4 |

Stav po návratu z každé aktivace před dodatečným GC. RSS je medián procesů daného ramene. Počet čteček je rozsah počtu dosažitelných runtime mezi opakováními.

| Rameno | Průběh RSS v MiB | Dosažitelné čtečky |
|---|---:|---:|
| A | 626,7 → 986,9 → 1 311,4 → 1 599,2 | 1 → 2 → 3 → 4 |
| B | 633,8 → 697,9 → 695,3 → 724,5 | 1 → 1 → 1 → 1 |

Po posledním GC zůstalo v A dosažitelných 4 z 4 čteček a 44 z 44 sledovaných výskytů událostí. V B byly oba počty nulové. V obou případech zůstalo dosažitelných 4 z 4 aplikací.

Vrchol před dodatečným GC v jednotlivých dvojicích vychází −51,1 %, −51,4 %, −51,3 %, −51,5 %.

Čas otevření s projekcemi za všechny aktivace v jednotlivých dvojicích vychází +6,7 %, −8,5 %, −2,7 %, +2,4 %.

### W18, dvě otevření okna s 81 aktivními událostmi

[4 dvojice, 2 aktivace na proces](../../tools/gen2_perf_lab/results/20261229/recovery/admin-w18.json). Pořadí je A B B A B A A B. Hodnoty A a B jsou mediány z jednotlivých procesů. Procenta vycházejí z poměru mediánů.

| Metrika | A | B | Změna | Nižší B |
|---|---:|---:|---:|---:|
| Vrchol RSS před volitelným GC, MiB | 4 063,56 | 2 340,22 | −42,4 % | 4/4 |
| RSS po něm, MiB | 3 991,33 | 1 940,12 | −51,4 % | 4/4 |
| První otevření s projekcí, s | 108,14 | 114,36 | +5,7 % | 1/4 |
| Poslední otevření s projekcí, s | 119,75 | 128,06 | +6,9 % | 1/4 |
| Všechna otevření s projekcí, wall s | 230,31 | 251,18 | +9,1 % | 0/4 |
| Všechna otevření s projekcí, CPU s | 237,07 | 257,85 | +8,8 % | 0/4 |
| Zavření za všechny aktivace, wall ms | 9,55 | 6,49 | −32,0 % | 2/4 |
| Série včetně kontrol, wall s | 234,88 | 253,44 | +7,9 % | 1/4 |
| Série včetně kontrol, CPU s | 241,64 | 260,12 | +7,6 % | 1/4 |
| Dodatečný GC, wall s | 27,78 | 14,97 | −46,1 % | 4/4 |
| Celý proces, wall s | 389,10 | 283,04 | −27,3 % | 4/4 |
| Celý proces, CPU s | 395,52 | 289,58 | −26,8 % | 4/4 |
| Vrchol RSS celého procesu, MiB | 4 063,56 | 2 340,22 | −42,4 % | 4/4 |

Stav po návratu z každé aktivace před dodatečným GC. RSS je medián procesů daného ramene. Počet čteček je rozsah počtu dosažitelných runtime mezi opakováními.

| Rameno | Průběh RSS v MiB | Dosažitelné čtečky |
|---|---:|---:|
| A | 2 261,7 → 3 991,3 | 1 → 2 |
| B | 2 255,9 → 2 268,4 | 1 → 1 |

Po posledním GC zůstalo v A dosažitelných 2 z 2 čteček a 162 z 162 sledovaných výskytů událostí. V B byly oba počty nulové. V obou případech zůstalo dosažitelných 2 z 2 aplikací.

Vrchol před dodatečným GC v jednotlivých dvojicích vychází −42,0 %, −42,8 %, −41,7 %, −42,8 %.

Čas otevření s projekcemi za všechny aktivace v jednotlivých dvojicích vychází +3,2 %, +27,9 %, +8,0 %, +1,1 %.

### W13, střídání obnovené a odvozené větve

[2 dvojice, 4 aktivace na proces](../../tools/gen2_perf_lab/results/20261229/recovery/admin-branches-w18.json). Pořadí je A B B A. Hodnoty A a B jsou mediány z jednotlivých procesů. Procenta vycházejí z poměru mediánů.

| Metrika | A | B | Změna | Nižší B |
|---|---:|---:|---:|---:|
| Vrchol RSS před volitelným GC, MiB | 4 578,44 | 1 677,69 | −63,4 % | 2/2 |
| RSS po něm, MiB | 4 505,31 | 1 518,60 | −66,3 % | 2/2 |
| První otevření s projekcí, s | 75,30 | 61,88 | −17,8 % | 2/2 |
| Poslední otevření s projekcí, s | 90,63 | 86,26 | −4,8 % | 2/2 |
| Všechna otevření s projekcí, wall s | 316,99 | 287,89 | −9,2 % | 2/2 |
| Všechna otevření s projekcí, CPU s | 324,63 | 294,62 | −9,2 % | 2/2 |
| Zavření za všechny aktivace, wall ms | 12,75 | 17,60 | +38,0 % | 0/2 |
| Série včetně kontrol, wall s | 327,11 | 291,52 | −10,9 % | 2/2 |
| Série včetně kontrol, CPU s | 334,73 | 298,23 | −10,9 % | 2/2 |
| Dodatečný GC, wall s | 33,28 | 11,87 | −64,3 % | 2/2 |
| Celý proces, wall s | 509,25 | 313,39 | −38,5 % | 2/2 |
| Celý proces, CPU s | 516,59 | 319,70 | −38,1 % | 2/2 |
| Vrchol RSS celého procesu, MiB | 4 578,44 | 1 677,69 | −63,4 % | 2/2 |

Stav po návratu z každé aktivace před dodatečným GC. RSS je medián procesů daného ramene. Počet čteček je rozsah počtu dosažitelných runtime mezi opakováními.

| Rameno | Průběh RSS v MiB | Dosažitelné čtečky |
|---|---:|---:|
| A | 1 479,3 → 2 511,8 → 3 522,1 → 4 505,8 | 1 → 2 → 3 → 4 |
| B | 1 479,0 → 1 533,7 → 1 555,0 → 1 569,9 | 1 → 1 → 1 → 1 |

Po posledním GC zůstalo v A dosažitelných 4 z 4 čteček a 164 z 164 sledovaných výskytů událostí. V B byly oba počty nulové. V obou případech zůstalo dosažitelných 4 z 4 aplikací.

Vrchol před dodatečným GC v jednotlivých dvojicích vychází −63,3 %, −63,4 %.

Čas otevření s projekcemi za všechny aktivace v jednotlivých dvojicích vychází −3,5 %, −13,8 %.

### Po zavření Adminu následuje Restore W18 → W13 a Fork

[Celý postup](../../tools/gen2_perf_lab/results/20261229/recovery/admin-recovery-w18.json) v pořadí A B B A. Nejdříve se v každém procesu otevře skutečný Admin, načte se první projekce a aplikace se uzavře. Pak se v témže Pythonu otevře nová přímá čtečka. Následuje audit, kontrola historie, obnova předka a čtení obou větví. Nástroj mezi těmito samostatnými otevřeními volá GC v obou ramenech stejně. Při měření proběhly i kontroly ověření předka a převzetí potvrzeného okna. Žádné znovuvytvoření pomocné aplikace není potřeba. Časy Restore obsahují vnořené fáze.

| Metrika | A | B | Změna | Změny podle dvojic |
|---|---:|---:|---:|---:|
| První Admin s projekcí, wall s | 112,46 | 111,19 | −1,1 % | +13,1 %, −13,5 % |
| Špička RSS po prvním otevření, MiB | 2 255,35 | 2 243,46 | −0,5 % | +0,3 %, −1,3 % |
| RSS před další čtečkou, MiB | 2 268,85 | 1 550,90 | −31,6 % | −31,6 %, −31,7 % |
| Otevření další čtečky, wall s | 120,78 | 115,50 | −4,4 % | +1,6 %, −9,3 % |
| Špička RSS po něm, MiB | 3 945,44 | 2 266,44 | −42,6 % | −42,6 %, −42,5 % |
| Uvnitř Restore, ověření předka, wall s | 69,97 | 72,26 | +3,3 % | +0,7 %, +5,9 % |
| Uvnitř Restore, převzetí, wall s | 9,19 | 11,25 | +22,4 % | +22,3 %, +22,6 % |
| Celý Restore, wall s | 79,19 | 83,54 | +5,5 % | +3,0 %, +7,9 % |
| Celý Restore, CPU s | 81,15 | 85,46 | +5,3 % | +2,6 %, +8,0 % |
| Špička do konce Restore, MiB | 5 078,86 | 3 370,35 | −33,6 % | −33,7 %, −33,6 % |
| Restore až otevření potomka, wall s | 254,72 | 220,33 | −13,5 % | −16,3 %, −10,9 % |
| Restore až otevření potomka, CPU s | 260,20 | 225,55 | −13,3 % | −16,3 %, −10,5 % |
| Celá úloha, špička RSS MiB | 5 078,86 | 3 370,35 | −33,6 % | −33,7 %, −33,6 % |
| Celá úloha, wall s | 654,02 | 526,70 | −19,5 % | −17,4 %, −21,3 % |
| Celá úloha, CPU s | 670,02 | 541,49 | −19,2 % | −17,1 %, −21,1 % |

Každé otevření vracelo stejný stav a prošlo stejným počtem kontrol. Srovnáváme s [nezávisle obnovenou kopií](../../tools/gen2_perf_lab/results/20261229/recovery/branch-w18.json) včetně obou otisků a čítačů čtení v jednotlivých fázích. Samotné uzavření aplikace není součástí Restore. Jeho dopad na práci se starou historií se v tomto scénáři může projevit už při otevření následující čtečky.

## Rozhodnutí a cena úpravy

**Do kandidáta patří úprava životnosti Adminu kvůli paměti.** Špička před závěrečným GC klesla ve všech 14 dvojicích samostatných procesů. Na malém okně W05 činil pokles 26,9 %, na velkém W18 42,4 %. Při střídání rodiče a potomka na témže souboru klesla na W04 o 51,2 % a na W13 o 63,4 %. U W13 se tak čtyři aktivace vešly do 1 678 MiB místo 4 578 MiB. Čísla se týkají konkrétních historií a počtu otevření. Neumožňují předpovědět paměť po 25 sezónách ani při stovkách změn kariéry.

U W18 je patrná časová nevýhoda. V prvním pořadí A B B A činil rozdíl v součtu časů obou otevření s projekcí **+14,2 %**. Přidali jsme proto opačné pořadí B A A B. Výsledek ze všech osmi procesů činí **230,31 → 251,18 s, +9,1 %**. Všechny čtyři páry byly v B pomalejší. První otevření ještě bez předchozího úklidu bylo v B pomalejší ve třech párech, v mediánu o 5,7 %. Součástí druhého otevření může být i uvolňování cyklů z minulé aktivace. U čtyř střídavých otevření W13 vypadá čas příznivěji, na W04 je změna malá. Nevyvozujeme obecné zrychlení čtení.

Na W18 klesl čas celého procesu včetně závěrečného GC a ukončení interpretu z 389,10 na 283,04 s. Součet doby strávené uvnitř obou samotných uzavření byl řádově v milisekundách. Cena správy objektů tedy nekončí návratem z uzavření. Do uživatelské odezvy nesmíme započítat úsporu, která nastane až při ukončení interpretu.

Při navazující obnově W18 → W13 a odvození nové větve byl pokles maxima procesu v obou dvojicích téměř stejný, **5 079 → 3 370 MiB, −33,6 %**. Před otevřením další čtečky bylo RSS nižší v mediánu o 718 MiB. Součet doby Restore, opětovného otevření, Forku a prvního otevření dítěte klesl z 254,72 na 220,34 s. **Samotný Restore byl naopak v obou dvojicích pomalejší**, v mediánu o 5,5 % wall a 5,3 % CPU. Obě varianty používají stejný kód Restore i stejné ověření aktuálních řádků. Dvě dvojice s rozdílným časem ostatních fází nestačí k určení příčiny rozdílu. Výsledek platí pro postup s předchozím zavřením Adminu v témže procesu.

### Proč může po zavření zůstat vysoké RSS

[Diagnostické procesy](../../tools/gen2_perf_lab/results/20261229/recovery/admin-allocator.json) v CPythonu 3.12.14 s glibc 2.41 používají stejná data a stejné aktivace. U čtyř otevření W05 sledujeme B, u dvou otevření W18 sledujeme B i A. Otisky souborů, pozic i prvních projekcí musely odpovídat dřívějším párům. Uvedené průchody jsou oddělené od párových časů.

Při aktivaci měříme před zavřením. Před GC už skončila smyčka událostí. Po návratu z nástroje jsme ve vlastním procesu vyzkoušeli ještě jeden průchod GC a poté vyžádali vrácení volných stránek pomocí `malloc_trim(0)`. Do aplikace jsme tyto zásahy nepřidali. Všechny objemy jsou v MiB.

| Vstup | Stav | RSS | Arény Pythonu | Obsazeno | Volné bloky | Volné fondy | glibc použito | glibc volné | glibc mmap |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W05 B | Zahájení | 117,2 | 56,0 | 54,1 | 0,3 | 0,3 | 49,6 | 0,5 | 1,3 |
| W05 B | 1. aktivace | 283,8 | 141,0 | 117,6 | 3,7 | 16,6 | 75,9 | 52,2 | 2,2 |
| W05 B | Před GC | 308,4 | 157,0 | 111,9 | 7,0 | 34,9 | 74,1 | 63,3 | 2,2 |
| W05 B | Po GC | 303,5 | 151,0 | 70,5 | 18,7 | 59,0 | 66,4 | 71,1 | 2,2 |
| W05 B | Další GC | 303,5 | 151,0 | 70,5 | 18,7 | 59,1 | 64,2 | 73,3 | 2,2 |
| W05 B | Po trim | 234,8 | 151,0 | 70,5 | 18,7 | 59,1 | 64,2 | 63,7 | 2,2 |
| W18 B | Zahájení | 116,6 | 56,0 | 54,1 | 0,3 | 0,9 | 49,5 | 0,1 | 1,3 |
| W18 B | 1. aktivace | 2 254,1 | 1 846,0 | 1 741,8 | 6,7 | 64,7 | 133,4 | 288,7 | 2,2 |
| W18 B | Před GC | 2 311,5 | 1 825,0 | 1 732,7 | 10,6 | 48,9 | 130,7 | 371,9 | 2,2 |
| W18 B | Po GC | 1 969,7 | 1 478,0 | 71,5 | 126,3 | 1 262,2 | 67,7 | 434,9 | 2,2 |
| W18 B | Další GC | 1 962,8 | 1 471,0 | 71,5 | 125,7 | 1 256,0 | 65,5 | 437,1 | 2,2 |
| W18 B | Po trim | 1 731,0 | 1 471,0 | 71,5 | 125,7 | 1 256,0 | 65,5 | 378,5 | 2,2 |
| W18 A | Zahájení | 116,7 | 56,0 | 54,1 | 0,3 | 0,4 | 49,5 | 0,1 | 1,3 |
| W18 A | 1. aktivace | 2 256,3 | 1 835,0 | 1 741,8 | 6,7 | 66,7 | 133,2 | 288,8 | 2,2 |
| W18 A | Před GC | 3 995,3 | 3 499,0 | 3 394,9 | 11,3 | 49,3 | 193,7 | 308,0 | 2,2 |
| W18 A | Po GC | 3 995,3 | 3 499,0 | 3 394,6 | 11,0 | 50,0 | 193,6 | 308,0 | 2,2 |
| W18 A | Další GC | 3 995,3 | 3 499,0 | 3 394,5 | 11,0 | 50,0 | 191,4 | 310,3 | 2,2 |
| W18 A | Po trim | 3 922,3 | 3 499,0 | 3 394,5 | 11,0 | 50,0 | 191,4 | 280,0 | 2,2 |

Arény malých objektů jsou z `sys._debugmallocstats()`. Obsazené bajty, volné bloky a zcela volné fondy uvnitř těchto arén slouží k rozlišení využití od rezervace. Nezahrnují například všechny velké nativní buffery. Pro glibc používáme `mallinfo2()` s poli `uordblks`, `fordblks` a `hblkhd`. Tyto pohledy na různé části alokátorů nelze sečíst na RSS. Ne každá rezervovaná stránka je rezidentní.

| W18 | Do první projekce a kontroly | Mezi 1. a 2. projekcí | Závěrečný GC | Další GC po návratu |
|---|---:|---:|---:|---:|
| A · GC wall s | 1,401 | 13,779 | 27,812 | 28,327 |
| B · GC wall s | 0,842 | 16,409 | 24,376 | 0,349 |

V řádku GC jde o čas v oznámených průchodech cyklického sběrače přes všechny generace. Není v něm veškerá práce počítání odkazů ani veškerá práce systémového alokátoru. Na každý režim a vstup připadá jeden proces. Podle této diagnostiky nelze přisoudit celý rozdíl latence jedinému zdroji.

Po dvou aktivacích W18 zůstalo v A i po GC obsazeno 3 394,6 MiB malými objekty. Po úpravě B to bylo jen 71,5 MiB. Současně zůstalo v B 1 478 MiB rezervovaných arén, z toho 1 262,2 MiB ve zcela volných fondech. Vysoké RSS tedy samo o sobě nedokazuje, že všechny tyto stránky nadále drží aktivní sportovní modely.

Po návratu z nástroje další GC neuvolnil významný objem. Volání `malloc_trim` na W18 B snížilo RSS z 1 962,8 na 1 731,0 MiB, ale nezměnilo rezervaci arén malých objektů. Na A zůstalo i poté 3 922,3 MiB rezidentních. Samotné vracení volných stránek glibc nevyřeší životnost objektů spravovaných interpretem. Výsledek se nevztahuje na Windows.

<details>
<summary>Sonda alokátoru na Linuxu</summary>

V prostředí níže vždy použijte samostatný proces s příslušnou variantou zdrojů. Pro W05 se zadá vstup `$D/65/fax.sqlite` a čtyři aktivace. Pro W18 vstup `$D/w18/fax.sqlite` a dvě aktivace. Výpisy `point-1` až `point-2n` pro n otevření střídají stav před uzavřením a po návratu. Následují dva body před a po dodatečném GC. V uložených podkladech jsme převedli čísla na tyto názvy stavů.

```bash
taskset -c 0,4 python - "$D/w18/fax.sqlite" 2 <<'PY'
"""Linux and CPython diagnostic only. All allocator probes stay in this fresh interpreter."""
import ctypes as c
import gc, json, os, re, sys, tempfile
from pathlib import Path
from unittest.mock import patch
from tools.gen2_perf_lab import admin_cycles as cycles
from tools.gen2_perf_lab.replay_phases import _gc_observer

libc = c.CDLL("libc.so.6")
class Info(c.Structure):
    _fields_ = [(name, c.c_size_t) for name in
                "arena ordblks smblks hblks hblkhd usmblks fsmblks uordblks fordblks keepcost".split()]
libc.mallinfo2.restype = Info
libc.malloc_trim.argtypes = [c.c_size_t]
libc.malloc_trim.restype = c.c_int
rows, collected = [], {}
gc_timer = _gc_observer(collected)
def mark(phase):
    status = Path("/proc/self/status").read_text()
    row = dict(phase=phase, blocks=sys.getallocatedblocks(), frozen=gc.get_freeze_count())
    for name in ("RssAnon", "VmRSS", "VmHWM", "RssFile"):
        row[name+"_kib"] = int(status.split(name + ":")[1].split()[0])
    row["gc_cumulative"] = {k: v.copy() for k,v in collected.items()}
    row["collections"] = gc.get_stats()
    info = libc.mallinfo2()
    for name in ("arena", "hblkhd", "uordblks", "fordblks"):
        row["glibc_"+name] = getattr(info, name)
    previous = os.dup(2)
    with tempfile.TemporaryFile() as output:
        try:
            os.dup2(output.fileno(),2)
            sys._debugmallocstats()
        finally:
            os.dup2(previous,2)
            os.close(previous)
        output.seek(0)
        data = output.read().decode("ascii").replace(",", "")
    for name, line in (("reserved", "bytes/arena"), ("used", "bytes in allocated blocks"),
                       ("available", "bytes in available blocks"), ("unused", "unused pools")):
        row[name] = int(re.search(line + r".*=\s*(\d+)", data)[1])
    rows.append(row)

original = cycles._memory
def memory(refs):
    value = original(refs)
    mark("point-"+str(len(rows)))
    return value

import pydantic_core
gc.callbacks.append(gc_timer)
mark("start")
with patch.object(cycles, "_memory", memory):
    report = cycles.run(Path(sys.argv[1]), int(sys.argv[2]))
mark("returned")
gc.collect()
mark("extra_gc")
trim = libc.malloc_trim(0)
mark("trim")
gc.callbacks.remove(gc_timer)
print(json.dumps(dict(samples=rows, trim=trim, cycles=report, pydantic_core=pydantic_core.__version__), indent=2))
PY
```

</details>

### Jakou část rezervace ovlivňuje cache řetězců

Ve dvou dalších procesech po zavření obou aplikací W18 s úpravou B, GC a jednorázovém vrácení volných stránek glibc jsme provedli malý řízený pokus s knihovnou pydantic-core 2.50.2. V každém procesu jsme čtyřikrát načetli stejných 1 048 576 různých krátkých syntetických řetězců v dávkách po 2 048. Lišilo se pouze nastavení `from_json(cache_strings=...)` pro tuto úlohu. Vždy následuje GC a odečet. Žádné sportovní objekty už tento proces neotvírá.

Aby bylo možné prokázat skutečnou výměnu v cache, držíme také jeden dříve vrácený testovací řetězec. Po prvním průchodu s vypnutou cache vracejí jak validátor řetězce, tak přímé načtení JSON stále stejný objekt jako na začátku. Po prvním naplnění cache již vracejí jiný objekt se stejnou hodnotou. Ověřeno přes identitu i přes rovnost.

| Proces | Po kroku | RSS MiB | Arény MiB | Obsazeno MiB | Volné fondy MiB | Původní objekt |
|---:|---|---:|---:|---:|---:|---|
| 1 | Po trim | 1 768,7 | 1 494,0 | 71,5 | 1 285,0 | ano |
| 1 | Bez cache | 1 769,0 | 1 494,0 | 71,5 | 1 285,0 | ano |
| 1 | S cache | 1 473,7 | 1 197,0 | 71,3 | 1 060,1 | ne |
| 1 | Bez cache znovu | 1 473,7 | 1 197,0 | 71,3 | 1 060,1 | ne |
| 1 | S cache znovu | 1 473,7 | 1 197,0 | 71,3 | 1 060,1 | ne |
| 2 | Po trim | 1 733,8 | 1 463,0 | 71,5 | 1 256,7 | ano |
| 2 | Bez cache | 1 734,0 | 1 463,0 | 71,5 | 1 256,7 | ano |
| 2 | S cache | 1 431,8 | 1 160,0 | 71,3 | 1 024,9 | ne |
| 2 | Bez cache znovu | 1 431,8 | 1 160,0 | 71,3 | 1 024,9 | ne |
| 2 | S cache znovu | 1 431,8 | 1 160,0 | 71,3 | 1 024,9 | ne |

Při první obměně cache kleslo RSS proti předchozí kontrole o 295,2 a 302,2 MiB. Náhradou malého počtu objektů lze tedy ovlivnit velikost volné rezervace. Pokus neurčuje původ každé zadržené stránky. Pořadí je záměrné, protože po výměně nelze v témže procesu rekonstruovat původní obsah cache. Do produktu nepřenášíme ani tento umělý průchod, ani přepnutí globálních výchozích hodnot. V dalších měřeních má smysl porovnat rozsah ukládání krátkých řetězců při skutečném dekódování historie a sledovat u toho také paměť aktivního okna, cenu validace a zachování chyb.

<details>
<summary>Dodatek k sondě alokátoru</summary>

Spusťte dvakrát, pokaždé v novém procesu. Do předchozího příkladu pro W18 přidejte před spuštění sondy importy `from pydantic_core import SchemaValidator, core_schema, from_json` a těsně před poslední výpis vložte následující kód. K vypsaným polím přidejte `observations=observations`. Výstupní body po `trim` mají pořadí podle tabulky.

```python
validator = SchemaValidator(core_schema.str_schema())
marker = b'"test ! non-interned 1245012"'
sentinel = validator.validate_json(marker)
def known():
    second = validator.validate_json(marker)
    return dict(validation=second is sentinel, parser=from_json(marker, cache_strings=True) is sentinel,
                same_text=second == sentinel and second == from_json(marker, cache_strings=False))
observations = [known()]
for cache in (False, True, False, True):
    for start in range(0, 1 << 20, 2048):
        text = ("[" + ",".join(f'"sample ! {i:08d}"' for i in range(start, start+2048)) + "]").encode()
        values = from_json(text, cache_strings=cache)
        assert len(values)==2048 and values[0] == f"sample ! {start:08d}" and values[-1] == f"sample ! {start+2047:08d}"
        del values, text
    observations.append(known())
    gc.collect()
    mark("cache_on" if cache else "cache_off")
assert all(v["same_text"] for v in observations)
```

</details>

Kontrolní verze odpovídá stromu `src` z `34606fd9e` s otiskem `be896f78b6ae7d80227f704ffda2b2875e6b24d0`. Upravená verze má `src` s otiskem `66b594834c9f27435156c3b31d4369d4dd674e2d`. Mezi nimi se ve zdrojích liší pouze `api/gen2_admin.py`. Obě používají stejný nativní modul, stejný měřicí nástroj a stejné výpočetní přepínače. Návrat k původnímu životnímu cyklu vyžaduje jen vrátit tento zásah a odpovídající cílená očekávání. V obsahu historických souborů není co převádět.

## Jak měření zopakovat

Použijte tentýž binární modul v obou stromech, stejné uzavřené vstupy a žádný souběžný zápis. Vstupy vznikají [referenční simulací](GEN2_DEEP_LAB_20261229.md). Pro A nastavte `T` na strom `34606fd9e`, pro B na strom `132c6de1e` s úpravou Adminu. Příkazy se vždy spouštějí z kořene laboratoře s nástrojem `admin_cycles`. Ten nevytváří pracovní kopii vedle originálu. Po kontrole uzavřeného vstupu použije dočasný adresář, jehož svazek musí mít dost místa. U několika otevření v jednom procesu ověřte rezervu RAM i pro kontrolní variantu.

```bash
export PYTHONPATH="$T/src:." PYTHONHASHSEED=0 SQUASH_GEN2_PROFILE=fast
export BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_MATCH_WORKERS=0
export SQUASH_GEN2_ARCHIVE_READERS=0 SQUASH_GEN2_MAX_READERS=1 SQUASH_GEN2_SLOT_WORKERS=1
P=$(mktemp -d)
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/65/fax.sqlite" --age 9 \
  --fork --cold-branches --keep "$P/branches" > "$P/branches.json"
taskset -c 0,4 python -m tools.gen2_perf_lab.admin_cycles "$D/65/fax.sqlite" --count 4
taskset -c 0,4 python -m tools.gen2_perf_lab.admin_cycles "$P/branches/copy.sqlite" --count 4
taskset -c 0,4 python -m tools.gen2_perf_lab.admin_cycles "$D/w18/fax.sqlite" --count 2
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/w18/fax.sqlite" --age 62 \
  --fork --cold-branches --keep "$P/branches18" > "$P/branches18.json"
taskset -c 0,4 python -m tools.gen2_perf_lab.admin_cycles "$P/branches18/copy.sqlite" --count 4
taskset -c 0,4 python -m tools.bench_gen2_recovery "$D/w18/fax.sqlite" --age 62 \
  --fork --restore-phases > "$P/sequence18.json"
```

Obě databáze se dvěma větvemi vytvořte před párováním každou jen jednou a pro danou sérii vždy použijte tutéž kopii. Spouštějte jednotlivá měření podle pořadí uvedeného u tabulky, pokaždé v novém procesu. Výstupy číslujte samostatně. Nástroj čte ukazatele v pořadí podle jejich ID. Výstup první projekce i pozice se musejí pro tentýž ukazatel mezi všemi běhy shodovat. V našem prostředí se shodují i SHA-256 celého souboru před a po každé sérii. Hodnoty `live` uvádějí počet dosažitelných objektů ze slabých odkazů pořízených za všechny dosavadní aktivace. U událostí se počítá každá sledovaná pozice v okně.

### Původ zadržených odkazů

Následující krátké ověření lze spustit v samostatném procesu na původním enginu z kořene laboratoře. `T` označuje původní strom s modulem. Vyžaduje verzi FastAPI z uvedeného zámku závislostí. Stav na pozici 0 vytvoříte příkazem pro stejnou simulaci s `--target-ordinal 0 --no-reopen-check` v novém adresáři. `ZERO` označuje jeho uzavřenou databázi, v sousedství je příslušný soubor `.meta.json`.

<details>
<summary>Izolované rozlišení životnosti aplikace a sportovních objektů</summary>

Spouštějte jen ve vlastním jednorázovém diagnostickém procesu. Funkce knihovny s podtržítkem jsou soukromé a mohou se v budoucnu změnit. První průchod nechá ukončený Admin beze změny. Druhý odpojí po zavření jen odkaz na runtime. Výpis uvádí počet aplikací, čteček a checkpointů. Vyprázdnění cache v této sondě slouží pouze k určení původu odkazu.

```bash
for variant in original detach
do
  PYTHONPATH="$T/src:." taskset -c 2 python - "$ZERO" "$variant" <<'PY'
import asyncio, gc, sqlite3, sys, weakref
from contextlib import closing
from pathlib import Path
from tools import bench_gen2_recovery as probe
from tools.gen2_perf_lab.fax_window import _private

probe.bench.configure_benchmark_runtime()
from beta_engine.api.gen2_admin import create_gen2_admin_app
from fastapi.dependencies import models

refs = []

async def open_once(path, run, branch):
    app = create_gen2_admin_app(path, run, branch)
    async with app.router.lifespan_context(app):
        await next(r.endpoint for r in app.routes if r.name == "inspect")()
        rt = app.state.gen2
        refs.append(tuple(weakref.ref(item) for item in (app, rt, rt.cp)))
    if sys.argv[2] == "detach":
        del app.state.gen2

def count():
    gc.collect()
    print([sum(ref() is not None for ref in col) for col in zip(*refs)])

with _private(Path(sys.argv[1]), None) as (copy, digest):
    with closing(sqlite3.connect(copy)) as db:
        run = db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        [(branch,)] = db.execute("SELECT branch_id FROM l5_branches")
    for _ in range(2):
        asyncio.run(open_once(copy, run, branch))
        count()
        count()
    for f in (models._is_gen_callable_cached, models._is_async_gen_callable_cached,
              models._is_coroutine_callable_cached):
        print(f.cache_info())
        f.cache_clear()
        count()
PY
done
```

</details>

## Kontroly životního cyklu

[Cílené testy](../../tests/api/test_gen2_admin_lifespan.py) používají skutečnou rozehranou edici, její sloty a dva nové vstupy do stejné aplikace. Kontrolují i odmítnutí nepodporované časové osy žebříčku, otevření podporované, režim aktivního čtení, přerušenou inicializaci, zrušení, výjimku při zavírání, výměnu cache, zachování cizího stavu a čitelnost dříve rozehraného konceptu. [Test měřidla](../../tests/tools/test_perf_lab_admin_cycles.py) ověřuje nedotčený vstup a odmítnutí neshodné projekce při návratu k téže větvi. Kontrola uvolnění čtečky nad `checkpoint.v1` na kontrolním stromu selhala přesně na přítomnosti živých objektů. Po úpravě prošla.

Při další kontrole jsme přes skutečně připojenou ASGI obsluhu spravovaných kariér otevřeli dvě různé syntetické W52 a vrátili se do první. Kontrola zahrnuje zámek, čtecí oprávnění a životní cyklus podřízené aplikace. Při druhém požadavku téže kariéry se použilo stejné živé spojení. Po každé výměně i při závěrečném vypnutí se spojení zavřelo. Ponechali jsme výslovný odkaz na všechny aplikace. V kontrolním stromu selhal test `managed` na dosažitelnosti sledovaných objektů po prvním přepnutí, v upraveném stromu při stejném nastavení včetně `SQUASH_GEN2_PROFILE=off` prošel. Po návratu do první kariéry zůstala odpověď shodná. Tento test ověřuje funkci správce. Do tabulek času přímých volání nepatří.

Pro zopakování negativní kontroly nastavte `PYTHONPATH="$T/src:."` s původním stromem A a spusťte `python -m pytest -q tests/api/test_gen2_admin_lifespan.py -k managed` v kořeni kandidáta. Vlastní ověření proběhne v samostatném interpretu. Pro kladnou kontrolu použijte zdroje B.

Příkazy pro testy spouštějte v čistém prostředí bez přepínačů profilu.

```bash
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_admin_lifespan.py \
  tests/tools/test_perf_lab_admin_cycles.py \
  tests/api/test_gen2_{managed_fork,admin_restore,managed_admin,admin_draft_recovery_status,managed_deferred_draft}.py
```
