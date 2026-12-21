# Generation II na Windows · #2352 · Draft / HOLD

U FAX s 1 040 hráči na W08 klesl čas otevření včetně první odpovědi
Adminu z 69,39 na 38,72 s. Dva čtenáři při výchozím nastavení zvýšili
špičku z 2 232 na 3 204 MiB. Při přímé obnově do rozpracované W07
s jediným čtenářem se zkrátilo potvrzení z 87,43 na 61,50 s a špička
klesla ze 4 229 na 2 651 MiB. Při omezení na jeden
proces zůstává nejsilnější brzdou validace událostí. V uživatelském
testu menší kariéry se doba k aktivnímu ovládání prakticky nezměnila.

Windows 10 Home 10.0.19045 x64, Core i7-9750H (6 jader, 12 vláken),
16 616 052 KiB fyzické paměti, na začátku 244,66 GiB volného disku.
Notebook na síti, baterie 100 %, profil vysokého výkonu. Bez změny
napájení, systémových limitů nebo ochrany. Volná RAM se v průběhu práce měnila.
Současně na tomto stroji běžely i jiné aplikace.

[Sanitizované běhy a otisky](results/gen2_windows_2352.json) obsahují
jednotlivá měření. Časy jsou v sekundách, paměť v KiB, velikosti dat
v bajtech. Tabulky uvádějí aritmetické průměry, u dvojice jsou shodné
s mediánem. Dvě opakování jsou kontrola rozptylu, neposkytují spolehlivý
odhad vysokých percentilů. Časy různých počítačů se zde nesčítají.

## Zdroje

| Značka | Commit | Strom src |
|---|---|---|
| P · #2342 | `e72b5657ddf4b031ec279d2d1cba632cf2a3e71e` | `160274813661f57ad576f7865606ab7385e3ca21` |
| A · #2349 | `af4f8155e151addfbcf3b1d55bd1be19bd96e93e` | `6a5d524f619b4ea2c9413f8e7602533b33445aeb` |
| B · #2351 | `e61aa93f8df260aba5d0f2dd85dcd95b800dbddb` | `fb6f83d5ea92a608ae83ac9d04c95f33f285c236` |
| D · meziverze | `60512586af35783e5b371848147cefd0229b7801` | `93636e4fa021892ad3896054bb5a407e58ebb3eb` |
| C · rychlejší kontrola obsahu | `76ad5b9cc7a3fe1954f44ffdecdec293e51d3f1c` | `057a6efe13018bac5e629cca86e1c4aaac9cfae0` |
| F · sdílený postup uvolnění | `f9a2f9bb6c5319abc1a21a964f090423d837521c` | `26286f88fdb2cc801a926846d5e6bb4937edc01b` |

Strom `tools` ve F je `f0a0f1174c156a70b7ec0284923b9d95d2807222`,
`web` je `a7eab34706422754427624e4e3bd895170f42590`. V datech znamená
`s` dílčí pokus s rozpisem a `r` dílčí pokus se soupiskou před D.
Jde o pracovní mezikroky bez samostatného commitu. Běhy D v prohlížeči
a na W05 měřily implementaci ještě před uložením commitu D.
Nástroj pro samostatné měření Restore přibyl až v
`b31ac374201e920650d08db9582c8b2dc7b8b1d2`, strom `tools`
`2232368c6ecba68465cd4f3aff3f196e57365100`. Strom enginu se neměnil.
Změna C → F rozšířila uvolnění předka i na Managed historii.
Pro úplnou řadu s výchozím počtem čtenářů na W08 měly
první dvě měření původní porovnávací nástroj F a druhá dvě jeho další
verzi s odděleným režimem Restore. Rozdělení je symetrické mezi B a F.
Při běžném sledu operací se měří shodné fáze i odpovědi.

Při převzetí byl `buuk` na `fa4cd02dc5227768f75b3d12d3501a40ded30a68`.
Základem je B včetně jeho předků. Samostatné worktrees, vlastní venv,
žádná instalace do uživatelského projektu. CPython 3.12.10 MSC 1943 AMD64,
FastAPI 0.135.3, Pydantic 2.12.5 / Core 2.41.5, SQLAlchemy 2.0.48,
Uvicorn 0.58.0, psutil 7.2.2 pouze pro externí měření. Node 24.16,
Chrome 158.0.8127.108. Stejná produkční webová sestava v B a kandidátovi.

Nativní zdroj byl shodný. Lokální sestavení přes Zig 0.14.1 (chyběly
nástroje Visual Studia), C++17, `-O2`, systémové hlavičky CPython a
python312.lib, stejné rozšíření API 1 u všech variant.
SHA-256 souboru pyd je
`0fc51d6466a85c2bdb66631e9e50bad7587bd0ae94d42858762b8fd15b26dd9e`.
Samostatná kontrola načtení přes `tools/build_gen2_canonical.py --check`.
Binární soubor zůstává lokální. Tento build nenahrazuje podporovanou matici CI.

## Izolace a rozsah dat

* Dostupná soukromá záloha W07 má 1 000 hráčů, 344 zápasů, 8 edic,
  22 revizí, W61/37, rok 2000, horizont 50 sezon, ordinal 6.
  Archiv SHA-256 `1e1dae1093e7144c783e9911235788f649777352621259738b264f96fb2c234d`,
  jediná databáze 58 114 048 B, otisk a identita viz `reference`.
  Hlavička `g2.l5.header.v1`, payload `run_saved_revision_v1`.
  Zdrojový commit v archivu chybí. Samostatná starší diagnostika se
  soubory WAL a SHM nebyla použita. Cesta z #2344 na tomto počítači nebyla
  dostupná a WSL nemá nainstalovanou distribuci.
* Nový FAX vznikl jednou na B. 1 040 hráčů, seed 2030001, W61/37,
  rok 2030, přípravná S0 a čtyři plánované sezony, 304 edic.
  W05 v revizi 104 (sequence 105) má 276 zápasů a 6 potvrzených edic.
  Vytvoření včetně přechodů do W05 zabralo 284,856 s, celý proces 288,400 s.
  Následovalo pokračování ze stejného checkpointu do W07 a dále.
  Ve W10 souběžná příprava Chromu snížila volnou paměť pod bezpečnostní
  hranici 900 MiB. Dohled ukončil laboratorní běh. Z oddělené kopie DB
  a WAL se po kontrole SQLite obnovila revize 170 bez draftu. Pokračování
  vytvořilo ověřený snímek W11. Na začátku W12 se generátor řádně zastavil
  s 1 272 MiB volné RAM při limitu 1 680 MiB. W12 v revizi 184 má 1 222
  zápasů, 18 potvrzených edic a 33 aktivních událostí. Špička samotného
  procesu byla 3 529 MiB. Po uvolnění RAM na nové kopii
  ve F trvalo otevření 57,404 s a pokračování za celé W12 a W13 dalších
  126,23 s. Přibylo 197 zápasů a 10 609 výměn. Procesní špička 4 523 MiB.
  Před W14 bylo volných 1 361,7 MiB a generátor se řádně zastavil.
  Ověřená W14 má revizi 209, 1 419 zápasů, 21 potvrzených edic,
  49 aktivních událostí a nulový draft. Samostatná databáze po uzavření
  WAL má 276 430 848 B a prošla kontrolou integrity SQLite. Při této
  rezervě na ní nebyl zkoušen souběh ani dvojí načtení náročného cíle.
  Konec S1 ani S2 nebyly změřeny.
* Pro porovnání dvou oddělitelných úseků byl zopakován jen postup W07 → W08
  na D. Výsledných 15 zápasů a 842 výměn vedlo na stejnou revizi 130
  se stejným kořenem jako u nepřerušeného B. Ve W08 je 585 zápasů, 9 edic
  a 95 uzavřených událostí. Tento kontrolní bod umožňuje měřit přes HTTP
  bez přepisování ukazatele na předka.
* Kontrolní W52 s 72 hráči, seed 802, rok 2030, offset 1 a čtyřmi Finals
  vznikla jedním průchodem za 74,44 s včetně procesu. Další kontroly
  používají její existující kopie. Nejde o historická ATP data.

