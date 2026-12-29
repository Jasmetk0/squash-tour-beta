# Experimenty se zápasy na integrovaném buuk · 29. 12. 2026

[Základ a metodika](GEN2_MATCH_PROFILE_20261229.md) vymezují vstupy, počty
logů, otisky i hostitele. Všechny pokusy proběhly v izolovaných kopiích.
Žádný nemění výchozí aritmetiku, kompilátor ani uloženou historii.

## Volitelná matematika v3

**Nejsilnější signál má stávající nativní aritmetika v3.** Na témže
binárním modulu Zig zkrátila výpočet 24 zápasů ve všech čtyřech párech.
Medián změny wall byl −12,94 % a CPU −12,96 %. Má smysl párová zkouška
na celém týdnu s ověřením historie. Tato čísla nelze přenést na sezónu.

[Data a profily](../../tools/gen2_perf_lab/results/20261229/match/compilers.json)
obsahují dva překlady týchž zdrojů. Modul GCC 14.2.0 má 217 176 B,
Zig 0.13.0 s Clangem 18.1.6 má 5 850 880 B. Jen druhý zde splnil podmínky
[`math_fast.hpp`](../../src/beta_engine/experiment_gen2/math_fast.hpp)
pro celočíselnou aritmetiku Q160 s `_BitInt(384)`. Všude běžel nativní
RNG, writer a zaokrouhlení. Srovnání překladačů zahrnuje i rozdíly v těchto
funkcích. Poslední řádek proto izoluje pouze vliv matematického backendu
na stejném modulu Zig.

| A → B | Wall s | CPU s | Max. RSS MiB | Zápasů/s | Δ wall / CPU v párech | Rychlejší B |
|---|---:|---:|---:|---:|---:|---:|
| V3 GCC → Zig, první série | 1,432 → 1,368 | 1,422 → 1,346 | 198,30 → 197,10 | 16,76 → 17,54 | −3,14 / −0,80 % | 2/4 |
| Legacy GCC → Zig, kontrola | 0,940 → 0,948 | 0,940 → 0,947 | 198,19 → 197,28 | 25,52 → 25,31 | −2,12 / −2,78 % | 2/4 |
| V3 GCC → Zig, opakování | 1,145 → 0,885 | 1,145 → 0,885 | 198,43 → 197,16 | 20,96 → 27,11 | −24,74 / −24,74 % | 4/4 |
| V3 Zig, Python Q160 → C++ Q160 | 1,161 → 1,044 | 1,161 → 1,032 | 197,42 → 196,98 | 20,67 → 22,98 | −12,94 / −12,96 % | 4/4 |

Každá série je AB BA BA AB v čerstvých procesech, každý s jedním
zahřátím a třemi měřenými průchody. První A a první B navíc samostatně
profilují. Absolutní časy jsou mediány dvanácti vzorků na stranu. Δ je
medián čtyř samostatných procentních změn B vůči A uvnitř dvojic,
kde každý proces zastupuje jeho medián. Znaménko se proto může lišit od
porovnání všeobecných mediánů. Počty výher vyšly stejně pro wall i CPU.

V první sérii v3 se část měření na CPU 1 kryla s jinou úlohou na stejném
jádře. Druhá série měla vyhrazené jádro, hostitel byl nadále sdílený.
Rozsah Δ wall v párech druhé série byl −28,44 až −5,64 %, v izolované
aritmetice −16,44 až −2,84 %. Z toho nelze připsat celý efekt překladu
matematice. Legacy bez v3 aritmetiky nemá spolehlivý přínos. Malé rozdíly
RSS nepovažujeme za prokázanou úsporu paměti.

### Co se skutečně spustilo

V profilech izolované aritmetiky klesl podíl `sport_arithmetic.exp`
z 8,03 na 2,44 %, `stamina_power` ze 7,30 na 1,67 % a `total` ze 4,51
na 2,79 %. Z 41 845 volání `numerics_v3._poly` nezůstalo žádné.
Samostatné počítání přímo na vstupu do C++ během `verify` ukázalo
35 923 volání `fast_exp`, 18 166 `fast_power` a 9 006 `fast_log`.
Python dokončil 48 z 23 345 volání `fast_total` a 4 260 z 215 002
`round_places`, když nativní funkce vrátila `None`.

