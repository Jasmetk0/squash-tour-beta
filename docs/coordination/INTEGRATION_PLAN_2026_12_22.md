# Plán integrace otevřených PR · 22. 12. 2026

Podklad pro Radima a hlavního technického koordinátora. Dokument nic neschvaluje: každý merge a každé
zavření PR rozhoduje Radim. Žádné PR ani issue nebylo zavřeno a do `buuk` se nic nemergovalo.

Souhrn celého bloku s výsledky a doporučeními: [DEVELOPMENT_BLOCK_SUMMARY_2026_12_22.md](DEVELOPMENT_BLOCK_SUMMARY_2026_12_22.md).

Kompletní tabulka všech PR: [INTEGRATION_PR_TABLE_2026_12_22.md](INTEGRATION_PR_TABLE_2026_12_22.md).

## Závěr

1. **Integrovat jako jeden celek přesný commit #2360** (`fb734d9d9186ad0b1545d212836a460d93d78c12`), ne 67 PR
   postupně. `buuk` (`fa4cd02d`, 15. 12.) je jeho přímý předek a výsledek merge je bajtově shodný se stromem #2360,
   takže důkazy naměřené na tomto SHA platí i po začlenění.
2. **Široká akceptace na tomto SHA byla 22. 12. doplněna bez jediného selhání.** Prošlo všech 11 spuštěných workflow,
   včetně dvou celých sezon W52, W61 a W80. Předtím naposledy prošla na #2353 a #2356.
3. **Použít merge commit, ne squash.** Squash by zrušil ancestry: 67 obsažených PR by se nedalo ověřit přes Git a
   navazující #2371, #2376, #2379 a #2381 by se musely přeskládat.
4. **#2107 po merge nezavírat.** Oprava #2295 je v kandidátovi, ale řeší jen část. Zbytek je v #2378 a na něm postaveném #2377.
5. Po začlenění lze zavřít 48 PR, jejichž obsah už kandidát nebo #2371 má, a po namátkové kontrole dalších 26.

## Stav

| | Hodnota |
| --- | --- |
| Otevřená PR při inventuře | 359, z toho 350 draftů |
| Kandidát #2360 proti `buuk` | 347 commitů, 921 souborů, +193 729 / −6 603 |
| Vrchol řetězce #2371 proti `buuk` | 382 commitů, 939 souborů, +196 189 / −6 611 |
| Otevřená PR obsažená v #2360 | 67, v #2371 dalších 5 |

