# Phase 10G: two actually played W52 seasons, generated

Exact template candidate `20d8c94b8f3a200251e7e7259a94312529d784a8`.
The workload creates 64 synthetic players, schedules four different
reviewed template windows per season, and freezes a three-season Run
calendar solely to observe both explicit season closures. In each of two
played seasons it drives all 52 weeks, reviewed entrants, actual Q/Main,
Save, and ranking publication. It deliberately re-enters still eligible
players in later windows, keeps shared-slot fields disjoint, and admits
no tournament crossing a Run Season boundary.

| Exact separately reopened state | Actual cumulative matches | Signed revisions | SQLite bytes |
|---|---:|---:|---:|
| S2 W1 | 79 | 75 | 14,266,368 |
| S3 W1 | 158 | 149 | 28,868,608 |

There were **16 actual editions and 158 unique matches**, all with real
rallies. The W52 terminal fields in both seasons first published points at
W1 of the following season. At S3 W1 none of the first-season awards
remained counted, and 87 official ranking contribution rows remained from
the active second-season windows. Exact full read-side sporting state
(ranking, histories, players, editions, contributions) matched in a new
server process after each closure. The independent audit at S3 W1 matched
all 180 authenticated commands and 148 successor revisions from the
original parentless root without an anchor. The SQLite file SHA was
unchanged by audit and both structural checks succeeded.

S3 W1 and cold reopen completed at 457.028 s; the audit added 86.902 s,
for **543.930 s** elapsed total and 523.500 summed reaped child CPU
seconds. Largest individual reaped child's RSS was 640,824 KiB, not the
sum of all process peaks. No deployed defaults changed and no hosted
workflow, external Package, private Run, Windows or FAX/ATP evidence is
claimed. The 1,000-player result is a separate one-season workload.

[Structured results](evidence/gen2-reviewed-two-season-w52-64-20261217.json)
do not include any SQLite copies, workspace paths or local ports.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.reviewed_two_seasons \
  --players 64 --progress fresh-two-season-progress.jsonl
```

The runner creates a new generated temporary workspace and never receives
an existing user career path. Each real HTTP call keeps the existing
request deadline. The independent benchmark audit uses the W52 harness
audit budget; it is not an increase to a production request deadline.
