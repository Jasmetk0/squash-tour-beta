# Čtečky historie a izolované regrese #2476

[Noční hlášení](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8180406211) zahrnuje dvě různé otázky kolem výkonu. Test obnovy zjišťuje, zda se otevřel další proces pro režim `load`. Dvojice testů velkých polí sdílí jeden postup sezónami. Před nimi jsme v místních testech našli ještě závislost počtu spekulativních čtení na načasování. Tyto tři výsledky je třeba posuzovat odděleně.

## Opravené pořadí při přednačítání

[Oprava `809985b26`](https://github.com/Jasmetk0/squash-tour-beta/commit/809985b26d1056b7ab647b0bf8eff57f58c2cc2b) a [měření](../../tools/gen2_perf_lab/results/20261229/recovery/reader-dispatch.json) nad původním [testem čteček](../../tests/experiment_gen2/test_load_readers.py). V testu je jedna pomocná čtečka zastoupena vláknem. Dva segmenty po 30 událostech, poslední požadovaný zápas v každém je ve 27. události. Původní mez 56 ponechává prostor pro jednu započatou úlohu navíc na segment.

| Načasování | Základ | Po opravě |
|---|---:|---:|
| 24 samostatných instancí fixture v jednom procesu | 23× 54, 1× 57 | 24× 54 |
| Před registrací první reakce na dokončení počkat na poslední již vloženou úlohu | 60 | 54 |
| Z toho před první registrací | 60 | 1 |

Původní konstruktor připojil callbacky až po odeslání všech úloh. Rychlá čtečka tak mohla dokončit celý segment včetně nepotřebného konce. Nyní se připojí callback po každém odeslání. Krátký zámek chrání požadované identifikátory a seznam dosud známých úloh segmentu. Odeslání, připojení callbacku i rušení probíhají mimo zámek. Požadavek dokončený během odesílání zachytí druhá kontrola. Rozběhnutou úlohu může fond dokončit.

Změna se týká jen pomocné práce při čtení. Index je vodítko. Při chybějící odpovědi čte a ověřuje potřebnou událost původní čtečka sama. Skutečné podmínky zapnutí, kapacita fondu, reakce na poškození souboru, plánování zápasů i Replay zůstaly beze změny. Tato zkouška dokládá ušetřené úlohy v daném souběhu. Neurčuje četnost v provozu ani zrychlení čtení celé sezóny.

- Ze [šesti nových případů](../../tests/experiment_gen2/test_gen2_load_reader_dispatch.py) selhaly čtyři s původním modulem. Kontrolní běh importoval zdroj přímo ze základu, nový test byl v dočasné kopii mimo oba checkouty.
- Na opravě prošlo všech 48 případů tří modulů včetně zrušení mezi zveřejněním a registrací callbacku, chyb, jiné větve, poškození, ztraceného potomka a skutečně uvázlého procesu. Nezávislá statická kontrola prověřila i přechod k místnímu ověření při neaktuálním indexu.
- Pro opakování použijte na Linuxu sestavení a závislosti z [metody](GEN2_DEEP_LAB_20261229.md). Pro pytest začněte v čerstvém prostředí bez přepínačů výkonového profilu. `BASE` a `LAB` jsou absolutní cesty ke dvěma checkoutům. Změny prostředí v následující smyčce zůstávají uvnitř jednotlivých procesů.

```bash
set -eu
cd "$LAB"
export PYTHONPATH=src:. PYTHONHASHSEED=0
taskset -c 2 python -m pytest -o addopts= -q -p no:cacheprovider \
  tests/experiment_gen2/test_{gen2_load_reader_dispatch,load_readers,archive_workers}.py
for tree in "$BASE" "$LAB"
do
  (
    cd "$tree"
    taskset -c 3 python - <<'PY'
from concurrent.futures import Future
from collections import Counter
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pytest
from tests.experiment_gen2 import test_load_readers as t

os.environ["SQUASH_GEN2_SHARED_FIELD_SETS"] = "verify"
assert Path(t.load_readers.__file__).resolve().is_relative_to(Path.cwd())

def trial(delayed):
    with TemporaryDirectory() as directory, pytest.MonkeyPatch.context() as mp:
        archive = t.archive.__wrapped__(Path(directory))
        career = t.career.__wrapped__(next(archive), mp)
        worker = t.child.__wrapped__(mp)
        child = next(worker)
        register = Future.add_done_callback
        before = []

        def observe(future, callback):
            if not before and getattr(getattr(callback, "func", None), "__name__", "") == "_finished":
                last = next(reversed(callback.func.__self__.futures.values()))
                last.result(timeout=3)
                before.append(len(child.asked))
            return register(future, callback)

        result = "pass"
        try:
            with patch.object(Future, "add_done_callback", observe if delayed else register):
                t.test_the_load_decodes_only_wanted_events_and_nobody_the_ones_after_them(career, child)
        except AssertionError:
            if len(child.asked) <= 56 or len(career[2]) != 2:
                raise
            result = "over limit"
        finally:
            worker.close()
            archive.close()
        return len(child.asked), result, tuple(before)

print(Counter(trial(False) for _ in range(24)))
print(trial(True))
PY
  )
done
```

Ovladač vypisuje i překročení limitu, aby je bylo možné spočítat. Původní test v pytestu zůstává závazný. Při běžném plánování se četnosti mohou měnit. Pro opakovatelnou regresi rozhodují řízené scénáře.

## Dva testy osmi velkých polí ve W52

[Záznam nočního runneru 3](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52416108389/job/162140017931) · [Porovnání zdrojů](https://github.com/Jasmetk0/squash-tour-beta/compare/a67574fa6f28b89820ff3126b68d9f07d05cae7f...6378e04be5c2934181ceaddc5a44e0369110d820) · [Místní průchody a výtah původního logu](../../tools/gen2_perf_lab/results/20261229/recovery/isolated.json).

Noční SHA `6378e04be` přidalo k `a67574fa6` pouze spouštěcí soubor workflow. Na runneru běžely tři skupiny testů najednou. Obě chyby při přípravě [testů kariéry](../../tests/api/test_gen2_ordinary_template_large_campaign.py) odkazují na jedinou fixture `played_large_campaign`. Uvnitř ní běží [procesy pro jednotlivé úseky](../../tests/api/test_gen2_ordinary_template_best_n.py) s limitem 1 200 s **pro každý zvlášť**. Součet přípravy u prvního testu na GitHubu byl 2 411,25 s. Už bylo potvrzeno 965 zápasů a první studený GET trval 65,675 s. Čas vypršel při úseku 53–78. Noční log v souvislosti s tímto souborem obsahuje i vzorek 8 212 MiB za skupinu testů a průběžné maximum celého runneru 13 811 MiB. Ani jedna z těchto hodnot není přesná špička samotného podprocesu 53–78.

### Izolované zopakování

Každá varianta se spustila v samostatném čistém checkoutu nad vlastní dočasnou kariérou. Python 3.11.16 z distribuce python-build-standalone, zamčené závislosti projektu, zdrojový modul zkompilovaný jednou pomocí GCC, stejný soubor ověřený v obou checkoutech. Proměnná `SQUASH_COMPILED_CANONICAL=off` odpovídá nočnímu jobu. Interní CLI si vybírá svůj zapisovač zvlášť. Nepřidávali jsme profil `fast`. Každé spuštění mělo k dispozici CPU 0 až 3 a nesdílelo běh s dalšími testovacími skupinami. Hostitel, distribuce Pythonu a stav systémové cache se od GitHubu liší.

| Checkout | Měřený úsek | Wall s | CPU s | Špička RSS stromu MiB | Špička PSS stromu MiB |
|---|---|---:|---:|---:|---:|
| `a67574fa6` | 1–26, dokončeno | 582,93 | 576,64 | 2 293,2 | 2 276,8 |
| `a67574fa6` | 26–53, timeout | 1 199,74 | 1 174,33 | 4 910,0 | 4 894,4 |
| `a67574fa6` | Celý pytest | 1 810,83 | 1 778,24 | 4 910,0 | 4 894,4 |
| `809985b26` | 1–26, dokončeno | 596,05 | 589,39 | 2 289,8 | 2 273,4 |
| `809985b26` | 26–53, timeout | 1 199,78 | 1 175,59 | 4 844,4 | 4 827,7 |
| `809985b26` | Celý pytest | 1 827,99 | 1 796,34 | 4 844,4 | 4 827,7 |

V řádku pro celý pytest je wall do ukončení procesu a CPU podle `RUSAGE_CHILDREN`, včetně ukončených potomků započtených při čekání. U dílčích úseků je uveden rozdíl posledního a prvního vzorku procesu, CPU je poslední pozorovaný součet uživatelského a systémového času daného procesu. Proto může naměřená doba těsně zaostat za limitem 1 200 s. RSS a PSS jsou nejvyšší pozorované součty v celém stromu po dobu přítomnosti procesu. Dodatečný sloupec v datech `rss_kib` uvádí jeho vlastní RSS. Interval 250 ms zahrnuje navíc čas čtení údajů z OS. Vzorkování může minout krátké špičky.

Oba izolované průchody skončily v přípravě fixture při úseku 26–53. Vždy dvě chyby při přípravě, žádné ověřené dokončení druhé sezóny ani Replay. Na základu proběhlo potvrzení W52 s 478 zápasy v daném úseku za 1 119,459 s od vstupu do `_advance`. Na kandidátovi byl poslední vypsaný bod W34. Dílčí časy začínají až po restartu a ověření vybrané šablony. Ani v jednom průchodu nebyl vypsán dokončený přechod sezóny. Nebyl spuštěn kapacitní zásah. Samotné odstranění souběhu ostatních skupin k úspěchu na tomto stroji nestačilo. Ze dvou ukončených běhů nelze vyčíslit časovou změnu celého testu.

### Poslední potvrzená revize a přechod po přerušení

Na základu jsme po ukončení procesu uchovali uzavřenou soukromou kopii SQLite včetně souborů `-wal` a `-shm`. Veškeré následující čtení i pokus o pokračování proběhly na dalších kopiích. Otisky původních tří souborů zůstaly beze změny.

- SQLite `integrity_check` vrátil `ok`, `foreign_key_check` žádnou chybu. Původní `l5store._authenticated_bytes` a ověření UTF-8 uspěly u 1 173 těl, celkem 1 145 636 509 B po rozbalení. Navazuje všech 142 hlaviček až po shodnou revizi a kořen větve. Poslední uložený příkaz byl `confirm-result` pro `confirm-synthetic-large-0-4`. Uloženo 51 přechodů týdne, 45 slotů, 40 vstupů a losů a 5 potvrzení. Přechod sezóny uložen nebyl.
- Kandidát `809985b26` nad původním stavem úspěšně provedl **jen tento jeden zbývající příkaz**. Po otevření a ověření balíčku na S1 W52 zavolal původní `_exec_and_save` s akcí `season-transition`, ID `open-w53` a pevným novým ID Save odvozeným z dosavadního kořene. ID tímto způsobem volí pouze diagnostika na dočasné kopii. Následuje opětovné ověření balíčku a výsledného stavu Tour.
- Otevření trvalo **153,79 s**. Přechod 96,47 s wall a 96,12 s CPU. Z toho náhled 95,87 s, provedení 0,44 s a Save 0,16 s. Druhý čerstvý proces otevřel novou revizi za 157,74 s, potvrdil S2 W01, stejné ID revize 143, kořen, rodičovský kořen, otisk Tour a checkpointu. Nejvyšší jednotlivé RSS činilo 5 711 MiB. SQLite po uložení znovu prošla kontrolou a nezbyl rozpracovaný Draft.
- Samostatný pokus má navíc plný restart. Jeho čas nelze přičíst k době ukončené fixture. Kontrola dokládá čitelnost poslední uložené historie na kandidátovi a úspěšné pokračování o jeden krok. Ověření dalších týdnů a Replay zůstává otevřené. Při další diagnostice oddělit náhled přechodu a načtení historie. Časový limit ponechat při hodnocení výsledků testu.

Chcete-li tento dílčí krok zopakovat po shodném přerušení, nejdříve ověřte, že žádný proces nemá úložiště otevřené, že celý adresář s případným WAL byl zkopírován a že poslední akcí je potvrzení W52 ještě před přechodem. Nepoužívejte režim `immutable=1` nad neuzavřeným WAL. Použijte totožný [postup otevření a kontroly výběru](../../tests/support/ordinary_template_season_runner.py) jako v `main` a následující jediný krok na pracovní kopii. Při jiném okamžiku přerušení nelze stejný výchozí stav předpokládat.

```python
from tools.bench_fax_v03_full_season import _exec_and_save

assert runtime.header["sequence"] == 142
assert (runtime.state.week.season_index, runtime.state.week.week) == (0, 52)
parent = runtime.head_root
timers = {}
_exec_and_save(
    runtime, "season-transition", "open-w53",
    save_id="template-save-" + parent[:32], timers=timers,
)
assert runtime.header["parent_root"] == parent
assert (runtime.state.week.season_index, runtime.state.week.week) == (1, 1)
print(runtime.head_root, runtime.header["sequence"], timers)
```

### Příkazy k ověření

Použijte běžné čisté prostředí se zamčenými závislostmi pro Python 3.11.16 v aktivním virtuálním prostředí. `BASE` a `LAB` jsou absolutní cesty ke zdrojům, `OBSERVER` je cesta k samostatnému interpretu s volitelným `psutil==7.2.2`. Při porovnání použijte shodný ověřený nativní modul pro verzi 3.11 v obou checkoutech. Vyberte nový dočasný adresář. Ověřte nejdřív volnou paměť a disk. Zde se dohlíželo na součet RSS do 12 400 MiB a rezervu aspoň 1 750 MiB dostupné paměti a 2 050 MiB disku. Původní příkazy testů i všechny limity zůstávají zachované.

```bash
set -eu
out=$(mktemp -d)
export PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_COMPILED_CANONICAL=off
unset GITHUB_EVENT_NAME
for arm in base candidate
do
  (
    if test "$arm" = base; then cd "$BASE"; else cd "$LAB"; fi
    python -I tools/build_gen2_canonical.py --check
    status=0
    taskset -c 0,1,2,3 "$OBSERVER" "$LAB/tools/gen2_perf_lab/tree_sample.py" \
      --json-out "$out/$arm-tree.json" -- python -m pytest -o addopts= \
      -m 'not long_season' -q --tb=short -ra --durations=20 -p no:cacheprovider \
      --basetemp="$out/$arm" --junitxml="$out/$arm.xml" -s \
      -k native_w52_eight_large_fields tests/api/test_gen2_ordinary_template_large_campaign.py \
      > "$out/$arm.log" 2>&1 || status=$?
    printf '%s exit=%s\n' "$arm" "$status"
  )
done
```

Skript zachovává návratový kód každého pytestu ve výpisu a JSON, aby bylo možné vyhodnotit i druhou variantu při neúspěchu první. Jediným důkazem úspěchu obou testů by byl běh obou zvolených případů bez chyby včetně `_replay_from_root`. Žádný zdejší výsledek nemění pravidla akceptace.

## Ověření šesti režimů obnovy

V [původním testu](../../tests/experiment_gen2/test_recovery_career.py#L72-L89) se před každým vyhodnocením vytvoří jedna kontrolní instance `_LoadReaders`. Při zapnutém `load` vyžaduje test alespoň jednu další. Počet konstruktorů není počet procesů. V [místních datech](../../tools/gen2_perf_lab/results/20261229/recovery/isolated.json) jsou u každé varianty i povolené počty pomocníků, dostupná paměť v MiB a procesorový rozpočet. Původní `exercise_switches` zůstal včetně všech asercí. Pozorovatel obalil `exercise`, zaznamenal `started.call_count` těsně po jeho návratu a při volání `_children` předal zpět původní hodnotu. Nevyžadoval dodatečné procesy. Zprávy o neplatných tělech vznikají při řízeném poškození kopií uvnitř testu.

| Zdroj | Dostupná CPU | Režimy | Volání konstruktoru v pořadí režimů | Výsledek |
|---|---:|---|---|---|
| Základ | 4 | off, both, process, stored, load, load-process | 1, 1, 1, 1, 12, 3 | 6/6 prošlo |
| Kandidát | 4 | off, both, process, stored, load, load-process | 1, 1, 1, 1, 12, 3 | 6/6 prošlo |
| Základ | 1 | load | 1 | Aserce počtu selhala |
| Základ | 1 | load-process | 1 | Aserce počtu selhala |

Všech 14 návratových hodnot `exercise` mělo identický SHA-256 `d81bb79d4dce2b988a86778305d6c2c4f999b71dd58e8961358747d55fe87815` po `json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()`. Platí i pro dvě negativní kontroly, kde následně selhala aserce na řádku 87. Výsledek zahrnuje otisk zdroje, hlavu a kontroly obnovy, větvení, opětovného otevření a návaznosti příkazů. Přepínač `--replay` se ve vybrané šestici nepoužívá. Měření na jednom CPU probíhala souběžně s kontrolou kandidáta na jiných CPU, výsledky slouží pouze k porovnání chování. V prvním čtyřprocesorovém běhu A dokončil pozorovaný proces všech šest režimů s kódem 0. Nadřazený shell po něm ohlásil kód 1 i při samostatném pokusu s `set -eu` a `exit 0`. Záznam stavu proto uvádí přímo návratový kód pozorovaného procesu.

**Vysvětlení místní chyby.** [Rozpočet čteček](../../src/beta_engine/experiment_gen2/inspection_budget.py) omezuje souběh i podle afinity. [Otevírání](../../src/beta_engine/experiment_gen2/load_readers.py#L85-L91) rezervuje jeden procesor pro rodiče. Při afinitě na jedno CPU tedy i s více než 10 GiB dostupné paměti vyšlo nulové povolení pro pomocníky ve všech 11 a 6 rozhodnutích. Při čtyřech CPU byly v obou verzích povoleny tři. Také dostupná paměť pod 4 608 MiB stačí k vyloučení pomocníka při současných hodnotách 2 048 + 2 × 1 280 MiB. Na Linuxu se při známé kvótě bere v úvahu i rozdíl limitu cgroup a současného využití včetně souborové cache.

Noční log neobsahuje rozhodnutí o rozpočtu v okamžiku aserce. Přesná příčina na GitHubu zůstává otevřená. Před integrací ověřit na stroji s doloženým rozpočtem zvlášť skutečné spuštění pomocníků i bezpečné sériové zpracování. Zachovat stávající mez paměti a samostatný důkaz, že paralelní cesta opravdu běžela.

### Reprodukce na Pythonu 3.11.16

Pro obě kladné kontroly použít stejné prostředí jako u W52. Pro dvě záporné kontroly použít původní checkout. Poslední dva příkazy se vyhodnocují samostatně, u obou se očekává chyba aserce na řádku 87.

```bash
export PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_COMPILED_CANONICAL=off
unset GITHUB_EVENT_NAME
for src in "$BASE" "$LAB"
do
  (
    cd "$src" || exit 1
    taskset -c 0,1,2,3 python -m tests.experiment_gen2.test_recovery_career \
      --switches=off,both,process,stored,load,load-process
  ) || exit 1
done
cd "$BASE" || exit 1
for mode in load load-process
do
  status=0
  taskset -c 4 python -m tests.experiment_gen2.test_recovery_career \
    --switches="$mode" || status=$?
  printf '%s exit=%s\n' "$mode" "$status"
done
```

## Závěrečný výběr testů na Pythonu 3.12.14

[Souhrn z JUnit XML](../../tools/gen2_perf_lab/results/20261229/qa.json) obsahuje soubory v pořadí testování, počty případů, časy, výjimky a SHA-256 seřazených jmen v každé skupině. Závěrečné čtyři skupiny běžely v čistém checkoutu `809985b26d1056b7ab647b0bf8eff57f58c2cc2b`. Skupina čteček proběhla ještě při přípravě commitu `809985b26`. Testy mají samostatné dočasné adresáře. Část skupin běžela ve stejnou dobu. Časy v tabulce slouží pouze k plánování opakování.

| Skupina | Prošlo / celkem | Selhání | Chyby | Přeskočeno | Varování | Sekundy |
|---|---:|---:|---:|---:|---:|---:|
| Historie, checkpointy, obnovy, Replay a odolnost L5 | 453 / 453 | 0 | 0 | 0 | 787 | 1 749,12 |
| Portable včetně přenosu a poškození | 279 / 279 | 0 | 0 | 0 | 2 401 | 905,15 |
| Všech 19 nových testovacích modulů větve | 339 / 339 | 0 | 0 | 0 | 246 | 288,67 |
| Legacy Saved, RNG v3, komprese, ověření hlav, uzavřené projekce a zápasy | 105 / 105 | 0 | 0 | 0 | 8 | 512,47 |
| Samostatné ověření čteček před commitem | 48 / 48 | 0 | 0 | 0 | 0 | 34,34 |

Všech **1 049 různých případů** prošlo. Po commitu proběhlo 1 176 spuštění. S předchozí samostatnou kontrolou čteček je součet skupin 1 224. Údaj o různých případech odstraňuje překryvy podle plného jména včetně parametrů. Ve čtyřech skupinách po commitu je také celá množina zkoušek čteček. Dvě chyby přípravy dvousezónního W52 na každé variantě v Pythonu 3.11.16 a obě záporné kontroly s jedním CPU stojí mimo tuto tabulku. Celý testovací plán projektu se nespouštěl.

### Dřívější chyby a opakování

- Při prvním rozsáhlejším průchodu historií prošlo 434 ze 436. `test_reference_backup_restore_real_continuation` vyžaduje čistý checkout, který v době vývoje nebyl k dispozici. Samostatně v čistém checkoutu prošly 2/2 za 316,00 s. U `test_native_recovery_career` při afinitě na jedno CPU selhal požadavek dalšího konstruktoru. Samostatné opakování s kapacitou pro pomocníky prošlo za 197,74 s. Závěrečná skupina historie zahrnuje přesně původních 436 jmen a 17 dalších případů sondy obnovy.
- V porovnání s předchozí skupinou Portable zůstalo všech 273 původních jmen. Přibylo šest kontrol pracovních kopií v `test_gen2_portable_saved_probe.py`. Všech šest je také ve skupině nových testů.
- Záporná kontrola spravovaného přepnutí Adminu před uvolněním stavu prokázala živé reference po uzavření aplikace. Totožný případ po změně prošel. [Podrobnosti](GEN2_LAB_ADMIN_20261229.md) odlišují zánik objektů od skutečně vrácené paměti.
- Ruff 0.17.8 prošel u 36 nových souborů Pythonu. V devíti upravených souborech bylo při porovnání podle cesty, kódu a zprávy 60 nálezů před změnou a 59 po ní, bez nového nálezu v tomto porovnání. Zbývají původní I001, BLE001 a SIM102. Plošný lint tedy není zelený.

### Zopakování závěrečného výběru

Začněte v čistém checkoutu laboratoře s nativním modulem a závislostmi podle [hlavní zprávy](GEN2_DEEP_LAB_20261229.md). Zachovejte samostatný proces na skupinu a dostatečný rozpočet pro čtečky. Identifikátory dostupných CPU na jiném hostiteli upravte při zachování počtu. Sekvenční provedení usnadní diagnostiku. Varování jsou započtena i při potlačeném výpisu. Postup nezasahuje do nastavení CI.

```bash
set -eu
cd "$LAB"
export PYTHONPATH=src:. PYTHONHASHSEED=0
python -I tools/build_gen2_canonical.py --check
python - <<'PY'
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

report = json.loads(Path("tools/gen2_perf_lab/results/20261229/qa.json").read_bytes())
assert subprocess.check_output(["git", "rev-parse", "HEAD:src"], text=True).strip() == report["src"]
assert not subprocess.check_output(["git", "status", "--porcelain"])
errors = []
for key, group in report["suites"].items():
    cpus = ",".join(map(str, group["cpus"]))
    with tempfile.TemporaryDirectory(prefix=key + "-") as folder:
        result = subprocess.run(
            ["taskset", "-c", cpus, sys.executable, "-m", "pytest", "-o", "addopts=",
             "-q", "--disable-warnings", "--durations=12", "-p", "no:cacheprovider",
             *group["file_order"]],
            env={**os.environ, "TMPDIR": folder},
        )
        if result.returncode:
            errors.append((key, result.returncode))
if errors:
    raise SystemExit(errors)
PY
```
