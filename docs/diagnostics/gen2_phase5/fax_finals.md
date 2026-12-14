# Nový FAX v5 s Finals

## Rozsah a aktuální důkazy

Jde o interní diagnostickou větev. Integraci, produktovou akceptaci i vydání posuzuje vlastník zvlášť. Původní PLATINUM 080 zůstává v původním balíku s otiskem `5e1a3a1d5d875c0875f83fafb01f024be3c88bdc3034128c29490f6fac2e1c94`. Původní rozdíly proti archivu se nadále vyhodnocují samostatně. Finals vyžadují vlastní historii od vzniku Runu.

Kód [a8b12923](https://github.com/Jasmetk0/squash-tour-beta/commit/a8b129234f449dd676c48413624edcc5b0e5580c) je na `work/phase5-fax-full-20261214`. Navazuje na experiment #2169 `91a0d79e3863424b7a30bc9ca1b4381595c98148` přes volitelný start #2084 `587c523e0b81d835c7e26cffbfeee4526cd1101b`, převod losu bez kvalifikace `2c5b7a51e045fd12ca268ec3065bee4fff447d2a` a předání fáze 4 `a2abfb0bbedbfb3535e5d5b3dffc7c92534d8d6a`. Nepoužívá #2186.

[Úspěšný běh](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275884700/job/151605836937) má pro každý úsek samostatné doklady. [Strojově čitelný souhrn](fax_finals_runs.json) eviduje poslední ověřený bod, blokátory, čísla běhů i otisky archivů. Samotné naplánování kroku nedokládá jeho dokončení.

## Odehráno až do otevření S2 W2

[Ověření archivů](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49293313193/job/151666092398) na `0538740eaa13d8ac2045bb75ce34db5422e18c6d` zkontrolovalo doklady v archivu 16754240777. Zahrnuje výběr, los, Finals, obě publikace i otevření S2 W2. První verze souhrnu odmítla uloženou vazbu losu na zdrojové ID. Nyní ji výslovně porovnává se skutečným Save výběru. Žádné simulace se kvůli tomu neopakovaly.

| Hranice | Potvrzené edice | Zápasy | Příděly bodů | Příkazy L5 | Revize po migraci |
| --- | ---: | ---: | ---: | ---: | ---: |
| W60 dokončena, W61 otevřena | 79 | 3 389 | 3 468 | 722 | 330 |
| S2 W2 otevřena | 80 | 3 396 | 3 476 | 730 | 336 |

* W60 má HEAD `gen2-saved-9eda92d624c35402b7da4d75dd796848` a kořen `2bf070444f3d015fa5ae869ef769e7f6ecdd343be04c5377e04c439e1640d5e1`. Jde o odlišnou historii od PLATINUM 080, i když počty příkazů a revizí souhlasí.
* Official otevřený ve W60 a tehdejší soupiska 914 profesionálů byly podkladem pro Race Best 15. Způsobilých bylo 3 432 příspěvků z 001–078. Zbývajících 36 z 079 vstoupilo až do W61. Dva různí vítězové 003 a 004 získali přímý postup, šest hráčů postoupilo podle Race, první dva v pořadí vybraného pole byli nasazeni. Nikdo neodstoupil, k nasazení náhradníka nedošlo.
* W60 zaznamenala veřejné oznámení. Počet příležitostí domácích hráčů v tomto konkrétním přechodu byl nulový. Pozitivní případ vlivu pořadatele proto z této historie nelze dovodit.
* Pozice 080 má ID `FAX-ACCEPT-WT-FINALS`. Sedm zápasů s 382 výměnami proběhlo ve slotech 2, 4 a 6. Jedinému vítězi náleží 1 800 bodů, finalistovi 1 100, dvěma semifinalistům 650 a čtyřem čtvrtfinalistům 350. Všech osm příspěvků v hodnotě 5 600 bylo publikováno pro S2 W1 a ověřeno i po restartu v S2 W2. Otisk výsledku je `78a80f78594610a2b766adbc371817d5650b3d8fe654a1d9d9eb05560c9a99d9`.
* `NativeCanonicalTournamentResult.winner_player_id` čte vítěze přesně z `topology.terminal_group_id`. `calendar_global_slot_service` ukládá hráče i příděly do lokálního potvrzení. Veřejný doklad nese otisky a částky, identitu vítěze z něj nelze přečíst. Původní SQLite se nezveřejňuje.
* S2 W2 má 1 000 hráčů, HEAD `gen2-saved-e83b69f28d685a6480f531ba85ef219a` a kořen `83f6dd771a44f23bc3eca9e6e71dcd4f8a2802af299002f231833e808826fda4`. Nezávislý replay od migrace prošel.

### Doložený konec průchodu

Python od výchozího `saved-revision-11974f2b2c6f57e4ab9a1cc3724728df` přehrál všech **730 příkazů a 336 revizí** L5 bez kotvy a se stejnou konečnou identitou. W1 pokrývá oddělená dvojí reprodukce od založení. Pro W2–W5 běžel volitelný nativní zapisovač v režimu kontroly proti Pythonu, do W60 v režimu on. W61, přechod sezony, pokračování i replay použily Python. Audit od spuštění kroku po výpis výsledku včetně kontrol trval 2 259,496 s. Krok výběru a uložení Finals včetně restartu, opakovaných náhledů, negativních kontrol a zápisu trval 125,770 s. Tento čas nelze srovnávat se studeným GET Adminu.

* Závěrečná lokální SQLite měla **575 021 056 B**. `PRAGMA integrity_check` vrátilo `ok`. Uložený otisk fyzického souboru je `0d85b49fb5c846e9623b9bc99819935aaed454724041e9eba6c948665a130e84`.
* Závěrečný archiv dokladů [16757562164](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275884700/artifacts/16757562164) má SHA-256 `ac00b6bfee73408c744b7f5533972181169c67ea9fefe9bb60cfbb076b1ee687`. Obsahuje záznam o otisku databáze. Samotný soubor zůstal na pracovním stroji.
* [Finální čtecí kontrola](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49300873850/job/151692521973) na `e27593fd15f58bc55095d0bfd8227f73d7226527` prošla včetně porovnání původních nativních vstupů, všech 80 edic, konečného indexu revizí a dokladu replaye. Z archivu bez databáze nelze nezávisle přepočítat SHA-256 fyzického souboru.

Větev proto dokládá skutečný technický průchod novou historií FAX v5. Zůstává oddělená od rozhodnutí o akceptaci, případné změně produkčního kontraktu nebo vydání.

### Počty po edicích a vítěz

[Druhá kontrola](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49293921208/job/151668195630) na `1b5d11287d947a74e8260934fe05bdaf3c5f2660` ověřila každý řádek 001–079 samostatně proti uloženému přehledu, dále potvrzené Finals a shodu celého indexu v Gitu.

| Edice | Počet | Zápasů na edici | Přídělů na edici |
| --- | ---: | ---: | ---: |
| Liché 001–079 | 40 | 35 | 36 |
| Sudé 002–078 | 39 | 51 | 52 |
| Finals 080 | 1 | 7 | 8 |

Pro soukromou kontrolu nad již existující kopií databáze S2 W2 slouží `PYTHONPATH=src:. python tools/check_phase5_fax_finish.py /cesta/phase5.db --show-player-id`. Spusť ji na předávací větvi se soubory v tomto adresáři. Zdroj otevírá pouze ke čtení a pracuje s dočasnou kopií. Kontroluje celý řetězec revizí, příkazy, oba přímé postupy, výběr, los, vítěze skutečného terminálního uzlu a jeho 1 800 bodů v S2. Bez volby `--show-player-id` se identita nevypisuje. Nehraje žádný zápas.

Tento dodatečný nástroj má ověřenou strukturu skutečného řetězce a izolované kontroly odmítnutí chybného vítěze, hráče mimo pole, částky a publikace. Neměl přístup k původní dočasné databázi, takže se jím konkrétní ID vítěze v tomto běhu neověřilo. V souhrnu zůstává pouze doložený výsledek.

## Nezávislé založení stejné historie

[Párová kontrola](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49280926780/job/151623249442) na `d97f485e4b9b8d580a5b6f14fc5bf9a2f6cbbf85` porovnala dvě založení od nuly, doložená archivy 16746821194 a 16748444432. Shodují se všechny vydané identity, 23 nativních Saved revizí, jejich jednotlivé otisky uložených payloadů, souhrny všech deseti kroků, Tour, Official W2 a kořen migrace `e9a639e96f345c68342be88a8cd9578d54e6f59e067ccf6d3171f9556fe32014`. Shoda zachovává identitu vstupu včetně Runu, Branch a Saved. O zakládání s jinou identitou a původním archivu nic dalšího nedokazuje.

Binární otisky obou nativních SQLite se liší. V JSON jsou uvedeny samostatně podle ID archivů. Ani po této shodě nelze pro znovuvytvořenou SQLite tvrdit fyzickou totožnost s první pracovní kopií.

## Trvalý seznam vstupů a identit

[Ověřené identity](fax_finals_identities.json) zachovávají v Gitu všechny generované nativní identifikátory v pořadí vystavení, všech 23 otisků Saved, zdrojové soubory s otisky i chronologii následujících kořenů. První řádek L5 obsahuje migraci. Celkový počet dalších revizí je počet řádků snížený o jednu. Index je úplný do S2 W2. Otisk příkazů se počítá z posloupnosti jejich 64znakových otisků v pořadí uložení bez oddělovače v ASCII.

První [kontrola celé posloupnosti do W13](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49283201870/job/151631048252) na `f628019d240bd893554f29a043df08dced3f56f0` ověřila archiv 16748049719. Na začátku W14 existuje od migrace 68 revizí a 148 příkazů. Tato dílčí kontrola předcházela dokončení celé historie. K porovnání s archivem stejné délky lze použít `--expect-index docs/diagnostics/gen2_phase5/fax_finals_identities.json`.

## Vstupy a návaznost

* Nativní v87 používá seed 200001, základ 1 000 hráčů, původní referenční svět, verzované testovací body, sedm historických oken, 11 předstartovních oznámení a výslovný plán #2084 pro pozici 080. Otisk kalendáře je `8e34ba0142a04cae97f702fab5d3da8dd0ffa1cbd092094bba153672678fbb51`. HTTP kontroly W1 zahrnují odmítnutí zastaralého náhledu i předčasné Race nebo kvalifikace, Save zdraví, losy, potvrzení 001 a 002 a otevření W2.
* Diagnostický skript `tools/phase5_fax_inputs.py` připíná identifikátory vždy jen v procesu daného kroku. Zapisuje původ, pořadové číslo od nuly, Run, Branch, výskyty vystavených ID a otisk každého původního payloadu. Vstup UUID5 zahrnuje stabilní označení této historie. Výrobní generátor ID a sportovní seed se nezměnily.
* Gen II zachovává Run a Branch. Každý následný Save používá pořadové číslo týdne od jedné a index od nuly. Ve W61 odpovídají indexy 0 až 4 postupně výběru, převzetí losu, odehrání, potvrzení a přechodu sezony. S2 W1 začíná indexem nula v absolutním týdnu 62. Pro každou revizi se eviduje ID, kořen a otisky příkazů.
* `inputs.json`, `verify.json`, `migration.json`, `through-*.json`, `after-*.json`, `seal.json` a `replay.json` jsou veřejné doklady bezpečné pro tuto fiktivní testovací historii. SQLite, zdrojový svět, osobní záznamy hráčů ani přístupové údaje do artefaktů nevstupují. Archivy mají životnost 30 dní. Reprodukce začíná založením Runu podle připnutého SHA a identity. Fyzický otisk databáze popisuje konkrétní kopii.

## Ověřovaná cesta k Finals

`fax_finals_notice.py` přidává oznámení do náhledu a veřejné události při přechodu W59→W60 pouze s ověřenou volitelnou šablonou. `runtime_l5.py` zachová tento přechod do konce W61. `fax_regular_entry.py` použije již známého pořadatele ve W60 pro Turn Pro. Žádné běžné přihlášky ani los se tím nevytvářejí.

`fax_finals_race.py` vyžaduje ve W61 týden staré oznámení a jeho uložený příkaz, shodný kořen a balík, Official W60 a tehdejší profesionální soupisku. Počítá úplné potvrzené příspěvky včetně těch mimo Official Best N. Vynechá 079, která poprvé vstupuje do W61. Přímé vítěze ověřuje proti skutečným finálovým uzlům 003 a 004. Existující sportovní autorita výběru deduplikuje vítěze a určuje nasazení podle Race. Pro tuto historii nikdo nezadal odstoupení. Náhradníci a kaskáda zůstávají samostatnými syntetickými kontrolami.

`fax_finals_entry.py` a `fax_finals_draw.py` používají existující úložiště Race, výběru, pole, formátu, vstupu losu, losu a topologie v izolované SQLite. Úplná komponenta je součástí uloženého dokladu W61 v L5. `saved_draw.py` a `native_canonical_draw_adoption.py` při převzetí po Save a restartu kontrolují návaznost na výběr i skutečné oznámení a přebírají rozpis pouze pro Main ve slotech 2, 4 a 6.

`tools/phase5_fax_chain.py` a `tools/phase5_fax_annual.py` vyžadují sedm skutečných zápasů MatchEngine, potvrzení, osm přídělů celkem 5 600 bodů, přechod sezony, publikaci všech těchto příspěvků a čisté otevření S2 W2. Pro druhou sezonu se nedoplňují turnaje. Produkční start a brány vydání jsou beze změny. Tato větev sama o sobě nedokládá obsluhu nových operací v HTTP Adminu a Vieweru.

## Reprodukce

Na izolovaném checkoutu výše uvedeného kódu použij příkazy z `.github/workflows/phase5-fax-full.yml`. Python 3.11.16, uzamčené linuxové závislosti s kontrolou otisků, nový soukromý adresář `RUNNER_TEMP`, `GITHUB_SHA` nastavené na ověřovaný commit, `PYTHONPATH=src:.`, `PYTHONHASHSEED=0`, `BETA_ENGINE_MATCH_WORKERS=0`. Nech zapnuté aserce. Pro každý krok spusť nový interpret se stejnou soukromou pracovní složkou.

1. Sestav a zkontroluj volitelný zapisovač pomocí `tools/build_gen2_canonical.py`.
2. Spusť `python -u tools/phase5_fax_inputs.py STAGE` postupně pro create, restart, history, check, validate, draw, native, joint, play a verify.
3. Spusť `python -u tools/phase5_fax_chain.py ACTION` nejprve pro migrate, pak pro 2 a 5 se `SQUASH_GEN2_CPP_CANONICAL=verify`, pak pro 13, 26, 39, 52, 59 a 60 s režimem on.
4. Stejným příkazem v režimu off spusť select, adopt, play, transition, continue, reopen a audit. Python replay začíná na skutečné migraci z W2 s `from_anchor=False`. W1 se reprodukuje samostatně přes nativní HTTP a kontroly Saved.
5. Ověřovač `tools/check_phase5_fax_manifest.py` přijímá cestu k archivu, jeho SHA-256 a SHA zdrojového kódu. `--tree DIRECTORY` ověří checkout, `--compare ZIP SHA256 COMMIT` přidá srovnání nativního vstupu. `--season` vyžaduje dokončený archiv auditu. Kontrola veřejných dokladů doplňuje sémantický replay.

## Samostatné kontroly

* [Syntetika a regrese](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49274903201/job/151602405204) na `bcd40ff421d49b438dae2f16d481c5d8f2fc94f5` prošla 108 stávajícími kontrolami a čtyřmi cílenými případy. Zahrnuje opakované sestavení autorit a odmítnutí změn Race, kvalifikace a veřejného oznámení i chybějícího přechodu. Příklady se spouštějí v oddělené pracovní kopii.
* [První zkouška vstupu](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49273402885/job/151597227317) na `b86e9b69d12bbc7db335913694a0ec272a1da66d` ověřila a migrovala otevřenou W2 po 23 nativních revizích. W1 vykázala 86 zápasů, 88 přídělů a 19 534 bodů. Běh skončil před prvním příkazem W2. Archiv 16746541470 má zavádějící označení W5 a obsahuje jen otevřenou W2. Pro párovou kontrolu je určen archiv 16746821194. První kontrolní skript očekával na interním rozhraní W2 seznam podle HTTP. Plný průchod kontroluje správný typ tuple.
* [Kontrolní W2 bez Finals](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49275328281/job/151603865554) na `231df5a0929de9a4daeb79d43d30c7324f3355b5` na vlastní ověřené kopii potvrdila 35 zápasů, 5 revizí a plný replay 11 příkazů bez kotvy. Výsledky historií s odlišnými identitami neposuzujeme jako shodné vstupy.
