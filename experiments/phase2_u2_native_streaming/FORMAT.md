# U2 · private generated fixtures only

## Object streams

Use stock by default. This is a closed experiment for the recorded I1 profile.
Integers are unsigned big endian. An encoded object is self-contained.
It has no history links, seed inputs, external dictionaries or JSON parser.

* UC4 is exactly [U's independent wide frame](../phase2_u_lossless_footprint/VARIANTS.md).
  Three ASCII bytes UC4, u32 raw size, then one u32 length and one zlib
  member per 4 MiB raw block. The final block may be short. Encode one empty
  block at size zero. Strategy 0 follows U even if the literal deflates better.
* UA1 uses the same layout with a u8 after the size. Values 0/1/2 mean
  256 KiB/1 MiB/4 MiB throughout this object. Reject every other value.
  Read at most the first 65536 bytes. Choose 0 at size <=256 KiB, on FF
  in this sample or if field hits < floor(sample length / 256). Otherwise
  choose 2 at size >1 MiB with at least one hit per 48 sample bytes, else 1.
  These thresholds are uncalibrated. Each block competes independently.
  Strategy 1 tries literal then full columns. Strategy 2 (UA1 writer) also
  tries a subset, retaining field k iff count × (length(k) − 3) > length(k) + 5.
  This charges even a shared hash channel in full. Only strictly smaller
  compressed trials replace the incumbent. No platform timers enter selection.
* Both use the exact nonoverlapping FIELD matches in codec.py. Select up to
  255 repeated keys by frequency, ties by first position, then sort by
  reversed key bytes. The column rule, FF escape, dictionary, shared hash
  stream, delimiters and raw-length literal sentinel are unchanged from U.
  Only try a transform shorter than the raw block. FF in the block forces
  literal. Preserve each lexical byte, including split multibyte sequences.
  Readers reject truncated or surplus members, values or trailing data.

Raw limit 64 MiB, frame 65 MiB, member length <= n + floor(n/1024) + 32
for its raw n. A caller must supply the size independently and authenticate
the complete result. Block streams use exact blocking reads. The byte-array
convenience methods necessarily retain a whole object. They do not authenticate
the digest. A successful zlib decode is insufficient evidence of equality.

## C ABI and reference

C++17 with zlib headers and library. A trusted local library must export
u2_encoder_abi() = 0x55324501 and u2_decoder_abi() = 0x55324401, plus
u2_zlib_build() and u2_zlib_runtime() returning constant C strings.

```c
int u2_encode(const unsigned char *src, size_t n, unsigned char *dst,
              size_t cap, size_t *used, unsigned strategy);
int u2_decode(const unsigned char *member, size_t n, unsigned char *dst,
              size_t expected);
```

All buffers are caller-owned, disjoint, valid for their declared lengths
until return. One raw block ↔ one zlib member. Discard output on error.
Codes 0 success, 1 arguments, 2 bound, 3 malformed, 4 zlib internal,
5 allocation, 6 insufficient capacity. The Python wrapper borrows immutable
input, reuses one destination per serial Codec and copies only used bytes
back. Native zlib is inside each block call. No exceptions cross the ABI.
Without a compiler, codec.py uses independent Python separation/trial logic
and the pinned U Python mask reader. Unset U_ENCODER and U_NATIVE.
Deflate bytes can vary by build. Equality and original-envelope tests must
be rerun on each build. No cross-version compatibility presumption.
