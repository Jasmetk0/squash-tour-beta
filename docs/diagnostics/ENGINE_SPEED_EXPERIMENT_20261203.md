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


## Round 3 — remove discarded calendar-position allocation from ordinal (2026-12-03)

**Promising small shared-kernel candidate; not an engine breakthrough or merge authorization.**
Round 2 layout hypothesis stays closed. This is independent of its patch.

### Source, hypothesis, method
At common baseline `be945627247998984b065050d9f473dd9bd172cd`, the native Official Ranking bridge calls
`calculate_calendar_official_ranking`. Every _ordinal calls RunCalendar.ordinal,
which calls season_to_calendar to validate two numbers but creates and discards a
four-field frozen dataclass. This occurs in prior snapshot revalidation, input
validation, expiry checks, Best N sorting/tie profile and final snapshot validation.
The experiment extracts the existing exact type/horizon checks to
_validate_season_week and calls that directly for exact RunCalendar instances;
subclasses keep original dynamic season_to_calendar dispatch. No cache, no
skipped validation, no changed clock, sports or storage format. The shared
season_to_calendar method uses the same helper. Master §§7.7, 8.1, 17.4 and 18
remain applicable. Inspected existing native ranking stage harness and bridge;
the real HTTP/SQLite stage cannot run without a checkout and fixture.

A cProfile run of the actual base ranking component on the W52 fixture (two
calculations) recorded 36,892 ordinal calls, 0.061 s cumulative ordinal time,
including 0.052 s in season_to_calendar; overall 0.222 s approximately (instrumented).
This is a demonstrated component hotspot, not an attribution of whole-week time.
On Linux x86_64 AMD EPYC 9V74, Python 3.13.5, Pydantic 2.13.5, Git DNS failed.
For local execution the exact relevant retrieved sources were normalized
by stripping comments/blank lines and replacing docstrings with empty strings,
then verified against connector-generated FNV-1a checksums. No handwritten
ranking implementation or mocked Pydantic. Full relevant source modules
except official.py (first 60 lines containing the actual FrozenInput/Policy
classes; legacy ranking function not used) were imported normally:
- calendar_official.py blob 8032358559af4c5e51934923a328cbf64bdf499a, normalized 13045 bytes / 5d657ed9
- run_calendar.py blob ec92f8b3fbe46ac409b51609d25d37febe3e4de6, 8016 / c959a2ac
- season_labels.py blob 56d25b03f48ff76942b63a2020a27b1a5e99b0c2, 2029 / 5377dd51
- official.py blob 6ef1f26eedc18e5ca7583c26527687f3b9d94b89 (prefix), 1506 / a17c2929
- replay_scope.py blob 9f90147694f58d2d4937df5d8ed4d508cee26f64, 2048 / caa98e79

Candidate applies only the described calendar helper patch to that module.
No actual Saved, MatchEngine, full transition, Race calculation, adoption proof,
or persistence/restart exercised. Same seed 1983, same prior snapshot, 8 prior
seasons, 8 awards/Edition, tied/zero results, expired/short-validity and unranked
results, entrants and retirees, W80 includes disciplinary zeros. This is an
authored synthetic history, not a validated schedule of real tournaments.
Each timed process includes four complete candidate calculations with final
snapshot fingerprint (including previous snapshot revalidation, input hash,
all rows and exact counted results). Fixture generation and reverse-order
correctness check outside timing. Fresh replay scope for every calculation.

### Measurements

18 fresh processes, 3 A/B repeats per scenario, four timed calculations per
process, alternating order AB/BA/AB. Median per calculation = process median / 4.
A = common baseline calendar; B = candidate calendar in this commit.

| Scenario | Results / ranked rows / counted | Wall A → B per calc ms | CPU A → B per calc ms | Peak RSS A → B KiB |
|---|---:|---:|---:|---:|
| W52, 1,000 players, 500 editions, 0 zeros | 4000 / 949 / 447 | 66.26 → 55.42 (−16.4%) | 66.09 → 55.33 | 120152 → 120396 |
| W61, 1,040 players, 1,500 editions, 0 zeros | 12000 / 987 / 1112 | 210.44 → 196.04 (−6.8%) | 210.43 → 196.03 | 150708 → 150664 |
| W80, 1,040 players, 500 editions, 16 zeros | 4000 / 987 / 403 | 86.34 → 67.08 (−22.3%) | 85.78 → 66.98 | 120156 → 120268 |

Raw process wall seconds (4 calculations each, A/B):
- W52: 0.267609/0.222817, 0.244737/0.221679, 0.265037/0.208689.
- W61: 0.793381/0.784157, 0.841776/0.782242, 0.985334/0.789976.
- W80: 0.376116/0.255232, 0.345371/0.271956, 0.328269/0.268339.

Every process matched snapshot JSON digest, snapshot fingerprint, previous
snapshot digest and reversed input ordering. No point, rank, tie ordering,
counted/expired result selection, zero or previous linkage differences detected.
Snapshot SHA256 (A/B identical):
- W52 c4f6e1f41d958d0eafbe57f0fb0d345ece98ab674d3e4f468266dd097abd114f
- W61 0899983256b03232d96df30042e3993310f6567b9791a4d12b31f6daa6779469
- W80 520b1048ea1ce14f37dee221e7d2a8d6cb02f36e4db07d1197e153c2e48f9e38

Independent clock A/B verified 23452 valid ordinals, 3392 invalid ordinal
errors/messages, 26972 position outcomes including invalid, two subclass
dispatch checks, for W1/8/52/61/80/400, several offsets and horizons. No differences.
Separate 5 paired in-process samples of 200000 season_to_calendar calls
(no ordinal fast path): median wall 178.820 → 179.391 ms (+0.32%, overlapping
runs); sum year_week identical 6200076. This is not a robust regression claim.
Process RSS includes fixture/DTO allocations; no memory improvement established.
Added focused pytest tests; the actual repository pytest collection has not
been run in this environment.

### Reproduce with complete checkout

Use two isolated local worktrees; copy the benchmark script from this experiment
into /tmp to run both against their own PYTHONPATH. Do not write baseline branch.
```bash
git worktree add --detach /tmp/exp1983-A be945627247998984b065050d9f473dd9bd172cd
git worktree add --detach /tmp/exp1983-B <round-3-commit>
cp /tmp/exp1983-B/scripts/experiment_03_ranking_ordinal.py /tmp/rank.py
for scenario in '52 1000 500 0' '61 1040 1500 0' '80 1040 500 16'; do
  set -- $scenario
  for order in 'A B' 'B A' 'A B'; do
    for v in $order; do
      PYTHONPATH=/tmp/exp1983-$v/src python -B /tmp/rank.py --width "$1" --players "$2" --editions "$3" --zeros "$4" --repeat 4 --seed 1983
    done
  done
done
PYTHONPATH=/tmp/exp1983-A/src python -B /tmp/rank.py --profile --repeat 2
P=src/beta_engine/domain/calendar/run_calendar.py
PYTHONPATH=/tmp/exp1983-B/src python /tmp/exp1983-B/scripts/experiment_03_verify_ordinal.py --base /tmp/exp1983-A/$P --candidate /tmp/exp1983-B/$P
```
For the real gate, use a short authenticated existing native ranking
week-transition fixture, with its exact SHA and nontrivial ranking history.
Run `scripts/profile_native_official_ranking.py stage --input <fixture> --root <output> --repeat 3`
on both isolated worktrees, followed by measure/report as documented in that
script. Inspect full candidate/receipt/proof and saved/restarted outputs, not
just row counts, plus existing calendar/ranking and native transition tests.
Separate production PR only if the real gate supports it; no merge here.

### Next concrete step
Next "pokračuj": investigate an independent improvement in ranking preparation:
index verified disciplinary zeros once by player, validating every effective
week before grouping (current nested player × zero scan), then test no-zero,
ordinary few-zero and penalty-heavy cases separately, including expired and
future invalid zeros, duplicate IDs and foreign scope, exact snapshot outputs.
Compare that change against the common baseline alone (not the ordinal
candidate) to avoid double-credit; use realistic zero counts, and if normal
workloads show negligible gains, close it rather than accumulate microchanges.
Afterward inspect the award/fingerprint preparation, not the closed layout.


## Round 4 — index disciplinary zero facts by player (2026-12-03)

**Conditional result, close the direction for general engine speed until real
zero-cardinality evidence exists.** Keep the standalone patch as research,
not another applied source change. Round 3 ordinal candidate is independent.

### Hypothesis and implementation
At common baseline `be945627247998984b065050d9f473dd9bd172cd`,
`calculate_calendar_official_ranking` validates the effective week of each
verified disciplinary zero for every player, then filters it. The repeated scan
is O(P × Z) before sorting the per-player groups. The candidate validates each
zero once in input order, groups active zeros by player, initializes empty
tuples for the known roster, and sorts only nonempty groups by zero_id.
O(P+Z) before group sorting. Prior duplicate, owner, roster, schema, and
future checks stay in place, including future facts for unclassified players.
Expired facts remain in the exact input fingerprint; no persistence format
or ranking policy changes. Zero cardinalities below refer to **all verified
input zero facts**, not just active penalties. Their actual distribution in
normal Saved runs is unknown.

Candidate is preserved as `scripts/experiment_03_zero_index.patch` only;
no alteration to the current branch's ranking module. Its source target blob
is 8032358559af4c5e51934923a328cbf64bdf499a. Both A and B used the original
calendar blob ec92f8b3fbe46ac409b51609d25d37febe3e4de6, not Round 3's ordinal
optimization. Reused the verified normalized modules from Round 3 (calendar
official FNV-1a 5d657ed9 before modification). Actual Pydantic and snapshot
algorithm, Python 3.13.5, Pydantic 2.13.5, same local Linux x86_64 environment.
No full checkout or Saved fixture; no engine/Race/transition or restore timing.

### Measurements
Same ranking harness as Round 3, seed 1983, W52, 1,040 players, 500 editions,
4,000 result facts, 987 classified rows, 361 counted results. Vary only Z.
This fixture is deliberately sparse in counted results, and the zero facts
do not displace counted points here; the separate semantic test covers
displacement. Five paired trials per cardinality, alternating AB/BA/AB/BA/AB,
fresh process per variant, four full calculations with fingerprints per process,
fixture creation and reversed-order checks outside timer. 50 processes,
200 timed calculations. One orchestration timed out after completed rows
were saved; resumed missing trial rows and restored baseline module.

| Zero facts | Wall A → B per calc ms | CPU A → B per calc ms | Peak RSS A → B KiB |
|---:|---:|---:|---:|
| 0 | 64.368 → 66.575 (+3.4%) | 64.361 → 66.570 | 120136 → 120132 |
| 1 | 67.036 → 65.661 (−2.1%) | 66.989 → 65.607 | 120024 → 120020 |
| 4 | 67.895 → 62.696 (−7.7%) | 67.844 → 62.687 | 120064 → 120060 |
| 16 | 83.589 → 63.687 (−23.8%) | 83.575 → 63.685 | 120076 → 120200 |
| 128 | 179.982 → 66.203 (−63.2%) | 179.856 → 66.197 | 120348 → 121236 |

Raw process wall ms (four calculations; five repeat indices per variant):
- Z0 A 277.758,253.267,250.305,257.473,324.657; B 270.599,245.173,266.299,269.153,264.825.
- Z1 A 250.932,268.227,256.313,268.142,299.862; B 250.991,260.233,271.251,262.643,276.892.
- Z4 A 262.311,271.582,287.950,273.583,257.456; B 302.067,248.140,250.784,278.699,234.065.
- Z16 A 334.357,332.422,354.561,315.973,352.333; B 300.568,279.493,254.346,254.748,249.512.
- Z128 A 750.205,719.926,724.292,714.909,719.187; B 264.811,260.882,295.188,264.782,281.876.