Práce probíhala jen nad ověřenými kopiemi. U samostatných vstupů se kontrolují
vedlejší soubory a SHA-256 před a po běhu. U přerušeného běhu se kopírovala
i žurnálová data. Identifikátory Runu, větve a revizí jsou ve zveřejněných
datech nahrazeny SHA-256, původní kořeny zůstávají. Žádné databáze, archivy,
jména hráčů, úplné odpovědi, lokální cesty ani snímky obsahu se nepublikují.

## Výsledky

### W08, 1 040 hráčů, 585 zápasů

Toto je největší kompletní shodná série přes HTTP. S jedním čtenářem
se při stejném cíli ve W04 zkrátilo potvrzení Restore o **41,0 %**.
Čekání od otevření aplikace do konce prvního GET kleslo o **15,1 %**.
Nejrychlejší otevření přinesly dva čtenářské procesy za cenu vyšší
špičky a větší celkové spotřeby CPU. Všechny následující průměry
vycházejí ze dvou dokončených běhů na rameno, není-li uvedeno jinak.

#### Samostatné čtení

| Verze | Start | První GET | Start + GET | Další GET | Špička stromu MiB |
|---|---:|---:|---:|---:|---:|
| P | 11,55 | 76,94 | 88,49 | 2,44 | 2 107 |
| A | 10,93 | 75,36 | 86,28 | 2,53 | 2 101 |
| B | 10,87 | 59,85 | 70,71 | 2,13 | 2 108 |
| D | 4,36 | 62,63 | 66,99 | 2,02 | 1 885 |
| C, 1 čtenář | 4,15 | 57,36 | 61,51 | 2,16 | 1 883 |
| C, automaticky 2 | 4,62 | 36,31 | 40,93 | 2,12 | 3 076 |

Řady P A B B A P (`hp1 ha1 hb3 hb2 ha2 hp2`), D C C D
(`qd1 qc1 qc2 qd2`) a automatické C (`zc1 zc2`).
Jednotlivé časy prvního GET jsou 78,09 / 75,78 na P, 78,23 / 72,48
na A, 60,21 / 59,49 na B, 64,59 / 60,67 na D a 59,91 / 54,81 na C.
U B oproti P jde o 22,2 % na prvním GET. U C s jedním čtenářem je proti B
rozdíl pouze 4,2 %. Při použití dvou procesů klesl proti B čas prvního GET
o 39,3 %, ovšem špička vzrostla o 45,9 %. Celý proces C s výchozím počtem
čtenářů trval 48,63 / 47,68 s. První GET 37,00 / 35,63 s. CPU rodiče
při GET 2,51 s, CPU potomků za celý běh přibližně 63 s. Minimální dostupná
RAM 1 487 / 1 378 MiB. Samostatný běh s explicitním limitem 2 a diagnostikou
(`par2`) potvrdil oba PID, dva úseky a úplný výsledek za 36,26 s na GET.
V prvním prototypu D při rezervě 1 024 MiB se v `ec2` druhý proces
nespustil (56,59 s proti 56,87 s v `ec1`). Tyto pokusy nejsou započtené
do hlavních průměrů. Režimy se nemíchají do společného skóre.

#### Úplný sled příkazů

Jeden čtenář, pořadí B C C B (`xb1 xc1 xc2 xb2`), přesně stejná
revize 130, stejný příkaz Entry, Save a Restore do revize 89. V tabulce
je čas na hodinách a CPU rodiče. V této řadě neběželi potomci enginu.

| Operace | B čas | C čas | B CPU | C CPU |
|---|---:|---:|---:|---:|
| Otevření | 10,511 | 4,206 | 10,461 | 4,156 |
| První GET včetně 5 575 572 B | 60,079 | 55,699 | 59,891 | 55,633 |
| Opakovaný GET | 2,151 | 2,239 | 2,133 | 2,242 |
| Preview | 2,717 | 2,817 | 2,680 | 2,789 |
| Execute | 6,093 | 6,078 | 6,055 | 6,062 |
| Save | 0,203 | 0,209 | 0,180 | 0,188 |
| Historie | 0,022 | 0,023 | 0,016 | 0,016 |
| Restart serveru | 10,362 | 3,539 | 10,359 | 3,539 |
| První GET po Save a restartu | 61,110 | 52,321 | 61,016 | 52,297 |
| Kontrola Restore | 0,025 | 0,021 | 0,016 | 0,016 |
| Potvrzení Restore | 56,856 | 33,530 | 56,812 | 33,508 |
| První GET po Restore | 15,281 | 14,262 | 15,242 | 14,227 |

Samotný POST Restore trval 60,41 / 53,30 s na B a 33,27 / 33,79 s na C.
Špička 2 239 → 2 010 MiB (−10,2 %). Ani jeden časový limit v této
řadě nevypršel. První úplná odpověď se sériovým čtením nepřinesla
cílových 25–40 % a stejný závěr platí pro špičku v této řadě.
Změny časů Preview, opakovaného GET a Save nejsou důkazem zrychlení.
Obě varianty při Restore načetly 534 hlaviček.

Na C1 vznikla po měření konzistentní SQLite záloha obnoveného stavu.
Původní proces provedl další Entry decide s Preview, Execute a Save.
Nový fyzický proces otevřel kopii této zálohy za 15,90 s a přečetl
stejnou odpověď za 15,04 s. Poté zopakoval tentýž příkaz za 3,82 s.
Shodují se oba stavy před i po pokračování včetně všech komponent,
pořadí historie, žebříčku a výsledného kořene. V `xc1` proto
celkový čas procesu obsahuje navíc zálohu, kontrolu a pokračování.
Do tabulky operací se tato režie nezapočítává.

### Další kontrolní vstupy

* **Soukromá W07, 1 000 hráčů.** ABBA. Čas prvního GET
  41,21 → 32,79 s, včetně otevření 46,75 → 38,37 s, opakování
  0,40 → 0,38 s, špička 975 → 977 MiB. Žádné příkazy nad referencí.
* **Nová W07, 1 040 hráčů.** V databázi je 570 odehraných zápasů,
  z nichž 346 je v přehledu osmi již potvrzených edic. D otevřelo
  aktivní okno s 13 událostmi za
  29,25 / 30,05 s, první GET 33,97 / 33,61 s, špička 2 641 MiB.
  Limit 2 a limit 1 vedly shodně k sériovému čtení. Uzavřená část měla
  jen jeden významný úsek. I při menším počtu zápasů než ve W08
  vyžadovala tato revize více paměti. Záleží na aktivních řetězcích,
  které se ještě nemohou uzavřít.
* **Nová W05, 1 040 hráčů.** A B B A, poté dvě D a dvě F. Všech osm běhů
  provedlo stejný sled příkazů včetně Restore na shodný cíl s W08.
  HTTP odpovědi a otisky se shodují v rámci tohoto vstupu. Starší
  timeout z jiného počítače se na tomto Windows v sérii neopakoval.

| W05 | Otevření | První GET | Celkem | Opakování | Preview | Execute | Save | POST Restore | GET po Restore | MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 10,68 | 39,88 | 50,56 | 1,76 | 2,40 | 5,08 | 0,166 | 57,12 | 16,04 | 2 185 |
| B | 11,47 | 34,21 | 45,67 | 1,86 | 2,57 | 5,51 | 0,170 | 56,15 | 14,87 | 2 172 |
| D | 3,89 | 30,93 | 34,82 | 1,64 | 2,44 | 5,45 | 0,164 | 33,09 | 14,08 | 1 445 |
| F | 3,79 | 30,54 | 34,33 | 1,72 | 2,26 | 5,09 | 0,174 | 34,34 | 14,68 | 1 441 |

Na W05 vůči B klesl samotný první GET o 10,7 %, otevření včetně GET
o 24,8 %, potvrzení Restore o 38,8 % a špička o 33,6 %. POST Restore
trval ve F 32,88 a 35,80 s. Restart po Save 3,27 a 3,39 s,
následující GET 29,60 a 30,20 s. Různé aktivní části historie vysvětlují,
proč W05 a W08 nemají stejnou úsporu paměti.

### W08, celý průchod při výchozím nastavení

