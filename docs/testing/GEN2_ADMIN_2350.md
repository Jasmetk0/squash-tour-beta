# Generation II – první úplné načtení Adminu (#2350)

**Draft / HOLD, 21. prosince 2026.** O sloučení a produktu rozhoduje Radim.
[Jednotlivá měření, identity a profily](results/gen2_admin_2350.json)
obsahují agregované údaje z generovaných kariér. Databáze, těla požadavků,
jména hráčů, zápisy výměn ani místní cesty k souborům se nepublikují.

Při 160 hráčích a čtyřech odehraných Finals se s jedním čtenářem čas
první úplné odpovědi zkrátil z **17,81 na 12,04 s** a čas od vytvoření
aplikace po poslední bajt z **21,71 na 16,02 s**. Při 72 hráčích ve stejném
okně to bylo 16,26 → 11,91 s a 19,26 → 15,56 s. Pilot FAX s 1 040 hráči
do S1 W05 dosáhl 72,09 → 43,63 s a 89,96 → 66,57 s. Zrychlení odpovídá
hlavně menšímu počtu průchodů GC nad ještě živými objekty. Cíl −40 % pro GET
a −25 % pro otevření se v hlavní sérii nepodařilo současně splnit.
Odezva ovládání je proměnlivá. Dva timeouty výchozí verze brání úplnému
párovému srovnání Restore u FAX.
Při výchozím paralelním čtení W52 je výsledek nejednoznačný. U 160 hráčů
vyšla změna prvního GET v jednotlivých sériích +17,4 % a −10,4 %.
V Chromiu na malé spravované kariéře byl čas do aktivního ovládání na
čtyřech jádrech 4,04 → 3,31 s, ale na jednom i dvou jádrech se prodloužil.

## Rozsah a srovnatelnost

* A je přesně #2349 `af4f8155e151addfbcf3b1d55bd1be19bd96e93e`, strom
  `b41c3e23d17dd43fb4cf1027b0cf5dc65313ba2f`. Obsahuje #2347, #2346 a #2344.
  Vzdálený `buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68` je předek A
  (0/289). Samostatná větev nad #2349 zachovává [projekci a čtení #2324–27](GEN2_PERFORMANCE_COMBINED_20261220.md),
  index slotů #2332 a [ověření a obnovu #2348](GEN2_RECOVERY_2348.md).
  Vlastnictví Entry/Draw ani protokol simulace se nemění.
* Měřené B je `e9a7f92daa49483af54d4f27fdf0ce587c1f0cdc`, strom
  `4a457e7033b8fe571733452df5a667ec5bd871e2`. Produkční strom `src`
  `fb6f83d5ea92a608ae83ac9d04c95f33f285c236` je shodný s odevzdanou verzí.
  Pozdější úpravy měřiče rozšířily výběr profilovaných funkcí a přidaly
  volitelný čas před spuštěním interpretu a samostatný režim GC. Přesný odevzdaný commit a stav
  kontrol pro něj uvádí Draft PR.
* W52 používá přímo zavřené kopie z #2348. SHA-256 souboru, dvojice HEAD/root
  a vlastník jsou stejné ve všech bězích daného okna. Jde o 72 nebo 160 hráčů,
  seed 802, rok 2030, posun 1, W11 v sezónách 0 až 3. V každé proběhly dvě
  kontrolované edice a Finals. Historie je řídká. Ordinal 166 zahrnuje
  217 uzavřených událostí, 12 edic a 108 zápasů. Obnova míří o devět
  revizí zpět do poslední uzávěrky Finals, před přijetí hráčů.
* Soukromé checkpointy #2344 nebyly přístupné. Jediný nový běh oficiálního
  generátoru FAX v0.3 vytvořil 1 040 hráčů (seed 2030001, W61, posun 37,
  rok 2030), plán čtyř sezón a skutečný prefix do S1 W05 (ordinal 65).
  V S1 W03 a W04 se odehrálo 145 + 131 zápasů a 7 553 + 7 135 výměn.
  Šest z devíti rozlosovaných edic je potvrzených, žádné Finals. Generování
  trvalo 414 s mimo měření. Všechny pokusy čtou stejný soubor 131 829 760 B
  na `rev-000104`, root `f385d0ea4dddf2cc7158d919c0ad1d4e8d560b5581b4e9ce5223ead005d4d4d4`.
  Restore míří na `rev-000089` po W03. Toto okno nevypovídá o konci plné
  sezóny FAX, 25/50 sezónách nebo ATP 2000–2026.
* Linux x86-64, Debian 13, AMD EPYC 9V74, limit 4 CPU a 16 GiB,
  CPython 3.12.14, SQLite 3.53.1, Pydantic 2.14.2/core 2.50.2,
  SQLAlchemy 2.1.6, FastAPI 0.162.0, Uvicorn 0.54.0.
  Stejný lokální C++ writer API 1 na všech stromech, SHA-256
  `025869600d73f249f88ea45b2a06203201d6014efd609787a66ec5d5e99a240f`.
  Slot worker 1, jeden čtenář v hlavním měření, jeden server na loopbacku,
  klient v pomocném vlákně bez přístupu k SQLite. Měřič vyžaduje načtený
  nativní writer. Profil konfiguruje běžné interní prostředí před importem L5.

## Proč trvá první odpověď tak dlouho

Jde o produkční HTTP GET celé projekce. Diagnostické běhy s cProfile,
SQLite trace a callbacky GC jsou oddělené od časové série. Tabulka používá
`detailA/B` pro W52 a `profA/B` pro FAX. **Kumulativní** sekundy se překrývají.
Například validace slotu může vyvolat GC, který je už zahrnutý v jejím čase.
V JSON mají položky profilu tvar [počet volání, vlastní čas, kumulativní čas].
Profil běží v hlavním vlákně serveru. Počty SQLite zahrnují také SQL ovladače,
počet řádků je počet předaný továrně řádků. Počty bajtů writeru zahrnují
výhradně jeho vlastní volání.

