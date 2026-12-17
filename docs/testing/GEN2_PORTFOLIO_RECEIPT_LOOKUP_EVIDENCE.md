# Saved Entry Portfolio receipt lookups: matched retained W24 proof

The Saved public inspection now reads each requested Draw receipt once and
validates that exact row against the package fingerprint computed for the
current inspection. The same read-and-bind path removes a duplicate read
in current-week commitment attention. It adds no cache across reads or
Saved heads, does not skip receipt authentication, and changes no schema.

## Exact synthetic input and trees

- Baseline: `f3cc4e806a420acd2c0a2d7bdb59606a9d82c9cc`, tree
  `4ac42ba399f7975858e6f1bdff43966c50dbc708`.
- Measured candidate: `a783d77ae4eb0f3cc61945f8b8189ce4887609e7`, tree
  `80cd16a0bcb0a55a40f536f411945df1f46db72a`.
- Generated W24, 16 Editions, binary input 21,762,048 bytes with SHA-256
  `ef2e95e7ea3b310c46b670923d438aac4aa9fadd1a77cc9b576a0c1782a0acb2`.
- Saved revision `gen2-saved-b0bd78d22b654e4c92ae17ba7e813da8`;
  root `c3c41ba3502301203c3cf13ba66c9231a22fdea8bbeef77c893fd39d10bdc8cc`.

`scripts/benchmark_gen2_portfolio_receipt_reads.py` opened a fresh verified L5
runtime in a separate process for each arm on sequential temporary copies of
the same input. It counted only `public_inspection` plus
`admin_commitment_attention`, excluding startup/open, source copying and
checksum verification. The Saved head and root matched both arms; the
source SHA was identical afterward. The retained checkpoint had an empty
WAL, with no frames. Neither it nor its sidecars was used as a writer.

| Scoped operation | Baseline | Candidate |
|---|---:|---:|
| Historical Draw receipt lookups | 32 | 16 |
| All historical receipt lookups | 33 | 17 |
| Ledger index hits | 33 | 17 |
| Authenticated blob inflations | 156 | 80 |
| Verified uncompressed ledger bytes inflated | 30,806,010 | 15,980,531 |
| Ledger writes / bytes written | 0 / 0 | 0 / 0 |

Byte savings: 14,825,479 (48.1%). This counter measures uncompressed bytes
whose digests were verified, **not** physical disk traffic. The paired
projection SHA-256 matched:
`af690375a24eab7b9909ffd8af9bafd67c5634a71f888ca5288fa12c8dc84cdc`.

One baseline-first, candidate-second observation on shared Linux while an
independent endurance job was active was 0.391891 s and 0.199868 s in the
scoped read. This is diagnostic only: no paired timing repeats, no
cold-start/whole-GET claim, and no inference about W25 Save latency or
real FAX seasons. This retained W24 has no current active Entry decision
window, so the exact byte counts principally exercise Draw receipts;
the separate commitment attention receipt check is covered by a focused test.

Local focused verification: 2 new tests for public parity, single factual
lookup/hash, missing optional Draw, foreign/malformed evidence, and exact
commitment attention; 8 existing forecast and Entry History guard tests
also passed. No hosted Actions, sporting behavior or default change, or remote write.
