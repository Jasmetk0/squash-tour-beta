# Paired engine benchmark: comparable

72 players, 16 signed births, season 0 weeks 3–12, order ABCDDCBA.

Common work per leg: 10 weeks, 49 matches, 2362 rallies, 88 commands, 66 Saves.

Host: Intel(R) Core(TM) i7-9750H CPU @ 2.60GHz, 12 logical CPUs, 16227 MiB RAM, Windows-10-10.0.19045-SP0, Python 3.12.10, SQLite 3.49.1.

**Warnings:**

- CPU probes drifted by 13%
- only some versions encode their Inspect response in the handler; compare Inspect over HTTP

| Version | Engine | Transport | Commit | Settings |
| --- | ---: | ---: | ---: | ---: |
| A | gen2 | direct | `fa4cd02dc522` | defaults |
| B | gen2 | direct | `baa65ef28639` | defaults |
| C | gen2 | http | `fa4cd02dc522` | defaults |
| D | gen2 | http | `baa65ef28639` | defaults |

Median of the legs, with their range in brackets.

| Metric | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| Preview + Execute + Save (s) | 13.95 (13.95–13.95) | 11.31 (11.28–11.33) | 18.38 (18.33–18.43) | 15.74 (15.68–15.80) |
| Inspect (s) | 6.15 (6.09–6.21) | 6.10 (6.09–6.12) | 11.13 (11.10–11.16) | 9.56 (9.51–9.61) |
| All operations (s) | 20.10 (20.04–20.16) | 17.41 (17.37–17.45) | 29.51 (29.49–29.53) | 25.30 (25.29–25.31) |
| Engine CPU (s) | 13.88 (13.75–14.00) | 11.12 (11.11–11.12) | 14.33 (13.98–14.67) | 11.62 (11.59–11.64) |
| Matches per minute | 146.3 (145.8–146.7) | 168.9 (168.5–169.2) | 99.6 (99.6–99.7) | 116.2 (116.2–116.3) |
| Weeks per minute | 29.85 (29.76–29.94) | 34.46 (34.38–34.54) | 20.33 (20.32–20.34) | 23.72 (23.70–23.73) |
| Saves per minute | 197.0 (196.4–197.6) | 227.4 (226.9–227.9) | 134.2 (134.1–134.3) | 156.5 (156.5–156.6) |
| Peak RSS (MiB) | 323 (322–323) | 323 (322–324) | 355 (354–356) | 345 (344–346) |
| Database growth (MiB) | 6.4 | 6.4 | 6.4 | 6.4 |
| Bytes written (MiB) | 16 | 16 (16–16) | 16 (16–16) | 16 |
| First open + Inspect, not counted (s) | 4.39 (4.34–4.44) | 3.64 (3.55–3.74) | 4.61 (4.57–4.65) | 3.29 (3.25–3.32) |
| Cold reopen + Inspect, not counted (s) | 7.82 (7.79–7.85) | 7.70 (7.67–7.72) | 8.02 (7.72–8.32) | 7.68 (7.67–7.69) |

| Operation total (s) | Count | A | B | C | D |
| --- | ---: | ---: | ---: | ---: | ---: |
| Preview | 88 | 1.09 (1.09–1.10) | 0.95 (0.94–0.95) | 2.72 (2.71–2.73) | 2.48 (2.48–2.48) |
| Execute | 88 | 11.57 (11.54–11.60) | 9.10 (9.08–9.12) | 13.15 (13.12–13.17) | 10.84 (10.84–10.84) |
| Save | 66 | 1.29 (1.26–1.31) | 1.26 (1.25–1.27) | 2.51 (2.45–2.58) | 2.42 (2.36–2.48) |
| Inspect | 154 | 6.15 (6.09–6.21) | 6.10 (6.09–6.12) | 11.13 (11.10–11.16) | 9.56 (9.51–9.61) |

| Engine time by command (s) | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| create-edition | 0.18 (0.18–0.18) | 0.16 (0.16–0.16) | 0.79 (0.77–0.82) | 0.75 (0.72–0.78) |
| transition | 1.76 (1.74–1.78) | 1.04 (1.04–1.04) | 2.31 (2.30–2.32) | 1.69 (1.66–1.72) |
| submit | 0.28 (0.28–0.28) | 0.27 (0.27–0.27) | 0.64 (0.63–0.65) | 0.61 (0.60–0.62) |
| approve | 0.14 (0.14–0.14) | 0.10 (0.10–0.10) | 0.52 (0.51–0.54) | 0.48 (0.48–0.49) |
| draw | 0.25 (0.25–0.26) | 0.22 (0.22–0.23) | 0.97 (0.96–0.97) | 0.85 (0.80–0.90) |
| next-slot | 11.09 (11.05–11.13) | 9.30 (9.29–9.32) | 12.29 (12.28–12.30) | 10.50 (10.46–10.55) |
| confirm-result | 0.25 (0.23–0.26) | 0.21 (0.20–0.21) | 0.86 (0.83–0.88) | 0.85 (0.83–0.86) |

