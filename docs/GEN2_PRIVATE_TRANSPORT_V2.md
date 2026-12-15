# Soukromá obnova referenční kariéry

Interní nástroj pro jednu čistou Saved větev. Jeho vstupem je [checkpoint Phase 6](diagnostics/gen2_phase6/checkpoints.md). Master §24 nadále rozlišuje úplný, vlastní a kompaktní export. Tento nástroj nepřidává nový produktový export, možnost importovat cizí soubory ani přechod mezi verzemi.

## Co potřebuje hráč

Pro dlouhodobý provoz počítáme se soukromým spouštěčem mimo osobní PC. Tato změna jej nenasazuje. Na schváleném hostiteli drží správce přístup k Drive a samostatnou důvěryhodnou konfiguraci. Hráč má znát logický klíč nebo jej vybrat z ověřeného seznamu. Názvy fyzických souborů ani pořadí výsledků hledání neurčují identitu. Ověřený seznam je přístupný i v dalším procesu.

1. Použij původní čistý checkout, shodné prostředí a stejné závislosti. Ověření zahrnuje přesný commit, platformu, verze Pythonu, SQLite a dalších knihoven i otisk enginu. Obnovu na jiném SHA ukonči. Starší formát otevři na jeho původním SHA podle [Phase 7](GEN2_PRIVATE_TRANSPORT.md). Původní indexy a objekty ponech beze změny.
2. V soukromé lokální složce mimo Git, OneDrive, Disk pro počítače a sdílené disky připrav samostatnou hrací kopii. Nespouštěj SQLite nad synchronizovanou složkou ani přímo v archivu. Vyžaduj vyhrazený prostor bez cizích zápisů, s podporou pevných odkazů a oprávněními pouze pro příslušného uživatele. CLI nemůže přítomnost synchronizace ani správná ACL spolehlivě zjistit.
3. Proveď běžný Preview, Execute a výslovný Save. Po zastavení procesu a novém otevření ověř novou Saved revizi. Teprve toto je doklad pokračování. U L5 nástroj již při obnově vyžaduje replay od migrace bez kotvy. Nativní předstartovní historii ověřuje původní kontrola Saved, bez L5 replaye.

## Místní použití pro správce

Příklad pro PowerShell v čistém checkoutu s aktivním Pythonem 3.12 na Windows a odpovídajícími závislostmi. Spouštěj v připravené soukromé pracovní složce mimo synchronizaci, cestu v ukázce uprav. Proměnná `$private` musí ukazovat na existující soukromý adresář. Archiv a jeho nezávislý JSON doklad z příkazu Phase 6 create již musí existovat. Ověřené testovací prostředí uvádí [protokol měření](diagnostics/gen2_storage_phase8/README.md). Využij verze z `.github/requirements/windows-preview-win-amd64.lock.txt`. Na Windows runneru byla potvrzena místní obnova v oddělených procesech. Shodu s jiným počítačem nelze předpokládat.

```powershell
$env:PYTHONPATH = "src;."
$env:BETA_ENGINE_MATCH_WORKERS = "0"
$private = "D:\PrivateSquash"
$vault = Join-Path $private "vault"
$trust = Join-Path $private "authority"
$work = Join-Path $private "working"
$cache = Join-Path $private "cache"
New-Item -ItemType Directory -Path $work,$cache -ErrorAction Stop
$cmd = @("-m", "tools.phase8_reference", "--vault", $vault, "--trust", $trust)
python @cmd init-local
python @cmd save-local FAX/2000-01/prestart "$private\prestart" "$private\receipt-1.json" --work $work --dry-run
python @cmd save-local FAX/2000-01/prestart "$private\prestart" "$private\receipt-1.json" --work $work
python @cmd save-local FAX/2000-01/draw "$private\draw" "$private\receipt-2.json" --work $work --previous FAX/2000-01/prestart
python @cmd list-local
python @cmd restore-local FAX/2000-01/draw "$private\new-play.sqlite" --cache $cache
```

