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

Metadata confirms not expired; no local terminal provisioned. The direct authorized download action returned failure. The owner's private Reference Runs folder was checked as owner-only; no matching archive was found there. No cloud upload or retained-byte claim. Public repositories stay public, so protected workflow Stage 1/2 is not an available transfer route. Do not run that workflow against public storage. On 16 December the owner reported downloading the original ZIP to his computer. [Local Codex handoff](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7786954197) confirms exact ZIP and retained source hashes, SQLite and copied local bytes; the coordinator has not independently read the private file. The durable off-device copy and its verified re-retrieval remain unconfirmed. Artifact metadata rechecked 17 December: both principal ZIP and older W7 still live with the stated expiries. Local verification can proceed alongside unrelated work.

## Private retention and proof

1. Confirm the already downloaded ZIP is from the exact source run and move/copy it to a private local folder if necessary. Leave the original intact; never use a public runner or Git branch to store it. Keep sufficient disk capacity for original ZIP, extracted database (previously 5,489,602,560 bytes) and separate disposable copy.
2. On the private host compare size and SHA-256 with the metadata. Windows PowerShell: `Get-FileHash -Algorithm SHA256 -LiteralPath 'path-to-downloaded.zip'`. If mismatch, stop and investigate. Keep the matching original ZIP read-only and an independent private copy if available (e.g. owner-controlled Drive with verified sharing, budget and matching digest after retrieval).
3. Review the exact prior stage-one extractor and original DB/point-table expectations from [handoff](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7760886437). Safely inspect archive members, extract only verified expected inputs to a new disposable directory. Compare original DB SHA, verify SQLite integrity, lineage and points. Retain source inputs and manifest independently. No private paths, raw payloads or credentials in GitHub evidence.
4. Only after durable retention, use a separate copy for necessary shared-contract diagnostics (W6 → W4 Restore, continued play or performance). Prior local stock Restore achieved component parity; large W6 conversion stopped safely without L5 output. Do not repeat a costly historical migration solely for legacy compatibility after the owner decision to create new Gen II careers directly. Preserve reference data, reproducibility and exact verified originals; retention is separate from sporting acceptance.

## Additional historical FAX W7 input · 20 December

A subsequent scan of direct diagnostic run references found the older 1,000-player FAX 008 checkpoint referenced by #2162. It predates the principal history-seven checkpoint and uses an experimental format; it is useful for source-format compatibility, not a replacement on the #2254 recovery path. Preserve it privately if possible before expiry without interrupting the main recovery task.

| Property | Verified metadata |
| --- | --- |
| Source run | [49094498281](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49094498281) |
| Artifact | 16667838283 · gen2-fax-008-play-checkpoint |
| ZIP size | 57,562,509 bytes |
| Expiry | 20 December 2026 10:50:13 CET |
| ZIP digest | `sha256:1e1dae1093e7144c783e9911235788f649777352621259738b264f96fb2c234d` |
| Source head | `686e45759b1d71a162334c5f402895cd5cbbf824` |

Also retain the tiny numerical reports only if policy permits: artifact 16667798563 in the same source run, and the W5/W7 compatibility reports in [49137232902](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49137232902), [49134949636](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49134949636) and [49135633473](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49135633473). All were listed live on 16 December and expire 20 December. No retained-byte verification or new download claimed. Owner notified about the small checkpoint. Keep #2162 open pending preservation and contract review.

Record actual retained byte count, digest equality and date with owner (private reference only), and update current state after verification. Review status before the expiry; do not wait for full Phase 9 or a new storage implementation.
