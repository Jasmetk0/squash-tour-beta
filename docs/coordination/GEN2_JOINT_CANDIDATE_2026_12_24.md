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
| 9 | #2407, pokračování | viz popis PR | kariéra se 76 turnaji v Adminu a v aplikaci pro Windows, ochrana proti zaseknutým pomocníkům |
| 10 | #2413 | `14c365f10` | o úplné shodě ve skupině Finals rozhoduje Admin podle Masteru 15.14 |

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
3. **Čtyři testy závisely na okolním nastavení.** Tři selhaly jen v některém režimu, čtvrtý v každém.
   Test uložené čtečky počítá důkazy, které `VERIFIED_HEADS` odstraňuje. Test výběru
   úseků historie používá zástupná jména, která `SEALED_MATCHES` hledá v databázi. Test
   hustého uložení začínal z databáze, která už hustá byla, a v režimu `verify` vypínal
   zapisovač, který kontrola potřebuje. Test katalogu kariér zakládal kariéru přímo
   v procesu pytestu. Podmínky si teď nastavují samy, kontroly zůstaly stejné.
4. **Zaseknutý pomocný proces.** Na Windows se po celé sezoně kariéra bez přepínačů neotevřela.
   Aplikace spuštěná se vstupem přes rouru ho předala i čtečkám historie, ty se nikdy
   nerozběhly a hlavní proces na ně čekal bez konce. Spouštěč teď pomocníkům dává prázdný vstup.
   Obecně platí nová pojistka z rizika 8, pro čtečky historie, archivu i pomocníka Finals.
   Pomocníci také skončí, když někdo násilně ukončí hlavní proces.
5. **Regrese v pěti režimech** místo čtyř: vypnuto s kontrolou kompilátu, vypnuto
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
2. Neznámou hodnotu profilu i jednotlivého přepínače odmítnout při startu. Dnes se
   například `MATCH_WORKERS=2` bez hlášky bere jako vypnuto. Název zapsat do logu, ne do kariéry,
   protože profil nesmí změnit uloženou identitu.
3. Podporovat a testovat jen tři stavy: vypnuto, `fast` a `fast` v režimu `verify`.
   Ostatní kombinace zůstanou nástrojem pro vývoj.
4. Teprve potom samostatně rozhodnout o výchozím stavu.

Přepínač `SQUASH_GEN2_PROFILE` v tomto PR není. Je to návrh k rozhodnutí.

**Balík pro Windows dnes nativní modul neobsahuje.** Přepínače, které ho potřebují
(`NATIVE_MATCH_RNG`, `CPP_WEEK_COMPOSITION` a kompilovaný zápis), v něm nic nezrychlí. Jestli
modul do balíku přidat natrvalo, patří ke stejnému rozhodnutí. Zkouška celé sezony na Windows
s profilem si ho sestaví jen pro sebe, běžný balík se nemění.

## 5. Zbývající rizika

1. **S vypnutými přepínači překročí FAX kariéra v Adminu 8 GiB.** Vypnuté přepínače
   znamenají starší, paměťově náročnější cesty. Na stromu `e3246677` (před opravou
   z části 2) v S2 W40 trvala první stránka po restartu 535 s se špičkou 8 339 MiB,
   při dalším hraní 9 292 MiB. Celá
   sezona proklikaná ve webu s navrženým profilem (strom `602023856`) měla špičku
   3 659 MiB. Čas i paměť jdou na čtení celé historie pro první pohled, které `HISTORY_ON_DEMAND` odkládá. V aplikaci
   pro Windows prošla celá sezona i bez přepínačů, se špičkou hlavního procesu 7 160 MiB. Hrát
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
3. **První otevření dlouhé kariéry je pomalé.** Deset sezon FAX na `a15006683` dalo po každé
   sezoně stejný kořen jako noční běh. Simulace se od 2. do 10. sezony zpomalila o 4 %, databáze
   roste rovnoměrně o 755 MiB za sezonu a strom měl špičku 4 807 MiB. Paměť při otevření klesla
   ze 4 809 na 1 779 MiB. První otevření po spuštění programu ale trvá po deseti sezonách 591 s
   (vypnuto 705 s) a asi 80 % z toho je nové ověření minulých Finals. Příčina mírně
   rychlejšího růstu mezi pátou a desátou sezonou není vysvětlená. Podrobně:
   `docs/testing/GEN2_JOINT_TEN_SEASONS_20261224.md`, včetně návrhu testu 25 sezon.
4. **Pomocné procesy pro zápasy.** Výsledek spočítaný vedle nese otisk, ale znovu ho
   přepočítá jen režim `verify` nebo Replay.
5. **Shodu s #2388 drží jeden seed a jedna celá sezona.** Další seedy zkoušejí jen kratší testy.
6. **Replay používá stejný doménový kód jako hra.** Odhalí chybu ukládání a optimalizace,
   ne chybu v pravidle, které mají oba společné.
7. **Rozsah.** PR mění přes 1 100 souborů. Řádek po řádku ho nikdo celý nepřečetl.
   Důvěra stojí na zdrojových PR, testech, Replayi a shodných otiscích.