Z0/1/4 sample ranges overlap substantially; neither a stable no-zero regression
nor a general ranking speedup established. Z16/128 samples are separated.
At Z128 the component is 2.72x faster, not the engine. No meaningful memory
saving; grouping retains a small amount of temporary extra data. Do not
extrapolate penalty-heavy inputs to normal operation.

### Correctness
All 50 measured process outputs match corresponding baseline full snapshot
JSON SHA-256, snapshot fingerprint, previous snapshot digest, and reverse
input ordering. Independent W8 cross-season Best N=2 test exercises eight
valid penalty configurations (each with forward and reversed inputs), plus
empty roster and eleven invalid combinations. Exact A/B JSON output matches
including exceptions, fingerprint and result ordering. The active penalty
reduces player a from 199 to 100 points, two or more zeros reduce to 0;
expired-at-boundary penalty preserves 199. Tests cover two or more zeros for
same player, penalties on retired/new entrant, duplicate zero ID, wrong Run,
wrong Branch, unknown player, future effective week including retired/new
entrant, outside calendar horizon, mixed invalid inputs in original order,
and penalty with empty roster. Candidate still rejects all invalid inputs
with the same message. This is not a full repository regression suite.

Snapshot JSON SHA-256 by Z:
- 0 ef4db4fe473dc28b2e0da3bbda138967df4dce41750bd0d4bbff64a1b535afa5
- 1 3efbe85e9220a26050af50c71d1b867f3a984a0e4ca16aeee1f7a11b8b9fb9f6
- 4 8394e4cd069ea46a568b9ba14792714fd5fc6602a0eebc59a8515e02f935cd82
- 16 326d9cd7d42399066f20e590a911047ec52dec173a8c36b55dae2bab97beb2aa
- 128 50bb24a7c7e3f58bf0c1eb313b2bf223db1ab19ba60858ec86913d682b6d5368

### Reproduction
From the experiment checkout, export the two existing harnesses and patch
to a temporary directory, then apply to an isolated local worktree rooted
at the common baseline. Do not combine with Round 3.

```bash
EXP=$(pwd)
git worktree add --detach /tmp/zero-A be945627247998984b065050d9f473dd9bd172cd
git worktree add --detach /tmp/zero-B be945627247998984b065050d9f473dd9bd172cd
git -C /tmp/zero-B apply --check "$EXP/scripts/experiment_03_zero_index.patch"
git -C /tmp/zero-B apply "$EXP/scripts/experiment_03_zero_index.patch"
for z in 0 1 4 16 128; do
  for order in 'A B' 'B A' 'A B' 'B A' 'A B'; do
    for v in $order; do
      PYTHONPATH=/tmp/zero-$v/src python -B "$EXP/scripts/experiment_03_ranking_ordinal.py" --width 52 --players 1040 --editions 500 --zeros "$z" --repeat 4 --seed 1983
    done
  done
done
for v in A B; do
  PYTHONPATH=/tmp/zero-$v/src python -B "$EXP/scripts/experiment_03_verify_zeros.py" > /tmp/zero-$v.json
done
diff -u /tmp/zero-A.json /tmp/zero-B.json
```

Actual real-run gate: on authenticated native W13/W16 stage fixture, record
the distribution of total disciplinary_zeros inputs (including expired)
before considering integration; compare whole native ranking stage, receipt,
Race, contribution records and restored Saved history. Do not inject fake
penalties into the real fixture to justify an optimization. If no material
real cardinality or impact, leave this patch closed.

### Next concrete step
Next "pokračuj": pursue the independent award/result fingerprint preparation
hypothesis rather than revisit zero indexing or layout. Inspect
`calendar_native_ranking_bridge.result_source_fingerprints`,
`calendar_native_tour_week.native_confirmed_results`,
`calendar_tour.edition_results`, and the replay value scope. Determine if
identical already verified source result records are serialized/hashed
repeatedly during one transition; profile representative counts, identify
ownership and immutable boundaries, compare any bounded operation-local
candidate against common baseline with exact sorted proof fingerprints,
scope isolation and changed/expired result rejection. Avoid new unbounded
cache and do not duplicate previous ranking proof optimization. If source
inspection disproves the hypothesis, document that and select a fresh one.


## Round 5 — result-source fingerprint reuse within a private replay (2026-12-03)

**Conditional candidate, not applied.** The current baseline already memoizes
the much larger Edition preparation, so no duplicate cache of published
results is proposed. An isolated last-sequence hash prototype is saved
for a future real hit-rate gate; no integration on synthetic speedup alone.

### Source findings and hypothesis
Common baseline `be945627247998984b065050d9f473dd9bd172cd`.
- `calendar_tour.py` blob 2a5224028c4219f5979d495800f4bb44d22aa049:
  published_edition_results uses identity_values(authority,event,key=calendar)
  in private replay scope. Same immutable results may recur across week prefixes.
- `calendar_native_tour_week.py` blob 0f9a5014d99786e17484fa83758cdd5789045e32:
  native_confirmed_results also has an existing bounded verified-input cache
  (4 entries / 65536 total results) keyed by authenticated state/checkpoint
  fingerprints, target, Run/Branch, clock and schema. It does NOT cache the
  bridge's final sorted source fingerprints.
- `calendar_native_ranking_bridge.py` blob 636a1ccdab4c6e0fd5c17eef82a3fff85528e986:
  result_source_fingerprints recomputes canonical_hash(model_dump(mode="json"))
  for every source result, including expired and uncounted, every call.
- `calendar_global_slots.py` blob c8d729dd151ee4a1b52748a39981c8049e7ea995:
  global_replay_projection_scope enters replay_value_scope.
  `replay_scope.py` blob 9f90147694f58d2d4937df5d8ed4d508cee26f64
  explicitly owns private freshly decoded frozen models; no mutation/exposure
  during scope; scope reset at outer exit. This is the existing immutable
  ownership contract, not a new verification authority.
- Actual overlap frequency in a real replay is NOT established. Repeated
  same-identity sequences and shared prefixes are plausible from these
  existing memo boundaries, but fresh decode, eviction, reorder and different
  scope may prevent reuse.

Candidate: keep a **single** last tuple of results, per-position hashes and
sorted output in the existing operation-local memo, up to 8192 results.
Identical tuple returns sorted output; equal positional object identities
reuse only the corresponding digest; all other records are freshly hashed.
No cache for non-tuple or outside scope; over limit drops cache and takes
ordinary path. Non-exact CalendarRankingResult objects are not retained.
Scope assumes valid, immutable private DTOs as before; no support for
mutating internals with model_construct/object.__setattr__ in scope.
Does not skip ranking input validation, change canonical JSON, filter expired
facts, accept a stored hash, or cross scope. Not a cache of validation
successes. Bound is an experimental choice, not tuned to a real Run; a retained
8192-result tuple can extend the lifetime of those DTOs as well as retain
8192 digest strings and two digest-reference tuples. It is not a byte limit.
Separate from the Round 3 ordinal change and Round 4 patch.

### Measurement provenance
Reused checksum-verified normalized domain models and original calendar from
Round 3, not candidate ordinal. Local extracted exact baseline helper and
canonical_hash body from run_packages.py blob 2e878b8129caa0b238f673b9037566186ddfa6db,
with actual Pydantic DTOs and replay_scope module; candidate helper code
identical to standalone patch apart from helper naming and delegation to the
same baseline fallback. No full bridge import in the local environment:
its other dependencies are not checked out. Python 3.13.5, Pydantic 2.13.5,
Linux x86_64. Real native fixture and full checkout remain unavailable.
Reproduction script imports actual full bridge on a normal checkout.

36 fresh processes for helper-only (6 cases x 3 paired repeats, AB/BA/AB,
5 calls each, 180 calls); 18 more processes for ranking+helper (3 cases x 3
paired repeats, 4 calls each, 72 calls). Fixture creation, rebuild of models,
and digest comparison outside timer; accumulated output tuples retained
equally in both variants. Interrupted orchestration resumed from recorded rows.
Helper fixture contains 16 results per synthetic Edition, Unicode in Edition
ID, varied points, ranks and validity fields; prefix grows by 64 result
objects each invocation. Rebuild uses independent Pydantic models of identical
values, not shared identities. No sport simulation. Integrated component uses
the prior Round 3 synthetic ranking fixture, W52, 1040 players, seed 1983,
no zeros, same inputs and previous snapshot for four calculations. It includes
the actual full ranking candidate and fingerprint plus extracted proof helper,
NOT the actual adoption bridge or week transition.

### Results
Helper-only median wall / CPU in ms for all five calls, peak process RSS in KiB.

| n / mode | Wall A → B | CPU A → B | RSS A → B |
|---|---:|---:|---:|
| 4000, fresh scope each call | 156.205 → 177.195 (+13.4%) | 156.051 → 177.236 | 108680 → 108680 |
| 4000, same tuple in scope | 179.528 → 33.938 (−81.1%) | 179.517 → 33.939 | 108688 → 106896 |
| 4000, growing shared prefix | 166.494 → 38.004 (−77.2%) | 166.328 → 37.981 | 108560 → 106892 |
| 4000, rebuilt equal objects | 170.157 → 166.375 (−2.2%) | 170.145 → 166.357 | 150156 → 150156 |
| 8192, growing shared prefix | 374.844 → 84.730 (−77.4%) | 373.411 → 84.718 | 120844 → 117648 |
| 12000, over bound same tuple | 530.228 → 483.445 (−8.8%) | 530.026 → 483.010 | 131856 → 131984 |

Raw process wall ms A / B:
- 4000 cold: 168.621,154.238,156.205 / 177.195,178.881,173.852
- 4000 repeat: 157.649,185.703,179.528 / 35.418,33.938,32.372
- 4000 prefix: 166.494,168.550,157.013 / 37.504,41.317,38.004
- 4000 rebuild: 157.831,182.191,170.157 / 166.375,192.289,164.513
- 8192 prefix: 374.844,380.446,358.654 / 84.730,86.168,80.011
- 12000 repeat: 582.169,491.302,530.228 / 471.691,483.445,497.221

Over-bound takes the original hash path every time; apparent −8.8% is
environment variation, not creditable optimization. No stable memory benefit.
Cold cost is important; repeated shared identity is required for payoff.

Ranking + fingerprint component, median per four complete calculations:

| Results / scope | Wall A → B ms | CPU A → B ms | RSS A → B KiB |
|---|---:|---:|---:|
| 4000, shared | 419.539 → 320.999 (−23.5%) | 419.358 → 320.783 | 127932 → 126992 |
| 4000, fresh | 397.155 → 413.850 (+4.2%) | 397.145 → 413.399 | 119448 → 119420 |
| 12000, shared, over bound | 1395.030 → 1359.810 (−2.5%) | 1394.789 → 1358.407 | 167488 → 167336 |

Raw process wall ms A / B:
- 4000 shared: 471.670,386.888,419.539 / 308.572,320.999,345.494
- 4000 fresh: 531.441,397.155,367.747 / 453.181,396.391,413.850
- 12000 shared: 1395.030,1321.689,1422.632 / 1359.810,1279.065,1520.953

