# Gen II Interning, Canonical Records, L5 Hash & C++ Writer Optimization (Slice 1)

This note records the exactness-preserving optimizations and reproducible component
measurements on branch `antigravity/claude/gen2-intern-and-canonical-perf`
(base `buuk` @ `fa4cd02dc5227768f75b3d12d3501a40ded30a68`).

> **Scope note:** All timings below are isolated **component micro-benchmarks**
> (`tools/bench_gen2_intern_canonical.py`, `PYTHONHASHSEED=0`, 3 repeats, median wall time
> and `tracemalloc` peak). Whole-simulation / end-to-end API / SQLite replay timings were
> **not** measured here (`sqlalchemy`, `httpx`, and `memray` are not installed in this
> environment), so component speedups must not be extrapolated linearly to full runs.

## Changes

1. **`src/beta_engine/experiment_gen2/intern.py`**
   - Exact scalar fast path via `type(value) in _EXACT_SCALARS` (`str`, `int`, `bool`,
     `type(None)`, `bytes`, `float`), preserving the `isinstance` fallback for subclasses
     (`IntEnum`, `StrEnum`, etc.).
   - Dedicated `str_int_pairs: dict[tuple[str, int], tuple[str, int]]` cache inside `_Pass`
     for non-root exact 2-tuples `(str, int)` (`type(a) is str and type(b) is int`), while
     still checking `self.seen` first so `visited`/`shared` counts match identically for
     aliased objects. `StreamShare.stats["canonical_values"]` reports
     `len(self.state.table) + len(self.state.str_int_pairs)`.
   - Single-pass flat loop for general `tuple` values (replacing three generator
     comprehensions).
   - Direct `fields.items()` iteration on frozen `BaseModel` instances without allocating
     a `list(fields.items())` copy.
   - All exactness invariants preserved: `-0.0` vs `0.0` (`float.hex()`), `1` vs `True`,
     `IntEnum`/`StrEnum` isolation, `model_fields_set`, mutable containers untouched,
     private/extra models not merged, and root identities preserved.

2. **`src/beta_engine/experiment_gen2/canonical_writer.cpp` & `canonical_fields.hpp`**
   - Immediate scalar fast path in `encode()` (`Py_None`, `Py_True`, `Py_False`, exact
     `str`, `int`, `float`) before acquiring `Encoder`.
   - GIL-protected reusable scratch `Encoder` with `ScratchGuard` RAII re-entrancy guard
     (falling back to a stack `Encoder` if re-entered).
   - Lazily grown `levels` vector (only allocated up to actually visited depth). Inside
     `Encoder::dict()`, `levels[depth]` is re-indexed per member and `field.value` is
     copied before recursive `write()`, preventing vector reallocation from invalidating
     `Layout&` or `Field&`.
   - `Encoder::reset()` calls `Layout::clear()` up to `max_used_depth` (zero dangling
     `PyObject*` or `std::string_view` retained between calls) and shrinks `out` back to
     4 KiB whenever capacity exceeds 256 KiB.
   - No compiled `.so` is committed.

3. **`src/beta_engine/domain/canonical_records.py`**
   - Cached `type(record).__qualname__.encode() + b"\0"` per type in `_TYPE_PREFIX` and
     hashed via `hashlib.sha256(prefix); digest.update(text)` to avoid concatenating
     prefix and JSON bytes.
   - In `join_object()`, when `scoped_writer.get() is None`, exact `str` keys use a
     bounded `_KEY_BYTES_CACHE` (capped at 4096 entries). When a `scoped_writer` is
     active, `canonical_bytes(key)` is still called for every key so stats/verify stay
     exact.

4. **`src/beta_engine/experiment_gen2/l5hash.py`**
   - Cached bound `SHA256_Init`, `SHA256_Update`, and `SHA256_Final` callables once in
     `_crypto()` (while still calling `_crypto()` from `Sha256State.__init__` so tests
     that patch `_crypto` continue to work).
   - `CheckpointHash._extend()` updates `b","` (when non-empty) and the encoded event in
     separate `.update()` calls instead of concatenating `separator + encoded`.

