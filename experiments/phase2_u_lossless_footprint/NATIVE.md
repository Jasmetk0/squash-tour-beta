# Optional C++17 expansion of a U block

The Python profile on an I1 W61 slot attributed 337 of 366 ms to
`_restore`, with 96,191 field occurrences and about 6 ms spent inflating.
This diagnostic motivated replacing the loop over mask references in UC4, UT1
and UC1 only. The encoder, compressed bytes, container lookup, digest check,
UTF-8 check and stock path are unchanged. Timings for comparison should
include the complete read path and use a separate unprofiled process.

From this directory, with a private temporary directory and trusted compiler:

```sh
build=$(mktemp -d)
g++ -std=c++17 -O3 -fPIC -shared -fvisibility=hidden -Wall -Wextra -Wconversion -Werror -pedantic restore.cpp -o "$build/restore.so"
python -m pytest -o addopts= -q test_native.py test_variants.py
U_NATIVE="$build/restore.so" python -m pytest -o addopts= -q test_native.py test_variants.py
```

With `U_NATIVE` absent, ordinary decoding always uses Python. When the
variable is present it must name an absolute path to the locally built,
trusted library. Only the operator should supply this path. Loading an
arbitrary library executes code. The loader caches one successful binding
per process and checks ABI magic `0x55520002`. Use a fresh process for a
different build. Empty, relative, missing or incompatible library settings
fail a requested variant decode. A native check failure also fails the
decode. There is no automatic retry after rejection. A capsule containing
only original stock bodies may never call a variant decoder.

## Boundary and costs

1. Python checks the variant envelope, declared original size and bounded
   zlib member. Literal blocks bypass expansion. On a transformed block
   Python still validates dictionary entries, their spelling and uniqueness.
   It derives the channel map, including the shared hash stream.
2. The `ctypes` binding calls the C ABI `u_restore_v1` once per transformed
   block. Arguments are immutable bytes and their u32 length, an immutable
   channel map and its u32 length (zero for tokens), and a disjoint writable
   bytearray and its u32 capacity. Capacities must match the actual buffers.
   The immutable buffers are borrowed for this call only. Embedded zero
   bytes are data. The C++ function does no heap allocation and retains
   no pointers. Two stack arrays of 255 spans each use about 8 KiB on LP64.
3. C++ checks all record lengths before advancing, requires a nonempty
   payload shorter than the target, enforces the 4 MiB target cap, verifies
   channel and key indices, requires values of 1–194 bytes and checks
   exact output length and exhaustion of all streams. Success returns 1.
   On 0 the wrapper discards any partial output and raises ValueError.
4. Per block the binding allocates a zeroed output bytearray and, for
   columns, up to 255 bytes of IDs. Python copies dictionary entries, the
   C++ loop reads the original inflated bytes directly, and Python extends
   the final accumulator from the result. Converting that accumulator to
   immutable bytes also costs one full output copy. Include these steps,
   dispatch, hash and all subsequent checks in end-to-end comparisons.

## Verification scope

With the variable unset, the native test fixture compiles into pytest's
private directory when a POSIX g++ or clang++ is available. Otherwise native
tests require an explicit library or report a skip. The checks compare
Python and C++ on valid and malformed transformed data, including all
prefixes and a seeded bit change at each payload position of two small
samples. They prove dispatch, numeric and Unicode byte equality, shared
channel order, buffer limits and rejection of missing requested builds.
A byte change may be valid compressed data. Capsule authentication is still
required to reject changed history.

Cloud Linux with GCC 14.2 ran 24 focused tests with the default command,
24 with the explicit optimized library and 24 with a separate undefined
behavior sanitizer build (`-O1 -fPIC -shared -fsanitize=undefined
-fno-sanitize-recover=all` in place of the optimization and warning flags).
All returned zero. Clang and MSVC were not run. For Linux Clang substitute
`clang++` in the same commands. Proposed Windows acceptance requires
64-bit CPython with matching x64 MSVC, a private `cl /std:c++17 /O2 /EHsc
/LD restore.cpp` build and absolute DLL path, the same differential and
domain tests, and a separate 8 GiB SSD measurement before any decision.
No library belongs in the repository or runtime package.
