# Paired engine benchmark: comparable

72 players, 16 signed births, season 0 weeks 3–5, order ABBA.

Common work per leg: 3 weeks, 6 matches, 277 rallies, 18 commands, 14 Saves.

Host: Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 logical CPUs, 16227 MiB RAM, Windows-10-10.0.19045-SP0, Python 3.12.10, SQLite 3.49.1.

**Warnings:**

- CPU probes drifted by 10%

| Version | Engine | Transport | Commit | Settings |
| --- | ---: | ---: | ---: | ---: |
| A | gen1 | direct | `c1d3b8964c51` | defaults |
| B | gen2 | direct | `fa4cd02dc522` | defaults |

Median of the legs, with their range in brackets.

| Metric | A | B |
| --- | ---: | ---: |
| Preview + Execute + Save (s) | 76.20 (76.02–76.37) | 1.97 (1.97–1.97) |
| Inspect (s) | 28.66 (28.62–28.71) | 0.86 (0.85–0.87) |
| All operations (s) | 104.86 (104.64–105.07) | 2.83 (2.82–2.84) |
| Engine CPU (s) | 76.05 (75.84–76.27) | 1.91 (1.89–1.94) |
| Matches per minute | 3.4 (3.4–3.4) | 127.1 (126.6–127.6) |
| Weeks per minute | 1.72 (1.71–1.72) | 63.54 (63.31–63.78) |
| Saves per minute | 8.0 (8.0–8.0) | 296.5 (295.4–297.6) |
| Peak RSS (MiB) | 640 (639–640) | 229 (228–229) |
| Database growth (MiB) | 18.5 | 1.0 |
| Bytes written (MiB) | 83 | 2 (2–2) |
| First open + Inspect, not counted (s) | 9.03 (8.98–9.08) | 4.34 (4.33–4.36) |
| Cold reopen + Inspect, not counted (s) | 13.69 (13.60–13.78) | 4.86 (4.80–4.91) |

| Operation total (s) | Count | A | B |
| --- | ---: | ---: | ---: |
| Preview | 18 | 13.23 (13.08–13.38) | 0.25 (0.25–0.25) |
| Execute | 18 | 34.33 (34.18–34.49) | 1.50 (1.50–1.51) |
| Save | 14 | 28.63 (28.51–28.76) | 0.22 (0.22–0.22) |
| Inspect | 32 | 28.66 (28.62–28.71) | 0.86 (0.85–0.87) |

| Engine time by command (s) | A | B |
| --- | ---: | ---: |
| create-edition | 10.02 (9.97–10.06) | 0.06 (0.06–0.06) |
| transition | 16.28 (16.16–16.40) | 0.48 (0.48–0.48) |
| submit | 3.62 (3.60–3.63) | 0.04 (0.04–0.04) |
| approve | 4.29 (4.21–4.37) | 0.01 |
| draw | 8.18 (8.18–8.18) | 0.03 (0.03–0.03) |
| next-slot | 23.77 (23.76–23.77) | 1.31 (1.31–1.32) |
| confirm-result | 10.05 (9.90–10.19) | 0.03 (0.03–0.03) |

| Engine time by week (s) | A | B |
| --- | ---: | ---: |
| W3 | 5.87 (5.86–5.88) | 0.20 (0.20–0.20) |
| W4 | 28.73 (28.51–28.95) | 0.96 (0.95–0.96) |
| W5 | 41.60 (41.54–41.65) | 0.81 (0.81–0.81) |

How many times lower the cost is than in the first version. The range pairs the least
and the most favourable legs. *Proven* needs repeated, non-overlapping legs and, for times,
an effect beyond host drift.

| Cost | A / B |
| --- | ---: |
| Preview + Execute + Save | 38.64× (38.50–38.79), proven |
| Preview | 53.39× (52.77–54.02), proven |
| Execute | 22.81× (22.67–22.96), proven |
| Save | 130.79× (130.00–131.58), proven |
| Inspect | 33.29× (32.95–33.63), proven |
| All operations | 37.02× (36.80–37.23), proven |
| Engine CPU | 39.73× (39.15–40.34), proven |
| Peak RSS | 2.80× (2.79–2.80), proven |
| Database growth | 17.81× (17.81–17.81), proven |
| Bytes written | 45.89× (45.89–45.89), proven |
| Cold reopen | 2.82× (2.77–2.87), proven |

| Leg | Status | Engine (s) | Peak RSS (MiB) | CPU probe before / after (ms) | Other programs (cores) | Cold reopen | History check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 A | complete | 76.02 | 639 | 141 / 149 | 0.3 | exact | authenticated Saved lineage read |
| 2 B | complete | 1.97 | 229 | 138 / 135 | 0.3 | exact | full command replay from the migration root |
| 3 B | complete | 1.97 | 228 | 140 / 141 | 0.2 | exact | – |
| 4 A | complete | 76.37 | 640 | 138 / 138 | 0.3 | exact | – |
