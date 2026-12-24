# Fast CI critical evidence and scope

This is an internal test-infrastructure candidate based on `buuk@642e209574408af660c8c44713e6e6133812aad9`. The code and preflight checks end at `5a09ba65b4251ff5ce6aad80f22cbbb64a102db9`. They build on the earlier evidence pilot `caf9e4ff7e938625a62aa768cc1fb266bbb579ec`, extend the existing selector audit and add the controls below. No production code, engine rules, career data, shard weights or release acceptance workflows changed in this slice. No execution was consolidated. **There is no measured runner saving from these safeguards.** The owner should review the added coverage and cost before changing policy.

## First hosted proof

[Proof, workflow jobs, digests and subsequent replay](schema-v2.json) bind the following observations to Draft #2223 at `726f278e2602c3cc4150fc7da548f079c7f2ab6d` and merge checkout `6a1934f4ab44b9bb422de95f9f2c317ed90f4dc9`. The parents are the stated base and that PR head in order.

* [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49452636569) executed 5,202 distinct IDs. The 5,197 passes and five conditional skips preserved the entire earlier roster in order with no overlap. All 15 ZIP digests matched. Wall time was 21 min 19 s. Jobs totaled 11,817 s, including 11,476 s in the 13 shards. Sum of created-to-start intervals was 42 s across jobs. The critical path was 156 s before the last-finishing shard was created, 2 s to start, 1,109 s in shard 8 and 12 s tail. The workflow included frontend and World Package work. No billing observation or speed claim follows.
* [Selector audit](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49452636692) ran for 116 s. All 11 signature digests and every count matched the earlier local selector probe, including 5,202 in each of the five critical collections.
* [Standalone pilot](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49452636376) ran for 254 s. Both jobs passed. Its separate intentional stale-Save regression failed the Gen II migration, replay and fallback test as expected. No production change was retained.

CodeScene flagged nested logic in the synthetic event generator and artifact intake on that head. The follow-up separates nested report emission and collection checking. It passed 336 local cases, the same ten identity probes and byte-for-byte replay of 19 archived matrices plus the first live schema v2 result. The original 17-run evidence below retains its own reader pin. Require fresh hosted checks after the change.

## Current selector and evidence

[Collection certificates](collections.json) contain the exact pins, trees, input hashes and counts of seven sets of 11 real pytest collections. The existing [selector workflow](../../../../.github/workflows/test-suite-selector-audit.yml) captures ordered triples of node ID, fixtures and marker names. In each probe the unrestricted critical collection must match the production-only, test-only, mixed and invalid-base invocations. A nonzero exit, failed or skipped Linux collector, extra output, missing baseline ID, lost marker or mismatched signature stops the audit. The disposable edit never changes an integration branch.

| Controlled inputs | Expected evidence |
| --- | --- |
| Backend candidate at `5cf56e9477b2ce8cd539da80a3e2dc3dfa4b49df` | 5,202 critical IDs in all five invocations, retaining the complete 5,159-ID base |
| Local combination `b211a3f1ee3afd10bcbca8fb34f5109c3b488802` from `c1822271` and the nine scheduling code commits through `b56a5feb` | 5,266 in all five, including 17 Earth tools IDs and 47 scheduler cases |
| Direct tournament and outcome modules | 24 unmarked configuration IDs and at least the original three critical outcome cases. All 27 present on both paths |
| Storage provider plus three users | 33 critical cases in the explicit reference and test-only probes, with matching ordered signatures from the unrestricted collection |
| Earth tools module | 17 reviewed critical cases in both direct invocations. They must also be in the default collection once the tools root is enabled |

The combined checkout is a local integration observation, with exact source and cherry-pick IDs in the certificate. No result is portable to a later combination. The [last local checks](local-final.json) identify which versions ran which tests. The changes after `5cf56e94` address unmarked preflight wiring, identity validation and the follow-up extraction above. The selector audit itself, the reviewed witness and the 43 new critical cases did not change. Hosted collection and execution still need final-head verification.

