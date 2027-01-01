# Squash Engine: interní Windows preview

Přenosný testovací balíček pro Windows x64. Obsahuje Python runtime, backend,
zkompilované Admin/Viewer UI a výchozí konfigurační balíčky. Na počítači není potřeba
instalovat Python, Node.js, Git ani editor. Není to certifikované vydání pre-alphy:
platí stále úplná vydávací brána v [testovací politice](PRE_ALPHA_TEST_POLICY.md).

## Stažení a spuštění

1. V repozitáři otevři **Actions → Windows preview**, vyber úspěšné sestavení
   odpovídající požadovanému commitu a dole stáhni artefakt
   **SquashEngine-Windows-Preview**. Ke stažení artefaktu je potřeba přihlášení na GitHub.
   GitHub **Code → Download ZIP** obsahuje pouze zdrojový kód a spustit nejde.
   Pro nové sestavení aktuálního `buuk` lze po merge launcheru v témže workflow
   zvolit **Run workflow → buuk**. Každý běžný merge nemusí znovu stavět balíček.
2. Rozbal **celý** ZIP do běžné uživatelské složky, například Dokumenty.
   Nespouštěj soubor přímo uvnitř ZIPu a neodděluj EXE od `_internal`, `config`, `src` a `web`.
3. Dvojklik na **Spustit_Squash_Engine.bat**. Otevře se konzole a následně prohlížeč
   na `http://127.0.0.1:5173`. Konzoli nech otevřenou. První příprava kopíruje
   výchozí konfiguraci do samostatné datové složky a může chvíli trvat.
4. V Adminu lze vytvořit Run a používat aktuálně implementované funkce.
   Zápisy a Save se nadále provádějí výhradně explicitními operacemi aplikace.
5. Před ukončením dokonči operaci a ulož práci v Adminu, potom v konzoli stiskni
   **Enter** a počkej na `STOPPED / UKONCENO`. Zavření samotného prohlížeče backend
   nezastaví. Násilné zavření konzole není bezpečný způsob dokončení běžící operace.

Balíček není digitálně podepsaný. Windows jej může označit jako neznámou aplikaci.
Stahuj pouze ověřené sestavení tohoto repozitáře. Pokud ochrana spuštění blokuje,
předej přesné hlášení; nevypínej kvůli tomu antivirus ani systémovou ochranu.
Služby poslouchají pouze na tomto počítači. Porty **5173 a 8000** musí být volné;
při obsazení se launcher zastaví a cizí procesy neukončuje.

## Data, restart a další sestavení

Konzole vypíše přesný source commit a datovou složku. Výchozí umístění je:

```text
%LOCALAPPDATA%\SquashEngine\Preview\<celý source commit>
```

Obsahuje `beta_engine.db`, upravitelné kopie konfigurace, identitu sestavení a
`launcher.log`. Zápisy nepatří do rozbalené programové složky. Opakované spuštění
**stejného sestavení** otevře stejná data i po přesunutí programové složky.

Každý jiný commit dostane **vlastní** datovou složku. Neprobíhá automatická migrace,
aktualizace ani přepsání starého světa. Starší balíček a jeho data si ponech.
Neupravuj `preview-owner.json` a nekopíruj starou databázi do nového sestavení.
Přenos celého Runu mezi verzemi a jeho kompatibilita potřebují samostatné ověření.
Export vybrané Branche není náhradou kompletní zálohy všech Runů a Package změn.

Záloha: ukonči engine, počkej na potvrzení zastavení a zkopíruj **celou datovou
složku**. Obnova: se zastaveným enginem vrať celou složku pro stejné sestavení;
nejprve si uchovej i poškozenou/neúplnou kopii. Samotný launcher neprovádí automatické
zálohování ani opravování databáze. Selhání kopírování, neznámá data nebo jiné
sestavení vyvolají chybu bez automatického resetu. Při chybě pošli text z konzole,
source commit a `launcher.log`; původní data nemaž.

## Bezpečná offline záloha (nově)

Po dokončení všech operací v Adminu proveď **Save** a ukonči engine přes Enter
v okně Spustit_Squash_Engine.bat. Po zobrazení STOPPED / UKONCENO můžeš
dvojklikem spustit **Zalohovat_Squash_Engine.bat**. Tento druhý soubor
nespouští simulaci ani webserver a neprovádí obnovu nebo migraci.

- Výchozí cílová složka: `Dokumenty\SquashEngineBackups` (uvnitř
  aktuálního uživatelského profilu). Konzole vypíše přesnou cestu ZIPu.
