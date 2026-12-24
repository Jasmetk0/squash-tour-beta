# Phase 12 — FAX critical regression and hosted kernel drift (2026-12-18)
 
## Candidate boundaries

- Integration baseline `buuk`: `fa4cd02dc5227768f75b3d12d3501a40ded30a68`; no merge.
- #2266 [run 50346887488](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50346887488) attempt 2 completed successfully with all 13 critical partitions (5,821 selected cases) and Final verification.
- #2267 [run 50352818613](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50352818613) uses the refreshed deterministic scheduling plan. Nine completed successful shard test processes reported wall time 694–1,021 s, versus 694–1,034 s on #2266. Four shards still lacked successful execution when this was recorded. Do not infer a live improvement from incomplete data.
- #2268 is a draft W3 FAX candidate over the exact scheduling and diagnostic bases. [Run 50359349858](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50359349858) preflight passed 418 checks, including the diagnostic. This does not establish FAX runtime or reference artifact acceptance.

## Verified host distinction

Diagnostic commit `97e08cbfee89dd580b75b66ae3e335406c692709` only logs individual digests of the existing platform inputs. In run 50359349858, preflight job 155357221995 reported platform `f11ff54d2bad352ccbe91e975629adfbf2aaa39f3a26195dfc77b567fee8da6c`, kernel `212a8c28c35de0cc0bef476141d28fba0fcfd701ba12eafd20198a7805b52cea`. Nine shards (0, 1, 2, 3, 5, 7, 8, 10, 11) rejected before pytest reporting platform `615d8f06a023f542c1ed96a8c5b7fa1cd4ee8a6456ea7fdc017372083fd03ccf`, kernel `fca203658c375e362232f665440eb945b1e7be5f10df2f42f1bca0e2535e2e02`. Architecture, byte order, distro, libc and privilege component digests match. The error identifies only host.platform; this is not a failed sporting test.

Do not sample more runner pools or ignore kernel identity. The schema-4 reconciliation explicitly requires owner authorization for changes to host equality. Proposed design for review only: retain exact platform, Python native, compiler/toolchain, settings, lock, input, checkout, same-run attempt and ordered collection attestations; qualify additional kernel cohorts independently using appropriately scoped same-host native/storage/determinism evidence; verify each shard's full receipt on the final gate and reject missing, unknown or mismatched cohorts. Benchmark separately by hardware/cohort. No qualification relaxation or runtime change is implemented here.

## New FAX protection

The six files enumerated in `GEN2_PHASE11C_REVIEWED_FAX_W3_ADMIN_20261218.md` had a reported prior 64-case / 1.70 s focused run. Add module-level pr_critical markers to these six (Restore, review, admission boundary, W3 completion/publication, offline audit) plus the four generated-source managed registration/refusal controls. These are inexpensive structural/reference-input refusal protections, not an actual closed W3 source replay or a full season. Keep all existing tests and avoid marking the long positive acceptance scripts. Tests not yet executed at exact marker head; reconfirm hosted count, wall time and complete ordered IDs on the final qualified candidate. No local execution was possible; executor provisioning failed.

## Next steps

1. Owner decision on cohort qualification versus fixed homogeneous execution. No silent fallback or repeated blanket retries.
2. Complete W3 structural regression CI and exact positive managed FAX source replay / Save / cold reopen / Restore redo.
3. Continue Gen I decoupling only after the FAX join. Prepared Tour DTO boundary: `fd848b59841e9cdf73bc0f04e6a4a196f39f3d66`; separate scoped verification needed.
4. Recalibrate all 13 partitions on comparable fully successful final-head telemetry; the 823 s single legacy FIFA Earth fork scenario on #2267 (shard 0) remains a limiting unit. Preserve the sporting and persistence contracts when moving legacy tests to Gen II. No extra full matrix solely to update weights.
