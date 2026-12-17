# Gen II: restore before season-point expiry and continue

An ordinary native Calendar Tour HTTP proof using the exact retained **128
synthetic player** S3 W1 database from the
[completed two-season witness](https://github.com/Jasmetk0/squash-tour-beta/commit/03fb0d6f6629ccab1c1e80da5af1cc485288e391).
No Managed registry, private career, FAX/ATP, hosted runner, policy swap or
cross-revision RNG equivalence is asserted.

Exact measured code `2bf013415ac86f07e668efa0969464205f380c32`, base
`62c91bfbd4178742f3c66e59eb8af631fbac2c40`, locked Linux Python 3.11.18.
Run from the root with an exact copy of the retained synthetic input:

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.two_season_restore \
  --checkpoint /path/to/readonly-synthetic-s3w1.sqlite --audit > restore-console.log
grep '^{' restore-console.log > restore-proof.jsonl
```

The runner accepts only the pinned 31,367,168-byte source, SHA-256
`09e7f63ae2bed5491dd415efde1d9ae7ead744b71a092258915e0df3bde9cdab`, clean
Run/Branch HEAD and 186 Saved revision rows. One owned temporary SQLite
copy is used for all commands. Physical source bytes and absence of an
active source WAL/journal are checked before the copy and after completion.

## Confirmed Restore and continuation

- The selected S2 W1 bookmark was Saved revision
  `gen2-saved-e3f70147af384d138f894a56d690217a` with exact root
  `e1ea29066215d1f0585f3edc34c4bcfe71ee34d2ff402a307ecae71ffed2bb1a`.
  The pre-expiry ranking was independently authenticated and read from
  that exact revision. Terminal S3 W1 had 8 closed Editions and S1's awards
  no longer counted; the S1 matches remained in history.
- A stale confirmation naming a different current HEAD was refused (HTTP
  409), without changing the full live inspection. The correctly reviewed
  confirmation was accepted (HTTP 201), creating a new Saved child rather
  than moving the branch back to the old bookmark:
  `gen2-restore-efff948a24b54ac89a42eed50f87a8e7` /
  `f9f300a97811a586957893a816e75534e63caf3e7a44f862030b95ae8d2e2aea`.
- At restored S2 W1, **34 S1 counted contribution rows / 1,058 points**,
  **30 real S1 matches** and **one completed season** were visible.
  Full Official Ranking projection matched the authenticated bookmark;
  exact four-Edition S1 match and awarded result evidence matched the same
  history still visible at unmodified S3 W1. Restored ranking SHA-256:
  `0a65e3a6deffda89283ff34a66966c13a6298af0137fc4d3d45301f7c88d53b4`.
- A fresh process cold-opened exact restored S2 W1. Actual Preview,
  Execute and Save then moved it to **S2 W2** at
  `gen2-saved-8f0a071dd1274984ab2a2dc099fb8e58` /
  `e8e2e0b9b92c9961fe0887246eb72b5455400507b2260ba46ac5c9e7a8e00370`.
  Another fresh server verified the full S2 W2 DTO (the only allowed
  normalization is the process-local draft counter), the same S1 sporting
  evidence and counted points, and the old S3 W1 Saved record byte-for-byte
  within the exposed historical fields; only its dynamic HEAD marker changed.
- Exact S2 W2 SQLite contained 188 revision rows and a clean draft. The
  historical S3 W1 Saved root remains
  `3a08bd62a058ffe487ea1b6912d23de49c697775350e29ca38ef022fb47a1f24`.
  This shows historical preservation and continuity, not equal RNG outcomes
  when issuing a fresh command from a new branch or revision.

## Independent audit

A fresh audit process replayed **186 steps and 187 descendant revisions**
from the native parentless opening with `anchor=not-used`, reproducing the
continued S2 W2 HEAD. Restore itself is an authenticated historical copy,
not an additional sporting step. The audit took 141.705 s; Restore/review
and opening checks 24.145 s; actual continuation plus two cold opens
31.793 s. These are ambient local correctness-run timings, not a paired
performance benchmark.

[Machine proof](GEN2_OVERNIGHT_TWO_SEASON_RESTORE_128.jsonl) SHA-256:
`169c7ec357bac1411c203bace65a3772935ca69c0f97c05bc492d55e1b76bc00`. The source was unchanged.
