# Paired engine benchmark: comparable

32 players, 16 signed births, season 0 weeks 3–4, order ABCCBA.

Common work per leg: 2 weeks, 3 matches, 130 rallies, 10 commands, 8 Saves.

Host: Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 logical CPUs, 16227 MiB RAM, Windows-10-10.0.19045-SP0, Python 3.12.10, SQLite 3.49.1.

**Warnings:**

- CPU probes drifted by 20%

| Version | Engine | Transport | Commit | Settings |
| --- | ---: | ---: | ---: | ---: |
| A | gen1 | direct | `a318992edb90` | defaults |
| B | gen1 | direct | `c1d3b8964c51` | defaults |
| C | gen1 | direct | `fa4cd02dc522` | defaults |

Median of the legs, with their range in brackets.

| Metric | A | B | C |
| --- | ---: | ---: | ---: |
| Preview + Execute + Save (s) | 42.78 (42.63–42.93) | 28.98 (28.80–29.15) | 28.43 (28.04–28.81) |
| Inspect (s) | 13.37 (13.29–13.44) | 10.83 (10.82–10.85) | 10.85 (10.69–11.00) |
| All operations (s) | 56.15 (55.93–56.36) | 39.81 (39.62–40.00) | 39.27 (38.73–39.81) |
| Engine CPU (s) | 42.77 (42.61–42.94) | 28.91 (28.70–29.11) | 28.38 (28.02–28.75) |
| Matches per minute | 3.2 (3.2–3.2) | 4.5 (4.5–4.5) | 4.6 (4.5–4.6) |
| Weeks per minute | 2.14 (2.13–2.15) | 3.01 (3.00–3.03) | 3.06 (3.01–3.10) |
| Saves per minute | 8.5 (8.5–8.6) | 12.1 (12.0–12.1) | 12.2 (12.1–12.4) |
| Peak RSS (MiB) | 517 (516–517) | 432 (431–432) | 411 (410–412) |
| Database growth (MiB) | 7.5 | 7.5 | 7.5 |
| Bytes written (MiB) | 23 | 23 (23–23) | 23 |
| First open + Inspect, not counted (s) | 7.26 (7.12–7.41) | 8.43 (8.43–8.43) | 8.34 (8.23–8.45) |
| Cold reopen + Inspect, not counted (s) | 9.33 (9.29–9.36) | 10.35 (10.30–10.39) | 9.88 (9.86–9.90) |

| Operation total (s) | Count | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Preview | 10 | 6.46 (6.38–6.54) | 5.16 (5.10–5.21) | 5.19 (5.18–5.20) |
| Execute | 10 | 17.98 (17.97–17.99) | 12.55 (12.42–12.67) | 12.54 (12.25–12.83) |
| Save | 8 | 18.34 (18.26–18.41) | 11.27 (11.27–11.28) | 10.70 (10.59–10.81) |
| Inspect | 18 | 13.37 (13.29–13.44) | 10.83 (10.82–10.85) | 10.85 (10.69–11.00) |

| Engine time by command (s) | A | B | C |
| --- | ---: | ---: | ---: |
| create-edition | 7.08 (7.07–7.09) | 4.95 (4.94–4.96) | 4.93 (4.92–4.94) |
| transition | 10.42 (10.42–10.42) | 6.99 (6.93–7.06) | 6.60 (6.54–6.66) |
| submit | 1.65 (1.63–1.66) | 1.23 (1.23–1.23) | 1.24 (1.24–1.24) |
| approve | 1.78 (1.76–1.80) | 1.39 (1.39–1.40) | 1.44 (1.40–1.48) |
| draw | 4.44 (4.42–4.46) | 2.64 (2.60–2.67) | 2.65 (2.56–2.74) |
| next-slot | 11.80 (11.76–11.84) | 8.25 (8.22–8.29) | 8.18 (7.90–8.47) |
| confirm-result | 5.61 (5.55–5.68) | 3.52 (3.49–3.55) | 3.38 (3.37–3.40) |

| Engine time by week (s) | A | B | C |
| --- | ---: | ---: | ---: |
| W3 | 7.25 (7.22–7.27) | 5.19 (5.13–5.25) | 5.10 (5.08–5.11) |
| W4 | 35.53 (35.36–35.70) | 23.79 (23.67–23.90) | 23.33 (22.93–23.73) |

How many times lower the cost is than in the first version. The range pairs the least
and the most favourable legs. *Proven* needs repeated, non-overlapping legs and, for times,
an effect beyond host drift.

| Cost | A / B | A / C |
| --- | ---: | ---: |
| Preview + Execute + Save | 1.48× (1.46–1.49), proven | 1.50× (1.48–1.53), proven |
| Preview | 1.25× (1.22–1.28), indicative | 1.25× (1.23–1.26), indicative |
| Execute | 1.43× (1.42–1.45), proven | 1.43× (1.40–1.47), proven |
| Save | 1.63× (1.62–1.63), proven | 1.71× (1.69–1.74), proven |
| Inspect | 1.23× (1.23–1.24), indicative | 1.23× (1.21–1.26), indicative |
| All operations | 1.41× (1.40–1.42), proven | 1.43× (1.40–1.46), proven |
| Engine CPU | 1.48× (1.46–1.50), proven | 1.51× (1.48–1.53), proven |
| Peak RSS | 1.20× (1.19–1.20), proven | 1.26× (1.25–1.26), proven |
| Database growth | 1.00× (1.00–1.00), indicative | 1.00× (1.00–1.00), indicative |
| Bytes written | 1.00× (1.00–1.00), indicative | 1.00× (1.00–1.00), indicative |
| Cold reopen | 0.90× (0.89–0.91), indicative | 0.94× (0.94–0.95), indicative |

| Leg | Status | Engine (s) | Peak RSS (MiB) | CPU probe before / after (ms) | Other programs (cores) | Cold reopen | History check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 A | complete | 42.93 | 516 | 151 / 149 | – | exact | authenticated Saved lineage read |
| 2 B | complete | 28.80 | 432 | 151 / 142 | – | exact | authenticated Saved lineage read |
| 3 C | complete | 28.81 | 412 | 166 / 157 | – | exact | authenticated Saved lineage read |
| 4 C | complete | 28.04 | 410 | 146 / 139 | – | exact | – |
| 5 B | complete | 29.15 | 431 | 154 / 143 | – | exact | – |
| 6 A | complete | 42.63 | 517 | 143 / 140 | – | exact | – |
