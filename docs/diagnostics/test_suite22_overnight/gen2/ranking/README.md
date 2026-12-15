# Published rankings after two real W4 editions and Restore

The paired smoke test now checks the public ranking calculation separately on each runtime. An identical defect on both sides can survive a parity check. No earlier scenario, negative request or workflow step was removed. All timings below are internal observations. No release decision follows from this sample.

## What this checks

Use the original [paired test](../../../../../tests/api/test_gen2_season_parity.py) with the same node ID, `tests/api/test_gen2_season_parity.py::test_saved_v2_and_l5_agree_through_rollover_restore_and_replay`. The two four-player draws are already present at migration. Each arm has its own writable store. The ordinary Admin uses Gen I Saved v2. The other arm migrates through the existing intermediate format into L5 with K-27. Stock Restore uses the public HTTP route. The ledger invokes the actual Restore implementation in a separate interpreter. Both resume real play. The [earlier mapping](../README.md) and [boundary findings](../FOLLOWUP.md) still apply.

| Earlier observable | Added independent check on each arm | Failure distinguished |
| --- | --- | --- |
| Two played global slots and matching awards | Decode Saved slots 4 and 5, project both played tournaments, hash the edition, field, draw, played record and individual awards, and bind the stage and points to each result | A plausible award from another source |
| First publication and its tie order | W4 stays unpublished. The contribution counts after two slots and two confirmations are 0, 0, 4 and 8. Confirmation results must equal the prepared awards and remain pending | Early publication, missing confirmation or immediate activation |
| Agreed W5 and W6 ranking, S2W1 boundary | Reconstruct the full Official Ranking input and previous snapshot digests. Check the target clock and Best 15 policy, eligibility, ordered rows, counted results, event, transition and Preview and Execute outputs | Tied players exchanged, altered policy, missing row, additional counted result, substituted digest or stale clock |
| Older W5 restored and continued | Check both target heads, typed Saved fields, new W6 publication, cold read and the earlier W6 digest embedded as S2W1's predecessor | Incorrect restored points, older predecessor or different republication |
| Equal responses | Strict JSON representation keeps booleans, integers and floats distinct. Six small encoding checks exercise separate ASCII-escaped ranking and UTF-8 sporting hashes | Type coercion and accidental dependence on ASCII-only player IDs |

The ranking arithmetic here uses exactly one same-age result for each of eight entrants. The expected tie order follows the original tokens. Ranking construction does not call the official ranking calculator. The award check deliberately shares the production `GlobalSlot` decoder and `completed_tournaments` projection, with separate input reconstruction. Keep independent slot, expiry, Best N, retirement, disciplinary zero, policy and other history tests. This run cannot establish those wider properties. New editions after migration and the S2W2 history projection discrepancy remain separate.

## Evidence and bounds

The baseline is `642e209574408af660c8c44713e6e6133812aad9`. The paired predecessor is `72c4602a4be85dae75602747ee0a2aecc2955d00`. Final measured code is `0f21148fcaa67be2e121b5e1f47c695d38ed09bb`. The common production tree is `41f77a2afaa75c05babbccc4b4ef52906d079c29`. Use the source and lock digests in [runs.json](runs.json). All local commands used Linux, Python 3.11.16, SQLite 3.53.1 and the locked Fast CI environment with match workers set to zero. The machine was shared. CPU is user plus system from wait4, RSS is the process-tree high-water mark returned by wait4 in KiB. Block counters are reported as observed, without converting them to bytes.

| Final local command group | Passed | pytest seconds | Process wall seconds | CPU seconds | Peak KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Directory | 11 | 1.26 | 3.172 | 2.301 | 59,804 |
| Internal Admin | 24 | 280.70 | 285.602 | 213.529 | 740,416 |
| Paired case | 1 | 460.86 | 466.590 | 385.927 | 801,740 |
| Separate policy and official ranking controls | 68 | 7.61 | 11.294 | 8.587 | 198,344 |
| Separate observed repetition of the paired case | 1 | 431.39 | 436.013 | 371.670 | 794,268 |

