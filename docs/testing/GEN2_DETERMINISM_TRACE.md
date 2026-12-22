# Gen II · první rozdíl v krátké stopě L5

**Interní diagnostika, bez změny runtime.** `python -m tools.gen2_determinism_trace`
vytvoří v novém dočasném adresáři vlastní SQLite kariéru. Nepřijímá uloženou
kariéru, checkpoint ani DB. Na disk mimo dočasný adresář zapíše výhradně
novou stopu. Do Gitu nepatří stopy ani sestavený writer.

## Co se skutečně spustí

Veřejný `official_fax_world`, syntetický balíček dvou edic
`native_entry_portfolio.reviewed_package`, 48 hráčů, seed 2030001,
výchozí týdenní RNG, seed příkazu 231, počátek 2030, W61, posun 37,
kalendář se dvěma sezonami. Nástroj použije skutečné `native_creation.create`
s potvrzením, `L5Runtime.open` a stejný `_exec_and_save` jako
[`early_2370`](../../tools/early_2370.py). Pevný plán obsahuje rozvrh,
osm rozhodnutí, dva losy, osm přechodů a první slot se dvěma zápasy
(ordinal 8, S0 W09). Celkem 20 příkazů, po každém Save. Proces skončí
před dalším slotem. Nevyhodnocuje HTTP, GUI, restart, Restore ani výkon.

## Reprodukce

Z kořene čisté pracovní kopie se stejnými bajty lokálních modulů (LF) a stejným
commitem. Použijte čerstvý izolovaný venv s podporovaným 64bitovým
CPythonem, stejnou patch verzí v obou bězích a již dostupným C++17
kompilátorem. Příklad pro Linux s GCC 14.2.0 a aktivním venv:

```bash
python -m pip install --only-binary=:all: --require-hashes -r .github/requirements/fast-ci-linux.lock.txt
python tools/build_gen2_canonical.py
python tools/build_gen2_canonical.py --check
export PYTHONPATH=src:. PYTHONHASHSEED=0 PYTHONUTF8=1 BETA_ENGINE_MATCH_WORKERS=0
export SQUASH_GEN2_CPP_CANONICAL=on SQUASH_GEN2_MAX_READERS=1
export SQUASH_GEN2_SLOT_WORKERS=1 SQUASH_GEN2_SERIAL_RESULT_BYTES=1
python -m tools.gen2_determinism_trace capture ../a.json --writer-build 'GCC 14.2.0 -O3 C++17'
python -m tools.gen2_determinism_trace capture ../b.json --writer-build 'GCC 14.2.0 -O3 C++17'
python -m tools.gen2_determinism_trace compare ../a.json ../b.json
python -m pytest -q -m pr_critical tests/tools/test_gen2_determinism_trace.py
```

Compiler, verzi a optimalizaci uveďte podle skutečného sestavení.
Údaj dodává operátor. Nástroj nezávisle hashuje načtený modul a vyžaduje
aktivní writer bez fallbacku a čtyři použití uložených výsledků. Záznam
není podepsaná atestace. Pro další běh zvolte nová jména souborů.

## Čtení stopy

* `gen2.synthetic_l5_trace.v2` váže Git HEAD, stromy src/config, bloby sondy, pomocníka i
  benchmarku, SHA-256 skriptu, světového balíčku, kalendáře, požadavku,
  edic a plánu. Capture vyžaduje kořen repozitáře, čisté src/config,
  sondu i oba nástroje benchmarku a neoptimalizovaný CPython (bez `-O`).
  Ověřuje cesty načtených modulů `tools` a `beta_engine` a bajty jejich
  zdrojů proti Git blobům. U lokálně sestaveného writeru ověřuje cestu
  pro konkrétní ABI a měří otisk binárního modulu. Předpokládá důvěryhodný
  interpret, venv, importní mechanismus a neměnnou kopii po dobu měření.
  Lišící se vstupy, profil nebo chybějící údaje porovnání zastaví.
* Hranice 0 zachytí vstup a výstup tvorby populace v náhledu i potvrzení
  (vyžaduje jejich shodu), příslušné otisky životního cyklu, zdraví
  a balíčků, vytvořený svět a první uloženou revizi. U dalších hranic
  `id` označuje příkaz. `position` uvádí index, ordinal, akci a Save.
  `origin` obsahuje společnou 32znakovou hexadecimální část syntetických
  identifikátorů. Čtenář znovu odvodí Run, Branch, prvotní revizi, další
  hlavy z plánovaných save_id a pevné seedy před slotem.
* `pre_index` ukazuje na předchozí hranici. `pre` nese otisk rodičovské
  revize a root ze skutečné uložené hlavičky, checkpoint a tour ze skutečného
  požadavku. Čtenář je porovná s předchozím stavem po Save a znovu sestaví
  command a request včetně guardů a Preview fingerprintu. `receipt_link`
  váže ID příkazu, otisky požadavku a výsledku z receiptu a obě jeho
  serializace. Čtenář ověří vazbu proti uloženým otiskům. Samotné obsahy
  receiptu, výsledku ani hlaviček ze stopy rekonstruovat nelze.
