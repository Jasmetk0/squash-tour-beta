# U capsule v1 · generated, closed I1 copies only

This is a disposable local measurement format. It cannot be opened as an L5
career or a Portable Career. It has no production reader. The authoritative
input must remain available, exclusive and unchanged. Never expose a database
from an untrusted source to this tool. An operator records the SHA-256 printed
by the writer and supplies it to the reader independently. These integrity
checks do not provide signatures, encryption or protection against a party
who can replace both data and receipts.

## File and lookup

Start with a byte copy of the exact I1 SQLite schema. Keep every typed value,
primary key, revision, branch, locator and index. No drafts are accepted.
Rename `l5_blobs` to `u_bodies` and add two TEXT rows to `l5_meta`.

* `u.version` equals `u.l5.1/` followed by stock, token, base, columns, wide or hybrid.
* `u.inventory` is the lowercase hexadecimal SHA-256 of the typed stock inventory.
  Visit the six original tables in lexical order. Emit each name as ASCII plus
  NUL. Visit rows in declared primary-key order. Emit ASCII R and each column
  in declared order, each prefixed by its Python type name (bytes, str or int)
  and an unsigned big-endian eight-byte data length. BLOBs are unchanged,
  integers are canonical signed decimal ASCII, text is UTF-8. Emit E after
  each table. This binds original compressed bodies, including bodies without
  known incoming edges. Rowids, page numbers and freelists are physical details.

One point read uses a known original SHA-256 key and the existing primary key
index. It consumes one complete object and at most one independent base. The
request must come from an already verified fixture and mode. The experiment
does not authenticate a branch selection on behalf of the application.

A stock zlib or XZ body remains unchanged unless replaced by ASCII U followed
by one [variant frame](VARIANTS.md). The sentinel cannot begin a stock zlib or
XZ stream. UC1 uses 1 MiB raw blocks. UC4 (`wide`) has the same grammar with
4 MiB blocks and its own tag. Tags include their version. Each original digest
is checked after reconstruction. In base mode UB1's first 32 payload bytes
are the original digest of a different, stock-only object. Select the first
eligible row by rowid with the same 12-byte raw prefix as anchor. A transformed
base is rejected before decoding, so no recursive chain can form. Hybrid
first applies UC4, then UB1 only to the remaining stock rows with at most
65,536 raw bytes, using the same stock-only rule. Links are intra-file.
No shared service, global dictionary, timeline preference or cross-file link.

All modes keep the existing body for objects under 256 bytes. For other
objects the writer keeps a candidate only if the stored bytes including tag
are strictly smaller and local zlib level 6 reproduces the original envelope
byte for byte. It checks the candidate's decoded bytes against the original.
Non-reproducible envelopes stay stock. A decoder with a different zlib build
that fails the original inventory cannot publish an import. Stock mode does
no transformation and measures copy, verification, metadata and VACUUM costs.

## Limits and failure semantics

Only regular, stable, generated fixtures within 256 MiB, 100,000 blobs, 64 MiB
per raw body and the narrower limits of [accounting](ACCOUNT.md) are intended.
No WAL, SHM or journal is allowed here. The independent small-fixture
[oracle](ORACLE.md) further limits a body to 16 MiB. Full import is offline
and linear. Account for simultaneous source, staging file, SQLite rollback
journal, table rebuild and VACUUM workspace. The memory limits on a frame
are separate from SQLite, engine model, test trace and whole-process memory.

Both directions stage in a new private sibling directory, verify the supplied
checksum, use DELETE journal mode, validate the schema against I1 DDL, close
and fsync the result and publish by hard link without replacing an existing
path. Recovery recreates the original table via I1 DDL, checks the complete
inventory and runs the L5 accounting pass before publication. Hard links must
be available on the target filesystem. Failed validations leave no published
result. An existing output is rejected on retry. A process kill can leave
a private staging directory. This is not a power-loss durability protocol.

```sh
python "$U/capsule.py" pack "$D/w61.sqlite" "$D/example.ulab" wide > "$D/receipt.json"
sha=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$D/receipt.json")
python "$U/capsule.py" unpack "$D/example.ulab" "$D/example.sqlite" "$sha"
python "$U/oracle.py" "$D/w61.sqlite" "$D/example.sqlite"
```
