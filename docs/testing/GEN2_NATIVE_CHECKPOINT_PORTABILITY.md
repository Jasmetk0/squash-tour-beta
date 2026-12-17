# Phase 10D: native Q/Main checkpoint recovery

[One local smoke](../../tests/api/test_gen2_checkpoint_portability.py) joins the
existing configured native creation, ordinary loopback Gen II Admin,
[`phase6_checkpoint` CLI](../../tools/phase6_checkpoint.py) and independent L5
audit. It adds no archive format or sporting runtime code.

- Start with a parentless W52 L5 Run of 16 generated players and an authored
  synthetic Category; use seven actual ranked professionals to play three
  Qualification and three Main matches. The actual qualifying winner appears
  in Main. Save the published W5 ranking and verify Q/Main awards.
- Before clean Save, the existing capture refuses a pending Q draft and
  publishes no archive. After Save, SQLite backup, integrity checks, rehash
  and independent inspection capture the pinned Run, Branch, head and root
  without modifying the source. Keep the manifest receipt independently.
- Import rejects a wrong receipt and an occupied target. With the original
  database and authored source Package unavailable at their old paths, restore
  to a new file using `--replay`. Check exact exported/restored SQLite hashes,
  the full Saved projection and lineage after a fresh server process, all six
  original full match record hashes (rallies, timeline, stamina), and a
  separate anchor-free audit of the reopened database.

## Reproduce

Use the repository's locked Python 3.11 environment and a clean source
checkout. The CLI binds its manifest to the exact checkout, platform and
runtime versions; both archive operations in this smoke run in separate
processes. Test data are generated in disposable directories outside the
repository.

```bash
PYTHONPATH=src:. python -m pytest -q \
  tests/api/test_gen2_checkpoint_portability.py --durations=1
```

On composed base `f1c0826a53808344fbebe19557b68c6a08a179f5` with these test
sources, Linux x86_64 / CPython 3.11.18 / SQLite 3.55.0: **1 passed in
38.28 s** (test call). The verified snapshot has nine total revisions, 110
rehashed blobs and 10 commands. Replay without an anchor traversed all eight
post-root revisions. This run's archive and restored SQLite were both 823,296
bytes with SHA-256
`b9ef4ac753b48f005845161a2f86605affee0c297ceeca3a31fd7518fe061052`. This is
evidence for the recorded local run, not a hardcoded digest expectation for
future test environments.

## Boundary

The CLI's historical `--native` flag refers to the **stock pre-migration**
format; this native Gen II witness takes the default L5 path. The historical
`migration` entry in the manifest identifies the first L5 lineage pair; here
that pair is from genuine parentless Gen II creation, not migration.

This is single-branch same-runtime operator recovery to a fresh location, not
Master §24's graphical/full/custom/compact product import, managed catalogue
registration/replacement, archive of multiple branches, transfer across OS
builds, independent-copy ID remapping, or proof that name-only manual Runs
without a sporting World are supported by this verifier. It does not import
or certify [#2207's separate pack/catalogue work](https://github.com/Jasmetk0/squash-tour-beta/pull/2207).
That work's Windows and Linux fixture evidence cannot be transferred to this
exact branch. This case is local Linux evidence only; it used no private
career, cloud transfer, cross-host recovery or hosted jobs.
