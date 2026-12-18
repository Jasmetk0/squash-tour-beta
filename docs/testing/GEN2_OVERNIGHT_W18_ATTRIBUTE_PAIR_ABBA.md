# Decode-local immutable attribute pair experiment

One ABBA series of exact native Admin startup and its first unmodified
full GET on the identical owned synthetic clean S2 W18 SQLite (235
revisions, SHA `59b25b9a1ad0c119b66e05d92e8624ec72363261afbe94f1de36f63618fe1c61`).
Baseline `c4739e41eea319faabe0f0052b3b93530f678a3e`, trial
`642d77488915e3945a7a6f9267ee67becad9cd6a`. Observer SHA
`02637fdb6f76ed16b7f862a2ff076b1aa828a0846efdce4ae99505d7c79d2776`.
Both had the earlier validated bounded hydration optimization. Only the
two candidate runtime sources differ. The candidate pools strictly validated
immutable attribute pairs (maximum 57 × 201) during one checkpoint decode
only. Whole record or event identities are never pooled; no validation
bypass, stored encoding rewrite or historical RNG change.

| Median | Control | Candidate |
|---|---:|---:|
| Startup time | 70.57 s | 84.34 s |
| Process RSS at ready | 2,802,366 KiB | 1,686,586 KiB |
| Process RSS after full GET released | 2,828,080 KiB | 1,737,820 KiB |
| Process peak RSS through GET | 2,947,360 KiB | 1,857,298 KiB |

About 1.04 GiB (38.6%) less post-GET RSS; startup 19.5% slower in these
profile-free in-process observations. The 21.4 MB complete GET body hash
was equal all four legs, and both cryptographic fingerprints, 126-event
decoded checkpoint/window/hash chain, exact arguments, original and each
disposable copy were unchanged. Four small controls cover canonical bytes,
strict malformed values, distinct model identities, and reset of the
decode scope. This is an isolated candidate with a real memory/time tradeoff,
not a default change or proof on a denser or licensed career.
The live guarded native continuation is separate; successful cold GET alone
does not prove a second completed season.

## Follow-up: indexed value table did not improve this workload

An isolated variant prebuilt a tuple-indexed canonical name/value table
instead of the per-decode pair dictionary. A is exact local pair source
`04c95b90e0fa468de29912624db482bae88f988f` (tree
`cb9409481ec4010f94153cd66ebafa59ab2f6cfa`), B is the experimental local
`574e5ea5f90b6b83340560ee9ca9a32d59ada1fa` (tree
`688eecd5958f8f7f63dc1045991a84294f353e57`). Only
`domain/players/sporting.py` differs in their runtime sources. All five
focused attribute tests passed on B; strict validation, immutable values
and bounded scope are unchanged.

Four fresh Linux processes used the same observer
and a disposable copy of the exact 235-revision S2 W18 synthetic state.
The first attempt to enter the fourth A arm was refused before opening a
copy due to the resource guard. That arm alone restarted after freeing
space by narrowing a disposable Git sparse checkout. The observer and
4,608 MiB RAM plus 512 MiB+copy disk admission requirements did not change.

| Median across two arms | A: pairs dictionary | B: indexed table |
| --- | ---: | ---: |
| Verified startup | 74.477 s | 78.015 s |
| Full GET and response attestation | 8.551 s | 9.218 s |
| Post-GET RSS | 1,756,568 KiB | 1,747,686 KiB |
| Process peak RSS | 1,857,432 KiB | 1,856,062 KiB |

Full GET hashes, signed Tour and checkpoint fingerprints, and the 126
event/126 chain counts matched on every read; original and copied SQLite
checksums remained unchanged. The tiny and variable RAM difference here
does not justify adopting the table. Startup and the GET were slower in
this matched set; no broad performance claim, code adoption or default
switch follows. Per-arm totals and exact verified payload digest are in
[the comparison JSON](GEN2_OVERNIGHT_W18_INDEXED_PAIR_REJECTED_ABBA.json).