All 54 processes matched the exact digest for their case. For ranking+helper
the digest covers each snapshot fingerprint and every sorted result hash.
4000 integrated: 86da9d9542ff8656a6c3d29f008081111491464f0c54e52fc841a6ba16546be5
12000 integrated: 39f4166187cabb6be651f402a15d6c37d211c921424503d5b2139def85319113
Helper 4000 same/fresh/rebuilt:
b9ac5263141b1b2c0a9e88148164db8365ed21ae5295d68533efc7e7548ec959
4000 prefix: af1bef0a52e602e4c4715f579fd0816abcb13b781502690c1bad28641b4a695a
8192 prefix: 6eff8f63a4e5f08dbbb4950bf93574de8ec42ab70be8986eaeb37cdc0bb2a89e
12000 repeat: 7f4a763e6f5fac20c92010688835c8cc86861e2b415b95432112f7bc4fb77749

Independent local helper verification completed 25 counted checks:
changed points, source fingerprint, validity, ranked status and publication
week all change the digest; shrink, reverse, restore, duplicates, list, empty,
subclass serialization, 8192/8193 boundary, repeated exceptions, nested same
scope and fresh scope reset. These verify the helper's exact outputs and
lifetime, not rejection of invalid sporting history by the full bridge.
Expired results are retained in the input tuple and hashed, not filtered;
the integrated fixture contains expired results. No Race, Save, restore or
native signed lifecycle integration test was run.

### Reproduce
```bash
EXP=$(pwd)
git worktree add --detach /tmp/fp-A be945627247998984b065050d9f473dd9bd172cd
git worktree add --detach /tmp/fp-B be945627247998984b065050d9f473dd9bd172cd
git -C /tmp/fp-B apply --check "$EXP/scripts/experiment_03_source_fingerprint.patch"
git -C /tmp/fp-B apply "$EXP/scripts/experiment_03_source_fingerprint.patch"
for case in '4000 cold' '4000 repeat' '4000 prefix' '4000 rebuild' '8192 prefix' '12000 repeat'; do
  set -- $case
  for order in 'A B' 'B A' 'A B'; do
    for v in $order; do
      PYTHONPATH=/tmp/fp-$v/src python -B "$EXP/scripts/experiment_03_source_fingerprint.py" --n "$1" --mode "$2"
    done
  done
done
for case in '500 shared' '500 fresh' '1500 shared'; do
  set -- $case
  for order in 'A B' 'B A' 'A B'; do
    for v in $order; do
      PYTHONPATH=/tmp/fp-$v/src python -B "$EXP/scripts/experiment_03_source_fingerprint.py" --editions "$1" --scope "$2"
    done
  done
done
PYTHONPATH=/tmp/fp-A/src python -B "$EXP/scripts/experiment_03_source_fingerprint.py" --verify
PYTHONPATH=/tmp/fp-B/src python -B "$EXP/scripts/experiment_03_source_fingerprint.py" --verify --candidate
```
For a real gate use a short existing authenticated native W13/W16 stage
fixture and script profile_native_official_ranking.py, with instrumented
counts (calls, fresh scopes, identity-position hits, over-limit, result
cardinality, retained bytes/objects) and exact ranking/adoption/Race/
contribution/Save and restart evidence. Do not retain source models or
publish new cache state between operations. If typical repeated scope
reuse is small or retained object cost high, close this prototype. Do not
combine patches for credit.

### Next concrete step
Next "pokračuj": test a smaller **no-cache** candidate at
`calendar_tour.edition_results` canonical branch. The current loop reads
`authority.edition.fingerprint` for every award; that property serializes
and hashes the same Edition each time. Hoist this pure value once per
nonempty award sequence, only after the same authority/terminal/ranked
checks. Preserve the empty/unranked path and exact award qualification/main
points, source hash, terminal validation. Examine the actual Edition/award
classes and existing replay/authority tests, compare canonical vs historical
paths and measure a short representative 16/64/128-award component case.
No new cache or retention; no fake full simulation claim. If already
optimized elsewhere or actual time negligible, record and move on.


## Round 6 — hoist canonical Edition fingerprint out of the award loop (2026-12-03)

**Promising small no-cache candidate; applied only to the experimental branch.**
No authorization to merge this Draft. Existing Round 3 change is unrelated;
Rounds 4/5 remain standalone patches.

### Source inspection

At common baseline `be945627247998984b065050d9f473dd9bd172cd`,
`calendar_tour.py` blob 2a5224028c4219f5979d495800f4bb44d22aa049,
the canonical v4 Edition branch of edition_results computes
authority.edition.fingerprint for every award. CalendarTourEdition.fingerprint
is a noncached property performing canonical_hash(model_dump(mode="json")).
Every award uses the same Edition source; individual award and played
fingerprints remain separate. The legacy nonterminal branch already
constructs a common source mapping once. The historical terminal branch
has a separate repeated property read, deliberately unchanged here.

NativeCanonicalTournamentResult in native_canonical_knockout.py
(blob 8a5c758258f37ddd3b2ee6226e638a6a276573cf) derives ranking_awards
as a cached property from the real accepted ledger, with actual_terminal
checks, schema, owner, binding, complete match evidence and ranked status.
The expensive derivation is NOT replaced. In particular,
native_canonical_ranked_awards.py (blob 131d728ed286cda7060f458a1f0f3f9597210348)
validates same-week play, clock and award authority. Existing
published_edition_results replay memo means any benefit occurs only
when the full conversion actually runs, not on a memo hit.

Candidate stores event.ranking_awards once, returns the same empty tuple
for no awards after existing calendar/publication checks, computes the
Edition fingerprint once, uses it for all awards. No cache, no persistent
retention, no hashing format change, no changed award points or validation
authority. Safe under ordinary immutable-source ownership within a
synchronous call. No authority/terminal/ranked checks moved or removed;
unranked path does not evaluate awards or fingerprint. No change to historical
branch. Output source hashes and ordered result DTOs remain byte-equivalent
for the tested data. This is separate from replay-local fingerprint reuse.

### Measurement provenance and scope

Local actual normalized source snippets transferred from baseline and
verified with connector-side FNV-1a checksums: full CalendarTourEdition
class (3970 ASCII bytes / b4e5d8d1); canonical branch of edition_results
(2122 / dd3a0ec2, only branch extracted); TournamentPhasePointComponent
and TournamentPlayerPointAwardAuthority (1977 / 4c422ad4) from
point_award_authority.py blob c77b8f44aa16828bf3faa5ded659925b3072089b.
RunWeekPosition copied from blob 55f67013d0b1261b628a1c27380eed70b8de81ab;
canonical_hash exact function behavior from run_packages.py; baseline
CalendarRankingResult/CalendarRankingWeek and RunCalendar imported from
the previous checksum-verified local source modules. Verified the local
calendar and ranking modules were restored to baseline. Actual Pydantic
2.13.5, Python 3.13.5, Linux x86_64. The Edition DTO is model_construct'ed
to isolate its actual serializer; unused NativeGroupConfiguration type
is stubbed with no value. Prebuilt real award DTOs with synthetic fields;
authority/event envelope is a SimpleNamespace and actual_terminal is a
stand-in (no-op for accepted fixture, throws for rejected fixture).
Thus the measured component includes actual canonical result conversion,
Edition serialization and hash, result DTO creation, simple authority
checks and calendar operations, NOT actual terminal validation, source
graph construction, award derivation, native bridge, Race, Save or restore.
Not a real sporting fixture or end-to-end benchmark.

### Measurements

30 fresh processes, five paired repeats for each award count, alternating
AB/BA/AB/BA/AB; 160 timed calls per process, 4800 calls total. Fixture
preparation and output digest after timer. One timed orchestration reached
its 30s limit after 29 complete rows; the final candidate row was then
measured with the same arguments. Every process per size has identical
ordered output SHA-256. Medians per call:

| Prebuilt awards | Wall A → B ms | CPU A → B ms | Peak RSS A → B KiB | Wall reduction |
|---:|---:|---:|---:|---:|
| 16 | 0.380314 → 0.122128 | 0.380083 → 0.122129 | 97424 → 97424 | 67.9% (3.11x) |
| 64 | 1.595252 → 0.380162 | 1.594864 → 0.380157 | 97552 → 97552 | 76.2% (4.20x) |
| 128 | 3.245732 → 0.732222 | 3.244059 → 0.732206 | 97936 → 97936 | 77.4% (4.43x) |

Raw wall ms for 160 calls, A/B grouped by 5 trial indices:
- 16 A 64.928,62.074,60.850,59.902,59.767 / B 19.555,18.128,18.217,19.541,21.074
- 64 A 249.362,229.642,255.240,265.196,269.615 / B 59.689,59.455,72.890,63.568,60.826
- 128 A 538.477,542.615,519.317,492.934,495.463 / B 113.893,115.153,117.496,118.535,117.155

Absolute gain at 128 awards is about 2.51 ms per full conversion. This
may be useful when many Editions actually rebuild, but is small relative
to real native terminal/award/replay costs; no engine-wide percentage
or RAM saving can be claimed. Baseline/candidate peak RSS medians equal.

### Correctness

Both extracted implementations pass 10 valid configurations and 8 rejection
checks, including empty ranked fixture, unranked, 1/16/64/128 awards,
same-season boundary publication (S0 W61 → S1 W1), qualification-only
points, qualification plus main, main-only and zero points, validity,
changed Edition across independent calls, schema/hash/authority/binding/
draw/clock/prepared-award mismatch and a terminal callback failure.
Actual sporting graph validator not executed; rejection tests exercise the
unchanged conversion gate and propagation of a stand-in terminal failure.
Instrumented real Edition.fingerprint reads: n=0/1/16/64/128,
baseline 0/1/16/64/128, candidate 0/1/1/1/1.
No hash on any rejected/unranked path. Ordered output JSON SHA-256:
- n=0 4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945
- n=1 976c9c1755ea89f8bd79e81b201b7d72914a3a9487da026eba38bcf2ea61b3d6
- n=16 9ce5932532b60d799416282c3360dec820a76dc9820a183d9b9c18f76fcf282c
- n=64 6b94bc816d64c44524df5055aba6b0e45b3e6296293b92e50cff5b66172a6628
- n=128 f184b15ff63c5d76a67a7d310da353a3b49ddd869f792d86c053285f0d80462c

### Reproduction on full checkout

The experiment script imports the actual full production modules; local
measurements used the extracted versions as described. To isolate from
Round 3, use a pristine baseline worktree and a second baseline worktree
with only this commit's calendar_tour.py diff applied (do not switch to
the aggregate experiment HEAD for A/B).

```bash
EXP=$(pwd)
P=src/beta_engine/domain/tournaments/calendar_tour.py
git worktree add --detach /tmp/awards-A be945627247998984b065050d9f473dd9bd172cd
git worktree add --detach /tmp/awards-B be945627247998984b065050d9f473dd9bd172cd
git diff 4f17eae224a13805681d31b93a63a1b463be330e <round-6-commit> -- "$P" | git -C /tmp/awards-B apply
for n in 16 64 128; do
  for order in 'A B' 'B A' 'A B' 'B A' 'A B'; do
    for v in $order; do
      PYTHONPATH=/tmp/awards-$v/src python -B "$EXP/scripts/experiment_03_edition_fingerprint.py" --n "$n" --repeat 160
    done
  done
done
PYTHONPATH=/tmp/awards-A/src python -B "$EXP/scripts/experiment_03_edition_fingerprint.py" --verify
PYTHONPATH=/tmp/awards-B/src python -B "$EXP/scripts/experiment_03_edition_fingerprint.py" --verify --candidate
```

Actual native gate: run existing tests/domain/test_native_canonical_knockout_contracts.py,
tests/api/test_calendar_canonical_knockout_flow.py and
tests/api/test_native_canonical_knockout.py (actual Q/Main partial Save,
restart, terminal and ranking points assertions), plus historical calendar
Tour contract tests; compare authenticated Saved v2 W13/W16 stage with
profile_native_official_ranking.py, exact fixture SHA and call counts of
edition_results / full native bridge. Validate contributions, Race,
receipt, persisted snapshot and restart. Full repository collection and
real fixture remain unavailable in current environment. No claim these tests
have passed.