Volba `--dry-run` ověří checkpoint a spočítá přírůstek včetně nového katalogu bez zápisu do trezoru. Používá pouze dočasné pracovní soubory a zámek. Při shodném výchozím stavu a čerstvé publikaci je místní odhad přesný. Volba `dry_run=True` u `publish` na Drive počítá horní mez pro ID do 256 znaků. Při obnově přerušeného zápisu může odhad zahrnout i dříve rezervované objekty. Ostrý pokus nově prokáže jejich shodu a započítá každé fyzické ID jen jednou.

Po každém příkazu vyžaduj nulový návratový kód. Inicializace se provádí jednou. Druhá záloha používá jako zdroj shodných bloků konkrétní starší referenci téže kariéry a větve. Název nové reference je vždy nový. Archiv a nezávislý doklad zachovej i při chybě. Složka `authority` obsahuje privátní důvěryhodné otisky a ID všech vydaných generací. Ochranu i zálohu této složky zajisti odděleně od objektů. Kopie vedle sebe na jednom fyzickém disku nechrání proti ztrátě disku.

Místní výstup `local_vault_bytes` sčítá délky uložených datových souborů včetně historických katalogů. Jde o součet pro konkrétní lokální trezor. Nezahrnuje pomocnou konfiguraci, přidělené bloky souborového systému, pracovní kopie ani cloud. Obnova používá izolovanou cache, celou rekonstruovanou SQLite a až dvě další kopie. Minimální kontrola prostoru před obnovou počítá se třemi velikostmi SQLite, 16 MiB rezervou a dosud chybějícími balíky. Připočti prostor pro replay, WAL a dočasné soubory. Návrat po nedostatku místa prováděj na nový cíl.

## Soukromý Drive pilot pro provozovatele

Nenasazovat do veřejných Actions. Nepřidávat do GitHubu, ladicích výpisů nebo chatu žádné přihlašovací údaje, soukromé cesty, ID, katalogy ani databáze. Pro pilot používat pouze syntetická data. Technická možnost nahrát soubor neopravňuje k rozšíření přístupu. Před nasazením postupuj podle [release gate](PRODUCT_RELEASE_COMPLIANCE_GATE.md).