- Archiv má unikátní jméno se source commitem a časem. Existující archiv
  se nikdy úmyslně nepřepíše.
- Obsahuje `preview-owner.json`, všechny běžné soubory uživatelské
  konfigurace, kopii SQLite databáze pořízenou přímo databázovým backup API
  a ostatní uživatelské soubory. Do zálohy se nepřidává otevřený lock,
  SQLite WAL/SHM ani dočasný journal; transakčně potvrzený obsah WAL je
  součástí SQLite snapshotu.
- Před vytvořením ZIPu launcher ověří identitu sestavení, bezpečné cesty,
  nepřítomnost symbolických odkazů v datech, výhradní vlastnictví datové
  složky a konzistenci SQLite. Po vytvoření archiv celý přečte a porovná
  otisky SHA-256 všech souborů s manifestem.
- Pokud engine právě běží, data patří jinému sestavení nebo soubor není
  čitelný, operace skončí chybou. Nevypíná cizí procesy ani nemaže zdrojová
  data. Při selhání nevydává hotovou zálohu.

Volitelně lze v konzoli s rozbaleným balíčkem určit přesný nový cíl:

```bat
SquashEnginePreview.exe --backup --backup-output "D:\Zalohy\Moje-zaloha.zip"
SquashEnginePreview.exe --verify-backup "D:\Zalohy\Moje-zaloha.zip"
```

Příkaz `--verify-backup` **pouze ověřuje ZIP bez rozbalení**.
Příkaz `--data-dir` je určen pro pokročilé testování explicitní datové složky
téhož source commitu. Archiv nesmí být uložen v datové či programové složce.

**Uchovávej ZIP v soukromí.** Obsahuje hráče, Runy, Package změny a další
lokální data; neposílej jej jako diagnostický soubor a nenahrávej veřejně.
Záloha není automatická a není digitálně podepsaná. Automatické přenesení
do jiného commitu ani tlačítko Obnovit nejsou implementovány. Pro obnovu
zachovej původní balíček stejného commitu, vypni engine a nejprve si
ponech i původní datovou složku. Význam obnovy a kompletní kompatibilita
stále podléhají separátnímu testování; samotné `--verify-backup`
není end-to-end test skutečné obnovy Runu.

## Experimentální kariéry Gen II

Dvojklik na **Spustit_Squash_Engine_Gen2.bat** (nebo `SquashEnginePreview.exe --gen2`)
otevře místo běžného Adminu samostatný Admin kariér Gen II na
`http://127.0.0.1:8000/admin/runs/new`. Běží jen na portu 8000, takže nemůže být
spuštěný zároveň s běžným režimem.

1. Zadej název Runu a jako konfiguraci zvol **FAX reference season · 76 Editions, 1,040 players**.
2. Potvrď vytvoření a otevři kariéru. S1 je příprava bez turnajů, všech 76 turnajů včetně
   Finals se hraje v S2.
3. Každý krok se nejdřív zkontroluje, potom provede a nakonec uloží tlačítkem
   **Uložit turnajovou kariéru**. Uložení je dál výhradně ruční.
4. Vybraný turnaj se nastavuje sám: nejdřív turnaj čekající na potvrzení výsledku,
   potom právě hraný. Ruční volba platí do dalšího potvrzení výsledku.

Data jsou v oddělené složce, běžné Runy ani jejich databáze se nemění:

```text
%LOCALAPPDATA%\SquashEngine\PreviewGen2\<celý source commit>
```

Zalohovat_Squash_Engine.bat kariéry Gen II nezahrnuje. Ukonči program přes Enter,
počkej na `STOPPED / UKONCENO` a zkopíruj celou datovou složku. 

Aplikace spouští kariéry Gen II s rychlým výkonnostním profilem. Referenční režim bez něj zapne

```bat
Spustit_Squash_Engine_Gen2.bat --profile off
```

nebo proměnná prostředí `SQUASH_GEN2_PROFILE=off`, volba má před proměnnou přednost. Volba platí pro jeden start,
proměnná dokud je nastavená.
Profil nemění výsledky ani uložená data a stejnou kariéru lze střídavě otevírat oběma způsoby.
Program při startu vypíše, který profil běží. Na dohrané FAX sezoně trvalo ve Windows otevření
ve dvou bězích 21 a 35 s s profilem, 183 a 299 s bez něj. Při hře potřebuje profil méně paměti.

S profilem program odmítne neznámou nebo chybně zapsanou proměnnou `SQUASH_GEN2_*` a napíše kterou.
V referenčním režimu ji jen ohlásí do `launcher.log`. Podrobnosti a měření:
[GEN2_PERFORMANCE_PROFILE.md](GEN2_PERFORMANCE_PROFILE.md).