Na stejné kopii bylo zvlášť změřeno skutečné výchozí chování B a F
s odstraněnou proměnnou `SQUASH_GEN2_MAX_READERS`. Pořadí B F F B
(`auto8v0–3`). Žádná úprava limitu HTTP. Ověřené identity včetně
všech HTTP odpovědí jsou shodné i se sériovou řadou nad revizí 130.
Varianta B pro portfolio přes hranici týdne nepouštěla další proces,
F v obou případech využilo dva čtenáře. V průběhu jednoho běhu F
krátce probíhaly také lokální unit testy nástroje.

| Průměry v sekundách | B | F |
|---|---:|---:|
| Otevření | 10,728 | 4,175 |
| První GET | 58,662 | 34,547 |
| Otevření a první GET | 69,390 | 38,722 |
| Další GET | 2,022 | 2,099 |
| Preview | 2,562 | 2,528 |
| Execute s inspekcí | 5,549 | 5,853 |
| Save | 0,189 | 0,193 |
| Preview až Saved GET včetně draftu, bez 409 | 12,595 | 13,070 |
| Restart serveru | 9,586 | 3,615 |
| GET po restartu | 54,968 | 34,386 |
| Kontrola Restore | 0,032 | 0,022 |
| Potvrzení Restore | 52,427 | 33,174 |
| První GET po Restore | 14,300 | 14,469 |
| Kontrola, Restore i GET | 66,760 | 47,665 |
| Celý proces od spuštění po ukončení | 227,524 | 149,960 |

První odpověď 59,74 / 57,58 → 34,56 / 34,54 s (−41,1 %).
Otevření včetně odpovědi −44,2 %. Potvrzení 52,96 / 51,89 →
33,12 / 33,23 s (−36,7 %). Celý proces −34,1 %. Sled příkazů
včetně inspekcí mezi Preview a Saved GET +3,8 %. Tato čísla nelze
použít pro instalaci s vynuceným jedním čtenářem.

Špička stromu stoupla z **2 232 na 3 204 MiB** (+43,6 %).
Samotné maximum rodiče kleslo z 2 227 na 1 392 MiB. Maximum
současně pozorovaných potomků ve F bylo průměrně 2 697 MiB.
Minimální dostupná RAM při těchto bězích F byla 2 252 / 2 265 MiB.
CPU rodiče v měřených fázích byl 218,56 → 78,61 s, pozorovaný CPU
potomků přes všechny fáze 0 → 120,35 s. Součet 218,56 → 198,96 s
je odhad. Nezahrnuje rodičovský CPU mimo fáze ani nezachycený
konec práce potomků. Při limitu RAM doporučujeme spustit aplikaci
s jedním čtenářem.

Samostatná fyzická kontrola použila po ukončení prvních dvou procesů
další soukromé kopie skutečných obnovených databází. Nový proces B
(`physical0`) otevřel stav za 25,69 s a přečetl GET za 15,51 s, F
(`physical1`) za 16,25 a 15,70 s. V obou případech se přesně shodovala
odpověď po Restore a s nepřerušenou kontrolou `xc1` také celý stav
před i po dalším příkazu Entry se Save. Každý tento kontrolní restart
proběhl jednou. Slouží k ověření výsledků, nikoli odhadu zrychlení.

### W52 se čtyřmi Finals a přímým Preview

Pořadí F B B F (`finals0–3`), ordinal 166, 72 hráčů, 12 edic,
108 zápasů. Po prvním GET okamžitě následuje Preview příkazu přechodu
týdne. Po Save a restartu se obnovuje konkrétní stav ordinal 114,
o 80 revizí před původním stavem. Tři pozorovaní potomci v každém
běhu s výchozím nastavením. Všechna těla a komponenty se shodují.

| Operace | B | F |
|---|---:|---:|
| Otevření a první GET | 8,421 | 8,357 |
| Samotný první GET | 5,888 | 5,869 |
| Preview | 0,096 | 0,088 |
| Execute | 0,178 | 0,172 |
| Save | 0,030 | 0,037 |
| Restart a GET | 8,232 | 8,087 |
| POST Restore | 3,857 | 3,741 |
| GET po Restore | 5,146 | 5,315 |
| Celý proces | 30,287 | 30,102 |
| Špička stromu MiB | 951 | 948 |

Rozdíl celkového času je pouhých 0,6 %. V tomto případě nelze
z krátké série vyvozovat přesvědčivé zrychlení. Vliv počtu čtenářů
zde není izolovaný, v obou případech se použil stejný výchozí režim.

### Dva současné HTTP požadavky

W08 s výchozími čtenáři, B F F B (`dual0–3`). Každý nový server dostal
dva GET z různých TCP spojení. Poslední odeslání skončilo nejpozději
0,58 ms od začátku prvního. V obou případech bylo hotovo před první
úplnou odpovědí. Obě odpovědi v každém běhu, samostatný opakovaný GET
i odpovědi ze série samostatných čtení mají stejná těla. SQLite a HEAD
se nezměnily. Jde o souběh klientů nad jedním procesem Adminu,
počet současně prováděných operací na serveru z toho nelze odvodit.

| Běh | Dřívější odpověď s | Pozdější odpověď s | Špička stromu MiB |
|---|---:|---:|---:|
| B1 | 57,741 | 59,711 | 2 108 |
| F1 | 35,764 | 35,766 | 3 078 |
| F2 | 41,013 | 41,016 | 3 054 |
| B2 | 60,924 | 60,927 | 2 111 |

Průměr do druhé odpovědi 60,319 → 38,391 s. Otevření a dokončení obou
čtení včetně režie klienta 71,121 → 42,546 s. Odhad CPU v měřených
fázích včetně potomků 75,38 → 76,51 s. Rychlejší dokončení tady stálo
o 45,3 % vyšší špičku pracovních sad. Pole `clients` obsahuje pro každý
požadavek čas dokončení, začátku a odeslání v sekundách od prvního
startu, seřazeno podle dokončení.

### Přímé HTTP Restore z W08 do rozpracované W07

Stejná čistá revize 130, přesný předek 120 s 13 aktivními událostmi.
Jeden čtenář, F B B F (`busy0–3`). Nový režim `--restore-only`
vynechává další sportovní příkaz a Save. Každý požadavek prošel reálným
HTTP a SQLite, po preflight a potvrzení vznikla právě jedna nová revize.
Hlavička cíle, souhrn, komponenty, checkpoint, Tour, původní historie
a obě odpovědi po Restore se ověřují v každém běhu.

| Metrika | B | F |
|---|---:|---:|
| Otevření s | 10,938 | 4,372 |
| Kontrola s | 0,031 | 0,022 |
| Potvrzení s | 87,429 | 61,505 |
| CPU potvrzení s | 87,328 | 61,445 |
| První GET po Restore s | 34,702 | 33,984 |
| Další GET s | 1,697 | 1,702 |
| Kontrola, potvrzení a první GET s | 122,162 | 95,511 |
| Celý proces s | 146,814 | 110,239 |
| Špička stromu MiB | 4 229 | 2 651 |

POST trval 87,23 / 87,63 → 61,74 / 61,27 s (−29,7 %).
Celková špička klesla o 37,3 %. Součet tří požadavků v B překročil
120 s, žádný jednotlivý požadavek limit nevyčerpal. Nejnižší dostupná
RAM v B byla 1 094 a 962 MiB, ve F 2 479 a 2 771 MiB.
Před startem byla u B vyžadována rezerva 5 250 MiB kvůli možné
současné přítomnosti dvou oken. Volná paměť dvakrát odložila start.
U F, kde je životnost sondy ohraničená, se podle pilotní W07 použilo
4 550 MiB. Obě varianty měly stejnou ochranu při poklesu pod 900 MiB.

### W10 s 24 aktivními událostmi

Samostatné otevření L5 v pořadí B F F B (`deep0–3`) na identické
obnovené revizi 170. Každý běh otevřel úplně novou kopii v novém
procesu. Shodné otisky komponent, checkpointu, pořadí předků, Tour,
žebříčku a faktů. Ověření po otevření je zahrnuto v čase procesu,
samotné otevření končí po návratu z `L5Runtime.open`. Žádný Admin GET.

