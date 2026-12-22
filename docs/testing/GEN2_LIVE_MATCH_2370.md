# #2370 · Paralelní MatchEngine v nativním Gen II

**HOLD pro integraci.** Na jednom Windows PC byly příkazy 21 slotů se
čtyřmi workery průměrně o 31,40 s kratší. Špička stromu procesů stoupla
průměrně o 430 MiB. Shoda všech čtyř lokálních historií prošla. Vysoký
drift sond a odlišný otisk staršího linuxového A/A brání zobecnění výsledku.
Doporučuji ponechat výchozí režim vypnutý a zopakovat časný test se
sjednoceným prostředím a stabilnějším zatížením. Cíle 70/75 a celá sezóna
nebyly spuštěny. Tento report nedokládá výkon celé S1 ani připravenost na merge.

## Rozsah a zdroje

Izolovaná větev `codex/2370-gen2-live-match-parallel`. Ověřený `origin/buuk` byl
`fa4cd02dc5227768f75b3d12d3501a40ded30a68` (#2248). Základ dle #2370 je
`e7063b7888a055def4cd95d6a9fce2ad044d6241` (#2363). Měřený kód
`aed45996cb80e06db1ce3aad5edae866a9dade2c`. Bez změn v `src`, GUI, pravidlech,
Entry/Draw, readerech nebo schématech. Bez přenosu #2367–2369. Interní data
vytvořil generátor, veškeré zápisy šly do samostatných databází. Experiment
nemá přepínač v aplikaci. Ukončením CLI končí jeho účinek. Není migrace ani
změna výchozího runtime. Žádné nové distribuované závislosti, data nebo licence.
Soukromé zálohy a binární soubory nepatří do repozitáře. Vydání i merge nadále
vyžadují rozhodnutí vlastníka.

### Co zůstalo z předchozích pokusů

* [#2046](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48738830533/job/149825763263)
  zmenšil vstupy o 44,2 %, celý dvoutýdenní pilot o 2,5 %.
  [#2106](https://github.com/Jasmetk0/squash-tour-beta/pull/2106)
  ukázal citlivost pořadí klíčů po restartu a velký podíl práce mimo pool.
* [#2159](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49135597601)
  ověřil izolaci dvou kopií. [#2161](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49137547989/job/151154743361)
  naměřil 9 667 346 z 9 807 499 bajtů odpovědí v MatchResult.
  [#2165](https://github.com/Jasmetk0/squash-tour-beta/pull/2165)
  zkrátil C proti D o 12,21 s za dalších 167,53 CPU s a 348,75 MiB.
* [#2341](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50687718995)
  vyčíslil MatchEngine na 39,34 % uvnitř slotů.
  [#2360](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51041860070)
  popisuje celou S1. [#2363](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51059596991)
  ukázal při identické práci rozdíl 27,31 % mezi dvěma stroji. Odkazy dokládají
  předchozí CI. Tento experiment je lokální diagnostika bez vlastní vzdálené CI.

### Skutečná cesta a meze

Preview připraví slot. L2 Execute ověří potvrzení a ve scope volá L5
`_apply_slot`. Aktivní observer i privátní projekce každý zvlášť vylučují
původní linuxový fork v `accept_slot`. Na Windows původní volba vrací 1.
Save, otevření a audit nepřidělují práci novému poolu. Draft recovery volá
`execute(journal=False)`. Jedinou povolenou cestou experimentu je potvrzené
live next-slot s původním observerem, bez přijatých zápasů, walkoverů,
replay cache nebo změny vlastníka. Částečné sloty, next-match a dřívější
výsledky používají původní kód.

Census s aktivním observerem i scope, 1 040 hráčů, seed 2030001, dvě plánované
sezóny, target ordinal 66, naměřil postupně 32, 16, 40, 24, 12, 6, 15, 22,
24, 40, 24, 12, 6, 3, 80, 8, 48, 16, 24, 4 a 2 skutečně spočítaných zápasů.
Prahy jsou kumulativní.

| Minimum | Sloty z 21 | Zápasy ze 458 |
|---:|---:|---:|
| 4 | 19 | 453 |
| 8 | 16 | 437 |
| 16 | 12 | 390 |
| 32 | 5 | 240 |

V samostatném instrumentovaném průchodu zabral výpočet 47,70 s z 329,76 s
(včetně režie diagnostické zálohy). 42 kompozic, 916 použití výsledků, nula
fallbacků writeru. Profil 64 BO5 z `tools/bench_match_engine.py` měl 3 961
výměn, s nativním writerem 19 677 volání a 53 480 815 B. Shodný golden SHA
`cf2420584b5d7b9f8ebb03134e30e508e49e0a6cffa19518e2176e1523620ad9`.
Při cProfile s Python writerem vedly Random.seed, JSON a Pydantic validace
(1,006 / 0,989 / 0,974 s vlastního času). Profilování a census nejsou A/B.

### Protokol, ověření a omezení

`tools/live_match_2370.py` spouští 2 nebo 4 samostatné interprety s načteným
writerem. Vyhrazené binární trubky s délkou rámce, žádný pickle. Jeden
experiment na proces, jeden batch v poolu, nejvýše 128 úloh v dávce a jedna
rozpracovaná žádost na worker. Vstup do 64 KiB, odpověď do 8 MiB včetně
kontrolního součtu. Větší odpověď se odmítne. Limity omezují přenos, počet
procesů a fronty. Nejsou zárukou pevného RSS, samotný Python musí vytvořit
model před kontrolou výstupní délky. Chybí produkční dohled nad celkovou
pamětí více instancí aplikace.

Rodič používá původní přípravu až za kontrolami konfliktů a Health. Posílá
hash potvrzeného požadavku, Run, Branch, fingerprint vnořeného příkazu,
přesný MatchContext, seed, kotvu a Health. Worker simuluje výhradně zápas.
Rodič porovnává kontrolní součet požadavku a odpovědi, strict JSON,
zpětné bajty, identity, formát, verze logů, kotvu a odvozené seedy všech
výměn. Vstupy a výsledky spojuje v pořadí zmrazeného slotu. Efekty, observer,
řazení, validace, journal a Save zůstávají v rodiči. Kontrolní součet chrání
před záměnou či poškozením mezi důvěryhodnými lokálními procesy. Neprokazuje
správnost úmyslně podvrženého výpočtu. Nejde o distribuovaný protokol.

`tools/measure_live_2370.py` dočasně instrumentuje volání pouze v samostatném
CLI. Přepojení funkce přes patch není určeno do serveru. Selhání, přerušení
generátoru nebo timeout 30 s při čekání na odpověď ukončí celý pool.
Žádný retry, tichý přechod nebo opětovné použití neověřených výsledků.
Činnost workerů omezena na vybranou větev Execute. Výchozí nastavení aplikace se nemění.

### Stroj a měření

Jeden počítač s Windows x64, Intel Core i7-9750H, 6 fyzických / 12 logických jader,
15,85 GiB RAM, CPython 3.12.10, Pydantic 2.12.5, SQLite 3.49.1, zlib 1.3.1.
Externí měřicí prostředí psutil 7.2.2. Chyběl MSVC. Po kontrole shody zdroje
writeru oproti `0e136dd61` použita kopie lokálního buildu popsaného v
[Windows #2352](GEN2_WINDOWS_2352.md) (Zig 0.14.1, O2, API 1, SHA-256
`0fc51d6466a85c2bdb66631e9e50bad7587bd0ae94d42858762b8fd15b26dd9e`).
Prošel `--check`. Žádný zásah do původního buildu nebo cizích větví.

Jednotkou RSS je MiB. Součet současných working sets vzorkován v průběhu
příkazu po 10 ms a v delším běhu po 25 ms (plánování a GIL mohou interval
prodloužit). PSS na tomto Windows není k dispozici. RSS může dvakrát
započítat sdílené stránky a minout krátkou špičku. CPU je user + system.
Disk je velikost SQLite, počitadlo Windows write_bytes by zahrnovalo i IPC.
První pilot přes Windows venv launcher byl vyřazen pro chybějící CPU
potomků. Nyní má každý worker přímý procesní handle, bez vnořeného launcheru
nebo conhost. Při měření se kontrolují nečekaní potomci.

### Stejný hustý slot

`tools/census_2370.py` pořídil konzistentní SQLite backup před přijetím
prvního slotu. Při každém měření nová kopie a nový proces. Zahřátí čtyřmi
zápasy mimo čas příkazu. Wall zahrnuje Preview, Execute, přípravu,
serializaci, IPC, validaci, efekty, observer a Save. Efekty zahrnují
finalizaci a observer. Dílčí časy se nesčítají přes hranice paralelních
fází. Každý průchod následně provedl studené otevření a audit.

| Režim | Wall s | Preview | Execute | Save | Validace návratu | Efekty | CPU rodič + děti s | RSS strom |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 6,252 | 0,348 | 5,508 | 0,396 | — | 0,755 | 6,234 + 0 | 525 |
| 2 | 5,927 | 0,371 | 5,076 | 0,480 | 2,068 | 1,461 | 5,719 + 4,625 | 678 |
| 4 | 4,887 | 0,335 | 4,106 | 0,446 | 1,601 | 1,115 | 4,812 + 3,734 | 790 |
| 4 | 4,980 | 0,327 | 4,250 | 0,402 | 1,685 | 1,251 | 4,844 + 4,031 | 791 |
| 2 | 5,896 | 0,357 | 5,127 | 0,411 | 2,112 | 1,424 | 5,609 + 4,875 | 679 |
| 1 | 6,710 | 0,338 | 5,986 | 0,385 | — | 0,871 | 6,688 + 0 | 528 |

Průměr 6,481 / 5,912 / 4,934 s. Čtyři workery ušetřily v tomto vzorku
1,55 s proti sekvenčnímu běhu. Zahřátí včetně startu poolu zabralo
1,650–1,664 s proti 0,495–0,533 s. Každý paralelní vzorek provedl 32/32
zápasů přes IPC, 89 305 B tam a 23 995 268 B zpět včetně rámců, žádný
restart nebo fallback. Příprava 54–70 ms. SQLite vždy 101 597 184 B.
Vždy 64 použití výsledků. Shodný SHA-256 přes Preview, kompletní modely
zápasů, bajty observeru, výsledek, receipt a Saved hlavu
`eaaae4b527e52e7464838e800b43484b49073dab88b23632c3162705c0b37490`.
Kalibrace upozornila na drift všech tří sond (rozpětí mediánů wall
Python 44,4 %, zlib 16,4 %, SQLite 48,7 %). Výsledek odůvodňuje zkoušku
čtyř workerů na delším úseku. Neurčuje očekávané procento pro S1.

### Sekvenční A/B/B/A na jednom stroji

`tools/early_2370.py` pro každý vzorek spustil v novém procesu referenční
`child` z #2363 včetně generování kariéry a instrumentace freeze. Stejné
proměnné prostředí i zdroj. Liší se pouze argument měřicího nástroje,
A ponechá sériový výpočet a B použije čtyři procesy. Zahrnut start a ukončení
poolu, reálné zápisy, cold reopen, audit a sběr důkazů. Nezávislé sondy
`safe_probe` byly mimo čas běhu. Ve sloupci Sloty je součet času uvnitř
`_exec_and_save` pro 21 next-slot příkazů včetně Save. Wall navíc zahrnuje
ostatní příkazy a dodatečné hashování úplných modelů pro průkaz shody.
Sloupec S1 pokrývá jen začátek sezóny do ordinalu 66.

| Běh | Wall s | S1 část s | Sloty s | CPU rodič + děti s | RSS rodič | RSS strom | Reopen s | Audit s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | 368,41 | 221,18 | 118,79 | 367,63 + 0 | 2145 | 2145 | 23,80 | 6,09 |
| B1 | 332,12 | 194,87 | 97,48 | 328,13 + 64,94 | 2342 | 2577 | 21,57 | 5,77 |
| B2 | 331,66 | 179,60 | 87,95 | 328,00 + 57,84 | 2341 | 2574 | 27,72 | 5,75 |
| A2 | 388,71 | 223,79 | 129,44 | 387,70 + 0 | 2146 | 2146 | 20,57 | 6,13 |

| Běh | Slot Preview s | Execute s | Save s | Příprava s | Efekty s | Validace návratu s | Sériový výpočet s |
|---|---:|---:|---:|---:|---:|---:|---:|
| A1 | 8,45 | 103,34 | 7,00 | 1,27 | 14,16 | — | 54,58 |
| B1 | 7,59 | 83,01 | 6,87 | 1,13 | 14,34 | 30,08 | 0,62 |
| B2 | 7,08 | 74,60 | 6,27 | 1,11 | 13,13 | 27,21 | 0,58 |
| A2 | 8,88 | 113,04 | 7,52 | 1,31 | 15,90 | — | 60,74 |

B vždy 453 zápasů paralelně a 5 sekvenčně v příliš malých slotech,
1 266 095 B požadavků a 359 327 135 B odpovědí včetně rámců, žádný
restart nebo fallback. SQLite po WAL checkpointu vždy 151 400 448 B.
Čas všech slotů klesl v obou pořadích (o 21,32 s a 41,49 s).
Průměrný čas Execute klesl ze 108,19 na 78,81 s, všech slotových příkazů
ze 124,12 na 92,71 s. Průměr wall byl 378,56 proti 331,89 s (−12,33 %).
Celkový CPU čas stoupl z 377,66 na 389,45 s a průměr špiček RSS stromu
z 2145 na 2575 MiB (+20,04 %).

**Mez interpretace.** Z rozdílu 46,67 s vzniklo 15,27 s mimo časované
slotové příkazy. Sondy #2363 měly stejné hardwarové údaje a všechny
překročily meze driftu. Rozpětí mediánů wall bylo 23,82 % u Pythonu,
42,65 % u zlib a 76,21 % u SQLite. Časy nebyly přepočítány kalibračním
koeficientem. Dva vzorky na režim neposkytují spolehlivý odhad velikosti
efektu. Vrácené bajty a jejich validace zůstávají drahé i po souběžném
výpočtu. Přidávání dalších workerů ani změny RNG či validátorů nejsou
podložené. Měřitelný přínos v obou směrech na hustém slotu i v sadě
21 slotů splnil podmínku pro ponechání experimentu. Proto nebyla zahájena
další úprava jednovláknového MatchEnginu.

**Integrita.** Všech 115 příkazů, každá týdenní hranice, unikátní Saved
revize, kořeny, výsledky, konečný stav, cold reopen a audit prošly kontrolou.
Stejný digest původní identity #2363 ve všech čtyřech lokálních bězích
`acbc5773b5394a72c738bcb8400759540eef17310de26386b1418cc20c014bba`.
Shodný doplňkový digest přes kompletní Preview a receipty včetně příkazů,
pro sloty také přes JSON bajty všech přijatých zápasů a bajty observeru
`4d420baf10c8eb7392a21fb0fd61de505f9ca0e8740e48865b7183a6d854e666`.
Jednotlivé příkazy, data hráčů, checkpointy a výsledky zůstávají soukromé.

**Otevřená otázka mezi prostředími.** Historická [reference #2363](https://github.com/Jasmetk0/squash-tour-beta/pull/2363)
má digest `e41f7c9582e66452d39fdf3119c758ddbca7ef6aa1c3f917572fa59283589e53`.
Rozdíl existuje už u A bez workerů. Ověřený rozdíl zdroje mezi
`3b78be1fa` a základnou je pouze workflow. Linuxový lock uvádí Pydantic
2.14.2 a core 2.50.2, zde 2.12.5 a 2.41.5. Liší se také OS a build writeru.
Souhrnné otisky z CI neurčují první odlišný příkaz ani příčinu. Před
integrací ověřit A/A se shodnými verzemi a porovnat první rozdílnou hranici
v soukromém prostředí. Žádné tvrzení o přesné shodě napříč platformami.

[Číselné záznamy](GEN2_LIVE_MATCH_2370.json) obsahují měření obou sad.
`wall_medians_s` uvádí pro každý vzorek trojice Python, zlib, SQLite před
a po běhu. Časy v sekundách, paměť a přenos v bajtech. `slot_commands_s`
obsahuje i dodatečný sběr důkazů. `slot_wall` končí po Save.

### Kontroly a reprodukce

`tests/tools/test_live_match_2370.py` zahrnuje skutečné procesy, obrácené
dokončení, cizí požadavek a seed, chybějící a duplicitní odpověď, poškozené
logy, chybu, zrušení, skutečné ukončení procesu, izolaci následné dávky,
souběžný pokus o druhý pool, hranice rámců, nepodporované prostředí, režim
replay a kontrolu pořadí A/B/B/A. První test výpadku workeru odhalil
výjimku při zavírání bufferu přerušené trubky. Po opravě úklidu proběhl znovu.

`tools/recovery_2370.py` na samostatné kopii poškodil druhou odpověď po
jedné dokončené finalizaci. Ověřil prázdný journal, nezměněnou Saved hlavu a
uvolněný observer. Následovalo nové otevření, 32 výpočtů přes dva workery,
uzavření bez Save, obnova draftu s přesně 32 sekvenčními výpočty a zákazem
vytvoření poolu, kontrola otisků a receiptu, Save, audit, nové otevření,
skutečný Restore předchozí revize, kontrola komponent a ancestry, opětovné
otevření a audit. Tato zkouška je z prvního hustého slotu. Standardní
benchmark před Finals Restore neprovádí. Testy původního HTTP/SQLite
adaptéru zahrnují nezávislé kariéry a konkurenční journal. Aplikace sama
experiment nespouští.

Na popsaném stroji prošlo 82 testů za 257,18 s, 269 warnings, bez skipů.
Ruff a git diff --check prošly. Neproběhl celý release gate, Linux ani
dlouhodobý test paměti. Testy spuštěné bez zkompilovaného writeru mohou
vynechat procesní případy, takový běh nedokládá aktivní paralelismus.

PowerShell v čistém checkoutu měřeného SHA. Použít CPython 3.12, projektové
závislosti a pytest, pro měření navíc psutil v odděleném prostředí. Vytvořit
nový soukromý adresář mimo checkout. Logy neposílat na veřejný server.

```powershell
$env:PYTHONPATH = "src;."
$env:PYTHONUTF8 = "1"
$env:PYTHONHASHSEED = "0"
$env:BETA_ENGINE_MATCH_WORKERS = "0"
$env:SQUASH_GEN2_CPP_CANONICAL = "on"
$env:SQUASH_GEN2_SLOT_WORKERS = "1"
$env:SQUASH_GEN2_MAX_READERS = "1"
$env:SQUASH_GEN2_SERIAL_RESULT_BYTES = "1"
# Standardní sestavení při dostupném MSVC, případně lokální build dle #2352
python tools/build_gen2_canonical.py
python tools/build_gen2_canonical.py --check
python tools/bench_match_engine.py --profile
python tools/census_2370.py ../fax
foreach ($i in @(1,2,4,4,2,1)) {
    python tools/measure_live_2370.py ../fax $i >> ../gate.jsonl
    if ($LASTEXITCODE -ne 0) { throw "dense" }
}
python tools/recovery_2370.py ../fax
python -m pytest -q -o addopts= tests/tools/test_live_match_2370.py tests/experiment_gen2/test_gen2_benchmark_runner.py tests/domain/test_match_engine_hot_loop_determinism.py tests/domain/test_match_engine_performance_equivalence.py tests/domain/test_match_engine.py tests/domain/test_calendar_global_slot_contracts.py tests/core/test_rng.py tests/core/test_rng_derive_parity.py tests/api/test_gen2_internal.py --disable-warnings --tb=short
foreach ($i in @(1,4,4,1)) {
    python tools/early_2370.py $i >> ../abba.jsonl
    if ($LASTEXITCODE -ne 0) { throw "early" }
}
python tools/early_2370.py compare ../abba.jsonl
python -m ruff check tools/*2370.py tests/tools/test_live_match_2370.py
git diff --check e7063b788
```

Varianta mikroměření s explicitním nativním writerem po konfiguraci prostředí výše

```python
from types import SimpleNamespace
from tools.bench_match_engine import build_cases, run_benchmark
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer

configure_internal_runtime()
stats = {}
writer = configured_writer(SimpleNamespace(serial_encoding_stats=stats))
cases = build_cases()
with active_writer(writer):
    print(run_benchmark(cases), stats)
```