| Operace v sekundách A → B | W52 72/166 | W52 160/166 | FAX 1 040/65 |
|---|---:|---:|---:|
| Celý GET s profilerem | 17,69 → 11,47 | 21,50 → 12,76 | 78,30 → 53,61 |
| Průchod uzavřenou historií | 17,52 → 11,32 | 21,24 → 12,48 | 74,78 → 50,46 |
| Dekódování událostí včetně validací | 8,71 → 6,00 | 11,21 → 6,71 | 53,39 → 29,74 |
| Projekce edic a výsledků | 5,09 → 2,99 | 5,20 → 3,00 | 16,95 → 15,98 |
| Kontrolní serializace `_snapshot` | 1,14 → 1,98 | 1,21 → 1,98 | 6,82 → 7,50 |
| GC při GET | 4,96 → 0,013 | 5,64 → 0,023 | 32,29 → 4,65 |
| Živá část `inspection` | 0,093 → 0,088 | 0,167 → 0,132 | 3,195 → 2,989 |
| Vytvoření JSONResponse | 0,005 → 0,005 | 0,006 → 0,010 | 0,092 → 0,052 |

V profilu A 160/166 z celkového otevření 6,54 s připadá na `_load_head`
6,42 s, z toho ověření původu 4,83 s. Na samotný checkpoint připadá
0,111 s a na Tour 0,020 s. Pět volání parseru životního cyklu zabralo
0,022 s a pět volání parseru Health 0,009 s. GET pracuje s již načteným
aktuálním stavem a jeho projekce `_inspection_from_context` trvá 0,016 s.
Výběr započítaných výsledků pod 1 ms, sestavení příspěvků 1 ms, přiřazení
56 odměn 4 ms a přehled dokončených sezón 38 ms jsou malé proti ověření
odehraných zápasů. Při každém ze dvou GET se používá aktuální žebříček.

| První GET | W52 72/166 | W52 160/166 | FAX 1 040/65 |
|---|---:|---:|---:|
| SELECT / řádky / bloby, obě verze | 892 / 895 / 860 | 892 / 895 / 860 | 1 057 / 767 / 747 |
| Komprimované / načtené B | 24 396 967 / 172 365 855 | 43 255 856 / 294 338 801 | 117 828 207 / 818 656 563 |
| Writer volání A → B | 26 158 → 26 358 | 28 267 → 28 467 | 76 220 → 76 220 |
| Writer, bajty A → B | 108 628 405 → 143 071 776 | 116 081 108 → 153 330 215 | 431 038 651 → 431 038 651 |
| GC generací 0/1/2 A → B | 3529/320/29 → 34/2/1 | 4060/369/32 → 34/3/1 | 9496/862/22 → 188/16/2 |
| Délka těla HTTP v bajtech, obě verze | 247 712 | 385 038 | 4 099 818 |

## Postup změn

1. **Výsledky skupin.** Původní kompletace znovu počítala pořadí a pavouka,
   přestože je právě sestavila pro stejný plán. Nyní se předají přímo.
   V uzavřeném týdnu se kanonické bajty hraného zápasu ze sestavení tabulky
   mohou použít ještě jednou při ověření celého výsledku. Shodovat se musí
   objekt i úplná aktuální vnořená hodnota. Spojené bajty a kontrolní snímky
   mají strop 32 MiB za týden. Po vyčerpání se znovu kóduje. Pole zápasů
   se zapisuje v původním pořadí, ostatní členy se řadí jako v kanonickém JSON.
   Walkover si ponechá vlastní otisk. Cizí typ, změněné serializátory či
   vyloučení pole použijí původní výpočet. Na konci týdne se kontext vyprázdní
   i při výjimce. Žádné nové sdílení mezi dotazy. Přesun části práce z
   Python JSON do writeru vysvětluje více měřených volání a bajtů.
   Ve čtvrtém okně W52 poklesl počet sestavení pořadí z osmi na čtyři.
   Samostatné ABBA `group` zkrátilo GET o 1,4 a 7,8 %, špičku RSS o 4,8
   a 7,1 %. Celkový čas se změnil o +0,4 a −5,8 %. U nejkratší kariéry
   se celkový čas zvýšil o 5,9 %.
2. **Frekvence cyklického GC.** Velká část objektů jednoho týdne musí
   zůstat živá do ověření výsledků. Automatické průchody je opakovaně
   povyšovaly do starších generací. V synchronním úseku hlavního vlákna
   CPythonu 3.11/3.12 s výchozím nastavením 700/10/10 proto dočasně
   zvyšujeme první práh. GC zůstává zapnutý. Po uvolnění pracovních dat
   proběhne případný dlužný mladý průchod ještě před návratem a práh
   se obnoví i při výjimce. Změna je procesová, takže během úseku může
   ovlivnit frekvenci sběru i u jiných vláken. Vlastní nastavení,
   vypnutý GC, jiné verze a volání z vedlejšího vlákna zachovávají
   původní režim. Samostatní čtenáři si ponechávají dosavadní pravidla.
   Při prahu 32 768 (`cadence`) se GET zkrátil o 31,2 a 27,7 %,
   ale jeden druhý GET u 72 hráčů trval 225 ms. Profilový mezikrok
   262 144 (`large`) u FAX stále spotřeboval 7,35 s v GC oproti 7,57 s při
   32 768. Při 524 288 už je to 4,65 s. Na W52 se omezily také průchody
   uvnitř Finals. Výšku prahu ověřují celé sekvence níže včetně RSS
   a následujících příkazů. Nejde o garantovaný paměťový limit.

## Od otevření po první příkaz

Jeden vzorek měření znamená nový proces, novou kopii, jedno fyzické otevření
SQLite a nový server Uvicorn. A1, B1, B2, A2 čtou vždy stejný soubor.
Čtení originálu a kontrola kopie předem zahřívají souborovou cache OS.
Nikde se nemaže OS cache. Studený je proces, modely a projekce. Generování,
kopie, kontroly otisků a ukončování serveru nejsou součástí latencí.
U každého kroku jsou zveřejněny jednotlivé wall/CPU sekundy, počáteční
a koncové RSS i dosavadní maximum procesu v KiB. Výstupní velikost souboru
se měří po zavření SQLite. Dvojice v každém rameni mají shodný průměr
a medián. Znak Δ uvádí 100 × (B/A − 1). Jde o pozorování na sdíleném
stroji, nikoli odhad p95.

