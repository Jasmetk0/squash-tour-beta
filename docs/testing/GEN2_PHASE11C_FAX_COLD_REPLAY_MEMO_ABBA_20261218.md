# Phase 11C: read-only byte memo did not speed up FAX cold replay

Do not wire this opt-in memo into production. Both arms independently verified
the exact same sealed, generated four-Edition FAX source. Neither used an
anchor or reused a prior runtime. Each verified 9 setup revisions plus 33
sporting commands. The source and independently read copy retained exact
SHA-256 `cfd43ad91fc517ab9db4e581d694c0b42882bbff4446acf3112d8bf417d1f3e2` and
31,502,336 B. The resulting root in every arm was
`8bc738ecb7d94fd1c6679f7894d8801a1e27cec539b78b2783088a709cb7c2b4`.

Linux/CPython 3.11.18. Fresh processes in ABBA order; both variants use
the same passive phase counters and checks. Resource guards caused a pause
between the first two and last two samples; no finished sample was repeated.
B caches only exact compressed-body + digest-verified bytes, bounded to
32 MiB/512 entries within this read transaction. No typed models, proofs,
authorization or prior validation of a different body is trusted.

| Arm | Wall s | CPU s | Max process RSS KiB |
|---|---:|---:|---:|
| A | 260.128 | 259.737 | 848,144 |
| B | 262.300 | 261.299 | 915,760 |
| B | 245.235 | 243.942 | 913,076 |
| A | 243.519 | 242.066 | 847,564 |
| Median A → B | 251.824 → 253.768 | 250.902 → 252.621 | 847,854 → 914,418 |

481 hits/2,797 misses per B, no speed win; measured median extra peak RSS
66,564 KiB including all process costs. This is the complete offline
replay path (no faster cold Managed readiness claim). No disk growth.
In baseline scopes the median CPU was 154.942 s inside command execution,
41.337 s inside exact setup, 11.188 s checking physical pilot blobs,
14.590 s auditing checkpoints and 4.457 s auditing K-27 history. These
are observed inclusive scopes, not a detailed attribution or a sum.
Focus next investigation on command preparation/execution and exact setup;
do not weaken replay or add a bypass to recover the wall time.

Re-run one arm from the exact code base
`a8dbb8a64d8775b41e71878ece3eefba4416a473` plus this passive probe:

```bash
PYTHONHASHSEED=0 PYTHONPATH=src:. python -m tools.profile_gen2_fax_verified_replay_scopes \
  --db SEALED_GENERATED_L5_FILE --review MATCHING_W3_REVIEW_JSON \
  --sha256 APPROVED_COMPLETION_FILE_SHA256 --stage w3-completion
```

Append `--memo` for B. Run serially in the stated ABBA order under
matching resource guards. The separately tested memo remains opt-in.
