# Football Heritage — external engineering inspiration (2026-12-25)

**RESEARCH ONLY / INSPIRATION ONLY. NOT A DEPENDENCY, NOT APPROVED IMPLEMENTATION, NOT A PRODUCT REQUIREMENT.**

Audience: ChatGPT, Codex, Claude, Antigravity and human contributors. Consult when planning Gen II performance work; do not start implementation merely because this document exists. Follow AGENTS.md, Master and PRODUCT_RELEASE_COMPLIANCE_GATE.md.

## Provenance and rights
Original game: https://playfootballheritage.com/game
Terms: https://playfootballheritage.com/terms
Observation: static inspection of browser-delivered HTML supplied by the owner on 2026-12-25. No redistribution license established. Public delivery is not open source. No third-party source, assets, data, formulas or translations are included here. Do not vendor, mirror, paste, translate or mechanically port proprietary implementation. Consult original only through lawful ordinary access and applicable terms/law; no bypass. Obtain rights clearance before any reuse beyond independently developed general principles. If uncertain, stop and consult coordinator. No external runtime dependency.

## Observations and independent investigation backlog
All items are PROVISIONAL research candidates, not evidence of missing Gen II functionality or guaranteed gains.

| ID | Observed general technique | Independent Gen II investigation |
|---|---|---|
| FH-01 | Batch-scoped ID and roster indexes | Profile repeated scans; build bounded revision/slot-scoped indexes if absent; invalidate on mutations and restore. |
| FH-02 | Grouped payroll aggregation in one population pass | Audit country statistics, rankings, population updates and season summaries for redundant scans; preserve ordering and exact aggregation semantics. |
| FH-03 | Typed numeric arrays for 2D replay frames | Benchmark contiguous native buffers / structure-of-arrays for rally logs and hot numeric state; preserve exact values, ordering and complete logs. |
| FH-04 | Geometric buffer capacity growth | Audit allocations and copies; reserve or grow bounded buffers; measure peak RAM as well as throughput. |
| FH-05 | Background compression with queued work and revision checks | Benchmark bounded asynchronous compression of immutable completed log blocks; reject stale jobs, enforce backpressure, preserve atomic save and recovery. |
| FH-06 | Versioned compact positional serialization and gzip | Compare existing formats with lossless binary encoding and Zstandard where appropriate; retain versioned readers, exact round-trip, random access and migration safety. |
| FH-07 | Verified alternating save banks | Do not replace SQLite transactions; audit durable backup publication and crash recovery using existing revision model. |
| FH-08 | Export decompression and round-trip verification | Audit career/package exports; verify integrity and restoration before publication; stream checks where feasible. |
| FH-09 | Cached derived/decoded state | Audit repeated decoding, query and UI work; use bounded revision-keyed caches, explicit invalidation and lazy historical reads. |
| FH-10 | Different detail levels for user and other matches | NOT recommended for authoritative FAX simulation; retain rally-by-rally detail for every match. |
| FH-11 | 2D playback frame buffers | Future viewer research only: separate rendering from authoritative simulation; derive visuals from saved events without changing outcomes. |

Additional future research: independent population intake, aging, retirement, economy and team-sport models. No foreign calibration constants, algorithms or content are approved by this note.

## Anti-patterns / non-goals
Do not introduce ambient RNG, global mutable career state, function monkey-patching, unbounded caches, full-world copying on hot paths, reduced match detail or browser storage as a replacement for authoritative SQLite history. No language rewrite based on this study. No change to RNG defaults, Gen II contracts or release gates.

## Evidence and acceptance
Static inspection only; no live performance measurements of Football Heritage, no complete source history or test suite. Observations are not claims of superior speed. Current Gen II overlap has not been audited. First inventory current buuk and active candidates to avoid duplicate work. Prioritize FH-01 through FH-06 for profiling, not automatic implementation. Coordinate with technical lead and owner; do not spend CI credits or launch long runs without applicable approval.
For each candidate record exact baseline commit, workload, hardware, flags, time, peak process-tree RAM, database/WAL/log bytes, reopen/restore and query latency. Compare paired runs with same seed and configuration; verify full authoritative log equivalence, deterministic RNG and revision lineage, crash recovery, concurrency and cross-platform contracts. Reject gains that sacrifice fidelity or integrity. Use existing focused tests and approved long-career gates (including FAX 25-season target). Report negative results too.
