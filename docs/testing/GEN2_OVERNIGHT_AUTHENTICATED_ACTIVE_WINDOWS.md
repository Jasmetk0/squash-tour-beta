# Explaining unusually different cold times within the same 1,000-player run

Read-only exact metadata census using the already anchor-free-replayed S3
standalone file (SHA
`3966ce333580215ddf09e9ed4bfa59d8129adf3b5e1869ef1ddfe6cab0b16ede`).
For each actual measured cold head, matched its exact declared root to the
terminal Saved ancestry, decoded the authenticated checkpoint manifest
and counted active distinct event IDs. Queried SQL length of their on-disk
blob bodies without re-inflating them. These lengths are **compressed
logical SQLite blob bytes**, not actual I/O, memory or parse CPU.

| Exact Saved position | Whole SQLite file | Active / closed checkpoint events | Compressed active bytes | Observed ready |
|---|---:|---:|---:|---:|
| S2 W24 | 176,529,408 B | 140 / 7 | 110,728,256 B | 81.077 s |
| S2 W35 | 203,612,160 B | 159 / 7 | 127,029,091 B | 106.282 s |
| S2 W52 arrival (before its matches) | 249,556,992 B | 1 / 190 | 1,158,833 B | 9.189 s |
| S3 W1 | 254,578,688 B | 1 / 199 | 1,159,318 B | 8.447 s |

This runs counter to "bigger SQLite = slower open". In the exact W35
signed Tour window the first authorities were future unconfirmed W41
and W52; earlier confirmed S1 W9 authorities were later in that same
sequence. At W52 arrival only the two unconfirmed W52 authorities remained.
`L5Runtime._close_history` closes a contiguous confirmed prefix only on
real ordinal change. `_close_events` derives the retained checkpoint
horizon from the remaining authorities and a real sporting-week marker.
The exact active workload collapse is consistent with those source rules;
these are four different Saved heads, **not** a before/after optimization
benchmark or permission to reorder signed Tour events. K-27's independent
Health/lifecycle closing requirement is not this event-window switch.
Extra Saves alone do not move an ordinal. Next work should preserve signed
ordering and cold validation, not tune a default to mask this observation.
