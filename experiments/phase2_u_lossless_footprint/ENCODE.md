# Optional C++17 UC1 and UC4 lexical separation

An I1 slot diagnostic attributed 162 of 191 profiled ms to the lexical
loops. This motivated replacing the two Python scans of the block with a
single bounded C++ scan and an ordered emission pass. This library changes
only the mapping from a block to the pre-deflate column payload. The writer
still chooses whether to retain a transformed block and whether to retain
the original authenticated stock body. UT1, UB1 and zlib
framing are unchanged.

From the laboratory directory with a private temporary directory:

```sh
build=$(mktemp -d)
g++ -std=c++17 -O3 -fPIC -shared -fvisibility=hidden -Wall -Wextra -Wconversion -Werror -pedantic separate.cpp -o "$build/separate.so"
U_ENCODER="$build/separate.so" python -m pytest -o addopts= -q test_fast_columns.py
```

Set `U_ENCODER` for explicitly selected encoding processes only. It must
point to a trusted local build by absolute path. Choosing an arbitrary
shared library executes code. The loader caches one successful binding
per process and checks ABI magic `0x55530002`. Use a fresh process for a
different build. The default writer uses Python. Decoder selection through
`U_NATIVE` is independent. A failed native separation raises ValueError.

## Algorithm and bounds

* `u_separate_v1` accepts a borrowed immutable input pointer, u32 byte
  length, disjoint mutable pointer and u32 capacity. Capacities must match
  the actual buffers. An int result gives bytes written, or −1 on failure.
  C++ catches exceptions and keeps no pointers after the call.
* Scan the exact bounded ASCII grammar of `variants._FIELD` with leftmost
  non-overlapping matches and the same closing delimiter lookahead.
  Store offsets into the input and count frequencies using an ordered map
  keyed by byte view. Ties use first occurrence. Retain up to 255 recurring
  keys, then sort by reversed bytes. Emit the mask and streams in encounter
  order, sharing the `_hash":` channel. The pass never converts a number.
* A block is at most 4 MiB. A match and delimiter need at least six bytes,
  giving at most 699,050 hits and at most that many map entries. Each
  selected match costs two mask bytes and one extra stream delimiter but
  removes at least four key bytes. Thus mask and stream payloads together
  occupy at most the original byte count. Header overhead is bounded by
  one count byte, 255 keys of at most 67 bytes including length, one mask
  length and 255 stream lengths, at most 18,110 bytes.
* The Python wrapper allocates and zeroes that maximum output buffer per
  call and copies the used bytes once. C++ holds the map, offset vector,
  mask, up to 255 streams and a vector of recurring-key pointers. Their
  actual allocation cost depends on the standard library. Compare full
  encode paths including the binding, copies, zlib, verification and I/O.

## Verification

The five focused tests compare complete pre-deflate output including masks,
dictionary tie breaking and values against Python. They cover boundary
lengths, mixed Unicode and arbitrary bytes, partial final tokens, a full
1 MiB block, shared hash columns, dictionary saturation, output guards and
bad settings. Without an explicit library the test fixture builds in a
private temporary directory on POSIX if g++ or clang++ is available and
reports a skip when no supported compiler is present.

GCC 14.2 Linux optimized and separate UBSan builds each passed these five
tests, exit 0. For the latter replace optimization and warning options
with `-O1 -fsanitize=undefined -fno-sanitize-recover=all` retaining
`-std=c++17 -fPIC -shared`. As an additional read-only check, iterate all
`digest,body` rows of `l5_blobs` in the generated closed W61 and W52
fixtures, authenticate with I1 `l5store._authenticated_bytes`, slice from
offset zero every 1 MiB and compare `fast_columns.separate(block)` to
`variants._separate(block)`. All 118 W61 blocks from 114 bodies and 189
W52 blocks from 155 bodies matched byte for byte, exit 0.

Clang and MSVC were not run. For Clang repeat with clang++. For Windows,
acceptance would require x64 CPython and x64 MSVC, a private build with
`cl /std:c++17 /O2 /EHsc /LD separate.cpp`, the absolute DLL path and the
same differential and domain checks plus separate 8 GiB SSD measurements.