### Next concrete step
Next "pokračuj": investigate a separate larger source of repeated work:
`prepare_native_tour_week` computes health_history_fingerprint from a
complete list of h.model_dump(mode="json") for all prepared health states.
Check health history ownership, existing incremental hashes, scope memo
and appended checkpoint fingerprint implementations and previous
optimizations BEFORE prototyping; if redundant with existing machinery
or another experiment, close immediately. Target actual repeated
serialization with no change to hash bytes, no new long-lived cache,
history loss, trust shortcuts, or combined benchmark credit. A short
isolated component test must include a changed prior health state,
append, restart/fresh-scope and divergent Branch case. If authentic
health fixtures cannot be acquired, clearly separate source-derived
component timing from real stage evidence. Do not reopen closed layout.


## Round 7 — exact streaming and replay-local weak-reference prefix for Health history (2026-12-03)

**Promising no-cache memory candidate; separate conditional prefix candidate.**
Both are standalone experimental helpers, NOT wired into runtime. Round 3/6
runtime prototypes remain unchanged. No merge authorization.

### Source inspection / overlap

Common baseline be945627247998984b065050d9f473dd9bd172cd.
- calendar_native_tour_week.py blob 0f9a5014d99786e17484fa83758cdd5789045e32,
  prepare_native_tour_week computes canonical_hash([h.model_dump(mode="json")
  for h in prepared_health]) after prepare_native_health_history. This
  eagerly retains a list of serialized state dictionaries, the whole JSON
  string and its UTF-8 bytes during hashing.
- calendar_native_health_transition.py blob 12f66ed0a697115cb658d77ff18b7cd47ca9dc18
  authenticates exact ordered Saved/lifecycle prefix (owner, clock, roster,
  predecessor and natural carry); prepare_native_health_history returns
  a tuple of saved states plus missing natural weeks. Existing
  already_checked and identity_value memoization for individual states does
  not eliminate this full list serialization. Preserve ALL preparation.
- calendar_global_slots.py blob c8d729dd151ee4a1b52748a39981c8049e7ea995:
  appended_checkpoint_fingerprint and incremental checkpoint/Tour/result
  hashing operate on those objects, not this separate health-history list.
- replay_scope.py blob 9f90147694f58d2d4937df5d8ed4d508cee26f64 describes
  ownership of immutable private values only during one verification replay;
  no trusted/persisted proof. run_packages.py canonical_hash uses sorted
  keys, compact separators and ensure_ascii=False.
- Checked the other seven experimental PR descriptions. #1986 round 2
  uses analogous streaming for **ranking input** fingerprint, distinct
  call-site; #1988 uses prefix proofs for Saved revision reconstruction,
  different trust boundary. No health-history-specific candidate identified
  from those descriptions; not an exhaustive audit of every branch.
  #1982/#1986 also cover ordinal and #1986 round 7 covers zero indexing:
  treat our prior findings as independent corroboration, not additive credit.

A = original list hash. B = stream each state's exact JSON bytes into SHA-256
with '[' prefix, ',' separators, ']' suffix, no cache. No changes to canonical
encoding, no byte trust shortcut and no new persistent data. B still serializes
every state on each call, but peak intermediate representation is bounded by
one state, not the whole history (plus existing live input).
C = B plus one **operation-local** prefix hash state with at most 512 weak
references to exact v1/v2/v3 Health DTOs. Verify every prefix object by
referent identity, not id alone, and copy the SHA state before adding new
states. A changed/reordered/shrunk prefix, different object identities, new
scope, non-tuple or over-limit falls back to full streaming; no reuse across
scope. Uses weak references rather than retaining the original tuple/state
objects. No special hash format or result chain; no cache of validation
successes. Requires the same existing no-mutation private replay contract.
The 512 limit is experimental, not derived from real hit rates.

### Measurement provenance and limits

Local Git clone still fails DNS. The measured harness used **manually
recreated Pydantic serialization DTO declarations** for the relevant Health
profiles, records, initial/v2/v3 states and origin from retrieved repository
source (health.py f38b3d939ebc74e893edb36a0da4887f3b7afc5b,
calendar_health.py 3cdfe66138bee514bc768edf35b1e4e0de74716b,
calendar_initial_health.py b973e5493d582639ecdc40614882ebeffbea6742,
calendar_native_health_transition.py above). The local version omits their
domain validators (not invoked in hash measurement), and the birth event
type is a placeholder, always None. RunWeekPosition recreated from its
retrieved declaration; existing normalized RunCalendar and replay_scope
from previous rounds imported. Local helper bodies are the same as the
saved candidate; original hash expression is exact. This is not a verified
full-module import or byte-identical checkout. The repository reproduction
script uses the ACTUAL domain types and must be run independently to confirm.
Local fixture is synthetic, not authentic or a valid natural Health carry
proof. It contains 1040 profiles per state, one added illness fact per
week, Unicode/escaped string, no births or admin edits, W61 calendar, shared
unchanged profiles. No actual preparation, source authentication, sport,
Ranking/Race, Saved write/read/restart or validator timing included.
Python 3.13.5, Pydantic 2.13.5, Linux x86_64 AMD EPYC 9V74.

### Results

36 fresh processes: 4 cases × 3 variants × 3 repetitions, rotate
ABC/CAB/BCA, five consecutive history-hash calculations per process,
prefix lengths W-4 through W. Fixture generation excluded from wall/CPU
time, included in peak RSS. Shared case one replay scope for all five hashes;
fresh case a new scope per hash. One timed orchestration was interrupted
after 26 completed rows; remaining ten rows were resumed from recorded
keys. No missing results. 180 measured hash calculations in total.

Median wall / CPU milliseconds for the five calculations; RSS is process
peak including fixtures/imports, KiB.

| Weeks / scope | Wall A / B / C ms | CPU A / B / C ms | RSS A / B / C KiB |
|---|---:|---:|---:|
| 16 shared | 111.756 / 81.236 / 18.395 | 111.740 / 81.234 / 18.395 | 112436 / 99220 / 99216 |
| 52 shared | 605.214 / 387.827 / 71.614 | 605.140 / 387.437 / 71.614 | 137924 / 99856 / 99988 |
| 120 shared | 1833.260 / 1134.223 / 241.836 | 1832.499 / 1130.172 / 241.784 | 215324 / 101264 / 101260 |
| 52 fresh | 602.652 / 406.719 / 395.855 | 602.003 / 406.710 / 395.635 | 137932 / 100112 / 100108 |

Raw wall ms (three trial indices):
- 16 shared A 128.393,111.756,107.885; B 82.256,81.236,79.572; C 18.395,18.513,18.332
- 52 shared A 634.058,556.305,605.214; B 391.743,385.182,387.827; C 66.352,71.614,95.434
- 120 shared A 1833.260,1646.447,1879.533; B 1160.483,1134.223,1131.181; C 241.836,225.918,298.034
- 52 fresh A 541.527,644.739,602.652; B 406.719,460.010,385.808; C 395.855,397.416,393.083

B saves 27.3%,35.9%,38.1%,32.5% wall in the four cases. For 120 states
peak RSS falls by 111.39 MiB (53.0%) in this isolated process. C saves
83.5%,88.2%,86.8%,34.3% wall respectively; 8.45x at 52 shared. Fresh
scope C's slight apparent advantage over B is not attributable to prefix
reuse; it does not reuse any earlier scope. Real replay hit rate unknown.
**These are the hash component only.** No whole-engine speed or RAM
estimate. No extra production code change; streaming is the primary
candidate for an actual-model gate.

### Correctness

All 36 processes match the exact aggregate SHA-256 of their five hashes
for the scenario:
- 16 c97527c636c2df755ab14171745b2f55ffca841e528429ffa37df6f8db55450a
- 52 (both scopes) 2bc0e655ab7bd4265c9e0f4539a6620fdf16ce69b27c6809788904c841ae0320
- 120 76082db00b826acb7ccf46a48d5d3fcd2c9a42013f32e3abf0f28e7ca3ab47f2

Independent local verification: 17 sequence cases compared against baseline
including empty, append, repeated, shrink, reorder, changed earlier model,
divergent Branch values, JSON-rebuilt DTO identities, list input. Additional
assertions cover 516-state cap fallback, actual weakref release after dropping
a transient state, fresh-scope reset, outside-scope computation. Fixture
digest 1b796644181c2af40d74854ee195fdfac16538d7e91417ed56836f9382c96816.
Changed/foreign examples intentionally test hash equivalence, NOT permission
to accept them as Saved history; the real authority must still reject such
invalid histories. No test of actual authenticated branch/restored state.

### Reproduce using actual repository models

```bash
EXP=$(pwd)
git worktree add --detach /tmp/health-A be945627247998984b065050d9f473dd9bd172cd
export PYTHONPATH=/tmp/health-A/src
python -B "$EXP/scripts/experiment_03_health_history.py" --verify
for case in '16 shared' '52 shared' '120 shared' '52 fresh'; do
  set -- $case
  for order in 'base stream prefix' 'prefix base stream' 'stream prefix base'; do
    for v in $order; do
      python -B "$EXP/scripts/experiment_03_health_history.py" --weeks "$1" --mode "$2" --variant "$v" --players 1040
    done
  done
done
```

Actual gate: same authenticated Saved v2 native stage fixture, record SHA,
history length, profile/record distribution, measured call counts and
prefix identity hits. Apply only B or only C to the health_history_fingerprint
argument of prepare_native_tour_week, not other round changes. Compare
exact canonical health list and successor checkpoint fingerprints, full
native receipt, ranking/Race, explicit Save and fresh-process restore.
Run tests/domain/test_calendar_native_health_preparation.py and relevant
native Tour tests. This gate has NOT been executed. C must additionally
prove actual-model weakref support, no reference retention or stale
identities; if the full-model scope does not support this safely, reject C.

### Next concrete step

Next "pokračuj": prioritize making the **real production-model correctness
gate** executable rather than repeating local synthetic timing. Inspect
existing PR CI runs and available repository test selection; if existing
workflow allows a narrowly isolated experiment test, add an actual-model
differential acceptance test in own branch only, no shared workflow or
test-selection policy changes. Use exact baseline helper and B, plus C
only as a separate optional comparison. Record actual test run/job SHA
and result, or the precise blocker. Prefer authenticated Health fixture
from existing native test helpers, check changed branch/history rejection
by the original preparation, and exact successor hash. If no such gate is
available, move to a new independent hypothesis with actual new evidence.
Do not claim integration pass based on source-derived DTO declarations.


## Round 8 — production-model acceptance gate (2026-12-03)

No new runtime candidate. Added only an experiment-specific PR-critical
test module, using existing CI and existing domain test fixtures.
Before this change Fast CI 47065544053 on Round 7 HEAD
956a7d11bd64443f20e2d878035a2ca8d42ca417 reported success; it predates
these tests and is NOT proof of their acceptance. Other native workflows
were skipped. ci.yml runs python -m pytest -v -m pr_critical; tests/conftest.py
selects changed test modules on PRs. No selector, workflow or shared file
modified. New module tests/domain/test_experiment_03_health_hash_acceptance.py
is explicitly marked pr_critical and should be selected automatically.

13 parameterized cases:
- 10 actual domain health preparation cases across W52/61/80, offsets,
  initial v1 or Admin-edited v2 prefix, genuine v3 carry and birthday
  events, JSON roundtrip, exact resumed history, changed/foreign prefix
  rejection by original prepare_native_health_history, Unicode and
  recorded injury/admin evidence.