* `imports` zahrnuje načtení enginu, serveru a přípravu event loopu.
  `open` začíná vytvořením Admin aplikace a zahrnuje kontrolu úložiště,
  autentizované otevření, startup lifespan a naslouchání na lokálním portu.
  `first` měří od odeslání GET po dočtení posledního bajtu celé HTTP
  odpovědi klientem. `ready` je součet `open + first`.
  `with_imports` navíc započítává načtení modulů. Úvodní indikátor
  ani dostupnost health endpointu se za připravenou kariéru nepočítá.
* `final` jsou W52 72/10, 72/62, 72/166 a 160/166. `fax` obsahuje vedle FAX
  i W52 72/114 a 160/62 na vlastních jádrech. Následuje opakovaný GET,
  skutečný Preview, Execute s inspekcí, GET draftu, Save, zastaralý Save
  (409), GET uložené verze a historie. `command` sčítá Preview, Execute,
  GET draftu, Save a GET uložené verze. Ve W52 jde o přechod týdne,
  ve FAX o vyřízení čekajícího Entry. Oba testované stromy mají stejná
  dvě UUID pro nové revize, aby šlo porovnat i syrové odpovědi HTTP.
* `cold_saved` zahrnuje nové otevření aplikace, spojení a lifespan
  ve stejném interpretu a první kompletní GET po Save. `recovery` zahrnuje
  kontrolu cíle, potvrzený POST Restore a první GET obnovy. Ještě jeden GET
  ověřuje stabilitu. Nový interpret po Restore se testuje zvlášť.
* Kontrolní série `short`, `repeat` a `isolated` posílají Preview přímo z
  první odpovědi, ještě před druhým GET a před čtením rodokmenu měřičem.
  `repeat` opakuje i celý restart a Restore na obou W52/166. Kratší okna
  a FAX končí po uložení a kontrole historie. Výkonnostní běhy nemají
  profiler ani SQLite trace. Nezávislé úlohy využívaly další jádra
  téhož stroje. Kolísání je vidět i ve startu, který úprava čtení edic
  nemění. V B1 série `fax` se do startu promítlo ukončování předchozího
  procesu (36,65 s wall při 18,72 s CPU). V A1 `repeat` 72/166 se při
  rozběhu dělil proces o CPU s Chromiem, poté přešel na volné jádro.
  Tyto vzorky zůstaly včetně CPU v datech. V následné sérii FAX
  se před každým startem čekalo na úplný konec předchozího procesu.

Datová příloha obsahuje 26 úplných sérií ABBA (104 měřených běhů včetně
meziverzí), 23 diagnostických záznamů, 16 samostatných pozorování GC,
12 navigací v prohlížeči a zvlášť neúplnou sérii Restore u FAX.
Časy v tabulkách jsou v sekundách, pokud není uvedeno jinak.
Šipka ukazuje průměr A → B. U každé
fáze se v JSON uvádí také [průměr, medián, minimum, maximum] zvlášť
pro wall a CPU. Hráči / ordinal označuje velikost populace a index týdne.

**Otevření a první zobrazení**

| Hráči / ordinal | Importy | Start | První GET | Start + GET | Opakovaný GET |
|---|---:|---:|---:|---:|---:|
| 72 / 10 | 2,883 → 2,767 | 1,539 → 1,413 | 4,065 → 2,732 (-32,8 %) | 5,604 → 4,146 (-26,0 %) | 0,029 → 0,061 |
| 72 / 62 | 2,636 → 2,866 | 1,662 → 1,782 | 7,698 → 5,427 (-29,5 %) | 9,360 → 7,209 (-23,0 %) | 0,041 → 0,055 |
| 72 / 114 | 4,242 → 4,981 | 4,640 → 2,691 | 18,259 → 8,750 (-52,1 %) | 22,898 → 11,442 (-50,0 %) | 0,068 → 0,066 |
| 72 / 166 | 2,632 → 3,470 | 2,996 → 3,648 | 16,261 → 11,908 (-26,8 %) | 19,257 → 15,555 (-19,2 %) | 0,071 → 0,073 |
| 160 / 62 | 4,003 → 3,509 | 4,234 → 2,484 | 15,689 → 6,727 (-57,1 %) | 19,924 → 9,211 (-53,8 %) | 0,107 → 0,103 |
| 160 / 166 | 2,937 → 2,989 | 3,903 → 3,974 | 17,810 → 12,044 (-32,4 %) | 21,713 → 16,018 (-26,2 %) | 0,141 → 0,124 |

**První příkaz a uložení**

| Hráči / ordinal | Preview | Execute včetně inspekce | GET draft | Save | GET Saved | Součet |
|---|---:|---:|---:|---:|---:|---:|
| 72 / 10 | 0,078 → 0,115 | 0,115 → 0,209 | 0,055 → 0,037 | 0,037 → 0,036 | 0,068 → 0,029 | 0,354 → 0,426 |
| 72 / 62 | 0,078 → 0,087 | 0,137 → 0,139 | 0,037 → 0,066 | 0,028 → 0,049 | 0,044 → 0,106 | 0,323 → 0,446 |
| 72 / 114 | 0,116 → 0,085 | 0,242 → 0,175 | 0,101 → 0,091 | 0,032 → 0,030 | 0,093 → 0,059 | 0,584 → 0,441 |
| 72 / 166 | 0,098 → 0,093 | 0,199 → 0,198 | 0,063 → 0,095 | 0,028 → 0,034 | 0,085 → 0,115 | 0,472 → 0,536 |
| 160 / 62 | 0,148 → 0,323 | 0,370 → 0,249 | 0,090 → 0,062 | 0,084 → 0,062 | 0,279 → 0,073 | 0,970 → 0,768 |
| 160 / 166 | 0,178 → 0,158 | 0,446 → 0,322 | 0,206 → 0,107 | 0,052 → 0,075 | 0,192 → 0,166 | 1,073 → 0,829 |

**Znovuotevření a obnova**

