# Gen II FAX v0.3 — isolated integration review checkpoint (2026-12-20)

**HOLD / not merged / not release-ready.** Product Owner decides merge. This is a byte-specific review candidate on top of #2305, not a second implementation or a claim that the 226-commit base stack is ready for buuk.

## Bound source inputs

- #2305 base: `a71c42f39c9b0b391d1ba92106d1fad4c5e195e4`.
- #2306 `5ca27c26a6464dd2c09b2633afe174d7b764f20a`: scope fixture to actual Saved component tamper case rather than an inapplicable skip.
- #2307 `7117e148480170605625b7ee49545ac4883ab0ab`: detached public Preview, invalidation and terminal ranking cache validation.
- #2308 `ce9625e423ae015db0534fde9c0a40504ef5602b`: verified cutoff and canonical award/terminal witness for the diagnostic Finals bridge; explicit unresolved tie decision.
- #2309 `5f75d5c2c42cc3fb6faa9b7802dc70841c04d64e`: never delete occupied benchmark paths, protect report output.
- #2310 `7e58e4d23e7e86d729ccb8e2f19ae2abc7f6cec7`: cumulative Saved vs session vs diagnostic telemetry.
 
All non-runner files are exact source blobs. Runner has independent edits from #2307, #2309 and #2310 composed together; both helper insertion blocks are retained. The source branches are untouched. Do not separately merge these changes and this composite; choose one integration route after independent review.

## Required verification

Candidate-specific focused tests (not only the individual PR results), real multi-edition and cross-week API + SQLite play/Save/restart/audit regressions, and the original v0.3 package contract. A successful focused run does not replace full Fast CI, acceptance of the base stack, or a full independent reference database replay.

## Still open

- Native Finals qualification, group/KO scheduling, match health / RNG, result confirmation and publication must become durable shared-engine commands. The diagnostic bridge is not a Saved Finals tournament or a released feature.
- Replay and restore over a private copy of the exact reference database; no checkpoint or private data in GitHub or public Actions outputs.
- Long overlapping cross-week prefixes: redesign the safe closed-history access/retention boundary and measure process-tree memory/CPU; never discard feeder evidence.
- Diagnose entry opportunities and the provisional initial ranking/WC setup. Do not change decided sporting rules without owner approval; use synthetic reproduction and inspect actual application outcomes.
- The full integration/release gate and Gen I retirement remain open. No live branch or Saved career altered.