[Independent paired review](matrix-qa-0ebd63db.json) exposed coordinated loss that could previously produce matching results in two reduced collections. Both selector and strict pytest instrumentation now require 25 fixture bindings, covering five global-slot, 18 storage-fault and two digest cases. Independent deletion and substitution of each binding failed at all 25 sites, with the separate 18-site comparison for storage. A matching fixture name does not establish that the fixture still provides the same database. A separate real-fixture review remains necessary. [Scheduling interplay](matrix-scheduler-qa-0ebd63db.json) was checked at a previous combination.

A real two-case CLI probe also exposed engine settings leaking into a later test. A correctly restored setting passes. A persistent change stops the run before the next case can hide it. [Repeated JSON keys, a boolean count and refreshed event digests](ambiguous.json) cannot turn an unsuccessful record into a pass. A one-shot iterator could exhaust itself before the marker and fixture checks. Compare [before](iter-before-pilot.json), [after](iter-after-pilot.json) and the [current check](iter.json). The real workflow supplies a reusable ordered list. The [static review](matrix-static-c1822271.json) distinguishes this defensive correction from an observed CI omission.

[Independent preflight review](independent-matrix-5cf56.json) reconciled all 202 earlier unmarked diagnostic cases through a split into checkout, artifact and scope checks. It also found that a check invoked only by the scope file could disappear with that file. The separate focused workflow now verifies the planner invocation, arguments and ordering. Two controls passed and 32 altered steps failed, including each module omission, empty success, reordered admission, conditional suppression, collect-only and marker filtering. A reviewed change to the planner command must update the independent check too. Canonical positive decimal run and attempt IDs are required for live evidence. Ambiguous numeric strings and invalid direct proof objects are rejected. The archive interface cannot supply a live result.

The [17-run schema v1 replay](archive-recheck.json) reproduced the published result bytes on all 221 shard reports and their collections. It checks the offline reader and provides no current acceptance credit. Earlier six-run, twelve-run and synthetic fault evidence is retained with its own pins.

[Selector-trigger replay](selector-paths.json) covers 118 historical first-parent PR merges. The existing selector workflow would match one, the first expansion eight and the current input paths ten. The last two additions were #2040 and #2041, touching explicitly collected storage modules. These are separate jobs from the backend matrix modeled below. No duplicate selector job, removal of an independent gate, or fallback to the previous changed-test-only heuristic is proposed.

## What the backend gate now checks

1. [Fast CI](../../../../.github/workflows/ci.yml) retains the pinned paths filter. Before publishing scope it verifies the open PR, base ref, head SHA and current base branch SHA through read-only GitHub APIs. It repeats that check before publishing backend results. An API error or stale pair fails the check. A new run on the current pair is required. Branch movement after the last read still needs final-head review.
2. The filter must return coherent booleans and counts. A missing, invalid or oversized event count, incomplete list, expanded rename, or unclassified path expands to all Fast CI areas. GitHub caps PR file listings at 3,000. The checked counts cover both backend and explicitly classified non-backend paths. Broken detection fails the backend result. The workflow logs the selection, checkout and matched paths. No changed-file filter is reintroduced into pytest.
3. [Telemetry](../../../../tools/pytest_telemetry.py) records the real checkout before and after a successful pytest invocation, rejects tracked drift, hidden index entries and non-ignored untracked files, and records the PR base, lock digest, installed package names and versions as a digest, and a digest of relevant engine and pytest settings. These include the engine, pytest, global-slot, native-group and Saved v2 variables, `PYTHONHASHSEED` and normalized `PYTHONPATH`. Every shard also checks the existing hash-locked installation.
4. The [verifier](../../../../tools/verify_critical_matrix.py) checks the raw Git commit parents in order, even at depth one. The event base and PR head must be the parents of the tested merge. Collection and each latest applicable shard attempt must agree on run, checkout, lock, Linux x86-64, CPython 3.11 patch, optimization, SQLite, pytest, runner image and environment digests. A same-run retry may retain an earlier successful shard with matching context. A newer corrupt attempt blocks the result. A rolling image update may require a fresh full run.
5. Preflight and final verification check the [reviewed roster](../../../../tools/fast_ci_critical_witness.json), a minimum of 5,159 distinct IDs and 26 named high-risk cases. Each run also reconciles its own unrestricted `pr_critical` collection against the exact ordered, disjoint, complete module batches. It checks active partition indices, counts, event digest, setup/call/teardown sequence, nested reports, phase totals and pytest status. Failed or skipped collectors, xfail, xpass, unsuccessful subtests, unexpected skips and additional shard artifacts fail closed.

