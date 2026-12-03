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


## Round 2 — overlap with #1875 and closure of layout relocation (2026-12-03)

**Decision: CLOSE this hypothesis, DO NOT MERGE.** Preserve the prototype for review, but do not integrate it. The evidence below supersedes Round 1 for engineering decisions: the earlier handwritten-core timing figures cannot be independently corroborated in this session and must not be used as verified measurements. The new comparison runs the actual three retrieved modules (only comments/docstrings stripped for transport).

### Source comparison

- Common baseline A: `be945627247998984b065050d9f473dd9bd172cd`, canonical_text.py blob `2320054e06c010e5a4fea9e8c0c95270ee2d0d49`.
- Round 1 view B: `e03343c976b402c1683eedd0aa5d7e006d9556c7`, blob `d01708008bea49ae6c1d920c2d4618d2eced8da4`.
- Older #1875 shift C: `2129863d0ff6c257400633b517f84d9bd506e08b`, blob `90984f664c7fbffc0a439b10e50c6a659b6e2680`.
- A recursively relocates children; B returns lazy mapping/sequence offset views and translates absolute offsets on access; C retains the original child collections and accumulates offsets as `child_shift` in the layout itself. B and C both remove the O(n) relocation of unchanged subtrees. B preserves direct absolute-span access through views; C needs a shift-aware path walker and adapts `native_fork_runtime_state._proven_dependency_branches`. C also introduces separate chunked hashing in canonical_text.py/repositories.py; that is **not** credited to C's relocation. All measured texts are under 16 MiB and the harness explicitly forces C's buffer threshold to sys.maxsize, keeping the same full-ASCII-buffer hashing policy. No other module is timed.
- Exact fetched executable source transferred without manual algorithm transcription, after replacing triple-double-quoted docstrings with empty strings, removing blank/comment lines and inline comments. FNV-1a checksums of the normalized local sources matched the connector-side generated values (A 16427 ASCII bytes / 679d441e, B 17794 / cc331c12, C 17073 / 61d73661). This is a verified transfer of the normalized modules, not a byte-identical checkout of their Git blobs. No runtime logic intentionally altered other than C's hash-buffer threshold.

### Correctness evidence

Python 3.13.5, Linux x86_64, AMD EPYC 9V74. Repo clone unavailable: git ls-remote fails DNS, no real Saved v2 fixture. Use deterministic synthetic Saved-like nested history, 1,200 events x 24 player records initially, 500 independent world players, Unicode escape span, 13 consecutive proofs including cold preparation. The mixed case changes eight nested event records after shifts (including an append) and changes the preceding string length in both directions. Each version must match Python json.loads, canonical re-encoding for seven selected layout paths, SHA-256 for ASCII spans and None for escaped spans. Four malformed variants per revision are checked against the prior valid proof. This deliberately does NOT stand in for Run/Branch integration, authentic Saved reads, restart or restore.

All three versions passed both modes on the exact timing fixture: 78 decoded snapshots, 546 span+hash pairs, 312 malformed rejections (aggregate). A separate smaller 600-event/10-proof correctness check passed as well (60 snapshots, 420 span+hash pairs, 240 malformed rejections).
- Shift: identical digest `a9274a3cbdbfd49abdccc84459cbcc22fa2e7b079fed7f4ca1c20477d622a194` across A/B/C.
- Mixed: identical digest `533aba5ad6b633ad2fe692740e097be32d34f6d5056e9fa3d0705feee85bbd5d` across A/B/C.
- Synthetic JSONL fixture SHA-256: shift `ced28117f017d71690394109bfd2bb53fcd0542dab8807f01e10dd5ff27b5297`; mixed `ff7ad2d9e596cb112b67e9ec8e81d0242ece451f17f0eaa3a2b80e23dc493a34`.

### Timings

60 completed fresh processes; five repetitions of each mode × workload × variant. Rotate A/B/C order each repetition; shared immutable JSONL read outside timing; no seed/RNG, no sport calculation. Interrupted orchestration was resumed from completed rows, not substituted with fabricated results. Total input characters per process 18,972,041 (shift) / 18,980,986 (mixed). Proof-only includes all 13 proofs; read workload includes all proofs, shared decode and seven span + hash requests for every revision. No prior output retained apart from the preceding proof/value. Full correctness checks separate from timed work. RSS is whole-process peak including preloaded inputs; fixture allocation masks many layout differences.

