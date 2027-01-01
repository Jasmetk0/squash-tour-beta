# U3 byte filters v1

The inputs are original authenticated bytes from isolated careers or synthetic
test bytes. No JSON value is parsed, regenerated, rounded or normalized. Byte
patterns are compression hints only. In particular a match inside a quoted
string, an escape or a split UTF-8 code point has no semantic interpretation.
The original domain reader and its checks remain necessary after reconstruction.

`encode(mode, raw, base=b"")` and `decode(mode, frame, size, base=b"")` use
Python bytes and unsigned lengths. `size` comes from the container. Every
frame begins with a three-byte tag and a four-byte big-endian raw size.
All integer lengths below are four-byte big-endian unless marked u8. Every
compressed member uses the zlib envelope at level 6. No external dictionary
file, service or additional dependency is required.

| Mode | Question | New cost |
| --- | --- | --- |
| `token` / UT1 | Does shortening recurring names and identities put more repetitions inside the deflater window? | Block-local explicit dictionary, two-byte substitutions and a lexical scan on encode. |
| `base` / UB1 | Can distinct objects reuse stable edges and nearby content after exact-object deduplication? | Forty bytes for base binding and edge lengths, with the digest doubling as the link for one extra authenticated read. |
| `columns` / UC1 | Does bringing values of the same field together and preserving their positions compress dynamic rally evidence better? | Mask, per-stream lengths, lexical scans and interleaving work at read time. |

## Independent frames

UT1 and UC1 divide raw bytes into 1 MiB blocks. UC4 uses the same column transform with 4 MiB blocks, with one short final block
when needed and one zero-size block for empty input. Each block is stored as
the compressed length followed by exactly one compressed member. Inflating to
the expected raw block length denotes literal bytes. A shorter result must be
a transform. If the proposed transform would occupy at least the original
length before deflation, or if the block contains byte FF, the writer uses
literal bytes. Actual stored size still needs comparison against stock.

A transformed block begins with a dictionary count (u8, 1–255), then that
many entries in reference order, each a u8 length and an exact byte sequence.
References in the mask are FF and a zero-based u8 index. Other mask bytes
are copied verbatim. Each transformed block has its own dictionary.

* UT1 uses the most frequent recurring quoted ASCII tokens, including an
  optional immediately following colon, sampled from the first 128 KiB.
  Ties follow first occurrence. The rest of the block is the mask. A reference
  appends the specified dictionary entry once, without recursion.
* UC1 and UC4 select up to 255 recurring field names by frequency across the block,
  then orders the names by their reversed byte strings to group common suffixes.
  Entries include quotes and colon. The mask is length-prefixed. The remaining
  data holds length-prefixed streams in first dictionary encounter order.
  Each entry has its own stream, except keys ending in `_hash":` share one
  stream to keep related digests adjacent. References append the specified
  dictionary entry followed by the next exact value from its stream. Values
  are stored in encounter order, with a NUL delimiter after each. Every
  selected value is 1–194 bytes and excludes NUL. The writer patterns
  `_TOKEN` and `_FIELD` in variants.py specify the candidates exactly.

## Single-base frame

UB1 stores SHA-256 of the entire supplied base (32 bytes), common prefix
length, non-overlapping common suffix length and one zlib member for the
remaining literal middle. The preset dictionary is up to 32,768 bytes of
the base starting at the first byte after the prefix. Reassembly takes the
prefix and suffix directly from the independently authenticated base. The
empty base is valid. The outer container must enforce depth one, detect a
missing dependency and account for its locator. UT1, UC1 and UC4 ignore the
optional base and are independently decodable.

## Bounds and verification

* Raw and base each have a 64 MiB ceiling. Compressed frames have a 65 MiB
  read ceiling. Signed, boolean or oversize declarations fail. Inputs outside
  the lab budget require an explicit rejection or separately checked stock
  path, never truncation.
* The inflater reserves one extra byte to detect excess output and checks
  EOF and trailing input. UT1, UC1 and UC4 cap each compressed member at raw
  block bytes plus floor(raw block bytes / 1024) plus 32. The decoder uses
  block-sized scratch, checks dictionary indices and bounds expansion,
  rejects missing and surplus column values and consumes the entire frame.
  UB1 checks edge bounds against both sizes and limits the inflated middle.
  The Python reference holds complete input and output buffers and can make
  an additional output-sized copy. These byte limits do not bound process RSS.
* Invalid arguments, malformed lengths, unknown versions and failed checks
  raise `ValueError`. A successful decode alone cannot authenticate a frame.
  The container must check the recovered SHA-256 against its independently
  bound original identity. Tests and migration experiments must also compare
  original and recovered bytes directly. No authority to drop records,
  re-sign evidence, modify the runtime or translate Portable Careers follows
  from these filters.

From this directory run `python -m pytest -o addopts= -q test_variants.py`.
The tests exercise deterministic reconstruction across numeric spellings,
types, empty input, key order, Unicode and arbitrary byte boundaries, multiple
fields sharing a stream, cap enforcement, wrong dependencies, malformed
blocks and invalid frame versions. They exercise the filters only.