| Hráči / ordinal | Restart | GET po restartu | Restore POST | GET po Restore | Obnova vč. preflight a GET |
|---|---:|---:|---:|---:|---:|
| 72 / 10 | 0,912 → 0,874 | 3,484 → 2,384 | 0,753 → 0,667 | 2,352 → 1,230 | 3,112 → 1,903 |
| 72 / 62 | 1,413 → 1,898 | 7,001 → 5,168 | 2,076 → 2,199 | 6,481 → 3,449 | 8,565 → 5,657 |
| 72 / 114 | 3,302 → 2,267 | 16,241 → 8,040 | 7,595 → 4,199 | 12,100 → 8,444 | 19,708 → 12,657 |
| 72 / 166 | 3,595 → 3,809 | 19,393 → 14,365 | 5,630 → 6,148 | 14,364 → 10,626 | 20,050 → 16,799 |
| 160 / 62 | 2,779 → 2,082 | 13,039 → 6,924 | 7,984 → 4,270 | 9,797 → 5,817 | 17,799 → 10,098 |
| 160 / 166 | 4,002 → 4,553 | 17,721 → 15,465 | 9,635 → 9,523 | 16,940 → 12,826 | 26,593 → 22,375 |

**CPU v sekundách a RSS v MiB**

| Hráči / ordinal | CPU start + GET | CPU příkaz | CPU obnova | RSS po GET | Maximum procesu |
|---|---:|---:|---:|---:|---:|
| 72 / 10 | 5,597 → 4,043 | 0,347 → 0,417 | 2,865 → 1,897 | 218 → 211 | 241 → 235 |
| 72 / 62 | 9,232 → 7,148 | 0,314 → 0,415 | 8,504 → 5,612 | 214 → 214 | 249 → 240 |
| 72 / 114 | 20,562 → 11,277 | 0,515 → 0,423 | 18,226 → 12,486 | 234 → 217 | 251 → 243 |
| 72 / 166 | 19,102 → 15,218 | 0,466 → 0,513 | 19,891 → 16,674 | 235 → 220 | 256 → 246 |
| 160 / 62 | 17,972 → 9,117 | 0,868 → 0,749 | 15,748 → 10,012 | 247 → 229 | 279 → 268 |
| 160 / 166 | 21,619 → 15,912 | 1,069 → 0,824 | 26,434 → 22,265 | 255 → 237 | 287 → 275 |

**Kontrola s okamžitým Preview**

| Hráči / ordinal | První GET | Start + GET | Včetně spuštění a importů | Preview | Příkaz vč. obou GET a Save |
|---|---:|---:|---:|---:|---:|
| 72 / 10 | 6,495 → 3,072 (-52,7 %) | 8,657 → 5,170 (-40,3 %) | 13,729 → 10,450 | 0,105 → 0,092 | 0,592 → 0,309 |
| 72 / 62 | 9,667 → 8,235 (-14,8 %) | 12,032 → 11,225 (-6,7 %) | 16,875 → 15,588 | 0,097 → 0,118 | 0,457 → 0,506 |
| 72 / 114 | 14,667 → 7,674 (-47,7 %) | 17,376 → 9,996 (-42,5 %) | 20,965 → 12,905 | 0,084 → 0,089 | 0,390 → 0,416 |
| 72 / 166 | 20,650 → 11,200 (-45,8 %) | 27,746 → 14,677 (-47,1 %) | 34,150 → 18,151 | 0,109 → 0,131 | 0,599 → 0,790 |
| 160 / 62 | 13,738 → 9,002 (-34,5 %) | 17,248 → 11,997 (-30,4 %) | 21,863 → 17,318 | 0,297 → 0,243 | 0,814 → 0,798 |
| 160 / 166 | 25,020 → 14,456 (-42,2 %) | 30,392 → 19,178 (-36,9 %) | 34,443 → 23,451 | 0,206 → 0,245 | 0,970 → 1,359 |
| 1040 / 65 | 72,091 → 43,625 (-39,5 %) | 89,955 → 66,568 (-26,0 %) | 93,794 → 70,403 | 3,913 → 3,395 | 23,977 → 16,571 |

### Co se stalo s čekáním po otevření

V hlavní sérii 72/10, 72/62 a 72/166 byly součty prvního příkazu s oběma
GET a Save o 72, 123 a 64 ms pomalejší. U 160/166 byl příkaz o 244 ms
rychlejší, ale samotný Save měl jeden vzorek 99 ms. U 160/62 trval
jeden Preview 502 ms proti zbylým 141–156 ms. V kontrolní sérii s přímým
Preview se změny lišily, celý příkaz u 160/166 vzrostl i o 389 ms
(v B2 zabral samotný Execute 910 ms). V těchto sériích je výrazný rozptyl
i mimo upravený kód. Velké relativní úspory v souběžných oknech 72/114
a 160/62 nelze celé připsat úpravě. Už samotné otevření, které úprava
neurychluje, se v těchto dvou oknech lišilo přibližně o 42 %.

Profil A i B u 160/166 čte při opakovaném GET přesně 134 blobů,
při Preview 212, Execute 956, GET draftu 134, Save 0 a GET po Save 447.
V obou případech je to postupně 4 878 262, 1 486 115, 7 262 327, 4 878 262,
0 a 5 971 802 načtených bajtů. Projekce uzavřených týdnů se do těchto
kroků nepřesunula. Podobně jsou shodné objemy v okně 72/166.
Doba v GC u pěti částí příkazu při profilování vyšla pro 72/166 celkem
27 → 49 ms a u 160/166 celkem 88 → 62 ms. Absolutní milisekundové
regrese zůstávají relevantní, především u často opakovaných kroků.

V další diagnostice `pauses` byly aktivní pouze callbacky GC, bez SQL trace
a cProfile. Tabulka udává průměr času v GC v milisekundách ve dvou vzorcích
každého ramene. Součet příkazu opět zahrnuje oba GET po změně stavu.

| Hráči / ordinal | První GET | Opakovaný GET | Preview | Příkaz včetně Save |
|---|---:|---:|---:|---:|
| 72 / 62 | 2529,5 → 39,3 | 3,4 → 3,6 | 4,6 → 5,1 | 16,9 → 16,4 |
| 160 / 62 | 2563,9 → 21,3 | 5,9 → 7,4 | 13,4 → 13,7 | 43,3 → 37,1 |
| 72 / 166 | 5432,7 → 37,1 | 6,1 → 5,8 | 15,4 → 8,6 | 73,1 → 26,6 |
| 160 / 166 | 5855,0 → 21,2 | 9,4 → 19,7 | 14,8 → 22,8 | 88,4 → 162,3 |