1. Vlastník nejprve schválí konkrétního provozovatele neveřejného běhového prostředí a rozsah přístupu. Pro krátký test stačí dočasný autorizovaný přístup. Pro chod s vypnutým PC musí hostitel běžet nezávisle, mít soukromý disk na práci a trvalé úložiště důvěryhodných dokladů. Oprávnění získá pouze přes přihlášení vlastníka přímo u Googlu. Pro průběžný provoz použij schválený OAuth offline přístup se správou obnovovacího údaje mimo aplikaci a Git.
2. V soukromém výběru souborů využij stávající složky projektu a referencí. Preferuj `drive.file` pro konkrétní vybrané objekty. Jeho omezená viditelnost nedokládá celou inventuru. Případný širší přístup jen pro čtení metadat vyžaduje samostatné rozhodnutí. Dokud nejsou doložené i dřívější verze, koš, soubory mimo složku, rozpracované přenosy a prostor účtu, žádný zápis. Původní popisný dokument není zdrojem kryptografické důvěry.
3. Spouštěč drží důvěryhodné ID kořenové i cílové složky. Pro první prázdný binární katalog jednou explicitně inicializuje nezávislou autoritu příkazem v Pythonu `phase8_catalog.initialize(state, folder_id)`. Existující autoritu nikdy znovu neinicializovat. Všichni vydavatelé projektu včetně Archive musí používat stejný adresářový zámek na jediném hostiteli. Vydávání z více hostitelů není podporované. V průběhu zápisu nesmí nikdo měnit sdílení ani provádět ruční zápisy. Při havárii ponechá nástroj zámek. Správce nejprve ověří, že neběží žádný zapisovatel, a provede inventuru včetně rezervací. Samovolné vypršení zámku není bezpečné.
4. Důvěryhodný spouštěč předá adaptér `phase8_drive.Drive` s oběma stabilními ID. Standardně je pouze pro čtení. Pro výslovně povolený pilot vyžaduje volbu `write_enabled=True`. Nevkládat pověření do argumentů příkazové řádky. Autorizační údaje zůstanou v paměti spouštěče. Přenos nepřesměruje požadavek na jiný hostitel a nepovolí sdílené objekty.
5. Úplná inventura se získává pod zámkem. `phase8_inventory.collect` vyžaduje mapu schválených nesouvisejících kořenů na kategorie, dodatečné jednotlivé položky, nezávisle doložené pokrytí všech oblastí a rezervace. Celý přehled zůstává soukromý. Neúplný výčet, nedoložitelné revize nativních Docs nebo změny během čtení pilot zastaví. Případná evidence nativních Docs v parametru `documents` musí pod stabilním ID obsahovat číselné `version`, `size` a doložené `previous_bytes`. Verzi a velikost kontrolujeme proti živým metadatům. Účtovaný objem musí potvrdit poskytovatel. Inventura je svázána s konkrétním klientem a adresářem. Ze serializovaného JSON lze pouze počítat dry-run. Žádné automatické nastavení všech příznaků pokrytí na pravdu. Alternativní horní odhad `plan_ceiling` slouží pouze k plánování, nevydává oprávnění k zápisu.
6. Vstupem `phase8_catalog.publish(remote, state, expected, name, directory, receipt, inventory, workspace)` je aktuální nezávislý pin, klíč, místní balíky a výsledek `phase8_packs.pack`, funkce pro čerstvou inventuru a pracovní adresář. Před odesláním vyžaduje místní obnovu, úplnou evidenci dosavadního katalogu a kontrolu rozpočtu. Katalog vzniká až po nezávislém přečtení všech potřebných dat do prázdné cache. Stav verified označuje ověřenou obnovu a příslušnou kontrolu historie. Doklad nové hry, Save a restartu se eviduje zvlášť. Zápis ani provozní předání na druhý hostitel zatím nebyly ověřeny na skutečném Drive.
7. Správce předá nezávislému čtecímu hostiteli soukromou důvěryhodnou konfiguraci přes oddělený kanál. V cloudovém režimu se do procesu předávají pouze dočasné pověření a schválené hodnoty `SQUASH_PROJECT_FOLDER`, `SQUASH_REFERENCE_FOLDER` a `SQUASH_DRIVE_ACCESS_TOKEN`. Příkaz `python -m tools.phase8_reference --trust AUTHORITY list-drive` přečte ověřený katalog. `restore-drive KEY NEW_DB --cache EMPTY_CACHE` obnoví jen závislosti vybrané reference. Na druhém hostiteli znovu ověř shodu bajtů a proveď další sportovní krok, Save a restart. Před dokončením celého cyklu nepovažuj cloud za funkční trvalou zálohu.

## Kontrola před aktivací vzdálené zálohy

Pod jedním projektovým zámkem musí funkce předaná jako `inventory` při každém volání znovu provést `phase8_inventory.collect` nad stejným klientem a stejným rozsahem. Obal `Snapshot` se vytváří přímo v tomto volání. Opětovné předání dříve vráceného objektu se odmítne. Za pravdivost výčtu a nezávislou evidenci odpovídá důvěryhodný spouštěč.

| Okamžik | Co musí sedět |
| --- | --- |
| Před rezervací ID | Úplný rozpočet včetně rezervací a přechodných kopií, dostupné místo a všechny závislosti předchozího katalogu. Zkouška nanečisto zde končí. |
| Po nezávislé obnově | Vedle původních položek smějí přibýt jen právě přenesené balíky a index. Musí odpovídat ID, umístění, počty bajtů a SHA-256. Pokud katalog ještě chybí, musí se vejít do nově zjištěného volného místa i projektového limitu. |
| Po zpětném přečtení katalogu | Poslední přepočet zahrnuje i samotný katalog. Teprve poté se smí přepnout důvěryhodný ukazatel. |

