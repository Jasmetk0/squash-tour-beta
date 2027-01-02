# Gen II · Přepínání větví, Fork a Restore na Windows

**2. ledna 2027 · Nezávislá technická přejímka C1/C2 · [#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476)**

**Výsledek pro koordinátora** — k ověření v nové integrační sestavě předávám
celou opravu na [samostatné větvi](https://github.com/Jasmetk0/squash-tour-beta/tree/codex/2476-c1-c2-windows-acceptance).
Původní strom jako celek nepřijímám. Opravená varianta prošla cílenou
přejímkou ve Windows v popsaném rozsahu. **Sloučení zůstává pozastavené.**
Propojení s dalšími kandidáty je zatím ověřeno staticky.

| Co rozhoduje o přijetí | Výsledek |
| --- | --- |
| SQLite po tvrdém konci serveru | 4/4 na předaném stromu a 4/4 na opraveném. |
| Skutečná aplikace a Replay | Shoda 23 pozic a 1 279 těl ve čtyřech režimech. Replay 80 a 72 kroků. |
| Historie po Restore | Shoda 56 položek bez maskování ID. Viewer neukázal nahrazené ani cizí výsledky. |
| Přepínání se stránkou ve fast | Dvě párová měření z 21,40 na 6,92 s. Kontrolní průchod po poslední opravě 5,55 s. |
| Fork z aktuální revize | Samotné potvrzení z 0,067 na 6,68 s. Včetně otevření nové větve a stránky z 18,48 na 11,80 s. |
| Omezení | Ověřený MSVC modul z parentu. Nová kompilace, běh celé sestavy a vzdálené brány zůstávají otevřené. |

## Rozsah a identita

| Role | Commit | Strom |
| --- | --- | --- |
| Výchozí `buuk` po #2496 | `18059f227caa99467b5bb76c3fd728f2d42ea30a` | `132903d993dbc2f822ea815be4cbe1b3b983711f` |
| Předaný [CP-079](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8306088902) | `4b05cb3725af662b9fc1dec57f4936d1adf1d7d3` | `88e14191de20849ef1e70b646b6f8e7794197a23` |
| První oprava a párová měření | `2d04fbbeb90aa300ec68a82c0df61d5cfab2e044` | `e92817eb41587749cda348529e6f89734b830c9d` |
| Druhá oprava C1 a ověřovaný běhový kód | `fdb1d8a209068b067c368d9ee146e45782e489b8` | `e90523815b96ded000240317eefba9a55ea555d8` |

[Naměřené hodnoty a výběry testů](results/gen2_c1_c2_windows_20270102.json)
neobsahují uživatelská data ani databáze. Pro každý pokus vznikla izolovaná
kariéra nebo soukromá kopie laboratorního zdroje. Společné vestavěné zdroje
FAX sloužily pouze pro čtení.

### Průběh opravy

| Změna od předaného CP-079 | Commit |
| --- | --- |
| Ověření vstupní revize Forku a kontrola `data_version` | [`6004c1ecc`](https://github.com/Jasmetk0/squash-tour-beta/commit/6004c1ecc13a1dd1f72b9442b7306fcd1a6ae0b4) |
| Uvolnění objektů po odmítnutém předání a po skončení Vieweru | [`9a69341a9`](https://github.com/Jasmetk0/squash-tour-beta/commit/9a69341a9473a7b34f810cbadb7a28564fda7754) |
| Nové ověření těla archivovaných řádků | [`4aa16aa88`](https://github.com/Jasmetk0/squash-tour-beta/commit/4aa16aa888185f573930fde88bb28f4718332481) |
| Dohledání zdroje, práce s Replay a přesná kontrola Restore | [`2d04fbbeb`](https://github.com/Jasmetk0/squash-tour-beta/commit/2d04fbbeb90aa300ec68a82c0df61d5cfab2e044) |
| Obě pořadí použití uložené projekce a detailu Admina | [`fdb1d8a20`](https://github.com/Jasmetk0/squash-tour-beta/commit/fdb1d8a209068b067c368d9ee146e45782e489b8) |

## Proč bylo nutné změnit předaný strom

- **Fork z aktuální revize.** Po smazání sdíleného těla `cp.events` přes
  druhé spojení SQLite vrátil i výchozí `buuk` HTTP 201 a vytvořil větev,
  kterou nešlo otevřít. Pro implicitní i explicitní cíl se nyní načte ověřená historie
  a před zveřejněním se stejně jako při Restore ověří obsah vybrané revize.
  Po `BEGIN IMMEDIATE` se znovu kontroluje HEAD, cizí Draft a `data_version`.
  Při střetu nevznikne revize ani větev. Po nové kontrole lze příkaz opakovat.
  Replay odmítne změnu před vytvořením dočasné čtečky.
- **Kdy se ověřuje revize.** V režimu `process` se po Save úplná kontrola aktuálního
  zdroje přesunula před vytvoření kopie. Na W62 byl proto původní test červený.
  Nyní počítá ověření při Forku, při prvním otevření sourozence i po restartu.
  V pořadí těchto tří kroků požaduje `1/0/1` v process, `0/0/0` ve stored
  a `1/1/1` v off a verify. Původní kontroly otevření po ztrátě důkazu zůstaly.
- **Chyby při předávání.** Na předaném C1/C2 selhalo pět ze šesti sond.
  Při odmítnutí dalšího otevření, selhání obnovy Draftu a ukončení samostatného
  Vieweru se nyní uvolní i opuštěné objekty zmrazené pro cyklický sběrač.
  Pokud je otevřený Admin, zahození kopie Vieweru zachová jeho stav.
  Při chybě prvního načtení Vieweru může sběrač začít dříve procházet
  i paměť aktivního Admina. Možný výkonový dopad nebyl měřen.
- **Historie.** Čtyři původní sondy chyby fyzického čtení při stejných
  počítadlech SQLite prošly na `buuk` a selhaly na CP-079. Další sonda odhalila
  vynechání kontroly detailu právě uzavřeného turnaje. Pro seznam přihlášek,
  použití detailu v uložených zápasech a přenesené uzavřené sezony nyní čtečka
  znovu ověří příslušná těla. Při shodě uložených bajtů může převzít výpočet,
  při změně kódování ověří i rozbalený obsah. Rychlý přehled dál převezme živou
  projekci. První detail turnaje nebo sezony musí projít archivem. Při sestavení
  důkazu musí jeho čtení proběhnout na sledovaném spojení. Pro detail se uchovává
  závislost pouze poslední jednotlivé projekce.

Testy chyb čtení simulují vadné tělo přes dočasný pohled SQLite na jedné
připojené kopii. Test ztracené události opravdu odstraní řádek druhým připojením
v oddělené testovací databázi. Zkoušky počtu dekódování používají skutečnou
implementaci s počítadlem volání. Měření HTTP a Replay používají skutečný
server a úložiště.

Další oponentura na `2d04fbbeb90aa300ec68a82c0df61d5cfab2e044` odhalila
chybu při opačném pořadí čtení. Pokud se nejdřív zobrazily uložené zápasy,
Admin mohl při prvním otevření detailu turnaje nebo celé sezony vynechat
kontrolu archivovaných řádků. Před nejbližším přehledem navíc mohla
stránku jednoho turnaje zastavit porucha jiného.
Všechny tři sondy prošly na parentu a selhaly na tomto mezikroku. Konečná
úprava odděluje seznam ověřených detailů Admina od poslední společné
projekce. Před převzetím výsledku opačnou cestou se ověří jeho vstupy.
Dokud přehled nezahrne nové záznamy, stránka uložených zápasů čte
pouze svůj turnaj.

Dvě pomocné funkce v předaných testech dostaly běžné definice a pomocník
pro obnovu přebírá čtečku parametrem. Tím zmizely dva nálezy Ruff E731
a jeden F821 bez odstranění kontrol.

## Výsledky cílených testů na Windows

Na `fdb1d8a20` prošlo 123 provedení testů z tohoto commitu a 9 dalších
kontrol z oddělených kopií. Počty zahrnují opakování pro různé profily.

Časy JUnit v sekundách. Na původním CP-079 se měřila jediná položka
včetně režie sady. Ve sloupcích obou oprav je doba samotného testu.
Některé funkční sady běžely souběžně. Tyto časy slouží pro dohledání
kontrol, výkonové porovnání je níže.

| Profil | CP-079 SQLite | První oprava SQLite | Druhá oprava SQLite | Celá sada 10 případů druhé opravy |
| --- | ---: | ---: | ---: | ---: |
| off | 117,014 | 53,902 | 48,945 | 84,576 |
| fast | 71,195 | 52,805 | 51,010 | 75,527 |
| fast-verify | 98,091 | 81,107 | 58,906 | 110,158 |
| fast bez modulu | 68,620 | 51,205 | 55,039 | 86,379 |

- **CP-079** prošel testem opravené kopie SQLite, 4/4 běhů.
- **První oprava** prošla ve čtyřech režimech vždy 11/11
  (SQLite, šest důkazů archivovaných řádků, tři zkoušky Forku a Restore a chyba při obnově).
  Dalších 34/34 ve fast zahrnuje všech 23 původních případů sdílení
  dekódovaných událostí s MSVC a nové případy uvolnění paměti. Dále 8/8
  kontrol výběru modulu a 82/82 kontrol pracovníků a integrity.
  Druhá oprava měnila jen čtení uzavřených turnajů a příslušné testy.
- **Druhá oprava** prošla ve čtyřech režimech vždy 10/10
  (SQLite a devět případů ověřování řádků). K tomu v off
  66/66 v šesti modulech historie
  včetně obou původních testů úplné historie a
  17/17 v pěti modulech vlastnictví větví,
  Forku, Restore a dříve ověřených revizí. V těchto výběrech nebylo
  žádné selhání, chyba ani přeskočený případ.

### Oddělené přenosy testů

- Dva původní testy srovnávající režim úplné a odložené historie
  mají ve fast známý konflikt nastavení [CP-068](https://github.com/Jasmetk0/squash-tour-beta/issues/2480#issuecomment-8296091050).
  Nejsou zde vykázány jako úspěch původních testů ve fast.
  V soukromé kopii souboru `tests/api/test_gen2_closed_seasons.py`
  z druhé opravy byl na tyto testy použit pouze rozdíl CP-076
  `18059f227caa99467b5bb76c3fd728f2d42ea30a..d292274979474a8139c8791b56a68da76034634e` pro tento soubor.
  Ve větvi testující úplnou historii se tak výslovně nastavilo
  `SQUASH_GEN2_HISTORY_ON_DEMAND=0`.
  Výsledný blob `d5cd146912b400872cccf33eb3a24faa6287f508`, oba testy prošly ve fast,
  fast-verify a fast bez modulu.
- Pro CP-083 byl do samostatné skupiny převzat přímo testovací soubor
  `tests/api/test_gen2_saved_seasons.py` z `a55592e22325bf1a5cf6d4fbf179fadac92e2e34`.
  Jen jeho tři nové případy po Execute nad stejným HEAD, z toho kontrola
  přechodu v archivu i aktivním okně. Na druhé opravě v off prošly 3/3.
- Tyto kopie nemění testy této větve. Testoval se vždy původní běhový
  kód druhé opravy. Celá historická sada 91 testů se neopakovala.

### Skutečná aplikace a Replay

Nezměněný scénář CP-072 v nové spravované aplikaci na `fdb1d8a209068b067c368d9ee146e45782e489b8`.
Přes lokální HTTP vznikly dva Runy. Hlavní referenční FAX došel po 72
potvrzených uložených krocích do S2/W2. Každý profil pokračoval z vlastní
kopie. Fork měl cíl čtyři revize zpět. Následovaly čtyři kroky na původní
větvi a čtyři na kopii, přechod do druhého Runu, Restore původní větve
a další čtyři kroky. Po tvrdém konci serveru se pro obě větve znovu porovnaly
nezkrácené otisky Tour a checkpointu i ID revize. Po žádném z osmi ukončení
ani po skončení přípravy nezůstal běžet žádný proces serveru.

| Profil | Otevření se stránkou (s) | Fork (s) | Otevřít Fork (s) | Zpět (s) | Restore (s) | Maximum MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| bez profilu | 3,99 | 4,30 | 2,05 | 2,59 | 5,56 | 410 |
| fast | 2,60 | 3,19 | 1,63 | 1,95 | 4,07 | 571 |
| fast-verify | 5,35 | 6,05 | 3,87 | 4,51 | 9,31 | 579 |
| fast bez modulu | 3,05 | 3,99 | 1,90 | 2,24 | 5,70 | 597 |

- Ve všech čtyřech režimech se shodovalo 23 pozic, otisk `4b0b90f854d26ad4`.
  Pro porovnání profily používají poslední ranking a vynechávají seznam
  potvrzení. Maska původního nástroje nahrazuje ID Saved a Restore
  a 64znakové hexadecimální otisky.
- Každá kopie hlavní kariéry měla 87 revizí, 1 279 ověřených těl a normalizovaný
  otisk `d352c1b3c2bf269c`. Oba otisky odpovídají dřívějšímu běhu ve Windows.
- Replay kariéry hrané ve fast běžel bez profilu od kořene obou větví.
  Původní větev 80 kroků za 108,6 s,
  Fork 72 kroků za 88,9 s.

### Přesný Restore

Při prvním společném Forku na W2 vzniklo ID uložené revize v aplikaci.
Každý režim potom dostal vlastní zálohu **téže databáze** a totéž pevné ID
pro Restore. Všechny čtyři výsledky se shodují v celém potvrzení, kořeni
nové HEAD, checkpointu i Tour. Na jiné čerstvé kariéře se ID přidělí znovu,
proto se mezi oddělenými přípravami nepožaduje stejný kořen.

| Režim | Dekódování sdílené události při Restore | Tentýž objekt jako před Restore |
| --- | ---: | --- |
| off | 2 | ne |
| fast s MSVC | 0 | ano |
| fast-verify s MSVC | 2 | ne |
| fast bez modulu | 1 | ne |

Všude se uvolnilo `decoded_before`. Výslovný fast-verify s chybějícím
zapisovačem je odmítnut. Kontrola je v
[`test_gen2_fork_source_integrity.py`](../../tests/api/test_gen2_fork_source_integrity.py).

### Po návratu do W4 bez maskování ID

Doplňková zkouška nad `fdb1d8a209068b067c368d9ee146e45782e489b8` využila skutečné HTTP,
`serve-managed`, `synthetic-w52-entry-portfolio-v1` a
[automatický postup](../../tests/api/test_gen2_managed_auto_runner.py)
s pevným seedem 231. Vytvořit dvě uložené pozice přes
`invoke(..., budget=40, target=ordinal, flags=("--execute-reviewed", "--confirm-results"))`
pro pořadová čísla 3 a 9. Ve W10 vytvořit Fork z aktuální revize, poté
původní větev vrátit na uloženou W4. Po tvrdém konci serveru z tohoto
jediného výchozího adresáře připravit nezávislou kopii pro každý profil.

Každý ze čtyř profilů poskytl **56 přesně shodných položek**. Porovnávaly
se celé JSON odpovědi včetně chybových hlášení a ID u 51 požadavků,
tři hodnoty (Tour, checkpoint, HEAD) při každém ze čtyř otevření větve
a jeden úplný detail uzavřeného turnaje. Stejný detail musel souhlasit
i po změně pořadí čtení. Žádné zkrácení ani nahrazování otisků.

1. Před otevřením Admina a znovu po otevření původní větve, Forku
   a původní větve načíst Viewer Entries dvakrát, tehdejší W4
   přes ID a aktuální ranking. Pro Entries, ranking i players vyžádání
   W10 z nahrazené historie a ze sourozence vždy vracelo 404.
2. Admin po Restore dvakrát správně odmítl zápasy `synthetic-portfolio-a`
   v aktuální W4 s 409. V historii W10 všech šest zápasů dohledal.
   Na Forku ve W10 se opakovaly obě přihláškové publikace a zápasy.
   Ověřit shodu u sdíleného předka i po návratu ve druhém pořadí
   Saved a Admin pomocí `played_evidence`.
3. Z 51 úplných odpovědí na profil bylo 25× 200, 24× 404 a 2× 409.
   Nad každou kopií prošla `PRAGMA integrity_check` a nad řádky
   `l5_meta`, `l5_blobs`, `l5_branches`, `l5_revisions` a `l5_drafts`
   před i po čteních vyšel stejný otisk. Zůstalo 252 těl, 2 větve,
   33 revizí a žádný Draft.

Otisk odpovědí je SHA-256 z UTF-8 kompaktního JSON se seřazenými klíči.
Otisk pěti tabulek zahrnuje pro každou v uvedeném pořadí jméno a seřazené
binární SHA-256 z UTF-8 `repr(row)` každého SQLite řádku. Nová příprava
vygeneruje vlastní ID, porovnávat vždy čtyři kopie téhož vstupu.

### Původ rozdílu normalizovaných uložených dat z CP-072

Samostatný kontrolovaný pokus nad `2d04fbbeb90aa300ec68a82c0df61d5cfab2e044` použil
v obou bězích Windows, CPython 3.12.10, stejný modul, `prepare(72)` a
`leg(..., "fast", ..., 4, ...)`. V každém testovacím serveru se pouze
v modulu `run_calendar_initial_pool_preview_service` přiřadilo
`preview.platform = SimpleNamespace(python_version=lambda: label)`.
Žádný soubor enginu ani uložený řádek se neupravoval. Jde o zkoušku vlivu
jednoho údaje o původu vstupu, provedenou odděleně od přejímky.

| Zadané pole python_runtime | Zobrazených pozic | Otisk zobrazení | Těl | Otisk uložených dat |
| --- | ---: | --- | ---: | --- |
| 3.12.10 | 23 | `4b0b90f854d26ad4` | 1 279 | `d352c1b3c2bf269c` |
| 3.12.3 | 23 | `4b0b90f854d26ad4` | 1 279 | `a369e8bc3f4aa17e` |

Porovnání podle obsahu po stejné normalizaci našlo všech 1 215 těl mimo
přehledy stejných. Lišilo se 64 těl přehledů. Jediná odlišná pole přes
87 referencí byla `cp_hash.state` (87) a `k27.health.state` (86).

Přesná verze je součástí [vstupu do otisku populace](../../src/beta_engine/application/run_calendar_initial_pool_preview_service.py).
Odtud se promítá do [počátečního světa](../../src/beta_engine/application/calendar_initial_world.py)
a [počátečního stavu soutěže](../../src/beta_engine/experiment_gen2/native_creation.py).
Porovnávací nástroj maskuje některá náhodná ID a 64znakové hexadecimální
otisky. Uložený průběžný stav v Base64 v přehledech revizí zůstává.
Samotná změna označení verze tedy stačí k reprodukci obou hodnot z CP-072.
Pokus nedokládá totožnost všech bajtů mezi různými operačními systémy
ani podporu libovolné změny Pythonu při Replay.

## Windows na větší kariéře FAX

### Historický Fork, přepínání a Restore

Měření proti první opravě `2d04fbbeb90aa300ec68a82c0df61d5cfab2e044`.
Profil `fast` s MSVC. S2/W30 po 357 potvrzených uložených krocích.
Původní `branch_switch.py` vybírá třetí předchozí revizi. V každém
běhu se střídají dvě větve čtyřikrát. Časy jsou v sekundách. Pořadí
sloupců odpovídá skutečnému pořadí měření. Každý sloupec znamená
nový proces a vlastní úplnou kopii přehrané kariéry.

| Operace | Oprava A | buuk A | buuk B | Oprava B |
| --- | ---: | ---: | ---: | ---: |
| První otevření | 19,24 | 19,04 | 23,93 | 22,77 |
| Vytvoření historického Forku | 7,20 | 17,29 | 23,49 | 10,62 |
| Otevřít Fork | 3,82 | 14,78 | 27,10 | 5,56 |
| Zpět k předchozí větvi | 5,38 | 16,48 | 20,47 | 8,31 |
| Opět Fork | 3,63 | 15,10 | 17,62 | 4,69 |
| Opět zpět | 5,30 | 17,82 | 29,31 | 8,89 |
| Restore | 10,16 | 27,87 | 28,54 | 11,73 |
| Špička pracovních sad všech procesů v MiB | 1 159 | 1 609 | 1 600 | 1 161 |
| Minimum volné paměti systému v MiB | 3 413 | 1 699 | 521 | 952 |

- Samotné přepnutí trvalo v průměru 5,70 s oproti 19,84 s. Včetně načtení
  následující stránky to bylo **6,92 s oproti 21,40 s**. V obou dvojicích
  samostatně klesl čas včetně stránky o 68,3 % a 67,3 %.
- Historický Fork v průměru 8,91 s oproti 20,39 s, Restore 10,95 s oproti
  28,21 s. Průměr špiček paměti klesl o 27,7 %. První otevření v jednom páru
  mírně zpomalilo, ve druhém mírně zrychlilo.
- Úplné otisky Tour na každé ze šesti odpovídajících stránek souhlasily.
  Po každém běhu prošel `PRAGMA integrity_check` a kontrola všech 2 935
  uložených těl. Počet revizí byl 360 a normalizovaný otisk dat
  `a77f1dff5208ec10`. Nezůstal žádný proces testovacího serveru.

**Samostatné ověření po druhé opravě** na `fdb1d8a209068b067c368d9ee146e45782e489b8`
na totožném vstupu dalo první otevření 19,91 s, vytvoření historického
Forku 7,51 s, přepnutí 3,70 / 5,33 / 3,61 / 5,55 s, včetně stránky průměrně
5,55 s a Restore 10,05 s. Špička 1 160 MiB. Souhlasilo všech šest otisků
Tour, počet revizí, kontrola integrity i otisk všech 2 935 těl. Tento
kontrolní běh se nezapočítává do párových průměrů.

Paměť měřil Windows ProcessTree od spuštění pod Job Objectem.
V době měřených volání neběžela jiná naše testovací sada. Zatížení notebooku
ostatními aplikacemi se měnilo, zejména ve druhé dvojici. Dvě dvojice na jednom
počítači dokládají směr změny na tomto vstupu. Výsledek nepředpovídá přesné
časy na jiném zařízení, po 25 sezonách ani na počítači s 8 GiB.

### Cena ověření Forku z aktuální revize

Samostatné měření na témže S2/W30, tentokrát `buuk` proti
`fdb1d8a209068b067c368d9ee146e45782e489b8`, v opačném pořadí než historická zkouška.
Každý průchod začal s novým procesem a kopií. Vytvořil větev na aktuální
revizi, otevřel ji a vrátil se na původní větev. Časy jsou v sekundách.

| Operace | buuk A | Oprava A | Oprava B | buuk B |
| --- | ---: | ---: | ---: | ---: |
| První otevření | 20,488 | 20,625 | 19,710 | 19,954 |
| Výchozí stránka | 0,970 | 0,937 | 0,939 | 0,971 |
| Preview | 0,053 | 0,049 | 0,059 | 0,051 |
| Potvrzení Forku | 0,067 | 6,709 | 6,660 | 0,067 |
| První otevření nové větve | 17,686 | 3,991 | 3,950 | 16,815 |
| Její stránka | 1,173 | 1,179 | 1,105 | 1,150 |
| Potvrzení až po novou stránku | 18,926 | 11,879 | 11,715 | 18,032 |
| Návrat se stránkou | 18,702 | 4,863 | 4,924 | 17,629 |

Potvrzení Forku trvalo v průměru 6,68 s oproti 0,067 s.
Pokud uživatel zůstane na původní větvi, je to skutečné zpomalení.
Při otevření nové větve spolu s její stránkou trvala celá posloupnost
od potvrzení 11,80 s oproti 18,48 s (o 36,2 % méně).
U všech čtyř databází souhlasily kontrola integrity, obě větve, 359 revizí
a plné otisky Tour i checkpointu u obou větví. Nová větev měla vlastní
ID revize, výchozí větev po návratu stejné ID jako před operací.

Samostatný diagnostický průchod měřil vstupy do skutečných metod pomocí
`time.perf_counter` v testovacím serveru. Z 6,626 s uvnitř `fork` připadlo
3,843 s na `_load_head` ověřovací čtečky a 2,724 s na `k27.audit_history`.
V první hodnotě je zahrnuto 0,109 s na `verified_heads.check`.
Přínos odložení kontroly poškozeného zdroje by byl vykoupen tím, že by
operace mohla oznámit úspěch a vytvořit nepoužitelnou větev. Ponechána je
úplná kontrola před zápisem.

### Delší přepínání při předávání paměti

Kopie běhu `rc2Head` obsahovala dvě větve na stejném obsahu.
Na původní větvi přibyl jeden skutečně potvrzený a uložený krok přes
`play(server, parent, 1, "cycle-", [])`. Pak se ve fast 66× vystřídaly
obě větve, počínaje Forkem, přes `/opening-status` a následnou stránku.
Každá větev musela při každé návštěvě vrátit své vlastní úplné ID revize,
Tour, checkpoint, týden a normalizovaný otisk stránky. Po tvrdém konci
serveru proběhlo stejné porovnání na novém procesu bez měřicích funkcí.

- Laboratorní obal původních `strict_events.handed_over` a
  `runtime_l2._unfreeze_heap` pozoroval čítače a slabé odkazy.
  Nevyvolával sběr paměti. Při každém přepnutí se nabídlo
  21 událostí.
  Vrácení objektů sběrači proběhlo při 32. a 64. přepnutí. Pokaždé
  `gc.get_freeze_count()` bezprostředně po uvolnění kleslo na nulu.
  Slabé odkazy ukázaly nejvýše dvě živé instance enginu v okamžiku
  předání, včetně právě předávané instance.
- Pracovní sada procesu serveru po zobrazení stránky v MiB (zaokrouhleno).
  Jde o sledování životnosti, část běhu se překrývala s funkčními testy.
  Vývoj pracovní sady závisí i na systémovém správci paměti.

| Číslo přepnutí | 1 | 16 | 31 | 32 | 33 | 48 | 63 | 64 | 65 | 66 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MiB | 1258 | 1344 | 1369 | 1183 | 1184 | 1179 | 1184 | 1183 | 1182 | 1181 |

Kontrola integrity prošla. V databázi zůstalo 360 revizí a žádný Draft.
První pokus této samostatné sondy skončil před přepínáním chybným
předpokladem nulové verze Draftu hned po Save. Po jednom Execute
ponechá Save verzi 1 a čistý stav. Nově otevřený runtime začíná na 0.
Sonda potom výslovně kontrolovala obě hodnoty, stav uložení a prázdnou
tabulku Draftů. Kód aplikace se kvůli sondě neměnil.

## Předání do centrální sestavy

Použít celý rozdíl **od CP-079 po fdb1d8a20**. Obsahuje i dřívější opravy.
Poslední commit samotný neobsahuje ověření dříve přečtených přechodů
v `_closed_indices`. Do již existující sestavy nevkládat znovu původní krok 1.
V ověřování se neměnila žádná větev koordinátora.

| Připravený základ | Commit | Výsledek `git apply --cached --check` |
| --- | --- | --- |
| [CP-081 · kroky 1–11](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8307847960) | `18de24c2ba111a9a5024edf5718417592abf6b9a` | Projde včetně výchozího kontextu. Vyžaduje též opravu po Execute z CP-083. |
| [CP-083 · po Execute](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8308949989) | `a55592e22325bf1a5cf6d4fbf179fadac92e2e34` | Projde včetně výchozího kontextu. Toto je doporučený základ pro kontrolu přírůstku. |
| [CP-082 · samostatný Viewer](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8308642771) | `62561f9e9187c83455df83ac9a932f897c7d8a5f` | První blok `closed_seasons.py` má navíc import `ContextVar`. Po doplnění tohoto řádku kontextu projde. |

Statická kontrola v PowerShellu v samostatném pracovním adresáři s dostupnými objekty Git
používá nový dočasný index. Nemění pracovní soubory ani normální index.

```powershell
$from = "4b05cb3725af662b9fc1dec57f4936d1adf1d7d3"
$to = "fdb1d8a209068b067c368d9ee146e45782e489b8"
$target = "a55592e22325bf1a5cf6d4fbf179fadac92e2e34"
$check = New-Item -ItemType Directory -Path "work/c1-compat" -ErrorAction Stop
$patch = Join-Path $check.FullName 'c1.patch'
git diff --binary --abbrev=9 --output=$patch $from $to -- src tests
$priorIndex = $env:GIT_INDEX_FILE
try {
    $env:GIT_INDEX_FILE = Join-Path $check.FullName 'index'
    git read-tree $target
    if ($LASTEXITCODE) { throw "read-tree failed" }
    git apply --cached --check $patch
    if ($LASTEXITCODE) { throw "patch check failed" }
} finally {
    $env:GIT_INDEX_FILE = $priorIndex
}
```

U samostatného CP-082 pouze pro první blok souboru `closed_seasons.py`
přidat za řádek s importem z `contextlib` kontextový řádek
` from contextvars import ContextVar` včetně úvodní mezery a změnit
`@@ -13,6 +13,7 @@` na `@@ -13,7 +13,8 @@`. Veškeré přidané i odebrané řádky
zůstaly při kontrole přesně stejné. Oba otisky patche jsou v JSON.
Výsledná sestava potřebuje vlastní běhové ověření včetně přechodů po Execute
a zobrazení skóre, pokud se přidá i Viewer.

### Hranice rozhodnutí

- Změny zachovávají existující schéma, historické výpočty, semena, oprávnění,
  přepínače, původní časové limity i platné brány. Zkoušky nepřidávají nová
  sportovní pravidla, externí data, distribuované knihovny nebo značky.
- Použití pouze interní. Jde o předání pro integrátora. O vlastní sestavě,
  případném PR, finálních kontrolách a sloučení rozhoduje Radim.
  Původní neúspěšný vzdálený běh, chybějící místní sestavení a otevřené
  kontroly na finálním integrovaném SHA včetně CodeScene a SonarCloud
  zůstávají samostatnými položkami.
- Při zjištěné regresi pozastavit začlenění a zopakovat ji na nové kopii
  proti stejnému parentu. Rozsah neobsahuje migraci kariér. [Pravidla
  testování](../PRE_ALPHA_TEST_POLICY.md), [kvality](../ENGINEERING_QUALITY_POLICY.md)
  a [vydání](../PRODUCT_RELEASE_COMPLIANCE_GATE.md) platí dál.

### Pracovní prostředí a kontrola změn

Na opraveném stromu prošly `git diff --check`, `pip check`,
`tools.desktop.check_build_dependencies`, `build_gen2_canonical.py --check`
a načtení nativního modulu. Ruff 0.12.10 prošel pro všech 31 souborů
Pythonu změněných proti `buuk`. Dřívější neomezené spuštění po chybě
výpisu cest nahlásilo 1 241 nálezů v pracovním prostoru. Kontrola změněných
souborů tedy nedokládá čistý stav celého repozitáře. Pytest dále hlásí upozornění
SQLAlchemy k podpisu posluchače `PoolEvents.reset`. Testy proběhly před
následným dokumentačním commitem.

## Prostředí a zopakování

Windows 10 x64 build 19045, Core i7-9750H, 6 jader / 12 logických CPU,
16 GiB RAM. CPython 3.12.10, SQLite 3.49.1, Pydantic 2.14.2, FastAPI
0.162.0, SQLAlchemy 2.1.6, pytest 9.2.0. Nový worktree, místní
`.venv` a zamčené Windows balíky s ověřením hashů podle [Windows locku](../../.github/requirements/windows-preview-win-amd64.lock.txt). V každém profilu
začít s čistým prostředím bez zděděných voleb Gen II.

```powershell
$env:PYTHONPATH = "src;."
$env:PYTHONUTF8 = "1"
$env:Path = (Resolve-Path .venv/Scripts).Path + ";" + $env:Path
python -m pip check
python -m tools.desktop.check_build_dependencies
python -I tools/build_gen2_canonical.py --check
python -c "from beta_engine.experiment_gen2.native_module import native_module; print(native_module().__file__)"
```

**Místní kompilace byla nedostupná.** `python -I tools/build_gen2_canonical.py --replace`
selhalo s WinError 2, chybí `vswhere.exe` i `cl.exe`. Na tomto počítači
se použily pouze dvě položky z již existujícího
[Windows preview na stejném parentu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/53196098125),
artefakt `18423044666`. Bez úprav se přenesly
`_g2_canonical.cp312-win_amd64.pyd` a `_g2_canonical.build.json` z
`_internal/beta_engine/experiment_gen2` do odpovídajícího adresáře v `src`.
Před rozbalením se porovnal SHA-256 ZIP s hodnotou u GitHubu, poté modul,
záznam sestavení a 12 lokálních zdrojů. Kontrola sestavení i skutečný import
prošly. Na počítači s MSVC lze sestavit vlastní modul příkazem výše před
`--check`. Kód C++ ani způsob sestavení se vůči parentu nezměnily.

| Co bylo ověřeno | SHA-256 |
| --- | --- |
| ZIP | `cc1d3a63f568d16ff387c63a07827f6fb017eed029010f188bda13ee9177bd23` |
| MSVC modul | `2c03cd74fdd0e5158df2cfd7a860fa9ed8d9a6d2f41f3591ca955b0b2df393f4` |
| `source_digest` sestavení a místních souborů | `667650b784118567fef4710c2cc56ef172214c2821bed720a69e2e94fa09bbe6` |

### Windows a SQLite

[CP-072](https://github.com/Jasmetk0/squash-tour-beta/issues/2480#issuecomment-8296561574)
na dřívějším stromu `b389ed1854e3e1b677bafef06280c549d6a14667` zůstává
[FAIL](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/53231554775). Po tvrdém konci serveru mohl být poslední
Save jen ve WAL. CP-079 kopíruje databázi přes `sqlite3.Connection.backup`.
Před změnami v této větvi prošel přesně označený test na CP-079 ve všech
čtyřech režimech. Původní pokus v sandboxu skončil WinError 5 při vytváření
složky pytest. Úspěšné běhy dostaly oddělené pracovní adresáře s přístupem
pro lokální proces.

```powershell
python -m pytest -q -o addopts= tests/api/test_gen2_page_read_scope.py::test_a_page_builds_each_open_draw_once_and_stays_equal
```

`SQUASH_GEN2_PROFILE` má postupně hodnotu `off`, `fast`, `fast-verify`,
`fast`. Jen při posledním běhu nastavujeme také `SQUASH_GEN2_NATIVE=0`.
Každý běh má vlastní proces, databázi, kontrolu profilu a dostupnosti modulu.
Vnitřní `_read` záměrně čistí přepínače a volí vlastní varianty. Proto další
kontrola předala čtyři kombinace přímo do `_read` na samostatných zálohách
téhož dokončeného `campaign.sqlite` z původního běhu off. Pro
`confirmed=GROUPS[0][0]` se každý výsledek `["command"]` přesně shodoval
s variantou `reads="none"` v off, včetně Preview, Execute a obou otisků.
Stejnou zprávu s příštím příkazem vrátily obě opravy. SHA-256 z kompaktního
JSON se seřazenými klíči v UTF-8 byl
`c30ec7a9f06f56f06a4fdd77b36da9ff40e09c6eb7a38ead169c60d60e913a7c`.

### Stejné cílené výběry

V [JSON](results/gen2_c1_c2_windows_20270102.json) má každý výběr testů
vlastní commit, strom, seznam modulů nebo jednotlivých testů, počet kontrol,
počty selhání, chyb i vynechání a čas z JUnit. Výběry se překrývají.
Pro porovnání původního a opraveného běhu je třeba použít přesný uvedený
kód. Parametr `python` v názvu skupiny označuje fast při
`SQUASH_GEN2_NATIVE=0`. Kompatibilitní kopie jsou oddělené.

Příklad samostatného opakování závěrečné matice v čerstvém prostředí
z kořenového adresáře projektu. Skript ponechá nastavení každého profilu
jen jeho vlastnímu procesu.

```python
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

proof = json.loads(Path("docs/testing/results/gen2_c1_c2_windows_20270102.json").read_text(encoding="utf-8"))
Path("work").mkdir(exist_ok=True)
selected = [row for row in proof["suites"] if row["group"].startswith("rc2-matrix-")]
assert len(selected) == 4
for row in selected:
    profile = row["group"].removeprefix("rc2-matrix-")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SQUASH_GEN", "G2_"))}
    env["SQUASH_GEN2_PROFILE"] = "fast" if profile == "python" else profile
    if profile == "python":
        env["SQUASH_GEN2_NATIVE"] = "0"
    tmp = Path(tempfile.mkdtemp(prefix="c1-", dir=Path("work")))
    xml = tmp / "junit.xml"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-rA", "--tb=short",
                    "--basetemp", str(tmp / "data"), "--junitxml", str(xml), *row["nodes"]],
                   env=env, check=True)
    suite = ET.parse(xml).find(".//testsuite")
    assert int(suite.get("tests")) == row["tests"] and int(suite.get("skipped")) == 0
```

### Původní nástroje a měření na stejném vstupu

Oba měřicí skripty jsou z předání [CP-078](https://github.com/Jasmetk0/squash-tour-beta/issues/2480#issuecomment-8305379427),
commit `f7f6ee6d4f34c11b41de5a5174381a715312ddaf`. V novém izolovaném
checkoutu s dostupným objektem lze skripty uložit do ignorovaného pracovního
adresáře a ověřit jejich Git otisky. Následující příklad používá PowerShell 7
a proměnné prostředí z předchozího oddílu.

```powershell
$lab = "work/acceptance"
New-Item -ItemType Directory -Path $lab -ErrorAction Stop
$source = "f7f6ee6d4f34c11b41de5a5174381a715312ddaf"
git archive --format=zip --output="$lab/tools.zip" $source tools/gen2_phase2/switch_acceptance.py tools/gen2_phase2/branch_switch.py
Expand-Archive "$lab/tools.zip" -DestinationPath "$lab/scripts"
$dir = "$lab/scripts/tools/gen2_phase2"
git hash-object "$dir/switch_acceptance.py" "$dir/branch_switch.py"
python "$dir/switch_acceptance.py" . "$lab/app" --steps 72 --more 4 --port 8140
```

Očekávané bloby jsou `c4d6a5c0d5c9f64cf11a86ae2ba8cba40462ed9d` a
`b9fae904c94d53766e4ce2eaef3893367ab5b2d9`. Port musí být volný. Pro
párové měření stačí na `PYTHONPATH` přidat adresář obou skriptů a pro
`base` rozbalit `src` a `config` z přesného parentu. Použít stejný
ověřený modul a záznam sestavení v obou kopiích. Spouštět pouze nad novými
daty pod `work/acceptance`.

Pro spuštění ukázky níže připravit ještě stejnou složku parentu. Nová složka
`trial` nesmí existovat. Ukázka používá právě otevřený strom jako opravenou
variantu. Pro původní ABBA byl tímto stromem první opravný commit.

```powershell
$env:PYTHONPATH = "$dir;src;."
git archive --format=zip --output="$lab/base.zip" 18059f227caa99467b5bb76c3fd728f2d42ea30a src config
Expand-Archive "$lab/base.zip" -DestinationPath "$lab/base"
$pkg = "src/beta_engine/experiment_gen2"
Copy-Item "$pkg/_g2_canonical.cp312-win_amd64.pyd", "$pkg/_g2_canonical.build.json" "$lab/base/$pkg"
```

```python
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import switch_acceptance as sa
from tests.support.ports import free_port

lab = Path("work/acceptance").resolve()
base, candidate = lab / "base", Path.cwd()
trial = lab / "trial"
trial.mkdir()


@contextmanager
def serve(tree, label, source=None):
    dst = trial / label
    dst.mkdir()
    root = dst / "career"
    if source is not None:
        shutil.copytree(source, root)
    port = free_port()
    server = sa.Server(tree, root, port, sa.LEGS["fast"], dst / "server.log")
    try:
        yield server, root, port
    finally:
        memory = server.kill()
        assert memory["processes_active"] == 0
        print(label, memory)


seen = []
with serve(base, "start") as (server, source, _):
    run = server.create("Referenční kariéra", "acceptance-main")
    server.create(sa.OTHER, "acceptance-other")
    place = run["run_id"], run["branch_id"]
    for i in range(160):
        sa.play(server, place, 1, f"pair-{i}-", seen)
with serve(base, "mid", source) as (server, mid, _):
    for i in range(160, 357):
        view = sa.play(server, place, 1, f"pair-{i}-", seen)
    assert sa._week(view) == [1, 30]

for label, tree in (("fixA", candidate), ("baseA", base), ("baseB", base), ("fixB", candidate)):
    with serve(tree, label, mid) as (_, copy, port):
        command = sa.HERE / "branch_switch.py"
        subprocess.run([sys.executable, str(command), str(port), *place], check=True)
    print(label, sa._stored(copy, place[0]))
```

Pro zkoušku z aktuálního HEAD se na další samostatné kopii ve stejném
`serve` po otevření zvolí `view["saved_head_revision_id"]`. Zadá se
`command_id="head-check"`, `display_name="Sibling"`, stejný postup Preview
a potvrzení jako v `branch_switch.py`. Pak následuje první stránka nové větve
a návrat k výchozí. Měřit každý požadavek odděleně přes `time.perf_counter`.
Znovu připravená kariéra dostane vlastní ID revizí. Porovnávat otisky v rámci
téže sady kopií.