- 1 separate C acceptance (actual DTO weakref support, append/repeat/shrink,
  changed prefix, weakref release, 512-state cap and scope reset).
- 2 native sporting checkpoint comparisons using existing prepared()
  domain fixture, replacing ONLY its append call's health history hash
  argument with B after checking exact baseline hash. Production verifier
  independently checks the checkpoint; compare full JSON/fingerprint and
  parsed checkpoint re-verification. This is a real production-model
  domain fixture with externally supplied provenance, NOT an authenticated
  Saved v2 database or complete prepare_native_tour_week A/B. The fixture
  still computes baseline hash before injecting B, so not a timing test.

Reproduce on the experiment HEAD:
```bash
PYTHONPATH=src:. python -m pytest -v tests/domain/test_experiment_03_health_hash_acceptance.py --maxfail=1
```
The automatic Fast CI result must be inspected for this commit and exact
test names. No new measurements and no claim that these tests passed
before actual CI evidence. If gate fails, isolate and repair the test or
close the affected candidate; keep B and C separately judged. If it passes,
record job and SHA and investigate actual Saved v2 short A/B fixture
availability (no shared workflow change, no long suite). Do not repeat
synthetic timing or conflate these tests with persistence/restart or real
stage performance. Draft DO NOT MERGE.


## Round 9 — actual production-model gate PASS; isolated native A/B prepared

Fast CI run 47066948265, Backend PR critical job 144116403673, HEAD
8b984007be1df3860c5acf268bc167fcadcaf37d:
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47066948265/job/144116403673
Log: Python 3.11.18, pytest 9.2.0; 6564 collected, 6498 deselected,
66 selected. The exact test_experiment_03_health_hash_acceptance.py line
contains 13 passes; total 66 passed, one warning, 40.33s. Success for
both B streaming and C weakref prefix on actual production DTOs.
Two checkpoint cases and weakref case are explicitly in durations.
No actual database or native timing in that result. Other native
acceptance workflows skipped; do not claim their success.

Next experiment uses the existing real diagnostic
scripts/profile_native_week_transition.py (prepare/measure/report) and
profile_native_week_ab.history, not a bespoke sporting fixture. Added
tests/api/test_experiment_03_health_stream_native_ab.py with pr_critical
marker; no changes to workflow/selector or any runtime file. One
correctness-first A/B pair only, on the same runner. Two disposable
detached LOCAL worktrees from common baseline
be945627247998984b065050d9f473dd9bd172cd. The B worktree contains a single
local commit replacing only the Health history list hash at the actual
prepare_native_tour_week call with exactly Round 7 B's three functions
(extracted from the experimental helper AST); no C or other rounds.
Local worktree removed at end; no push or remote ref change. The existing
PR selector fetches base if missing, so use that local object and fail
rather than initiating a new clone. This is a new bounded acceptance
experiment, not a change to the nightly suite or ordinary CI policy.

One real Saved v2 fixture produced by A: 8 starting players, width 8,
2 seasons, 1 signed birth per week, 1 ranked four-player Edition, actual
matches, explicit Saves, stop S0 W6. Both measure the next transition
with the same SHA-256 input, deterministic UUIDs and command, fresh
process per measure. Existing diagnostic performs cold inspection,
Preview, Execute, draft GET, explicit Save, first Saved GET,
fresh-process restart and continuation Preview, SQLite quick_check.
Compare entire inspection and exact evidence JSON byte-for-byte, plus
full logical Saved lineage (production repository materialization,
revision IDs/parents/kinds, content hash/algorithm, payload and summary
digests, excludes creation timestamps only). Report input SHA, source
commits, logical history digest, complete timings and RSS in CI log
EXPERIMENT03_NATIVE_AB. No performance threshold or extrapolation from
a single pair / small fixture. No claims yet about A/B success or time.

Reproduce on own experiment checkout with base object available:
```bash
PYTHONPATH=src:. python -m pytest -v tests/api/test_experiment_03_health_stream_native_ab.py --maxfail=1
```
Next "pokračuj": inspect new Fast CI job/log exact EXPERIMENT03_NATIVE_AB,
or actual failure. If diagnostic/fixture fails, isolate cause and make
one bounded repair (no repeat synthetic timing). If passes, record raw
phase wall/CPU/RSS plus history hashes, consider bigger but bounded
fixture only if worthwhile; report B separately from C and other rounds.
Still Draft DO NOT MERGE.


## Round 10 — real Saved v2 streaming A/B: correctness PASS, speed unproven

Fast CI run 47074029035 / Backend PR critical job 144140574333:
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47074029035/job/144140574333
HEAD 04f5e67e249d3e30e97a6de9acd3aa588d7314c5. The log contains the
actual EXPERIMENT03_NATIVE_AB JSON and the test took 142.05s.
67 passed, 6498 deselected, 1 warning in 178.14s.
Full raw machine-readable record (exact log JSON):
`docs/diagnostics/ENGINE_SPEED_EXPERIMENT_03_NATIVE_AB_ROUND10.json`.

A = be945627247998984b065050d9f473dd9bd172cd, B = temporary runner-local
95e458229b92296f9430a6bf903c451a8b14d174 (only the streaming change at Health history hash).
Source trees 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989 / 9c21da82853cbe652f48b35b25c64b1e590737c3.
The local B commit is not a pushed ref; the reproduction test creates it.
Same real 8-starting-player, width 8, 2-season, signed births, actual
4-player ranked Edition, saved W6 input. SHA-256:
e6365fa2db5f2f684b7a415112fe2cb4f771393196b3b87c06fb149097523ecf.
Intel Xeon Platinum 8573C, Linux x86_64, Python 3.11.18,
4 logical CPUs, same runner; one A then B pair, no instrumentation.
Both completed authentic HTTP Preview, Execute, Save and cold restart
in fresh processes; stock continuation Preview succeeded.
Both SQLite quick_check results ok, same 18 logical Saved revisions,
same input bytes, identical complete inspection and evidence JSON.
Exact digests (from log):
- full inspection: 64000e591552cce28f2029d7a7282d99b647a89a6b8677b177405af0dc9a3eec
- evidence: 52e889cc0ab8d0ef68dcf1d898a51d3afe8f8eb4c19eb1b9c83f2f7ccb0017af
- logical Saved history: 210f30b69daa6d69fbd6dc98e3f6438d5dc9fc1c4ad3aadef95c6e373e74c354
No independently separate Race-specific assertion beyond exact complete
inspection and logical saved payload comparison.

| Phase | Wall A s | Wall B s | CPU A s | CPU B s |
|---|---:|---:|---:|---:|
| cold_get | 3.347 | 3.427 | 3.354 | 3.438 |
| preview | 0.689 | 0.706 | 0.691 | 0.708 |
| execute | 1.561 | 1.605 | 1.526 | 1.573 |
| draft_get | 0.948 | 0.983 | 0.951 | 0.985 |
| save | 1.368 | 1.407 | 1.371 | 1.409 |
| first_saved_get | 0.549 | 0.557 | 0.550 | 0.559 |
| restart_cold_get | 3.461 | 3.532 | 3.469 | 3.541 |
| restart_continuation_preview | 0.709 | 0.721 | 0.711 | 0.723 |

Stock diagnostic Preview+Execute+Save+first Saved GET:
4.167 -> 4.275 s (+2.59%). Preview+Execute CPU 2.217 -> 2.281 s
(+2.89%). Process peak RSS 418.7 -> 429.9 MiB (+11.2 MiB / +2.67%);
restart process 402.1 -> 402.2 MiB. Peak DB+WAL bytes 20400832 both.
No measured native benefit; the single pair and globally slower B
(including phases outside the changed helper) cannot establish a stable
regression either. No time/memory credit for the whole engine.
Do not rerun this tiny fixture solely to chase noise.
B remains promising for a substantially longer history, but only
component-level gains have been shown there, on reconstructed DTOs.

### Next evidence step (new test)

Added tests/domain/test_experiment_03_health_model_scaling.py using the
already committed Round 7 reproduction script and real repository
Pydantic classes. Two cases: 1040 players, 52 or 120 Health states;
5 hashes of consecutive growing histories, separate replay scope each
time. Three pairs per case, AB/BA/AB, new child process per variant,
same runner. 12 processes / 60 measured hashes in total. Record raw
wall, CPU, peak RSS and pre-timer high-water RSS, exact digest, no
performance threshold. This measures B only (no prefix reuse, no other
round runtime change); the script's synthetic data uses actual DTOs
but is NOT an authenticated Saved history or true lifecycle preparation.
The actual model validator runs for each Health state; sparse profile
updates use model_copy. The benchmark excludes fixture construction
from timings but includes it in RSS; measure the increment over the
pre-timer peak as a secondary indicator, not actual allocated bytes.
The prior integrated correctness test remains unchanged. No shared CI,
test selector or production changes. No current result for the new test.

Reproduce:
```bash
PYTHONPATH=src:. python -m pytest -v tests/domain/test_experiment_03_health_model_scaling.py --maxfail=1
```
Next "pokračuj": read CI logs for EXPERIMENT03_HEALTH_MODEL_SCALING,
record exact raw evidence and decide if a longer authenticated stage
fixture is justified. If not, close the Health direction for general
engine speed; preserve the correctness evidence and component-level
memory candidate. Do not start a long season build or rerun synthetic
benchmarks merely to get a positive number. No merge.


## Round 11 — actual DTO time confirmed; RSS measurement invalid for attribution

Fast CI run 47074987329 / backend job 144143906236, HEAD
0f5874fa99e72edfa9c94cdcdcdb989f594b262d, success; 69 passed, 6498 deselected, 1 warning in
156.29s. Exact logs persisted in
docs/diagnostics/ENGINE_SPEED_EXPERIMENT_03_MODEL_SCALING_ROUND11.json.
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47074987329/job/144143906236

Production DTO component, 1040 players, three AB/BA/AB pairs per
52/120 states, five hashes per process, fresh replay scope each time.
No other round runtime candidate used in the hash routine. Python 3.11.18,
AMD EPYC 9V45 runner. Actual Pydantic validators and serialization, but
synthetic history, NOT an authenticated native Saved transition.

| Health states | Wall A/B ms | CPU A/B ms | Wall reduction | Exact digest |
|---:|---:|---:|---:|---|
| 52 | 554.124 / 377.469 | 554.093 / 377.441 | 31.88% | 2bc0e655ab7bd4265c9e0f4539a6620fdf16ce69b27c6809788904c841ae0320 |
| 120 | 2038.643 / 1039.040 | 2038.459 / 1038.949 | 49.03% | 76082db00b826acb7ccf46a48d5d3fcd2c9a42013f32e3abf0f28e7ca3ab47f2 |

All 12 child processes recorded ru_maxrss=382164 KiB before AND after
timing, including both small and larger inputs. Therefore no usable
memory attribution from that metric, not evidence of zero memory
difference. Plausible inherited high-water mark from pytest parent
across fork/exec, not independently established for this runner.
Do not claim the earlier reconstructed-model 111 MiB saving is confirmed.

A second native W6 A/B happened automatically as part of unchanged
PR-critical selection. Independently generated fixture
e053b9dae12359e4bfd9d02f395ee64e7f3f43fa0831e501762488512e2b5dc2; local candidate 4338aadf96a060b8860a11970269edf936583e48.
Same input within pair, 18/18 logical Saved revisions equal, both
fresh-process restart/continuation Preview passed, SQLite quick_check
ok. Full history digest dfb44c5d6419623fa2af97996b019f539715e77db0eddc42dca5acde8788e255.
Inspection digest fcbfd29ebd5071e29d1a1a411e6f6d683843cebad0140275f18280f92d1641a1; evidence digest
27b388266724d24c9d6ab5e74ce900be74d6e9b9fa559924d731b43570ed9e4f. Not comparable across runners/fixture
regeneration as a multi-pair same-input trial.

