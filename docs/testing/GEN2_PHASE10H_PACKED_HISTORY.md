# Phase 10H: exact packed-byte reuse in strict Saved match batching

Only a clean and positioned Saved batch can reuse event results. The
authenticated segment membership, branch identity, header, event owner
and final database generation checks are unchanged. Every event still
queries the SQLite row. A missing row fails. A differently encoded row
always inflates and verifies its SHA; if it is the same authenticated
payload it can use the existing bounded decoded-model reuse. The new
shortcut requires the identical stored bytes of an event already verified
and parsed strictly during this request. No read, result or cache crosses
a request boundary. The original 256 decoded bound remains; only up to
32 resident packed bodies and at most 2 MiB of compressed bytes are kept
inside that bound. The same models were validated and matched equally by
both arms. Nothing loosens history, replay, ownership or Save checks.

42 focused membership scenarios passed, including repeated calls, stale
generation/refusal, no cross-request state, and re-inflation on an alternate
valid compression. The previous long coupled test now compares logical
authenticated reads, not only physical inflation counts. Existing match
rankings and results remain authoritative.

## Identical-SQLite ABBA

One disposable W52 128-player padded pair with 40 genuine matches, Saved in
W5 after both results and points publication. SQLite SHA256
`1da4a72e852250a87fcde7ab27b3447493374c22bd3e8f9b906c7189547b6611`
unchanged across every sample. Exact Saved root
`d01c8dec597b36470ef842ab18993dc16d968bd07c52d1cbf82e780f664aafc9`.
Every leg starts fresh. A uses Phase 10G strict batch; B uses the new
packed-byte memo at local engineering checkpoint `970b895d`.
No SQLite files or match contents are published.

| Core 40 full records | A1 | B1 | B2 | A2 |
| --- | ---: | ---: | ---: | ---: |
| Wall (sec) | 7.446 | 5.744 | 6.123 | 6.654 |
| CPU (sec) | 7.434 | 5.722 | 6.122 | 6.654 |
| Peak process RSS (KiB) | 375,916 | 372,908 | 373,084 | 376,484 |

Timing excludes probe opening and proof hashing. Wall median **7.05→5.93 s**
(-15.8%); CPU 7.04→5.92 (-15.9%). Same **198 logical event/segment reads**,
two authenticated headers, 40 index hits and zero writes per leg. Physical
inflations 198→84 (114 exact rereads); inflated bytes 835,853,324→310,353,122.
Complete record hashes, in identical request order, aggregated to
`62ae45b72cafe2b4f94bca8ee42fac160afa95a1195134638e3af3b3df33eb15`.
Unlike the earlier Phase 10G 16× comparison against individual reads,
**both arms here already use batching**.

Separate route-sized managed projection ± eight archived records: same
exact ordered models and response SHA
`5814f4ccd6f5d8e38075c4499649bf3444aac9bc1915b06b1fb0ad98ab5132b6`,
94→73 inflations and 202.3→101.4 MB inflated. Wall medians 3.536→3.519 s,
CPU 3.527→3.342 s; run-to-run spread was larger than the difference.
Do not claim a browser or normal eight-match API speedup. At W4 an eight
live-window record negative control showed no packed hits. No FAX data or
real User career was accessed.

## Reproduction outline

Follow the existing `test_gen2_archived_match_batch.py` Phase 10G fixture
creation/confirm/publication steps but do not run its single-vs-batch
timing when reproducing this ABBA. Reuse an identical verified Frozen
SQLite copy; require no uncheckpointed WAL and do not write to it. In
fresh ABBA processes with locked dependencies and the two exact trees:
authenticate the current Run/Branch Saved revision, explicitly open it
with semantic verification, select the same 40 sorted distinct
`l5_index` match hints (the lookup itself still proves membership),
measure `L5Runtime.match_details(ids, saved_revision=(revision, root))`,
and verify ordered full record SHA equality and zero writes. Compare
logical reads as `blobs_read + blob_exact_reuses`, and report physical
inflation and canonical bytes separately. For the route-sized test use
`read_match_options` and `saved_match_details` with eight exact match IDs.