| Mode / workload | Wall A/B/C (ms, median) | CPU A/B/C (ms, median) | Peak RSS A/B/C (KiB, median) |
|---|---:|---:|---:|
| Shift, prove | 117.717 / 98.984 / 102.942 | 116.933 / 98.984 / 102.941 | 133144 / 133144 / 133144 |
| Shift, read | 122.890 / 132.142 / 121.841 | 122.876 / 131.572 / 121.832 | 133144 / 133144 / 133144 |
| Mixed, prove | 116.744 / 112.592 / 117.439 | 116.742 / 112.581 / 117.436 | 133140 / 133144 / 133148 |
| Mixed, read | 144.861 / 146.775 / 143.792 | 144.857 / 146.773 / 143.777 | 133144 / 133148 / 133148 |

Raw wall ms, grouped by the five repeat indices:
- Shift prove: A 102.757,117.717,137.115,124.610,104.964; B 98.984,104.424,112.965,97.376,98.427; C 97.200,102.715,104.479,102.942,114.257.
- Shift read: A 126.765,135.437,122.890,119.438,118.626; B 132.142,134.937,123.928,118.588,148.993; C 121.841,116.221,120.840,123.404,122.566.
- Mixed prove: A 111.658,113.935,117.685,116.744,117.827; B 112.592,112.055,119.182,120.948,112.414; C 109.628,112.174,117.439,121.904,120.138.
- Mixed read: A 142.547,144.861,143.009,149.433,148.210; B 145.656,156.836,146.775,143.355,156.940; C 152.687,143.952,142.403,143.792,143.739.

B vs baseline A: shift prove −15.9%, mixed prove −3.6%, shift read +7.5%, mixed read +1.3%. B vs C: shift read +8.5%, mixed read +2.1%. These modest differences have overlapping samples and do not establish a general slowdown/speedup; the key finding is no demonstrated incremental gain on realistic work in this component. B defers relocation work to the consumers and adds wrappers/allocations during path descent. No RSS reduction demonstrated. Do not duplicate the older #1875 direction.

### Reproduce

On a full checkout, no external dependencies for this component harness:
```bash
P=src/beta_engine/infrastructure/db/canonical_text.py
git show be945627247998984b065050d9f473dd9bd172cd:$P > /tmp/exp1983-A.py
git show e03343c976b402c1683eedd0aa5d7e006d9556c7:$P > /tmp/exp1983-B.py
git show 2129863d0ff6c257400633b517f84d9bd506e08b:$P > /tmp/exp1983-C.py
python - <<'PY'
from scripts.experiment_03_compare_layout import fixture
from pathlib import Path
for mode in ('shift','mixed'):
    Path('/tmp/exp1983-'+mode+'.jsonl').write_text('\n'.join(fixture(1200,12,mode))+'\n')
PY
for mode in shift mixed; do
  for v in A B C; do
    python scripts/experiment_03_compare_layout.py --module /tmp/exp1983-$v.py --mode "$mode" --jsonl /tmp/exp1983-$mode.jsonl --n 1200 --verify
  done
  for work in prove read; do
    for order in 'A B C' 'B C A' 'C A B' 'A B C' 'B C A'; do
      for v in $order; do
        python scripts/experiment_03_compare_layout.py --module /tmp/exp1983-$v.py --mode "$mode" --jsonl /tmp/exp1983-$mode.jsonl --n 1200 --workload "$work"
      done
    done
  done
done
```
For a real short lineage extract the exact **logical** payload_json of 3–13 adjacent reachable revisions of one Run/Branch from an authenticated Saved v2 fixture at W13/W16 (not raw SQLite envelopes, not modified physical nodes). Supply these canonical strings in chronological order as JSONL via --jsonl, and --paths as a JSON list of actual recorded layout paths common across all revisions; the corruption check expects a numeric `"week":` field. Record DB/artifact SHA, revision IDs and source commit. The real fixture is not accessible here and that integration experiment is not claimed. A real reproduction is optional only if independent review specifically needs it; no more repeated synthetic timing of this already overlapping hypothesis.

### Next concrete step

Next "pokračuj": start a NEW independent hypothesis; first inspect/profile the native Official Ranking transition using `scripts/profile_native_official_ranking.py` and actual domain ranking code. Focus on bounded repeated work in the award/contribution preparation rather than re-opening the layout or streaming hash optimization. Verify exact ranking, Race, contributions, tie order, expiration, and recorded history if a useful candidate emerges. Do not modify the common baseline, other experiments or shared CI. Keep this PR Draft and all Round 1 code as research evidence; no integration without a separate production PR.
