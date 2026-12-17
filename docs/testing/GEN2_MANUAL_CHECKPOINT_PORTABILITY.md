# Phase 10E: private manual Gen II portable checkpoint

The existing `tools.phase6_checkpoint` format
`squash.reference.sqlite.v1` now supports the L5 no-Tour manual v1 opening
and its explicitly upgraded v2 roster. The tool still captures exactly one
complete, clean, independently named L5 Run/Branch/HEAD/root. It authenticates
all reachable history and available blob bytes, reopens with the actual
manual runtime, and signs the ordered history, exact current state and
exhibition reference digests in the existing manifest. No calendar, World,
Tour, or Player ranking evidence is invented for the manual mode.
The recorded match summaries are not a second result authority.

Previously a disposable manual Run was refused before publication
(`KeyError: 'calendar_player_sporting_checkpoint'`): the old inspector
attempted to load a Tour checkpoint for every L5 database. The tool now
dispatches explicitly from the verified manual L5 payload family and uses
the existing anchor-free manual replay. All reference guards remain:
independent manifest SHA-256, exact engine/dependency/platform match,
SQLite and file integrity, single lineage, no active draft, exclusive
destination, and no fabricated recovery after an interruption. Neither
this adapter nor the test changes any private catalogue entries.

## Reproduce the local operator proof

From a clean checkout with pinned Python dependencies, use only a private,
disposable directory outside the checkout:

```sh
PYTHONPATH=src:. python -m tools.phase6_checkpoint create SOURCE_DB ARCHIVE_DIR \
  --run RUN --branch BRANCH --saved-head REVISION --root SHA256
PYTHONPATH=src:. python -m tools.phase6_checkpoint restore ARCHIVE_DIR NEW_DB \
  --manifest-sha256 INDEPENDENT_MANIFEST_SHA256 --replay
PYTHONPATH=src:. python -m pytest --override-ini addopts='' -q \
  tests/api/test_gen2_manual_checkpoint.py tests/api/test_gen2_checkpoint_portability.py
```

These are L5 invocations **without** `--native`, which is the tool's historic
option for stock/pre-migration stores. The synthetic manual test captures
v1 and v2 separately, refuses a dirty draft, wrong receipt, occupied destination
and a differently pinned engine, hides the source before restore, and compares
restored bytes and Saved/root identity in fresh processes. It replays 3 and 5
commands independently; then plays another real exhibition on the restored
v2 career, Saves, restarts and verifies the 6-command lineage. The preserved
v1 match and the v2 exhibitions are compared against actual canonical result
digests. The Phase 10D Q/Main checkpoint smoke remains a separate control.

A second local compatibility witness was generated using actual source files
from exact Phase 10D commit
[`de122cdf`](https://github.com/Jasmetk0/squash-tour-beta/commit/de122cdfa91f993b68483069282bea842b0851ea),
not just regenerated under the new engine. It retained Saved root
`16e22a3ebdaa4626ddfadad2adcf3fe98d5af9ed2ee8d3165fd51f7c65e5bf1f`,
with source SQLite SHA-256
`603765904487da927c9e35dbcbedb8f0510f6887dcffb82968d7d7bc9b2d2fb7`.
The newer engine cold-opened the exact same view, then captured, independently
restored, restarted and reproduced the 3-command anchor-free history after
moving the prior file away. These are Linux/local, synthetic single-lineage
compatibility checks, not a Windows or remote-Drive result.

## Portability and current release boundary

- A manifest continues to be bound to the exact emitting engine. When
  recovering an older transport, restore on that exact trusted engine
  first, then open a separate recovered copy on newer code, verify its old
  HEAD, root, and independent replay without any upgrade, and perform any
  reviewed migration only on a fresh successor. Never overwrite an archived
  reference or disable the manifest pin. A v1 engine intentionally cannot
  replay a new v2 suffix.
- [#2207 exact head `a8342ebd`](https://github.com/Jasmetk0/squash-tour-beta/pull/2207)
  adds separate private packing and transport. Its
  [pack reader](https://github.com/Jasmetk0/squash-tour-beta/blob/a8342ebdf0dac2f6995e88d8529a8f95de7e8a61/tools/phase8_packs.py#L119-L150)
  consumes the same checkpoint manifest and exact engine gate and
  [recovers through the existing verifier](https://github.com/Jasmetk0/squash-tour-beta/blob/a8342ebdf0dac2f6995e88d8529a8f95de7e8a61/tools/phase8_packs.py#L277-L290).
  No pack/catalogue code, Drive provider or archive format is duplicated or
  integrated here. Testing this verifier is not proof of those flows.
- Graphical import/export is held. A future managed-Admin bridge must use
  operator-authorized storage and validate the same pinned clean scope before
  it can register a recovered file. It must handle existing Run ownership,
  collisions and pending creation receipts without bypassing the catalogue
  or inventing a second authoritative history. This tool deliberately does
  not import arbitrary filesystem paths into the managed Admin, restore a
  dirty draft or transport a multi-branch graph.