V obou kontraktech každý průchod včetně profilování odpovídal úplnému
otisku Pythonu, také počty a bajty zápisů souhlasily. Při samostatném
ověření Zig proti referenci prošlo všech 6 667 zápisů legacy a 6 457 v3.
Stejných 24 zápasů v3 se shodovalo také při přepočtu s `replay=True`,
`PortableRngV3` a vypnutým writerem. Žádné z pozorovaných nativních
volání při něm nenastalo. Tato kontrola pokrývá výpočet zápasů.
Obnova databáze a přehrání kariéry vyžadují zvláštní měření.

Deset dodatečných vstupů z `edge_case_outputs` pokrylo i zranění,
skreče a průběžné stavy krokovaných zápasů. V obou kontraktech se
shodovaly kompletní výstupy Pythonu a Zig v režimu `verify`, v legacy
také s původním `GOLDEN_EDGE_CASES`. Legacy zahrnulo 364 rally a 170
otisků krokovaných stavů či výstupů, v3 obsahovalo 354 rally a 98 otisků.
Podrobnosti jsou v `zig_edge_checks` v datech překladů.

## Dva experimenty s výpočtem rally

[Jednotlivé průchody a profily](../../tools/gen2_perf_lab/results/20261229/match/rally.json)
pocházejí ze samostatného pokusu na GCC se stejnou binárkou a vstupy.
A je původní kód. B ukládá nejvýše dva výsledky `counter_fit`
podle neměnných dvojic stylových os, vždy jen uvnitř jednoho setu.
C přebírá experiment `rally_logit.patch` ze starší větve a počítá logit
základní pravděpodobnosti jen jednou v každé rally. Všechny varianty
uchovaly otisky, počty událostí i počet zapsaných bajtů.

| Kontrakt | Změna | Volání A → pokus | Max. RSS MiB A → pokus | Δ wall / CPU v blocích | Výhry ze šesti, wall / CPU |
|---|---|---:|---:|---:|---:|
| Legacy | B | 2 686 → 406 | 198,20 → 199,86 | +6,70 / +6,75 % | 2 / 2 |
| Legacy | C | 8 849 → 1 343 | 198,20 → 200,65 | +2,87 / +0,91 % | 3 / 3 |
| V3 | B | 2 602 → 428 | 198,37 → 198,35 | +6,37 / +4,88 % | 1 / 0 |
| V3 | C | 9 006 → 1 301 | 198,37 → 198,32 | +3,25 / +1,88 % | 3 / 3 |

Použili jsme všech šest pořadí A, B a C. Každý nový proces zahrnuje
zahřátí, tři vzorky a v prvním bloku i dodatečný profil. Změny jsou
mediány šesti relativních změn vůči A v témže bloku. Například u B
na legacy sahá Δ wall od −17,35 % po +38,61 %. Výrazně méně
volání nestačilo k prokázání stabilní úspory času celého zápasu.
Oba pokusy zůstávají mimo kandidáta.

## Reprodukce překladů

Spusťte bloky po sobě v samostatném Bashi z kořene repozitáře,
ve stejném prostředí jako základ, navíc s programem
`zig` verze 0.13.0 v PATH. Druhý překlad vzniká pouze v dočasné kopii.
Vlastní hash binárky se může lišit například kvůli adresářům sestavení.

