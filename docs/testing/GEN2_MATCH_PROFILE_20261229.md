# Match Engine a RNG na integrovaném buuk · 29. 12. 2026

**Interní profil pro koordinátora a Claudea.** Zdroj
`a67574fa6f28b89820ff3126b68d9f07d05cae7f`, strom `src`
`ec61fdb89500e16e25bf80d94c527ec864329960`. Měřicí nástroj je ve
`593c80839581e058eaf8316c20e422b6be95e4fe` se stejným stromem `src`
a stejným blobem nástroje jako v izolovaném měření. Tabulky zachycují
už integrované přepínače. Nastavení produktu zůstává stejné.
[Další měření a kontrola aritmetiky v3](GEN2_MATCH_TRIALS_20261229.md)
oddělují vliv druhého překladu a samotné matematiky.

## Kde se tráví čas

Jedno opakování hraje 24 různých zápasů z
[`match_set`](../../scripts/benchmark_match_engine.py) se čtyřmi BO3 a dvaceti BO5.
Každý vstup projde skutečnou funkcí `calendar_global_slots._simulate_slot_match`
se seedem, kotvou snapshotu a zdravými profily hráčů. Čas zahrnuje vytvoření kompletních
výsledků a všech logů včetně kontrol a otisků. Příprava vstupů, kontrolní
serializace výsledků a výpočet statistik jsou mimo časovač. Samostatný slot
obsahuje i další práci s hráči, validaci, kompakci, historii a Save.

| Kontrakt zápasu | Cesta | Wall s, medián [rozsah] | CPU s | Špička MiB | Zápasů/s | Rally/s |
|---|---|---:|---:|---:|---:|---:|
| Legacy | Python | 2,019 [1,700–2,155] | 1,848 | 196,91 | 11,89 | 665 |
| Legacy | Jen C++ RNG | 1,360 [1,143–1,600] | 1,320 | 197,92 | 17,65 | 988 |
| Legacy | C++ RNG, zápis a zaokrouhlení | 0,885 [0,778–1,043] | 0,856 | 198,26 | 27,11 | 1 517 |
| Opt-in v3 | Python | 2,119 [1,971–2,331] | 1,947 | 196,74 | 11,33 | 614 |
| Opt-in v3 | Jen C++ RNG | 1,772 [1,741–2,002] | 1,710 | 198,14 | 13,54 | 734 |
| Opt-in v3 | C++ RNG, zápis a zaokrouhlení | 1,306 [1,178–1,666] | 1,165 | 198,25 | 18,37 | 996 |

[Jednotlivé běhy a profily](../../tools/gen2_perf_lab/results/20261229/match/dispatch.json).
Pro každý kontrakt zvlášť pořadí A B C C B A. V každém novém procesu jeden
zahřívací průchod a tři měřené, celkem šest vzorků na řádek. Mediány času
jsou nezávislé. Propustnost je počet dělený mediánem wall. Špička je vyšší
z obou procesních maxim včetně importů, zahřátí a kontrol před profilováním.
Obě nativní cesty zvyšují propustnost. Úspora RSS se zde neprokázala.
Rozptyl je významný, souběžné úlohy běžely na jiných CPU stejného hostitele.

Linux x86_64, AMD EPYC 9V74, afinita CPU 1, kvóta 4 jader, 16 GiB RAM,
limit virtuální paměti měřicího procesu 1 GiB. CPython 3.12.14,
Pydantic 2.14.2, Fast CI lock, GCC 14.2.0. Všechny varianty používají
stejnou krátkou pauzu cyklického GC jako krok L5 v profilu fast. GCC zde
podporuje nativní RNG, writer i round. `enable_sport_math()` vrací False,
takže volitelná matematika Q160 ve v3 běží v Pythonu. Python v3 používá
ověřený generátor slov z `_random`.

### Samostatný cProfile

První proces každé varianty profiluje po časech ještě celý stejný soubor
zápasů a znovu ověřuje výsledek. Podíly v tabulce patří variantě C.
Zahrnují volané funkce, takže se překrývají. Samotné profilování přidává
režii. Uvedené podíly slouží k výběru experimentů.

| Funkce | Legacy, volání | Podíl | V3, volání | Podíl |
|---|---:|---:|---:|---:|
| `_simulate_hidden_control_rally` | 1 343 | 32,94 % | 1 301 | 36,00 % |
| Pydantic `validate_python` | 93 043 | 22,72 % | 91 618 | 22,10 % |
| `create_with_validated_hash` | 6 667 | 17,96 % | 6 457 | 16,49 % |
| `_build_result` | 24 | 15,62 % | 24 | 13,18 % |
| `_prepare_rally_gameplans` | 1 343 | 10,32 % | 1 301 | 9,55 % |
| `advance_states` | 2 662 | 10,60 % | 2 578 | 9,17 % |
| `_next_control_state` | 6 163 | 4,55 % | 6 404 | 9,38 % |
| `first_randoms` | 8 766 | 3,71 % | 8 924 | 2,64 % |
| `counter_fit` | 2 686 | 2,46 % | 2 602 | 1,85 % |
| `_probability_logit` | 8 849 | 0,78 % | 9 006 | 0,93 % |

V Pythonu zabírá `first_randoms` 22,70 % profilu legacy a 14,41 % v3.
Po zapnutí nativního RNG zůstává podstatná cena modelů a serializace.
Samotné počítání logitu, navržené ve starší větvi, je v obou nativních
profilech pod 1 %. V GCC v3 má navíc polynomiální vyhodnocování v
`numerics_v3._poly` 41 845 volání a 5,47 % vlastního času.

## Samostatné volání RNG

