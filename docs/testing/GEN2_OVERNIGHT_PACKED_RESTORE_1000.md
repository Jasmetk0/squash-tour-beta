# #2207 exact-codec synthetic 1,000-player terminal proof

**Input validated; export, packing, restore and cold-open measurement not yet executed.**
This profile reuses the 128-player owner-codec harness and does not change
the product or storage implementation. No large binary is tracked or
copied to durable storage.

- [Published full W52/S2W1 proof](https://github.com/Jasmetk0/squash-tour-beta/commit/5f991c7cad5888e1e6405f3a27796a448fc69745):
  generated 1,000 players and eight Editions, verified on the product
  `f1d8d0ddd93d78e94165dc10e550dd9e68b1b59d` with a harness-only generating
  checkout `6e09d5fe193e34dc48270f2d2aa3a7ad859d70e5`.
- Input: 97,497,088 B, SHA-256
  `f2d68bfd240b036f1162cedd655c4e50ab8440d9b7ff96ab4f2348aaf88d727f`.
  Verified read-only with one pinned Run and Branch, correct Saved head/root,
  134 revisions, no Working Draft, no SQLite sidecars.
- Owner codec stays the exact three blob hashes from
  `a8342ebdf0dac2f6995e88d8529a8f95de7e8a61`. Any actual export creates a new
  manifest stamped from a separate clean checkout of the exact **f1d8**
  product; it is not acceptance of an old cross-SHA manifest.
- Positive requirements: byte-identical archive/restored SQLite; independent
  133-step anchor-free replay; fresh HTTP view at the original S2 W1 with
  1,000 retained players, eight retired, and eight Edition reports containing
  60 matches, 3,092 rallies and 68 actual ranking award rows. The
  per-Edition data must match the authority's original canonical outcome
  SHA-256 `35663bedc56eb5eee0d68ba2adf3710a58c4aa25c2706450285f9c3a297824e2`,
  and ranked contributions must equal the corresponding award ledger rows.
  Source SHA-256 must remain unchanged.
- Wrong Run, Branch and a consistently rehashed foreign engine index must
  be rejected without a destination or cache writes.

To reproduce the already completed non-executing input gate using the
locally retained original, with the locked Linux venv:

```bash
PY=/path/to/locked-linux-venv/bin/python
PYTHONHASHSEED=0 "$PY" tools/gen2_phase10k_packed_restore_128.py \
  --profile generated-1000-s2w1 --mode input-only \
  --product-checkout /path/to/clean-f1d8 \
  --owner-checkout /path/to/owner-git-object-store \
  --synthetic-checkpoint /path/to/the-authorized-terminal-checkpoint.sqlite
```

Only `--mode full` runs the complete disposable export/pack/restore and
cold proof. `--mode pack-only` skips replay but still performs the real
Phase 6 semantic archive inspection: do not treat it as a bounded-memory
lightweight probe. No hosted Actions, private FAX, Drive, Windows, owner
ref writes, retention/custody or encryption claims.