| Engine time by week (s) | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| W3 | 0.21 (0.21–0.21) | 0.12 (0.12–0.12) | 0.30 (0.30–0.31) | 0.23 (0.22–0.24) |
| W4 | 0.97 (0.97–0.97) | 0.79 (0.79–0.80) | 1.33 (1.31–1.35) | 1.20 (1.17–1.23) |
| W5 | 0.84 (0.82–0.86) | 0.66 (0.66–0.66) | 1.20 (1.18–1.22) | 1.03 (1.01–1.05) |
| W6 | 1.64 (1.62–1.66) | 1.36 (1.35–1.36) | 2.24 (2.18–2.30) | 1.86 (1.84–1.87) |
| W7 | 1.75 (1.74–1.76) | 1.43 (1.42–1.45) | 2.30 (2.25–2.35) | 1.87 (1.87–1.87) |
| W8 | 1.81 (1.79–1.82) | 1.48 (1.48–1.48) | 2.38 (2.37–2.39) | 2.02 (1.99–2.05) |
| W9 | 1.22 (1.22–1.23) | 0.94 (0.93–0.95) | 1.56 (1.56–1.56) | 1.33 (1.32–1.34) |
| W10 | 0.93 (0.93–0.93) | 0.76 (0.76–0.76) | 1.39 (1.35–1.43) | 1.19 (1.18–1.20) |
| W11 | 1.77 (1.73–1.80) | 1.44 (1.43–1.44) | 2.19 (2.19–2.19) | 1.87 (1.82–1.92) |
| W12 | 2.82 (2.81–2.83) | 2.33 (2.32–2.34) | 3.49 (3.44–3.53) | 3.13 (3.10–3.16) |

How many times lower the cost is than in the first version. The range pairs the least
and the most favourable legs. *Proven* needs repeated, non-overlapping legs and, for times,
an effect beyond host drift.

| Cost | A / B | A / C | A / D |
| --- | ---: | ---: | ---: |
| Preview + Execute + Save | 1.23× (1.23–1.24), indicative | 0.76× (0.76–0.76), proven | 0.89× (0.88–0.89), indicative |
| Preview | 1.16× (1.15–1.16), indicative | 0.40× (0.40–0.41), proven | 0.44× (0.44–0.44), proven |
| Execute | 1.27× (1.27–1.28), proven | 0.88× (0.88–0.88), indicative | 1.07× (1.06–1.07), indicative |
| Save | 1.02× (0.99–1.05), indicative | 0.51× (0.49–0.54), proven | 0.53× (0.51–0.56), proven |
| Inspect | – | 0.55× (0.55–0.56), proven | 0.64× (0.63–0.65), proven |
| All operations | – | 0.68× (0.68–0.68), proven | 0.79× (0.79–0.80), indicative |
| Engine CPU | 1.25× (1.24–1.26), indicative | 0.97× (0.94–1.00), indicative | 1.19× (1.18–1.21), indicative |
| Peak RSS | 1.00× (0.99–1.00), indicative | 0.91× (0.91–0.91), proven | 0.93× (0.93–0.94), proven |
| Database growth | 1.00× (1.00–1.00), indicative | 1.00× (1.00–1.00), indicative | 1.00× (1.00–1.00), indicative |
| Bytes written | 1.00× (1.00–1.00), indicative | 1.00× (1.00–1.00), indicative | 1.00× (1.00–1.00), indicative |
| Cold reopen | 1.02× (1.01–1.02), indicative | 0.97× (0.94–1.02), indicative | 1.02× (1.01–1.02), indicative |

| Leg | Status | Engine (s) | Peak RSS (MiB) | CPU probe before / after (ms) | Other programs (cores) | Cold reopen | History check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 A | complete | 13.95 | 323 | 144 / 148 | 0.4 | exact | full command replay from the migration root |
| 2 B | complete | 11.33 | 322 | 149 / 138 | 0.3 | exact | full command replay from the migration root |
| 3 C | complete | 18.33 | 354 | 139 / 140 | 0.3 | exact | full command replay from the migration root |
| 4 D | complete | 15.80 | 344 | 148 / 154 | 0.2 | exact | full command replay from the migration root |
| 5 D | complete | 15.68 | 346 | 139 / 136 | 0.4 | exact | – |
| 6 C | complete | 18.43 | 356 | 140 / 150 | 0.3 | exact | – |
| 7 B | complete | 11.28 | 324 | 137 / 136 | 0.3 | exact | – |
| 8 A | complete | 13.95 | 322 | 148 / 137 | 0.4 | exact | – |
