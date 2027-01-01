# Reading a U1 balance sheet

Use Python 3.11+ with the I1 dependencies and SQLite built with `dbstat`. In these commands
`I1` is the clean `836e2281ea38ac667b2d9be35febacff4c8d0d9d` checkout. `U` is the directory containing this file.

```sh
export PYTHONPATH="$U:$I1/src:$I1"
python "$U/account.py" /tmp/generated.sqlite > /tmp/ledger.json
python -m unittest -v test_account
```

Only supply a **stationary laboratory copy** of a generated sporting career. Do not copy
an active database or inspect a user's files. Exit 0 means the accounting pass completed.
Exit 2 and `complete=false` indicate missing or unsupported evidence. Retain the physical
inventory when available. Diagnostics exclude paths, IDs, unexpected SQL names and body
text. An exception outside the supported input contract can terminate without a report.

## Contract of `phase2_u.account.v1`

* All sizes are bytes. `physical.total_bytes` sums file lengths of the main file and
  present WAL, SHM and rollback journal. This is the on-disk representation including
  sidecars. Filesystem block rounding and sparse allocation are outside the measure.
* `physical.tables` groups `dbstat` pages of the immutable main image by object, including
  SQL indexes and the schema. Each row satisfies
  `bytes = payload_bytes + unused_bytes + overhead_bytes`. `overflow_bytes` is a
  **subset** of bytes. Add object bytes, `freelist_bytes` and `remainder_bytes`
  (e.g. pointer map pages) to obtain the exact main file size. The unauthenticated
  `l5_index` locator cache is distinct from SQL indexes. The signed Bloom pages, result
  and submission evidence remain part of the authenticated history.
* `logical` reads the last committed image. SHA-256 and length of all source files are
  checked before and after the pass. For WAL, the CLI stages a private copy of main
  and WAL, checks one generation of complete frames, checksums and commit boundary,
  and lets SQLite rebuild SHM there. Provision temporary space for that copy. Recycled
  WALs with stale frames, torn tails and hot journals are out of scope. WAL overlay
  pages must never be added to the main page totals again.
* The supported schema is the six I1 stock L5 UTF-8 tables, format `g2.ledger.l5.v1`,
  with a Saved sports graph, four component manifests and the normal or K27 summary.
  Manual-only and setup-only variants may return incomplete. Readers verify SQL
  integrity, stock header identity and ancestry, drafts and locator references,
  manifest windows, segment continuity and availability of referenced bodies.
  Every body must pass stock single-member framing, digest and UTF-8 checks.
  The read limits are 64 MiB packed, 128 MiB decoded, 16 MiB for graph documents and
  64 MiB XZ decoder memory on preflight. Exceeding these caps fails the pass.
  The counters, graph metadata and size samples grow with the number of records.
  The pass revisits shared manifest and closed sequence metadata per revision.
  It is an offline inventory, unsuitable for the hot query path.
* `logical.classes` counts `l5_blobs` once per digest. `stored_bytes` counts compressed
  bodies, `raw_bytes` counts authenticated bytes, and `factor` is raw divided by stored.
  `stored` and `raw` show mean, nearest-rank p50, maximum and p95 (null below 20).
  `payload_bytes` includes the digest and SQLite record header. `overflow_bytes` charges
  exclusive overflow pages using the SQLite file format §§1.6 and 2.1, assuming zero
  reserved bytes. The two totals must match the committed view's `dbstat` values
  for `l5_blobs`. Shared leaf pages and tree overhead remain at table level.
* `reference_bytes` counts stored bytes once per distinct (Saved revision, digest)
  pair in the recognized header, manifest and closed-sequence graph. `shared_count`
  counts bodies seen from multiple revisions. These references already share storage.
  A digest with no known edge is `unclassified`, with zero reference bytes.
  Multiple roles get one bucket. Neither condition establishes disposal rights.
* The stock event reader validates checkpoint events. `cp.slot` includes the complete
  slot and its accepted matches. The counters `slots`, `matches` and `rallies` cover
  distinct slot bodies and their contained records, including alternate branches.
  The same sporting identity in different slot bodies can contribute multiple times.
  The other events are `cp.events`. Default `bytes_per` divides the whole footprint by
  positive match, rally and revision counts. Provide `--players N --weeks N` using
  known fixture denominators. Optional `--matches N --rallies N` override denominators
  only. Report these inputs alongside the results.
* `complete` covers the inventory contract above. It cannot certify domain semantics,
  detect removal of a wholly unreferenced object without an external inventory, or
  replace Replay, Save, Restore, Fork and Portable validation.

Tests use synthetic structural L5 envelopes with no sporting content. The separate W52/W61
generated runs exercise the real event bodies.
