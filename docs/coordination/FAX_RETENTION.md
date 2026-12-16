# P0 · Retain the reference history-seven checkpoint

16 December 2026. The owner prioritizes this before the expiration date. Preserve original bytes before any migration or compressed backup experiment.

| Property | Verified metadata |
| --- | --- |
| Source run | [49651131622](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49651131622) |
| Artifact | 16938737190 · phase9-fax-seven-diagnostic-49651131622 |
| ZIP size | 1,166,435,563 bytes |
| Expiry | 22 December 2026 22:36:19 UTC / 23:36:19 CET |
| ZIP digest | `sha256:cfecbf5f4526bb45e9a638c4fd8046c761e07d6e7d65990c66b6d2a38a64348c` |
| Source head | `0a2246e394dc8132d56b6b3caaa680c8193bef80` |

## Status

Metadata confirms not expired; no local terminal provisioned. The direct authorized download action returned failure. The owner's private Reference Runs folder was checked as owner-only; no matching archive was found there. No cloud upload or retained-byte claim. Public repositories stay public, so protected workflow Stage 1/2 is not an available transfer route. Do not run that workflow against public storage. On 16 December the owner reported downloading the original ZIP to his computer. This is owner-reported retention, not verified digest equality, an independent backup or a successful restoration. A local verification can proceed in parallel with unrelated development.

## Private retention and proof

1. Confirm the already downloaded ZIP is from the exact source run and move/copy it to a private local folder if necessary. Leave the original intact; never use a public runner or Git branch to store it. Keep sufficient disk capacity for original ZIP, extracted database (previously 5,489,602,560 bytes) and separate disposable copy.
2. On the private host compare size and SHA-256 with the metadata. Windows PowerShell: `Get-FileHash -Algorithm SHA256 -LiteralPath 'path-to-downloaded.zip'`. If mismatch, stop and investigate. Keep the matching original ZIP read-only and an independent private copy if available (e.g. owner-controlled Drive with verified sharing, budget and matching digest after retrieval).
3. Review the exact prior stage-one extractor and original DB/point-table expectations from [handoff](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7760886437). Safely inspect archive members, extract only verified expected inputs to a new disposable directory. Compare original DB SHA, verify SQLite integrity, lineage and points. Retain source inputs and manifest independently. No private paths, raw payloads or credentials in GitHub evidence.
4. Only after durable retention, perform the W6 → W4 Restore and Gen II migration/continued play on a separate copy. Use the exact supported candidate and validate independently. A verified ZIP retention is separate from completed Restore or sporting acceptance. Keep original untouched.

Record actual retained byte count, digest equality and date with owner (private reference only), and update current state after verification. Review status before the expiry; do not wait for full Phase 9 or a new storage implementation.