Při 160/166 se v `pauses` prodloužil GC u následného příkazu v průměru
o 74 ms, při druhém GET o 10 ms. V B2 při Execute připadlo 140 ms jen
na generaci 0. Počet sběrů u Execute byl ve všech čtyřech případech
52/3/5 a u Preview 25/2/1. Opakování GET mělo 28/2/1 → 27/3/1.
Pozorované změny latence tedy mají podstatně menší řád než úspora při
otevření. Dvojice běhů nevylučuje občasnou delší pauzu.

Velikost SQLite po Restore se mezi rameny v žádném okně W52 nelišila.
U 72 hráčů činila postupně 4 169 728, 14 061 568, 24 051 712 a 34 189 312 B.
U 160 hráčů to bylo 22 802 432 a 56 664 064 B. Měřené velikosti nezahrnují
dočasné journal soubory za běhu.

**Samostatné ABBA na jednom jádře** (`steady`, okamžité Preview, bez souběžných měření)

| Hráči / ordinal | První GET | Start + GET | Opakovaný GET | Preview | Execute | Save | Celý příkaz |
|---|---:|---:|---:|---:|---:|---:|---:|
| 72 / 166 | 22,073 → 10,779 (-51,2 %) | 26,036 → 15,026 (-42,3 %) | 0,078 → 0,100 | 0,087 → 0,143 | 0,233 → 0,251 | 0,037 → 0,030 | 0,617 → 0,606 |
| 160 / 166 | 23,047 → 15,547 (-32,5 %) | 28,268 → 21,100 (-25,4 %) | 0,148 → 0,216 | 0,188 → 0,229 | 0,394 → 0,476 | 0,065 → 0,082 | 1,052 → 1,192 |

V této samostatné sérii se při 160/166 prodloužil celý příkaz o 140 ms.
Při 72/166 se zkrátil o 11 ms. Přímý Preview se v obou případech zpomalil
(o 41 a 56 ms). Součet otevření, obou GET a příkazu se změnil z 29,47
na 22,51 s a z 26,73 na 15,73 s. Tyto součty zahrnují GET draftu i Saved
a vynechávají samostatné ověření odmítnutého Save a procházení rodokmenu.

### Výchozí počet čtenářů

Při povolení čtyř jader rozhoduje o počtu procesů stávající rozpočet paměti
a CPU. W52/166 umožňuje čtení po segmentech. Každý čtenář má vlastní
read-only spojení a jeho dosavadní politika GC v soukromém procesu zůstává
stejná. Úprava prahu ve sdíleném procesu se tak v paralelním průchodu
neuplatní. U FAX přes hranice týdnů se i ve výchozím nastavení používá
sekvenční průchod (`_scan_cross_week`).

**Pouze čtení** (`auto`)

| Hráči / ordinal | Start | První GET | Start + GET | Opakovaný GET |
|---|---:|---:|---:|---:|
| 160 / 166 | 4,848 → 7,340 | 7,766 → 9,115 (+17,4 %) | 12,614 → 16,455 (+30,4 %) | 0,100 → 0,174 |

**Další série s okamžitým Preview** (`defaults`)

| Hráči / ordinal | Start | První GET | Start + GET | Opakovaný GET | Preview | Celý příkaz |
|---|---:|---:|---:|---:|---:|---:|
| 72 / 166 | 4,581 → 4,132 | 6,924 → 7,160 (+3,4 %) | 11,504 → 11,292 (-1,8 %) | 0,075 → 0,068 | 0,104 → 0,094 | 0,549 → 0,471 |
| 160 / 166 | 5,820 → 5,832 | 10,160 → 9,100 (-10,4 %) | 15,980 → 14,932 (-6,6 %) | 0,164 → 0,147 | 0,194 → 0,190 | 0,987 → 0,948 |

| Série / hráči | CPU rodiče pro start + GET (s) | CPU všech potomků (s) | Max RSS rodiče (MiB) | Nejvyšší RSS jednoho potomka (MiB) |
|---|---:|---:|---:|---:|
| auto / 160 | 5,175 → 7,689 | 28,61 → 31,77 | 189 → 190 | 223,20 → 203,83 |
| defaults / 72 | 4,783 → 4,360 | 24,84 → 24,82 | 178 → 178 | 204,65 → 190,99 |
| defaults / 160 | 6,158 → 6,438 | 37,46 → 31,44 | 190 → 190 | 220,15 → 203,18 |

CPU potomků je z Linux `RUSAGE_CHILDREN` za celý běh. Maximum potomka
není souběžné maximum celé skupiny procesů. Počty přečtených blobů
rodiče v těchto bězích nezahrnují čtení potomků.

První paralelní série u 160 hráčů dopadla hůř. Vedle pomalejšího GET
se zhoršila i nepozměněná část otevření ještě před vytvořením čtenářů.
Čas potomků vzrostl z 28,61 na 31,77 s CPU. Největší potomek si vyžádal
přibližně o 19 MiB méně. Srovnání otevření jednoho čtenáře se čtyřmi proto
nelze použít jako odhad přínosu změny. Porovnávat je třeba uvnitř série.

V druhé sérii `defaults` se u 160 hráčů otevření prakticky nezměnilo
a první GET zrychlil o 10,4 %. U 72 hráčů první GET zpomalil o 3,4 %.
U obou populací se zkrátil navazující příkaz a klesla špička největšího
potomka. Data nepotvrzují stabilní zrychlení paralelní cesty. Spolehlivěji
se projevuje změna při sekvenčním čtení včetně FAX.

### Hustší okno FAX

V samostatné sérii ABBA `isolated` na jednom jádře stoupl čas otevření
ze 17,86 na 22,94 s. Naopak první GET klesl ze 72,09 na 43,63 s a opakovaný
z 2,875 na 2,607 s. CPU pro otevření a GET dosáhl 88,77 → 65,17 s.
RSS po GET je 1 105 MiB u obou verzí. Průměr špiček do kontroly historie
po Save klesl z 1 171 na 1 154 MiB.