A normal Git diff can hide modified or missing tracked tests under `assume-unchanged` or `skip-worktree`. Independent probes reproduced both cases and then confirmed their rejection. The full pytest checkouts now require ordinary tracked entries from `git ls-files -v -z`. The aggregate job deliberately checks out only its verifier, roster and lock.

Five critical cases consume `prepared_slots`, including Gen II serial bytes, global saves and reopened inspection. A shared path string cannot establish that two runner-local databases contain the same input. Strict telemetry therefore rejects externally supplied databases, alternative calendar settings, Lab or Restore fixture paths and attestation overrides before pytest and again after a successful invocation. It reports only variable names. Dedicated global-slot, native-group and Saved v2 acceptance retain their explicit settings.

The five conditional platform cases are a separate set of IDs. They must remain selected. Only the Windows junction setup and four bounded-tmpfs calls may skip with their matching source, phase and reason. A real passing execution is welcome when supported. A skip supplies no positive junction or disk-full proof. Linux symlink support is expected. No generic permission-error exemption was added.

## Rerunning failed jobs

A partial rerun is suitable when the event base and head are still current and the failure was transient. In the original Actions run choose **Re-run failed jobs**. The aggregate first requires successful preflight, focused and matrix job results. For each label, it checks the newest downloaded attempt within that run. Earlier successes may count only after full proof validation. The collection, each shard and the current checkout must describe the same merge and locked environment. The aggregate never falls back from an invalid newest attempt to an older passing one.

| Situation | Action |
| --- | --- |
| One shard failed, the event pair is current, the same image is available | Retry failed jobs in that run. Check the repaired shard and the identity of every retained artifact. |
| Only the aggregate failed transiently | The same valid collection and shards may be checked again. |
| Missing prior artifacts, changed image, expired evidence or a transfer integrity warning | Require a fresh complete run. Review any persistent discrepancy before accepting the result. |
| Head or base moved | Obtain a current pull-request event on the intended pair. Repeating the stale event cannot certify the new checkout. |

[Retry observations](retries.json) include [run 49135173227](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49135173227). GitHub assigned new job IDs on attempt 2. Earlier successes retained their original start times, while shard 4 and its aggregate ran later. That run predates critical telemetry. In local diagnostics the exact current shell checked a simulated download with all 13 #2192 shards and synthetic schema v2 metadata. Five controls reproduced the original per-case results. All 26 fault scenarios prevented publication. The previous revision passed four controls and blocked all 23 of its fault scenarios.

The pinned download action deduplicates by complete artifact name. Attempt suffixes therefore distinguish the available reports. The action warns on ZIP digest mismatches. The verifier independently checks raw event digests. Local replay does not establish which files the hosted service will expose, nor authenticate an attempt that left no visible artifact. Inspect transfer warnings and the final run before using a partial retry.

## Reviewed roster and limits