| Rameno | Otevření s | CPU s | Celý proces s | RSS po otevření MiB | Špička stromu MiB | Čtené bloby | Bajty |
|---|---:|---:|---:|---:|---:|---:|---:|
| B | 61,687 | 61,656 | 74,859 | 2 880 | 2 983 | 3 219 | 1 016 780 240 |
| F | 49,770 | 49,734 | 63,027 | 2 887 | 3 049 | 1 043 | 612 111 731 |

Časy 60,21 / 63,16 s a 50,03 / 49,50 s, tedy −19,3 %.
Počet hlaviček zůstal 172, nulové zápisy blobů. Špička vzrostla
o 2,2 %. Stejný směr ukazuje i maximální samostatná pracovní sada
z Windows API, 3 013 → 3 082 MiB. Zkrácení ověřování rozpisu
nestačí na snížení špičky při velkém počtu živých událostí.
Pro zopakování použít `tools/bench_gen2_recovery.py` jako zdroj
`_diagnostics` a `_identity`. Po `configure_benchmark_runtime()`
ověřit otisk nové kopie a načíst Run a větev z `l5_meta` a `l5_branches`.
Měřená část vytváří `L5Store(db, run_id=run)` a volá
`L5Runtime.open(store, run, branch)`. Poté se zvlášť kontroluje
nativní zapisovač, ukazatel, kořen, úplné `_identity(rt)` a uzavření.

**Vyřazený experiment**. Ve dvou dalších průchodech `g`
(`tryactive0–1`, pracovní kopie F bez samostatného commitu) se četla
pouze jedna nafouknutá událost najednou a u odpovídajících hráčů
v sousedních slotech se po validaci sdílely shodné neměnné n-tice
atributů. Shoda výsledku zůstala úplná, 50,32 a 49,68 s, špička
2 945 a 2 993 MiB. Úspora 2,6 % oproti F bez zlepšení času nevyvážila
složitost dodatečné úpravy modelů v aktivním okně. Tento kód není v PR.

## Co bylo změněno a proč

1. **Uzavřené sloty.** Při profilu B nad 1 000 hráči zabralo 51 volání
   `_decode_event` celkem 24,370 s (478 ms na událost), 8 projekcí edic
   13,821 s, z toho 848 snímků hodnot 6,594 s. Vlastní čas
   `validate_json` byl 7,541 s na 180 volání, `to_json` 5,415 s na
   46 848 volání, převod na Python 5,123 s na 119 047 volání a nativní
   kódování 4,486 s na 102 956 volání. Doby zahrnující vnořené funkce
   se překrývají. GC zabral 1,275 s a samotné kódování odpovědi 0,028 s.
   V první úpravě se po striktním načtení sdílejí jen identické zmrazené
   záznamy na stejném místě předchozí soupisky. Kontrolují se i přítomná
   pole a přesný typ. Každý nový JSON, nadřazený slot a jeho vazby se dál
   validují. Rozsah končí s týdnem, pomocné reference na skončené řetězce
   se uvolní před dalším. Pilot B → první úprava na této referenci
   ukázal 34,27 → 34,47 s a 973 → 930 MiB. Důvodem ponechání je paměť.
2. **Ověření rozpisu.** Při otevírání W05 se stejný podepsaný Schedule
   četl opakovaně pro každou plánovanou edici. Profil B měl 603 volání
   `history_receipt` za 6,87 s. Nově se autentizovaný iterátor vyčerpá
   jednou během jednoho ověření, odmítá se chybějící nebo duplicitní
   doklad a každá edice se zvlášť porovná s příkazem, původem a vlastním
   předpisem. Na konci se kontroluje HEAD, místní změny i `data_version`.
   Dávky Draw zůstávají omezené na 16, kontrola Finals má původní cestu.
   Samostatné studené otevření L5 v pořadí B, změna, změna, B vyšlo
   11,44 → 4,51 s. Čtení kleslo z 3 187 blobů / 486 483 694 B na
   926 / 67 382 153 B při stejných otiscích všech komponent.
3. **Restore a Fork.** Dočasný čtenář předka po ověření přeruší odkazy
   přes vázanou metodu hashe a vlastníka účtenek. Neponechává celé druhé
   okno událostí až do příštího cyklického sběru. Při otevření se používá
   stejný volitelný nativní zapisovač pro kontrolu událostí a proudový
   výpočet otisku z validovaných modelů. Při K-27 se opakovaný otisk
   životního cyklu sdílí v soukromém rozsahu jediného týdne. Přirozená
   návaznost Health se přehrává dál. Před zápisem i po něm probíhá úplné
   načtení. Kontroly vlastníka, řetězce předků, bodu návratu, zámku,
   transakce a rollbacku zůstávají. Žádné vypínání GC ve sdíleném serveru
   navíc a žádná změna pravidel, časové osy, RNG či formátu.
4. **Dva čtenáři historie.** Pouze pro přesný typ EntryPortfolio při čistém
   úplném prefixu se hledá řez mezi autentizovanými fyzickými segmenty.
   Váha odhaduje počet událostí po odečtení jedné značky týdne v segmentu.
   Značky přípravné sezony samy spuštění procesů neodůvodňují. Obě části
   zůstávají souvislé. Každý proces používá vlastní read-only SQLite,
   autentizuje data a kontroluje vazby na předané portfolio. Neúplný
   řetězec nebo neověřená hranice zahodí celý dílčí výsledek a vynutí
   sériový průchod. Duplicity a poškození zůstávají chybou. Oba procesy
   musí projít limitem CPU, uživatelským limitem i odhadem volné RAM
   po otevření, 2 × 1 536 + 768 MiB. Při menší rezervě se použije jediný
   čtenář. U běžných týdnů zůstává dřívější rozpočet. Jde o kontrolu
   při spuštění, nikoli rezervaci proti ostatním procesům. Pro souběh více
   samostatných serverů na malém počítači je bezpečnější limit 1.
5. **Otisky zápasů.** Od D do C se při serializaci přesně známého záznamu
   zachytí kontrolní bajty přímo ze stejného JSON stromu, z něhož pochází
   kanonický otisk. Před použitím se celý aktuální vnořený obsah znovu
   porovná. Test mění hodnotu −0,0 na +0,0 mezi sestavením otisku a uložením
   kontroly. Na 21 skutečných zápasech měly obě varianty shodných
   15 636 876 kontrolních bajtů. Následné čtení W08 v pořadí D C C D
   s jediným čtenářem dalo 62,63 → 57,36 s pro první GET. Rozptyl mezi
   jednotlivými běhy je velký. Výhodou je i přímá vazba na původní obsah.

6. **Historické stránky.** Ve F sdílí Restore, Fork a dotaz na
   konkrétní Saved předchozí postup ukončení dočasného čtenáře.
   I při výjimce se po zavření odpojí vnitřní cyklické odkazy.
   Čtení ve vlastní větvi a čtení předka přes jinou větev stále
   předává samostatně identitu sportovního vlastníka a ukazatele.
   Výsledky čtyř přímých průchodů jsou níže v kontrole správnosti.

### Oddělená diagnostika Restore W05

Přímá obnova z revize 104 do 89 na samostatných kopiích, bez mezilehlého
Save. Profilování probíhá uvnitř jednotlivých fází. Časy nelze zaměnit
s požadavkem přes HTTP.

| Fáze | B | Po uvolnění sondy a změně validace | Po streamování a K-27 |
|---|---:|---:|---:|
| Předběžné načtení cíle | 29,49 | 21,58 | 20,30 |
| K-27 | 6,77 | 6,61 | 5,40 |
| Načtení po zápisu | 30,10 | 21,70 | 20,48 |
| Celý Restore | 66,4 | 50,15 | 46,43 |

Doba zápisu byla pod 0,01 s. Špička RSS klesla přibližně ze 1,96
na 1,23 GiB. Kontrolní otisky cíle, stavu, žebříčku a historie souhlasí.
Při HTTP Restore po Save ve W05 klesl objem čtení z 1 263 859 467 B
na 422 466 585 B. Počet načtených hlaviček byl v obou případech 430.

## Metodika

