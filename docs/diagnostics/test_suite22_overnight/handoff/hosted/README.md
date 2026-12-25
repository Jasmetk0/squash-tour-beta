# Běhy Actions na přesných revizích Test Suite 2.2

## Co lze doložit

Základem byl `buuk@642e209574408af660c8c44713e6e6133812aad9`. [Stav kontrol](scope.json) zachycuje postupné čtení od 15. prosince 2026 12:29:12 do 12:42:01 UTC. #2240 jsem ověřil znovu po skončení Fast CI. Větev buuk měla při obou čteních stejné SHA. Každý z 19 návrhů měl vlastní otevřený Draft, bez merge. Přesná data kontrol a štítky běhů jsou v [checks.jsonl](checks.jsonl).

| Zdroj | Doložený stav při odečtu |
| --- | --- |
| buuk | SonarCloud odmítl Security Rating C při požadavku A, kontrola 152032191759 |
| #2177 a #2191 | Otevřené, u každého 8 úspěšných a 6 přeskočených kontrol. Dokumentace byla čtena na příslušných pinech |
| #2189 | Draft. CodeScene odmítl změnu, kontrola 152036984323. Zůstává práce pro hlavní Work |
| #2194 | Draft na větvi Phase 6. Výsledky nelze přenést na buuk |
| #2190, #2193, #2195 | Drafty. Běhy Fast CI uspěly, samostatné těžké akceptace zde žádný úspěch nepřebírají |
| #2192 | Již začleněný před zahájením práce. CodeScene na původní hlavě selhal, kontrola 151979321000 |
| #2224 | Ruční průchod se skutečnou tisícovkou hráčů 49455216172 odhalil zastaralou URL. Následný 49458950730 na #2226 prošel. Původní výsledek je stále selhání |

## Cena a rozsah měření

Referenčních 23 úspěšných běhů #2192 z události pull_request obsahuje 90 vykonaných úloh. Nezávislý součet dává 43 699 s běhu, tedy 728,32 runner-minuty. Součet prodlev úloh je 8 803 s. Dynamická analýza CodeQL byla samostatná událost. Při započtení i této události by vyšlo 43 982 s. Skutečný ověřený checkout Fast CI byl `46ae97fa42324e0ea22ebc911b11b4aa1397a0a9`, rodiče `3a14d21fc6f19050176232073e4a7d1b07eeba3b` a `71b859334d787f19433ae9d0016e545d54909a3d`. Má stejný strom `53382478a6d29c74a7f6ad8339449f47194ab633` jako pozdější merge buuk. Oba commity jsou vedeny samostatně.

**Součet 19 tehdejších hlav Draftů** je velikost ověřovací práce, kterou je potřeba rozpočtovat zvlášť. Nezahrnuje starší verze týchž návrhů, zaniklé experimenty, souběžné projekty, vydání této dokumentace ani následné změny. U každé hlavy jsou zahrnuté dostupné běhy na daném SHA včetně neúspěšných. Ruční běh má vlastní účel. Stejná logika výpočtu u všech hlav vylučuje přeskočené úlohy.

| Událost | Běhy | Vykonané úlohy | Běh úloh v s | Runner-minuty | Prodlevy v s |
| --- | ---: | ---: | ---: | ---: | ---: |
| pull_request | 26 | 312 | 184 795 | 3 079,92 | 4 191 |
| workflow_dispatch | 27 | 60 | 34 017 | 566,95 | 808 |
| dynamic, CodeQL | 19 | 76 | 8 102 | 135,03 | 745 |

Čas úlohy je od started_at do completed_at. Prodleva je od vytvoření do startu a může zahrnovat plánování. Čas workflow je rozdíl mezi vytvořením a poslední aktualizací dokončeného běhu. Tyto hodnoty se kvůli paralelismu nesčítají na jednu časovou osu. Účtované minuty, zaokrouhlení nebo cena nejsou součástí výpočtu. U samostatných pytest měření je začátkem i koncem samotný pytest. Řádky [cost.jsonl](cost.jsonl) vážou všechny úlohy na hlavy, běhy a události. Pole jobs obsahuje v pořadí ID, název, stav, štítky runneru, vytvoření, start a dokončení. U primárního Fast záznamu je uveden také skutečný checkout z logu a jeho oba rodiče. Artefakty jsou uvedeny jako ID, název, SHA-256 podle GitHubu a velikost v bajtech. Metadata sama nedokládají obsah ZIP.