| Phase | Wall A/B s | CPU A/B s |
|---|---:|---:|
| cold_get | 2.150 / 2.159 | 2.154 / 2.162 |
| preview | 0.443 / 0.451 | 0.444 / 0.453 |
| execute | 1.072 / 1.056 | 1.038 / 1.027 |
| draft_get | 0.652 / 0.679 | 0.653 / 0.681 |
| save | 0.941 / 0.978 | 0.943 / 0.980 |
| first_saved_get | 0.382 / 0.445 | 0.383 / 0.446 |
| restart_cold_get | 2.284 / 2.322 | 2.288 / 2.323 |
| restart_continuation_preview | 0.471 / 0.477 | 0.471 / 0.478 |

Preview+Execute+Save+first Saved GET 2.838 -> 2.930 s (+3.24%).
Peak RSS 424.5 -> 416.0 MiB (-8.5 MiB); opposite direction of previous
W6 pair. Native improvement is NOT established. No more deliberate
small fixture benchmark or long season generation for this hypothesis.
Keep streaming as conditional long-history memory candidate, not an
engine speed claim; C remains separately conditional.

### One bounded measurement repair

Updated only experiment_03_health_history.py and its experiment-specific
scaling test. No production changes. Read Linux /proc/self/status VmRSS
and VmHWM, reset VmHWM with /proc/self/clear_refs value 5 immediately
before timed hash loop, read VmHWM immediately after. This is a new
phase-local measurement of resident high-water mark, not a repeat
intended to chase positive timing. Keep original getrusage fields for
diagnosis. Record pre-reset and post-reset values, phase high-water
growth, exact digests and raw repetitions. If the Linux interface is
unavailable or reset ineffective, mark memory as unmeasurable using
this approach; no further synthetic reruns. This is Linux-only
experiment instrumentation, not production behavior. No shared workflow
changes. Existing native test may rerun automatically due to the
unchanged PR test selection; no new native workload added.

Reproduce:
```bash
PYTHONPATH=src:. python -m pytest -v tests/domain/test_experiment_03_health_model_scaling.py --maxfail=1
```
Next "pokračuj": inspect new CI exact phase-local VmHWM evidence or
failure, record it and close the Health general-engine-speed direction.
If real component memory gain is robust, retain B for a future existing
long authenticated stage fixture, not build one from scratch here.
Then open independent new hypothesis, preferably repeated eager
serialization in a different runtime stage, after checking overlapping
experiments. Draft DO NOT MERGE.


## Round 12 — phase-local RSS confirmed; close Health speed investigation

Fast CI run 47075840763 / backend job 144146824511, tested HEAD
4012e696b1d00491089710b3d39cd3178bd4b9b3, success; 69 passed, 6498 deselected, 1 warning in 228.57s.
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47075840763/job/144146824511
Exact machine-readable log records saved in
docs/diagnostics/ENGINE_SPEED_EXPERIMENT_03_MODEL_SCALING_ROUND12.json.

Same synthetic history with 1040 actual production Health DTO profiles,
three AB/BA/AB pairs per 52/120 states, five hashes per process, fresh
scope per hash. No C and no other prototype used in hash calculation.
Linux /proc/self/clear_refs=5 reset the current address-space VmHWM
immediately before timing. All 12 processes have phase starting
VmHWM about 48-50 thousand KiB, unlike inherited ru_maxrss=382040 KiB.
This repairs the measurement attribution. Phase growth is median of
per-process VmHWM_after - VmHWM_at_reset, not a byte allocation counter
or entire process/engine peak. Both time samples and memory ranges
separate. Fixture preparation excluded from timings, retained in
resident baseline. Exact digest across all A/B repeats and matches
the earlier reconstructed and actual DTO benchmark digests.

| States | Wall A/B ms | CPU A/B ms | Phase growth A/B KiB | Peak after A/B KiB |
|---:|---:|---:|---:|---:|
| 52 | 850.055 / 639.222 | 849.959 / 639.143 | 52392 / 288 | 101256 / 49156 |
| 120 | 2651.776 / 1735.464 | 2651.581 / 1735.066 | 137344 / 512 | 187460 / 50624 |

52 states: 51.16 -> 0.281 MiB additional phase high-water growth,
50.88 MiB saved, 99.45% reduction; wall -24.80%.
120 states: 134.125 -> 0.500 MiB, 133.625 MiB saved, 99.63%
reduction; wall -34.55%. Actual total phase high-water at 120
states is 183.07 -> 49.44 MiB (not 99.6% lower).
No extrapolation to full engine. No further synthetic reruns.

Third small native W6 pair occurred automatically under existing
test selection, not a deliberate third benchmark. Input SHA
2fa24e607ea935f9bdbe1c351ff8dcb9a2464f909e4ebc951b313c5de1087dbe, B runner-local SHA 272b12942af3caf6ff5af17eb91153dd61b60e9a.
Same input within pair, 18 logical Saved revisions equal,
SQLite quick_check and actual fresh-process restart + continuation
Preview passed. Exact full logical history digest
7d236f71e950546b1dca4b95cef0e7d0444d9d02b5eb76589e6b64be03dfdd25.
Inspection digest 0f0e7ac35227351b8233ffd41cf0383ffc97a044625e8fce1d3baf0543af6a47; evidence digest
5451dd90eb34df0d5667aa17e9b753ce02bb3f84968b99510bc0db8495e665cb.

| Phase | Wall A/B s | CPU A/B s |
|---|---:|---:|
| cold_get | 3.757 / 3.787 | 3.764 / 3.799 |
| preview | 0.781 / 0.780 | 0.784 / 0.783 |
| execute | 1.744 / 1.756 | 1.743 / 1.753 |
| draft_get | 1.086 / 1.093 | 1.090 / 1.096 |
| save | 1.553 / 1.538 | 1.558 / 1.543 |
| first_saved_get | 0.654 / 0.635 | 0.655 / 0.637 |
| restart_cold_get | 3.862 / 3.852 | 3.874 / 3.865 |
| restart_continuation_preview | 0.805 / 0.811 | 0.807 / 0.815 |

Preview+Execute+Save+first Saved GET 4.732 -> 4.709 s (-0.49%),
peak RSS 425.8 -> 425.5 MiB. Three small pairs across different
runner instances and regenerated fixtures: +2.59%, +3.24%, -0.49%
wall, +11.2, -8.5, -0.3 MiB peak RSS. Not a fixed-fixture matched
trial series; no general engine speed or RAM improvement proved.

Decision: **CLOSE active Health general-engine-speed investigation**.
Retain B as validated component-level long-history memory candidate,
with actual small native correctness pass; only measure its whole
engine benefit if an existing large authenticated fixture becomes
available during joint evaluation. No new long-season generation.
C remains conditional (actual DTO correctness only; synthetic
scope-local speed, no real reuse-frequency/whole-stage result).
No runtime integration of either B or C, no shared workflow edits.

### New independent hypothesis H-next: sporting roster projection

Source inspection (common baseline):
- calendar_global_slots.py blob c8d729dd151ee4a1b52748a39981c8049e7ea995
  lines 787-800: GlobalCompetitionCheckpoint.players starts from
  competition_root.players, loops all events, applies terminal_players
  for accepted matches and assigns event.advance.target_players for
  every CalendarNativeSportingWeek. The latter is a complete roster
  replacement: previous computed roster is discarded.
- calendar_native_competition.py CalendarNativeCompetitionCheckpoint
  has analogous forward projection. The public property is NOT an
  authenticated replay proof; skipped historical operations might
  raise on malformed inputs, and current scope alone is not evidence
  of completed historical validation. No shortcut is authorized here.
- calendar_native_tour_week and calendar_native_sporting_intake read
  checkpoint.players repeatedly in a single preparation. The latter
  passes the same property into development, roster checks and the
  resulting CalendarNativeSportingBirthAdvance.
- Other experiment PR descriptions reviewed: #1986 covers
  terminal_players inner match-loop indexing and freeze_slot repeated
  played_continuations length, plus unchanged attribute-pair allocations
  in develop_and_recover. These are DISTINCT but overlapping hot paths;
  do not reimplement or count their savings. No explicit latest-full-
  roster-anchor proposal found in those descriptions; not an exhaustive
  review of all commits.

Next "pokračuj": inspect production verification in
calendar_native_competition.py (infrastructure), global replay ownership,
and exact call-sites of GlobalCompetitionCheckpoint.players. First
profile counts of repeated full roster projections using the existing
short actual native fixture and no new long build. Prefer a simple
call-local reuse of one exact already computed roster, preserving
ownership, validation, order and all exceptions; alternatively consider
last complete roster anchor ONLY if an explicit already-authenticated
prefix proof is available to that private projection. Do not silently
skip malformed prior match effects or change a public property contract.
Measure isolated A/B independent of #1986 terminal_players change,
exact player DTOs, checkpoint fingerprints, divergent branch and
fresh-scope/restart. If no safe boundary or appreciable work, close
this hypothesis. No merge.


## Round 13 — roster projection source audit and actual-stage observation gate

Common baseline be945627247998984b065050d9f473dd9bd172cd.
Inspected:
- infrastructure/db/calendar_native_competition.py blob
  f80b38a5e7a8dfd17b0cc8d1b5375c32181ed020. verify_competition_payload
  enters private global scope, authenticates the root or exact historical
  prefix, reconstructs commands/events, verifies preview/result fingerprints
  and final exact cp/state equality. Before this final gate, merely being
  inside the scope is not a proof of every prior match effect.
- domain/replay_scope.py 9f90147694f58d2d4937df5d8ed4d508cee26f64
  is explicitly a pure value memo, NOT authentication. Its 16384 identity
  entries retain models. Do not cache heavyweight roster tuples there
  without a specific retention budget and real evidence.
- domain/players/calendar_native_sporting_checkpoint.py
  f01d6eb63e83c24423e2783516377bbfb0217247: v11 already returns
  the last native week's target_players. v12/v13 instead reconstruct
  from root through events. No public last-anchor shortcut proposed.
- domain/players/calendar_sporting_week.py
  6ce5b63684bfa24b2a9b100579007089ad657bb0 and
  domain/players/calendar_native_sporting_intake.py
  b052607721eed885e67dd1260a042b93adf5d2ed: repeated checkpoint.players
  reads in roster/count checks, development loop and completed_players;
  even within one pure call. Possible safe call-local sharing, but first
  measure contribution and duplicate identities on real stage.

Added scripts/experiment_03_roster_profile.py and
tests/api/test_experiment_03_roster_projection_profile.py.
One short authentic Saved v2 W6 input using stock prepare driver on a
detached LOCAL common-baseline worktree; eight starting players, one
signed birth per week, real ranked 4-player Edition, explicit saves.
No long season build, no network checkout, no new runtime candidate.
Plain stage and observed stage both use SAME input SHA, same baseline,
fresh processes, one preparation each. Stock stage authenticates
context then measures exact _prepare_from_context with real private
scope and checks full preview / successor digests. Both stage outputs
must match all three exact digests. No write of draft or Save in stage.
Observation only patches v13 players property in the child process,
returns original result unmodified, restores it after run. Distinguishes
context/load from timed preparation, caller file/function/line, number
of outermost property evaluations, repeated exact object identity
(weakref, no retention), events visited, max events/players and
inclusive thread CPU/wall ns. Nested property calls are not charged
twice. Repeat count is within phase, NOT necessarily same scope; its
inclusive CPU is an optimistic diagnostic upper bound for eliminating
duplicate calls, NOT measured speedup. Instrumented timings separate.
Compare exact full digests with uninstrumented stage. No cache or
trust shortcut introduced. No production modification.

