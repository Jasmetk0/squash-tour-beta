# Fast CI Final: schema-4 backend reconciliation (review only)

Base: #2265 `80fc876b8f435f2194e75cd15f611711d968a572`.
Source evidence: Final candidate `f3c1d94b2700165669e991447837539a1aba0244` and follow-up `ebb74cf4b98ebbe7cc1079f4d58f156f2347f4da` (offline evidence, not merged).
This branch contains only the backend receipt/partition slice. It does not merge or modify any runtime/determinism code or protection settings.

## Why schema 4

Two independent staged implementations both used schema 3: #2265 qualifies actual host components; the earlier Final candidate binds the exact ordered IDs of each partition. Neither can safely stand in for the other. The live path now demands schema 4 and both proofs, plus the same checkout/lock/run/attempt, frozen witness, all phases, approved skips, nested inputs, and full coverage. Historical v1 analysis and explicit v2/v3 replay retain their original semantics. Live CLI has no downgrade switch. The native portfolio sentinel additions from the older candidate cannot yet be activated here: the test module exists in the Gen II product stack (#2264) but not on this isolated #2257/#2265 base. Restore those two additive sentinels when reconciling with the actual product tree, without changing the historical witness.

Each host-matching shard gets immutable counts and exact ordered ID digests from the latest verified same-run collection. Before deselection or any test body, its own full collection recomputes and compares the entire plan, preserving module grouping and order. The aggregate independently compares all reported plans and actual ordered case identities. Malformed/absent plans, stale/mixed proof, and a same-size whole-module replacement fail closed. No result receipt until full execution verification and successful outcomes file publication. The backend job publishes the receipt plus actual artifact ID/digest outputs; the eventual Final gate must still verify live metadata and freshness after successful upload.

## Verification boundary

Run 50279366841 attempt 1: ten shards succeeded; 2, 9 and 12 rejected before pytest due to actual host drift. Attempt 2 was requested using **rerun failed jobs**, not a fresh matrix; shard 12 again rejected platform drift while using the retained collection artifact from attempt 1, demonstrating real partial-retry download. Other retry jobs were still running at this writing. This is #2265 evidence, not schema-4 acceptance.

New schema-4 source is staged separately. Local executor unavailable. A bounded targeted acceptance of its exact source is required before a combined integration matrix. Do not copy previous results forward. No PR or branch-rule change yet. The broader Final job, exact classification gate, frontend deduplication, delegated browser receipts, native portfolio sentinel activation and final merged product acceptance remain separate follow-up; reuse the existing offline proofs rather than repeating them. No owner decision to merge or new required status.

The earlier runner diagnostic is explicitly owner-approval only. No compatibility whitelist, container rollout or weakened host equality is introduced here.