| Běh | Start | GET | Ihned Preview | Execute | Save |
|---|---:|---:|---:|---:|---:|
| A1 | 17,764 | 75,922 | 3,475 | 11,153 | 0,311 |
| B1 | 21,321 | 40,819 | 3,067 | 6,195 | 0,171 |
| B2 | 24,566 | 46,430 | 3,723 | 7,274 | 0,209 |
| A2 | 17,963 | 68,261 | 4,352 | 10,016 | 0,389 |

V této sérii se doba prvního příkazu s GET draftu (5,015 → 3,802 s)
a Saved (4,114 → 2,450 s) zkrátila o 7,41 s. Spotřeba CPU pro tento součet
klesla z 23,71 na 16,50 s. Soubor po Save měl ve všech bězích 133 099 520 B.

### FAX a časový limit Restore

Dlouhá série na 1 040 hráčích skončila po A1, B1 a B2 dvěma timeouty
výchozího A2 při potvrzování Restore do `rev-000089`. Druhý pokus použil
novou kopii bez souběžných měření kariér na témže jádře. Oba skončily
`TimeoutError` při běžném limitu HTTP 120 s. Měřič vypisuje kompletní
sekvenci až po úspěchu. Tyto pokusy nemají platný čas dokončení a nejsou
započítány jako 120 s. Po timeoutu nelze ze samotné chyby transportu
rozhodnout o výsledku zápisu na serveru. Každý pokus měl vlastní kopii.
JSON zachovává `failed_attempts` a tři kompletní běhy v
`incomplete_fax_restore`. Závěr o zrychlení Restore z nich nelze učinit.

| Běh | Start | GET | Další GET | Preview | Execute | Save | Restart + GET | Restore POST | GET po něm | Max RSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | 22,89 | 73,73 | 3,02 | 3,16 | 9,39 | 0,23 | 92,15 | 105,90 | 19,75 | 2 300 |
| B1 | 36,65 | 39,15 | 2,89 | 2,98 | 7,07 | 0,23 | 69,40 | 110,18 | 20,88 | 2 301 |
| B2 | 22,76 | 51,62 | 2,82 | 2,85 | 6,73 | 0,20 | 57,68 | 107,27 | 21,13 | 2 317 |

Všechny tři úspěšné sekvence končí shodnými těly odpovědí a kořeny včetně
obnovy. Na disku mají po zavření 133 099 520 B. První GET vyžaduje okolo
1,1 GiB RSS a obnova v témže procesu přibližně dvojnásobek. Časová
rezerva Restore je malá i u B. Samostatná série `isolated` končí po
kontrole Save a historie a slouží k posouzení prvního načtení.

## Kdy lze v Chromiu skutečně hrát

Měřeno v milisekundách. První sloupec s časy obsahuje všechny čtyři
vzorky v pořadí A1, B1, B2, A2. Zbývající sloupce jsou průměry A → B.
Dílčí síťové časy jsou doby trvání jednotlivých požadavků.

| Série | Jednotlivé navigace | Opening status | Plný GET | Od konce GET po ovládání | Celá navigace |
|---|---|---:|---:|---:|---:|
| web | 8916, 11965, 11135, 11745 | 3315 → 3548 | 4407 → 4392 | 190 → 65 | 10331 → 11550 |
| ui | 4166, 4084, 5138, 4326 | 1155 → 1254 | 2160 → 1869 | 83 → 92 | 4246 → 4611 |
| desktop | 4554, 3490, 3134, 3518 | 872 → 760 | 2108 → 1767 | 45 → 62 | 4036 → 3312 |

Při souběhu na jediném jádře (`web`) vzrostl čas dostupného ovládání
o 11,8 %, na dvou jádrech (`ui`) o 8,6 %, a to navzdory kratšímu GET.
Na čtyřech jádrech bez jiného benchmarku (`desktop`) se naopak navigace
zkrátila o 17,9 % a samotný GET o 16,2 %. Liší se i doba před prvním
požadavkem Adminu. Každý vzorek zahrnuje načtení HTML a JS, inicializaci
klienta, síťové čekání a vykreslení. Všech 12 odpovědí na hlavní GET
mělo po dekódování 128 717 B. U takto krátké kariéry nelze na základě
těchto výsledků slíbit stabilní zrychlení z pohledu uživatele.

Prohlížeč používá vlastní malou kariéru z oficiálního scénáře
`tour-entry-portfolio-create` se dvěma odehranými edicemi, 12 zápasy a Saved
v W10. Měřič používá identickou kopii katalogu, nový server i nový profil
Chromia pro každé otevření. Ověří oba statusy 200, správný Saved HEAD,
zobrazený žebříček, viditelné povolené tlačítko postupu, dva snímky vykreslení
a nula POSTů. Čas běží od navigace, včetně stažení aplikace, přes
`opening-status` až po aktivní ovládání. Server před navigací obsloužil
health a výpis katalogu. Záznamy `opening` a `full` jsou
[start v ms, konec v ms, dekódované bajty] z Resource Timing. Kontrolní
test blokující vydání odpovědi se při měření nepoužívá. Přesnost určení
okamžiku zpřístupnění omezuje 35ms interval sondy a čekání na dva snímky.

Následující příklad spustit v kořeni PR s exportovanými `A`, `B`, `PR`
a `D` podle návodu níže a s již sestaveným webem v obou kopiích.
Vytvoří jediný nový katalog v dosud nepoužitém podadresáři a zachová ho
pro opakování. Pro změnu CPU upravit afinitu nad celým příkazem.

```bash
export CHROME_BIN=/usr/bin/chromium
PYTHONPATH="$PR/src:$PR" taskset -c 0-3 python - <<'PY'
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from tests.api.test_gen2_managed_campaign_browser import browser
from tests.support.gen2_managed import call, serve_managed

fixture = Path(os.environ["D"]) / "managed-source"
assert not fixture.exists()
with serve_managed(fixture, web=True) as (_, base, _):
    saved = browser(base, "tour-entry-portfolio-create")["saved"]

for arm in "ABBA":
    root = os.environ[arm]
    os.chdir(root)
    os.environ["PYTHONPATH"] = f"{root}/src:{root}"
    with tempfile.TemporaryDirectory() as tmp:
        copy = shutil.copytree(fixture, Path(tmp) / "copy")
        with serve_managed(copy, web=True) as (client, base, _):
            run, = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
            subprocess.run([
                "node", os.environ["PR"] + "/tools/bench_gen2_admin_browser.mjs",
                base, run["run_id"], run["branch_id"], saved,
            ], check=True)
PY
```