Při nejasném výsledku **zachovej poslední ověřený ukazatel, místní balíky i rezervace**. Vzdálené objekty už mohou existovat a čerpat místo. Po vyřešení příčiny zopakuj stejný příkaz se stejnou autoritou. Dokončené objekty musí projít opětovnou kontrolou bajtů. Při shodě lze dokončit aktivaci bez nového nahrávání. Nulový přírůstek dat neznamená nulové náklady čtení.

Původní `delta_bytes` měří přírůstek v daném pokusu. Výsledek vzdáleného zápisu navíc uvádí `verified_physical_bytes` a `verified_peak_bytes` z posledního přepočtu. Druhá hodnota zahrnuje rezervace a přechodné kopie podle poslední inventury. Místní trezor tyto údaje nevykazuje. Dvě další inventury vyžadují síťová čtení. Kontroly nevytvářejí atomickou transakci u poskytovatele a stále vyžadují jediného vydavatele bez souběžných ručních změn.

## Technické meze a rozpočet

- Formát v2 uchovává plný manifest Phase 6 a pořadí bloků v1. Komprimovaný index SQP2 obsahuje SHA-256 balíků, délky, pozice a délky bloků. Každý blok má vlastní SHA-256 komprimovaných bajtů. Před použitím jsou ověřeny celé potřebné balíky, jednotlivé výřezy, omezená dekomprese, přesná délka i SHA-256 SQLite. Při čtení není potřeba index předchozího bodu. Kompatibilita se týká stejného enginu. Verzi v1 obsluhuje nadále původní čtečka.
- Obnova stahuje celé potřebné balíky. Po výpadku znovu použije ověřené dokončené soubory. Chybné soubory nepřepisuje. Použij novou cache. Výchozí dva pracovníci jsou omezeni na nejvýše čtyři. Upload používá předem přidělená ID, záznam rezervace, kontrolu přijatého rozsahu a omezená opakování. Jde o opakování na úrovni objektu po pádu procesu. URL relace se neuchovává.
- Pro bezpečný dry-run lze do `python -m tools.phase8_budget dry-run` předat soukromým standardním vstupem JSON s poli `inventory`, `candidates`, `logical_bytes`, `local_bytes` a volitelně `reuse_ids`. Příklady polí jsou v testech s vymyšlenými daty. Kandidáty jsou délky všech nových objektů včetně indexu a katalogu podle SHA-256. Opakované použití vyžaduje ověřené stabilní ID, SHA-256 a velikost. Dva soubory se stejným obsahem na dvou fyzických ID se počítají dvakrát. U jednoho ID se bere větší ze součtu současné a historických verzí a účtovaného objemu. Další nezapočtené rezervace a přechodné duplikáty zvyšují špičku. Hranice 24 a 27 GB jsou pouze návrh upozornění. Při špičce od 30 000 000 000 B se zápis odmítne. Pro vlastní spotřebu samostatně eviduj logický součet všech archivů i špičky místního pracovního prostoru.
- Komprese neposkytuje šifrování. SHA-256 chrání integritu pouze se samostatně důvěryhodným otiskem. Nechrání proti ztrátě autority ani kompromitaci hostitele. Pro citlivé materiály předem posoudit šifrování na klientovi a obnovu klíčů. Náhodné šifrování před deduplikací omezuje shodu bloků. Případnou deduplikaci před šifrováním omezit na jedinou důvěryhodnou soukromou oblast. Opakované použití odhaluje shodu obsahu. Nebyla zavedena vlastní kryptografie ani správa klíčů. Žádné automatické mazání, retence, úprava oprávnění nebo změna autority sportovních dat.

Zdroje pro budoucí nasazení zahrnují [rozsahy Google Drive](https://developers.google.com/workspace/drive/api/guides/api-specific-auth), [offline OAuth](https://developers.google.com/identity/protocols/oauth2/web-server#offline), [resumable upload](https://developers.google.com/workspace/drive/api/guides/manage-uploads), [ID souborů](https://developers.google.com/workspace/drive/api/guides/create-file), [účtované bajty](https://developers.google.com/workspace/drive/api/reference/rest/v3/files) a [omezení výčtu revizí](https://developers.google.com/workspace/drive/api/reference/rest/v3/revisions/list).
