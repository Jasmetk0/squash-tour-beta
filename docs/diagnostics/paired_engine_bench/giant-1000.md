# Paired engine benchmark: comparable

1000 players, 80 signed births, season 0 weeks 3–5, order ABBA.

Common work per leg: 3 weeks, 6 matches, 358 rallies, 18 commands, 14 Saves.

Host: Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 logical CPUs, 16227 MiB RAM, Windows-10-10.0.19045-SP0, Python 3.12.10, SQLite 3.49.1.

**Warnings:**

- CPU probes drifted by 41%
- other programs kept CPU cores busy during leg 1: 0.5

| Version | Engine | Transport | Commit | Settings |
| --- | ---: | ---: | ---: | ---: |
| A | gen1 | direct | `c1d3b8964c51` | defaults |
| B | gen2 | direct | `fa4cd02dc522` | defaults |

Median of the legs, with their range in brackets.

| Metric | A | B |
| --- | ---: | ---: |
| Preview + Execute + Save (s) | 311.30 (307.03–315.57) | 8.90 (8.87–8.94) |
| Inspect (s) | 97.96 (96.75–99.16) | 2.75 (2.72–2.77) |
| All operations (s) | 409.26 (403.78–414.73) | 11.65 (11.59–11.71) |
| Engine CPU (s) | 310.86 (306.70–315.02) | 8.91 (8.86–8.97) |
| Matches per minute | 0.9 (0.9–0.9) | 30.9 (30.8–31.1) |
| Weeks per minute | 0.44 (0.43–0.45) | 15.45 (15.38–15.53) |
| Saves per minute | 2.1 (2.0–2.1) | 72.1 (71.8–72.5) |
| Peak RSS (MiB) | 1 987 (1 986–1 988) | 350 (350–350) |
| Database growth (MiB) | 84.6 | 5.6 |
| Bytes written (MiB) | 520 | 10 |
| First open + Inspect, not counted (s) | 19.70 (18.49–20.91) | 5.24 (5.24–5.25) |
| Cold reopen + Inspect, not counted (s) | 39.43 (39.33–39.52) | 6.52 (6.51–6.54) |

| Operation total (s) | Count | A | B |
| --- | ---: | ---: | ---: |
| Preview | 18 | 46.41 (45.77–47.05) | 2.43 (2.42–2.44) |
| Execute | 18 | 153.79 (151.11–156.48) | 5.50 (5.48–5.53) |
| Save | 14 | 111.09 (110.15–112.04) | 0.97 (0.97–0.97) |
| Inspect | 32 | 97.96 (96.75–99.16) | 2.75 (2.72–2.77) |

| Engine time by command (s) | A | B |
| --- | ---: | ---: |
| create-edition | 38.46 (38.27–38.65) | 0.07 (0.07–0.07) |
| transition | 78.65 (77.25–80.05) | 5.58 (5.54–5.61) |
| submit | 15.68 (15.42–15.93) | 0.04 (0.04–0.04) |
| approve | 19.28 (18.89–19.66) | 0.01 (0.01–0.02) |
| draw | 36.54 (36.12–36.97) | 0.04 (0.04–0.04) |
| next-slot | 88.20 (86.92–89.48) | 3.12 (3.11–3.12) |
| confirm-result | 34.50 (34.16–34.84) | 0.04 (0.04–0.04) |

| Engine time by week (s) | A | B |
| --- | ---: | ---: |
| W3 | 27.10 (26.50–27.70) | 1.99 (1.95–2.04) |
| W4 | 118.23 (114.88–121.57) | 3.67 (3.67–3.67) |
| W5 | 165.97 (165.64–166.31) | 3.24 (3.23–3.25) |

How many times lower the cost is than in the first version. The range pairs the least
and the most favourable legs. *Proven* needs repeated, non-overlapping legs and, for times,
an effect beyond host drift.

| Cost | A / B |
| --- | ---: |
| Preview + Execute + Save | 34.96× (34.35–35.58), proven |
| Preview | 19.09× (18.74–19.44), proven |
| Execute | 27.95× (27.34–28.57), proven |
| Save | 114.38× (113.22–115.55), proven |
| Inspect | 35.67× (34.95–36.41), proven |
| All operations | 35.13× (34.49–35.77), proven |
| Engine CPU | 34.87× (34.20–35.56), proven |
| Peak RSS | 5.67× (5.67–5.68), proven |
| Database growth | 15.08× (15.08–15.08), proven |
| Bytes written | 52.18× (52.18–52.18), proven |
| Cold reopen | 6.04× (6.02–6.07), proven |

| Leg | Status | Engine (s) | Peak RSS (MiB) | CPU probe before / after (ms) | Other programs (cores) | Cold reopen | History check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 A | complete | 315.57 | 1 986 | 151 / 153 | 0.5 | exact | authenticated Saved lineage read |
| 2 B | complete | 8.87 | 350 | 153 / 137 | 0.2 | exact | full command replay from the migration root |
| 3 B | complete | 8.94 | 350 | 139 / 138 | 0.3 | exact | – |
| 4 A | complete | 307.03 | 1 988 | 148 / 194 | 0.3 | exact | – |
