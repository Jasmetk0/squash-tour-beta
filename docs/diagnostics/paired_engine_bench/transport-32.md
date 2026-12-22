# Paired engine benchmark: comparable

32 players, 16 signed births, season 0 weeks 3–4, order ABCDDCBA.

Common work per leg: 2 weeks, 3 matches, 130 rallies, 10 commands, 8 Saves.

Host: Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 logical CPUs, 16227 MiB RAM, Windows-10-10.0.19045-SP0, Python 3.12.10, SQLite 3.49.1.

**Warnings:**

- CPU probes drifted by 105%
- SQLite probe drifted by 86%; disk timings are noisy

| Version | Engine | Transport | Commit | Settings |
| --- | ---: | ---: | ---: | ---: |
| A | gen1 | direct | `c1d3b8964c51` | defaults |
| B | gen1 | http | `c1d3b8964c51` | defaults |
| C | gen2 | direct | `fa4cd02dc522` | defaults |
| D | gen2 | http | `fa4cd02dc522` | defaults |

Median of the legs, with their range in brackets.

| Metric | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| Preview + Execute + Save (s) | 30.65 (29.02–32.27) | 32.05 (29.82–34.29) | 0.89 (0.88–0.90) | 1.38 (1.35–1.41) |
| Inspect (s) | 11.38 (10.79–11.96) | 12.35 (11.51–13.19) | 0.50 (0.43–0.56) | 0.87 (0.87–0.87) |
| All operations (s) | 42.02 (39.80–44.24) | 44.40 (41.33–47.47) | 1.39 (1.31–1.46) | 2.25 (2.22–2.28) |
| Engine CPU (s) | 30.52 (28.97–32.08) | 31.48 (29.31–33.66) | 0.90 (0.84–0.95) | 0.90 (0.84–0.95) |
| Matches per minute | 4.3 (4.1–4.5) | 4.1 (3.8–4.4) | 130.3 (122.9–137.6) | 80.0 (78.9–81.2) |
| Weeks per minute | 2.86 (2.71–3.01) | 2.72 (2.53–2.90) | 86.84 (81.95–91.73) | 53.36 (52.62–54.11) |
| Saves per minute | 11.5 (10.9–12.1) | 10.9 (10.1–11.6) | 347.4 (327.8–366.9) | 213.5 (210.5–216.5) |
| Peak RSS (MiB) | 432 (430–433) | 439 (439–440) | 216 (216–216) | 226 (226–226) |
| Database growth (MiB) | 7.5 | 7.5 | 0.4 | 0.4 |
| Bytes written (MiB) | 23 | 23 | 1 | 1 |
| First open + Inspect, not counted (s) | 9.19 (8.56–9.83) | 9.28 (8.65–9.91) | 4.16 (4.16–4.16) | 4.41 (4.38–4.44) |
| Cold reopen + Inspect, not counted (s) | 10.72 (10.29–11.15) | 10.90 (10.25–11.55) | 5.03 (4.38–5.68) | 4.41 (4.40–4.42) |

| Operation total (s) | Count | A | B | C | D |
| --- | ---: | ---: | ---: | ---: | ---: |
| Preview | 10 | 5.55 (5.19–5.91) | 5.72 (5.36–6.08) | 0.12 (0.11–0.12) | 0.29 (0.29–0.29) |
| Execute | 10 | 13.18 (12.47–13.89) | 13.93 (12.88–14.99) | 0.67 (0.66–0.67) | 0.84 (0.82–0.86) |
| Save | 8 | 11.92 (11.36–12.48) | 12.40 (11.58–13.22) | 0.11 (0.10–0.11) | 0.25 (0.24–0.26) |
| Inspect | 18 | 11.38 (10.79–11.96) | 12.35 (11.51–13.19) | 0.50 (0.43–0.56) | 0.87 (0.87–0.87) |

