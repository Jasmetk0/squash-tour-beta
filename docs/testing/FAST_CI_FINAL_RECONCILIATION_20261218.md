# Fast CI Final reconciliation — 2026-12-18

Staging only; do not merge. Runtime and protected integration branch are untouched.
- Source: ordered partition + runner schema 4 candidate `45529b171f32e84e966638a87e01bd9442b51a5e` (focused 349 tests passed).
- Reuse Final CI-only changes and earlier measured frontend dedup from `ebb74cf4b98ebbe7cc1079f4d58f156f2347f4da` / its predecessor; historical measurement is not a new benchmark on the joined candidate.
- Staged code and prior evidence: `bf83518fa232b9b2691bad1b903ddb06f0da1919`.
- Keep the live backend shard's same-run collection receipt download and prequalification, ordered node contract, and schema 4 aggregation. Use the Final path completeness/classification, frontend execution and receipt verification, and unconditional final gate. Do not copy runtime trees.
- Preserve the original separate frontend stable/changed checks as fallback whenever exact Vitest identity equivalence is not proven. The former stable-only and unpaired type tests have expanded checks for the combined invocation and mixed paths.
- Classify the exact shared browser proof action as backend CI and all six browser owner axes; each owning workflow's own YAML change selects its axes. The shared action is explicitly included in every owner trigger. Unknown paths remain fail-closed. Browser proof rejects hidden tracked index flags, mismatched merge parents, dirty inputs and missing artifact ID/digest.
- No native portfolio sentinels enabled on this CI-only tree; they must be reconciled with the actual product join.
- Earlier evidence in this directory refers to its original tree and run. No full matrix, real frontend benchmark or real browser run is claimed for this staged tree. Required next: narrow hosted test of exact staged SHA; owner review followed by exact classified path inventory of the real native join (including diagnostic JSON; do not blanket exempt), real delegated owner checks when scoped, and full qualified CI on the actual integration candidate.
- Do not change required branch protection checks or launch a full matrix/probe merely to sample runner images. Runner qualification remains fail-closed.
