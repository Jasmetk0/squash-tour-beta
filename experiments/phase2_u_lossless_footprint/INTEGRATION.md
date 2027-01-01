# Decision · LAB only · HOLD

Keep I1 storage unchanged. UC4 is the preferred independent cold-object
candidate for a future controlled evaluation. Hybrid is the smallest
experimental file. It trades a modest additional saving on W52 for shared
dependencies. Keep the two decisions separate.

| Representation | Extra dependency per read | Decision and reason |
| --- | --- | --- |
| Stock | None | Retain. Existing readers, archives and recovery paths remain valid. |
| UT1 | None | Reject for integration. Much smaller gain than columns and a slow Python loop. |
| UB1 | At most one stock base | Reject alone. The extra dereference saves little after stock deduplication. |
| UC1 | None | Keep as reference. Independent bounded 1 MiB blocks, higher overhead than UC4. |
| UC4 | None | Retain in the lab. Better footprint, larger scratch buffers, C++ cost and portability to assess. |
| UC4 plus UB1 | At most one stock base | Hold. Extra savings on W61 partly came from page occupancy. A shared base increases the number of records affected by damage. |

## Delta and compatibility

The entire git delta is under `experiments/phase2_u_lossless_footprint/`.
Production source, schemas, workflows, timeouts, test gates and application
defaults are unchanged. Only the laboratory CLI understands `.ulab`. An
older binary cannot use it. It cannot replace an exported Full, Custom or
Compact archive. Compact retains its own existing historical contract.
The lab makes no decision about what a branch, player or lower Tour may lose.

An integration candidate would need either an additional cold copy with
the complete stock original available for old binaries or a separately
versioned storage reader. The former increases total disk use if both
copies are kept. The latter requires compatibility decisions for old clients.
A literal zlib fallback per object does not give an old program permission
to open a file containing new records.

## Prerequisites for any future proposal

1. Obtain fresh approval and pin the joint engine, native builds and policies.
   Use authorized frozen representative FAX and ATP copies. Establish slot
   shares across seasons, changes in population, drafts, compaction, branch
   fan-out, locator rebuilds and page sizes. Measure p95 with adequate
   samples, cold filesystem reads, real Saved lookups, validation, Save
   latency, memory on 8 GiB Windows and a packed release with no compiler.
2. Keep existing byte, digest and domain checks. Design explicit capability
   negotiation, fail-closed opening, independent verification, deterministic
   builds and stock re-export. Test all historical formats, interruption,
   out-of-space, simultaneous access, backup and unanchored Replay. For shared
   bases, require bounded reads and an authoritative dependency and retention
   contract covering every timeline. Treat missing base data as an error.
3. Before any trial migration, calculate free space for source, output,
   rollback copy, temporary files, journal and verification. Create a separate
   verified backup. Stop writers, freeze the source, transcode into a new
   path and compare every canonical object, typed table, root and domain
   trace. Never rewrite in place. A future switch needs a separately approved
   atomic protocol with directory durability and an explicit success receipt.
4. Roll back to the untouched stock source before accepting new writes.
   After new saves, reverting an old copy alone loses history. Require a
   tested reverse converter for **all** intervening revisions and verify them
   before switching back. If it cannot prove completeness, keep both copies
   and block the switch. No migration or rollback is authorized by this lab.

The principal costs for players are accumulated SSD space, simultaneous
backup and restore space, and wait time on Save and reopening. The 25%
hypothesis is a research target. The two small cases do not establish that
a production career will meet it or keep its latency distribution.
