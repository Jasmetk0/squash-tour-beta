# Bounded raw checkpoint hydration (experiment)

Runtime base `455a001a2470361fe1e138290547cdcb4d4c5256`. One-use checkpoint
events are hydrated individually at their existing semantic decode position.
Shared digests (including repeated event or other window/root references)
still use the deduplicated bulk read. The exact same L5 inflater verifies digest,
strict parser and model validators run, and the same canonical serializer and
checkpoint-hash production path operate on the materialized model. No stored
or decoded bytes are allowed to become a shortcut for the semantic fingerprint.

The exact W52 baseline had 84 window event decodes, ~2.28 GiB process
high-water RSS, and a large RSS rise spanning raw group inflation and typed
checkpoint reconstruction. A lower temporary raw lifetime may prevent those
buffers accumulating alongside typed objects. This may leave the typed
working set intact and trade one bulk SQL read for small ordered reads:
there is no measured memory or wall win yet. If several unrelated faults
coexist in one synthetic broken file, the first complained-about digest may
change because the one-use blobs are no longer prefetched; no corrupt/missing
blob can bypass startup success.

## Gated exact A/B plan (not executed)

1. Assemble baseline and candidate from the exact same base, with only the
   read-only startup observer code identical in both legs. Use the same
   inactive 108,695,552-byte W52 synthetic file (SHA-256
   `5a1fa952c587d4bd0c117ae39787945fbff53d0618f7f96fa39e3cdcb99b010f`),
   immutable input digest/size and explicit Run/Branch/HEAD/root. One copy
   per sequential observer; no concurrent heavy lanes, private data,
   repeat whole seasons or altered HTTP timeout.
2. Run an A/B or ABBA only when explicitly admitted. Record process
   high-water/current RSS, process CPU, wall, each bytes/read count and exact
   checkpoint + Tour fingerprints; diagnostic wrapper timings are not the
   same as ordinary readiness. Optionally compare full exact stock view
   in just one separately authorized pair if the candidate is promising.
3. Accept the lifetime change only when exact fingerprint/output and
   fail-closed checks hold and RSS win is material without undesirable CPU
   regression. If successful, repeat targeted Restore/history regression
   and then a separately approved exact read for a different position. No
   threshold/default, policy, canonical format or native writer change.

## Exact W52 ABBA, completed after Linux environment reattachment

Four sequential independent profiled lifespan processes on the same
synthetic clean SQLite and unchanged 120-second application timeout. Exact
baseline source `731815b7feac521bac97498ddc261eefbf8ab971`, candidate
`c2809c132f8a06a243be2b28104f70ea31dd6515`; measured runtime patch
`bba7f230edf2f40ab65032a4852e5ae2e6f02a41`. Identical observer scripts.
Same Saved head/root and checkpoint/Tour fingerprints; 84 event decodes,
40 canonical checks, the same nine selected semantic call counts, 508
verified blobs / 486,062,455 logical bytes and zero writes in all arms.

| Startup median | Baseline | Candidate |
|---|---:|---:|
| Peak process RSS | 2,391,788 KiB | 1,949,072 KiB |
| Wall | 51.733 s | 52.932 s |
| CPU | 51.585 s | 52.665 s |

**18.51% less startup process peak RAM** (432.34 MiB); no demonstrated
time gain (wall +2.3%, CPU +2.1% in this sequential local series).
No full GET or warm-play improvement implied. Both B peaks were about
1.95 million KiB, both A peaks about 2.39 million KiB. Source remained
unchanged. Reviewed focused evidence includes corrupt/missing physical
blobs, shared/multi-reference digests, native and migrated Restore.
Observations are in `GEN2_OVERNIGHT_BOUNDED_CHECKPOINT_W52_ABBA.json`.
Original local fuller trace SHA-256
`3222ff50a03a7cfa91c3fa2d8bd6b68b48be7d9e103268b560bdcd713b14bec8`.
Candidate remains isolated and is not a default, merge, or hosted CI change.