* Každé rameno se spouští v novém fyzickém procesu. Disková cache OS
  nebyla vyprazdňována. Měří se běžný Windows s postupně zahřátou cache.
  První série částečně sdílely CPU s přípravou dalších podkladů a testy.
  Zahájení procesu, importy, kopie a hashování jsou oddělené od startu
  aplikace a od prvního celého požadavku. Pro shodu nových ID má
  porovnávací nástroj stejný předem daný výstup dvou volání UUID4 jako
  v #2351. Příkazy, HTTP odpovědi a zápisy provádí skutečný engine. Občasné rozdíly v těchto časech
  zahrnují činnost ostatních aplikací a stav notebooku.
* `open` zahrnuje inicializaci a lifespan, `first` končí po úplném přečtení
  odpovědi z loopback Uvicornu. `repeat` kontroluje shodnou odpověď.
  Následují Preview, Execute s inspekcí, GET draftu, Save, odmítnutý zastaralý
  Save (409), Saved GET a historie. `restart` je nový server, runtime
  a spojení v témže procesu. Následuje opětovné načtení, kontrola předka,
  potvrzení Restore, GET a opakovaný GET. Samostatný restart v novém
  fyzickém procesu je označen zvlášť. Při porovnávání se ověřuje stav
  HTTP, délka, SHA-256 těla a kanonického JSON, ID, kořeny, checkpoint,
  Tour, úplný souhrn komponent, fakta a pořadí historie. Čtení, Preview
  a odmítnutí nesmějí změnit SQLite, draft, čekající bloby, HEAD ani RNG.
* Limit HTTP zůstal 120 sekund. Při timeoutu se eviduje neúplná operace,
  zkontroluje se ukazatel a počet záznamů draftu nezávislým read-only
  spojením. Pro Restore se také vyžádá historie přes GET. Při nejasném
  výsledku žádný další POST. Přepínač `--retain` přijímá jen dosud
  neexistující adresář pro jednu soukromou kopii.
* `cpu` je CPU serverového procesu. Ve Windows poskytuje
  GetProcessMemoryInfo okamžitou a nejvyšší pracovní sadu. `tree.peak`
  je maximum součtu souběžných pracovních sad včetně potomků a venv
  spouštěče, `private` je maximum součtu privátních bajtů v KiB.
  Sdílené stránky se ve working setu mohou započíst vícekrát.
  `parent` a `child` jsou oddělená maxima a nesčítají se. `child_cpu`
  je součet posledních pozorovaných CPU časů potomků, dolní odhad.
  `n` je největší pozorovaný počet potomků bez venv spouštěče. Vzorky
  po 200 ms, u první série reference a pilotu 100 ms. Krátké špičky
  mohou uniknout. U raných měření s odlišným rozpoznáním venv spouštěče
  se uvádí jen souhrn. `start` a `low` jsou volná RAM v MiB.
* Profil, SQL callbacky, telemetrie GC a tracemalloc jsou oddělené
  diagnostiky. Trojice u profilu udává počet, vlastní a kumulativní čas.
  Čítače úložiště patří přímo měřenému procesu. Při paralelním měření
  nezahrnují dotazy potomků, pokles těchto čítačů tedy sám nedokazuje
  úsporu práce. Soubory databází a WAL mají vlastní sloupce u fází.

### Profil po úpravách

Samostatné profily F, bez paralelních čtenářů. Na původní W07 se
51 dekódování dostalo na 23,690 s a osm projekcí edic na 11,665 s.
Kontrola aktuálního obsahu přes `_snapshot` proběhla 504krát za
3,251 s. Při prvním GET W08 (`eightProfile`, 71,207 s s profilerem)
spadalo 68,504 s do průchodu uzavřenou částí. Vybraná místa v tomto
požadavku jsou uvedena níže. Kumulativní doby nelze sčítat.

| Funkce na W08 | Volání | Vlastní s | Včetně vnořených s | Průměr včetně vnořených ms |
|---|---:|---:|---:|---:|
| `_decode_event` | 95 | 0,001 | 41,617 | 438,07 |
| `project_edition` | 9 | 0,003 | 20,167 | 2 240,78 |
| `validate_json` | 5 721 | 17,039 | 42,830 | 7,49 |
| `to_python` | 200 692 | 8,439 | 11,786 | 0,059 |
| nativní kódování | 163 195 | 7,393 | 7,393 | 0,045 |
| `to_json` | 7 648 | 6,264 | 7,565 | 0,989 |
| validace výměny | 31 335 | 0,898 | 9,152 | 0,292 |
| `_snapshot` | 767 | 0,001 | 5,359 | 6,99 |
| `_inflate_bytes` | 792 | 0,005 | 4,433 | 5,60 |
| `_inspection_response` | 1 | 0,002 | 0,069 | 68,88 |

Celkem 1 107 SQL příkazů včetně 1 102 SELECT, 815 řádků,
156 854 109 B zabalených dat a 1 150 932 855 B čteného obsahu po
rozbalení, 13 zásahů indexu, 290 minutí a 64 načtených segmentů.
Při samostatném měření GC (`eightGC`) měl GET 56,261 s. Sběr v generacích
0/1/2 zabral 1,822 / 0,184 / 0,034 s při 145 / 13 / 2 spuštěních.
Dál má smysl snižovat množství opakovaně vytvářených objektů.
Širší vypínání GC ani změna formátu odpovědi z měření nevyplývá.

## Co uživatel uvidí v Chromu

Kariéra se dvěma edicemi na Saved W10 ve skutečném Managed Adminu,
FastAPI, SQLite a Chrome. Žádné nahrazení odpovědí. Nová navigace končí
až po vykreslení správné uložené revize, žebříčku a viditelného povoleného
tlačítka „Review: Advance week“. Nezahrnuje výstavbu webu nebo start
prohlížeče. V každém případě odpověď opening-status 200 (275 B),
úplný GET 200 (128 717 B), žádný POST. Časy od navigace v ms.

| Pořadí | Konec opening-status | Konec úplné odpovědi | Použitelné ovládání |
|---|---:|---:|---:|
| B1 | 807 | 1 840 | 1 892 |
| D1 | 853 | 1 827 | 1 890 |
| D2 | 832 | 1 836 | 1 878 |
| B2 | 800 | 1 815 | 1 866 |

Průměr 1 879 → 1 884 ms. Tady není doložené zrychlení. Jde o
reprezentativní spravovanou kariéru. Velké nativní FAX checkpointy
byly měřené na vlastním Admin API, časy v tabulce jim nelze přisuzovat.
Build Vite 6.4.6 nad stejným lockem prošel s dosavadním varováním
o velikosti chunků. Při prvním pokusu o řadu navigací se po naměření
2 459 ms nepodařil úklid pracovní kopie kvůli otevřenému SHM.
Tento běh je vyloučený. Další čtyři běhy použily zálohu SQLite a přímý
start interpretu serveru. Testy hry zahrnují také vytvoření portfolia,
postup, otevření Saved historie a Viewer včetně omezení viditelnosti
na příslušnou větev a čas.

### FAX W07, 1 000 hráčů, nativní ActiveRead

Samostatné ověření přes uživatelskou trasu s `gen2=active`
na kompatibilní kopii soukromé zálohy. B F F B, skutečný Chrome,
produkční web, jeden čtenář a režim serial. Druhý velký vstup
W08 tento režim výslovně odmítá kvůli Qualification/Main přes
hranici týdne. Kontrola této podmínky zůstala zachována. Běžný
Admin GET s veškerou historií a ActiveRead s pozdějším ověřením
mají odlišný kontrakt. Časy jejich první obrazovky nelze porovnávat.

| Běh | Server připraven | Vykreslení | Aktivní tlačítko | Od startu serveru k tlačítku | Obnovení | Seznam | Detail | Body | Ověření historie |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B1 | 9 043 | 1 020 | 1 051 | 10 832 | 400 | 349 | 6 400 | 27 | 33 074 |
| F1 | 8 515 | 977 | 1 001 | 10 043 | 396 | 353 | 6 198 | 28 | 32 923 |
| F2 | 8 506 | 933 | 960 | 9 967 | 388 | 356 | 6 219 | 41 | 31 706 |
| B2 | 8 497 | 942 | 974 | 9 972 | 388 | 349 | 6 103 | 45 | 32 253 |

