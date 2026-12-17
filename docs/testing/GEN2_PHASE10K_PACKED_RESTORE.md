# Phase 10K: local #2207 packed-restore compatibility

This is an isolated compatibility proof, not an integration or storage
migration. It combines the **unmodified** portable pack/restore codec from
[#2207's pinned commit](https://github.com/Jasmetk0/squash-tour-beta/commit/a8342ebdf0dac2f6995e88d8529a8f95de7e8a61)
with the **exact** Phase 10K product and its existing Phase 6 archive and
runtime verifier (`5557c044356805d5bb09458eee068b54d0812e3c`). The manifest
identifies that product's engine stamp; no attestation or match check was
disabled. Keep the #2207 owner's separate vault, catalog and provider policy
out of the ordinary product workflow.

Use a clean detached checkout at the product SHA and a local repository
containing the exact owner commit and its three codec source blobs. The
script does not fetch. Run with the product's dependencies installed:

```bash
PYTHONHASHSEED=0 python tools/gen2_phase10k_packed_restore_proof.py \
    --product-checkout /path/to/clean-phase10k \
    --owner-checkout /path/to/local-git-object-store
```

All working data is generated in disposable directories, including a
private local cache and a separate pack directory. Only three owner source
files are loaded from exact immutable Git blobs. They are never added to
the product tree. The test starts an eight-player synthetic career,
runs Preview/Execute/Save through actual loopback HTTP, and captures the
first transition with the existing Phase 6 exact-engine receipt. It packs
the archive using #2207 and checks that a mismatched Branch neither
populates the empty cache nor creates a destination. The correct restore
must replay from genesis without an anchor, produce byte-identical SQLite
to the archive, open in a fresh HTTP server, perform another real week
transition and Save, and reopen to the new head without modifying the
original run.

Measured Linux local case using the same engines and assertions:

| Measure | Observed |
| --- | ---: |
| Exported SQLite | 110,592 B |
| Packed transport (including index) | 47,280 B |
| Blocks / packs | 2 / 1 |
| Replayed Saved revisions | 1 |
| End-to-end wall time, one sample | 24.388 s |

The checked-in wrapper also passed the full local scenario at the original
product mirror above. For reproduction it accepts the published byte-identical
tree at `309dab9b7b67ac919abb2b2b5137bc547b6faddd`, binds the manifest to that
checkout's own exact commit, and still refuses cross-engine identity. The
first independent local sample used the same assertions (47,282 transport
bytes in 23.639 s). This is not a storage benchmark on a real career. It
does not establish Drive custody, credentials or encryption, retention,
Windows behavior, legacy or cross-engine-SHA restore, or approval of the
other branch's 43 conflicts. No private career, Drive API or hosted runner
was opened and neither owner branch was changed.
