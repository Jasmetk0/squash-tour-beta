# Turn Pro self-view: ordered group lookup proof · 17 Dec 2026

The existing self-perception implementation scanned the canonical attribute
list once for each group sum and again for each group count, both before
and after estimating the individual values. It also serialized and hashed
the same policy twice per observation. The candidate pre-indexes each
group's attributes in the original order and calculates that observation's
policy fingerprint once. It does not change policy, RNG keys, accumulation
or rounding order, data shape or cache behavior.

A regression pins all serialized fields from 64 existing observations,
covering uniform/tied and varied attributes, two policies, Unicode identities,
signed seeds, multiple weeks and optional traits. Six Turn Pro domain suites
passed (59 cases), including calibration, independent decisions and Week
Transition. No hosted Actions.

## Matched component benchmark

Run identical harness `tools/gen2_controlled_bench/turn_pro_perception.py`
against either checkout using its own `PYTHONPATH=src` under the same Python.
The baseline's self-perception source blob `70661d21b1749258e8843edf4e3aa26da78e91d5`
is identical on `c8f2bfc3` (measured) and on the candidate's actual parent
`efcd2fe57`. Measured candidate `381a19d91` uses that exact parent.
Each leg was a fresh interpreter, timing only computation of 1,000 observations
first with an empty normal cache and then the same cases with the cache warm.
Fixture building and serialization are outside the timed interval. Linux,
Python 3.11.18, eight sequenced process-CPU legs (ABBA ×2); unrelated local
validation lanes were active. The CPU outlier is retained.

| Arm | Cold process CPU (s) | Warm process CPU (s) |
| --- | --- | --- |
| A1 | 0.6700 | 0.1382 |
| B1 | 0.4362 | 0.0922 |
| B2 | 0.4597 | 0.1011 |
| A2 | 0.5821 | 0.1825 |
| A3 | 0.4746 | 0.1831 |
| B3 | 1.1551 | 0.1299 |
| B4 | 0.4206 | 0.0952 |
| A4 | 0.4038 | 0.1521 |
| **A → B (median)** | **0.528352 → 0.447906 (−15.2%)** | **0.167340 → 0.098171 (−41.3%)** |

All 16 exact full serialized results shared SHA-256
`90d85710bcbcd9799e5365a2bcebace0c95fd275bd35b30ed57d220ab2c82c78`.
The cold result is variable, and these are component measurements, not
evidence of the same speedup for Admin startup, a season or full replay.
