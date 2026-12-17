# Generated automatic Q/Main density: W24, eight versus sixteen editions

Product `4fcf714a7f88255f68be2e360d9c9628f81a638d`;
witness `45134620bec2678b387d022f3ef47a405c305d37`
(tree `31f6e12fe5b9dafbbe274109a5c75a9733017c3a`). The two arms start
fresh on that exact Linux product with 128 generated players and the
same initial horizon, authority, and W24 bound. The second arm keeps
all eight control edition descriptors, and adds other weeks creating
overlapping Entry windows while past editions are playing. Both use
actual automatic Q/Main and the exact-head native Calendar Tour HTTP
Preview/Execute/Save. No forecasts, manual fields, real data or hosted CI.

```sh
PYTHONPATH=src:. python -m pytest -q tests/tools/test_gen2_auto_entry_density_compare.py
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_density_compare \
  --pair-dir /tmp/new-generated-density-proof
```

Two fixture controls passed. Timing runs sequentially in fresh processes,
eight first. This compares two workload shapes, not a code speedup.
The additional workload may change sporting outcomes; only signed exact
replay within each arm is a required equality.

## Verified eight-edition control

60 matches, 3,319 rallies, 12 genuine signed qualifiers, 68 ranking
award rows. W24 actual cold completed at 298.368 s (cold view 8.290 s);
104 anchor-free replay steps in 50.362 s matched unchanged Saved head
`gen2-saved-fa91cef2bf9c423090ecddf401268567`, root
`a3e3811791681c14cc91013ae6dea557203d4bcb515e1b4bc15e246ea1907105`
and SQLite SHA-256
`4b8639925c48ace244f1e43facbf0e2a29e5e48fea34d5534a86d79a8422f92a`.
The control finished in 348.736 s, child CPU 333.725 s, sampled process-tree
peak RSS 849,464 KiB, peak SQLite 13,692,928 B and sampled WAL 4,194,192 B.
## Verified sixteen-edition arm

Eight additional editions (pairs at W11/15/19/23) retained the exact
eight control descriptors and overlapped open Entry windows with real
previous tournament play. At W12 the dense arm had already completed
four editions and 16 actual Simulation Slots (control two/eight).
Through W24 it completed all 16 editions, 120 matches, 6,194 rallies,
24 actual qualifying winners in Main and 136 ranking award rows.
Signed evidence checked 16 Main cutoffs and 16 Final Commitment fields
(64 Q candidates), 17 combined deadline slots, and no cutoff warnings.

Exact Saved W24 in 892.534 s; fresh cold view 13.393 s. Terminal head
`gen2-saved-b0bd78d22b654e4c92ae17ba7e813da8`, root
`c3c41ba3502301203c3cf13ba66c9231a22fdea8bbeef77c893fd39d10bdc8cc`,
SQLite SHA-256
`ef2e95e7ea3b310c46b670923d438aac4aa9fadd1a77cc9b576a0c1782a0acb2`.
156 independent replay steps from genesis without an anchor passed in
96.786 s and did not change the exact terminal digest. Both arms had
zero-byte terminal WAL.

| Observed resource | Eight editions | Sixteen editions | Dense/control |
| --- | ---: | ---: | ---: |
| Saved W24 arrival | 290.078 s | 892.534 s | 3.077× |
| End-to-end including replay | 348.736 s | 1,002.720 s | 2.875× |
| Child CPU | 333.725 s | 970.631 s | 2.908× |
| Sampled aggregate peak RSS | 849,464 KiB | 998,876 KiB | 1.176× |
| Peak SQLite | 13,692,928 B | 21,762,048 B | 1.589× |
| Peak sampled WAL | 4,194,192 B | 4,330,152 B | 1.032× |

SQLite/WAL values are physical file sizes, not I/O-operation counts or
bytes written; those were not measured. One sequential pair establishes
a useful nonlinear workload observation, not a causal mechanism or
portability claim. The arms are distinct signed sporting workloads, not
expected-identical outcomes. A targeted same-action profile on disposable
W24 copies is an appropriate next diagnostic without rerunning either
calendar.
