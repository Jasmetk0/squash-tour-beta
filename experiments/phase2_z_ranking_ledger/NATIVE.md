# Z3 · exact ordered input bytes

The prototype replaces one operation in the Python batch variant. It encodes the
**current** calendar ranking players and results as ordered ASCII JSON fragments.
It has no ranking policy, authority over adoption, saved state or private cache.
An expired result costs just as many proof bytes as a live result of equal size.

## Reproduce

From the Z repository root, with the separate I1 source and interpreter specified
in the lab README. Use an existing Windows x64 release CPython 3.12 with headers,
its import library and an existing Zig. The first successful build used CPython
3.12.10 and Zig 0.14.1 (Clang). MSVC and 3.11 are **NOT RUN**.

```powershell
$env:PYTHONPATH = '../i1/src;../i1;.'
$env:PYTHONUTF8 = '1'
$zig = (Get-Command zig.exe).Source  # or the absolute path to the existing zig.exe
python -B -m experiments.phase2_z_ranking_ledger.build_native --zig $zig
python -B -c "from experiments.phase2_z_ranking_ledger import native as n; print(n.LOAD_NS); assert n.available()"
python -B -m pytest -p no:cacheprovider -o addopts= -q -rs experiments/phase2_z_ranking_ledger/test_native.py
```

The build only targets this lab's ignored `.local` directory. No auto-build,
package hook or PATH change. The compiler runs with explicit Windows GNU target,
C++17, O2, no exceptions, RTTI or C++ standard library. The isolated smoke probe
checks import, ABI, empty tuple and invalid container. The loader checks the
source hash, artifact hash and Python version in the local receipt before
loading the exact extension path. This catches stale local builds. It assumes
a trusted local working directory and gives no authenticity guarantee. Do not
distribute binaries or caches.

The first Windows sandbox attempt failed on compiler temporary-file permission.
The same command in the authorized desktop context built and loaded the module.
The original Python private temporary directory also left restrictive ACLs on
the moved binary and receipt. Running native-only tests under that other context
gave 3 passes and 10 skips. The authorized context ran all 13 successfully.
The build script now creates a fresh staging directory inheriting the lab
directory's permissions. Check `available()` in the same context as the
benchmark. A skip or fallback is insufficient for a native result.

## Boundary and safety

- `native.calculate(**kwargs)` takes the same ranking inputs as the pinned I1
  calculator. Batch performs validation, eligibility, Best N, tiebreaks and
  model construction in Python. Selection and summation keep Python precision.
  The native path has no arithmetic on scores beyond printing individual
  nonnegative integers. They must fit signed 64 bits, with exact Python
  integer type. Two accepted scores can still have a sum greater than 2⁶³−1.
- Sorting is in Python by player ID and by (edition ID, player ID). Tiebreak
  tokens stay Python strings. The extension sees the resulting sorted tuple
  slices. Ordering never compares UTF-16 units, locale weights or encoded bytes.
- The extension ABI is 1. Each call accepts a tuple of at most 512 records
  of one exact class and nested exact weeks. The GIL stays held. Every model
  dictionary must have the complete expected set of exact string field names.
  The writer uses the pinned I1 field order after lexicographic sorting. There
  is no generic model support. Re-audit the field types and serializers before
  considering another reference tree.
- The ASCII writer emits compact JSON escapes, including DEL, lower-case hex,
  UTF-16 pairs for non-BMP text, and short escapes for the five JSON controls.
  Lone surrogates decline so the reference serializer determines the outcome.
  I1's UTF-8 per-result adoption receipts remain on the existing engine path.
- Each call owns one 1 MiB scratch buffer. Every append checks remaining
  capacity. A successful call returns a Python-owned bytes object. The scratch
  buffer and owned references expire on return. No pointers survive the call.
  Unsupported values, malformed records or an oversized chunk discard the
  partial digest and rerun stock in `calculate`. The standalone `fingerprint(p)`
  diagnostic falls back to the batch implementation of the I1 proof. Allocation
  failure and interruption propagate without a snapshot. Signals are checked
  at chunk boundaries.
- Python writes punctuation, verified disciplinary zeros when present, and
  Run calendar metadata. It calls `hashlib.sha256.update` for every part.
  Total work includes sorting and reading every historical record. The
  historical JSON is never required in one buffer for timing. The sort can
  still allocate linear storage for keys and references. Validation and
  Pydantic output models remain costs outside the encoder.

## Evidence contract

`native.proof_bytes(batch.prepare(**kwargs))` materializes the complete input
for **small test fixtures only**. A differential test intercepts the actual I1
object at its hash boundary and compares full escaped bytes, including cases
spanning multiple chunks. The suite also covers Unicode and control characters,
A/B/A mutation, oversized numbers and strings, malformed state, bad ABI, foreign
scope and injected interruption or allocation failure at the Python call
boundary. The injections exercise abort handling, not a physical OOM or OS
signal delivered mid-instruction.

`native.probe(p)` is a strict, instrumented proof run. It refuses to report
fallback as a native sample. Times are wall nanoseconds. `load_ns` is the
one-time loader measurement including local file checks. `marshal_ns` includes
sorting and tuple slices, `native_ns` includes record reads, escaping, output
allocation and the copy into Python bytes. `unmarshal_ns` covers the returned
type and length checks. The bytes are already in Python and need no parsing.
`hash_ns` is the SHA-256 update time. `other_ns` includes schema checks,
punctuation, zeros, calendar, dispatch, finalization and instrumentation.
`proof_bytes`, `chunks` and `digest` identify the measured payload. Report
end-to-end CPU and wall separately from this diagnostic.
