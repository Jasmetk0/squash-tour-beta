# Generation II · výsledky druhé etapy

Tento záznam porovnává interní L5 na syntetických kalendářích. Samostatnou funkční zkoušku FAX s plánem na 61 týdnů popisujeme níže. Všechna měření jsou vázána na uvedené revize. Rozhodnutí o začlenění a externím vydání zůstávají oddělená.

## Srovnání verzí

| Označení pro tento přehled | Verze | Zapnutí |
|---|---|---|
| A | Původní [#2031](https://github.com/Jasmetk0/squash-tour-beta/pull/2031) · `02d8173` | L5 |
| B | [#2145](https://github.com/Jasmetk0/squash-tour-beta/pull/2145) · `580e8ff` | L5/K-27, stejný strom src jako `buuk@8b3d824` |
| C | [#2167](https://github.com/Jasmetk0/squash-tour-beta/pull/2167) · `94ef505` | Interní sériový výpočet. Finální `38c5026` mění navíc pouze text očekávaný v testu Chromium. |
| C++ | [#2172](https://github.com/Jasmetk0/squash-tour-beta/pull/2172) · původní `82f811e` a zpřísněný `1b0674b` | Izolovaný experiment nad C, CPython 3.11.16 na Linuxu x86-64, standardně vypnutý |

Každý řádek představuje jeden režim na stejném runneru jako ostatní režimy **uvnitř téhož scénáře a běhu**. Absolutní časy z různých úloh nelze sčítat. Příprava společné předlohy je mimo měřený interval. Celkový čas zahrnuje starty, otevření SQLite, hraní v blocích, opětovná otevření v nových procesech a plný replay od migrace. Cache operačního systému se nečistí. Inspect měří projekci interního Adminu v procesu. Časy slotů obsahují náhledy i provedení, proto se s ostatními dílčími časy překrývají.

V tabulkách je scénář uveden jako počet hráčů / počet měřených týdnů. Všechny časy jsou v sekundách. CPU zahrnuje rodiče i dokončené potomky. RSS je vzorkovaný vrchol součtu rezidentní paměti procesů, s možným vícenásobným započtením sdílených stránek. U opakovaných režimů jde o aritmetický průměr jednotlivých průchodů. Všechny režimy počítaly zápasy sekvenčně. Mezi workery se nepřenášela žádná data.

## Sekvenční výpočet bez workerů

S je tentýž kód jako C s vypnutou optimalizací. Pořadí průchodů, počty příkazů a odkazy na výstupy jsou v posledním oddílu.

| Scénář | Režim | Celkem | Hra | Sloty | Inspect | Preview | Execute | Save | Poslední otevření | Replay | CPU | RSS MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 32 / 8 | B | 45,852 | 15,109 | 12,117 | 0,079 | 0,891 | 12,858 | 0,916 | 0,868 | 14,448 | 43,332 | 344,47 |
| 32 / 8 | S | 45,678 | 15,054 | 12,060 | 0,080 | 0,891 | 12,806 | 0,914 | 0,867 | 14,395 | 43,136 | 352,48 |
| 32 / 8 | C | 44,099 | 13,912 | 10,944 | 0,080 | 0,885 | 11,682 | 0,911 | 0,864 | 13,273 | 41,516 | 357,80 |
| 1040 / 5 | B | 196,922 | 96,672 | 72,514 | 0,412 | 6,863 | 81,622 | 5,697 | 1,850 | 88,019 | 193,831 | 1072,27 |
| 1040 / 5 | S | 199,750 | 97,957 | 73,597 | 0,406 | 6,867 | 82,820 | 5,786 | 1,844 | 88,980 | 196,464 | 1070,60 |
| 1040 / 5 | C | 181,524 | 88,847 | 64,801 | 0,397 | 6,862 | 73,873 | 5,629 | 1,839 | 80,533 | 178,778 | 1098,78 |
| 256 / 53 | A | 394,841 | 204,356 | 128,883 | 1,008 | 32,396 | 155,233 | 12,334 | 1,246 | 164,866 | 391,558 | 524,31 |
| 256 / 53 | B | 347,288 | 173,820 | 117,075 | 1,011 | 22,474 | 134,721 | 12,199 | 0,928 | 149,573 | 344,238 | 453,98 |
| 256 / 53 | C | 338,442 | 166,011 | 109,249 | 1,019 | 22,440 | 126,897 | 12,242 | 1,055 | 147,240 | 335,313 | 476,06 |

U 1 040 hráčů na šestnácti souběžných edicích po osmi účastnících klesl celkový čas C proti B o 7,82 % a proti S o 9,12 %. CPU kleslo proti B o 7,77 %, paměť stoupla o 2,47 %. Obě opakování C byla kratší než nejrychlejší B i S. Pět týdnů ověřuje hustý provoz. Výkon dlouhého běhu pro tuto populaci z něj nelze odvodit.

U 256 hráčů přes přechod sezony S0W4 → S1W5 vychází C na 1,17× rychlost A. C proti B zkrátilo celkový čas o 2,55 % a samotné hraní o 4,49 %. Poslední otevření v novém procesu se prodloužilo o 0,126 s a RSS stouplo o 4,86 %. Tento scénář obsahuje jediný průchod každého režimu. Při diagnostice malých rozdílů mají větší váhu párová opakování.

### Co se děje při Save

V hustém běhu C proti B ušetřilo v součtu 69 ms za 194 uložení. Rozpětí dvou běhů B bylo 155 ms. V dlouhém scénáři C oproti B přidalo za 502 uložení 42,7 ms. Čas do potvrzení COMMIT přitom klesl o 3,7 ms. Za poslední část funkce se přidalo 46,4 ms. Tím je posun lokalizovaný, příčinu nelze z jediného průchodu určit.

Návrat k běžné serializaci v interním Adminu lze vyžádat před startem přes `SQUASH_GEN2_SERIAL_RESULT_BYTES=0`. Formát uložených dat je stejný. Pro přímá měření L5 se nastavuje `G2_SERIAL_RESULT_BYTES` na 1 nebo 0 po inicializaci interní konfigurace.

[Doplňková diagnostika 256 hráčů, osmi edic a pěti týdnů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156965907/job/151216656701) sledovala stejné zdroje s nastavením S/C. Za 11 uložení po next-slot se samotné `_after_save` změnilo z 10,848 na 10,811 ms. Mezi jeho koncem a návratem ze `save` stoupl čas z 9,439 na 22,857 ms, přibližně o 1,22 ms na uložení slotu. Obě opakování vykázala stejný směr. Do fronty před uložením vstoupilo shodně 74 položek, 141 280 482 B v UTF-8 a 15 275 085 B nově uložených komprimovaných dat. Dalším krokem je změřit uvolňování posledních odkazů na dočasné texty po úspěšném zápisu. Větev vracející stav při neúspěšné transakci musí zůstat plně funkční.

### Velikost úložiště

Rozsah uvádí minimum a maximum napříč režimy v jednom scénáři. Hodnoty jsou v bajtech. Porovnáváme logickou historii, protože stejné výsledky mohou obsadit odlišný počet stránek SQLite.

| Hráči / týdny | Vstup SQLite | Výsledná SQLite | Maximum SQLite s WAL |
|---|---:|---:|---:|
| 32 / 8 | 454 656 | 6 946 816 | 11 104 816 |
| 1040 / 5 | 3 559 424 | 49 299 456 | 58 429 408 |
| 256 / 53 | 1 146 880 | 117 604 352 až 117 608 448 | 118 663 160 až 118 696 120 |

## Čtyři režimy na jednom stroji

Kontrolní běh na 256 hráčích, 53 týdnech a dvou překrývajících se edicích po osmi účastnících. Pro každý režim proběhlo 698 příkazů, 692 zápasů, 502 uložení a pět otevření v novém procesu. Výpočet C++ vychází z prvního prototypu `82f811e`. Pořadí v [surovém protokolu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49154349289/job/151208277978) je B, S, C, A. V následující tabulce odpovídá S sekvenčnímu C a surové C režimu C++. Časy pocházejí z tohoto jediného běhu. Samostatnou matici z předchozího oddílu do nich nepromítáme.

| Scénář | Režim | Celkem | Hra | Sloty | Inspect | Preview | Execute | Save | Poslední otevření | Replay | CPU | RSS MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 256 / 53 | A | 413,457 | 210,353 | 132,989 | 1,080 | 33,362 | 159,828 | 12,565 | 1,463 | 175,498 | 409,757 | 515,18 |
| 256 / 53 | B | 366,593 | 182,608 | 123,045 | 1,167 | 23,830 | 141,202 | 12,588 | 1,037 | 157,675 | 362,958 | 457,53 |
| 256 / 53 | C | 355,586 | 173,471 | 114,419 | 1,113 | 23,570 | 132,534 | 12,617 | 1,074 | 155,027 | 351,902 | 474,56 |
| 256 / 53 | C++ | 313,293 | 155,603 | 97,635 | 1,083 | 22,480 | 115,825 | 12,587 | 1,053 | 131,022 | 309,910 | 471,48 |

Nejrychlejší varianta dosáhla 1,32× výkonu původní L5. Celkový čas se proti integrovanému B zkrátil o 14,54 %, proti sekvenčnímu C o 11,89 %. Při hraní bez restartu a replaye odpovídá rozdíl vůči A 1,35×. Pro dosažení dvojnásobku na této konkrétní zátěži by čas musel klesnout na 206,73 s nebo níže. Zrychlení jediného vydání slotu celý rozdíl nepokryje.

### Proč jsme zkusili právě tento postup

[Profil prvního sériového kandidáta](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49152402480) porovnal každý týden na čtyřech soukromých kopiích SQLite. Dvě běžící verze a dva oddělené profilované průchody reprodukovaly stejné otisky i výsledky. Výsledky cProfile zahrnují režii profilování. Čas rodiče obsahuje čas vnořených volání.

| Profilovaný týden | Počet zápasů | Celý týden s | JSON iterencode vlastní čas s | Pydantic to_python vlastní čas s |
|---|---:|---:|---:|---:|
| [256 hráčů, 2 edice, konec W36](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49152402480/job/151202069285) | 14 | 3,712 | 0,679 | 0,331 |
| [256 hráčů, 8 edic, konec W10](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49152402480/job/151202069057) | 56 | 21,835 | 3,378 | 1,966 |
| [1 040 hráčů, 16 edic, konec W10](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49152402480/job/151202069339) | 112 | 39,759 | 6,404 | 3,449 |

Na hustém týdnu se samotné simulaci zápasů připsalo 17,20 s včetně vnořených volání, přičemž opakované kódování ovlivňuje vnitřní smyčku výměn, výpočet efektů i otisky výsledků turnajů. Ověření 288 objektů CalendarEditionAuthority ve zvláštním měření zpracovalo 31,31 MB a trvalo 1,81 s. Komprese zlib v profilu trvala 1,29 s.

Experiment využívá zkušenost [#2142](https://github.com/Jasmetk0/squash-tour-beta/pull/2142) s převodem desetinných čísel prostřednictvím CPythonu. V jednom volání ověří pořadí klíčů jednotlivých objektů a při shodě může opakovaně použít jejich pořadí pro výstup. Pokus nemění logiku výměn ani uložený formát. [#2106](https://github.com/Jasmetk0/squash-tour-beta/pull/2106) měnilo přebírání výsledků workerů, [#2112](https://github.com/Jasmetk0/squash-tour-beta/pull/2112) zkoušelo znovu použít celou událost. Zde se pracuje uvnitř výpočtu v jednom procesu. Sdílená paměť a plánování workerů by v tomto režimu neměly co přenášet. Přenos rankingu z [#2092](https://github.com/Jasmetk0/squash-tour-beta/pull/2092) a [#2096](https://github.com/Jasmetk0/squash-tour-beta/pull/2096) má smysl dál měřit až na velkých pozdních žebříčcích, kde může přínos ospravedlnit náklady dekódování.

### Ověření zpřísněného prototypu 1b0674b

Na [malé variantě s osmi týdny](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156052685/job/151213731636) i [husté variantě s kalendářem o 52 týdnech](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156052685/job/151213731346) prošlo všech sedm testů rozšíření ještě před měřením. V této tabulce odpovídá B základnímu #2167, S prototypu s vypnutým modulem a C přeloženému prototypu se zapnutým modulem. Jsou to odlišné role od základní matice A/B/C.

| Scénář | Režim | Celkem | Hra | Sloty | Inspect | Preview | Execute | Save | Poslední otevření | Replay | CPU | RSS MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 32 / 8 | B | 43,672 | 14,204 | 11,241 | 0,078 | 0,869 | 11,979 | 0,923 | 0,853 | 13,452 | 41,408 | 357,01 |
| 32 / 8 | S | 43,970 | 14,106 | 11,158 | 0,077 | 0,871 | 11,887 | 0,918 | 0,876 | 13,700 | 41,639 | 350,05 |
| 32 / 8 | C | 40,171 | 12,410 | 9,474 | 0,078 | 0,848 | 10,212 | 0,918 | 0,859 | 11,749 | 37,910 | 355,34 |
| 1040 / 5 | B | 231,579 | 113,906 | 83,100 | 0,439 | 8,784 | 95,816 | 6,310 | 2,120 | 102,898 | 229,227 | 1097,83 |
| 1040 / 5 | S | 232,447 | 113,790 | 83,082 | 0,424 | 8,734 | 95,757 | 6,318 | 2,157 | 102,942 | 229,865 | 1098,69 |
| 1040 / 5 | C | 208,718 | 102,220 | 72,057 | 0,425 | 8,274 | 84,650 | 6,322 | 2,158 | 91,754 | 206,585 | 1097,79 |

- Na 1 040 hráčích zkrátil C++ celkový čas o 9,87 % proti #2167 a o 10,21 % proti shodnému kódu s vypnutým modulem. CPU proti #2167 kleslo o 9,88 %, rozdíl RSS byl menší než 0,1 MiB. Oba běhy s modulem byly rychlejší než nejlepší průchody obou kontrolních režimů. Ve zvláštním ověřovacím průchodu se všech 264 252 zaznamenaných výstupů ve hře a 241 463 při replayi shodovalo po bajtech s Pythonem.
- Malá W8 pokryla také oba směry přepnutí mezi hrou a replayem v novém procesu. X použil C++ při hře a Python při replayi, Y obráceně. Všech 52 uložených kořenů se shodovalo v každém z osmi průchodů. Ověřovací režim provedl 43 234 porovnání při hře a 41 498 při replayi.
- Kontrolní režim se při nedostupném modulu zastaví a označí chybějící ověření. Při běžném vypnutí se použije Python. Testy zahrnují i zkopírovaný kontext po skončení příkazu, hranici hloubky vnoření a chyby Unicode. Součty porovnání zachycují herní bloky a replay, poslední samostatná inspekce je součástí času.

Před širším zapnutím je potřeba otestovat Windows a ARM64, opakované dlouhé historie se skutečným vývojem hráčů, podporu ABI a pravidelný způsob sestavování. Překlad je jen v izolované diagnostice. Binární modul ani nový externí zdroj se nedistribuují.

## Test Suite 2.1 a konzistence Adminu

V [#2166](https://github.com/Jasmetk0/squash-tour-beta/pull/2166) je společná historie #2163, #2151, #2160, #2161 a #2153 včetně #2150. Všechny čtyři předchůdce #2158, tedy #2147, #2148, #2149 a #2152, již obsahuje základ `8b3d824`. [Porovnání původních případů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49155264822/job/151211209138) ověřilo zachování 5 094 původních identifikátorů i výsledků a devět nových úspěchů.

| Metrika | [9 shardů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49151979736) | [13 shardů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49152622746) |
|---|---:|---:|
| Celá Fast CI | 29:47 | 25:43 |
| Nejdéle běžící shard | 27:16 | 18:38 |
| Od vzniku běhu po dokončení posledního shardu | 29:18 | 20:55 |
| Čekání na závěrečnou agregaci | 0:16 | 4:37 |
| Všechny běžící joby, runner-minuty | 209,18 | 205,13 |
| Přípravy storage_fault_seed | 3× za 143,58 s | 1× za 48,39 s |
| Sběr testů pytest v součtu | 270,24 s | 376,23 s |
| Úspěšné / přeskočené / překryvy | 5 098 / 5 / 0 | 5 098 / 5 / 0 |

[#2168](https://github.com/Jasmetk0/squash-tour-beta/pull/2168) zachovává shodu celé mapy výsledků SHA-256 `53f811173e71b2af2fe28b1de0843e3737f7e8a3a3cddeb89ac4f7b63fe63d9c`. Delší čekání na závěrečného runnera ovlivnilo výsledek. I bez něj zůstává hranice 20 minut otevřená. Další zásah má směřovat na dlouhé moduly W52/W80 a režii opakovaného sběru testů. Gen I je potřeba zachovat jako nezávislou referenci.

[Porovnání po přechodu týdne](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153467115/job/151205460505) našlo dvě chybějící uzavřené edice v odpovědi Adminu. Data byla v úložišti. [#2171](https://github.com/Jasmetk0/squash-tour-beta/pull/2171) je doplňuje do inspekce, bez dopadu na simulační příkaz bez inspekce. [Dva nezávislé páry Gen I/II](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49154172878/job/151207711040) ověřily šest zápasů, osm výsledků a bodových příspěvků, oba žebříčky, sedm opakovaných příkazů a odmítnutí sedmi pozměněných požadavků. Studené doplnění pro dvě edice četlo 13 bloků za 448 a 466 ms, další čtyři dotazy již žádný. První načtení delší historie může stát výrazně více.

[Společná zkouška #2166, #2167, #2168 a #2171](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49155763878/job/151212798353) ověřila 17 kontrol plánování a telemetrie, 11 kontrol historie a 6 kontrol Adminu a serializace. Kolekce na tomto spojeném stromu naplánovala 5 107 případů. Provedení celé matice bylo měřeno na jednotlivých PR.

## Skutečné hranice FAX

- [#2169 a prvotní W7 v4](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153621874/job/151205959035) otevřely původní SQLite, 1 000 hráčů, 61 týdnů a plán 80 edic. Replay bez kotvy pokryl 54 příkazů, 21 revizí a následný nový proces. Zdrojová SHA-256 `c4b251085ad4ef7f1122a7a9282cbcb941501e181037676784f542998d4bbfb3`. Historie končí u chybějících losů 009 a 010. V4 neobsahuje jejich původní přihlášky Main z YW36. Zpětné vkládání se nepoužilo.
- [Převzetí 004 na W2 v4](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153621874/job/151205959342) ověřilo také odmítnutí cizího zdroje, zastaralého potvrzení a restart. [Oddělená W2 v5](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153621874/job/151205959379) ověřila odlišné publikace a přihlášky.
- [Následná zkouška v5](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156163972/job/151214100245) vyřešila 607 přihlášek a 88 účastníků 009/010. Po převzetí 004 se odehrálo 35 zápasů 003 v sedmi slotech a proběhl přechod do W3. Replay po restartu ověřil 11 příkazů a pět revizí. Sportovní otisky obou kontrolních průchodů se shodují. Různé UUID uložených revizí mezi nezávislými běhy mění celkový Tour hash. Tato zkouška je mimo #2169 a nesmí se zaměnit za pokračování starší W7.
- Na řadě jsou kvalifikace 011, uzávěrka Main 012, Main 013 a 014, oznámení 015, odehrání 004 a příprava převzetí 005/006. Dřívější [#2134](https://github.com/Jasmetk0/squash-tour-beta/pull/2134) prokázalo citlivost vývoje hráčů na historii. Při další úpravě archivace se musejí ověřit i budoucí příležitosti Turn Pro a otisky všech hráčů.

### Ověření společného stromu a studené čtení

[Diagnostická sestava](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156674255/job/151215764447) spojuje #2166, #2167, #2168, #2171 a #2169 bez zápisu do integrační větve. Ověřila shodu 128 nepřekrývajících se cest a šest společných cest. [Reprodukovatelné sjednocení](https://github.com/Jasmetk0/squash-tour-beta/blob/565a6c5f7c5189b52cc2bbdf02af4fc5fff79995/tools/check_fax_stack_sources.py#L36) řeší jediný konflikt v `calendar_tour_service.py`. Je potřeba zachovat historickou projekci a příspěvky z #2171 i vstupní operace FAX z #2169. V této kombinaci prošlo 76 a 13 cílených testů, replay W7 bez kotvy a zkouška oddělené W2 v5.

Ve dvou nových procesech po restartu vrátil Admin všech osm turnajů 001–008, 344 zápasů ve 46 slotech a 352 výsledků u 147 hráčů, z toho 351 započtených a jeden mimo Best N. To zahrnuje 86 zápasů W1 a 258 zápasů dalších týdnů. První GET po startu serveru trval 84,495 a 86,553 s. Následující GET trval 0,237 a 0,346 s.

[Oddělený profil po otevření, bez HTTP](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49159412402/job/151224516649) porovnal jednu dvojici na identické W7. Z celkových 74,516 s přísné kontroly připadlo 41,334 s na validaci slotů a zápasů, 18,600 s na kontrolu konečného výsledku a ocenění, 11,375 s na JSON. Samotné složení přehledu a příspěvků trvalo 6 ms. [Izolovaný prototyp](https://github.com/Jasmetk0/squash-tour-beta/commit/96e9d87403c0c31f44c4c3594bc54bc79bfd5ca0) nad konkrétním dříve přehraným souborem s doloženým SHA a kořenem využil ověřené uložené výsledky. Dosáhl 12,587 s, shodných dvou otisků a odmítl poškozené bloky ve třech posloupnostech. Úspora se týká pouze této projekce na předem ověřeném vstupu. Přímé otevření libovolného archivu nadále vyžaduje původní kontrolu sémantiky.

## Doporučený postup

1. Zachovat historii integrace přes #2166. V sekvenčním #2167 je i oprava textu v testu z #2170. Rozhodnutí o merge přísluší vlastníkovi. U závislých PR po změně cílové větve znovu ověřit přesný HEAD i výsledky.
2. U #2168 sledovat opakované časy včetně front. U #2171 nejdřív vytvořit obecný ověřitelný přístup k předem zkontrolované historii vázaný na přesnou revizi, kořen a verzi schématu. Po změně zdroje, poškození nebo chybějících důkazech se musí použít plná kontrola nebo operaci odmítnout.
3. Ve FAX pokračovat pouze na kompatibilní historii v5. [#2169](https://github.com/Jasmetk0/squash-tour-beta/pull/2169) zahrnuje rozsáhlý předstartovní řetězec s nevyřešenými požadavky CodeScene. Rozdělit odpovědnosti validátorů, zopakovat negativní testy a srovnat shodu vývoje hráčů i příležitostí Turn Pro. Cíl 61 týdnů a 80 odehraných edic zatím zůstává otevřený.
4. Výkon #2172 ověřit na více platformách a dlouhých sezonách, zatím ponechat pouze jako experiment. Pro další vývoj simulace měřit vznik a opakovanou validaci výměn a stavů hráčů. Neměnit pořadí použití seedů, průběh zápasů, přesnost otisků ani ochranu před změnou vnořených dat.

## Podklady k opakování

Každý přiložený JSON zachovává identifikátor jobu, revizi diagnostiky, piny zdrojů, shodný vstup v rámci běhu, parametry, verze prostředí a měření jednotlivých průchodů před zaokrouhlením. Záznamy obsahují souhrny načtené z úspěšných logů. Úplné otisky jednotlivých příkazů a soubory JSONL jsou v odkazovaných dočasných artefaktech GitHubu, podléhají jejich retenci. Přiložené souhrny neobsahují databáze ani osobní data hráčů.

Pro reprodukci otevřete odpovídající workflow na `workflow_commit`. V [sekvenční diagnostice](https://github.com/Jasmetk0/squash-tour-beta/tree/81da88d05d1e9642d34a544029c2a5de51027348/.github/workflows) i [rozkladu Save](https://github.com/Jasmetk0/squash-tour-beta/tree/084d72d6d58982e3e81d10157e28ab3f41968707/.github/workflows) jsou zakotvené verze prostředí, testovacích stromů i původního harmonogramu #2096. [Prototyp](https://github.com/Jasmetk0/squash-tour-beta/blob/1b0674b8e6f50a22021de465140a1cc2a8551f21/.github/workflows/gen2-native-encoding.yml) přidává lokální překlad pouze v kandidátovi. [Kontrolní sezona](https://github.com/Jasmetk0/squash-tour-beta/blob/16830c75a59d6ac93ea2dc0b8b1c5d3888850776/.github/workflows/gen2-native-encoding.yml) má čtyři samostatné zdrojové stromy. Nové vytvoření SQLite může změnit UUID a vstupní SHA. Vždy porovnávat varianty nad bajtově totožnými kopiemi jedné předlohy a zkontrolovat odpovídající `VERIFIED` na konci měření.

Ve skupinách serial a save platí úvodní A/B/C a S označuje vypnutí nového postupu v C. Ve skupinách native-v1 a native-v2 označuje B již sekvenční #2167, C přeloženou variantu, S její vypnutí, V porovnání každého výstupu, X a Y záměnu serializeru při replayi. Ve skupině native-season odpovídá A původní L5, B integrované K-27, S sekvenčnímu #2167 a C prototypu. Údaje počtů v tabulce platí pro každý jednotlivý průchod.

| Souhrn | Pořadí | Průchody | Příkazy | Save | Zápasy | Důkazy |
|---|---|---:|---:|---:|---:|---|
| [serial-32.json](serial-32.json) | BCSCB | 5 | 68 | 52 | 62 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153028171/job/151204047724) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153028171/artifacts/16693386110) |
| [serial-1040.json](serial-1040.json) | BSCCSB | 6 | 290 | 194 | 342 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153028171/job/151204047445) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153028171/artifacts/16692544911) |
| [serial-256.json](serial-256.json) | BCA | 3 | 698 | 502 | 692 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153028171/job/151204047799) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153028171/artifacts/16694545232) |
| [native-v1-32.json](native-v1-32.json) | BVCSCB | 6 | 68 | 52 | 62 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153335805/job/151205027085) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153335805/artifacts/16692734077) |
| [native-v1-1040.json](native-v1-1040.json) | BCCBV | 5 | 290 | 194 | 342 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153335805/job/151205027403) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49153335805/artifacts/16693806222) |
| [native-season-256.json](native-season-256.json) | BSCA | 4 | 698 | 502 | 692 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49154349289/job/151208277978) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49154349289/artifacts/16694466674) |
| [native-v2-32.json](native-v2-32.json) | BVCSCBXY | 8 | 68 | 52 | 62 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156052685/job/151213731636) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156052685/artifacts/16694820110) |
| [native-v2-1040.json](native-v2-1040.json) | BSCCSBV | 7 | 290 | 194 | 342 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156052685/job/151213731346) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156052685/artifacts/16694778009) |
| [save-256.json](save-256.json) | BSCCS | 5 | 154 | 106 | 174 | [log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156965907/job/151216656701) · [otisky](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49156965907/artifacts/16694887097) |