```bash
set -eu -o pipefail
export PYTHONPATH=src:. PYTHONHASHSEED=0
ulimit -v 1048576
taskset -pc 1 $$ >/dev/null
repo=$PWD
out=$(mktemp -d)
rev=593c80839581e058eaf8316c20e422b6be95e4fe
for dir in gcc zig; do
    mkdir "$out/$dir"
    git archive "$rev" src tests scripts tools pyproject.toml | tar -xf - -C "$out/$dir"
done
(cd "$out/gcc" && python tools/build_gen2_canonical.py && python tools/build_gen2_canonical.py --check)
(
    cd "$out/zig"
    python -m tools.rng_v3.build --loader --zig
    cp build/rng-v3/loader/experiment_gen2/_g2_canonical.* src/beta_engine/experiment_gen2/
    python tools/build_gen2_canonical.py --check
)
for stream in v3 legacy; do
    (cd "$out/zig" && python -m tools.gen2_perf_lab.match_dispatch "$stream" verify --repeats 1) > "$out/$stream-verify.json"
done
for group in pilot negative_control repeat arithmetic_only; do
    stream=v3
    if [ "$group" = negative_control ]; then stream=legacy; fi
    i=0
    for arm in A B B A B A A B; do
        i=$((i+1))
        dir=zig
        if [ "$arm" = A ] && [ "$group" != arithmetic_only ]; then dir=gcc; fi
        (cd "$out/$dir" && python - "$stream" "$arm" "$group" "$i" "$out" <<'PY'
from contextlib import nullcontext
import json
from pathlib import Path
import sys
from unittest.mock import patch
from beta_engine.experiment_gen2 import native_math
from tools.gen2_perf_lab.match_dispatch import trial

stream, arm, group, i, out = sys.argv[1:]
fallback = group == "arithmetic_only" and arm == "A"
with patch.object(native_math, "_checked", return_value=None) if fallback else nullcontext():
    report = trial(stream, "native", 3, profile=int(i) < 3)
assert report["native_sport_math"] == (stream == "v3" and arm == "B")
reference = json.loads((Path(out) / f"{stream}-verify.json").read_text())
assert report["witness"] == reference["witness"]
(Path(out) / f"{group}-{i}-{arm}.json").write_text(json.dumps(report))
PY
        )
    done
done
```

Doplňující testy pokryly bitové vektory, hranice, sériové i paralelní
výpočty, historické otisky, gameplany a celé logy. Prošlo všech 216.

```bash
cd "$out/zig"
python -m tools.rng_v3.build --zig
PYTHONPATH="$PWD/build/rng-v3:$PWD/src:$PWD" TEST_RNG_V3_LOADER=1 \
    TEST_RNG_V3_NATIVE=1 TEST_V3_MATH_FAST=1 python -m pytest -q -rs -o addopts= \
    tests/core/test_{numerics_v3,portable_rng_v3,rng_v3_loader,rng_v3_numerics}.py \
    tests/experiment_gen2/test_{gen2_match_rng,gen2_match_rounding,perf_lab_dispatch}.py \
    tests/domain/test_{match_engine_performance_equivalence,match_engine_hot_loop_determinism}.py \
    tests/domain/test_{match_gameplans,rally_control,match_timeline,match_stamina,match_rally_log}.py
```

V témže adresáři lze zopakovat samostatnou kontrolu počtů, předání
Pythonu a přepočtu zápasů. Obaly funkcí se přidávají jen v tomto novém
procesu. Čítače se vynulují po ověření nativních konstant.

```bash
python - <<'PY'
import json
import os
from collections import Counter
from contextlib import ExitStack
from unittest.mock import patch
from tools.gen2_perf_lab import match_dispatch as probe
from beta_engine.experiment_gen2 import native_math

stream = probe.selected_stream(probe.VERSION, probe.ROOT_SEED, probe.numerics_v3.VERSION)
cases = [probe.bench._snapshot(probe.bench.context_for(*x[:-1]), x[-1], None)
         for x in probe.bench.match_set()]
calls, fallback = Counter(), Counter()

def observe(f):
    def run(*args):
        value = f(*args)
        calls[f.__name__] += 1
        if value is None:
            fallback[f.__name__] += 1
        return value
    return run

with ExitStack() as stack:
    stack.enter_context(patch.dict(os.environ, probe._settings("verify")))
    module = probe.native_module()
    assert module.enable_sport_math()
    for name in ("fast_log", "fast_exp", "fast_cos", "fast_sqrt", "fast_power", "fast_total", "round_places"):
        stack.enter_context(patch.object(module, name, observe(getattr(module, name))))
    writer = probe._writer("verify")
    native_math._checked.cache_clear()
    with probe.active_writer(writer), probe.active_match_rng(stream=stream):
        assert probe.accelerator(stream, replay=False) is not None
        calls.clear()
        fallback.clear()
        witness = probe._check_dispatch(cases, stream, module, "verify")
        assert witness["sha256"] == "055d2fe49b90254b0fdc49882f04f5bd87d99bf688335da1925f67fb2381b392"
        assert calls["fast_exp"] > 0 and calls["fast_power"] > 0
        actual = dict(calls)
        counted = dict(fallback)
    with probe.active_writer(None), probe.active_match_rng(stream=stream, replay=True):
        assert probe.accelerator(stream,replay=True) is None
        assert probe.match_rounder(replay=True) is round
        assert probe.match_rng_source.get().make is probe.PortableRngV3
        calls.clear()
        probe._check_result(cases, probe._play(cases), witness)
        assert not calls
    native_math._checked.cache_clear()
print(json.dumps({"witness":witness,"writer":writer.stats,"native_calls":actual,
                  "fallback":counted,"replay_native_calls":dict(calls)}))
PY
```