Vše v ms. Sloupce vykreslení a dostupného tlačítka se počítají od
navigace, serverová doba do použitelného tlačítka zahrnuje i start
Chromu. Čekání od navigace 1 012,5 → 980,5 ms, od startu serveru
10 402 → 10 005 ms. Celá historie 32 663,5 → 32 314,5 ms.
Rozdíly jsou malé vzhledem k rozptylu. Čtyři běhy měly shodné
otisky vykresleného pořadí (20 řádků), detailu edice (35 zápasů)
a příspěvků hráče. Vždy osm uzavřených edic, šest odpovědí 200
ve větvi, žádný zápis. Po ukončení souhlasí HEAD a kořen, bez draftu,
SQLite integrity_check v pořádku. V datech viz `active_browser`.
Zde špička stromu zahrnuje i Chrome, Node a pomocný Python.

Pro opakování nad další kopií použít server a načtení z
`tools/phase6_play.py` s `--web`, `SQUASH_GEN2_READ_V2=1`,
`SQUASH_GEN2_MAX_READERS=1` a anglickým jazykem. V novém profilu
Chromu postupovat jako v `web/scripts/phase6-browser.mjs` přes
`active`, kontrolu HEAD a Saved, vyplnění důvodu, dostupnost
`adopt-saved-draw` a vykreslení. Neodesílat příkaz. Použít jen
`refresh`, `catalog`, `edition-0`, `contributions` a `verify`.
Zkontrolovat ověřenou historii a totožný snapshot. Každý požadavek
musí odpovídat čtení. Spouštět pouze nad izolovaným serverem.

### Oprava akceptačního testu nativního Adminu

V prvním ověření commitu `952cf84ff` dvakrát selhal v Actions scénář
`native_prospect_source_epochs_browser_acceptance.py`. Po události
load měl Playwright pět sekund na kontrolu konkrétního Saved HEAD
v panelu budoucího ročníku. V dev režimu se po této události ještě
načítá hlavní aplikace. Na Windows byla po stejném limitu stránka prázdná
s enginem B i F. Při diagnostice B dobíhaly moduly Vieweru ještě
v čase 6,26 s a odpovědi pro seznam větví přišly až po 7,37 s.
Při pozdějším pozorování už byl panel přítomný. Tento pokus se
nepočítá jako úspěšný.

Test nově sestaví produkční web s adresou skutečného dočasného API
do soukromé složky a spustí `vite preview` na loopbacku. Na Windows
ukončí přímo vlastní proces Node. Výstup uživatelského webu se nepoužívá
ani nepřepisuje. Nezměnily se lhůty, kontroly odpovědí, souhlasu,
neměnnosti staré revize, nové revize, hashů ani historické účinnosti.
Na Windows s Playwrightem 1.66.1 se stejnou sadou ověření a skutečným
Chromem prošla na B i F tvorba budoucího ročníku i ruční Save.
Příkaz z kořene s nainstalovanými závislostmi webu a novou složkou
je `python scripts/native_prospect_source_epochs_browser_acceptance.py --root "$D/epochs"`.
Doba sestavení se nepočítá jako uživatelská úspora. Tato dvě ověření
jsou uvedena samostatně mimo 385 lokálních kontrol.

## Selhání a omezení

* Souběh přípravy browserové kariéry s dlouhou simulací vedl ve W10
  k ochrannému ukončení procesu. Druhé pokračování skončilo na hranici
  týdne kvůli paměti. Při první instrumentaci čtenářů se diagnostický
  wrapper pokusil načíst modul před konfigurací interního runtime.
  L5 odmítl neplatné prostředí při startu. Pořadí bylo opraveno před měřením.
* Aktualizace desktopové aplikace přerušila jedno čtení B na W08
  (`hb1`, bez výsledku). V dokončené řadě je náhradní samostatná
  kopie `hb3`. Nešlo o přerušený POST. Časy B1 ve větším zápisovém
  srovnání částečně sdílely CPU s testy klasifikace CI, C1 s jejich
  lokálním adaptérem a C2 s krátkou kontrolou životnosti sondy. Krátká překrytí jsou důvod pro uvádění obou vzorků.
* Původní WSL launcher nespustil Bash (68 ze 139 kontrol výběru CI).
  Git Bash a jméno python3 ve venv vyřešily klasifikaci včetně tohoto
  konkrétního souboru, ale 18 dalších kontrol zkrátilo dlouhý here-document
  na Windows (121/139). Stejný problém měl přímo usr/bin/bash. Místní
  adaptér mimo repozitář předal celý Python validátor přes standardní
  vstup a volání gh testovací náhradě z příslušného fixture. Tak prošlo
  139/139. Tato varianta nenahrazuje neupravený běh shellové integrace.
* Při srovnání rozhoduje úplný HTTP běh v příslušném rameni. Fáze
  Preview a Execute mohou kolísat i opačným směrem. Historie se dál
  ověřuje celá. Žádné výsledky zde neprokazují 25 či 50 sezon FAX,
  pokrytí řady ATP ani externí vydání.

## Správnost a kontrola rizik

Na stromu F proběhly následující lokální kontroly. Počty zahrnují
testovací kontrakty i reálnou integraci, počty z meziverzí se nepřičítají.

| Sada | Výsledek |
|---|---|
| Dekódování, integrita, hranice týdnů, čtenáři, rollback, porovnávací nástroje | 270 prošlo |
| Uzavřené edice, historie, Restore, forky, Managed Admin, oddělení větví, Viewer a Finals | 77 prošlo, 1 324 varování |
| Native encoding, hybridní předání, adresář historie a interní HTTP s kontrolou bajtů | 32 prošlo, 465 varování |
| Skutečný Chrome nad Managed Admin a Viewer | 6 prošlo |
| Klasifikace CI na Windows | 121 z 139 bez adaptéru v Git Bash, 139 z 139 s lokálním adaptérem |

Kromě toho proběhl ve verifikačním režimu scénář Adminu nad W52 ordinal 10
s nezávislým otiskem z úplného modelu, poškozením na stejném i jiném
spojení, obnovou, novým procesem a pokračováním. Nezávislé přehrání
od první revize na W52 prošlo pro ordinal 62 (120 kroků, 121 revizí,
meziverze) i pro ordinal 166 (280 kroků, 281 revizí, F), bez přeskočení
začátku přes kotvu. Kontroly zahrnují také pokus obnovit sourozeneckou
větev, kolizi verze, rollback přes SQLite trigger, poškozený manifest,
uzavřené události a kontrolu dřívějšího i novějšího cíle.

U FAX jde o ověření otevření, kontrolu adresářů a vstupů projekce,
K-27 na cíli Restore, autentizovanou historii, restart a porovnání
pokračování. Plný nezávislý replay celé velké kariéry se zde neprokazuje.

Samostatný kontrolní W52 GET v režimech Python, verify a on dal shodný
výsledek. Ve verify se při prvním GET porovnalo 6 452 volání s Pythonem.
V režimu off čítače nativního zapisovače chybějí. Tyto běhy netvoří
rychlostní srovnání mezi implementacemi. Tracemalloc na stejném vstupu
zaznamenal při prvním GET špičku nově sledovaných alokací 68 909 675 B
v B a 67 317 876 B ve F. Jde o měření uvnitř jedné fáze, nikoli RSS.

Po rozšíření měřicího nástroje proběhlo všech 270 testů první
sady společně za 16,77 s. Ostatní tři sady proběhly na tomtéž
stromu enginu a webu před rozšířením nástroje.

### Druhý průchod kontrolou změn

* Ověření Schedule se nesmí změnit na cache podle ID. Zkontrolováno
  vyčerpání autentizovaného iterátoru, aktivní i uzavřená duplicita,
  chybějící a pozměněný doklad, změny před koncem více dávek a opětovné
  načtení po návratu z funkce. Finals stále kontrolují přesnou rezervaci.
* U slotů proběhla kontrola chybějící verze, odlišného vlastníka, změny
  atributu, přeskupení hráčů, odlišné přítomnosti výchozí hodnoty, celé
  serializace a změny vnořených dat v již zmrazeném modelu.