The first three are the workflow test groups. Their totals before installation and checkout were 755.364 wall seconds and 601.756 CPU seconds. The helper compilation in the archive is separate from tests. The earlier head passed [run 49446443661](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49446443661), with 399 job seconds and 236.78 pytest seconds for its paired case. No time saving is attributed. Distinct invocations create different physical seeds. Each comparison is within one invocation on a shared starting state, with 22 stock revisions, nine ledger replay revisions and eight replay steps. Within each pair the digest chains match and W6 republishes exactly. The replay diagnostic and the ordinary execution must each pass.

The added literal helper path raises the proposed count from 57 to 58 without altering the job. The original base had 12. The complete [118-diff replay](selection.json.gz) has 11 matches on the base and 34 on both paired variants, including identical matched paths for the two paired variants. The new helper did not exist in those diffs. Historical set membership does not estimate future frequency. This change adds coverage and possible CI cost over the base.

## Negative evidence

* The [independent review](review.json) records the first oracle's blind spots. The next revision rejected all 62 repeated perturbations and six further cases with two healthy controls. Four direct checks linked the already archived Restore projections. The final change separates the two hash encodings. Five of six encoding inputs require different digests.
* In a separate real invocation, a recording shim forwarded calls and responses without stubbing. The [observation index](observations.json.gz) stores the ordered request and response hashes, document hashes and case-level outcomes. Each recorded run has 147 HTTP responses, including the stock Restore requests. There were 81 responses with 200, 43 with 201 and 23 expected conflicts with 409. No raw careers, databases or response bodies are distributed here.
* Per trace, replayed copies of the same captured structures give ten healthy controls, 13 faults already rejected and 91 further rejections. All 104 faults are rejected by the extended comparison. The ten healthy controls include one per Restore arm. The two traces repeat the same cases. Changes affect both arms together except the named single-arm Restore cases. Where applicable the altered rankings and dependent public digests are changed together. These counts compare response checks only. They give no evidence that a corrupted signed database would pass the old runtime. Keep the independent migration, persistence integrity, replay and cold-restart checks.

## Recheck

From the repository root, with the locked environment active, run the archived summary check and then run the test afresh at the chosen checkout. The summary check cannot substitute for execution.

```sh
python docs/diagnostics/test_suite22_overnight/gen2/ranking/verify.py
export PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0
python -m pytest -sv --maxfail=1 --durations=3 tests/api/test_gen2_season_parity.py
python -m pytest -sv --maxfail=1 tests/infrastructure/test_gen2_history_directory.py
python -m pytest -sv --maxfail=1 tests/api/test_gen2_internal.py tests/api/test_gen2_closed_editions.py tests/api/test_gen2_inspection_workers.py tests/api/test_gen2_inspection_integrity.py
python -m pytest -sv --maxfail=1 tests/application/test_ci_acceptance_phase_policy.py tests/domain/test_calendar_official_ranking.py
```

Reverting the ranking commits together restores the prior paired test. Reverting the full draft also restores the original path list. All Gen I acceptance remains independent. No production code, policy, fixture archive, outside data source or dependency was changed.

### Hosted observation and offline review

[Workflow 49511570938](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49511570938) ran on checkout `0812a0a4d47cfeb2e28bde6cf3a431588a71b8fc` from PR head `5628ae06e4fd58eec3b6f40b3df26711cc5922ce` against the stated base. The groups passed 11, 24 and 1 cases in 0.85, 121.32 and 218.01 pytest seconds. The whole workflow took 369 seconds, with 366 job seconds and two seconds from job creation to start. The two ranking chains agree and W6 was republished unchanged. This individual workflow did not clear the code review or give release approval.

CodeScene flagged the offline recount function on that head. Its checks are now split by purpose. On isolated copies the revised helper accepts the healthy report and rejects 13 altered documents, including a removed encoding example and an extra manifest entry that the earlier recount accepted. See [retained results](hosted.json) for the workflow times, ranking digests and case outcomes. No runtime, test or selection change is part of that refactoring.