8. **Zaseknutý pomocný proces zpomalí engine až do restartu.** Po 120 s bez postupu program
   pomocníky ukončí, pokračuje sám se stejnými kontrolami a do restartu další nespustí. Dohraná
   FAX kariéra se tak bez přepínačů otevřela za 753 s místo 432 s. Nejdelší přestávka zdravé
   čtečky na ní byla 8,6 s. Úplný Replay po souběžných úsecích je samostatný program a takový
   limit nemá: zaseknutý úsek je potřeba ukončit ručně.

## 6. Kritické hodnocení architektury

**Co je silné.** Každý uložený krok je příkaz s přesným otiskem a celou kariéru lze bez
opory v uloženém stavu přepočítat. Díky tomu šlo spojit osm samostatných větví a jednou
sezonou zjistit, jestli se výsledek změnil. Tuhle vlastnost je potřeba chránit víc než rychlost.

**Co je slabé.**

1. **Přepínače místo rozhodnutí.** V `src` je přes třicet proměnných prostředí. Každá je
   rozumná samostatně, dohromady tvoří produkt, který nikdo nedefinoval. Chyby,
   které odhalilo až spojení větví, vznikly na jejich hranicích, ne uvnitř nich. Po rozhodnutí o profilu by
   se nevybrané cesty měly odstranit, ne držet napořád.
2. **Otevření znovu prochází celou minulost.** S profilem už paměť s délkou kariéry skoro neroste
   (od třetí sezony asi o 45 MiB za sezonu), čas prvního otevření ale přibývá asi o minutu
   s každou sezonou. Bez profilu navíc hlavní proces drží Python objekty celé otevřené části
   a při hraní se blíží k 8 GiB. Trvalé řešení je číst minulost z databáze po částech. Souvisí
   s formátem historie, který teď záměrně neměníme.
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
čas otevření roste s každou sezonou.

## 7. Naměřený výkon společné verze

Párové srovnání na jednom runneru, strom `a15006683`, běh 51571357067. Stejný
workload FAX, seed, RNG kontrakt i identita: 1 040 hráčů, 61 týdnů přípravy S0
a celá S1 se 76 turnaji, 634 příkazů a 5 258 zápasů včetně 15 zápasů Finals. Identita,
sport i kořen po Restore vyšly u všech tří shodně. Celá tabulka s fázemi, SQLite a WAL
je v `docs/testing/GEN2_JOINT_AGAINST_2388_20261224.md`. Na druhém, pomalejším stroji
v pořadí #2388, profil, profil, #2388 klesl celý běh průměrně z 2 775 na 805 s a opakování
se lišila do 1,5 %. Horší než #2388 je jen paměť při otevření a Restore, o 13 až 21 %
(nejvýš 1 390 MiB).

| Měření | #2388 | společná verze, vypnuto | společná verze, profil |
|---|---:|---:|---:|
| Celý běh | 1 886,7 s | 1 157,1 s | 535,6 s |
| S0 | 61,4 s | 37,2 s | 29,5 s |
| S1 | 1 815,5 s | 1 112,0 s | 496,7 s |
| CPU všech procesů | 1 883 s | 1 162 s | 939 s |
| Špička RAM celého stromu | 7 965 MiB | 5 883 MiB | 3 624 MiB |
| Cold Reopen | 72,4 s | 45,0 s | 40,9 s |
| Audit | 16,5 s | 9,0 s | 8,9 s |
| Restore | 33,9 s | 21,9 s | 9,4 s |

Pozdější změny v `src` se týkají jen Adminu, jeho čteček historie a hledání knihovny
v zabalené aplikaci. Na stromu `d79771fb9`, který opravu čteček už obsahuje, jsem celou
sezonu s profilem odehrál znovu. Identita, sport i Restore byly shodné s dřívějším během #2406
a úplný Replay bez opory a bez přepínačů prošel všech 634 kroků se špičkou 5 943 MiB.

## 8. Doporučení

1. **Začlenit #2412 jako jeden merge commit**, ne squash. Zachová se historie a zdrojové PR
   se označí jako začleněné samy. Podmínkou je zelená úplná regrese a Fast CI Final
   na konečném commitu a výslovný souhlas Radima.
2. **Přepínače nechat vypnuté**, jak je rozhodnuto. FAX kariéru v Adminu do rozhodnutí
   o profilu hrát jen se zapnutým profilem z části 4, kvůli riziku 1.
3. **Hned potom** rozhodnout o profilu. Deset sezon ho podporuje, celou sezonu na Windows
   s profilem má doložit popis PR.
4. **Potom** kontrakt sportovní náhody, a teprve po něm nový formát historie.
5. **Test 25 sezon** pustit jednou, na začleněném stromu. Není podmínkou začlenění.

Co by začlenění mělo zastavit: rozdíl identity nebo sportu proti #2388, neúplný Replay,
nevysvětlené selhání regrese nebo jakákoli změna uložených existujících kariér.
