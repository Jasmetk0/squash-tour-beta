# W-safe · Windows a Gen II · #2485

W-safe je samostatný kandidát nad `buuk@ecdf78ffa25f32352c27218dd91f1fd3f3369db0`
po #2487. Přebírá správu Jobů, měření a úklid z W. Výběr profilu má přednost
v pořadí `--profile`, neprázdné `SQUASH_GEN2_PROFILE` a výchozí režim enginu
`off`. Bez volby launcher na žádné platformě profil do prostředí nedoplní.

| Spuštění balíku v čistém prostředí | Očekávaný výsledek |
|---|---|
| `Spustit_Squash_Engine_Gen2.bat` | `off`, žádné přepínače profilu |
| `Spustit_Squash_Engine_Gen2.bat --profile fast` | výslovně zapnutý `fast` |
| `SquashEnginePreview.exe --gen2 --profile fast-verify` | ověřování s použitelným nativním modulem |
| `SquashEnginePreview.exe --gen2 --profile off` | reference i při `SQUASH_GEN2_PROFILE=fast` |

Jednotlivé explicitní přepínače zůstávají zachované. Profil `off` nevypíná
nativní modul. K tomu slouží `SQUASH_GEN2_NATIVE=0`. Ověření bez použitelného
modulu musí selhat před otevřením Adminu. Každý úspěšný start dokládá efektivní
přepínače, stav modulu, PID a READY. V akceptaci FAX proběhne kontrolní
restart s `--profile off`. Bez požadavku na fast se ani při restartu fast nezapne.

## Hranice důkazů

- [CP-006](https://github.com/Jasmetk0/squash-tour-beta/issues/2485#issuecomment-8228399889)
  potvrdil ztrátu dítěte při pozdním připojení. Záporná kontrola ji opakuje
  přímo na kandidátu. Původní B není třeba znovu sestavovat.
- [CP-008](https://github.com/Jasmetk0/squash-tour-beta/issues/2485#issuecomment-8229288705)
  ověřil **původní W** `9fed50bba351e146b31904f1260c6506ecf0ec58`, shodný
  strom s `8b198cb51dd08baa30decfe704d99e75d2a2db17`. Tehdejší Windows balík
  startoval automaticky s fast. Na W prošlo 230 testů, dalších 71 na samostatném
  C `299e0c95a19fd0d880d11d59741690e692914381`. Výsledek neplatí pro celou
  C3 ani pro W-safe.
- W-safe potřebuje vlastní ověření Windows/MSVC na přesném SHA.
  Lokální testy a Linux PyInstaller nenahrazují Windows EXE, dávku ani
  fyzickou zkoušku s 8 GiB. Předání a aktuální důkazy jsou v
  [#2485](https://github.com/Jasmetk0/squash-tour-beta/issues/2485).
  Souhlasy pro dřívější běhy jsou vyčerpány.

## Správa procesů a kontrola měření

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
  pouze jako záporná kontrola s označením INCOMPLETE. Na W-safe musí v
  sondě být všichni tři živí členové a po exit 37 čtyři celkem, tři živí.
  Při zavření nesmí zůstat nikdo. Dávka ověřuje i stdin, společný log a exit.
- Při vnoření se připouští pouze odmítnutí s chybou 5 bez členství nebo
  úspěch s prokázaným členstvím ve vnitřním Jobu. V obou případech ověřit
  vnější členství a zachování příznaku UI. Účinnost UI tím nelze prokázat.
  Odmítnutí bez práv se dál vyžaduje.

## Cílená reprodukce W-safe na Windows po samostatném schválení

Na vyhrazeném stroji s volnými porty 8000 a 5173 použít čistý checkout,
syntetická data, CPython 3.12 x64 v novém venv, Node 22, MSVC C++17 a
PowerShell 7.4+. Vyloučit zděděné CL, _CL_, PYTHONOPTIMIZE, SQUASH_GEN2_*,
G2_*, TEST_RNG_V3_* a SQUASH_PREVIEW_PACKAGE. Ověřit SHA, strom, image,
hardware, pagefile, disk a verzi cl.exe. Zaznamenat návratové kódy, počty
testů, identitu modulu i source_commit balíku a redigovanou diagnostiku.
Chyba, chybějící důkaz, skip nebo XFAIL znamenají HOLD. Nezveřejňovat
distribuci, klíče, databáze ani prostředí. Cizí procesy neukončovat.

~~~powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$env:PYTHONPATH = "src;."
$env:PYTHONUTF8 = "1"
$env:GITHUB_EVENT_NAME = "windows_preview_acceptance"
python -m pip install --only-binary=:all: --require-hashes -r .github/requirements/windows-preview-win-amd64.lock.txt
python -m pip check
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

## Význam výsledků a další fyzická zkouška

- Scénář používá dva různé syntetické Runy. Po Save a dalším neuloženém
  kroku se proces ukončí, přenese se celý adresář včetně WAL do kopie
  stejného buildu a obnoví se Working Draft. Po Save, Restore a Fork se
  porovnají původní i druhá kariéra. V každé ze tří větví proběhne samostatný
  Replay bez kotvy nad zavřenou kopií. Původní soubory a otisky musí zůstat
  stejné. SQLite může na auditní kopii vytvořit SHM a prázdný WAL. Po
  řádném zastavení aplikace se vedle databází žádný žurnál nepřipouští.
  Cizí marker nepřepisovat. Mezi různými buildy použít podporovaný export/import.
- Na W-safe ověřit čistý start EXE i dávky v režimu off, výslovný fast
  přes CLI i prostředí, přednost CLI, neplatné hodnoty, NATIVE=0,
  chybějící a poškozený modul na kopiích a záporné verify.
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
