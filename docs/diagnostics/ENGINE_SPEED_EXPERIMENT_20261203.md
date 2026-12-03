# Engine speed experiment 03 — DO NOT MERGE

**Experimentální Draft.** Tento PR a jeho experimentální cílová větev slouží k měření. Případná produkční změna projde samostatným PR a kontrolou vlastníka.

- Repozitář `Jasmetk0/squash-tour-beta`
- Tvoje pracovní větev `experiment/engine-speed-20261203-03`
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


## Round 1 — lazy layout relocation (2026-12-03)

**DO NOT MERGE. Limited component experiment, not full-engine evidence.**
Decision: retain as a research prototype; no production integration recommendation yet.

### Hypothesis and implementation

The actual canonical-text verifier in `src/beta_engine/infrastructure/db/canonical_text.py`
calls `_relocated` after exact character equality is established. A nonzero
position change recursively clones all recorded descendants (even when no
descendant changed). Replacing this with lazy, read-only offset views makes
the initial relocation O(1) in descendant count, with child translation paid
on demand; repeated views flatten cumulative offsets. No change to canonical
grammar, equality gate, storage format, hash, RNG, sports or history authority.
Master §§7.7, 8.1 and 17.4 and AGENTS still govern. Existing gates are unchanged.
Source inspection also identified mapping membership and direct key lookup
in production callers/tests; the views support them.

### Measured locally

Baseline reference: `be945627247998984b065050d9f473dd9bd172cd`,
canonical_text.py blob `2320054e06c010e5a4fea9e8c0c95270ee2d0d49`.
Candidate: the lazy-offset implementation in this experiment commit.
Network DNS in the execution container prevents cloning the repository, so
the local measurement used a manually transcribed equivalent verifier core
(Layout, _leaf, _same, _value, _relocated, _container_layout, _object, _array,
_skip, ProvenCanonicalText, verify_canonical_text); no full Git checkout or
actual Saved database was available. This is not a measurement of the complete
committed module. The exact candidate relocation functions were exercised
locally, including mapping/sequence compatibility methods. The committed
harness can independently load the original complete modules for verification.
No dependency or CI configuration was changed.

Linux x86_64, AMD EPYC 9V74, Python 3.13.5. Synthetic deterministic inputs
(no RNG), 20,000 recorded events, 11 proofs including cold preparation of the
first layout; ~32.04 million input characters per run. Each mode: three fresh
processes per variant, interleaved A/B. Fixture generation outside timed region
for both variants, sampled spans inside; complete final layout/flags and
malformed inputs checked outside timing. Process peak RSS includes fixture
generation and all retained strings; it does not isolate layout memory.

Baseline cProfile on shift (separate instrumented run): 200,040 recursive
_relocated calls, 0.107 s cumulative out of 0.208 s verifier CPU (~51%).
This establishes the bottleneck in the synthetic workload only.

| Mode | Wall median A → B | CPU median A → B | Peak RSS median A → B (KiB) |
|---|---:|---:|---:|
| Unchanged history shifted | 0.138164 → 0.093274 s (−32.5%) | 0.138153 → 0.093275 s | 142644 → 142680 |
| Shift + one changed event each proof | 0.284568 → 0.286139 s (+0.6%) | 0.283058 → 0.286114 s | 142720 → 142704 |
| Identical fixed text | 0.084908 → 0.089742 s (+5.7%) | 0.084904 → 0.089741 s | 142276 → 142276 |

Raw wall seconds (A/B, three paired runs):
- Shift: 0.146493/0.093274, 0.138164/0.092986, 0.135317/0.098934.
- Mixed: 0.284868/0.286139, 0.279853/0.289191, 0.284568/0.284309.
- Fixed: 0.094444/0.097485, 0.077029/0.089742, 0.084908/0.081984.

All 18 timed processes accepted all 11 valid proofs, matched the full final
layout/spans and same flags plus sampled intermediate spans by SHA-256, and
rejected three malformed variants per process. Matching digests:
- Shift: 82d010b6bc0f05124fe9ef95f706498dfabb9c64b21fcfe6ae73ad485df00423
- Mixed: 95a972553e15fe9c7b8be21c8b3a9cea44b4b5ba835477ee990ed5f4d642115d
- Fixed: 46712d3be9114347a7bce52157c07e87119f731d94dcbdb634f36305c922c6eb

### Reproduce on a complete checkout

```bash
git show be945627247998984b065050d9f473dd9bd172cd:src/beta_engine/infrastructure/db/canonical_text.py > /tmp/exp1983-base.py
for mode in shift mixed fixed; do
  for i in 1 2 3; do
    python scripts/experiment_03_canonical_layout.py --module /tmp/exp1983-base.py --n 20000 --steps 10 --mode "$mode"
    python scripts/experiment_03_canonical_layout.py --module src/beta_engine/infrastructure/db/canonical_text.py --n 20000 --steps 10 --mode "$mode"
  done
done
python scripts/experiment_03_canonical_layout.py --module /tmp/exp1983-base.py --n 20000 --steps 10 --profile
python -m pytest tests/infrastructure/test_canonical_text_proofs.py
```

The added focused regression covers alternating forward/backward/net-zero
offsets, mutated history, exact span/hash, shared decoding, membership and
malformed rejection using the complete module; it has **not** been run here
because the checkout and dependencies are unavailable. Existing CI only, not
a nocturnal matrix. No full-engine correctness, Save/restore or performance
claim. Mixed/fixed results show no reliable general speedup and there is no
demonstrated RSS reduction. The next useful gate is a real Saved v2 W13/W16
snapshot cold read with per-stage profiles, peak live layout memory, exact
digest/restore checks and mixed append-heavy histories. Assess deferred work
and whether persistent views retain excess old layout nodes before production
review. Keep this experiment open as Draft, no merge/auto-merge.
