# Phase 11C: Gen II cold open, exact 1,000-player test source

This is diagnostic only. Read-only L5 HEAD decoding plus strict origin
validation, with identical current state hashes. Excludes HTTP, the writer,
data copying, fixture preparation and complete anchor-free replay.
Linux/CPython 3.11.18, new process per arm. Synthetic W52 source from Phase
10I: 16 Editions, 97 Saved revisions, 97,423,360 primary bytes,
SHA-256 `0ab804793b2309d1b3000bbb39478e91f7e0930d6793e78108274a5998c1b1ef`.
No raw fixture file is published.

Sample profile singled out recursive imports (2.26 s cumulative), InitialWorld
validation including Turn Pro self-perception (1.57 s), and exact native origin
validation (0.62 s). Times are inclusive and not additive. Candidate pregrouped
the 57 attributes without reordering sums and reused the policy fingerprint
within one call. It did **not** change RNG keys, policy nor caching contracts.

| Four runs per arm, ABBA/BAAB | Baseline | Pregroup experiment |
|---|---:|---:|
| Wall median, seconds | 4.629 | 4.798 |
| CPU median, seconds | 4.602 | 4.790 |
| Peak process RSS median, KiB | 280,930 | 280,700 |
| Primary bytes | 97,423,360 | 97,423,360 |

There was overlap and concurrent engineering work on the host. This probe did
not show a worthwhile win, so no perception optimization is in this branch.
No cost estimate for Save or for production FAX follows from this.
The new diagnostic command itself was also checked in a single separate fresh
process: 4.031 s, 280,380 KiB, unchanged source and exact head/checkpoint/Tour
and serialized state hashes.

```sh
PYTHONPATH=src:. python -m tools.probe_gen2_l5_cold_open TEST.sqlite \
  --run RUN --branch BRANCH --head HEAD --root ROOT --sha256 PRIMARY_SHA256
```

Measure equivalent sealed test sources under the same runtime flags/hardware.
If a future experiment changes any signed evidence or validation scope, reject
it rather than counting it as a faster equivalent.