## Kontroly správnosti

* Porovnání všech úspěšných odpovědí i odmítnutého požadavku kontroluje
  HTTP status, délku v bajtech, SHA-256 přesného těla a SHA-256 celého
  kanonického JSON. Měřič neodstraňuje hodiny, jména, pořadí ani otisky.
  Čtení, Preview a zastaralý požadavek nemění počet SQLite zápisů, otevřenou
  transakci, verzi a délku draftu, čekající bloby, HEAD, root, Tour ani stav
  Python RNG. Ve všech dokončených bězích se shodují příslušná Saved ID, kořeny,
  checkpoint, Tour, komponenty, fakta a rodokmen. Záznam `responses` má
  pořadí [status, délka, raw SHA-256, canonical SHA-256]. Pole `source`,
  `saved`, `restored` obsahují ID, root, checkpoint, Tour a tři otisky
  komponent, faktů a předků. Přehled v JSON sdílí identitu mezi sériemi
  po přesném porovnání jejich společných položek.
* Nové testy ověřují strop včetně hraničního bajtu, pořadí, změnu vnořených
  hodnot včetně −0,0, cizí a odvozený typ, vlastní serializátor, starší
  ochranu odměn, kontext zkopírovaný přes výjimku a návrat GC včetně
  vlastního nastavení a dalších vláken. Reálný test W52/10 porovnává
  streamovaný otisk s nezávislým kanonickým JSON všech polí, detail posledního
  zápasu s počtem výměn a vítězem a všechny logické řádky šesti tabulek L5
  kolem čtení a preflightu. Po zahřátí záměrně poškodí blob na vlastní
  i jiné přípojce se stejným HEAD. Oba pokusy musí odmítnout výsledek.
  Po obnově vrátí opakované potvrzení 409, budoucí Finals zmizí a v novém
  procesu proběhne přijetí hráčů, Save a další studený restart před losem.
  Stejný scénář prošel i s writerem `verify`. V samostatném kontrolním GET
  se shodovalo všech 6 452 kódování s Pythonem a totožné tělo vrátil také
  běh bez C++ (`writer-off`).
* `test_recovery_career` na 72/62 s úplným přehráním od genesis (121 revizí,
  120 kroků, bez kotvy) a na 160/166 s první i poslední uzávěrkou vrací
  bajtově stejné výsledky jako #2349. Součástí je izolace sourozence,
  odmítnutí cizího cíle a změny zdroje, rollback transakce, porušení
  checkpointu, souhrnu, účtenek, přechodů a událostí. U 160/166 při první uzávěrce
  se skrylo 60 zápasů Finals a při poslední 15 ze 60. Pokračování
  po restartu se shodovalo s nepřerušeným postupem. Úplné přehrání
  1 040 hráčů od počátku zde neměříme.
* Místní běhy zahrnují 74 testů projekce, indexů a obnovy, 78 testů skupin,
  historických zápasů a Vieweru, 3 HTTP testy uzavřených edic a portfolia
  a 3 HTTP testy Restore a forků. Starší migrační testy hlásí upozornění
  SQLAlchemy na zastaralý podpis posluchače. Měřič má 11 testů porovnání.
  Klasifikaci cest pokrývá 138 testů. Dalších 13 testů ověřilo způsobilost
  pro Finals na W52 a W61, vazbu historie přihlášek a zobrazení skutečného
  stránkovaného žebříčku bez budoucích odměn ve Vieweru.
  Prošly také testy přepínání Runů, forků a stránkování sportovní historie během draftu. Test katalogu
  původně skončil před přepnutím Runů. Seznam v něm postrádal dva již
  dostupné profily automatického Entry a portfolia. Po doplnění přesných
  identifikátorů z #2349 prošel s přísnou rovností množin. Katalog enginu
  se nezměnil.
* Sestavení skutečného webu a lokální Chromium 151.0.7922.173 na Linuxu
  s Node 24.19.0 ověřily otevírací stav bez předčasných ovládacích prvků,
  hraní dvou edic, Save, nové spuštění bez zápisů, audit a dvě kontroly
  historie Vieweru včetně čtení z vlastní linie. První pokus v omezeném
  prostředí skončil `ECONNRESET` při startu Chromia kvůli nedostupnému
  systémovému sandboxu. Opakování v podporovaném prostředí prošlo bez úpravy
  bezpečnostních přepínačů prohlížeče. Žádné místní měření na Windows/macOS.
* Nová cesta JSON je v `.github/workflows/ci.yml` i regresním testu výslovným
  vstupem backendu. Další neznámé JSON nadále vyžaduje úplnou kontrolu.
  Přesný výsledek Fast CI a navazujících kontrol je u příslušného SHA
  v Draft PR. Ruční kompletní sada a brány Ready zůstávají samostatné.
  Výsledky nepředstavují souhlas s vydáním ani se sloučením.

## Jak měření zopakovat

Použít dvě čisté pracovní kopie A a B uvedené nahoře a měřič z tohoto PR
(`7d8c80875a4c2740ca54d65b956a7bc38dc3f79a`, kontrola odpovědí agregátorem
`b6c11784736ab45c59ce182e44fd29d2d43fd2c8`).
V obou stejný Python a zámek `.github/requirements/fast-ci-linux.lock.txt`.
Překlad ověřit v obou kopiích přes `python tools/build_gen2_canonical.py --check`
a porovnat SHA-256 modulu. Následující příkazy předpokládají absolutní cesty
`A`, `B`, `PR` a nový prázdný adresář `D`. Vygenerovat jen chybějící vstupy.
Nově vygenerovaná kariéra dostane vlastní identitu. Pro všechny čtyři běhy
ponechat stejný zavřený soubor.

