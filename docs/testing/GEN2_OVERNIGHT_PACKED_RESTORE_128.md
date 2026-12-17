# #2207 portable pack: exact product, generated eight-Edition 128-player S2 W1

This is an isolated Linux compatibility proof, not adoption of #2207's
storage/catalog/provider implementation. Product engine
`f1d8d0ddd93d78e94165dc10e550dd9e68b1b59d`, tree
`d2a2d54090145db6d7761c37c17cfebff315ff85`; unmodified codec blobs selected
from #2207 owner `a8342ebdf0dac2f6995e88d8529a8f95de7e8a61`, using the
isolation design of previous eight-player proof
`d7ac5e916dcc5404f9bb7af9fa23f37fecbaba93`. The reviewed source blobs are
also checked by SHA-256.

The existing 128-player synthetic checkpoint is pinned by its whole SQLite
SHA-256, exact Saved head and root, 134 revisions, no SQLite sidecars, and
its already reviewed origin evidence `1a9a1cdb342ab31f51e1d8745ec3bafcbc3d711d`.
The original is never opened by the runtime. Only a disposable copy is
passed to Phase 6 export, and the recovered target is separate from the
source copy and the pack store.

The capture is a **new export on f1d8**, not cross-SHA transport. The source
database was generated earlier; its original engine SHA is not used as
the new manifest's producer. The manifest must match the clean exact
checkout. Independently wrong Run and Branch, and a validly checksummed
test index with a foreign engine SHA, must all fail before creating a
restored target or populating the cache. None of the production verifiers
were patched or configured to accept a foreign stamp.

Run the proof script from the evidence commit, with the usual locked
Linux dependencies, a separate clean checkout of the exact product SHA,
and a local Git object store containing the three exact owner blobs:

```bash
PYTHONHASHSEED=0 python tools/gen2_phase10k_packed_restore_128.py \
  --product-checkout /path/to/clean-f1d8 \
  --owner-checkout /path/to/local-git-object-store \
  --synthetic-checkpoint /path/to/generated-128-auto-eight-editions-S2W1.sqlite
```

No binaries, private career, Drive API, hosted runner or branch settings
are part of this proof. Cross-engine exports, full owner integration
(including the separately reported 43 textual conflicts), vault custody,
encryption, retention, Windows and licensed reference data all remain
outside its scope.

## Observed result, one end-to-end attempt

| Measure | Observed |
| --- | ---: |
| Exported SQLite / packed transport, including index | 20,127,744 B / 19,151,212 B |
| Reduction versus this full exported SQLite | 976,532 B (4.85%) |
| Blocks / pack objects | 308 / 5 |
| Export / packing | 3.942 s / 0.593 s |
| Restore, integrity checks and complete anchor-free replay | 92.766 s |
| Fresh restored HTTP read | 12.028 s |
| HTTP Preview/Execute/Save and next fresh-process read | 9.471 s |
| Whole observer wall time (includes negative cases) | 118.930 s |

The verified archive SQLite and restored SQLite were byte-identical.
The restored server reproduced all eight Editions, 60 real matches and
3,388 rallies, and the original signed head with 134 revisions. The
authoritative preexisting fixture evidence records 68 ranking award rows;
the archive byte comparison and unchanged full per-Edition HTTP projection
preserved them through the continuation, without re-running those matches.
The real Preview/Execute/Save advanced S2 W1 to S2 W2 (135 revisions,
new Saved head `gen2-saved-a7a5bf60b56b4a0faef08e6f4f67857d`), and a
second independent server returned the new head and same historical
Edition projections. The original source SHA-256 remained unchanged.

The pack reduction is modest compared with the eight-player proof and
does not measure incremental block reuse. Timing is a single local
observation with potentially concurrent overnight work, not a paired
engine/storage speed comparison. See the [machine result](GEN2_OVERNIGHT_PACKED_RESTORE_128.jsonl).