## Fast CI

U 15 hlav s backendovou maticí činil medián 20:36. Pod 20 minut se dostaly tři. Součet úloh těchto Fast CI byl 176 100 s. Každý jednotlivý backendový běh vykázal 13 shardů, nulový překryv a pět uzlů s výsledkem `skipped`. Přesná čísla testů jsou z ověření matice. Čtyři oddělené frontendové hlavy uvádějí dvě spuštění Vitestu. Jejich velikosti nelze prostě sečíst jako počet unikátních testů.

| PR | Fast CI | Elapsed | Úlohy s | Prodlevy s | Úspěšné testy |
| --- | --- | ---: | ---: | ---: | --- |
| [#2192](https://github.com/Jasmetk0/squash-tour-beta/pull/2192) | [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) | 25:13 | 12292 | 1906 | 5154 |
| [#2216](https://github.com/Jasmetk0/squash-tour-beta/pull/2216) | [49450566871](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49450566871) | 19:33 | 11130 | 30 | 5218 |
| [#2217](https://github.com/Jasmetk0/squash-tour-beta/pull/2217) | [49527207113](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49527207113) | 21:29 | 12412 | 35 | 5185 |
| [#2219](https://github.com/Jasmetk0/squash-tour-beta/pull/2219) | [49442781674](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49442781674) | 20:26 | 11120 | 39 | 5157 |
| [#2221](https://github.com/Jasmetk0/squash-tour-beta/pull/2221) | [49515659862](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49515659862) | 20:34 | 11460 | 31 | 5154 |
| [#2222](https://github.com/Jasmetk0/squash-tour-beta/pull/2222) | [49450993467](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49450993467) | 1:45 | 101 | 3 | 254 + 284 |
| [#2223](https://github.com/Jasmetk0/squash-tour-beta/pull/2223) | [49455899079](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49455899079) | 21:15 | 12088 | 40 | 5197 |
| [#2224](https://github.com/Jasmetk0/squash-tour-beta/pull/2224) | [49453045359](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49453045359) | 20:36 | 11523 | 29 | 5154 |
| [#2225](https://github.com/Jasmetk0/squash-tour-beta/pull/2225) | [49457937884](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49457937884) | 20:36 | 11827 | 37 | 5194 |
| [#2226](https://github.com/Jasmetk0/squash-tour-beta/pull/2226) | [49458941360](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49458941360) | 18:46 | 10825 | 35 | 5158 |
| [#2227](https://github.com/Jasmetk0/squash-tour-beta/pull/2227) | [49468875416](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49468875416) | 1:28 | 83 | 5 | 254 + 97 |
| [#2228](https://github.com/Jasmetk0/squash-tour-beta/pull/2228) | [49463350575](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49463350575) | 1:42 | 97 | 4 | 254 + 8 |
| [#2229](https://github.com/Jasmetk0/squash-tour-beta/pull/2229) | [49493280865](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49493280865) | 31:49 | 12113 | 3211 | 5183 |
| [#2231](https://github.com/Jasmetk0/squash-tour-beta/pull/2231) | [49504639550](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504639550) | 22:00 | 12742 | 36 | 5310 |
| [#2235](https://github.com/Jasmetk0/squash-tour-beta/pull/2235) | [49504981647](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49504981647) | 21:35 | 12154 | 31 | 5154 |
| [#2236](https://github.com/Jasmetk0/squash-tour-beta/pull/2236) | [49526074781](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49526074781) | 20:13 | 11838 | 34 | 5157 |
| [#2237](https://github.com/Jasmetk0/squash-tour-beta/pull/2237) | [49528041296](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49528041296) | 1:31 | 86 | 4 | 254 + 25 |
| [#2238](https://github.com/Jasmetk0/squash-tour-beta/pull/2238) | [49532353891](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49532353891) | 21:11 | 11203 | 33 | 5163 |
| [#2239](https://github.com/Jasmetk0/squash-tour-beta/pull/2239) | [49533103009](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49533103009) | 19:52 | 11361 | 63 | 5327 |
| [#2240](https://github.com/Jasmetk0/squash-tour-beta/pull/2240) | [49538263588](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49538263588) | 22:24 | 12304 | 38 | 5251 |

Běhy na různých revizích používají různou skladbu práce, čekají různě dlouho a obsahují různý počet testů. Rozdíly nepředstavují párové měření účinku plánovače. Závěr o stabilním splnění cíle zatím učinit nelze.

## Ruční kontrola cesty operátora

[Všech osm workflow na #2240](hybrid.json) vykonalo skutečný prohlížeč, každé nad stejným `a5f3e2d693801917dbf110e984f18d53640f6b57`. Šest stávajících selektorů výslovně potvrdilo plný manuální rozsah. Zbylé dva scénáře žádné rozhodnutí tohoto selektoru nemají. Nikde se nepřeskočil krok. Doba všech osmi workflow od prvního vytvoření do posledního dokončení byla 497 s. Úlohy běžely dohromady 2 459 s a z nich příkazy pro prohlížeč 2 129 s. Ověřené jsou příkazy, skutečné SHA, stav a shoda otisku v logu nahrání s metadaty GitHubu. Obsah snímků z této shody neodvozuji.

## Native a Calendar

[#2238, skutečné ruční ověření](native.json) trvalo 992 s při 4 222 s běhu 12 úloh, tedy 70,37 runner-minuty. Jediný odpovídající filtr Ready byl na řádku 55 pro `tests/domain/test_calendar_season_closing.py`. Žádný příkaz si tento modul přímo nevyžádal. Běh byl spuštěný výslovně pro ověření. Tento údaj nepředstavuje automatickou útratu v Draftu. Samotné nepoužití názvu na příkazové řádce k bezpečnému omezení výběru nestačí.

Sedm přímo pozorovaných samostatných node ID se opakuje také v [kalendářové akceptaci #2239](calendar.json). Příslušné úlohy Native spotřebovaly 2 958 s. Šest srovnaných souborů má shodné bloby. Liší se ale SHA, příprava závislostí, GITHUB_EVENT_NAME a ověření okolo samotných testů. V obou W80 případech má Calendar ještě dva samostatné restarty. Skupina s 56 úspěšnými testy nevypsala v logu úplný seznam ID. Zmínky ve varováních jsou proto zapsané odděleně. Žádné převzetí výsledků ani úspora za tento překryv.

Kalendářová akceptace 49533103052 na `843939cf559a3d872ea14c2f8f7a35badec8c7af` dokončila všech 35 úloh za 1 238 s. Jejich doby běhu dávají 6 475 s. V logu každé jsem ověřil checkout, u každého nahrání také otisk proti GitHubu. Lokálně souhlasily bajty a SHA-256 u 32 ZIP. Tři nadlimitní soubory pro Windows, souhrn a prohlížeč W80 mají ověřené záznamy a metadata. Oba vypsané závěrečné JSON reporty se shodují v hodnotách. Všech 31 komponent se shoduje v pozorováních se závěrečným reportem. U 27 pytest komponent je doloženo 140 různých uzlů. Samostatný prohlížeč W80 použil 1 000 hráčů a skončil v týdnu 6. Všech 80 týdnů v prohlížeči tím ověřeno není.

* Windows W30 vykázal úspěch sedmi kontrol včetně sportu a skutečného restartu. Celá windowsová vrstva zůstala blokovaná.
* Záznamy pracovníka W80 a finálního rozšíření W80 dokládají dvakrát 15 a dvakrát 17 HTTP rolí v samostatných procesech po pytestu.
* **Stav celé vrstvy je neúspěšný.** 14 kontrol je splněných, 9 čeká, 7 je blokovaných a jedna selhala. Release nebyl schválený. Stav úlohy označuje dokončení sběru důkazů.

### Reprodukce pro hlavní Work

Diagnostika skutečného generického HTTP importu používá syntetický W61 s počátkem 1 a událostmi v týdnech 10 a 58. Nejde o referenční FAX. Nad cílovým W52 volá Preview a Confirm na `/admin/runs/{run}/branches/{branch}/packages/source-calendar/2000-2001` a provede explicitní Save. Bez výběru entit se po obnovení aplikace nad SQLite zachoval i týden 58. Při explicitním výběru metadat a W10 zůstala pouze událost W10. Oba případy měly HTTP 200, 200 a 201 a původní řádky zůstaly beze změny. Obnovení spustilo nové vlákno serveru a novou aplikaci ve stejném procesu.

Všech 14 souborů dokazujících vstup diagnostiky se na #2239 shoduje s buuk. Na čisté kopii spusť v Bash se stejnými závislostmi `PYTHONPATH=src:. python -m tools.probe_calendar_import_gap --expected-sha 843939cf559a3d872ea14c2f8f7a35badec8c7af --output "$(mktemp -d)/probe"`. Stav chování čti z acceptance_status. Konkrétní místa jsou [router L809–869](https://github.com/Jasmetk0/squash-tour-beta/blob/843939cf559a3d872ea14c2f8f7a35badec8c7af/src/beta_engine/api/routers/admin_run_packages.py#L809-L869), zpracování výběru v [RunPackageService](https://github.com/Jasmetk0/squash-tour-beta/blob/843939cf559a3d872ea14c2f8f7a35badec8c7af/src/beta_engine/application/run_package_service.py#L399-L429) a [vyhodnocení důkazů](https://github.com/Jasmetk0/squash-tour-beta/blob/843939cf559a3d872ea14c2f8f7a35badec8c7af/tools/release_calendar_import_diagnostic.py#L300-L337). Očekávanou reakci na nevyřešenou událost v cílovém kalendáři musí potvrdit vlastník runtime. Změny sportovních pravidel a automatický přepočet týdnů zůstaly mimo tuto úpravu.

## Vstupy závislostí

[Statická kontrola 60 YAML](locks.json) sleduje přímo uvedené soubory .lock.txt v úlohách a jejich použití přes hodnoty matrix.lock. Ve 26 workflow našla 33 dvojic workflow a locku. Sedm dvojic má doslovný trigger, u jedné nemá workflow pro PR omezení cest a jedna je mimo PR. Zbývajících 24 dvojic v 18 workflow nemá trigger jen pro tento lock. Z toho je 15 pro Fast Linux, sedm pro Windows a dvě pro browser. U Gen II hybrid platformy je pokrytý ARM64, chybí obě další platformy. #2221 se samostatně věnuje vstupům interního Gen II. Vždy je nutné rozlišit aktivní runtime, nástroje čtoucí jiný checkout a historický benchmark. Nevyvodil jsem z těchto počtů plošnou změnu politiky.

## Přepočet bez připojení

V tomto adresáři spusť `node verify.mjs`. Kontroluje návaznost zdrojových revizí, výpočet časů, oddělení událostí, identity úloh, výsledky matic, metadata artefaktů a hranice přenosu důkazů. Součástí je 54 negativních kontrol pouze nad kopií dat v paměti. Nepřipojuje se ke GitHubu a nepotvrzuje pravost původních odpovědí služby. Surové databáze, dokumenty hráčů ani adresy s přístupovými tokeny se nezveřejňují.

## Kontrola všech shardů ze stažených archivů

U 16 backendových běhů včetně #2192 mám [přepočet z původních ZIPů](fast-replay.json.gz). Jeho vstupy jsou 16 kolekcí, 208 shardů a 16 výsledkových map. Všech 240 ZIPů odpovídalo délkou a SHA-256 metadatům. K plnému opakování je třeba stáhnout původní archivy, dokud jsou dostupné, do `ADRESÁŘ/RUN_ID/NÁZEV_ARTEFAKTU.zip` podle [cost.jsonl](cost.jsonl). V tomto adresáři pak `python -B -O read_fast.py ADRESÁŘ` ověří každý bajt vstupního ZIPu proti otisku, přečte JSON v paměti, ověří fáze a porovná zrekonstruovanou telemetrii s přiloženou. Offline `node verify.mjs` kontroluje uložené důkazy bez původních ZIPů a bez kontaktování GitHubu.

* Katalog má 5 811 různých identit. Všech 5 159 z #2192 je v každé z 15 nových kolekcí. Dalších 652 identit leží vždy v jediném z těchto návrhů. Součet neznamená, že všech 5 811 už proběhlo společně na jediném SHA. Výsledek `skipped` není úspěch a stejný název sám nepotvrzuje ekvivalenci ověřovaného chování.
* V každé sadě je přesně 13 disjunktních shardů. Pořadí reportovaných fází v shardu odpovídá jeho vlastnímu výběru. Sjednocená mapa výsledků odpovídá souboru `results.json` a jeho SHA-256 z primárního logu. Ve všech 16 případech se objevilo 17 dalších úspěšných pozorování `subtest`, celkem 272. Nejsou přičítána jako nové node ID.
* Záznam `nodes` odkazuje nulovými indexy do společného `catalog`. První číslo v `shards[].cases` je index v `nodes` téhož běhu. Další hodnoty odpovídají sekundám setup, call a teardown. Chybějící call je `null`. Odkazy v `subtests` míří do vlastního seznamu `cases`. Důvody přeskočení v `skips` jsou doloženy přímo jen v telemetrii v2 na #2223. U v1 zůstává toto pole `null`.
* V patnácti nových bězích je 78 037 pozorování, 77 962 prošlo a 75 bylo přeskočeno. Stejná čtveřice testů potřebuje omezený svazek a pátý test Windows junction. Výpisy logů a fáze potvrzují jejich totožnost včetně #2192. U v1 je důvod odvozený z kódu fixture a podmínky platformy. Jejich úspěšný průchod v tomto prostředí z výsledků nelze dovodit.
* Součet časů všech 195 nových procesů shardů je 167 499,143 s. Z toho samotná kolekce uvnitř shardů 5 730,670 s. Dále 11 877,355 s setup, 149 378,777 s call a 68,684 s teardown. Patnáct samostatných auditů kolekce mělo celkem 430,059 s v procesech pytestu. Tyto časy už jsou součástí runtime příslušných úloh. Nepřičítám je k němu podruhé.

## Nezávislé čtení

[Kontrola na původním dokumentačním pinu](independent.json) obsahuje mapu kontrolních otisků a odkazy na 132 přímo přečtených logů shardů, z toho 47 s přeskočením, a všech 16 primárních logů. V původní formulaci omezující každý název kontroly na jediný běh byla chyba. Použil jsem odpověď Checks API na konkrétní SHA, kde se mohou opakovat i názvy z různých běhů. Nové ověření páruje každou úlohu podle ID a běhu. Ze 648 checků na těchto 19 Draftech bylo 504 úspěšných, jeden neúspěšný a 143 přeskočených. Poslední číslo obsahuje 64 checků v 35 plně přeskočených workflow a 79 ve 26 vykonaných workflow z události PR. Je oddělené od přeskočených uzlů pytestu.

Nová verze [ověřovače](crosscheck.mjs) váže nezměněných šest původních datových souborů na nezávislé Git bloby, výsledky Fast CI na druhé čtení i na data ZIPů, stav oprávnění k vydání na obě rozhodnutí a každý z obou případů importu na skutečnou uloženou množinu týdnů. Kontroluje i dvě různé identity procesů a všechny použité HTTP role v obou W80. [Podrobné ověření Calendar](../calendar/README.md) uvádí i neúspěšné lokální pokusy. Tato kontrola konzistence spoléhá na správný původ předaných souborů. Sama nevydává potvrzení původu od GitHubu.
