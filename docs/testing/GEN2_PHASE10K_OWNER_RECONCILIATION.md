# Phase 10K: isolated #2257 reconciliation preview

The immutable Phase 10J product candidate is
`bb9e9e8616efdab5903cd00ef8cfca2a3a6dd320`. GitHub advertised the
five owner refs below when read for this preview. The full commits, merge
bases, conflict paths and preview tree digests are in
[the machine-readable report](evidence/gen2-phase10k-owner-refs.json).

| Input | Tip | Candidate-only / owner-only | Shared changed paths / conflicts | Boundary |
| --- | --- | ---: | ---: | --- |
| `buuk` | `fa4cd02d` | 45 / 0 | 0 / 0 | Ancestor; verify target SHA again before integration |
| #2261 | `c2b20fa8` | 42 / 0 | 0 / 0 | Ancestor; keep current runtime owner |
| #2257 | `f21a2333` | 45 / 1 | 54 / 9 | Reconcile test-suite contracts; original owner branch stays untouched |
| #2258 | `53814bb3` | 45 / 35 | 0 / 0 | No text conflict does not establish licensed/approved package compatibility |
| #2207 | `a8342ebd` | 83 / 109 | 165 / 43 | Separate archive owner and older base; never import as a side effect of CI |
| Phase 10J CI | `0a5f434e` | 10 / 2 | 0 / 0 | Separate local scoped evidence tools; not Fast CI activation |

The CLI uses `git merge-tree` to report prospective conflicts without
merging, and changes no refs, HEAD, index or tracked file. It can write
synthetic tree/blob objects to the local Git object database. It runs with
lazy fetching disabled: materialize required inputs separately if a partial
checkout is missing objects. A successful diagnostic (exit 0) means a
complete report, not a clean merge. Read each `status` and `conflict_paths`;
`clean_tree_only` is never behavioral or hosted evidence. Any drift or
unexpected/error output produces exit 2 with no JSON report. Reproduce in a
local checkout after fetching each approved upstream ref into the six
local labels shown in the evidence:

```bash
candidate=bb9e9e8616efdab5903cd00ef8cfca2a3a6dd320
python tools/owner_ref_integration_preview.py --candidate "$candidate" \
  --owner refs/heads/upstream-buuk=fa4cd02dc5227768f75b3d12d3501a40ded30a68 \
  --owner refs/heads/owner-2261=c2b20fa89d4e735b6bcf7beb8355287e9fc010e8 \
  --owner refs/heads/owner-2257=f21a233338a613a0487f24126363b9198e2c446b \
  --owner refs/heads/owner-2258=53814bb3d563da2810004f0cb7cf44eaca27f28e \
  --owner refs/heads/owner-2207=a8342ebdf0dac2f6995e88d8529a8f95de7e8a61 \
  --owner refs/heads/local-ci=0a5f434e5cc7fb7680b5a6ed5ba39d27629cf460
```

## Concrete reconciliation, without touching workflow activation

- **Frontend selector + contracts:** Port the concrete #2257 mixed
  unpaired-TypeScript/CSS test intent: never invent a differently suffixed
  colocated test. Do not retain the old no-extra-work scope: Phase 10J
  deliberately runs stable + full coverage for that case. The combined
  positive and negative execute the actual checkout's workflow shell step
  in a disposable Git fixture: stable passing and full failing must not
  produce a completion receipt. This resolves the behavioral disagreement
  without changing the product, selector, or workflow.
- **Checkout, evidence, scope, preflight and telemetry conflicts:** Preserve
  Phase 10J's post-#2257 checks, including original runner image capture,
  checkout freshness, delegated browser owner proofs, and later artifact
  checks. `tools/selector_collection.py`,
  `tests/tools/test_selector_collection.py` and
  `.github/workflows/test-suite-selector-audit.yml` are already byte-identical
  at those two tips. Do not revert or re-import them wholesale. Keep old
  #2257 diagnostic artifacts historical; they are not current-head proof.
- **Workflow conflict:** Do not write a resolved `.github/workflows/ci.yml`
  or enable anything in this isolated preview. Remaining live wiring,
  runner-equivalence policy, and release/browser proofs belong to trusted
  owner review. The phased checklist below is not approval to execute.

## Next acceptance boundary

Keep Fast CI Final inactive. First require a fresh exact merge-tree preview
on the intended product/owner SHAs, then local scope/witness/receipt checks;
reuse exact local evidence rather than re-running unchanged audits. Ask
separately before hosted work: observe cheap docs-only and frontend-only
success on matching heads, a cheap failed/cancelled/stale result that cannot
certify an old merge, and gated delegated browser ownership only where
selected. Then propose one mixed exact-head matrix rather than independent
full backend repeats; verify the exact test inventory, run/attempt,
latest-owned browser artifacts, exact final check name and trusted App, and
keep the current runner-image rule until a representative compatibility
decision has independent evidence. Existing ordinary browser/release
workflows and branch protection are unchanged. `merge_group` remains
unsupported. See [the full Fast CI gate](FAST_CI_FINAL_ADOPTION.md).

Local validation: 14 focused pytest cases passed (two real-Git diagnostic
tests, the combined frontend contract and 11 exact local Fast CI routing/
freshness cases). Ruff and `git diff --check` passed. The six-ref CLI output
reproduced byte-for-byte; no full frontend or hosted test was run.

No merge, hosted Actions, branch protection, workflow activation or
product runtime changes were performed.

### Narrow backend evidence carry-forward

Compared the complete one-commit #2257 delta over `fa4cd02d` with the later
product candidate on the evidence paths. The audited 5,169-node witness,
selector audit workflow, selector implementation/tests and baseline telemetry
tests are byte-identical. The aggregate still requires #2257's exact selected
execution and environment match; the later implementation additionally
validates runner-image strings, preserves the original runner image through
pytest, and binds the accepted outcomes digest in the backend receipt. The
new local failure case proves that even a verified #2257 matrix cannot emit a
Fast CI receipt when the outcomes file cannot be published, and that unrelated
existing workflow output is preserved. The four existing receipt cases plus
this negative passed locally. No owner runtime, workflow or old evidence
was replaced. Do not copy the older verifier to resolve the textual conflict;
it would drop the newer receipt and runner identity guards.
