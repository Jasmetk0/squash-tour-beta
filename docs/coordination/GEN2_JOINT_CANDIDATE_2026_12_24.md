# Společný kandidát Gen II, 24. 12. 2026

Draft PR #2412, větev `claude/project-thread-8526wd-joint`, přímo proti `buuk`
(`fa4cd02d` je přesný předek). Navazuje na `GEN2_NIGHT_SUMMARY_2026_12_24.md`
a na kontrolu hlavního koordinátora v #2399 (komentář 8030054341).

Nic není začleněné do `buuk`. Všechny experimentální přepínače jsou ve výchozím
stavu vypnuté. Výsledky na konečném commitu jsou v popisu PR, protože je nelze
zapsat do commitu, který se teprve testuje.

## 1. Co strom obsahuje

Každý krok je merge commit a jeho druhým rodičem je přesně ta verze zdrojového PR,
která byla ověřená samostatně. Historie zdrojových PR tím zůstává celá.

| Krok | PR | Verze | Přináší |
|---|---|---|---|
| 1 | #2399 | `9abf0938d` | základ Gen II |
| 2 | #2406 | `3bb7ed1d6` | #2402, #2403, #2404 a jejich souhra |
| 3 | #2405 | `59ceb0142` | rychlejší testy a CI, testy nezávislé na pořadí |
| 4 | #2407 | `87194a72d` | rychlý Admin a Viewer |
| 5 | #2408 | `4d8b8a94c` | paralelní zápasy, levnější kontroly a komprese |
| 6 | #2409 | `b6b21535d` | neověřovat znovu už ověřený archiv |
| 7 | #2411 | `58c5bd520` | úplný Replay po souběžných úsecích |
| 8 | #2410 | `b44804649` | menší paměť při otevření, volitelné husté uložení |
| 9 | #2407, pokračování | viz popis PR | kariéra se 76 turnaji v Adminu a v aplikaci pro Windows |

Pořadí vychází ze skutečných závislostí. #2411 obsahuje #2409. #2410 je poslední
z původních osmi, protože mění stejná místa ukládání jako #2408 a #2409.

Ručně řešené konflikty, všechny malé:

- `native_creation.validate_origin`: kontrola živých zdrojů jde přes
  `verified_heads.check`, ale čtečka uložené historie (`display_only`) ji nedělá.
- `l5store.put_blob`: týdenní text jde do `dense_archive`, ostatní do `threaded_deflate`.
- `runtime_l5.py`, `calendar_continuation_match.py`: importy a atributy třídy obou stran.
- `gen2-hybrid-platform.yml`: seznamy souborů a testů obou stran.

Zdrojové PR se po začlenění tohoto PR nesmí začlenit ještě jednou. GitHub je sám
označí jako začleněné, protože jejich verze budou předky `buuk`.

## 2. Opravy provedené až na společném stromu

1. **Paměť čteček historie.** Dvě čtečky kariéry s turnaji přes více týdnů se
   spustily vždy, bez ohledu na to, kolik už držel hlavní proces. Každá potřebuje
   až 1 920 MiB, takže od zhruba 4,1 GiB v hlavním procesu strom překročil 8 GiB.
   Teď se spustí, jen když se s hlavním procesem a známými pomocníky vejdou.
   Jinak se stejná historie přečte v hlavním procesu, pomaleji a se stejnými kontrolami.
2. **Port testovacího serveru.** Dva souběžné testovací procesy mohly dostat stejný
   port a test pak mluvil s cizím serverem. Projevilo se to jednou jako náhodná chyba 404.
3. **Test uložené čtečky** počítá opakované důkazy, které `VERIFIED_HEADS`
   odstraňuje. Tento přepínač si teď sám vypíná.
4. **Regrese v pěti režimech** místo čtyř: vypnuto s kontrolou kompilátu, vypnuto
   s čistým Pythonem, profil v režimu `verify`, profil zapnutý, a profil se všemi
   volitelnými přepínači mimo něj.

`HISTORY_ON_DEMAND` se v těchto režimech nezapíná globálně. Mění tvar odpovědi
přehledu a většina kontraktů čte přehled celý. Jeho vlastní testy ho zapínají samy
a běží proto v každém režimu spolu s ostatními přepínači.

## 3. Společný paměťový rozpočet pomocných procesů

Limit celého stromu procesů je 8 192 MiB.

