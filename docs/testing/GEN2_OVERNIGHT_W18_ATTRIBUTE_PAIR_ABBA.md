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
