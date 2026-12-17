# Phase 10G · opt-in canonical writer, Linux

This narrow measurement uses the **existing** optional C++ writer documented
in [GEN2_HYBRID](../GEN2_HYBRID.md). No runtime, ABI, defaults, shipping or
protection changes. Results are not a benchmark of full simulation, SQLite,
admission, replay or end-to-end cold history retrieval.

- Linux x64, pinned CPython 3.11.18, GCC 14.2.0. The explicit local builder
  and subsequent ABI/conformance check returned the same module SHA-256:
  `cb930e51cd81636f77c33443ac22c725fd9085bdb94f4e70026ab539a473df97`.
  No compiled object is checked in.
- Existing native encoding suite: **13 passed**. It covers byte equality,
  unsupported inputs and ABI fallback, fail-closed verification and scoped
  lifetime / thread ownership.
- One physical R/O backup of a generated 128-player padded W52 case with
  two Editions and 40 recorded matches. Its exact source/HEAD digests are
  in the [raw evidence](evidence/gen2-canonical-linux-w52-padded-20261217.json).
  The measurement authenticated the Saved lineage and each selected blob,
  and used the three largest recorded GlobalSlots (10 + 8 + 8 matches,
  **21.29 MB** canonical bytes). Parsing is excluded; output equality is
  included in every timed serializing iteration.
- Warm single-process V-A-B-B-A-V, where V is C++ verify, A Python, B C++
  on. Each leg ran 25 iterations × 3 records (532.28 MB of output). Every
  output was exactly equal to the corresponding signed record bytes.
  Verify mode independently compared every native answer against Python;
  there were no fallbacks in this particular sample. Database SHA-256 was
  unchanged. Peak process RSS for the entire extraction and run was
  175.1 MiB.

| Encoder | Median wall | Median process CPU |
| --- | ---: | ---: |
| Python (off) | 9.3075 s | 9.2947 s |
| Existing C++ (on) | 3.4142 s | 3.4136 s |
| C++ + Python check (verify) | 12.4814 s | 12.4705 s |

The optional C++ path took **63.3% less wall time** (2.73× serialization
throughput) on these exact already-parsed slot records. Verify mode is
intentionally slower because it runs both encoders. This neither relaxes
integrity validation nor estimates a whole-engine improvement. Before
any adoption decision, use an approved repeatable Saved workload for
whole-path timing and retain the Python fallback and verification controls.

## Reproduce the slice

1. Build and verify with the locked interpreter:
   `python -I tools/build_gen2_canonical.py` and
   `python -I tools/build_gen2_canonical.py --check`. Run
   `python -m pytest -q tests/experiment_gen2/test_gen2_native_encoding.py`.
2. Work only on a disposable generated Saved copy. Open with
   `L5Store.inspection_reader`, authenticate the selected Branch HEAD and
   lineage, and take the closed `cp.events` directory plus the
   authenticated manifest window. For every candidate, use
   `get_blob(digest)` (inflation and SHA verification), then select the largest
   three GlobalSlot blobs with their original bytes untouched.
3. Parse once, outside timing. For each of `verify,off,on,on,off,verify`,
   use `configured_writer` with `active_writer` on the same thread.
   Warm all three blobs once. Run `canonical_bytes` 25 times for each payload
   and assert complete equality to the stored bytes every time. Record
   wall and process CPU independently; require exact accepted/verified
   call counts and an unchanged SQLite checksum.