* Testy hlídají dílčí, překrývající se i poškozené úseky, limity paměti
  3 839 / 3 840 MiB a respektování explicitního limitu 1. Syntetický
  test rozhodnutí o spuštění procesů používá náhradu. Spuštění a shoda
  dvou skutečných čtenářů byly samostatně změřeny na W08.
* Uvolnění soukromé instance probíhá i při chybě. Test s vypnutým GC
  používá slabou referenci a po testu vrátí původní nastavení. Sdílený
  runtime a jeho otevřené SQLite spojení zůstávají vlastnictvím volajícího.
  Byla prověřena i situace, kdy sportovní vlastník, větev předka a větev
  aktuálního dotazu mají navzájem různé identity.
* Samostatný průchod přes skutečné funkce historie z W08 do revize 104
  postupně přečetl žebříček, stejný žebříček znovu, edice, seznam zápasů
  potvrzené edice a detail dvou zápasů včetně výměn. Běhy `hist0–3`
  používají pořadí C F F C. Jde o přímé volání aplikačního kódu s reálnou
  databází, ne o čas HTTP. Odpovědi se shodují včetně pořadí a předchozí
  HEAD se nezměnil. Po každém návratu zůstala v C živá jedna sonda,
  ve F žádná. Průměrné časy prvního žebříčku 3,11 → 3,09 s, zápasů
  25,43 → 25,33 s, detailu 9,80 → 9,75 s. Špička zůstala přibližně
  1 182 MiB. Výsledek dokládá řízení životnosti, nikoli zrychlení či
  zmenšení celého procesu.

Porovnání výchozího Ruffu na změněných souborech Pythonu vykázalo
62 hlášení na B a 61 na F, žádné nově přidané podle souboru, kódu
a zprávy. Celé soubory tedy nejsou bez lintových nálezů.

### Příkazy kontrol

```powershell
Set-Location $C
$env:PYTHONPATH="$C/src;$C"
$env:SQUASH_GEN2_MAX_READERS="1"
$env:SQUASH_GEN2_CPP_CANONICAL="on"
$tests = @(
  "tests/experiment_gen2/test_cold_event_dispatch.py"
  "tests/experiment_gen2/test_batched_receipt_history.py"
  "tests/experiment_gen2/test_native_qmain_inputs.py"
  "tests/experiment_gen2/test_admin_closed_projection.py"
  "tests/api/test_gen2_inspection_integrity.py"
  "tests/api/test_gen2_inspection_workers.py"
  "tests/experiment_gen2/test_recovery_history.py"
  "tests/experiment_gen2/test_native_finals_reservation.py"
  "tests/experiment_gen2/test_grouped_finals_match_history.py"
  "tests/domain/test_calendar_slot_edition_index.py"
  "tests/domain/test_calendar_group_withdrawals.py"
  "tests/domain/test_calendar_native_groups_contract.py"
  "tests/domain/test_native_group_slot_dependencies.py"
  "tests/domain/test_tournament_group_standings_authority.py"
  "tests/tools/test_compare_gen2_admin_projection.py"
)
python -m pytest -q -o addopts= @tests
$more = @(
  "tests/api/test_gen2_closed_editions.py"
  "tests/api/test_gen2_admin_restore.py"
  "tests/api/test_gen2_history_restore.py"
  "tests/api/test_gen2_fork_history.py"
  "tests/api/test_gen2_native_entry_portfolio_fork.py"
  "tests/api/test_gen2_managed_admin.py"
  "tests/api/test_gen2_managed_fork.py"
  "tests/api/test_gen2_managed_sport_history.py"
  "tests/api/test_gen2_managed_entry_history_guard.py"
  "tests/api/test_gen2_managed_viewer_history_guard.py"
  "tests/api/test_gen2_restored_transitions.py"
  "tests/api/test_gen2_saved_seasons.py"
  "tests/api/test_gen2_cooperative_history.py"
  "tests/api/test_gen2_branch_ownership.py"
  "tests/api/test_gen2_inspection_transfer.py"
  "tests/experiment_gen2/test_native_finals_admission.py"
  "tests/api/test_gen2_managed_viewer_entries.py::test_actual_ranking_is_paginated_and_never_uses_future_awards"
)
python -m pytest -q -o addopts= @more
$env:SQUASH_GEN2_CPP_CANONICAL="verify"
python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_hybrid_handoff.py tests/experiment_gen2/test_gen2_native_encoding.py tests/infrastructure/test_gen2_history_directory.py tests/api/test_gen2_internal.py
python -m tests.experiment_gen2.test_admin_projection_career "$D/control/10.sqlite"
$env:SQUASH_GEN2_CPP_CANONICAL="on"
python -m tests.experiment_gen2.test_recovery_career "$D/control/62.sqlite" --replay
python -m tests.experiment_gen2.test_recovery_career "$D/control/166.sqlite" --replay
Push-Location web
npm run build
Pop-Location
$env:SQUASH_MANAGED_BROWSER="1"
$env:CHROME_BIN=$Chrome
python -m pytest -q -o addopts= tests/api/test_gen2_managed_portfolio_browser.py tests/api/test_gen2_managed_opening_status.py tests/api/test_gen2_managed_viewer_entries.py::test_managed_viewer_only_reads_saved_public_entries_from_its_own_lineage tests/api/test_gen2_managed_viewer_entries.py::test_chromium_viewer_catalog_link_scope_and_historical_pages_are_read_only
```

Stav GitHub Actions je nutné číst na přesném posledním commitu PR.
Žádný z lokálních testů nenahrazuje Fast CI, platformní bránu, interní
pre-alpha kontroly ani souhlas vlastníka. Větev zůstává Draft / HOLD.
Bez nových distribuovaných dat, změn sportovních pravidel, vydání nebo
nových závislostí enginu. Externí šíření dat ani schválení historických
balíčků není předmětem tohoto návrhu.

## Opakování na Windows

Použít čerstvý pracovní strom C s nástroji a samostatný strom každého
porovnávaného ramene. Všechny proměnné s cestami níže označují soukromé
složky mimo uživatelskou instalaci. `$Arm` je aktuálně měřený strom,
`$C` strom s nástroji, `$D` nová složka mimo Git. Aktivovat izolované
prostředí Pythonu 3.12. Ve Windows rozděluje PYTHONPATH středník.

```powershell
Set-Location $Arm
$env:PYTHONPATH="$Arm/src;$C;$Arm"
$env:PYTHONHASHSEED="0"
$env:PYTHONUTF8="1"
$env:SQUASH_GEN2_CPP_CANONICAL="on"
$env:SQUASH_GEN2_SLOT_WORKERS="1"
$env:SQUASH_GEN2_MAX_READERS="1"
$env:BETA_ENGINE_MATCH_WORKERS="0"
python tools/build_gen2_canonical.py --check
```

Standardní build používá projektový builder. Při chybějícím MSVC zde
proběhlo náhradní sestavení ze stejného zdroje, vždy do nového stromu
a s následnou kontrolou ABI.

```powershell
$pybase = python -c "import sys; print(sys.base_prefix)"
$ext = python -c "import sysconfig; print(sysconfig.get_config_var('EXT_SUFFIX'))"
$src = "$Arm/src/beta_engine/experiment_gen2"
$env:ZIG_GLOBAL_CACHE_DIR="$D/zigcache"
python -m ziglang c++ -std=c++17 -O2 -shared -I "$pybase/include" "$src/canonical_writer.cpp" "$pybase/libs/python312.lib" -o "$D/_g2_canonical$ext" -fno-sanitize=undefined
Get-FileHash "$D/_g2_canonical$ext"
Copy-Item -LiteralPath "$D/_g2_canonical$ext" -Destination $src
python tools/build_gen2_canonical.py --check
```

Vstupy se vytvářejí pouze jednou, v B. Pro již existující privátní
kopie se tato část vynechá. Před každým dalším během zajistit rezervu RAM
i disku. Nikdy nepoužívat hlavní instalaci. Pro další mezilehlé
snímky pokračovat s `--resume` nad kopií DB i souboru `fax.meta.json`
a novým názvem logu. W07 má ordinal 67, W08 má ordinal 68.
Seed a ostatní parametry FAX odpovídají výchozímu nastavení uvedené verze.

