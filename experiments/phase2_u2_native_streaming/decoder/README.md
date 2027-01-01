# UC4 member decoder and build verification

From `experiments/phase2_u2_native_streaming` on an isolated Linux cloud host,
leave `U_ENCODER` and `U_NATIVE` unset. Keep pinned U in the sibling directory.
Use a trusted compiler, Python and zlib already available on that host.
Run this separately from any timed series.

```sh
python -B decoder/check.py
```

The check emits one JSON report on stdout. Diagnostics go to stderr. Exit 0
means all available builds and their checks passed. Inspect `cross_build`
separately. A missing compiler is SKIP. Either no compiler or a non-Linux
host gives NOT RUN and exit 2. A failed available build, sanitizer or parity
test is a failure, even for an unavailable sanitizer runtime. Preserve its
diagnostic and report the unsupported part separately. Never infer MSVC or
cross-zlib parity from two compilers using the same zlib.

The driver builds GCC and Clang serially in a private temporary directory,
loads each optimized library by absolute path and runs standalone C++ tests
under ASan + UBSan. No install or runtime activation. A manual reproduction
of the sanitizer stage, with `D` pointing at a fresh private scratch directory,
is below. Repeat with `clang++` where available. Prefer the driver for the
resource checks.

```sh
g++ -std=c++17 -Wall -Wextra -Werror -pedantic -O1 -fno-omit-frame-pointer \
  -fsanitize=address,undefined -fno-sanitize-recover=all \
  encoder/encode.cpp decoder/decode.cpp decoder/smoke.cpp -lz -o "$D/u2-san"
ASAN_OPTIONS=halt_on_error=1:hard_rss_limit_mb=2048 \
  UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 "$D/u2-san"
```

The driver requires 512 MiB free before starting and caps each child output
file at 128 MiB. Child calls have 120 s wall and 90 CPU seconds. Compiler
and Python parity processes use a 2 GiB address-space cap for the respective
checks. Python parity has 120 CPU seconds. ASan reserves large virtual ranges
and uses a sampled 2048 MiB hard RSS option where supported. These limits
alone cannot enforce an aggregate process-tree or disk quota. Use the
outer lab budget and a quota-limited scratch mount. Keep artifacts and
fixtures private. The driver cleans normal exits and handled failures.

The differential covers empty and maximal blocks, escaped and non-ASCII
text, hash sharing, frequency ties beyond 255 fields, value and key edges,
literal FF and destination capacity. Strategy 0 must match the pure U
encoder exactly. Strategy 1 must match its shortest member versus literal,
including the tie rule. Strategy 2 may only improve or equal that length.
The driver compares all three strategies byte for byte between the builds
and uses the pure U decoder to check the original bytes. It compares
malformed member outcomes with U, including mutations that remain valid.
The C++ test independently builds column payloads and checks guard bytes,
lengths, null pointers, invalid channels, truncation and the profile entry.
These are codec checks only.

## Decoder ABI 0x55324401

`u2_decoder_abi()` returns unsigned. `u2_zlib_build()` and
`u2_zlib_runtime()` return borrowed C strings. All symbols use C linkage.

```cpp
int u2_decode(const unsigned char* src, size_t n,
              unsigned char* dst, size_t expected) noexcept;
int u2_decode_profile(const unsigned char* src, size_t n,
                      unsigned char* dst, size_t expected,
                      uint64_t* counters, size_t count) noexcept;
```

Pass a single nonempty zlib member without the frame tag or length words.
The caller guarantees readable `n` bytes at non-null `src`, writable
`expected` bytes at `dst`, disjoint buffers, and real capacities. Only an
empty output permits a null destination. The profiling entry also needs
four separate writable counters. On success they contain nanosecond deltas
for scratch reservation, zlib including init and cleanup, dictionary and
stream parsing, then interleaving or literal copy. A literal skips dictionary
work. The ordinary entry never reads a clock.

| Code | Meaning |
| --- | --- |
| 0 | Exactly the requested number of bytes written |
| 1 | Invalid pointer or profile count |
| 2 | Target above 4 MiB or member above `expected + floor(expected/1024) + 32` |
| 3 | Malformed or incomplete member, lengths or transform |
| 4 | zlib internal or version failure |
| 5 | Scratch or zlib allocation failed |

Discard output and counters on failure. Never retry malformed data through
a permissive path. A single thread reuses one scratch slab that grows to
the largest target plus one byte, at most 4 MiB + 1. The extra byte catches
over-expansion. The slab survives to thread exit, so include one per active
decoder thread when budgeting. A transient zlib state and three fixed arrays
for 255 entries each add overhead. Dictionary uniqueness takes at most
32,385 pair comparisons of at most 66 bytes each. The rest consumes the
member, mask, streams and output linearly. No token tree, recursive calls,
borrowed caller pointers retained between calls or extra history reads.

Matching inflated size denotes a literal. Otherwise the decoder checks key
grammar, uniqueness, shared hash column assignment, complete stream lengths,
mask indices, 1–194 byte values and exact stream exhaustion. Literal data
takes one copy out of scratch. Transformed data writes directly from scratch
to the output. The outer caller must still check frame structure, original
bytes, digest, typed inventory, compressed envelope and domain validity.
