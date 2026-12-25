# External engine research — technical notes and independent experiments

**INSPIRATION ONLY. No third-party implementation, assets, data or calibration constants. Not a product decision or authorization to implement.** Companion to [research register](FOOTBALL_HERITAGE_INSPIRATION.md). Source: Football Heritage by Bence Szabó, https://playfootballheritage.com/game ; terms https://playfootballheritage.com/terms . Static inspection of owner-supplied browser HTML on 2026-12-25. No redistribution permission established; no claim of legal clearance. Function names below are navigational identifiers, not imported code. Do not fetch or reproduce source if access or terms do not permit it. Follow project compliance gate.

## Observations versus independent design

### FH-01 — scoped indexes
Observed landmarks: beginSimulationBatch, endSimulationBatch, playerById, seniorPlayers. The game builds lookup tables by player ID and club for a batch, tracks nested batch lifetime and discards the cache when the outer batch ends. Some lookups fall back to scans. Average hash lookup O(1), build O(N), extra space O(N); no guaranteed constant worst-case.
Independent design: use immutable revision-keyed lookup views, with explicit invalidation when population or membership changes. Build only indexes justified by profiling. Test missing IDs, mutation, fork, restore, exception cleanup and memory bounds. Benchmark 1,040 and larger synthetic populations.

### FH-02 — aggregation
Landmarks: clubWeeklyPayroll, weeklyPayrollMap. A grouped pass replaces repeated per-club scans; loan allocations contribute to multiple clubs. General complexity changes from O(N*G) to O(N+G) for simple grouped aggregation. Independent experiment: aggregate country/player/tournament summaries in one pass over authoritative rows; preserve exact ordering, numeric semantics and historical filters. Compare against existing SQL GROUP BY and incremental summaries before adding code.

### FH-03/04 — contiguous buffers
Landmarks: writeFrame, growCache in the 2D engine. Replay samples use typed arrays for numeric coordinates, identifiers and flags; capacity grows geometrically rather than per sample. This is presentation data, not evidence that the whole simulation uses packed arrays.
Independent experiment: separate rally event columns by type, reserve bounded chunks, use lossless integer representations where ranges permit, preserve float64 or exact existing representation where necessary. Compare native buffers against Python object graphs, including conversion and database overhead. Geometric growth amortizes appends but temporarily increases peak memory during copying. Test overflow, chunk boundaries, ordering, exact round-trip and cancellation.

### FH-05 — background compression
Landmarks: fh52CreateWorker, fh52WorkerMessage. A worker handles compression; the caller checks job identity, revision and write identity before accepting results, and retains recovery data if publication fails. This does not establish parallel match simulation.
Independent design: immutable completed blocks -> bounded queue -> compression worker -> ordered transactional publication. Backpressure by bytes and jobs; stale results discarded; failures propagated; no worker mutates authoritative state. Do not acknowledge durable save before required transaction commits. Compare serial vs pipelined execution, peak process-tree RAM, queue depth, CPU, I/O and crash recovery.

### FH-06 — serialization
Landmarks: packState, unpackState, packClubsV1, gzipBackupText. Some records are encoded as positional arrays with version-aware readers; backups can be gzip compressed. No claim that all history is retained or all formats are lossless.
Independent design: compare current SQLite representation with versioned binary blocks, MessagePack and Zstandard using our own schemas. Measure raw and compressed bytes, encoding/decoding latency, random-access cost and migrations. Never reduce precision or omit logs. Preserve canonical identity across encoding changes.

### FH-07/08 — durable backups
Landmarks: fh52CommitEnvelope, backupSave, backupFingerprint. Alternating storage slots, read-back verification and index publication preserve a prior copy; backup export is decompressed and compared before download. The observed fingerprint is non-cryptographic, not an authenticity guarantee.
Independent design: keep SQLite transactions and revision contracts. For standalone exports use temporary file, validate schema and complete round-trip, verify strong digest where appropriate, atomically publish on same filesystem with durability guarantees appropriate to OS. Test interruption before/after each stage, corruption, disk full and stale jobs. No duplicate storage banks unless demonstrated necessary.

### FH-09 — derived state
Landmarks: restoreCareerSnapshot, rebuildCareerPlayerRegistry, invalidateTransferMarketCache. Restore resets derived caches and rebuilds indexes. A whole-state clone also exists; avoid copying that pattern into long Gen II careers.
Independent design: bounded revision-keyed caches for immutable derived views, lazy history reads, explicit invalidation on branch/draft changes. Measure cold and warm reads separately; verify stale data cannot leak across branches.

### FH-10 — simulation fidelity
Landmarks: simulateGame, expectedGoalsPrepared, quickChanceMatch52. Ordinary non-user fixtures can use a probabilistic score model based on expected goals, while user fixtures take a more detailed chance path. Player updates follow results. Later wrappers add match-specific tactical context. This is not equivalent to FAX rally-by-rally simulation. No foreign equations or coefficients should be ported. Do not introduce lower fidelity for other players; keep all authoritative events.

### FH-11 — presentation
Typed replay frames suggest separating playback buffers from simulation state. Independent future viewer design: read saved authoritative events, construct disposable visualization data, interpolate purely visual frames, never feed presentation back into sporting outcomes. No foreign graphics or assets.

## Independent experiment checklist
1. Read AGENTS.md, current state, roadmap and active PRs; map each FH item to existing implementation and mark present/partial/absent/unknown with paths and commit.
2. Profile representative FAX and ATP workloads before proposing changes. Do not assume any candidate is missing or faster.
3. Isolate one optimization; compare identical seed, world, flags and hardware. Report wall time, CPU, peak RAM, allocation/copy counts, DB/WAL/log bytes, open/restore latency and correctness.
4. Require exact authoritative event and revision equivalence, deterministic RNG, cross-platform compatibility, recovery and no lost history. No lossy encoding, shortcuts or unbounded caches.
5. Record negative results and rollback strategy. Do not launch paid CI or long runs without applicable approval. No implementation authorized by this document.

## Further research
Population intake, retirement, aging, economy and team sports are possible future study topics, not analyzed here in sufficient depth to recommend mechanics. No benchmark of Football Heritage itself was performed. No full repository or test history was available. These notes are original descriptions of observed behavior and general engineering experiments, not a reconstruction of proprietary source.
