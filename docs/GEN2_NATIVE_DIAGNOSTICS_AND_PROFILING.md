# Gen II Native Diagnostics & Profiling (Issue #2255)

> Status: Internal diagnostic tooling and empirical verification notes (no mandatory CI changes; no production C++ changes).

## Environment

- Base commit: `buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68`
- Branch: `antigravity/track-b-native-diagnostics-2255`
- OS / kernel: `Linux-6.18.65-x86_64-with-glibc2.39`
- Python: `3.12.16`
- C++ compilers present:
  - `g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0` (ASan runtime `/usr/lib/gcc/x86_64-linux-gnu/13/libasan.so`, UBSan runtime `/usr/lib/gcc/x86_64-linux-gnu/13/libubsan.so`)
  - `Ubuntu clang version 18.1.3 (1ubuntu1)` (no `libclang_rt.asan*` / `libclang_rt.ubsan*` installed in this offline sandbox)
- Test/lint tools: `pytest 9.2.0`, `ruff`
- `memray`: **not installed** in this offline sandbox (PyPI offline; no `pip install` performed)

## Tools & Tests Added

| File | Purpose |
| --- | --- |
| `tools/check_gen2_native_sanitizers.py` | Compiles `src/beta_engine/experiment_gen2/canonical_writer.cpp` with ASan+UBSan into an isolated temp directory outside the checkout, optionally proves detector activation (`--verify-detector`), runs boundary/fuzz tests and a microbenchmark against the sanitized `.so`, compares wall-clock time against an uninstrumented `-O3` reference, and emits `gen2_native_sanitizer_report.v1` JSON. |
| `tests/experiment_gen2/test_gen2_native_fuzz_and_boundaries.py` | Deterministic 2,200-case fuzz/property suite (including `Layout::collect` `std::string_view` cache stress), exact depth/cycle/int64/bool/float/UTF-8/escape/surrogate/subclass boundary matrix, native call/verify/fallback accounting, `l5hash.py` OpenSSL `SHA256_CTX` chunked parity & corruption tests, and `pr_critical` unit tests for both diagnostic tools. |
| `tools/profile_gen2_memray.py` | Synthetic Gen II L5 workload using real `L5Store` and `ClosedSeq` across `save`, `cold_reopen_read`, `closed_seq_replay` (forcing `_freeze` and Bloom filter creation), and `compact_cold`. Captures `tracemalloc`, `/proc/self/status` `VmRSS`/`VmHWM`, `ru_maxrss`, and baseline vs instrumented wall-clock timings; runs `memray.Tracker` + `memray stats --json` when `memray` is installed, otherwise reports `memray.available: false`. |

## Reproducible Commands

```bash
# 1. Optional in-tree build for running standard + fuzz tests against _g2_canonical
/opt/pyenv/shims/python3 -I tools/build_gen2_canonical.py
PYTHONPATH="src:.:/opt/pipx/venvs/pytest/lib/python3.12/site-packages" \
  /opt/pyenv/shims/python3 -m pytest \
  tests/experiment_gen2/test_gen2_native_encoding.py \
  tests/experiment_gen2/test_gen2_native_fuzz_and_boundaries.py -v

# 2. ASan + UBSan diagnostics with negative-control detector proof and -O3 overhead check
PYTHONPATH="src:.:/opt/pipx/venvs/pytest/lib/python3.12/site-packages" \
  /opt/pyenv/shims/python3 tools/check_gen2_native_sanitizers.py \
  --verify-detector --compiler g++

# 3. Synthetic Gen II L5 memory & wall-clock profiling (python and native modes)
PYTHONPATH="src:." /opt/pyenv/shims/python3 tools/profile_gen2_memray.py \
  --revisions 8 --blobs 200 --mode python
PYTHONPATH="src:." /opt/pyenv/shims/python3 tools/profile_gen2_memray.py \
  --revisions 8 --blobs 200 --mode native

# 4. Lint & syntax checks
/opt/pipx/bin/ruff check \
  tools/check_gen2_native_sanitizers.py \
  tools/profile_gen2_memray.py \
  tests/experiment_gen2/test_gen2_native_fuzz_and_boundaries.py
```

## Observed ASan + UBSan Results

No memory-safety or undefined-behavior defects were detected in `canonical_writer.cpp` or `canonical_fields.hpp`. Both production C++ files remained untouched.

- **Compiler**: `/usr/bin/g++` (`g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`)
- **Flags**: `-std=c++17 -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all -Wall -Wextra -Werror -Wno-missing-field-initializers -fPIC -fvisibility=hidden -shared`
- **Runtime options**:
  - `LD_PRELOAD=/usr/lib/gcc/x86_64-linux-gnu/13/libasan.so:/usr/lib/gcc/x86_64-linux-gnu/13/libubsan.so`
  - `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1:abort_on_error=1`
  - `UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1`
- **Why `detect_leaks=0`**: Required when preloading ASan into uninstrumented CPython to avoid false positives from CPython arenas and immortal state. Heap/stack buffer overflows, use-after-free, invalid frees, and all UBSan checks remain active.
- **Negative-control detector proof (`--verify-detector`)**:
  - Separate `asan_probe.so` (`-fsanitize=address`) and `ubsan_probe.so` (`-fsanitize=undefined`) are compiled and executed under the exact same `LD_PRELOAD` CPython harness so UBSan's `object-size` check does not mask ASan's redzone check.
  - ASan probe: **PASS** (`returncode: -6`, matched `ERROR: AddressSanitizer: heap-buffer-overflow`).
  - UBSan probe: **PASS** (`returncode: 1`, matched `runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'`).