| Skupina | Počet | Návrh |
| --- | ---: | --- |
| A · součást #2360 | 67 | uzavřou se začleněním kandidáta |
| A+ · mezi #2360 a #2371 | 5 | vlna 3 |
| A0 · už v `buuk` (#1809, #1810) | 2 | zavřít |
| B · obsah převzat | 48 | zavřít po začlenění |
| B2 · převzato v přepracované podobě | 26 | zavřít po namátkové kontrole |
| C · integrovat po kandidátovi | 6 | vlny 2 až 4 |
| H · správné, bez prokázaného zrychlení | 6 | odložit |
| P · měření nebo důkaz (#2368, #2372, #2375) | 3 | neintegrovat, výsledky zachovat |
| T · testy Suite 2.2 mimo kandidáta | 18 | vlna 5, podle předání v #2242 |
| D · samostatné funkční a datové směry | 38 | rozhoduje Radim |
| O · dokumentace a rozhodnutí vlastníka | 11 | rozhoduje Radim, #2056 nezavírat |
| R · výzkum tenisových dat | 44 | mimo engine, čeká na práva a schválení dat |
| E · nahrazené experimenty a diagnostika | 85 | archivovat |

## Kandidát #2360

**Ověřeno na přesném SHA**

- Fast CI včetně všech 13 kritických částí je zelené.
- [Celosezónní FAX](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51041860070): 1 040 hráčů, S0 a S1,
  přesná shoda identit. S1 2 496,4 → 2 171,6 s (−13,01 %), S0+S1 −11,52 %, CPU −11,66 %, databáze v obou větvích
  888 201 216 B. Jde o jeden pár, rozptyl tedy neznáme. Cold reopen 95,4 s, Restore 45,7 s.

- Široká akceptace spuštěná ručně 22. 12. na nezměněné větvi #2360:

| Workflow | Výsledek |
| --- | --- |
| [Native Global Slots](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51148637461) (W52, W61, W80) | prošlo |
| [Native Groups Global Slots](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51148642548) | prošlo |
| [Native Full Simulation](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51148649531) | prošlo |
| [Native Tour API](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51155816776) | prošlo |
| [Native Tour Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51155821994) | prošlo |
| [Saved Revision Branch Review](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51155805281) | prošlo |
| [Managed Viewer Browser](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51155831339) | prošlo |
| [Windows preview](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51155826465) | prošlo |
| [W30 internal acceptance](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51148658235) | prošlo |
| [Native career season and follow](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51148653025) | prošlo včetně dvou celých sezon W52, W61 a W80 |
| [Calendar internal acceptance](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51155810968) | prošlo |

**Chybí nebo je slabé**

| Mezera | Proč na ní záleží | Co stačí |
| --- | --- | --- |
| Frontend testy se na #2360 přeskočily | #2357 a #2358 měnily `browserRoutes` a `ManagedGen2Pages` | Úloha frontend v PR kandidáta. Na #2378, který #2360 obsahuje, prošla |
| Paměť 8 002 MB při limitu 8 GiB | Rezerva zhruba 2 % při celé sezoně | Přeměřit složení s `57b9f9bc`, #2381 a #2379. Podle #2379 klesá špička přihlášek na Finals v S1 W55 z 8 096 na 2 765 MiB |
| Jediný celosezónní pár | Neznáme rozptyl zrychlení | Stačí pro shodu, ne pro přesné procento |
| Zbylé browserové scénáře Full Simulation a hybridních turnajů | Spouští se až na Ready | Doběhnou v PR kandidáta |

Rozdíl runtime mezi široce ověřeným #2353 a #2360 je malý: 9 souborů, +111 / −15. Většina PR od #2280 do #2338 a dvojice #2344 a #2346 mají na své
hlavě červené Fast CI, takže se nehodí k samostatnému merge. Zelená řada začíná na #2347.

## Pořadí integrace

Přesné provedení, akceptační podmínky a návrat zpět popisuje #2383
(`docs/coordination/INTEGRATION_RUNBOOK_2026_12_22.md`). Tento plán vysvětluje pořadí a zařazení.

Pořadí bylo zkoušeno postupným `git merge-tree` od `buuk`. Vlny 1 až 4 projdou bez konfliktu s výjimkou #2299 a jednoho importu
u #2379 po #2381, viz souhrn.
Čistý textový merge neznamená ověřené chování, každá vlna potřebuje vlastní CI.

### Vlna 0 · Rozhodnutí a příprava

- Radim potvrdí #2360 jako kandidáta. Větev se zmrazí, nové optimalizace do ní nepatří.
- V popisu #2295 nahradit „Fixes #2107“ za „Part of #2107“. PR míří přímo na výchozí větev, takže by jeho začlenění
  issue předčasně zavřelo.
- Pravidla pro `buuk` vyžadují PR, ale žádnou povinnou kontrolu. Fast CI Final doporučuji přidat jako povinnou až po
  vlně 1, protože dnešní `buuk` tuto úlohu nemá.

### Vlna 1 · Kandidát

1. Jedno PR s hlavou přesně `fb734d9d` proti `buuk`.
2. Přepnout na Ready. Doběhnou frontend, prohlížečové scénáře a další workflow vyjmenovaná v #2383.
3. Po Radimově souhlasu merge commit.
4. Samostatným PR odstranit čtyři jednorázová workflow, která přijdou s kandidátem: `gen2-absent-slot-source`,
   `gen2-four-full`, `gen2-managed-native-entry` a `gen2-native-early-three` (všechna s koncovkou `-20261222.yml`).
   Spouští se jen pushem do vlastních větví. Mazání před merge by změnilo ověřené SHA.

### Vlna 2 · Dokončení #2107

1. **#2378** přenáší #2110 na kandidáta: kontrola původního a cílového data, výslovná oprava, znovuověření přihlášek
   a kvalifikace. Zároveň je to jediná ověřená cesta, jak opravit už uloženou chybnou událost.
2. **#2377** (postaveno na #2378) odmítne migraci kariéry s uloženou událostí mimo kalendář Runu. Bez #2378 by
   zablokovaná kariéra neměla nápravu, proto až druhé nebo obě společně.
3. Potom lze zavřít #2110 a posoudit zavření #2107.

### Vlna 3 · Výkon nad kandidátem

1. **#2371** (obsahuje #2361, #2362, #2363, #2367, obsah #2369 a změnu runtime z #2368). Runtime 5 souborů, +133 / −14, nové
   přepínače jsou vypnuté. W14 ABBA −5,21 % celého benchmarku.
2. **Větev `verify/gen2-sequential-recovery-memory-20261222`** (`57b9f9bc`): oprava životnosti v benchmarku. Špička po
   Restore klesla z 12,6 na zhruba 5,12 GiB. Je základem vlákna A i #2379.
3. **#2381** (vlákno A): rychlejší otevření kariéry a Restore. Na W14 ve čtyřech bězích ABBA cold reopen −65 %, audit
   −48 %, Restore −60 % při stejných identitách. Vyžaduje nové sestavení kompilovaného modulu.
4. **#2379** (vlákno B), až po #2381: na jeho kodér spoléhá a naměřené výsledky platí pro složení obou. Procesorový čas
   příkazů −54 % (S1 W7 a W8) a −64 % (S2 W1 a W2). Přepínače jsou vypnuté.
5. **#2376** odložené ukládání neúplných slotů. Fast CI, migrace i platformy prošly 22. 12. Chybí celosezónní důkaz.

   Čísla vláken A a B jsou převzatá z jejich PR, zde nebyla opakována. Všechna tři PR mění `runtime_l5.py`. Složení
   v tomto pořadí je bez konfliktu, ale potřebuje společný běh testů.
6. Teprve složený celek má dostat jeden celosezónní běh A/B/C (#2372). Zapnutí přepínačů je samostatné rozhodnutí.

### Vlna 4 · Malé nezávislé opravy

| PR | Obsah | Stav |
| --- | --- | --- |
| #2299 | bezpečné načítání konfigurace a chybové odpovědi API | konflikt v `admin_calendar_tour.py`, dvě červené kontroly, nutný port |
| #2094 | profily ATP přes přelom roku | bez konfliktu, bez selhání, ale Fast CI Final na hlavě není |
| #2097 | rychlejší studené čtení ve stock enginu | bez konfliktu, selhává jen CodeScene, přínos v Gen II neověřen |
| #2090 | body z kvalifikace a hlavní soutěže v souhrnu sezony | bez konfliktu, selhává doplňková kontrola |

### Vlna 5 · Testy Suite 2.2

Sjednocení #2257 už v kandidátovi je. Zbývajících 18 PR přináší hlavně testy, které kandidát nemá. Postupovat podle
předání v #2242 a brát po jednom; #2216, #2222, #2224, #2227, #2228 a #2190 mají konflikty.

## Co zatím neintegrovat

- **#2334, #2343, #2364, #2365, #2373, #2374**: výsledky jsou bajtově shodné, ale celkový čas se podle jejich vlastních
  měření nezměnil měřitelně. Přidávají kód bez doloženého přínosu. #2334 má navíc červené Fast CI.
- **#2375** (paralelní MatchEngine): vlastní směr hlavního koordinátora. Review našlo chybu uvolnění limitu workerů při
  neúspěšném startu a neklasifikovaný JSON blokuje Fast CI.
- **#2362**: závěr měření zní ponechat kompresi na úrovni 6. Výchozí chování se nemění.

## Import kalendáře: #2295 a #2107

| Situace | #2295 | Po #2377 a #2378 |
| --- | --- | --- |
| W58 do Runu s W52, nový import | odmítne | odmítne, nebo nabídne výslovnou opravu data |
| W61/37 týden 10 do W52/1, stejné číslo a jiné datum | tiše přijme | odmítne bez výslovného potvrzení |
| Sezona mimo horizont Runu | tiše přijme | odmítne |
| Přihlášky a kvalifikace po posunu data | neřeší | znovu ověří |
| Událost uložená před opravou, `plan-migration` | bez varování | blokuje a vypíše důvody, i u forků |
| Událost uložená před opravou, `migrate` | zkopíruje do Gen II | odmítne, zdroj nezmění |

Poslední dva řádky byly reprodukovány na Runu uloženém na `buuk` a migrovaném na #2371. Všech 80 událostí skutečného
FAX kalendáře 2000/2001 kontrolou projde, stávající FAX kariéry tedy #2377 neblokuje.

Uloženou chybnou událost opraví nový import téhož balíčku s výslovným datem a Save, kariéra pak migruje. Test je
v #2377. Zbývá:

- nativní fork takto opravit nelze a zůstává blokovaný,
- společný model kalendáře nepodporuje týdny nad 61, takže Run s W80 událost v týdnech 62 až 80 nepřijme,
- #2377 nehlásí uloženou sezonu mimo horizont Runu, protože horizont lze prodloužit.

## Blokery

| Bloker | Vlastník |
| --- | --- |
| Potvrzení kandidáta a způsobu merge | Radim |
| Frontend a zbylé browserové scénáře v PR kandidáta | hlavní koordinátor |
| Paměťová rezerva celé sezony | vlákno A a #2372 |
| Rozdíl identit mezi Windows a Linuxem | Dot, zde neřešeno |
| Licence, práva k ATP a dalším datům (#2252, skupina R) | Radim |
| Obsahové rozhodnutí o Masteru a roadmapě (#2188, #2191, #2256, #2258) | Radim |

SonarCloud hlásí selhání na #2356 a #2371. Jeho nálezy nebyly posouzeny.

## Kandidáti k uzavření

Radim 22. 12. rozhodl, že #2164 a #2368 zůstávají otevřené a že se zatím nic nemerguje ani nezavírá. O konečné
integraci rozhodne po dokončení ostatních vláken, zejména #2381 a #2379.

Jde o návrh. U skupiny B zavírat až po vlně 1, u #2369 po vlně 3.
Větve skupin B, B2 a E nemazat: stojí na nich otevřená #2194, #2084, #2117 a #2165.

- **Hned (A0):** #1809, #1810.
- **B, obsah převzat:** #2369, #2355, #2327, #2326, #2325, #2324, #2314, #2313, #2309, #2308, #2307, #2306, #2279, #2278, #2277, #2276, #2275, #2274, #2273, #2272, #2268, #2257, #2253, #2251, #2234, #2232, #2230, #2229, #2223, #2220, #2218, #2215, #2214, #2213, #2212, #2211, #2210, #2208, #2206, #2205, #2204, #2202, #2201, #2200, #2199, #2198, #2196, #2195.
- **B2, přepracováno:** #2335, #2310, #2265, #2260, #2259, #2254, #2247, #2189, #2169, #2124, #2122, #2120, #2111, #2109, #2108, #2101, #2098, #2095, #2091, #2089, #2086, #2085, #2083, #2080, #2075, #1804.
- **E, archivovat:** nejnovější jsou #2366, #2341 a #2331, dále experimenty Gen II-L5 (#2031 až #2144), pokusy o rychlost
  (#1981 až #1992) a diagnostika Saved v2 (#1805 až #1958). Úplný seznam je v tabulce. #2184 jeho autor doporučuje
  ponechat jako vypnutý experiment.

**Zůstávají otevřené podle rozhodnutí Radima:** #2164 (paralelní předávání výsledků, které kandidát nemá) a #2368
(měřicí nástroj, který v řetězci chybí; změnu runtime už řetězec má).

U skupiny B2 byly ručně porovnány bezpečnostní kontroly u #1804 a #2091. U skupiny B totéž u #2198, #2204 a #2212.
Všechny jsou v řetězci přítomné v novější podobě.

## Metoda a omezení

- Ancestry všech hlav, `git patch-id --stable`, `git merge-tree` každého PR proti `buuk`, #2360 a #2371.
- Porovnání řádků přidaných každým PR se stromem #2371. Shoda řádků dokládá převzetí textu, ne shodu chování.
- Výsledky CI podle check-runs na hlavě každého PR.
- Skupiny D, E a T nebyly jednotlivě recenzovány.
- Čistý textový merge nestačí: #2377 a #2378 se spojily bez konfliktu, ale test #2377 ve spojení selhal. Je opraven.
- Nezávislé review #2377, #2378 a seznamů k uzavření proběhlo 22. 12., nálezy jsou zapracované. Starší FAX PR ve skupině
  B2 (#2075 až #2124, #2189, #2247) jednotlivě ověřená nejsou.
- Test `test_source_calendar_applies_to_run_and_projects_without_live_link` jednou selhal na „server did not start“, na
  další hlavě prošel. Testovací server má na start 10 s; zda šlo o pomalý start nebo obsazený port, není doloženo.