```bash
export PYTHONHASHSEED=0 SQUASH_GEN2_CPP_CANONICAL=on
export SQUASH_GEN2_SLOT_WORKERS=1 SQUASH_GEN2_MAX_READERS=1
cd "$A"
export PYTHONPATH="$A/src:$A"
python tools/make_gen2_recovery_depth.py "$D/career" --players 72
python tools/make_gen2_recovery_depth.py "$D/wide" --players 160
python tools/bench_fax_endurance.py run --label admin2350 --leg pilot \
  --planned-seasons 4 --target-ordinal 65 --db "$D/fax.sqlite" \
  --jsonl-out "$D/fax.jsonl" --json-out "$D/fax.json" \
  --no-verify-reopen --no-verify-restore
```

Poslední dva přepínače platí jen pro stavbu vstupu. Fyzické znovuotevření
a Restore ověřuje následný běh skutečného serveru. Například pro 160/166
použít následující smyčku. Zvolit stejný dostupný CPU pro obě verze.
Měřič odmítne otevřené vedlejší soubory SQLite, vždy ověří hash vstupu
a běží nad vlastní dočasnou kopií.

```bash
casefile="$D/wide/166.sqlite"
age=9
for leg in A1 B1 B2 A2
do
  root="$A"
  if [[ "$leg" == B* ]]
  then
    root="$B"
  fi
  cd "$root"
  export PYTHONPATH="$root/src:$root"
  taskset -c 3 python "$PR/tools/bench_gen2_admin_projection.py" \
    "$casefile" --age "$age" > "$D/$leg.json" || exit 1
done
python "$PR/tools/compare_gen2_admin_projection.py" \
  "$D"/{A1,B1,B2,A2}.json > "$D/paired.json"
```

Pro FAX zvolit `"$D/fax.sqlite"` a `age=15`. Pro jednotlivá W52 okna
změnit cestu a vždy oddělit výstupy. Pro diagnostiku přidat `--mode profile`
a pro čisté čtení `--read-only`. Kontrolní série s Preview ihned po prvním
GET používá `--direct-preview`, série `short`, `isolated`, `steady` a `defaults` navíc
`--through-save`. Pro `pauses` použít `--mode gc --through-save` bez přímého
Preview. Pro `auto` a `defaults` zrušit proměnnou `SQUASH_GEN2_MAX_READERS` a použít
`taskset -c 0-3`. V `auto` zvolit `--read-only`. Volitelný
`--launch-clock` je údaj `time.perf_counter()` rodičovského Pythonu
bezprostředně před `subprocess.Popen` na stejném Linuxu. Samostatný údaj
`bootstrap_wall` pak zahrnuje spuštění procesu až po vstup do měřené
části včetně standardních importů, argumentů a přípravy prázdného adresáře.
Agregátor vyžaduje čtyři shodné sady odpovědí a odmítne směs profilování
a běžného měření. Ověřuje také statusy, oba otisky a bajtovou shodu
opakovaných GET uvnitř každého běhu.

### Opakování kontrol

Ve stromu PR s `PYTHONPATH="$PR/src:$PR"`, stejným prostředím a lokálním
Chromiem. Příkazy nad existujícími W52 kopiemi šetří novou simulaci.

```bash
python -m pytest -o addopts= -q \
  tests/experiment_gen2/test_{admin_closed_projection,recovery_history,grouped_finals_match_history}.py \
  tests/api/test_gen2_{inspection_workers,inspection_integrity,managed_viewer_history_guard}.py \
  tests/domain/test_{calendar_slot_edition_index,calendar_group_withdrawals,calendar_native_groups_contract,native_group_slot_dependencies,tournament_group_standings_authority}.py \
  tests/tools/test_{compare_gen2_admin_projection,fast_ci_scope}.py
python -m pytest -o addopts= -q \
  tests/api/test_gen2_{closed_editions,admin_restore,history_restore,fork_history,native_entry_portfolio_fork}.py \
  tests/api/test_gen2_{managed_admin,managed_fork,managed_sport_history}.py
python -m pytest -o addopts= -q \
  tests/experiment_gen2/test_native_finals_admission.py tests/api/test_gen2_managed_entry_history_guard.py \
  tests/api/test_gen2_managed_viewer_entries.py::test_actual_ranking_is_paginated_and_never_uses_future_awards
SQUASH_GEN2_CPP_CANONICAL=verify python -m tests.experiment_gen2.test_admin_projection_career "$D/career/10.sqlite"
python -m tests.experiment_gen2.test_recovery_career "$D/career/62.sqlite" --replay
python -m tests.experiment_gen2.test_recovery_career "$D/wide/166.sqlite"
(cd web && npm run build)
SQUASH_MANAGED_BROWSER=1 CHROME_BIN=/usr/bin/chromium python -m pytest -o addopts= -q \
  tests/api/test_gen2_managed_portfolio_browser.py tests/api/test_gen2_managed_opening_status.py \
  tests/api/test_gen2_managed_viewer_entries.py::test_managed_viewer_only_reads_saved_public_entries_from_its_own_lineage \
  tests/api/test_gen2_managed_viewer_entries.py::test_chromium_viewer_catalog_link_scope_and_historical_pages_are_read_only
```

## Co dál

1. Nejdřív zmenšit počet dočasných objektů při striktním načítání událostí.
   Profil B u FAX stále tráví 29,74 s v dekódování a dalších 15,98 s
   v projekci edic (kumulativní hodnoty). Začít rozlišením typů událostí
   a měřením jednotlivých validátorů a opakovaných snímků zápasů. Pro každou
   změnu srovnat se stávajícím úplným ověřením i na poškozených událostech.
   Ponechat omezení na týden a přesné pořadí bajtů.
2. Změřit samostatně špičku živých objektů a fáze potvrzení Restore u FAX
   na stejném cíli. Timeout nesmí vést k automatickému opakování zápisu.
   Ověřit i pozdní plnou sezónu, až bude dostupný vhodný checkpoint.
3. Pro výchozí paralelní cestu oddělit start čtenářů, rozdělení fyzických
   segmentů, případný návrat k sekvenčnímu ověření a čas od dokončení
   HTTP do prvního povoleného ovládacího prvku na delší spravované kariéře.
   Případná stránkovaná projekce vyžaduje samostatné produktové rozhodnutí
   Radima. V tomto návrhu zůstává jedna úplná odpověď.
