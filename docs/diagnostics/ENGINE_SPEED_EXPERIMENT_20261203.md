# Engine speed experiment 06 — DO NOT MERGE

**Experimentální Draft.** Tento PR a jeho experimentální cílová větev slouží k měření. Případná produkční změna projde samostatným PR a kontrolou vlastníka.

- Repozitář `Jasmetk0/squash-tour-beta`
- Tvoje pracovní větev `experiment/engine-speed-20261203-06`
- Experimentální cíl PR `experiment/engine-speed-20261203-baseline`
- Společný výchozí commit z `buuk` `be945627247998984b065050d9f473dd9bd172cd`

## Zadání

Sám si vyber, kde hledat největší rychlostní nebo paměťový průlom. Můžeš změnit algoritmus, datový model nebo přepsat celý subsystém. Začni vlastní hypotézou a ověř ji funkčním prototypem. K volbě směru použij vlastní profilování; výsledky ostatních experimentů si nech na společné vyhodnocení.

Přečti `AGENTS.md` a části Masteru a testovací metodiky vztahující se k cestě, kterou vybereš. Pracuj jen na své pracovní větvi a aktualizuj tento Draft. Výchozí větev, běžné PR, #1979, #1980 a ATP balíčky ponech v jejich vlastním pracovním proudu. Draft ponech otevřený bez auto-merge. Žádné zásahy do sdílených CI workflow nebo spuštění nočních matic kvůli tomuto pokusu.

## První kolo

1. Vyber skutečný bottleneck a co nejkratší opakovatelný případ, ve kterém se dá pozorovat. Použij existující harness nebo snapshot, pokud je dostupný. Zaznamenej co přesně případ měří a kolik práce se skutečně provedlo.
2. Udělej jednu funkční variantu, i kdyby vyžadovala velký přepis. První benchmarky dělej krátké a lokálně, kde je to možné. Pokud potřebuješ hostovaný běh, použij krátkou cílenou diagnostiku. Přípravný commit sám o sobě spouští jen existující GitHub kontroly podle pravidel repozitáře.
3. Porovnej A/B na stejném stroji, se stejnými vstupy, seedy a počátečním stavem. Uveď commity, příkazy, počet opakování, wall time, CPU, peak RSS a shodu ověřitelných výstupů. Započti přípravu potřebnou pro rychlou cestu. Pokud prototyp zjednodušil výsledky, přesunul práci nebo používá jiný formát, popiš přesný rozdíl a označ měření za omezený experiment.
4. Výsledek připiš do popisu PR nebo tohoto souboru. Uveď, co prokazuje a kde zatím chybí důkaz. Velký přínos navrhni k reálné integraci se zachováním sportovních pravidel, determinismu, správné historie a obnovitelnosti Save. Za zmínku stojí i ověřený negativní výsledek.

Stav při založení: připravené zadání a větev. Prototyp a měření čekají na řešitele.


## Experiment 06 – eliminate throwaway RunCalendarPosition allocations (2026-12-03)

**DO NOT MERGE. Limited source-level microbenchmark, not a measured native Tour speedup.**  
Baseline: `be945627247998984b065050d9f473dd9bd172cd`; experiment parent `7df025a3cc0a68c3d7177597c6ad3529d2f67587`. The prototype commit is the commit adding this report and the three files/changes below; its exact SHA is recorded in the PR.

### Hypothesis and scope

The real calendar-scoped Official Ranking calls `run_calendar.ordinal` for player entries, completed/published results, validity windows, candidate sort keys and snapshot validation (see `src/beta_engine/domain/rankings/calendar_official.py`). Each baseline ordinal calls `season_to_calendar` just to validate the input, constructs a frozen slots dataclass with four fields, and discards it. Eliminate the projection, not the validation. This is a shared pure primitive; no cache, no RNG changes, no sporting rule changes, no history removal, no Save changes, no new dependencies. Master §17.4, §18.1, §31.18 and PRE_ALPHA_TEST_POLICY apply. No other experiment was consulted.

Prototype A: shared validation helper. 150,000 calls, five fresh processes per variant, median ordinal 121.700 → 35.059 ms, but full position projection 183.477 → 219.593 ms (+19.7%). Rejected because adding the helper to the existing full projection was unnecessary.

Prototype B (committed): leave `season_to_calendar` literally unchanged, duplicate its small week guard in `ordinal`, reuse the existing season guard, preserve guard ordering/type strictness/error text and return the same integer. The regression test keeps both validation paths synchronized. No validation bypass or unsafe unchecked clock arithmetic.

### Own profiling

cProfile, 100,000 seeded ordinal calls, same synthetic trace:
- Baseline 400,002 function calls / 0.176 s; 100,000 calls to `season_to_calendar` (0.138 s inclusive), 100,000 generated dataclass `__init__` calls (0.051 s). Baseline output SHA-256 `fc1d4d198f39c32cf347e65b1552b282a92dc702f92a7815a0dc2249357967ba`.
- B 200,002 function calls / 0.062 s, zero full projections or generated position constructors, identical output digest. The eliminated bottleneck is demonstrated **in the isolated workload**; its proportion in a real native transition has not been measured.