```powershell
python "$C/tools/bench_fax_endurance.py" run --label win2352 --leg pilot --target-ordinal 65 --db "$D/fax.sqlite" --jsonl-out "$D/pilot.jsonl" --json-out "$D/pilot.json" --no-verify-reopen --no-verify-restore
python "$C/tools/make_gen2_recovery_depth.py" "$D/control" --players 72
```

Příklad měření. Před každým opakováním zvolit dosud neexistující
adresář pro `--retain` i nový soubor pro výstup. Neupravovat současně runtime
ani verzi nástrojů. Vstupy pro dvě ramena musí mít stejný otisk.
Před zveřejněním výstupů odstranit identifikátory a soukromé údaje.

```powershell
python "$C/tools/bench_gen2_admin_projection.py" "$D/fax.sqlite" --age 15 --retain "$D/copy1" > "$D/leg1.json"
python "$C/tools/bench_gen2_admin_projection.py" "$D/w08.sqlite" --read-only > "$D/read1.json"
$env:SQUASH_GEN2_MAX_READERS="2"
python "$C/tools/bench_gen2_admin_projection.py" "$D/w08.sqlite" --read-only > "$D/read2.json"
Remove-Item Env:SQUASH_GEN2_MAX_READERS
python "$C/tools/bench_gen2_admin_projection.py" "$D/w08.sqlite" --read-only > "$D/default.json"
```

Pro W08 → revizi 89 použít `--age 41`. Pro přímé potvrzení do
rozpracované W07 použít W08, `--restore-only --age 10`, novou
kopii přes `--retain` a jednoho čtenáře. Tento postup začíná
na čistém HEAD, provádí kontrolu cíle, potvrzení, dva úplné GET
a kontrolu nového řetězce i obsahu obnovených komponent. Pro W52
ordinal 166 použít `--direct-preview --age 80` a výchozí čtenáře.
Pro každou úplnou čtveřici lze před anonymizací spustit
`python "$C/tools/compare_gen2_admin_projection.py" $A1 $B1 $B2 $A2`.
Vždy uvést první a poslední měření stejné varianty na vnějších pozicích. U diagnostik volit zvlášť
`--mode profile`, `--mode gc` nebo `--mode alloc`. Fallback se spouští s
`SQUASH_GEN2_CPP_CANONICAL=off` a `--allow-python`, kontrola bajtů
s hodnotou `verify`. Volbu provést před importy, vždy v novém procesu.
Pro měření celé stromové spotřeby byl změřen start těsně před Popen,
předán přes `--launch-clock` a použit externí vzorkovač. Jádro výpočtu
je níže. `process` označuje PID soukromého procesu, `child_cpu`
slovník PID → poslední pozorované sekundy a `peak` dosavadní maximum.

```python
root = psutil.Process(process.pid)
while process.poll() is None:
    try:
        children = root.children(recursive=True)
        main = children[0] if children and root.exe().lower() == sys.executable.lower() else root
        sizes = [(p, p.memory_info()) for p in (root, *children)]
        peak = max(peak, sum(m.rss // 1024 for p, m in sizes))
        for p in children:
            if p != main:
                child_cpu[p.pid] = sum(p.cpu_times()[:2])
    except psutil.Error:
        pass
    time.sleep(0.2)
```

Laboratorní dohled navíc průběžně kontroluje dostupnou paměť a disk,
při poklesu pod 900 MiB nebo 8 GiB zastaví pouze vlastní procesní strom.
Pro běžnou práci musí být rezerva vyšší. Vstup do dalšího týdne dlouhého
běhu měl limity 1 680 MiB a 14 GiB. Generátor W05 běžel se svými výchozími
limity. Potomky nelze sledovat jen pomocí maximálního RSS mateřského procesu.

Prohlížeč využívá stejný scénář jako [#2351](GEN2_ADMIN_2350.md),
`tools/bench_gen2_admin_browser.mjs`, `serve_managed(..., web=True)`
a jednou vytvořenou kariéru `tour-entry-portfolio-create`.
Vytvořit samostatné konzistentní SQLite zálohy katalogu a kariéry
po zastavení zápisů, poté pro každou navigaci vlastní kopii.
Použít stejný obsah `web/dist`, na Windows skutečný interpret uvnitř
serverového procesu a oddělovač cest `;`. Při startu z venv se může
ukončit pouze spouštěč a zůstat otevřen soubor SHM. Proto je před
použitím kopie nutné ověřit ukončení celého testovacího serveru.

### Dva překrývající se HTTP požadavky

Uložit následující měřicí skript mimo repozitář a spustit jako
`python "$D/dual_admin.py" "$D/w08.sqlite"` při výchozím počtu čtenářů.
Klient ověří úplné překrytí odeslání s čekáním na první odpověď
a přesnou shodu bajtů. Poté provede obvyklé samostatné opakované čtení.

```python
"""Two clients, one cold Admin, no write commands."""
import asyncio
import json
import sys
import tempfile
import threading
import time
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from tools import bench_gen2_admin_projection as bench

wire = bench._wire
arrivals = []

def pair(port, path, payload):
    if payload is not None:
        raise ValueError("read only")
    if arrivals:
        return wire(port, path, None)
    ready = threading.Barrier(2, timeout=30)

    def send():
        with closing(HTTPConnection("127.0.0.1", port, timeout=120)) as conn:
            conn.connect()
            ready.wait()
            start = time.perf_counter()
            conn.request("GET", path, headers={"Content-Type": "application/json"})
            sent = time.perf_counter()
            response = conn.getresponse()
            body = response.read()
            return start, sent, time.perf_counter(), response.status, body

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = [task.result() for task in (pool.submit(send), pool.submit(send))]
    if a[3:] != b[3:] or max(a[1], b[1]) >= min(a[2], b[2]):
        raise ValueError("mismatch or no overlap")
    zero = min(a[0], b[0])
    arrivals.extend(sorted((r[2] - zero, r[0] - zero, r[1] - zero) for r in (a, b)))
    return a[3:]

if __name__ == "__main__":
    args = Namespace(source=Path(sys.argv[1]), read_only=True, restore_only=False, direct_preview=False,
                     allow_python=False, mode="time")
    bench._wire = pair
    with tempfile.TemporaryDirectory() as tmp:
        report = asyncio.run(bench.run(args, Path(tmp)/"copy.sqlite",
                                       time.process_time(), time.perf_counter()))
    report["clients"] = arrivals
    print(json.dumps(report))
```

## Zbývající práce a návrat

1. **Dlouhé aktivní okno**. Před dalším testem pozdní S1 nebo S2 ověřit
   v samostatné kopii formát, verzi a stav WAL, změřit studené otevření,
   potom velikost trvale živých dat a plánovat čtenáře s rezervou
   pro konkrétní okno. Pro další srovnání použít zachovanou revizi i její
   skutečné předky. Nová simulace od začátku není nutná.
2. **Dekódování a kontrola výměn**. V W08 dominuje striktní zpracování
   slotů. Zaměřit další práci na alokace uvnitř těchto modelů a úplný
   průchod vnořenými poli při kontrole zápasu. Před jakýmkoli rozšířením
   nativní části vyžadovat shodu všech kanonických bajtů i odmítnutí
   porušených vstupů na celé matici. Přeskakování událostí či změnu
   zobrazované historie tento návrh nezavádí.
3. **Start a Restore**. Udržet nezávislé ověření po zápisu. Dále
   porovnat stejně hluboký cíl při různě dlouhém aktivním okně. Ověřit
   dokončení přes skutečné HTTP i po restartu na velké pozdní kopii.
   Pozdní Entry, Draw a Finals zůstávají oddělené od této změny a #2345.
4. **Nasazení a návrat**. U více souběžných serverů na malém počítači
   nastavit před startem `SQUASH_GEN2_MAX_READERS=1`. Limit je lokální
   pro proces, volná RAM se může změnit po kontrole. Návrat celé změny
   je možný přepnutím na B v odděleném stromu a novým spuštěním nad
   ověřenou kopií. Není třeba převádět schéma ani zapisovat novou historii.
   Interní validace zůstává oddělená od externího schválení a od merge.