* `step_raw` hashuje autentizované UTF-8 bajty rozbaleného požadavku v L5.
  `step_canonical` hashuje znovu serializovaný objekt. U světa, receiptu
  a výsledků zápasů znamená raw přesné UTF-8 z Pydantic `model_dump_json`.
  Canonical používá kompaktní JSON s řazenými klíči. Zvlášť se měří
  command, plný Preview, jeho fingerprint, result, receipt a root.
* Ve slotu se zachovává přijaté pořadí. Samostatné SHA-256 nad seznamy
  rozlišují identity, kontext se zdravím a kotvou, kotvu, snapshot,
  seed zápasů a výměn, logy, raw a canonical výsledky. `observer_raw`
  váže v pořadí přesné bajty výsledků předané `SlotEncoding.capture`.
  Dočasné obálky volají původní metody a vracejí jejich výsledky.
  `sport` měří stranu vítěze, ukončení, odstoupení a skóre setů podle
  stran A/B. Při změně uspořádané identity vrací porovnání
  `sport_comparable=false`. Odchylka seznamu skóre nebo seedů pak může
  vzniknout samotným přeuspořádáním. Sonda kontroluje jedinečnost ID
  zápasů, shodu stran s kontextem a kotvu proti snapshotu.
  Stejné skóre nezaručuje stejný průběh výměn.
* Porovnání vrací 0 při přesné shodě pozorování, 1 při rozdílu, 2 při
  neporovnatelných či poškozených stopách. `first` ukazuje první rozdílnou
  hranici, `first_by_layer` první index každé rozdílné vrstvy,
  `differences` oba celé otisky. Žádné tolerance. Chybějící hodnotu
  nelze nahradit nulou. Kontrolní součet odhalí neúmyslné změny.
  První pozorovaný rozdíl sám neurčuje příčinu.

## Neúplná stopa a meze ověření

Při zachycené chybě ověření, runtime či úložiště během průchodu vrátí
`capture` kód 2 a do zadaného nového souboru uloží
`gen2.synthetic_l5_failure.v2`. Obsahuje `complete=false`, manifest,
jen ověřené dokončené řádky a `failure` s indexem, očekávaným příkazem
(nebo `finalize`) a kategorií bez textu výjimky. Součet pokrývá také
příznak a důvod. Index selhání nemusí být první odchylka. Pro kontrolu
struktury slouží `validate(report, partial=True)`. Běžný `compare`
odmítne i dvě stejné neúplné stopy, starou v1 a historické agregáty.
`first` platí jen pro dvě úplné stopy v2.

Při chybě přípravy prostředí nebo původu modulů, násilném ukončení
či nedostupném výstupu nelze očekávat použitelný soubor. Kontrolní
součet i vazby ověřují vnitřní konzistenci. Nedokazují autenticitu
původu, nevylučují souvislé přepsání všech závislých hodnot a nenahrazují
nezávislé opakování z kontrolovaných vstupů.

## Plán dalších kontrol

1. Na jednom Linuxu držet stejný writer, Python a ostatní závislosti.
   V oddělených venv porovnat Pydantic/core 2.14.2/2.50.2 proti
   2.12.5/2.41.5 s `compare ../a.json ../p.json --vary pydantic`.
   Aktuální linuxový i windowsový lock mají první dvojici.
2. Na Windows použít `.github/requirements/windows-preview-win-amd64.lock.txt`,
   shodnou patch verzi Pythonu, PowerShell `$env:PYTHONPATH='src;.'`,
   stejné ostatní proměnné a odpovídající MSVC sestavení
   (např. `MSVC 19.44 /O2 C++17`, ověřit konkrétní verzi). Nejprve A/A.
   Pro mezisystémový test výslovně povolit `--vary os --vary writer`
   a pouze podle plánu případně `--vary sqlite` či `--vary zlib`.
   OS zahrnuje release i build a kompilátor Pythonu. Architektura,
   verze Pythonu, FastAPI a SQLAlchemy musí zůstat stejné.
   `build_differences` vypisuje i povolené změny. Souběh více faktorů
   neizoluje vliv jednoho z nich.

[Historické měření](GEN2_LIVE_MATCH_2370.md) a linuxové běhy
[#2363](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51059596991)
a [follow-up](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51122615198)
použily jiný workload (FAX v0.3, W61, posun 37, 1 040 hráčů, S0 plus
dvě plánované sezony, target 66, 115 příkazů, 21 slotů, 458 zápasů).
Publikované agregáty nemají řádky tohoto schématu. Rozdíl už v sériovém
běhu A nelokalizuje příkaz a nedokazuje změnu skóre ani chybu workerů.
Pro lokalizaci historického rozdílu by byly potřeba nové odpovídající
stopy totožného workloadu. Tento nástroj takový velký běh nespouští.
