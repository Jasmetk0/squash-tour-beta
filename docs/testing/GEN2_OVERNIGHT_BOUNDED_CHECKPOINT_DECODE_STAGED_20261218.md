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