[Zdrojová měření RNG](../../tools/gen2_perf_lab/results/20261229/match/rng.json).
Pracovní sady přebíráme z [existujícího benchmarku](../../tools/rng_v3/benchmark.py).
Časy jsou mediány šesti vzorků v ns na celé volání, wall / CPU včetně režie
smyčky v Pythonu. Jedna dávka vrátí první číslo z každé ze sedmi větví.
U každého kontraktu pořadí Python, nativní, nativní, Python v nových
procesech, tři vzorky na operaci. Každý nativní vzorek se opakuje mimo
časovač se stejným seedem v `CheckedRng`, který porovná vrácené hodnoty
s referencí. U raw měření se pracuje přímo s generátorem.

| Operace | Volání na vzorek | Legacy Python | Legacy GCC | V3 Python | V3 GCC |
|---|---:|---:|---:|---:|---:|
| `random` | 150 000 | 117 / 117 | 29 / 29 | 83 / 70 | 28 / 28 |
| `randint` | 50 000 | 300 / 301 | 39 / 39 | 391 / 351 | 43 / 44 |
| `derive` | 20 000 | 937 / 937 | 709 / 709 | 1 589 / 1 489 | 568 / 568 |
| `branch(...).random()` | 5 000 | 6 932 / 6 932 | 2 830 / 2 831 | 7 261 / 7 041 | 2 903 / 2 904 |
| Dávka sedmi větví | 1 000 | 45 153 / 45 152 | 8 747 / 8 751 | 40 197 / 38 200 | 7 338 / 7 350 |

Špička samostatného procesu RNG byla nejvýše 108,33 MiB.
Dávky dosáhly 22 147 → 114 324/s pro legacy a 24 878 → 136 270/s
pro v3. Úspora záleží na skladbě skutečných volání uvnitř zápasu.

## Kontrola výsledků

Legacy pokrývá generátor zápasů používaný u historických kariér a
`logical-week.v2`. V3 používá samostatné `sport-rng.v3`, seed kariéry
803 a `sport-math.v3.candidate.1`. Zápasy různých kontraktů mají jiné
vstupy a průběh. Porovnávat vždy jen uvnitř jednoho kontraktu.
Zahřátí ověřuje skutečnou volbu zdroje, u v3 včetně každého odvozeného
seedu podle `MATCH/fixture`. Každé opakování porovnává otisk úplných
`MatchResult.model_dump_json()` v pořadí zápasů s osmibajtovou délkou
big-endian před každým UTF-8 záznamem. Při shodě počtů i výsledných bajtů
prošly i zvláštní běhy `verify` s porovnáním RNG, zaokrouhlení a všech
6 667 / 6 457 zápisů modelů proti Pythonu.

| Výstup | Legacy | V3 |
|---|---:|---:|
| Zápasy / rally / segmenty | 24 / 1 343 / 6 163 | 24 / 1 301 / 6 404 |
| Časové události / přechody výdrže | 2 662 / 2 662 | 2 578 / 2 578 |
| JSON výsledků, B | 18 571 356 | 18 251 864 |
| Nativní zápis během simulace, B | 17 678 113 | 17 384 311 |
| SHA-256 výsledků | `98f52cf0fed1de5bfef44e1985e13f805932516876438315eba40bd45dbef42b` | `055d2fe49b90254b0fdc49882f04f5bd87d99bf688335da1925f67fb2381b392` |

## Reprodukce

Z kořene ověřené kopie s prostředím podle
[Linux locku](../../.github/requirements/fast-ci-linux.lock.txt).
V nové kopii spusťte `python tools/build_gen2_canonical.py` a ověřte
výsledek. Na jiném hostiteli zvolte dostupné číslo CPU.

```bash
set -eu
export PYTHONPATH=src:. PYTHONHASHSEED=0
ulimit -v 1048576
python tools/build_gen2_canonical.py --check
python -m pytest -q -o addopts= tests/experiment_gen2/test_perf_lab_dispatch.py
out=$(mktemp -d)
run_probe() { taskset -c 1 python -m tools.gen2_perf_lab.match_dispatch "$@"; }
for stream in legacy v3; do
    run_probe "$stream" verify --repeats 1 > "$out/$stream-verify.json"
    i=0
    for name in python rng native native rng python; do
        i=$((i+1))
        if [ "$i" -lt 4 ]; then opt=--profile; else opt=; fi
        run_probe "$stream" "$name" --repeats 3 $opt > "$out/$stream-$i-$name.json"
    done
    i=0
    for name in python native native python; do
        i=$((i+1))
        run_probe "$stream" "$name" --micro --repeats 3 > "$out/$stream-raw-$i-$name.json"
    done
done
python - "$out" <<'PY'
import json
import sys
from pathlib import Path
from statistics import median

d = Path(sys.argv[1])
for stream in ("legacy", "v3"):
    expected = json.loads((d / f"{stream}-verify.json").read_text())["witness"]
    for backend in ("python", "rng", "native"):
        files = sorted(d.glob(f"{stream}-[1-6]-{backend}.json"))
        reports = [json.loads(p.read_text()) for p in files]
        if len(reports) != 2 or any(r["witness"] != expected for r in reports):
            raise RuntimeError(f"{stream} {backend} result mismatch")
        times = [s for report in reports for s in report["samples"]]
        wall = median(t["wall_ns"] for t in times) / 1e9
        cpu = median(t["cpu_ns"] for t in times) / 1e9
        print(stream, backend, wall, cpu, expected["matches"] / wall)
PY
```

[Laboratorní nástroj](../../tools/gen2_perf_lab/match_dispatch.py)
přebírá ověření skutečného dispatch z `e9eaed039`. Měří současný výpočet
samotných zápasů na předem sestavených testovacích vstupech. Neprokazuje
úplný běh sezóny, úložiště, plánování workerů ani akceptaci vydání.