| Pomocník | Nejvýš procesů | Počítá se na proces | Kdy se nespustí |
|---|---|---|---|
| zápasy (`MATCH_WORKERS`) | 4 | 192 MiB, rezerva hlavního procesu 1 536 | nevejdou se alespoň dva, nebo běží neznámý pomocník |
| Finals předem (`FINALS_AHEAD`) | 1 | 1 536 MiB, rezerva 1 536 | nevejde se, nebo běží neznámý pomocník |
| čtečky historie, týdenní | 4 | 1 280 MiB, rezerva 256 | nově i podle hlavního procesu a známých pomocníků |
| čtečky historie, turnaje přes více týdnů | 2 | 1 920 MiB, rezerva 256 | stejně |
| Replay po úsecích (`--workers`) | 3 | 2 560 MiB | samostatný program, hlavní proces jen čeká |

Čtečky historie a pomocník Finals se nepotkají: `give_way` ho předem zastaví.
Pomocníci zápasů mohou běžet vedle čteček a počítají se do rozpočtu. Rozpočet
platí pro jeden program. Dvě kariéry otevřené v jednom Adminu sdílejí jeden součet,
dva spuštěné programy o sobě nevědí.

Jde o rozhodnutí před spuštěním, ne o tvrdý strop. Paměť samotného hlavního procesu
rozpočet neomezuje.

## 4. Navržený společný výkonnostní profil

Všechny názvy mají předponu `SQUASH_GEN2_`.

