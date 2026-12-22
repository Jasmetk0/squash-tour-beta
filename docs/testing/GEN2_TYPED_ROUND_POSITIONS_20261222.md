# Gen II — cross-week round position decoding (experiment, 22 December 2026)

HOLD. Internal runtime positions were routed through a complete public schedule
projection, calculating a public schedule digest even though only its position
map was consumed. Each executable match then parsed the same round JSON in
isolation. Share the verified canonical nodes and keep public schedule bytes
unchanged. Internal consumers strictly decode each distinct used round once.
The new detached values are frozen (round, week and calendar). No new cache,
no changed validation of topology, capacity, BYE, slot ledger, actual match
identity or Saved state. The existing private replay scope is unchanged.

Test: public-vs-runtime exact ordered map over W52/W61/W80, detached round
values, wrong capacity, corrupt Draw nodes, invalid round, actual W61
four-week and cross-week API flows. Same-runner ABBA from freshly generated
careers: exact SHA, 1040 players, seed 2030001, target ordinal 66, 458 matches,
115 Saved commands, strict every receipt/root/final/recovery identity.
Record round decoding count and inclusive call timing (not a
percentage of all engine time), phase wall, CPU, RSS, DB/WAL and runner
calibration. A/A pilot #2363 observed 27.31% total wall spread on identical
code/workload between two separate runner allocations; do not compare absolute
times across jobs. Pilot only; no universal correction or variance estimate.

No production data, new sporting logic, merge or release authorization.
