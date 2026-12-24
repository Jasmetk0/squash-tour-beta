# Generation II: souhrn noční práce 23. až 24. prosince 2026

Výchozí bod pro kontrolu hlavním koordinátorem. Vše je Draft a HOLD, nic není v `buuk`, žádná větev nebyla smazaná a všechny experimentální přepínače jsou ve výchozím stavu vypnuté. Body, které čekají na rozhodnutí, jsou v oddílu [K rozhodnutí](#k-rozhodnutí). Práci od 7:30 do 10:10 přerušily limity, termín 9:00 proto nevyšel.

**Rozsah kariér:** „S0 a celá S1“ je 61 přípravných týdnů bez turnajů a potom **jedna turnajová sezona** se 76 turnaji a 5 258 zápasy, dohromady 634 příkazů. Kde stojí „dvě“, „tři“ nebo „deset sezon“, jde o počet turnajových sezon.

## 1. Stručně

- **Společný kandidát #2399 je připravený k rozhodnutí.** Sám o sobě, s vypnutými přepínači, zrychluje S0 a S1 z 2 016 na 1 291 s a snižuje špičku paměti ze 7 966 na 5 885 MiB. Se zapnutou kombinací C je to 960 s a 2 997 MiB. Výsledek je ve všech třech případech totožný.
- **Simulace je zase zhruba dvakrát rychlejší.** S0 a celá S1 od založení klesly z 1 299 na 657 s (#2408, párové měření).
- **Noční větve hrají společně a mění jen rychlost.** Všechny dohromady daly na kariéře FAX přes S0 a celou S1 stejnou uloženou identitu a stejný sport jako bez nich.
- **Největší přínos noci je po uložení a při prohlížení.** Další otevření kariéry na konci S3 klesá z 50 na 2 až 3 s, otevření Adminu i s prvním přehledem ze 165 na 50 s, uložený žebříček ze 45 na 0,1 s. Tyto dvě úspory se zatím neměřily společně.
- **Deset sezon FAX je odehraných** bez kvadratického růstu času a databáze.
- **Největší nevyřešené věci** jsou otevírání velmi dlouhých kariér, model důvěry u rychlého otevření a skutečný běh na Windows.

## K rozhodnutí

Radim 24. 12. určil, že o těchto bodech rozhodne ChatGPT jako hlavní koordinátor. Samotný merge do `buuk` podle pravidel projektu potřebuje Radimův výslovný pokyn. Nic z toho nebrání převzetí práce a do rozhodnutí zůstává vše vypnuté a nezačleněné.

### A. Rozhodnout jako první

**A1. Začlenit #2399?**
- *Merge commit:* `buuk` získá přesně ověřený strom a vazba na zdrojové PR zůstane. Přepínače jsou vypnuté.
- *Squash:* kratší historie, ale stohované PR nad ním se budou muset přepojit.
- *Počkat:* nic nehrozí, sedm navazujících PR ale dál poroste na nezačleněném základu.
- **Doporučení:** merge commit.

**A2. Začlenit #2406 hned po něm?**
- *Ano:* opraví testy, které na #2399 zůstávají červené, a přinese Admin po stránkách. Odpověď Adminu na přihlášky se změní i bez přepínače.
- *Ne:* na `buuk` zůstane test `seven`, který GitHub nedokáže dokončit.
- **Doporučení:** ano.

**A3. Pořadí ostatních PR.**
- *Po jednom v pořadí #2405, #2407, #2408, #2409, #2411, #2410:* po každém Fast CI a jedna kariéra FAX s porovnáním identity.
- *Najednou jako jedno spojení:* rychlejší a společný strom už existuje, chyba se v něm ale hledá hůř.
- **Doporučení:** po jednom. Z #2410 je nejcennější oprava paměti při otevření, může jít dřív.

**A4. Povinná kontrola na `buuk`.**
- *Nastavit Fast CI Final jako povinnou:* červený PR nepůjde začlenit.
- *Nechat být:* červený PR dnes začlenit jde.
- **Doporučení:** nastavit hned po A1, dřív tato kontrola na `buuk` neexistuje.

### B. Model důvěry

**B1. `VERIFIED_HEADS` (#2409).**
- *Vypnuto:* každé otevření ověří celou minulost, na konci S3 asi 50 s, po deseti sezonách bez #2409 naměřeno 714 s.
- *`process`:* ověření se neopakuje v běžícím procesu. Záruky se prakticky nemění, první otevření po startu zůstává pomalé.
- *`stored`:* i po restartu asi 3 s. Otevření ale věří souboru vedle kariéry. Chybu enginu nebo podvržený záznam odhalí až Replay.
- **Doporučení:** zapnout nejdřív `process`. `stored` až po další nezávislé revizi, běhu na 5 až 10 sezonách a s pravidelným Replayem na pozadí.

**B2. `SEALED_MATCHES` (#2407).**
- *Vypnuto:* stránka turnaje znovu kontroluje každou výměnu, čtení trvá déle.
- *Zapnuto:* kontroluje otisk zápasu. Zápas chybný už při potvrzení nebo poškození v pozdějším slotu téhož úseku stránka neohlásí, najde ho Replay.
- **Doporučení:** nechat vypnuté, nejdřív používat `SAVED_READER`. Týká se jen zobrazení, zapnout ho lze později.

**B3. `FINALS_DIRECT_EVENTS` (#2393).**
- *Zapnuto:* rychlejší otevření, část historie se ale úplně validuje až při načtení. Radim ho schválil jen jako vypnutý experiment.
- **Doporučení:** nezapínat zvlášť, rozhodnout společně s B1.

### C. Výchozí nastavení

**C1. Kdy zapnout optimalizace.**
- *Nechat vypnuté:* bezpečné, ale nikdo nezíská zrychlení a přes dvacet přepínačů se musí dál testovat.
- *Zapínat jednotlivě:* mnoho kombinací, které nikdo neověří.
- *Jeden pojmenovaný profil z ověřené kombinace:* testují se jen dva stavy.
- **Doporučení:** jeden profil, nejdřív pro testovací kariéry, po ověření na Windows jako výchozí.

**C2. Přihlášky v2 jako výchozí formát nových kariér.**
- *Ano:* stejný sport, menší databáze, rychlejší otevření. U založené kariéry volbu nejde vrátit.
- *Ne:* v1 ukládá při každém rozhodnutí všechny přihlášky od začátku kariéry a dlouhé kariéry na tom narazí.
- **Doporučení:** ano, současně s C1. Deset sezon s ním je odehraných.

**C3. Husté uložení (#2410).**
- *Zapnout při hře:* databáze menší o 38 %, simulace o 3 až 8 % pomalejší, Restore o 50 až 60 % pomalejší.
- *Přebalit zavřenou kariéru nástrojem:* podobná úspora bez zpomalení hry, 11 až 15 minut na dvě sezony. Restore zůstane pomalejší.
- **Doporučení:** přepínač nechat vypnutý, nabídnout nástroj.

### D. Další vývoj

**D1. Otevření velmi dlouhých kariér.** Příčina růstu paměti je nalezená a opravená v #2410, změřená ale jen po třech sezonách (1 915 → 1 610 MiB).
- *Zopakovat deset sezon s nočními větvemi, potom 25:* několik hodin na GitHubu, dá skutečné číslo.
- *Jít rovnou na 25 sezon:* rychlejší, chyba se ale projeví až po mnoha hodinách.
- **Doporučení:** nejdřív deset.

**D2. Nový formát slotu pro nové kariéry:** zápasy uložené samostatně a seznam hráčů bez opakování.
- *Ano:* odstraní hlavní příčinu pomalého čtení i velikosti databáze. Je to verzovaná změna trvale ukládaných dat.
- *Ne:* zůstane cena kolem 0,8 MB JSON na zápas a přepínače ji budou jen obcházet.
- **Doporučení:** ano, jako další velký úkol, nejdřív jako návrh ke schválení.

**D3. Výpočet zápasu v C++.** Dnes trvá asi 79 ms na zápas a pomocné procesy ho rozdělují na jádra.
- *Přepsat:* možnost dalšího většího zrychlení. Vznikne ale druhá implementace sportovních pravidel, která musí dávat bitově stejné výsledky na všech platformách.
- *Nepřepisovat:* simulace zůstane zhruba na dnešní rychlosti.
- **Doporučení:** zatím ne, nejdřív D1 a D2. Pravidla se ještě vyvíjejí.

**D4. Portfolio s nejvýš 24 turnaji na webu.**
- *Zvýšit limit:* web zobrazí celou referenční kariéru FAX, která jich má 76. Je potřeba ověřit velikost odpovědi.
- *Nechat:* FAX půjde hrát jen přes rozhraní serveru.
- **Doporučení:** zvýšit, bez toho nejde ověřit FAX ve skutečné aplikaci.

### E. Testy a kontroly

**E1. SonarCloud.** Dva nálezy v nástrojích CI (#2405) a 46 nálezů v #2399, všechny přečtené jednotlivě, zneužitelná cesta se nenašla.
- *Označit v SonarCloudu jako zkontrolované:* musí Radim, kontrola se odblokuje.
- *Upravit kód kvůli nástroji:* práce bez přínosu pro bezpečnost.
- **Doporučení:** označit jako zkontrolované. Práh neměnit.

**E2. Test `seven` ve starší cestě uložení.** Po opravě projde, ale potřebuje až 14,2 z 16 GB a trvá asi 2,5 hodiny.
- *Nechat:* může znovu spadnout na paměti.
- *Větší stroj:* spolehlivé, stojí peníze.
- *Převést stejné kontroly na Gen II a starý test potom vyřadit:* levnější a měří cestu, která se bude používat.
- **Doporučení:** zatím nechat, potom převést. Bez náhrady ho nemazat.

## 2. Implementované změny, PR, větve a commity

Pořadí v tabulce je zároveň doporučené pořadí začlenění.

| PR | Větev | Commit | Obsah | Přepínač |
|---|---|---|---|---|
| #2399 | `claude/project-thread-8526wd` | `9abf0938` | společný kandidát: #2360, #2371, #2376 až #2379, #2381, #2385, #2389, #2391 až #2395 | podle zdrojových PR |
| #2406 | `claude/project-thread-8526wd-combined` | poslední commit větve, kód `cc38ba2a` | #2402, #2403, #2404 a opravy jejich souhry | `HISTORY_ON_DEMAND`, `FINALS_AHEAD`; #2402 přepínač nemá |
| #2405 | `claude/project-thread-zw37xm` | `59ceb014` | rychlejší testy a CI, opravy testů závislých na pořadí | `SQUASH_COMPILED_CANONICAL` |
| #2407 | `claude/project-thread-yzu1tj` | `87194a72` | rychlý Admin a Viewer u dlouhých kariér | `SAVED_READER`, `SEALED_MATCHES` |
| #2408 | `claude/project-thread-3w3uki-night` | `4d8b8a94` | paralelní zápasy, komprese ve vláknech, levnější kontroly | `MATCH_WORKERS`, `THREADED_DEFLATE`, `CONTENT_GUARD`, `DRAW_PLAN_REUSE` |
| #2409 | `claude/project-thread-tbpi1h-recovery2` | `b6b21535` | neověřovat znovu už ověřený archiv | `VERIFIED_HEADS` |
| #2411 | `claude/project-thread-tbpi1h-replay` | `58c5bd52` | úplný Replay po souběžných úsecích, obsahuje #2409 | volba `--workers`, bez ní beze změny |
| #2410 | `claude/project-thread-4d5cx1-dense-archive` | `84e137df` | menší paměť při otevření, hustší uložení velkých záznamů, nástroje na dlouhé kariéry | `DENSE_ARCHIVE` |

Přepínače bez uvedené předpony začínají `SQUASH_GEN2_`.

## 3. Skutečně provedené testy

### #2399 na `9abf0938`

| Kontrola | Výsledek |
|---|---|
| Fast CI Final | prošlo (51451697479) |
| Windows preview, W30, manual-pair, Calendar, prohlížečové testy, CodeQL | prošlo |
| Úplná regrese podle názvů testů (51451679141) | 11 z 12 částí: 9 719 testů prošlo, 24 přeskočeno, žádné selhání. Část 3 po výpadku stroje prošla na druhý pokus |
| Část 8 bez testu `seven` | prošla přímo na `9abf0938`: 1 328 testů, žádné selhání, 1 přeskočen. Lokálně na Pythonu 3.12, GitHub používá 3.11 |
| Celá sada v novém rozdělení #2405 (51507830805) | prošla celá na `f0e06836`: 11 150 testů, každý právě jednou, 11 125 prošlo, 25 přeskočeno, žádné selhání. Větev stojí na `9abf0938` a mění hlavně testy |
| Gen II testy ve 4 režimech přepínačů | v každém režimu všech 1 570 testů. Jediné selhání, v režimu `verify`, je v testu a opravuje ho #2406 |
| FAX `opening`, `following`, `eight_main`, `eleven_notice` | prošly |
| FAX `seven` | na `9abf0938` neprošel ani jednou, s opravou testu v #2406 prošel, viz část 6 |
| SonarCloud, CodeScene | červené, nálezy rozebrané jednotlivě v #2399 |

### #2406

- FAX, S0 a celá S1, dvě varianty: identita `9f629c81`, sport `fb5654c7`, 634 příkazů, shodné.
- Úplný Replay téže kariéry v samostatném procesu, bez audit anchoru a s vypnutými přepínači: 634 revizí, špička 5 939 MiB.
- Restore a Fork na FAX, 76 turnajů otevřených po jednom se stejným obsahem jako celý přehled.
- 24 testů Adminu ve skutečném prohlížeči, které dosud žádné workflow nespouštělo. Teď je spouští nové.
- Nezávislá revize, 8 nálezů, 6 opravených a 2 popsané jako meze.

### Všechny noční větve dohromady (zkušební spojení, není na GitHubu)

- #2405 až #2411, stav větví ze 7:00, všechny přepínače zapnuté, `VERIFIED_HEADS=process`, na kariéře FAX (S0 a celá S1, jedna turnajová sezona): stejná identita i sport jako #2406, stejný Restore. Celý běh 751 s, špička 3 813 MiB, databáze 480 MiB, bez hustého uložení 764 MiB. Vedle běžel jeden test, čas proto není párové měření. Párová čísla jsou v části 4. Bez `SEALED_MATCHES`, který se týká jen stránek Adminu a Vieweru. Pozdější malé změny větví tento běh nezahrnuje, ani opravu paměti při otevření z #2410. Konečné verze se mezi sebou slučují.
- Násilné ukončení se všemi přepínači včetně `VERIFIED_HEADS=stored`: 8 pokusů, z toho 4 kolem Save. Databáze prošla kontrolou integrity a dohraná kariéra má stejnou hlavu, kořen i stav jako nepřerušená.
- Testy Gen II se všemi novými přepínači: celá sada na mezistavech spojení, na konečném jen cílené testy. Všech 29 selhání mělo jen pět druhů příčin. Jedna byla skutečná chyba v #2408 (viz část 6), ostatní byly testy s náhradními objekty nebo testy, které měří chování bez přepínače. Jeden z nich zůstává na spojení #2407 a #2409: `test_kept_reader_serves_equal_pages_and_never_outlives_a_write` počítá opakované důkazy, které `VERIFIED_HEADS` odstraňuje. Stačí v něm tento přepínač vypnout.
- Testy Gen II na konečném spojení s vypnutými přepínači: 204 z 214 souborů hotových, 1 717 testů prošlo, 19 přeskočeno, žádné selhání. Zbývají dlouhé testy Forku, jejich výsledek bude v komentáři u #2399

### Ostatní PR na konečných verzích

| PR | Stav |
|---|---|
| #2405 | Fast CI zelené na `59ceb014`. SonarCloud červený kvůli dvěma nálezům v nástrojích CI, zneužitelná cesta se nenašla |
| #2406 | všechny spuštěné kontroly zelené na `cc38ba2a`, pozdější commity mění jen dokumenty |
| #2407 | Fast CI Final, Windows, Linux, ARM a Chromium zelené na `87194a72`. Navíc 33 testů čtení Adminu a Vieweru na Windows |
| #2408 | Fast CI Final, Windows, Linux, ARM a prohlížeč zelené na `4d8b8a94`. Úplný Replay S0 a S1 bez přepínačů prošel (634 revizí, 5 890 MiB) |
| #2409 | regrese s `stored`: 1 181 testů prošlo, 18 přeskočeno, většina před posledními opravami. Fast CI na `b6b21535`: všechny testy včetně 13 kritických částí prošly. Červená je jen závěrečná kontrola, protože se během běhu posunul základ, větev #2406 s tímto dokumentem |
| #2410 | cílené testy a nezávislá revize prošly, Fast CI na `84e137df` běží. Závěrečná kontrola může být červená ze stejného důvodu jako u #2409 |
| #2411 | 51 testů auditu a Replay prošlo. Fast CI Final zelené na `58c5bd52` |

### Co ověřené není

- Skutečná velká kariéra v aplikaci pro Windows a celá sezona na Windows.
- Úplná regrese nad #2407, #2408, #2409, #2410 a #2411. Mají Fast CI a cílené testy.
- Deset sezon s nočními větvemi. Změřené jsou na #2399.
- Více než deset sezon a úplný Replay více než pěti sezon.
- Spojení všech větví na GitHubu. Existuje jen místně, v souborech projektu je jako `night-joint-tree.bundle`.
- Opravy #2409 po druhé nezávislé revizi už další revizi neměly.
- Jiný seed než `2030001` pro FAX.

## 4. Výkon před a po

Každý řádek je samostatné měření. **Procenta se nesmějí sčítat ani násobit**, základy se liší.

| Co | Před | Po | Podmínky |
|---|---:|---:|---|
| S0 a celá S1, přepínače vypnuté | 2 016 s | 1 291 s | #2388 proti #2399, dva stroje |
| S0 a celá S1, kombinace C | 2 016 s | 960 s | stejné |
| Špička paměti celého stromu | 7 966 MiB | 2 997 MiB | stejné, kombinace C |
| S0 a celá S1 od založení | 1 298,9 s | 657,4 s | #2406 proti #2408, přihlášky v2, jeden nečinný stroj, po sobě |
| S3, týdny 1 až 15, příkazy | 319,3 s | 168,5 s | stejné, opačné pořadí, špička 2 533 → 2 973 MiB |
| Sestavení Finals | 53,1 s | 10,6 s | #2403 v #2406, běhy současně |
| První přehled Adminu, konec S1 | 130,2 s | 1,1 s | #2406 |
| Otevření kariéry i s prvním přehledem, konec S3 | 169 / 162 s | 50 / 49 s | #2407, pořadí před, po, po, před |
| Uložený žebříček, konec S3 | 45 / 45 s | 0,10 / 0,10 s | stejné |
| Čtyři dokončené turnaje po jednom | 27,7 / 29,1 s | 7,7 / 7,7 s | stejné |
| Viewer, stránka hráčů | 205 / 218 s | 0,12 / 0,13 s | stejné |
| Krok obsluhy v S2 | 10,2 s | 5,8 s | #2407, přihlášky v1 |
| Další otevření, konec S3 | 49,7 s | 2,3 / 2,9 s | #2409, `process` / `stored` |
| První Restore, konec S3 | 127 s | 69 / 79 s | #2409, `process` / `stored` |
| Úplný Replay, konec S3 | 5 498 s | 1 886 s | #2411, tři procesy, strom 6 904 MiB, **nepárové** |
| Windows, začátek kariéry | 235,3 s | 159,6 s | #2408, pořadí A B B A, jen čtyři nové přepínače |
| Fast CI, součet práce strojů | 199,5 min | 95,7 min | #2405 |

Celková sezona, jeden příkaz a jedno čtení jsou různé veličiny. Hodnota 657 s je zrychlení celé sezony, hodnoty z Adminu jsou jednotlivá čtení.

## 5. Dlouhé kariéry

Přirozená FAX kariéra, 1 040 hráčů, 61 týdnů a 76 turnajů za sezonu, přihlášky v2, kombinace C, kód #2399 bez nočních větví, jeden stroj GitHubu (51472524375):

| Po sezoně | Simulace této sezony | První otevření | Restore před poslední Finals | Otevření po Restore | Špička paměti při otevření |
|---|---:|---:|---:|---:|---:|
| 1 | 1 389 s | 62 s | 29 s | 13 s | 1 481 MiB |
| 3 | | 190 s | 95 s | 137 s | 1 996 MiB |
| 5 | 1 459 s | 352 s | 168 s | 278 s | 2 740 MiB |
| 10 | 1 550 s | 714 s | 431 s | 654 s | 4 809 MiB |

- **Deset sezon je dohraných** a pokračování do dalšího týdne prošlo po každém otevření i Restore. Kariéra má 5 738 revizí.
- **Simulace roste jen mírně**, o 12 % za devět sezon. Většinu rozdílu tvoří přechody týdnů.
- **Databáze roste rovnoměrně**, asi o 755 MiB za sezonu, po deseti sezonách má 7 614 MiB. Kvadratický růst se neobjevil. WAL měl nejvýš 12,5 MiB. Husté uložení z #2410 ji po dvou celých sezonách zmenšilo z 1 562 na 962 MiB. Simulace je s ním ale o 3 až 8 % pomalejší, CPU asi o polovinu vyšší a Restore o 50 až 60 % pomalejší (51506870963, obě pořadí, stejná identita). Proto ho nedoporučujeme jako výchozí.
- **Otevření a Restore rostou rychleji než počet sezon.** Právě to řeší #2409, na deseti sezonách ale zatím změřené není.
- **Paměť při otevření** rostla mezi pátou a desátou sezonou asi o 400 MiB za sezonu. Odhadem by limit 8 GiB překročila kolem 18. sezony, tedy před povinnými 25. Hlavní příčina je nalezená a v #2410 opravená bez přepínače: kontrola losů držela v paměti úplné žebříčky všech minulých sezon. Po třech sezonách klesla špička z 1 915 na 1 610 MiB. Po deseti sezonách oprava změřená není.
- **Úplný Replay pěti sezon** bez audit anchoru prošel: 2 902 revizí, 8 977 s, špička 3 370 MiB. Zapnutý byl jen `COMPACT_HISTORY` a kompilovaný zapisovač.
- Replay deseti sezon ani kariéra s 25 sezonami se neměřily.

## 6. Nalezené a opravené chyby

| Chyba | Druh | Stav |
|---|---|---|
| Pomocný proces z #2403 a čtečky z #2404 počítaly paměť, jako by druhý neběžel | chyba souhry | opraveno v #2406 |
| `terminate()` a neomezené `join()` mohly zablokovat hlavní proces | chyba produkčního kódu | opraveno v #2406 |
| `L5Store.close()` v #2408 načítal starou databázovou vrstvu i s vypnutými přepínači, studený Replay kvůli tomu selhal | chyba produkčního kódu, odhalilo ji až společné spojení | opraveno v #2408, `6f19a9a9` |
| #2408 nechal po každém zápase asi 0,4 MiB v paměti | únik paměti | opraveno v #2408 |
| Viewer odmítl turnaj, který sdílel slot s Finals (409) | chyba produkčního kódu | opraveno v #2407 |
| Kariéra ručila za svůj soubor i po cizím zápisu | chyba produkčního kódu | opraveno v #2407 |
| Kontrola losů držela při otevření úplné žebříčky všech minulých sezon | růst paměti | opraveno v #2410 |
| Volitelné husté balení mohlo při téměř plném disku shodit platný Save | chyba produkčního kódu | opraveno v #2410, balí se až po COMMIT |
| Dvě závažné chyby první verze režimu `stored` | chyba kontroly integrity | modul přepsaný, #2409 |
| Tři testovací soubory zapisovaly do sdílené konfigurace a dva testy procházely jen díky tomu | závislost na pořadí | opraveno v #2405 |
| Test padded pair v režimu `verify` bez kompilovaného zápisu | nesprávná testovací podmínka | opraveno v #2406 |
| Občasný pád testu aplikace na Windows (`ERR_NO_BUFFER_SPACE`) | chyba Chromia, ne enginu | opraveno v #2399 novějším Playwrightem |
| Test FAX `seven` na GitHubu nikdy nedoběhl | nesprávná testovací podmínka | opraveno v #2406, prošel (51507643526) |

**Oprava dřívějšího tvrzení:** v #2399 jsem napsal, že `seven` a část 8 přerušily výpadky strojů. To bylo špatně. Stroj zanikl pokaždé na stejném místě. Test držel v paměti proces, který kariéru odehrál, a vedle něj ji druhý proces celou načítal. Hraní potřebuje až 13 709 MiB a studené čtení až 14 207 MiB, stroj má 16 GB. Studené čtení samo prošlo a s opravou, kdy procesy běží po sobě, prošel celý test. Trvá 2,5 až 3 hodiny a nemá skoro žádnou rezervu paměti, může proto znovu spadnout. Jde o starší cestu uložení, ne o Generation II. Výpadkem byla jen část 3, která skončila po 17 minutách uprostřed běžných testů.

### Nezávislá revize společného stromu

Hledala jen chyby, které vzniknou až spojením. Žádnou změnu uložené identity ani přijetí poškozených dat, které engine bez přepínačů odmítne, nenašla. Zkusila 101 pozic malé kariéry v pěti režimech, selhání uprostřed Save, Fork, Restore, poškozená těla záznamů i zfalšovaný výsledek pomocného procesu. Ten odhalí až Replay, ne otevření, a to s přepínači i bez nich. Potvrdila jednu ztrátu výkonu: když při prvním náhledu chybí paměť, pomocné procesy pro zápasy se do zavření kariéry už nespustí. Neověřila Windows, celé HTTP rozhraní Adminu ani velkou kariéru.

## 7. Co nepomohlo

- **#2375** (starší paralelní zápasy): výsledky seděly, přínos zanikl v rozptylu měření. #2408 jeho myšlenku přebírá, předává ale přesné objekty místo JSON.
- Komprese slotů v dalším vlákně ještě před Save: pod 1 %.
- Čtení všech rozhodnutí o přihláškách jednou dávkou: seznam turnajů zůstal kolem 10 s. Pomohlo až čtení po stránkách.
- Přímý zápis hráčů pro otisk slotu: kolem 1 %.
- Pevné nové váhy oddílů Fast CI: úspora nejvýš asi dvě minuty.
- První verze opakovaného použití otisků v #2405 zasáhla i audit FAX, po revizi je zúžená.
- Vlastní hledání dlouhých shod v C++ před kompresí a xz přímo při Save slotů: malý přínos nebo příliš dlouhý Save.
- Paměť minulých Finals v #2410: vedle vyhledání klíče z #2407 nic nepřinášela, proto je odstraněná.
- Jedna společná výchozí kariéra pro 13 testů Forku: úspora pod 1 % sady a testy by na sobě začaly záviset.

## 8. Zbývající úzká hrdla

1. **Slot je nejmenší jednotka čtení.** Jeden zápas má asi 730 KB JSON a leží uvnitř celého slotu. Dokončený turnaj se proto v Adminu otevírá 1 až 5 s se všemi přepínači, jinak až 25 s. Další skok vyžaduje samostatně uložené zápasy, tedy nový formát pro nové kariéry.
2. **Simulace nemá jedno velké hrdlo.** Žádná položka nepřesahuje asi 15 %. Samotný výpočet zápasu trvá kolem 79 ms.
3. **Růst otevření a jeho paměti.** Po deseti sezonách trvá otevření bez nočních větví asi 12 minut a potřebuje 4 809 MiB. I s `stored` se při otevření čtou bajty celé historie, na konci S3 asi 2,1 GB.
4. **Otevření kariéry a dlouhá čtení blokují server.** Celá starší sezona jedním dotazem trvá asi 130 s.
5. **Web přijme portfolio nejvýš s 24 turnaji**, celou referenční kariéru FAX proto zatím nezobrazí.
6. **Starší cesta uložení bez Gen II** překračuje 8 GiB. Test `opening` potřebuje přes 10 GB pro celý strom procesů, `seven` až 14 207 MiB.

## 9. Rizika a doporučené pořadí integrace

1. **#2399** jako merge commit, přepínače vypnuté. Zachová se vazba na zdrojové PR.
2. **#2406.** Přináší i opravu testu `seven`. Pozor, #2402 mění odpověď Adminu i s vypnutými přepínači.
3. **#2405.** Ostatní větve pak ve Fast CI potřebují polovinu strojů. Při začlenění odebrat větev `zw37xm` ze spouštění `gen2-integration-regression.yml`.
4. **#2407.** Zapínat nejdřív `SAVED_READER`. `SEALED_MATCHES` mění model důvěry: stránka turnaje kontroluje otisk zápasu, ne každou výměnu, a poškození v pozdějším slotu téhož úseku na ní nemusí být vidět. Najde ho Replay.
5. **#2408.** Nejdřív přepínače bez pomocných procesů, potom `MATCH_WORKERS`.
6. **#2409** a **#2411**. Zapínat nejdřív jen `process`. `stored` mění model důvěry a potřebuje samostatné rozhodnutí.
7. **#2410**. Nejcennější je oprava paměti při otevření, může jít i dřív. Husté uložení nechat vypnuté.

Textové konflikty mezi větvemi jsou malé a známé:

- `native_creation.validate_origin`: kontrola živých zdrojů musí projít přes `verified_heads.check`, ale jen když `rt.display_only` neplatí.
- `l5store.put_blob`: týdenní text jde do `dense`, ostatní do `threaded_deflate`.
- `l5store.close`: nejdřív pomocné procesy, potom `dense`, nakonec databáze.
- `l5store.py`, atributy třídy: `read_trace` a `writable` z #2409 vedle `dense` z #2410.
- `calendar_continuation_match.py`, `runtime_l5.py` a `gen2-hybrid-platform.yml`: sjednotit obě strany.

Hlavní rizika:

- **Windows.** Změřený je jen začátek kariéry. Celá sezona ani velká kariéra v desktopové aplikaci neběžely.
- **Důvěra pomocnému procesu.** Zápas spočítaný vedle ověří až režim `verify` nebo Replay.
- **Replay po částech je blízko limitu**, na konci S3 6 904 z 8 192 MiB.
- **Paměť u velmi dlouhých kariér.** Čtečky historie vždy povolí nejméně dva procesy a nepočítají pomocníky jiné otevřené kariéry. Limit 8 GiB tam nikdo nezměřil.
- **Jeden seed.** Shoda A, B a C stojí na jednom seedu a jedné celé sezoně.
- **Replay používá stejný doménový kód jako hra.** Odhalí chybu ukládání a optimalizace, ne chybu ve společném pravidle.
- **Počet přepínačů.** Je jich přes dvacet a všechny kombinace nikdo neotestuje.

## 10. Vlastní názor na architekturu

- **Základ je zdravý.** Neměnné otisky, explicitní Save a úplný Replay dovolily přes noc změnit skoro každou pomalou cestu a pokaždé prokázat stejný výsledek.
- **Přepínače se musí začít ubírat.** Každý byl rozumný, dohromady ale tvoří nepřehledný systém. Po začlenění bych z ověřené kombinace udělal jeden pojmenovaný profil a jednotlivé přepínače postupně odstranil spolu se starou cestou.
- **Procesů na pozadí je příliš mnoho druhů.** Zápasy, Finals, čtečky archivu i historie si paměť hlídají každý zvlášť. #2406 je zastřešuje, lepší by byl jeden správce procesů s jedním rozpočtem.
- **`runtime_l5.py` a `l5store.py` jsou místo, kde se potkávají všechny změny.** Skoro každý konflikt i chyba spojení vznikly tam. Zaslouží rozdělit podle odpovědnosti, bez změny chování.
- **JSON je hlavní cena.** Většina optimalizací jen obchází opakované psaní, čtení a kontrolu téhož textu. Příští formát by měl mít malé samostatně ověřitelné záznamy.
- **Stohování PR má hranici.** Chybu v zavírání kariéry nenašla žádná větev samostatně. Spojovat je potřeba průběžně, ne až nakonec.

## 11. Doporučený další postup

1. Radim rozhodne o začlenění #2399.
2. Hned po něm nastavit Fast CI Final jako povinnou kontrolu `buuk`.
3. Začlenit #2406 a #2405, potom ostatní po jednom, vždy s kariérou FAX přes S0 a celou S1 a s porovnáním identity.
4. Ověřit profil se zapnutými optimalizacemi ve Windows aplikaci na skutečné velké kariéře.
5. Rozhodnout o modelu důvěry `VERIFIED_HEADS=stored` a `SEALED_MATCHES`.
6. Zopakovat deset sezon s nočními větvemi, hlavně kvůli paměti a času otevření. Potom povinných 25 sezon.
7. Teprve potom navrhnout formát se samostatně uloženými zápasy.