| Engine time by command (s) | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| create-edition | 5.21 (4.99–5.43) | 5.53 (5.16–5.89) | 0.05 (0.05–0.05) | 0.16 (0.16–0.16) |
| transition | 7.25 (6.99–7.51) | 7.63 (7.14–8.12) | 0.21 (0.19–0.22) | 0.30 (0.29–0.30) |
| submit | 1.42 (1.24–1.59) | 1.40 (1.31–1.48) | 0.02 (0.02–0.02) | 0.05 (0.05–0.06) |
| approve | 1.49 (1.40–1.58) | 1.82 (1.47–2.18) | 0.01 (0.01–0.01) | 0.04 (0.04–0.04) |
| draw | 2.95 (2.69–3.21) | 3.03 (2.70–3.37) | 0.02 (0.02–0.02) | 0.06 (0.06–0.07) |
| next-slot | 8.58 (8.18–8.99) | 8.97 (8.44–9.49) | 0.57 (0.57–0.58) | 0.70 (0.67–0.72) |
| confirm-result | 3.75 (3.53–3.97) | 3.68 (3.60–3.75) | 0.02 (0.02–0.02) | 0.07 (0.06–0.07) |

| Engine time by week (s) | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| W3 | 5.49 (5.20–5.78) | 5.65 (5.40–5.91) | 0.14 (0.14–0.14) | 0.25 (0.25–0.25) |
| W4 | 25.16 (23.82–26.50) | 26.40 (24.42–28.38) | 0.75 (0.74–0.76) | 1.13 (1.10–1.16) |

How many times lower the cost is than in the first version. The range pairs the least
and the most favourable legs. *Proven* needs repeated, non-overlapping legs and, for times,
an effect beyond host drift.

| Cost | A / B | A / C | A / D |
| --- | ---: | ---: | ---: |
| Preview + Execute + Save | 0.96× (0.85–1.08), indicative | 34.49× (32.25–36.78), proven | 22.23× (20.59–23.95), proven |
| Preview | 0.97× (0.85–1.10), indicative | 48.23× (43.50–53.32), proven | 19.00× (17.61–20.42), proven |
| Execute | 0.95× (0.83–1.08), indicative | 19.81× (18.66–20.96), proven | 15.70× (14.55–16.89), proven |
| Save | 0.96× (0.86–1.08), indicative | 110.40× (101.47–120.02), proven | 48.31× (44.10–52.91), proven |
| Inspect | 0.92× (0.82–1.04), indicative | 22.86× (19.10–27.78), proven | 13.06× (12.38–13.75), proven |
| All operations | 0.95× (0.84–1.07), indicative | 30.31× (27.18–33.82), proven | 18.68× (17.45–19.95), proven |
| Engine CPU | 0.97× (0.86–1.09), indicative | 33.97× (30.39–38.02), proven | 33.97× (30.39–38.02), proven |
| Peak RSS | 0.98× (0.98–0.99), proven | 2.00× (1.99–2.01), proven | 1.91× (1.91–1.92), proven |
| Database growth | 1.00× (1.00–1.00), indicative | 17.14× (17.14–17.14), proven | 17.14× (17.14–17.14), proven |
| Bytes written | 1.00× (1.00–1.00), indicative | 26.27× (26.27–26.27), proven | 26.27× (26.27–26.27), proven |
| Cold reopen | 0.98× (0.89–1.09), indicative | 2.13× (1.81–2.55), indicative | 2.43× (2.32–2.53), indicative |

| Leg | Status | Engine (s) | Peak RSS (MiB) | CPU probe before / after (ms) | Other programs (cores) | Cold reopen | History check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 A | complete | 29.02 | 430 | 142 / 147 | – | exact | authenticated Saved lineage read |
| 2 B | complete | 29.82 | 439 | 149 / 139 | – | exact | authenticated Saved lineage read |
| 3 C | complete | 0.88 | 216 | 140 / 151 | – | exact | full command replay from the migration root |
| 4 D | complete | 1.41 | 226 | 180 / 139 | – | exact | full command replay from the migration root |
| 5 D | complete | 1.35 | 226 | 148 / 172 | – | exact | – |
| 6 C | complete | 0.90 | 216 | 161 / 204 | – | exact | – |
| 7 B | complete | 34.29 | 440 | 284 / 185 | – | exact | – |
| 8 A | complete | 32.27 | 433 | 154 / 164 | – | exact | – |
