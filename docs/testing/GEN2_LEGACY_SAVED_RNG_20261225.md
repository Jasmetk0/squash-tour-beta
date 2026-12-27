# Native Gen II Saved careers before sport-rng.v3

Internal regression for [#2453](https://github.com/Jasmetk0/squash-tour-beta/pull/2453), captured on `buuk` at `c0adda32e6f395b9d2a374657316fba438ca16db` (#2421). Production defaults, formats and RNG implementations are unchanged.

## Run on a candidate

Bring the test, [child-process driver](../../tests/support/gen2_legacy_rng.py) and [both fixture pairs](../../tests/fixtures/gen2_legacy_rng/) into the candidate together. From its repository root with the backend dev dependencies installed, run before changing persistence and again after each serializer or RNG dispatch change.

```sh
python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_legacy_saved_rng.py --durations=4
```

All four smoke cases must pass. Keep the fixtures unchanged. On failure, record the candidate SHA, environment, case and first divergent field or rejected revision. Check the original engine with the same test and frozen files before attributing a difference to v3. A changed root with identical displayed sport still requires investigation. Never normalize the Run, sporting owner, NR tokens, technical metadata or provenance. The v3 unchanged-Fork rule must not replace the legacy trajectory.

## Fixed inputs and observed outcomes

Each gzip contains a closed, native L5 SQLite file through the W3 Draw, with a parentless opening and four subsequent Saved revisions. Both use a 24-player synthetic population from the built-in fictional World, generation seed 803 and a four-player ranked Native Cup. The W52 and W61 calendars both start at Year Week 1 in 2030. They are separate examples, not a paired experiment isolating calendar effects.

| Weekly path | W2 seed → Turn Pro | W4 seed → Turn Pro | Winner | Rallies per continuation |
| --- | --- | --- | --- | ---: |
| [checkpoint.v1](../../tests/fixtures/gen2_legacy_rng/checkpoint.v1.json), W52, weekly field absent | 814 → GER-0011 | 409 → GER-0005 | BOG-0002 | 190 |
| [logical-week.v2](../../tests/fixtures/gen2_legacy_rng/logical-week.v2.json), W61 | 599 → GER-0005 | 24594 → HUN-0003 | BOG-0003 | 286 |

IDs omit the common `P-2030-` prefix here. W4 preview seed 231 yields no Turn Pro in either example. Each JSON pins the uncompressed file SHA-256, owners, authenticated parent links, roots, checkpoint and Tour fingerprints, full positive decisions with self-perception and persistent NR tokens, player and lifecycle digests, attribute changes, edition including Entry and Draw, match scores, rally and full detail digests, and ranking order and points. Additional test digests use SHA-256 of compact key-sorted Python JSON with ASCII escaping. Native hashes are kept verbatim.

1. Open a disposable copy, run read-only Replay from creation (6 commands), check setup serialization and play the two slots, confirm results and publish W4 with explicit Saves.
2. Fork the published source. Reject Restore of the child's revision on the source. Restore the child to the shared Draw, reopen it in a fresh process, compare the Draw and repeat play. Command IDs and sporting owner are inherited where applicable. Saved IDs are supplied explicitly to L5 and differ between branches.
3. Reopen and audit both full lineages without anchors (10 and 14 commands). Check the source head is unchanged by child writes. The child manifest lists only its five additional revisions after comparison of the entire shared prefix. In v1, GER-0012 gains Boast on the source and GER-0008 gains Patience on the child. In v2 both branches gain the same Forehand and Power changes.
4. Independently change a reported final winner, corrupt the stored World seed and break the W2 root on isolated copies. Require a field-specific mismatch for the winner and integrity errors without writes for the database mutations.

## Reproduce the capture

In a detached checkout of the exact baseline above, copy only the two Python files from this change into their original test paths. The optional capture command requires that baseline HEAD, checks tracked engine/config inputs and writes to a new directory.

```sh
python -m tests.experiment_gen2.test_gen2_legacy_saved_rng ../legacy-reproduction
```

Capture used Windows x64, CPython 3.12.10, Pydantic 2.12.5, SQLite 3.49.1 and zlib 1.3.1. Compare decoded manifests and uncompressed bytes. New creation embeds runtime metadata, and SQLite layouts can vary. Candidate tests always consume the original files. Scope is direct L5/SQLite integration and integrity Replay through W4. HTTP, UI, automatic portfolio Entry, rollover, endurance, cross-platform parity and v3 activation remain separate checks.