Also moved only our own completed expensive Health native A/B and
Health scaling modules from pr_critical to smoke. This prevents their
automatic rerun on every experimental commit while preserving direct
pytest reproduction. The 13 fast Health acceptance tests remain
pr_critical. No shared workflow, selector, ordinary test or baseline
change. Report raw prior results remain intact. This is an intentional
experiment-local test scheduling decision to avoid repeated small
fixture builds, not a bypass of a failed gate (all had passed).

Reproduce on own experiment checkout with common base object present:
```bash
PYTHONPATH=src:. python -m pytest -v tests/api/test_experiment_03_roster_projection_profile.py --maxfail=1
```

Next "pokračuj": inspect exact EXPERIMENT03_ROSTER_STAGE JSON/job,
record calls, stage CPU contribution, repeated identity cost and
top callers. If appreciable, prototype only one call-local roster
reuse on exact immutable input, keep original validation and first
getter execution, do not implement latest-anchor skip or #1986's
terminal_players optimization. If measured contribution is tiny,
close on this fixture and choose a different independent hypothesis.
No timing or test success claimed yet. Draft DO NOT MERGE.


## Round 14 — roster profile tiny on W6; close, new sporting-age hypothesis

Fast CI run 47078503724, backend job 144156038524, HEAD 5dd3c16e5bbec74493089f159a26269fc4c13057,
67 passed, 6501 deselected, 1 warning in 159.25s.
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47078503724/job/144156038524
Raw exact profile saved as
docs/diagnostics/ENGINE_SPEED_EXPERIMENT_03_ROSTER_ROUND14.json.
Same authentic W6 Saved v2 input 90a2ef3e5bd8b443a2ab913a63528cd18fd89df8a44287ce2ae99926a290a8fa;
12 current players, 13 after target birth; AMD EPYC 7763, Python 3.11.18,
baseline source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989.
Plain/profiled preview fingerprint cb1cf7b7cdb46790844960bebe0ed0e5f26b20e1ec137fe86cc1a95d0e083fd3,
preview body eefb4bca5040902be4f04257a8e550a1bcc87b8a855cbfde592e70ad88257524,
successor 063660a71575d6f316f45f1beda7d69538e76bd5108fad56872042706f66e925, all exact.
No Save was executed by stage; this is diagnostic observation only.

| Phase | Calls | Repeat identity calls | Inclusive CPU ms | Repeat CPU ms | Events visited |
|---|---:|---:|---:|---:|---:|
| Context | 41 | 34 | 0.879417 | 0.648817 | 110 |
| Prepare | 8 | 6 | 0.324353 | 0.189002 | 49 |

Profiled preparation CPU 111.8 ms / wall 111.9 ms; uninstrumented
114.6 / 114.7 ms. Only 0.17% of profiled preparation CPU attributable
to repeated same-object outer getter calls, an optimistic upper bound
not measured speedup. All 49 calls exact v13 inside replay scope;
same-identity repeat criterion within phase, not proof of same scope.
Six repeats in prepare split equally across native sporting intake
(155/161/194) and development kernel (166/168/176).
**CLOSE** this direction on available evidence; no cache or historical
anchor shortcut. Larger authentic fixture may differ. Do not construct
one solely for this tiny measured contribution. Moved our completed
profile test to smoke for explicit reproduction, not shared policy.

### New independent H: hoist constant calendar position in development

Round-14 overlap review: #1986 already tackles natural Health copying
and unchanged development attribute pairs; avoid both. No explicit
age_in_run_years hoist in the other seven PR descriptions (not exhaustive
commit review). Source baseline calendar_sporting_week.py blob
6ce5b63684bfa24b2a9b100579007089ad657bb0 lines 124-132 and 177:
age_in_run_years converts the same completed_week.calendar_position
once per player, and RunWeekPosition.calendar_position calls
RunCalendar.season_to_calendar (blob
55f67013d0b1261b628a1c27380eed70b8de81ab). Separate from Round 3 ordinal
validation optimization; no changes to ordinal, Fraction arithmetic,
RNG, direction, attributes or recovery. New isolated candidate hoists
only the exact immutable RunWeekPosition+RunCalendar conversion lazily
on first iteration, preserving empty-population path and subclass
fallback. No runtime source commit. The candidate is compiled from
the exact baseline kernel function in a private namespace; no change
to other engine functions or shared checkout.

Added scripts/experiment_03_sporting_age.py and
tests/domain/test_experiment_03_sporting_age.py. Uses a detached local
common-baseline worktree; actual production kernel and player DTOs,
synthetic 1040-player projection, explicit fixed source fingerprint,
not authentic Saved/HTTP. W52/O35, W61/O37, W80/O80 at final week of
second season; mixed ages 15-50, count pattern, actual attributes,
official retirement and fixed seed. Profile getter counts separately
(1040 -> expected 1), 3 paired AB/BA/AB per scenario, timing of full
develop_and_recover only, exact complete developed/recovered DTO
hash, changed seed, nonofficial, bad counts, wrong week and subclass
fallback. No whole-engine claim; no timing threshold. Record actual
CPU/wall and ranges when CI provides result. No benchmark RSS claimed.
No shared workflow or selector changes. Reproduce:
```bash
PYTHONPATH=src:. python -m pytest -v tests/domain/test_experiment_03_sporting_age.py --maxfail=1
```

Next "pokračuj": inspect new CI exact EXPERIMENT03_SPORTING_AGE record
or failure. If actual reduction is tiny/overlaps, close; if robust,
consider isolated production implementation and existing native
correctness gate, never attribute #1986 savings to this change.
Draft DO NOT MERGE.


## Round 15 — repair strict JSON fixture decoding, no measured result yet

Fast CI run 47113940154 / backend job 144279833287, HEAD
ec5085b7a6360f558e3272a43f6dc16c496e9fd3, failure:
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47113940154/job/144279833287
13 passed, 1 failed, 6502 deselected, 1 warning in 37.86s.
The single failure is test_experiment03_sporting_age_hoist, child
process exit 1 during fixture construction (4.72s test total).
Pytest's tuple repr truncates the original traceback; visible error
is Pydantic tuple_type, input list of attribute name/value pairs
ending in Touch=131. No EXPERIMENT03_SPORTING_AGE record, so there is
no actual A/B measurement or getter count to report.

Source confirmed PlayerSportingRecord.attributes is
tuple[tuple[str,int], ...], with strict FrozenInput validation.
The experiment used model_dump(mode="json") (arrays) followed by
model_validate(raw) (strict Python input, rejects lists).
Change ONLY fixture deserialization to model_validate_json(json.dumps(raw)),
preserving actual strict JSON validation and canonical 57-attribute
validator. No weakening of validation, no model_construct, no change
to candidate or timings, no production source change. Also make the
experiment's own subprocess assertion show the complete captured child
traceback via pytest.fail if it fails, rather than a truncated tuple.
No shared helper/workflow changes. One bounded repair, same baseline.

Reproduce:
```bash
PYTHONPATH=src:. python -m pytest -v tests/domain/test_experiment_03_sporting_age.py --maxfail=1
```

Next "pokračuj": inspect new Fast CI job and actual
EXPERIMENT03_SPORTING_AGE record; if timing is tiny or overlapping,
close this hypothesis. If a distinct fixture issue remains, inspect
the now-complete traceback, avoid repeated repairs without new evidence.
Do not claim optimization or merge before results. Draft DO NOT MERGE.


## Round 17 — age hoist correctness PASS; close on weak/unstable timing

Round 16 was only a status check while the repaired CI was running,
no source or report changes. Fast CI run 47114634033, backend job
144282335259, tested HEAD 9a064f73d91a53005e9747b1cdbe73b4d73dd3c5,
success: 67 passed, 6502 deselected, 1 warning in 43.86s.
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47114634033/job/144282335259
Exact raw records persisted in
docs/diagnostics/ENGINE_SPEED_EXPERIMENT_03_SPORTING_AGE_ROUND17.json.
The strict JSON fixture repair succeeded.

Real baseline develop_and_recover kernel and production validated
player/identity DTOs, synthetic 1040-player population at W52/W61/W80
end of second season, not an authenticated Saved transition. Same seed
and inputs, candidate isolated from baseline source in private namespace.
Three AB/BA/AB pairs per scenario, 18 timed kernel calls, no RSS.
Getter count separately measured 1040 -> 1 in every scenario, with
1040 -> 1040 for subclass fallback. Exact developed/recovered DTO
hashes in all timed and counted runs. All 15 differential checks pass
(changed seed, nonofficial, wrong counts, wrong week, subclass fallback
per width); exception type/message equality for both invalid cases.

| W/O | Median wall A/B ms | Median CPU A/B ms | Wall change | Wall range A/B ms |
|---|---:|---:|---:|---:|
| 52/35 | 62.686 / 59.488 | 62.666 / 59.476 | -5.10% | 60.825–147.071 / 58.712–60.864 |
| 61/37 | 62.182 / 60.366 | 62.178 / 60.363 | -2.92% | 61.792–63.931 / 59.583–60.373 |
| 80/80 | 66.381 / 153.607 | 66.378 / 153.594 | 131.40% | 61.650–155.324 / 150.012–156.974 |

W52 includes 147ms baseline outlier, W80 includes 155ms baseline
outlier and all three B near 150ms. These are CPU as well as wall
variations; GC/allocator effects plausible but unmeasured, do not
attribute them to a cause. No stable general speed benefit.
W61 separation is only 1.8ms median on 1040 players, W52 ranges
overlap. **CLOSE** this as standalone adoption candidate, no production
implementation, no more timing reruns. Keep prototype/repro and raw
evidence. Move only this completed experiment test to smoke for explicit
reproduction (all passed; no failure concealment); unchanged shared CI
policy and baseline. No runtime files modified.

### Next independent hypothesis

Inspect preview change-summary computation in
src/beta_engine/domain/tournaments/calendar_native_tour_week.py
baseline blob 0f9a5014d99786e17484fa83758cdd5789045e32,
lines 288–306: for every unequal pair of completed/recovered
PlayerSportingRecord it counts all zipped attribute pair inequalities,
even if only form/sharpness/fatigue changed and the immutable attribute
tuple is identical (including when identity differs). Other experiment
#1986 investigates allocation/sharing of unchanged attribute tuples in
development; do not combine or count its effect here. Compare only
baseline summary semantics, especially malformed/noncanonical tuple
shapes, subclass/custom equality and any extra fields. First profile
actual distribution of changed summary rows, number of unchanged
attribute tuples by identity/value, and the isolated summary CPU on a
production DTO fixture. Only prototype if material, preserving exact
row order and fields, all comparisons and exception behavior; no
unchecked attribute identity shortcut. If duplicated by another
experiment or trivial, close without further benchmark. Next
"pokračuj": perform that source/profile step or choose a separate
measured bottleneck. Draft DO NOT MERGE.


## Round 18 — preview summary source audit and bounded component profile

Verified own HEAD ab79026ccdc21454160c60dc9ad5a13be3c15b69, Draft open; common baseline unchanged.
Source reviewed: calendar_native_tour_week.py blob
0f9a5014d99786e17484fa83758cdd5789045e32 lines 288–306, and
calendar_sporting_week.py blob 6ce5b63684bfa24b2a9b100579007089ad657bb0.
The summary iterates zip(completed_players, recovered_players), includes
only a != b, then counts zipped attribute inequalities for every included
row. Equal attribute values (even with different tuple identities) give
zero but still incur the pair loop. Whole model inequality is important:
other stored fields may differ even when displayed fields do not.
No safe generic identity shortcut on arbitrary malformed or custom
objects is assumed. Do not remove whole-model comparison or alter zip
semantics. No candidate inserted yet.