| Skupina | Přepínače | Co ověřuje shodu |
|---|---|---|
| Základ (kombinace C z #2399) | `COMPLETED_RESULT_REUSE`, `CPP_WEEK_COMPOSITION`, `ENTRY_EVIDENCE_REUSE`, `PREPARED_APPLICATION_REUSE`, `SHARED_FIELD_SETS`, `TERMINAL_DIGEST_REUSE`, `WEEK_TEXT_REUSE`, `COMPACT_HISTORY`, `NATIVE_MATCH_RNG`, `STEP_GC_PAUSE`, `ARCHIVE_FACTS` | režim `verify`, kde existuje, a Replay |
| Simulace | `MATCH_WORKERS`, `THREADED_DEFLATE`, `CONTENT_GUARD`, `DRAW_PLAN_REUSE`, `FINALS_AHEAD` | režim `verify` a Replay |
| Otevření | `VERIFIED_HEADS=process` | režim `verify` |
| Admin | `HISTORY_ON_DEMAND`, `SAVED_READER` | porovnání s úplným přehledem v testech |

Mimo profil, podle rozhodnutí Radima vypnuté:

- `VERIFIED_HEADS=stored` a `SEALED_MATCHES` mění model důvěry.
- `FINALS_DIRECT_EVENTS` čte při otevření jen část archivu.
- `DENSE_ARCHIVE` mění uložený formát. Starší verze takovou kariéru neotevře.
- `INSPECTION_FINE_PARTS`, `ARCHIVE_READERS`, `REPLAY_READ_REUSE`: bez přínosu
  v tomto složení, nebo ubírají Replayi nezávislost.

Návrh zavedení:

1. Přidat jeden přepínač `SQUASH_GEN2_PROFILE=fast`, který nastaví celou skupinu.
   Jednotlivé přepínače zůstanou a mají přednost, aby šla jedna věc vypnout při hledání chyby.
2. Neznámou hodnotu profilu odmítnout při startu. Název zapsat do logu, ne do kariéry,
   protože profil nesmí změnit uloženou identitu.
3. Podporovat a testovat jen tři stavy: vypnuto, `fast` a `fast` v režimu `verify`.
   Ostatní kombinace zůstanou nástrojem pro vývoj.
4. Teprve potom samostatně rozhodnout o výchozím stavu.

Přepínač `SQUASH_GEN2_PROFILE` v tomto PR není. Je to návrh k rozhodnutí.

## 5. Zbývající rizika

1. **S vypnutými přepínači překročí FAX kariéra v Adminu 8 GiB.** Vypnuté přepínače
   znamenají starší, paměťově náročnější cesty. Na stromu `e3246677` (před opravou
   z části 2) v S2 W40 trvala první stránka po restartu 535 s se špičkou 8 339 MiB. Celá
   sezona proklikaná se zapnutými přepínači měla špičku 4 099 MiB. Čas i paměť jdou
   na čtení celé historie pro první pohled, které `HISTORY_ON_DEMAND` odkládá. Hrát
   76 turnajů v Adminu proto doporučuji jen s profilem. To je hlavní důvod rozhodnout
   o něm brzy.
2. **Náhoda nové kariéry závisí na technických údajích.** Ve výchozím režimu změní sport
   při stejném seedu název kariéry nebo formát přihlášek, protože čtyři losování používají
   `run_id`. Na verzi Pythonu závisí jen starší `checkpoint.v1`. Příčina, měření a návrh:
   `docs/testing/GEN2_SPORT_RNG_INDEPENDENCE_20261224.md`. **Radim rozhodl 24. 12.:** stejný
   seed, pravidla a vstupy mají dát stejnou kariéru v každé verzi Pythonu a na každém
   systému. Oprava přijde až po začlenění #2412 jako samostatný verzovaný kontrakt,
   existující kariéry si zachovají determinismus, Replay, Restore i Fork. Shoda celé
   sezony mezi operačními systémy ověřená není.
3. **Paměť a čas otevření u velmi dlouhých kariér.** Na kódu #2399 trvalo otevření po
   deseti sezonách 714 s se špičkou 4,8 GiB. Hodnoty společné verze měří samostatný běh.
4. **Pomocné procesy pro zápasy.** Výsledek spočítaný vedle nese otisk, ale znovu ho
   přepočítá jen režim `verify` nebo Replay.
5. **Shodu s #2388 drží jeden seed a jedna celá sezona.** Další seedy zkoušejí jen kratší testy.
6. **Replay používá stejný doménový kód jako hra.** Odhalí chybu ukládání a optimalizace,
   ne chybu v pravidle, které mají oba společné.
7. **Rozsah.** PR mění přes 1 100 souborů. Řádek po řádku ho nikdo celý nepřečetl.
   Důvěra stojí na zdrojových PR, testech, Replayi a shodných otiscích.

## 6. Kritické hodnocení architektury

**Co je silné.** Každý uložený krok je příkaz s přesným otiskem a celou kariéru lze bez
opory v uloženém stavu přepočítat. Díky tomu šlo spojit osm samostatných větví a jednou
sezonou zjistit, jestli se výsledek změnil. Tuhle vlastnost je potřeba chránit víc než rychlost.

**Co je slabé.**

1. **Přepínače místo rozhodnutí.** V `src` je přes třicet proměnných prostředí. Každá je
   rozumná samostatně, dohromady tvoří produkt, který nikdo nedefinoval. Chyby,
   které odhalilo až spojení větví, vznikly na jejich hranicích, ne uvnitř nich. Po rozhodnutí o profilu by
   se nevybrané cesty měly odstranit, ne držet napořád.
2. **Paměť roste s historií, protože hlavní proces drží Python objekty celé otevřené části.**
   Většina dosavadních optimalizací jen zmenšuje to, co se drží. Trvalé řešení je číst
   minulost z databáze po částech. Souvisí s formátem historie, který teď záměrně neměníme.
3. **Opakované dokazování.** Stejný neměnný záznam se ověřuje při otevření, náhledu,
   provedení i uložení. Čtyři z přepínačů řeší jen to, jak si pamatovat, že už je ověřený.
   Chybí jeden společný objekt „tento záznam je v tomto procesu prokázaný“.
4. **Příliš velké soubory.** `runtime_l5.py`, `native_entry_portfolio.py` a `gen2ManagedTour.ts`
   mají mnoho odpovědností a `runtime_l5.py` měnila skoro každá větev. Rozdělit je má smysl až
   po začlenění, po jednom a beze změny chování.
5. **Sportovní náhoda není oddělená od technické identity** (riziko 2). Do losu se dostane
   cokoli, co se do kariéry uloží. Má záviset jen na pravidlech a sportovních vstupech.
6. **Dva světy testů.** Část testů stále popisuje Gen I. Prodlužují regresi a při změně
   Gen II často padají z důvodu, který s hrou nesouvisí.

**Doporučené pořadí po začlenění:** rozhodnout o profilu a zavést ho jedním přepínačem,
zavést nový kontrakt sportovní náhody, odstranit nepoužité cesty,
potom formát historie. MatchEngine v C++ až po něm: zápasy už běží souběžně, zatímco
paměť a čas otevření rostou s každou sezonou.
