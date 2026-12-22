# Paired engine benchmark: comparable_prefix

72 players, 16 signed births, season 0 weeks 3–4, order ABCCBA.

Common work per leg: 2 weeks, 3 matches, 157 rallies, 10 commands, 8 Saves.

Host: Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 logical CPUs, 16227 MiB RAM, Windows-10-10.0.19045-SP0, Python 3.12.10, SQLite 3.49.1.

**Warnings:**

- incomplete legs, compared only up to the last common week: leg 6 (A): host_memory_reserve
- CPU probes drifted by 138%

| Version | Engine | Transport | Commit | Settings |
| --- | ---: | ---: | ---: | ---: |
| A | gen1 | direct | `c1d3b8964c51` | defaults |
| B | gen1 | direct | `fa4cd02dc522` | defaults |
| C | gen2 | direct | `fa4cd02dc522` | defaults |

Median of the legs, with their range in brackets.

| Metric | A | B | C |
| --- | ---: | ---: | ---: |
| Preview + Execute + Save (s) | 37.53 (34.91–40.15) | 34.98 (33.62–36.34) | 1.32 (1.24–1.41) |
| Inspect (s) | 13.64 (12.61–14.67) | 13.24 (12.56–13.93) | 0.56 (0.54–0.58) |
| All operations (s) | 51.17 (47.52–54.82) | 48.22 (46.18–50.26) | 1.88 (1.77–1.99) |
| Engine CPU (s) | 37.23 (34.70–39.75) | 34.95 (33.61–36.28) | 1.29 (1.19–1.39) |
| Matches per minute | 3.5 (3.3–3.8) | 3.7 (3.6–3.9) | 95.9 (90.3–101.5) |
| Weeks per minute | 2.36 (2.19–2.53) | 2.49 (2.39–2.60) | 63.93 (60.19–67.67) |
| Saves per minute | 9.4 (8.8–10.1) | 10.0 (9.5–10.4) | 255.7 (240.8–270.7) |
| Peak RSS (MiB) | 497 | 472 (472–472) | 228 (228–229) |
| Database growth (MiB) | – | – | – |
| Bytes written (MiB) | 35 | 35 | 1 |
| First open + Inspect, not counted (s) | 10.05 (8.78–11.31) | 9.13 (8.64–9.63) | 4.90 (4.77–5.03) |
| Cold reopen + Inspect, not counted (s) | – | – | – |

| Operation total (s) | Count | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Preview | 10 | 6.43 (5.86–6.99) | 6.31 (6.00–6.63) | 0.19 (0.17–0.21) |
| Execute | 10 | 16.85 (15.69–18.01) | 15.59 (15.02–16.15) | 1.00 (0.93–1.07) |
| Save | 8 | 14.25 (13.36–15.15) | 13.08 (12.60–13.56) | 0.13 (0.13–0.13) |
| Inspect | 18 | 13.64 (12.61–14.67) | 13.24 (12.56–13.93) | 0.56 (0.54–0.58) |

| Engine time by command (s) | A | B | C |
| --- | ---: | ---: | ---: |
| create-edition | 6.23 (5.44–7.02) | 5.81 (5.50–6.12) | 0.06 (0.05–0.06) |
| transition | 9.36 (8.67–10.04) | 8.19 (7.83–8.54) | 0.37 (0.35–0.39) |
| submit | 1.51 (1.43–1.60) | 1.46 (1.44–1.48) | 0.02 (0.02–0.02) |
| approve | 1.87 (1.62–2.12) | 1.69 (1.66–1.73) | 0.01 (0.01–0.01) |
| draw | 3.22 (3.13–3.32) | 3.26 (2.99–3.52) | 0.02 (0.02–0.02) |
| next-slot | 10.71 (10.38–11.04) | 10.20 (9.97–10.42) | 0.83 (0.77–0.89) |
| confirm-result | 4.62 (4.23–5.01) | 4.38 (4.19–4.57) | 0.02 (0.02–0.02) |

| Engine time by week (s) | A | B | C |
| --- | ---: | ---: | ---: |
| W3 | 6.80 (5.89–7.70) | 5.99 (5.77–6.21) | 0.23 (0.22–0.25) |
| W4 | 30.73 (29.02–32.44) | 28.99 (27.85–30.13) | 1.09 (1.02–1.16) |

How many times lower the cost is than in the first version. The range pairs the least
and the most favourable legs. *Proven* needs repeated, non-overlapping legs and, for times,
an effect beyond host drift.

| Cost | A / B | A / C |
| --- | ---: | ---: |
| Preview + Execute + Save | 1.07× (0.96–1.19), indicative | 28.35× (24.76–32.44), proven |
| Preview | 1.02× (0.88–1.17), indicative | 33.84× (28.27–40.54), proven |
| Execute | 1.08× (0.97–1.20), indicative | 16.85× (14.69–19.33), proven |
| Save | 1.09× (0.99–1.20), indicative | 106.46× (99.55–113.39), proven |
| Inspect | 1.03× (0.91–1.17), indicative | 24.37× (21.61–27.38), proven |
| All operations | 1.06× (0.95–1.19), indicative | 27.17× (23.84–30.91), proven |
| Engine CPU | 1.07× (0.96–1.18), indicative | 28.88× (24.96–33.47), proven |
| Peak RSS | 1.05× (1.05–1.05), proven | 2.18× (2.17–2.18), proven |
| Database growth | – | – |
| Bytes written | 1.00× (1.00–1.00), indicative | 34.27× (34.27–34.27), proven |
| Cold reopen | – | – |

| Leg | Status | Engine (s) | Peak RSS (MiB) | CPU probe before / after (ms) | Other programs (cores) | Cold reopen | History check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 A | complete | 34.91 | 497 | 169 / 176 | – | exact | authenticated Saved lineage read |
| 2 B | complete | 33.62 | 472 | 141 / 168 | – | exact | authenticated Saved lineage read |
| 3 C | complete | 1.41 | 228 | 140 / 150 | – | exact | full command replay from the migration root |
| 4 C | complete | 1.24 | 229 | 142 / 151 | – | exact | – |
| 5 B | complete | 36.34 | 472 | 156 / 333 | – | exact | – |
| 6 A | host_memory_reserve | 40.15 | 497 | 146 / 190 | – | exact | – |
