# Engine speed experiment 01 — DO NOT MERGE

**Experimentální Draft.** Tento PR a jeho experimentální cílová větev slouží k měření. Případná produkční změna projde samostatným PR a kontrolou vlastníka.

- Repozitář `Jasmetk0/squash-tour-beta`
- Tvoje pracovní větev `experiment/engine-speed-20261203-01`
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


## Round 1 — 2026-12-03: exact-slice SHA-256 deduplication in Saved v2 writer index

**Experimental result; DO NOT MERGE.** Hypothesis: the process-local KnownValueIndex can become expensive as many historical versions share the same 64-character prefix, length and tail. The old match method hashes the *same* candidate slice repeatedly, once for each surviving index entry. This is a genuine algorithmic redundancy in the writer, not a claim that the collision-heavy fixture represents normal Tour data.

- Base: `be945627247998984b065050d9f473dd9bd172cd`; candidate implementation: `0104ce4e22694016f1feab5411cdfddc5ec67629`. Harness: `4d52b4403ae55c9421e25cb1e71bf8b08dad00e1`; focused component regressions: `5ed055658a3d37454c8da466b2b552a90f64d06f`.
- Scope: `src/beta_engine/infrastructure/db/saved_v2_store.py`, only KnownValueIndex.match. A per-call mapping end offset -> SHA-256 bytes hashes each qualifying slice at most once. The input string, start, Run, candidate order, prefix/tail/boundary checks and comparison against each stored SHA are unchanged. Cache lifetime ends at return; no trust is carried across calls or transactions, no stored format or source hash changes, no write or replay rule is weakened. Worst-case SHA input falls from sum of all qualifying candidate lengths to sum over distinct qualifying lengths. Candidate scan/sort still costs O(n log n); additional temporary storage O(number of qualifying distinct lengths).
- Own profiling: cProfile of one changed-value lookup (400 equal-length candidates) measured 400 openssl_sha256 calls, 0.030 s of ~0.032 s total; candidate measured exactly one SHA call. The profile includes construction of the lookup value; timings below do not.
- Master §§7.1, 8.1–8.2, 17.4, 17.7, 31.18 reviewed; AGENTS.md, test policy and release gate reviewed. No external dependencies, data, assets or distribution introduced; external release remains unapproved.

### Method and limits

Local Linux x86_64, AMD EPYC 9V74, CPython 3.13.5. Network DNS prevents a local Git clone; fetched the actual source through GitHub connector, copied KnownValueIndex and its three constants verbatim into offline source files, applied the same two-line algorithmic replacement there (production patch additionally has explanatory comments). Used AST extraction so unrelated application imports are not mocked or needed. This is a source-isolated component benchmark, **not an execution of the full checkout or actual Save/SQLite/Inspect scenario**. No real Saved snapshot was available. Seed not applicable: deterministic constructed values, no RNG. No host/nightly workflows manually launched.

Repository-root reproduction:
```sh
for v in base candidate candidate base; do
  python scripts/benchmark_saved_v2_index_collisions.py "$v"
done
for v in base candidate candidate base; do
  python scripts/benchmark_saved_v2_index_collisions.py "$v" --count 1 --repeats 1000
done
python scripts/benchmark_saved_v2_index_collisions.py base --repeats 1 --profile
python scripts/benchmark_saved_v2_index_collisions.py candidate --repeats 1 --profile
```
For the offline runs, equivalent `--source base.py` / `--source candidate.py` flags were used. Harness formatting/argument checks in the committed version do not alter measured work. Each A/B/B/A process built a fresh index of 400 synthetic 131,072-character values (50 MiB total input hashed during setup, not retained as whole values). Seven fixed cases, 12 calls each per process, including same-prefix first/last hit, changed miss, foreign Run, unknown prefix, embedded match and invalid boundary. Additional exact checks on different lengths, Unicode, duplicate-content ordering, eviction and clear. Fresh-process setup time included separately, no moving work outside the timer except fixture construction common to both variants.

### Results

Arithmetic mean of the two independent processes per variant; each reported case covers 12 lookups. CPU seconds are process user+system CPU (process_time). Peak RSS is whole fresh process, including runtime/fixture construction, Linux ru_maxrss.

| Case | Base wall ms | Candidate wall ms | Base CPU ms | Candidate CPU ms | Wall ratio |
|---|---:|---:|---:|---:|---:|
| Index setup (400 adds) | 35.38 | 34.99 | 35.37 | 34.99 | 1.01x |
| First matching revision | 1.253 | 1.417 | 1.254 | 1.418 | 0.88x |
| Last matching revision | 388.70 | 2.186 | 388.26 | 2.187 | 178x |
| Changed same-length value | 411.10 | 2.099 | 411.03 | 2.100 | 196x |
| Embedded last hit | 396.75 | 2.371 | 396.74 | 2.372 | 167x |
| Invalid boundary | 0.926 | 1.004 | 0.926 | 1.005 | 0.92x |

Peak RSS: base 98,064 / 98,068 KiB; candidate 98,060 / 98,064 KiB. Setup plus all seven timed cases ~1.234 s -> 0.0441 s (about 28x for this explicitly collision-heavy workload, not full Save). Exact return-value digest in all four processes: `5d21848494a09ca542ddde75dce64b5c9042b7f41e86ae1b9f500ad35a4bff8b`. All assertions passed.

Control: one candidate, 1,000 calls/case, A/B/B/A, changed-value wall ~82.06 -> 81.56 ms; first hit ~85.29 -> 82.76 ms; last hit ~83.66 -> 90.68 ms (noise/possible small overhead; no speedup claimed). RSS 98,444 KiB all four. Matching digest `dad286b308d189dcff696906b7977e8e8aeac0920cf439670ad17d1d4df0b104`. No material memory improvement proven.

### Conclusion and production gates

Positive narrow result: eliminate repeated hashing of identical slices, up to 400 -> 1 SHA calls in this fixture. Actual benefit depends entirely on same-prefix/length/tail candidate collisions in real Saved indexes; growing append-only values often have different lengths and may see no benefit. **No measured whole-engine, season, cold Inspect, whole Save or SQLite speedup.** No historical rewrite, sports model change, persistent cache or security compromise proposed. Added two production-import component regressions; full repository tests not run locally because checkout/network unavailable. Existing CI only, not a claimed pass. Next production decision requires profiling candidate-length multiplicity and CPU share on an actual late Saved snapshot, same-machine fresh/warm A/B (including complete Save, Execute, restart, exact DB/logical text/hash comparisons, corrupt/missing node rejection and rollback) using existing focused gates. If real collision multiplicity is low, retain this as a negative/limited system-level experiment. No recommendation to merge this Draft; independent production PR only if real benefit is established.