- **Sanitized test suite**: `tests/experiment_gen2/test_gen2_native_fuzz_and_boundaries.py` — **10 passed in 4.25s** (`returncode: 0`).
- **Native microbenchmark proof**:
  - Verify pass: `stats = {"calls": 60, "verified": 60, "bytes": 54312}` (zero silent fallbacks).
  - Benchmark loop (20 iterations × 60 payloads = 1,200 calls, 1,086,240 bytes):
    - Sanitized (`-O1` + ASan/UBSan): `0.096698s`
    - Reference (`-O3`, uninstrumented): `0.025420s`
    - Overhead ratio vs `-O3`: **`3.804x`**
- **`--compiler clang++` check**: Fails fast with clear runtime diagnostic (`ASan runtime DSO not found`) because `libclang_rt.asan*` is not installed in this image; `find_sanitizer_dso` intentionally avoids matching GCC's `libasan.so` for clang.

## Observed `tracemalloc` / RSS Profiling Results

Configuration: `--revisions 8 --blobs 200 --payload-bytes 512` (`closed_seq_page_size: 64`, `segments_appended: 66`, `frozen_pages: 1`, `elements_replayed: 198`).
`memray` status in both runs: `{"available": false, "reason": "memray is not installed in this environment"}`.

### Mode: `python`

- Baseline wall: `1.501747s` | `tracemalloc` wall: `1.396156s` | ratio: `0.93` (baseline ran cold first on a short 1.4s workload; SQLite/OS page cache warmed the second pass)
- `serial_encoding_stats`: `{}` (pure Python `json.dumps` path)

| Phase | Wall (s) | `tracemalloc` current (B) | `tracemalloc` peak (B) | `VmRSS` (B) | `VmHWM` (B) | `ru_maxrss` (B) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `save` | 0.944867 | 29,294 | 345,728 | 49,639,424 | 49,639,424 | 49,131,520 |
| `cold_reopen_read` | 0.009951 | 29,040 | 213,208 | 49,623,040 | 49,623,040 | 49,131,520 |
| `closed_seq_replay` | 0.339299 | 30,107 | 377,721 | 49,688,576 | 49,688,576 | 49,262,592 |
| `compact_cold` | 0.102039 | 30,782 | 32,674,834 | 49,909,760 | 49,909,760 | 49,393,664 |

### Mode: `native`

- Baseline wall: `1.374824s` | `tracemalloc` wall: `1.362930s` | ratio: `0.991`
- `serial_encoding_stats`: `{"calls": 200, "bytes": 76131}` (confirmed zero fallback)

| Phase | Wall (s) | `tracemalloc` current (B) | `tracemalloc` peak (B) | `VmRSS` (B) | `VmHWM` (B) | `ru_maxrss` (B) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `save` | 0.931344 | 29,982 | 347,040 | 50,610,176 | 50,610,176 | 50,380,800 |
| `cold_reopen_read` | 0.010901 | 29,848 | 214,016 | 50,593,792 | 50,593,792 | 50,380,800 |
| `closed_seq_replay` | 0.312300 | 30,915 | 378,529 | 50,667,520 | 50,667,520 | 50,483,200 |
| `compact_cold` | 0.108385 | 31,590 | 32,675,642 | 50,843,648 | 50,843,648 | 50,614,272 |

Notes from real measurements:
- `compact_cold` shows a ~32.7 MB `tracemalloc` peak in both modes due to `lzma.compress` buffer allocation (`preset=3`), while `save`, `cold_reopen_read`, and `closed_seq_replay` stay under ~0.4 MB traced peak.
- In this small synthetic corpus (~380 B average blob, 25,916 B total zlib-compressed), `compact_cold` kept all 200 blobs in zlib (`recompressed: 0`) because xz framing exceeded zlib length.
- Full native-allocation flamegraphs/stats require installing `memray` in an online/CI environment and running `tools/profile_gen2_memray.py` there; the tool's `memray` integration and `memray stats --json` parser are wired and unit-tested with synthetic JSON.

## Standard Unsanitized Test Run

`tests/experiment_gen2/test_gen2_native_encoding.py` (13 tests) + `tests/experiment_gen2/test_gen2_native_fuzz_and_boundaries.py` (10 tests): **23 passed in 2.44s** against a temporary local build of `_g2_canonical.cpython-312-x86_64-linux-gnu.so` (SHA-256 `7f2a657e0b7883289ca2cdfbc4468e4ec46e3e3b21c317c982e6f1059261df76`; removed after verification).

## Release-Gate & CI Note

- `GEN2-NATIVE-01` status is **unchanged** (`OPEN`, internal source builds only; see `docs/GEN2_HYBRID.md` and `docs/PRODUCT_RELEASE_COMPLIANCE_GATE.md`).
- No `.github/workflows/*`, `ci.yml`, `tools/build_gen2_canonical.py`, `canonical_writer.cpp`, or `canonical_fields.hpp` files were modified.
- No compiled `.so`, `.bin`, or `.sqlite` artifacts are committed or left in the working tree.