### Final A/B – baseline vs prototype B

Linux x86_64, AMD EPYC 9V74, CPython 3.13.5, shared container. Five fresh processes per case/variant, alternating AB/BA, seed 1986, 150,000 operations per process, same generated valid W52/W61/W6 calendars/coordinates. Timing includes calls plus list construction, no hashing (digest computed afterward); preparation includes module load plus trace generation, separately timed. Peak RSS includes the process, trace and results, including digest pass. No candidate-only precomputation. Wall and process CPU measured with perf_counter/process_time. Medians of five, total median taken per process (not sum of medians).

| Case / variant | Wall s | CPU s | Prep wall s | Prep CPU s | Total wall incl prep s | Peak RSS MiB |
|---|---:|---:|---:|---:|---:|---:|
| Ordinal baseline | .127537 | .127461 | .184805 | .184810 | .310280 | 108.277 |
| Ordinal B | .025947 | .025951 | .152480 | .152279 | .178426 | 108.277 |
| Position baseline | .181415 | .181146 | .156469 | .156474 | .333206 | 120.027 |
| Position B | .190538 | .190539 | .153172 | .153177 | .343710 | 120.023 |

Ordinal wall: **4.92x**, -79.65%; prep-inclusive 1.74x, -42.50%. No meaningful peak RSS difference. Position control: +5.03% median with overlapping ranges and identical method source; do not claim non-regression from noisy samples. Individual kernel wall seconds:
- ordinal A: .128349, .149131, .125475, .127537, .115794
- ordinal B: .024636, .034338, .025842, .028035, .025947
- position A: .186729, .176737, .190119, .179038, .181415
- position B: .204160, .220527, .190538, .177032, .181726

All 20 measured output digests match within each mode:
- Ordinal `8ffc79ac5515128a9fbeb6588954263b2896be73a0aa804f0d43c757125f95ae`
- Position `3c9566cb18d98450e830afac923e07f433b0d08b4558f3744926e35903631d1f`

Differential verification: **18,056 outcomes** (both methods, five clocks including legacy and W1, all valid in-horizon coordinates, invalid season/week boundaries, bool/float/string/None inputs, error type/text). Baseline, prototype A and prototype B same digest `35eca3242248529f539f850e85eb3410fdfb8f8d0cbd57c93f4e07ba983d5f33`.

### Reproduction from a full checkout (Linux)

```bash
git show be945627247998984b065050d9f473dd9bd172cd:src/beta_engine/domain/calendar/run_calendar.py > /tmp/ordinal_base.py
B=src/beta_engine/domain/calendar/run_calendar.py
H=scripts/benchmark_calendar_ordinal_experiment.py
python "$H" /tmp/ordinal_base.py --verify
python "$H" "$B" --verify
python "$H" /tmp/ordinal_base.py --profile --n 100000
python "$H" "$B" --profile --n 100000
for mode in ordinal position; do
  for i in 1 2 3 4 5; do
    if ((i % 2)); then paths=(/tmp/ordinal_base.py "$B"); else paths=("$B" /tmp/ordinal_base.py); fi
    for path in "${paths[@]}"; do
      python "$H" "$path" --mode "$mode" --n 150000 --seed 1986
    done
  done
done
PYTHONPATH=src python -m pytest tests/domain/calendar/test_run_calendar.py tests/domain/calendar/test_run_calendar_ordinal_experiment.py tests/domain/test_calendar_official_ranking.py
```

### Evidence boundary and recommendation

Local Git clone/network access unavailable. Local benchmark executed an excerpt copied from the connector's pinned source, not a repository checkout; the relevant baseline method source was checked against connector text by matching length and FNV-1a fingerprints: __post_init__ 998/97ca3b9d; _validate_season_index 223/c5334561; season_to_calendar 661/1249b820; ordinal 438/32d2fc7b. RunCalendar fields, validation scale and position class were copied; unrelated methods/import omitted. B's exact ordinal change is applied to the complete actual repository file. The script can benchmark complete files on a real checkout; the new pytest contract is added but not executed against full repository here. No host workflow created, no native saved-state benchmark, no restart/Save or real fingerprint chain test, no end-to-end speedup or peak memory improvement established. Current test evidence is deterministic source-level parity only. The existing profile_native_official_ranking harness should measure actual fraction and same full candidate fingerprints on real W13/W16 snapshots before a separate production PR. If ordinal is 5% of real runtime, even 4.92x alone implies only ~4.1% total runtime reduction (Amdahl). Preserve full validation and actual calendar positions where needed. No shared workflow changes; Draft remains experimental.
