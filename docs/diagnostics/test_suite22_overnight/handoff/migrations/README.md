# Dvě uzavřené sezony, uložená historie a obnovení

## Doporučení pro Radima

Ponechat samostatné spuštění W52, W61 a W80 pro Saved v2. Scénář používá původní Gen I, formát `saved_v2.rope.1`, skutečné příkazy nad SQLite a dva další zápisy po obnově. Ani parity na L5, ani samostatný dlouhý běh „Native readers“ tyto kontrakty nenahrazují. Rozsah spouštění zůstal stejný. Změnu pomocné databáze v #2192 nebylo možné izolovat od ostatních změn téhož PR.

[#2225](https://github.com/Jasmetk0/squash-tour-beta/pull/2225) obsahuje celou historii [#2193](https://github.com/Jasmetk0/squash-tour-beta/pull/2193) včetně kontroly první odpovědi po Save. Doporučuji posoudit pouze výslednou variantu #2225. Zkrácená varianta vypouští tři nezávislé příležitosti odhalit ztrátu příznaku Saved, nesprávný týden a cizí HEAD před příštím příkazem. Důkaz na reálném W5, případy souběžného zápisu a odmítnutí zastaralého příkazu s HTTP 409 uvádí [konkrétní revize testů](https://github.com/Jasmetk0/squash-tour-beta/blob/82fc29ce2487251a5c9adc6ac8fb6e2cb2b70639/docs/diagnostics/test_suite22_overnight/postsave/README.md). U W6 jsou modelované počty čtení Inspect 107 → 83 → 107, u W52 pak 475 → 267 → 475. Krátkou úsporu 3,81 % proto do návrhu nezapočítávám.

[#2195](https://github.com/Jasmetk0/squash-tour-beta/pull/2195) mění produkční kopírování. Níže jsou tři dlouhé průchody nad jeho vlastním zdrojovým stromem. Jejich pozitivní výsledek má jinou důkazní hodnotu než budoucí spuštění nad skutečnou kombinací změn. Posouzení produkčního kódu a jeho další vývoj patří hlavnímu Workovi.

## Samostatné ruční akceptace #2225

Hlava i skutečný checkout každé úlohy byly `82fc29ce2487251a5c9adc6ac8fb6e2cb2b70639`. Obě akceptace proběhly přes workflow_dispatch. Časy jsou v sekundách. Součet běhu úloh vychází z jejich vlastních časových razítek. Doba workflow zahrnuje paralelní běh, plánování a dokončení. Součet prodlev od vytvoření do startu jednotlivých úloh nelze jednoduše přičíst k době workflow. Účtované minuty nemám.

| Akceptace | Úlohy | Workflow | Běh úloh | Prodlevy | Runner-minuty |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Saved v2, 49457963992](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457963992) | 3/3 | 3 130 | 7 189 | 8 | 119,82 |
| [Native readers, 49463499385](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49463499385) | 21/21 | 5 533 | 16 100 | 52 | 268,33 |

| Šířka | Saved v2 úloha | Saved v2 pytest | Revize po obnově a Save | Native úloha | Native pytest |
| --- | ---: | ---: | ---: | ---: | ---: |
| W52 | 1 791 | 1 767,99 | 129 | 2 454 | 2 437,02 |
| W61 | 2 272 | 2 246,90 | 147 | 4 348 | 4 323,64 |
| W80 | 3 126 | 3 098,57 | 185 | 5 529 | 5 512,48 |

[Saved v2](hosted-49457963992.json) a [Native](hosted-49463499385.json) uvádějí ID, verze prostředí, testy a časy každé úlohy. Druhý soubor zahrnuje také 14 API a čtyři prohlížečové úlohy. Rozdíl přibližně 25,90 runner-minuty mezi Saved v2 a #2192 je pozorování dvou různých běhů. Nelze ho připsat úpravě kódu.

## Lokální průchody

Piny #2193 `4acf9c70b3b65f9cc916b7a31c79a8665c822e95`, #2195 `174781d2baf9b674802393a8b3c27f4b661f887f`, mezikrok `2c31d7402803fee37b1592eb7e912b90b9ef3262` a konečný #2225 výše jsou evidované samostatně. Každý průchod používá vlastní syntetická data. Všechny výsledky v tabulce patří uzlu `tests/api/test_saved_v2_long_seasons.py::test_saved_v2_two_closed_seasons_save_restart_restore` s příslušným parametrem. Linux, CPython 3.11.16, SQLite 3.53.1, pytest 9.2.0 a uzamčené závislosti Fast CI. Zátěž sdíleného stroje a identifikátory vstupů se lišily, takže tabulka neslouží jako párové srovnání výkonu.

| Pin a šířka | Pytest s | Celkem s | CPU s | Max RSS KiB | Revize | Obsahové uzly |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| #2193 W52 | 3362,07 | 3366,566 | 2769,941 | 1781404 | 127 → 129 | 4720 → 4748 |
| #2193 W61 | 4168,09 | 4174,258 | 3359,997 | 1889916 | 145 → 147 | 5345 → 5373 |
| #2193 W80 **timeout Restore** | 8098,00 | 8102,533 | 5020,067 | 2292580 | 183 před | 6241 před |
| #2193 W80 nový celý běh | 6096,01 | 6100,424 | 5164,400 | 2615724 | 183 → 185 | 6247 → 6275 |
| #2195 W52 | 5562,20 | 5569,035 | 3249,027 | 1878012 | 127 → 129 | 4700 → 4728 |
| #2195 W61 | 7371,65 | 7377,367 | 4335,222 | 2168124 | 145 → 147 | 5336 → 5364 |
| #2195 W80 | 6970,83 | 6974,548 | 5833,955 | 2484260 | 183 → 185 | 6259 → 6287 |
| Mezikrok W6 | 735,13 | 739,078 | 589,928 | 1072192 | 35 → 37 | 2473 → 2496 |
| #2225 W6 | 818,63 | 823,186 | 656,992 | 1128396 | 35 → 37 | 2472 → 2495 |

U neúspěšného W80 se v novém procesu při volání Restore vyčerpal limit 120 s. Kontrolní opakování pouze poslední části nad kopií stejného vstupu prošlo za 422,584 s, CPU 338,924 s, špička 2165660 KiB, 183 → 185 revizí a 6241 → 6269 uzlů. Původní pokus zůstává červený. Při W52 na #2195 se po uzavření konzole znovu načetly souhrny SQLite. Pytest i prostředky byly zaznamenané předtím. Dvě dřívější přerušená spuštění a dvě neprovedená kvůli uzavření výstupu jsou vedena [odděleně](local.json). Při výpočtu CPU se sčítá uživatelský a systémový čas, RSS je maximum procesu, nikoli součet. Soubor uvádí také I/O čítače, kontrolní součty logů, piny, stromy a afinity.

Pro zopakování jednoho uzlu použij čistý checkout příslušného SHA, stejné uzamčené závislosti a nový adresář. Například pro W80

~~~sh
scratch="$(mktemp -d)"
PYTHONPATH=src:.:tests/api TMPDIR="$scratch" SAVED_V2_RESTORE_FIXTURE_DIR="$scratch/restore" \
  python -m pytest -vv -s --maxfail=1 --durations=10 \
  'tests/api/test_saved_v2_long_seasons.py::test_saved_v2_two_closed_seasons_save_restart_restore[w80]'
~~~

## Co skutečně odhalí kontrola historie

* [Obnova](restore.json) eviduje u osmi průchodů a jedné opakované závěrečné části celý původní prefix a dva nové zápisy. Každá sada zahrnuje osm poruch. SQLite sama odmítla zápis i odstranění uzlu. Dvě samostatné poškozené projekce tří tabulek ověřují i Python kontroly bez vypnutí triggerů. U šesti měření z mezikroku se nad shodnými dvojicemi souborů zopakovaly kontroly konečným kódem. Opakování readbacku nedává starému průchodu status spuštění na nové revizi.
* [Archiv po prodloužení před Restore](archive.json.gz) vychází z pěti skutečných GET nad kopií každého z osmi vstupů. Poruchy vznikly až v paměti při odděleném přehrání odpovědí. Každý čistý výstup měl shodný normalizovaný otisk napříč čtyřmi verzemi. Stejnou sadu 54 zásahů postupně odhalilo 6, 23, 28 a 54 kontrol z 54 na každém vstupu. Jde o 54 druhů poruch. Další případy z předchozího auditu 163 poruch se částečně překrývají.
* [Dva nově připojené záznamy](appended.json) ukazují hranici kontroly prefixu. Obě W6 databáze přijaly strukturální kontrolou i změněný hash Restore, popis Save a změněnou referenci Restore. Skutečné ověření repozitáře je odmítlo. Studený požadavek při všech třech změnách na obou vstupech vrátil 409, zdravé vstupy 200. Každý záznam uvádí vlastní pin čtečky. Identitu ani integritu nových dat nelze odvodit jen z předchozí historie. Zachovat i testy skutečného čtení a porušené historie.

`python verify.py` v tomto adresáři přepočítá počty, zkontroluje vazby mezi zaznamenanými SHA, vstupy, úlohami, negativními i čistými případy. Živý produkt ani SQLite znovu nespouští. Databáze, archivy kariér a skutečná těla odpovědí zůstávají mimo Git.