Reviewed other seven experiment PR descriptions for direct overlap:
no explicit native preview changed_attributes / change-count optimization
found. #1986 shares unchanged attribute tuples in the development kernel;
that is distinct but could alter identity frequency, so all profile
inputs use untouched baseline kernel. This is description-level review,
not exhaustive commit review.

Added scripts/experiment_03_summary_profile.py and
tests/domain/test_experiment_03_summary_profile.py. Run on a disposable
local baseline worktree, reuse the already verified 1040-player fixture
from Round 17, actual validated PlayerSportingRecord and lifecycle DTOs,
actual unmodified develop_and_recover. Three W/O variants (52/35,
61/37,80/80), normal default policy and explicitly constructed
zero-attribute-rate recovery-only sensitivity case. The latter is not
a claim about real policy prevalence. Surrounding fixture is synthetic,
not Signed Saved history. AST extracts ONLY the exact production
changes assignment to time it separately; no hand-transcribed
expression or mutation of the native function. Capture changed rows,
same tuple identity, equal attribute values, total pair comparisons,
actual changed-attribute count, and complete ordered row digest.
Five timed kernel calls and five batches of twenty timed summary calls
per case, 30 kernel / 600 summary calls total. Thread CPU and wall,
GC paused as in request preparation, digest outside timed loop.
Verify repeated exact output, 57 attributes per included row,
zero attribute changes in recovery-only case, same baseline SHA and
clean tracked checkout. Summary CPU as % of kernel is a comparison
scale, not a measured proportion of total native transition time.
No RSS attribution or speedup claim. No new native Saved workload,
production file, shared CI selector or workflow changes.

Reproduce:
```bash
PYTHONPATH=src:. python -m pytest -v tests/domain/test_experiment_03_summary_profile.py --maxfail=1
```
Next "pokračuj": inspect exact EXPERIMENT03_SUMMARY_PROFILE CI record
or failure, record distribution and absolute CPU. If the total cost is
only a few milliseconds, close without a prototype, especially given
prior small/unstable development results. If material, test a narrow
exact-type immutable tuple value-equality shortcut preserving the
original fallback and all summary fields, with independent baseline
inputs and no #1986 change. Draft DO NOT MERGE.


## Round 20 — summary profile complete; close and consolidate handoff

Round 19 was only an in-progress CI status check. Fast CI
47115964068 / Backend PR critical job 144287091089 at HEAD
23ef477f5c6a1252bf027d7e00948c106841190e: 67 passed, 6503 deselected, 1 warning in 50.35s.
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47115964068/job/144287091089
Exact raw record: docs/diagnostics/ENGINE_SPEED_EXPERIMENT_03_SUMMARY_ROUND20.json.
Actual unmodified baseline development kernel and exact AST-extracted
summary, synthetic 1040-player population, 30 kernel and 600 summary
calls, GC paused, no Signed transition. Repeated exact full ordered
summary digest in every case; no candidate or changed runtime.

| W/O | Scenario | Changed rows | Equal attribute tuple values | Same tuple identity | Pair comparisons | Actual changed attributes | Median summary CPU ms | Median kernel CPU ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 52/35 | default | 899 | 815 | 0 | 51243 | 89 | 3.386 | 59.478 |
| 52/35 | recovery_only | 899 | 899 | 0 | 51243 | 0 | 3.329 | 20.251 |
| 61/37 | default | 899 | 841 | 0 | 51243 | 63 | 3.214 | 60.714 |
| 61/37 | recovery_only | 899 | 899 | 0 | 51243 | 0 | 3.466 | 21.557 |
| 80/80 | default | 899 | 831 | 0 | 51243 | 73 | 4.063 | 66.308 |
| 80/80 | recovery_only | 899 | 899 | 0 | 51243 | 0 | 3.734 | 24.640 |

Default policy: 90.66–93.55% of included rows have equal attribute
values; zero shared tuple identity on untouched baseline. Entire
summary costs only 3.21–4.06ms, including whole-model comparison
and row creation, so a shortcut cannot remove all of that time.
Recovery-only policy is a synthetic sensitivity case, not frequency
evidence. Summary CPU as % of development kernel 5.29–6.13% default,
15.15–16.44% recovery-only; NOT fraction of full native transition.
**CLOSE** this direction without implementation. No additional cache,
identity shortcut, or interaction with #1986's tuple allocation change.
Own completed diagnostic moved to smoke for manual reproduction only;
no shared CI changes, and no failed gate hidden.

### Handoff: independent candidates and non-additive evidence

The branch contains three actual runtime edits relative to common base:
run_calendar.py (Round 3), calendar_tour.py (Round 6), canonical_text.py
(Round 1). The latter is a CLOSED overlapping hypothesis; it must
NOT be taken into production. All later runtime prototypes are isolated
scripts/patches; the Health B was inserted into a disposable local
runner commit only, never this branch's runtime. Do not merge this PR
as a unit. Exact comparison:
https://github.com/Jasmetk0/squash-tour-beta/compare/be945627247998984b065050d9f473dd9bd172cd...23ef477f5c6a1252bf027d7e00948c106841190e

| Direction | Evidence | Disposition |
|---|---|---|
| Lazy layout relocation | Three-source comparison, overlapping #1875, no consistent read-path benefit | Reject; do not cherry-pick Round 1 |
| Allocation-free ordinal | Ranking component -6.8 to -22.3%, independently corroborated #1982/#1986 | Shared candidate owned by joint integration; count once |
| Disciplinary zero indexing | -23.8% at 16, -63.2% at 128; weak at low prevalence; #1982/#1986 overlap | Conditional on actual counts; count once |
| Result source hash reuse | -81.1% same tuple, +13.4% fresh scope; reconstructed helper only, real hit rate unknown | Conditional; no integration without real hit-rate/retention evidence |
| Edition fingerprint hoist | -67.9 to -77.4% conversion only; <=2.51ms absolute per 128 awards; stand-in terminal validator | Small no-cache candidate, needs actual canonical match/award gate |
| Health B streaming | Actual DTO phase growth 134.125 -> 0.500 MiB at 120 states; 3 real small Saved v2 A/B correctness passes, no native speed benefit | Strong component memory candidate, large real fixture needed before engine claims |
| Health C prefix | Actual DTO correctness, reconstructed scope-local timing only | Conditional on measured identity reuse; separately from B |
| Roster projection | 0.17% optimistic CPU bound on real W6 stage | Closed on current evidence |
| Sporting age hoist | Correct, 1040 -> 1 getter calls; unstable timing | Closed |
| Preview summary | <=4.06ms entire summary on production DTOs | Closed |

Next "pokračuj": focus on a missing actual correctness gate for the
small Round 6 Edition fingerprint hoist if still independent: inspect
existing canonical Q/Main ranked API fixture and domain terminal
authority tests, use original common baseline and only that change.
Compare ordered result DTOs, actual_terminal validation, full source
fingerprints and rejection paths, not synthetic timing again.
Alternatively, if existing long authenticated fixture is already
available, measure Health B against it using the exact stock
diagnostic; no new long fixture generation. No more microbenchmark
churn for closed hypotheses. Preserve Draft DO NOT MERGE.


## Round 21 — actual canonical MatchEngine and award gate prepared

Verified own HEAD 7efda0245dc846465f80b959c6ec157f3a2a92f4; base and Draft unchanged.
Existing tests/api/test_native_canonical_knockout.py (blob
b3a7779a319eeebffdfd4d9b902695e047c93029) ranked Gold test covers
full HTTP Q/Main, partial Save, two horizon extensions, confirmed
ranking and restart. It is explicitly long/manual smoke; do not run
a duplicate full-season/HTTP acceptance in Fast CI. Instead reuse the
existing bounded stateless feeder fixture in
tests/application/test_canonical_knockout_feeders.py: played(plan)
executes actual MatchEngine waves, actual per-player state effects,
no byes played; the existing ranked test derives real Q/Main awards
and tests missing match rejection. CalendarEditionAuthority validates
exact binding, source table, date, seed, draw, and owner.
NativeCanonicalTournamentResult.actual_terminal (production after
validator) verifies champion, completeness, binding, entrants, and
ranked schema. ranking_awards uses actual
prepare_native_canonical_ranked_awards, not a stand-in.

Added scripts/experiment_03_edition_real_test.py and
tests/domain/test_experiment_03_edition_real_gate.py. One bounded
ranked Gold24/Q16 feeder fixture, explicit same-week date and prior
announcement, actual 35 accepted matches / expected 36 awards.
Slot envelopes intentionally synthetic (no Saved physical authority);
real match DTOs and actual terminal constructor, ranking projection
and award DTOs. Common baseline local detached worktree. A uses its
original edition_results, B compiled solely from Round 6 committed
edition_results function (no other branch runtime changes). Separately
strict-JSON decode terminal and authority on each variant to avoid
sharing cached awards. Compare complete ordered result DTOs, source
fingerprints, totals, and count actual Edition fingerprint property
reads (including common execution fingerprint reads, expected
difference 35); malformed incomplete ledger with rebound fingerprint,
detached authority and wrong schema must give same error.
No timing claim, no actual SQLite persistence or restart claim.
No changes to production code, existing tests, or shared workflow.
Child pytest bounded at 180s. Exact reproduction:
```bash
PYTHONPATH=src:. python -m pytest -v tests/domain/test_experiment_03_edition_real_gate.py --maxfail=1
```
Next "pokračuj": inspect new CI EXPERIMENT03_EDITION_REAL or actual
traceback; record exact result/award/match evidence. If gate passes,
retain as small no-cache candidate, not an engine breakthrough; if
fails, one focused fix only when attributable to fixture. Do not
rerun synthetic timing or long native matrix. Draft DO NOT MERGE.


## Round 23 — fix child collection environment; no sporting result yet

Round 22 only checked in-progress CI. Fast CI 47117584675, backend
144292725233, tested HEAD 247502180d23f59dcf611c92447c61f0924392e2: failure.
https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47117584675/job/144292725233
1 failed, 6504 deselected, 1 warning in 35.06s; outer Edition gate
stopped first (4.92s), child pytest exit 5, no collected/selected
test executed. No EXPERIMENT03_EDITION_REAL record.
Confirmed baseline tests/conftest.py lines 48–114: inherited
GITHUB_EVENT_NAME=pull_request and GITHUB_EVENT_PATH make the child
select tracked changed test paths between base and HEAD. The detached
baseline has no tracked test diff and its disposable inner test is
untracked. The fallback applies only to markexpr == pr_critical, not
this explicit local invocation. This is a collection failure, NOT
a failed MatchEngine/award comparison.

Repair only the experiment wrapper: clear these two event variables
in the child environment, making the explicitly selected disposable
baseline test a local pytest invocation as conftest intends. Outer
PR CI selection, baseline checkout, test assertions, candidate and
production files unchanged. Use direct subprocess capture and
pytest.fail with returncode and full bounded stdout to fix the
previous truncated assertion diagnostic (reported only "e").
No dependency/validation bypass; child must return success and emit
exactly one EXPERIMENT03_EDITION_REAL record. Same timeout, inputs and
baseline. No numeric result claimed.

Reproduce:
```bash
PYTHONPATH=src:. python -m pytest -v tests/domain/test_experiment_03_edition_real_gate.py --maxfail=1
```
Next "pokračuj": inspect repaired CI; if actual gate succeeds, record
all evidence and close as small no-cache candidate. If it fails, do
not chase repeated fixture fixes without new correctness evidence;
diagnose the full captured traceback and either close or hand off
with explicit remaining blocker. Draft DO NOT MERGE.