## Reproducible Before / After Results

Command (run before and after edits on Python 3.12.16, GCC 13.3.0, Linux x86_64):

```bash
PYTHONHASHSEED=0 PYTHONPATH="src:.:/opt/pipx/venvs/pytest/lib/python3.12/site-packages" \
  /opt/pyenv/shims/python3 tools/bench_gen2_intern_canonical.py --with-cpp
```

| Benchmark | Baseline median (s) | After median (s) | Speedup | Baseline peak (B) | After peak (B) | SHA-256 parity |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `intern_stream_share` (11 × 1,040 players) | 31.701466 | 9.600174 | **3.30×** | 44,943,600 | 43,094,560 | exact (`559b0d22…`) |
| `canonical_model_bytes_and_core` (11 × 1,040) | 4.250552 | 3.966656 | **1.07×** | 24,946,342 | 24,946,374 | exact (`2f8b6d0f…`) |
| `canonical_join_object` (4,000 × 14 keys) | 0.537843 | 0.161134 | **3.34×** | 4,005 | 4,029 | exact (`479e7a26…`) |
| `l5hash_checkpoint_hash` (250 events, 240 B / 3.2 KB) | 0.007079 | 0.007813 | 0.91× | 1,143,969 | 1,143,969 | exact (`ae26014a…`) |
| `cpp_g2_canonical_encode` (3,000 × scalars + dicts) | 0.276919 | 0.240951 | **1.15×** | 23,324 | 23,324 | exact (`41e7224a…`) |

Exact stats preserved on `intern_stream_share`:
`visited=674982`, `shared=663992`, `canonical_values=15064`.

Exact bytes preserved on `canonical_model_bytes_and_core`:
`bytes=14608221`, `core_bytes=14608221`.

Exact mid/final digests preserved on `l5hash_checkpoint_hash`:
`mid_fp=231c453c02d9f43d`, full SHA-256 `ae26014a…`.

> **Observation on `l5hash_checkpoint_hash`:** On this 250-event mix (200 events ~240 B,
> 50 events ~3.2 KB), replacing `separator + encoded` with two `.update()` calls added
> 249 extra `ctypes` calls to `SHA256_Update`, making the 7 ms micro-bench ~0.73 ms slower
> (0.91×). The change eliminates transient concatenation copies for very large events;
> follow-up work could benchmark a multi-MB event stream or move the extension loop to a
> single buffer/native helper if `l5hash` ever shows up in profiling.

## Verification

- **C++ build & conformance:** `tools/build_gen2_canonical.py --replace` compiled cleanly
  with `-std=c++17 -O3 -Wall -Wextra -Werror` and passed the built-in ABI/conformance
  probe (built transiently; `.so` deleted before commit).
- **C++ ASan + UBSan:** Compiled transiently with `-fsanitize=address,undefined` and
  exercised scalars, Unicode escapes, signed zero, depth 0–63, depth 64 rejection,
  >256 KiB buffer shrink reset, unsupported values, lone-surrogate exception unwinding,
  and post-exception reuse (`ASAN_UBSAN_OK`, `UNWIND_RESET_OK`; `detect_leaks=0` due to
  CPython runtime globals on exit). Note: during initial testing, ASan/benchmark caught a
  real vector-reallocation dangling reference when `levels.resize()` ran inside recursive
  `dict()` traversal; this was fixed by re-indexing `levels[depth]` and copying
  `field.value` prior to recursive `write()`.
- **Pytest (with transient `_g2_canonical.so`):**
  - `tests/experiment_gen2/test_gen2_intern_canonical_perf_parity.py`: passed (6 tests, `pr_critical`)
  - `tests/experiment_gen2/test_gen2_native_encoding.py`: passed (13 tests)
  - `tests/infrastructure/test_canonical_record_budget.py`: passed (4 tests)
  - `tests/infrastructure/test_canonical_text_proofs.py` & `tests/infrastructure/test_native_runtime_canonical_single_pass.py`:
    blocked during collection in this environment by missing `sqlalchemy`.
