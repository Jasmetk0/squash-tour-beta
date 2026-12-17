# Where the measured W24 SQLite growth resides

Read-only diagnostic on both exact retained [synthetic 128-player density
proofs](https://github.com/Jasmetk0/squash-tour-beta/commit/0f8adf0da39751ad5181542627cbfa9241e1e7cf).
The inspector validates the known physical input and signed terminal
header/closed sequence manifests before summing distinct stored compressed
bodies, then checks the input again. It does not open a writer, repack
anything, compare sporting outcomes across different calendars, or measure
physical disk I/O. No inspected database or decompressed data was published.

| Physical or stored byte measure | 8 Editions | 16 Editions | Increase |
| --- | ---: | ---: | ---: |
| Main SQLite file | 13,692,928 | 21,762,048 | 8,069,120 |
| Compressed bodies, entire L5 store | 12,657,206 | 20,251,775 | 7,594,569 |
| Terminal closed checkpoint event objects | 9,796,398 | 15,621,398 | 5,825,000 |
| Terminal closed command receipt objects | 1,623,149 | 2,963,300 | 1,340,151 |
| Terminal closed ranking objects | 52,190 | 70,634 | 18,444 |
| Compressed unique terminal closed objects (all tracked sequences) | 11,832,310 | 19,036,367 | 7,204,057 |
| Other compressed bodies | 824,896 | 1,215,408 | 390,512 |

These terminal closed groups are disjoint on the matched inputs (the sum
equals their deduplicated union). The event and receipt groups accounted for
about 94.3% of the added compressed blob bytes. Other bodies include
objects retained from earlier roots, active objects and directories.
Page/SQLite overhead remains outside the compressed categories. This
identifies where **bytes**, not necessarily time, accumulated. Next useful
proof is a targeted measured codec or structural improvement on event and
receipt data, not another small ranking compression change.

Reproduction: execute
`python -m tools.gen2_controlled_bench.terminal_storage_attribution`
on each owned checkpoint with its exact `--synthetic`, `--sha256`,
`--run-id`, `--branch-id`, `--saved-head` and `--saved-root` as recorded
in the linked witness. No runtime, codec, or storage default changes.
