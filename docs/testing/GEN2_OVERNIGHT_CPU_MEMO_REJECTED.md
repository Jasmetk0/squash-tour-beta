# A cold canonical-value memo was not adopted

On the exact generated 1,000-player W52 source used in the separate bounded
hydration study, one local profiled ABBA compared already-streaming event
hydration with the optional current-value canonical record memo. It was
limited to post-validation fingerprinting; no raw-value or identity shortcut
for validation. Four small byte-parity checks passed, including negative zero
and nested mutation. Baseline `e1d24fb4b6a8bcacd4f2b4d9b309dbd09074b2b2`;
trial `59dbd03db829406ff769dd7711f28a5665f94179`; semantic validation counts
and ledger bytes match, exact head/Tour/checkpoint fingerprints and untouched
source match, and the same observer ran each arm.

Median process CPU was **48.786 → 49.026 s**, elapsed **49.008 → 49.210 s**,
peak process RSS **1,948,850 → 1,946,730 KiB**. No material improvement.
The underlying accepted experiment's confirmed W52 reduction in raw blob
lifetime remains separate. No memo runtime code is included here.