### Nativní modul

Balíček obsahuje nativní C++ modul Gen II. Zrychluje jen práci, kterou umí i Python, a pracuje
pouze s výkonnostním profilem. Program soubor modulu před načtením porovná
se záznamem z jeho sestavení a potom ověří na několika známých výsledcích. Když modul chybí,
je poškozený nebo nesouhlasí, počítá místo něj Python a kariéra vyjde stejně, jen pomaleji.
V okně programu i v `launcher.log` je po startu řádek `Gen II: native module in use` nebo důvod,
proč běží jen Python.

Proměnná prostředí `SQUASH_GEN2_NATIVE=0` modul vypne. Režimy `verify` porovnávají modul s Pythonem,
takže bez modulu skončí chybou.

## Co ověřuje sestavení

Workflow vždy i pro Draft PR spouští úzké testy launcheru a skutečné Windows
ověření přenosného balíčku: bez Pythonu/Node/Gitu v PATH, z cesty s mezerami a
diakritikou, s reálným Chromium, FastAPI a SQLite. Vytvoří prázdný Run jehož vytvoření
je první Save, ukončí proces, znovu jej spustí a porovná uloženou revizi. Ověří také
konflikt portu a zachování zdrojové konfigurace. ZIP se zveřejní jen po úspěchu.
To nedokazuje celé sportovní průchody ani 50sezonovou akceptaci.

`tools/desktop/acceptance_gen2.py` potom ve stejné zabalené aplikaci založí přes stránku
referenční FAX kariéru se 76 turnaji, dohraje ji k prvnímu potvrzenému výsledku, násilně
ukončí proces s neuloženým krokem, ověří obnovu pracovní verze, řádný restart a veřejnou
stránku přihlášek. Pak obnoví starší revizi, z původní založí novou větev, po dalším restartu
otevře obě a na obnovené pokračuje. Po každém zavření kontroluje, že neběží žádný pomocný
proces, vedle databáze nezůstal soubor `-wal` a kořeny uložených revizí se nezměnily.
Měří také paměť všech procesů aplikace dohromady, limit je 8 GiB. Aplikace přitom běží se svým
výchozím profilem, workflow v něm ale zatím vypíná `HISTORY_ON_DEMAND` a `SAVED_READER`. Na konci tatáž kariéra pokračuje do dalšího uložení v referenčním režimu
a potom znovu s výchozím profilem, ale bez nativního modulu. Celou sezonu přehraje
jen ruční spuštění workflow s volbou `gen2_full_season`. Volba `gen2_fast_profile` v něm vynutí
čistý `fast` a kontrolní start bez něj.

Po `STOPPED / UKONCENO` už je všechno uložené a zavřené. Program potom končí hned a paměť
nechá uvolnit systému. Python by jinak velkou kariéru uvolňoval po jednotlivých objektech,
na Windows po celé sezoně, obnově a nové větvi 64 sekund.

Sestavení skončí chybou, když v balíčku modul chybí, nesouhlasí se záznamem nebo potřebuje
knihovnu, která v balíčku není. Volba `gen2_compare_native` navíc pokračuje v kopiích téže
kariéry s modulem, bez něj, s poškozeným a s chybějícím modulem a porovná uložené kariéry.

`windows-preview-win-amd64.lock.txt` připíná přesné verze a SHA-256 balíčků
Pythonu pro sestavení na Windows x64 s CPythonem 3.12. Workflow je instaluje do
čistého virtuálního prostředí pouze z ověřených wheel souborů a kontroluje, že
odpovídají požadavkům projektu. Před zabalením také běží testy hranic cest World
Package na Windows včetně skutečného junction a obnovy původních bajtů při chybě
druhého zápisu.
Frontend při sestavení odmítá kolize názvů souborů a modulů, které na Windows
nelze jednoznačně rozlišit.

`build-info.json` určuje commit a otisk manifestu závislostí;
`build-dependencies.txt` eviduje sestavovací prostředí a
`build-dependencies.lock.txt` je přesná kopie zámku použitá při sestavení.
Akceptační běh ověřuje otisky obou souborů. Zdrojové `src` soubory jsou
přibaleny pro stávající kontrolu provenance enginu. Spuštění je nepřekládá a
nestahuje nové závislosti. Vývojářské `run_backend.bat` a `run_frontend.bat`
zůstávají odděleným postupem vyžadujícím vývojové nástroje.