The sorted roster comes from [#2192 run 49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552), attempt 1. Its ordered collection also matched the local base byte for byte. The verifier checks the roster SHA-256 after newline normalization. Any missing ID appears in the diff, even when another test preserves the total count and both collection and execution agree on the replacement.

Additional cases enter the exact same-run checks immediately. Cross-run protection of later additions starts when they are explicitly included in a reviewed roster. There is no auto-refresh. When intentionally renaming or retiring a case, review the old and new assertions, negative paths, runtime, fixtures, and independent gate role in the ordinary PR. Update the roster, source provenance and pin together, and reconcile the named checks and minimum where applicable. A retained ID alone does not establish semantic equivalence. Repository-controlled hashes detect drift and damage. They cannot authenticate a deliberately coordinated rewrite of checks and evidence.

### Nested country-rating inputs

The 5,159 collected IDs include three parents in [the country-rating tests](../../../../tests/domain/test_country_rating_history.py). Together they emitted 17 passing `unittest` subtests in every archived run. The test file and six checked production files had identical Git blobs across all six checkouts and this candidate. Archived events record the parent and status. An independent local hook captured the exact inputs on locked pytest.

| Protected input | Required examples |
| --- | --- |
| Invalid precision, domain and type | 0, 10.1, 7.41, boolean true, the string 7.4, NaN and infinity |
| Interpolation, anchors and boundary fallback | 1954, 1990, 1991, 1992, 1995, 1999, 2000 and 2050 |
| Builder round-trip and unchanged base | `fifa_earth` and `atp_earth` |

[Nested evidence](nested.json) shows why parent IDs alone were insufficient. In the previous revision, removing one nested report and recomputing the event digest preserved a passing parent. In two private checkouts, replacing boolean true with −5 retained the same parent and seven passing negative cases. The previous verifier accepted it. The current verifier rejected the missing boolean input. A third checkout reordered the original inputs and added −5. All eight subtests passed and the verifier accepted the superset. None of those test edits entered this branch.

Strict telemetry now publishes a parameter/value label only when it matches the reviewed list for its own parent. Other values stay private. Every reviewed input must appear once under its parent. Reordering and new passing inputs are welcome. New cases receive cross-run protection when added to the reviewed list. The overall result remains three parent tests. The 17 nested reports do not inflate the pytest count or add their time twice. Independent review exercised 172 event variants, accepting 35 controls and rejecting 137 invalid traces.

## Scope, exceptions and cost

The critical matrix now covers backend inputs including `tools/**`, workflow and lock files, pytest configuration, `.gitignore`, all engine configuration, the shell browser smoke source and `web/package-lock.json`. Critical tests import the browser bootstrap helper, inspect the large-cohort script, read workflow contracts and consume Earth data beyond the seed-progress module. Three audit scripts have direct critical consumers in the combined tool collection. Unknown paths expand coverage. Ordinary docs and standalone frontend changes retain their existing route.

Independent review examined 573 critical modules and 1,386 potentially reachable source files, including fixture dependencies. Remaining references outside the matrix were checked for imports, literal assertions, and manual-only uses. Dynamic reachability remains a limitation. The seven explicit browser script exceptions are checked in [scope tests](../../../../tests/tools/test_fast_ci_scope.py) against their workflow paths, manual trigger and invocation.

| Script under `scripts/` | Dedicated workflow under `.github/workflows/` |
| --- | --- |
| `full_simulation_boundary_targets_browser.py` | `prealpha-full-simulation-boundary-targets-browser.yml` |
| `saved_player_replay_browser_checks.py`, `saved_tour_calendar_browser_checks.py` | `prealpha-saved-player-replay-browser.yml` through the replay entrypoint |
| `edition_entry_timing_browser.py` | `edition-entry-timing.yml` |
| `player_career_browser_acceptance.py`, `season_archive_browser_acceptance.py`, `follow_alerts_browser_acceptance.py` | `claude-native-readers-acceptance.yml` |

**Follow-up for the browser owner.** `scripts/admin_world_country_checks.py` is imported by `admin_large_cohort_browser.py`. The existing large-cohort workflow lacks a direct helper trigger. The candidate routes the helper to Fast CI. A real browser execution remains separate evidence.

**Separate frontend research.** A Viewer QA document change must reach both `ViewerPhase1FinalReleaseGuard.test.ts` and `viewerVisualQaDoc.test.ts`. The baseline 14-file frontend command does not cover those readers. This backend candidate does not implement a frontend graph or give credit to an earlier Vitest run.

### Offline projection

[Scope data](scope.json) compares the two policies on first-parent merge diffs. The inputs are a historical sample. They cannot predict future PR mix, retries or actual billing. The replay used the repository web installation of picomatch 4.0.4 with a separate simple-glob check. The pinned action source declares 2.3.1. The #2192 API count and all nine filter flags matched its actual changes job.

| Window | Diffs | Base matrices | Candidate matrices | Lost | Explicit Earth checks before / after |
| --- | ---: | ---: | ---: | ---: | ---: |
| #1212 through #2192 | 611 | 329 | 451 | 0 | 84 / 92 |
| #1827 through #2192 | 118 | 79 | 81 | 0 | 0 / 0 |
| #2158 through #2192 | 6 | 5 | 5 | 0 | 0 / 0 |

In the longer window, 84 additions came from previously focused Earth changes. The two recent additions were [#1922](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47887670058) and [#2019](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47504968611). GitHub recorded a skipped backend job for each. Applying the #2192 backend job total to those two additions gives a **gross estimate of 407.17 extra runner-minutes across 118 diffs**. The first hosted run above cannot isolate the incremental cost of these scope changes.

[Earth-only #1302](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/37641314068/job/112860831647) ran the dedicated module with 397 passes in 11.60 pytest seconds and skipped the critical invocation. The candidate preserves that explicit preflight and also runs the full matrix on Earth changes. This repeats the 397 cases for early feedback. Their summed phases inside six recent matrices were 9.787–15.196 seconds. Investigate sharing only after proving the independent early failure role, entire input and selected IDs are preserved.

## Evidence and reproduction

[Archived replay](archives.json) covers all 13 shards in each of six runs. For each run, read only `summary.json` and `events.jsonl` from the collection and shard ZIPs into corresponding attempt-named temporary directories. The Python `verify(directory, run_id_as_string, pr_head, list(range(13)))` interface accepts historical schema v1 for offline analysis. Serialize the result with `json.dumps(result, sort_keys=True, separators=(",", ":")).encode()` and compare against the original `results.json`. All six matched byte for byte. Direct event checks found exactly the same five conditional skip IDs and phases, 17 passing nested reports and zero split modules in every matrix. Schema v1 lacks the skip reasons. Live verification requires schema v2 and the current Git proof.

| PR | Fast CI run | Passed | Skipped | Missing from #2192 | Additional IDs |
| --- | --- | ---: | ---: | ---: | ---: |
| #2190 | [49327686198](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49327686198) | 5,111 | 5 | 43 | 0 |
| #2189 | [49352475009](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49352475009) | 5,390 | 5 | 0 | 236 |
| #2192 | [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) | 5,154 | 5 | 0 | 0 |
| #2193 | [49399212682](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399212682) | 5,154 | 5 | 0 | 0 |
| #2194 | [49400903818](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49400903818) | 5,390 | 5 | 0 | 236 |
| #2195 | [49401722908](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49401722908) | 5,156 | 5 | 0 | 2 |

The older #2190 collection predates 43 reviewed IDs. Its original results remain reproducible through the archive interface. The same collection submitted to the current roster check would fail. Each of the other five collections includes every reviewed ID. This is a set comparison only. Hosted schema v1 lacks the identity fields required to certify a current PR.

For #2192 the workflow elapsed time was 1,513 seconds. Shard jobs summed to 12,000 seconds and their creation-to-start intervals to 1,702 seconds. Shard pytest processes summed to 11,664.204 seconds, including 397.184 seconds of collection. The 12,215-second backend total includes both preflights and the gate. Queue and provisioning intervals are separate from runner duration. Billing was unavailable.

[Local evidence](local.json) records the exact source pins, process checks and limits. [Fault probes](faults.json) distinguish the original verifier, controlled synthetic events and independent review. No fabricated test outcome is offered as product evidence. Linux usage records cumulative user and system CPU seconds, peak RSS in KiB and block I/O counters for the process and waited children separately. Do not sum RSS peaks or infer physical bytes from the counters. Process elapsed includes plugin work. Contended local timings are unsuitable as hosted speed comparisons.

### Earlier pilot checks

Six strict collection probes, including the original evidence pilot, matched all 5,159 base IDs in order, byte for byte. The pilot checkout `5bbbbb46ab477ee974d20836f57fc4b827222020` was built with two parents in a disposable repository. Its tree was `01bbe2816471498e93145e244a09925950a68288`. All 13 partitions were nonempty. The focused preflight passed 243 cases and the separate wiring checks passed 6. These are checks of the test infrastructure. Executing all critical cases on the hosted candidate remains pending.

A lower-priority probe at `3186be485` had three setup errors when the local HTTP server missed its 10-second startup deadline. Two other cases skipped. Repeats on the two intermediate backend commits kept every deadline, used the production HTTP/SQLite setup and each observed exactly the five expected platform skips. The first eight-ID probe on the pilot code was interrupted to reserve CPU capacity for a concurrent W52 HTTP control. It receives no credit. A fresh process repeated the whole probe, with three passing parents, 17 passing nested reports and the same five conditional skips. The first collection was also discarded. A clean process repeated the full audit at ordinary priority. Strict verification checked all five IDs, skip sources, reasons and phases. Checkout, locked environment and runtime matched the separate collection. Disk-full and junction behavior still need capable hosts.

An isolated combination with the scheduler code at `81f4fb8210fb5435fc6655144fe333dd4916b2f1` and evidence at `c827548a1d7ebf9b60070289402df972a00acf34` passed 46 focused checks. Raw schema v1 replay and retained-sample replay reproduced the exact checked-in module samples, scenarios and weights. These are historical forecast inputs only. The independently recorded scheduler-only collection also passed roster admission with 5,213 IDs. All 54 additions were expected and the original 5,159 kept their order.

The actual freshness shell ran locally with read-only `gh api` calls against open [Draft #2195](https://github.com/Jasmetk0/squash-tour-beta/pull/2195) at 23:37 UTC on 14 December 2026. Its live head and base passed. A substituted head and stale base both failed. The preview commit reported the pair in the expected order.

[Witness microbenchmark](witness-cost.json) alternated the roster check with its predecessor in six fresh-process pairs over the same 5,159 IDs. Median CPU time per admission rose from 0.023 to 6.817 ms. Median elapsed time rose from 0.032 to 331.376 ms on the shared, low-priority CPU. Peak process RSS ranged from 16,680 to 16,688 KiB before the check and from 18,888 to 18,928 KiB with it. These figures isolate one verification step and cannot establish a full CI time change.

[Git index microbenchmark](index-cost.json) compared the two versions of `checked_inputs` on the same clean 16,999-file tree. Six alternating pairs gave a median increase of 33.659 ms of CPU per call, ranging from −7.313 to +84.479 ms. The median paired elapsed increase was 602.201 ms under contention. Median peak process RSS rose from 25,812 to 30,552 KiB. Strict telemetry checks inputs before pytest and again after a successful invocation. These measurements include waited Git children for CPU time only.

The earlier pilot passed Ruff 0.16.10 including a separate complexity check. The current candidate passed Ruff and actionlint 1.7.12 on both changed workflows. Hosted CodeScene still needs verification. Version 1.7.9 rejected the step alias. ShellCheck and Pyflakes were unavailable. Use the existing locked Python environment, which includes PyYAML 6.0.3, for the focused policy checks.

~~~sh
PYTHONPATH=src:. GITHUB_EVENT_NAME=critical_partition_acceptance python -m pytest -q -o addopts= \
  tests/tools/test_fast_ci_checkout.py tests/tools/test_fast_ci_evidence.py tests/tools/test_fast_ci_scope.py \
  tests/tools/test_selector_collection.py tests/tools/test_pytest_telemetry.py \
  tests/tools/test_verify_critical_matrix.py tests/tools/test_run_pr_critical_shard.py \
  tests/tools/test_fast_ci_preflight_wiring.py tests/application/test_ci_acceptance_phase_policy.py
~~~

For an offline roster comparison, write the audit outside the repository.

~~~sh
audit=$(mktemp -d)
PYTHONPATH=src python tools/run_pr_critical_shard.py --audit --telemetry-dir "$audit"
python - "$audit" <<'PY'
import json
import sys
from pathlib import Path
from tools.verify_critical_matrix import check_collection

events = (Path(sys.argv[1]) / "events.jsonl").read_bytes()
ids = json.loads(events)["node_ids"]
assert len(ids) == len(set(ids))
check_collection(set(ids))
PY
~~~

Hosted Fast CI on the final head, runner token permissions, artifact transfer and any applicable Ready/manual acceptance still require verification. This slice changes no Full Test Suite dispatch, release approval, data-rights clearance, dependency version or product behavior. Draft skips remain non-passes.
