# W · Windows a Gen II · #2485 · HOLD

Rozhodnutí o zapnutí profilu, integraci a běhu Actions má Radim. Windows, MSVC,
ARM a fyzický stroj s 8 GiB zůstávají bez místního výsledku. Záznamy a přesný
finální SHA patří do [#2485](https://github.com/Jasmetk0/squash-tour-beta/issues/2485).
Spouštět pouze na vyhrazeném stroji s volnými porty 8000 a 5173. Cizí procesy
neukončovat. Použít oddělené pracovní adresáře, venv a dočasná syntetická data.

Pozdější stav: kód této větve prošel 30. 12. 2026 na Windows Server 2022 s MSVC
([CP-008](https://github.com/Jasmetk0/squash-tour-beta/issues/2485#issuecomment-8229288705)).
Věty níže, že důkaz z Windows chybí, popisují dobu před ním. Fyzický stroj s 8 GiB zůstává neověřený.

## Verze a význam srovnání

| Označení | Git | Rozsah |
|---|---|---|
| B | `a67574fa6f28b89820ff3126b68d9f07d05cae7f` | původní kontrola, sonda před přiřazením Jobu |
| B1 | `ecdf78ffa25f32352c27218dd91f1fd3f3369db0` | základ W po #2487, shodný strom s `c9249d2d4c191cadf1b2bb48a5d7fe677fea175b` |
| W | čistý commit na `review/phase2-W-windows` nad B1 | desktop, diagnostika a testy |
| C | `299e0c95a19fd0d880d11d59741690e692914381` | samostatně sestavit pro srovnání a MSVC |
| C3 | **tree** `47da72b900a4c6334709363ce8fe88e6a0d591fe` | samostatná skladba z B podle [CP-030](https://github.com/Jasmetk0/squash-tour-beta/issues/2480#issuecomment-8225523737) |

B1 opravuje uvolnění opuštěné kariéry. C3 už obsahuje tuto opravu i F/M.
Nepřidávat je podruhé. C3 nelze určit pomocí pohyblivého HEAD Claudea.
Před použitím dalších sestav ověřit `git rev-parse 'HEAD^{tree}'`.
Na C a C3 byly shodné C++ zdroje, hlavičky, builder a níže uvedené čtyři
moduly testů aritmetiky. Výsledek C proto pomůže vyhodnotit přenositelnost
aritmetiky, ale akceptace celé C3 vyžaduje samostatný běh. Test CP-012 na W
chybí. W nemění runtime, API, formáty ani CI.

W přebírá desktopovou část #2450/#2452 do `ddef1656a8eec9f40f6f92fd4c12d3fe6c6cc781`.
Při spuštění Gen II rozhodne CLI, jinak neprázdné SQUASH_GEN2_PROFILE, pak
jen zmrazený win32 zvolí fast. Zdroj i ostatní systémy ponechají výběr enginu.
Návrat k referenci v balíku je `Spustit_Squash_Engine_Gen2.bat --profile off`.
Off zachová jednotlivé volby včetně výslovného ověření. NATIVE=0 je jiná volba.
Fast-verify a jednotlivé nativní verify musí bez použitelného modulu skončit
před otevřením Adminu. Každý start dokládá efektivní přepínače, stav modulu
a vlastní READY. Odchylky vyhodnotit odděleně od čistého profilu.

## Výsledek jediného schváleného běhu CP-005

[Běh 52797603050](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52797603050)
na Windows Server 2022 skončil po 93 s chybou. Souhlas je vyčerpán. Podrobnosti
v [CP-006](https://github.com/Jasmetk0/squash-tour-beta/issues/2485#issuecomment-8228399889).
Na B i W `dd7d5f4d3a9b53c4e9c68b10d96caa3f5ed2810f` chyběl v Jobu živý
potomek vytvořený před přiřazením rodiče. B 1 xfailed, W 10 passed, 1 failed,
1 xfailed. Vnoření s UILIMIT_HANDLES uspělo navzdory předpokladu testu.
Desktop, MSVC, balení a aritmetika C se na Windows nespustily. Řídicí
workflow byl obnoven v `159fbe8ef5c9fa8c83944104bc7b7622858e6ba2`.
Každý další běh vyžaduje nové SHA, kontrolu triggerů a nový souhlas.
Pro výpis vlastností OS, CPU, pagefile, disků a cl.exe každý výstup
serializovat zvlášť přes ConvertTo-Json. Společná tabulka skryla část hodnot.

## Lokální oprava pro budoucí ověření na Windows

- Měřený EXE i cmd pro dávku startují přes Popen s CREATE_SUSPENDED.
  Popen předá stdin a log, původní handle vlákna sám uzavře. Před obnovením
  se vytvoří vlastní Job s kill-on-close, přiřadí se root a spustí se watcher.
  Tool Help musí nalézt právě jedno vlákno daného procesu. Na otevřeném
  handlu se ověří vlastník, původní handle procesu musí být živý a proces
  musí být v seznamu Jobu i v IsProcessInJob. ResumeThread musí vrátit 1.
  Snapshot i handle vlákna se uzavřou. Při chybě ukončit vlastní proces
  nebo Job, vyčkat na root a zavřít stdin. Bez opakování a bez breakaway.
- První vzorek až po obnovení. Na READY se vyžaduje živý vzorek PID
  ohlášeného serverem, včetně startu za cmd. Pozdní připojení slouží
  pouze jako záporná kontrola s označením INCOMPLETE. Na W musí v nové
  sondě být všichni tři živí členové a po exit 37 čtyři celkem, tři živí.
  Při zavření nesmí zůstat nikdo. Dávka ověřuje i stdin, společný log a exit.
- Při vnoření se připouští pouze odmítnutí s chybou 5 bez členství nebo
  úspěch s prokázaným členstvím ve vnitřním Jobu. V obou případech ověřit
  vnější členství a zachování příznaku UI. Účinnost UI tím nelze prokázat.
  Odmítnutí bez práv se dál vyžaduje. Tato oprava dosud nemá důkaz z Windows.

## Rozsah CP-005 pro reprodukci po novém schválení PO

Jeden ruční běh, jediné `windows-2022` x64, nejvýše 60 minut, bez opakování,
jen `contents: read`. Žádný PR, release, ZIP balíku, osobní kariéra, celá
sezóna, benchmark ani matice OS. Při změně SHA nejprve znovu prověřit delta.
Stávající výchozí dispatch `windows-preview.yml` by přidal browser, FAX,
publikaci ZIPu a explicitní hodnoty HISTORY_ON_DEMAND i SAVED_READER.
Tím by se ztratil čistý výchozí start. **Nespouštět jej pro tento účel.**
Původní patch CP-005 odkazuje na staré W a nesmí se použít pro ověření opravy.
Nový režim musí číst zdroje W podle přesného SHA i při odlišném SHA řídicího YAML.

1. Zaznamenat ID běhu, revize a stromy, runner image, systém, CPU, paměť,
   pagefile, disk, cestu a verzi cl.exe, CPython 3.12 x64 a Node 22. Bez
   CL, _CL_, PYTHONOPTIMIZE, SQUASH_GEN2_*, G2_*, TEST_RNG_V3_* a neověřených
   voleb. V každém adresáři použít čisté prostředí. Závislosti jen z
   `.github/requirements/windows-preview-win-amd64.lock.txt` s
   `--only-binary=:all: --require-hashes`. Ověřit `pip check`.
2. Na B spustit jen `test_post_launch_membership` ze souboru testu W s
   původním procesním kódem B. Na W spustit celou sondu. Uchovat stdout a
   stav každé kontroly. XFAIL zde znamená prokázaného chybějícího potomka,
   tedy **HOLD** i při exit 0. Selhání kontrol, skip nebo nevysvětlená chyba
   hostitelského Jobu znamenají neúplný důkaz. Neobcházet omezení hostitele.
3. Na W před sestavením ověřit desktop, zálohy, konfiguraci a bezpečnostní
   hranice. Sestavit nativní modul pomocí MSVC C++17 a ověřit `--check`.
   Spustit profily, test nativního modulu, uvolnění kariéry, Viewer a přenos
   HTTP. Vytvořit nový frontend, pak balík. Ověřit přesný source_commit a
   použít povinně uzel `[packaged]` v samostatném procesu. Bez balíku musí
   výběr uzlu selhat.
4. Na připnuté C zvlášť sestavit nativní modul MSVC bez _BitInt, ověřit
   načtení, přesnou aritmetiku, hranice typu long, zaokrouhlení, sériové
   hodnoty a RNG. Zaznamenat hash modulu pro každou verzi. Nepřenášet binárky.
5. Uložit krátké výsledky, počty, exit a redigované diagnostiky. Žádné
   databáze, prostředí, klíče, autentizační hlavičky ani distribuovatelný balík.
   Jakýkoli rozdíl či chybějící důkaz zastavuje přijetí. Zelený běh
   neopravňuje aktivaci a nedokládá fyzickou kapacitu stroje.

### Cílené příkazy v PowerShell 7.4+

Každý blok začíná v kořeni příslušné čisté verze ve vlastním venv s ověřeným
lockem. Každý návratový kód kontrolovat, nepoužívat Python s optimalizací.

~~~powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$env:PYTHONPATH = "src;."
$env:PYTHONUTF8 = "1"
$env:GITHUB_EVENT_NAME = "windows_preview_acceptance"
python -m tools.desktop.check_build_dependencies
python -m pytest -o addopts= -s -ra tools/tests/test_desktop_process_tree.py
python -m pytest -o addopts= -q -ra tools/tests/test_desktop_preview.py tools/tests/test_desktop_backup.py tools/tests/test_desktop_preview_config.py tests/application/test_codeql_security_boundaries.py
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
python -m pytest -o addopts= -q -ra tests/experiment_gen2/test_native_module.py tests/experiment_gen2/test_performance_profile.py tests/api/test_gen2_managed_released_career.py tests/api/test_gen2_managed_viewer_entries.py::test_managed_viewer_players_exact_saved_roster tests/api/test_gen2_managed_portable_archive_api.py::test_managed_admin_http_full_export_destroy_source_cold_import_and_continue
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python -m tools.desktop.build_preview
$env:SQUASH_PREVIEW_PACKAGE = (Resolve-Path dist/SquashEnginePreview).Path
python -m pytest -o addopts= -s -ra 'tools/tests/test_desktop_preview.py::test_gen2_desktop_recovers_two_runs_and_replays_every_branch[packaged]'
Remove-Item Env:SQUASH_PREVIEW_PACKAGE
~~~

Samostatně na C ze stejného runneru, po změně adresáře a venv:

~~~powershell
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
python -m pytest -o addopts= -q -ra tests/experiment_gen2/test_gen2_native_sport_math.py tests/experiment_gen2/test_gen2_match_rounding.py tests/experiment_gen2/test_gen2_match_rng.py tests/experiment_gen2/test_gen2_native_encoding.py
~~~

## Význam výsledků a další fyzická zkouška

- Scénář používá dva různé syntetické Runy. Po Save a dalším neuloženém
  kroku se proces ukončí, přenese se celý adresář včetně WAL do kopie
  stejného buildu a obnoví se Working Draft. Po Save, Restore a Fork se
  porovnají původní i druhá kariéra. V každé ze tří větví proběhne samostatný
  Replay bez kotvy nad zavřenou kopií. Původní soubory a otisky musí zůstat
  stejné. SQLite může na auditní kopii vytvořit SHM a prázdný WAL. Po
  řádném zastavení aplikace se vedle databází žádný žurnál nepřipouští.
  Cizí marker nepřepisovat. Mezi různými buildy použít podporovaný export/import.
- Pro Windows zopakovat na B, B1, W, C a případně ověřené C3 off/fast s
  nativním modulem a s NATIVE=0. Navíc ověřit čistý start W, CLI před env,
  neplatné hodnoty, chybějící a poškozený modul na kopiích a záporné verify.
  Staré `--fast-profile` v akceptaci FAX vybírá čisté fast a kontrolní off.
  Běžné `--profile` ponechává explicitní volby. Tyto volby se vylučují.
  Dlouhá akceptace FAX vyžaduje nativní modul na začátku a vlastní souhlas.
- Pro 8 GiB použít skutečné Windows na SSD, zdokumentovat fyzické moduly,
  velikost dostupné paměti, konfiguraci i využití pagefile, obraz OS,
  procesor, volné místo a vytížení před startem. Jediná zátěž v čase.
  Čerstvé shodné kopie, stejné profily a stejný hardware v pořadí A–B–B–A.
  Zvlášť měřit start, otevření velké testovací kariéry, Fork, čtyři přepnutí,
  Restore, Save, restart a střídání velká–malá–velká–malá. Viewer měřit sám,
  s Adminem na téže a jiné větvi. Ověřit neměnnost dat po čtení.
- Zapsat po fázích wall, CPU, Job commit peak, součet pracovních sad všech
  současných členů, velikost mezer mezi vzorky, dostupnou fyzickou RAM,
  systémový commit a limit, Job I/O. Pomocí PerfMon/WPR oddělit fyzický disk,
  stránkování a hard faults, celý strom prohlížeče a desktop host. Zaznamenat
  časy vzniku i konce procesů včetně krátkých pomocníků a ověřit členství.
  Součet WS započte sdílené stránky opakovaně a vzorkování může minout špičku.
  Job I/O zahrnuje i jiné operace než fyzický disk. Pravidlo zůstává
  `working_sets_mib < 8192` pro každý běh. Nikdy z něj samotného neodvozovat
  dostatek RAM pro OS a prohlížeč. Při chybě měření, přeživším procesu,
  stránkovací tísni nebo neúplném pokrytí ponechat HOLD.
- Před dalším měřením ověřit výše uvedenou bariéru na skutečném Windows
  včetně dávky a negativních kontrol. Minulé běhy tím nejsou posouzeny.
- Porovnat všechny výsledky a pořadí, serializované rally logy, při shodných
  identitách kořeny, checkpoint a Tour fingerprinty, po každém restartu
  audit každé hlavy. U odlišných identit mapovat jen doložená ID. Změny
  sportovního obsahu ani pořadí nesmí maskovat třídění nebo mazání otisků.
  Velká kariéra, fyzické měření, browser a ARM jsou následná samostatná práce.