Ověření mezních stavů ve stejné kopii Zig používá původní otisky
a scénáře z [testů shody](../../tests/domain/test_match_engine_performance_equivalence.py).

```bash
python - <<'PY'
import os
from unittest.mock import patch
from tools.gen2_perf_lab import match_dispatch as probe
from tests.domain.test_match_engine_performance_equivalence import GOLDEN_EDGE_CASES

v3 = probe.selected_stream(probe.VERSION, probe.ROOT_SEED, probe.numerics_v3.VERSION)
for stream in (None, v3):
    digests = []
    for mode in ("python", "verify"):
        with patch.dict(os.environ, probe._settings(mode)):
            writer = probe._writer(mode)
            with probe.active_writer(writer), probe.active_match_rng(stream=stream):
                actual = probe.accelerator(stream, replay=False) is not None
                assert actual == (stream is not None and mode == "verify")
                digests.append(probe.bench.digest(probe.bench.edge_case_outputs()))
    assert digests[0] == digests[1]
    if stream is None:
        assert digests[0] == GOLDEN_EDGE_CASES
    print(stream, digests[0])
PY
```

## Reprodukce pokusů s výpočtem rally

Z kořene repozitáře ve stejném samostatném Bashi jako u překladů.
V proměnné `out` je původní kopie `gcc`. Z historického refu je potřeba
pouze uvedený patch. V JSON jsou i identifikátory obou upravených souborů.

```bash
cd "$repo"
cp -R "$out/gcc" "$out/fit"
cp -R "$out/gcc" "$out/logit"
git -C "$out/fit" apply --unidiff-zero <<'PATCH'
--- a/src/beta_engine/domain/matches/match_engine.py
+++ b/src/beta_engine/domain/matches/match_engine.py
@@ -4,0 +5 @@
+from functools import lru_cache
@@ -1141,0 +1143,3 @@
+        # The frozen input axes can change only with a gameplan revision.
+        # Keep both directions for this set. A changed pair always misses.
+        counter_fit = lru_cache(maxsize=2)(gameplans.counter_fit) if gameplan_applied else None
@@ -1149,0 +1154 @@
+                    fit=counter_fit,
@@ -1966,0 +1972 @@
+        fit=None,
@@ -2002 +2008 @@
-            counter_fit = effective.counter_fit(
+            counter_fit = (fit or effective.counter_fit)(
PATCH
git show e9eaed03902d58681f63661eb80d1c0974ed6bf1:tools/gen2_perf_lab/rally_logit.patch |
    git -C "$out/logit" apply
for stream in legacy v3; do
    i=0
    for dir in gcc fit logit  logit fit gcc  fit logit gcc  gcc logit fit  logit gcc fit  fit gcc logit; do
        i=$((i+1))
        if [ "$i" -le 3 ]; then opt=--profile; else opt=; fi
        (cd "$out/$dir" && python -m tools.gen2_perf_lab.match_dispatch "$stream" native --repeats 3 $opt) > "$out/$stream-$i-$dir.json"
    done
done
python - "$out" <<'PY'
import json
import sys
from pathlib import Path
d = Path(sys.argv[1])
for stream in ("legacy", "v3"):
    expected = json.loads((d / f"{stream}-verify.json").read_text())["witness"]
    for folder in ("gcc", "fit", "logit"):
        reports = list(d.glob(f"{stream}-[0-9]*-{folder}.json"))
        assert len(reports) == 6
        assert all(json.loads(p.read_text())["witness"] == expected for p in reports)
PY
```
