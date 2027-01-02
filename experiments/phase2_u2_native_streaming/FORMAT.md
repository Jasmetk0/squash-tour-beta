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

## Private .u2 SQLite container

A new file uses I1 SCHEMA_L5, substituting u2_bodies for l5_blobs, plus
three reserved TEXT key/value rows in l5_meta. u2.profile is u2.i1.v1/
followed by stock, wide or adaptive. u2.source is the SHA-256 of the original
closed SQLite file and u2.inventory is the exact CP-005 typed logical
[inventory](../phase2_u_lossless_footprint/FORMAT.md). Digests use lowercase
hex. Neither physical page placement nor implicit rowid is a logical field.
Original revision sequences, roots, branch identities, locator values, table
types, metadata and original stored envelopes all enter the inventory.
No other reserved keys, schema extensions, sidecars or drafts are accepted.
Old .ulab inputs are explicitly rejected. Use U with its original receipt.

Leave stock bodies alone or replace them with a single ASCII U followed by
a UC4 (wide) or UA1 (adaptive) frame. This discriminator cannot begin a stock
zlib or XZ stream. No frame is allowed in stock. Preserve unreferenced bodies,
objects shorter than 256 raw bytes and non-reproducible envelopes. Only install
a frame when strictly smaller including discriminator and after exact decode.
A transformed object must reproduce the original level-6 zlib byte string.
Incompatible zlib builds that fail the inventory cannot publish a recovery.
The trusted outer file SHA-256 receipt must be kept independently. This is
integrity checking of exclusive generated copies, without signatures.

## Manifest and checkpoints

A private .idx has one origin(engine, file_sha, bytes, inventory, profile,
original_sha) and a WITHOUT ROWID objects table keyed by canonical SHA-256.
Each entry records raw_bytes, envelope_sha, envelope_bytes, frame_sha,
frame_bytes and transformed. The frame includes its optional discriminator.
The point reader requires independently verified frame_sha and envelope_sha
plus the canonical digest.
It returns lengths and identities only. It makes no claim about other records.

For a new output name N, .N.stage/ contains owner.json (source receipt,
direction, mode, typed inventory, stage version and zlib versions) and a
private copy with a DELETE journal. Resume explicitly under the same binding.
A committed prefix of 16-row transactions is reread and compared with original
bytes in key order. Refuse gaps, extra keys, wrong mode, broken checkpoints or
a second active writer. Validate the entire comparison before hard-linking to
a previously absent name. A crash can leave private state, including a partial
initial marker. Use a fresh name on marker failure. No power-loss guarantee.
