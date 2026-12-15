# Viewer guard qualification

## Grouping repeated source edits

On `4a510026db3d2f8dd72e1ae3fd6ed11b57bcb7fa`, [CodeScene](https://github.com/Jasmetk0/squash-tour-beta/pull/2227/checks?check_run_id=152275079376) passed and [SonarCloud](https://github.com/Jasmetk0/squash-tour-beta/pull/2227/checks?check_run_id=152275602068) reported 3.2% duplication on new code against a 3% limit. [Local comparison and replay](grouping.json) cover the next test pin `6478451d46bcb3ab05e6059edb8e37be254ee66b`.

The ten edited TypeScript files contained one repeated pattern when string values were normalized. The original mutation list at lines 55–96 of `web/src/test/viewerSource.test.ts` stored a guard key alongside the title and both edit strings in every row, then resolved the guard by name. The largest nonoverlapping pair spanned 180 tokens on each side. Reusing the positive checks directly now keeps the source and inspector together. Consecutive edits for the same check share that reference. Three repeated anchors have one definition each. The same local comparison found no remaining pair of at least 100 tokens across ten or more lines. A new SonarCloud result is needed for the actual percentage and gate status.

A second local scan compared the ten files with 875 other TypeScript and TSX files under `web/src`. This comparison includes overlapping windows and checks Git added lines. One group intersected new lines [before grouping](4a510026-normalized.json). None did [after grouping](6478451d-normalized.json). Four pre-existing groups were identical on both pins. Both scans are local estimates.

Independent Python and TypeScript comparisons recovered exactly the same 37 ordered edit tuples, including their 12 distinct guard keys. All 101 clean cases and the focused compiler check passed again. In disposable copies the seven simultaneous TSX faults still caused eight assertion failures. The extra method check detected the Countries POST and the interrupted setup still restored fetch. All three fault commands exited 1 as expected. Use the commands under [Local reproduction](#local-reproduction) at the new pin with the updated interruption hashes in `grouping.json`. The earlier results remain attributed to their original test commits.

## Initial qualification

The [CodeScene refactor and replay](quality.md) document the intermediate test pin in PR #2227. The evidence below describes the initial qualification.

The five affected Viewer suites keep all 30 original cases, in the same files and order. The candidate adds 67 focused checks. Only test files and evidence change. The scope is the frontend source contract and the client request boundary. No backend, browser, release or billing result is inferred.

| Evidence | Exact identity |
| --- | --- |
| Integration baseline | `642e209574408af660c8c44713e6e6133812aad9` |
| Earlier combined frontend checkout | `447e47646e4e479c71e36cedf6ec430a8d599cd9` |
| Qualified test code | `74924e2a2683c0dd84041a75d39561d572825800` |
| Original case list SHA-256 | `3d2817bc6553446bb8cebda22c78c9d81cf7f4cd49f3ed8c0681d4da19911d00` |

The earlier local full frontend run had 4,162 passes and 13 failures. Eight Viewer failures reproduced on the integration baseline. The other five were in AdminDiagnosticsPage, outside this patch. The combined checkout changed two other frontend test files. [The prior run record](origin.json) includes the exact checkout and 143 passing cases in ten related files as context only.

## What changed in production before this repair

The [manual Viewer QA](../../../viewer_phase_1_manual_qa.md) calls for locally navigable search and selection controls. The [Saved player directory](../../../VIEWER_SAVED_PLAYER_DIRECTORY.md), [canonical Home](../../../VIEWER_CANONICAL_HOME_V1.md) and [deferred reader contract](../../../VIEWER_DEFERRED_CANONICAL_SOURCES_V1.md) explain which public inputs can be used. [Source history and counts](sources.json) identify the actual implementations at the baseline.

| Original failing checks | Cause and retained obligation |
| --- | --- |
| Player and country route, completed run-scoped modules | The real roster now offers local page jumps, filters and read retries. Check each control by owner, handler, arguments and label. The four other completed modules retain the blanket control ban. |
| Shell navigation labels | The Ctrl+K explanatory comment mentions Admin. Only that exact syntax comment is omitted from the label scan. Destination checks still see the original text. Visible mutation labels are checked even in files with local selection copy. |
| Shell write calls | Verify the two browser and eight roster query deletions inside six complete local URL edit blocks. The guard rejects local constructor shadowing. Only the reviewed member tokens are removed for the original pattern check. |
| Top-level and deferred controls | Review 106 button sites in twelve files and two local forms. Check submit prevention, click handlers, labels, owner, GET imports and local handler calls. An unreviewed file still rejects buttons. |
| Deferred and top-level import isolation | Home uses one ranking validator. Published No. 1 history uses two shared modules. Check exact import paths, named bindings, call arguments and direct helper dependencies. Keep the run-page and other scoped-module bans. |
| Product Run identity | Follow Tour to Archive and Match Center. Check the Product Run, saved Viewer Branch, enabled conditions, cache keys, Saved readers and result child props. Check the live Ranking and Stats dispatch branches, their shared fallbacks and published children. Keep the shared hook's canonical reader requirements and legacy exclusions. |

The new helper uses the existing TypeScript dev dependency. The Vite glob covers all 20 non-test deferred TSX sources. The parser receives canonical paths and the collected filenames must round-trip to the complete Vite key list. Each module parses fixed source inputs once where multiple tests inspect them. Production code and dependencies are unchanged.

## Evidence and negative controls

[Cases](cases.json) compare the original 30 by relative path, one-based ordinal and full name. [Independent review](independent.json) accounts for all 42 original static raw imports and five new ones, the complete deferred glob and the approved client names.

- The clean baseline had 22 passes and eight failures. The clean candidate passed all 30. The separate ViewerPhase1FinalReleaseGuard reads three edited test sources directly. All four of its checks passed on the same pin.
- [Fault evidence](faults.json) records seven simultaneous bad edits to disposable copies of the actual TSX files, including an Admin label, a native POST form, a client delete, an unapproved retry, two unsafe ranking changes and an unguarded Archive query. The original suites received these files through their existing raw imports. On the candidate the same eight affected cases failed for the relevant assertions. The remaining 22 passed. The original baseline already failed on clean input, so its red replay earns no fault-detection credit.
- The added suite checks 15 clean controls, 37 targeted in-memory source changes and four navigation, syntax and scope boundaries. Each mutation requires one exact anchor and an assertion failure. Missing or malformed inputs cannot count as a detected mutation.
- The same suite maps the approved bindings to eight real client readers. Only `fetch` is intercepted. One check matches the set of approved bindings. Eight more require a single request with the expected URL, method GET and no body for each reader. An isolated switch of the Countries reader to POST passed the older URL-only test on both pins. The added method check rejected it.
- Two more checks require cleanup after response construction fails and after a real client rejects a response. On the first transport pin `07297eaa3e21cc9da3b40d5671586b02d8ad6306`, an invalid Response status 199 raised the intended RangeError and the next isolated test also failed because the fetch spy leaked. On the qualified pin the injected RangeError still fails its own test, while the following test observes the original fetch. Both intentionally failing processes exited 1.

## Local reproduction

Use the committed lock in a disposable checkout. The measured environment used Node 20.20.2, npm 10.8.2, Vitest 4.1.12 and TypeScript 5.9.3. The installed dependency tree was reused with private Vite caches and the default test API origin. The transport tests assume the default API origin used by the existing client suite. They make no network request. From `web/`, run the original and new suites separately.

```sh
CI=true npm run test -- --maxWorkers=1 --no-cache --no-passWithNoTests \
  src/pages/viewer/PlayerCountryRouteSourceGuard.test.ts \
  src/pages/viewer/ViewerRunScopedModuleFinalGuard.test.ts \
  src/pages/viewer/ViewerShellNavigationSourceGuard.test.ts \
  src/pages/viewer/ViewerTopLevelRouteSourceGuard.test.ts \
  src/pages/viewer/deferred/ViewerDeferredCanonicalSourceGuard.test.ts

CI=true npm run test -- --maxWorkers=1 --no-cache --no-passWithNoTests src/test/viewerSource.test.ts
CI=true npm run test -- --maxWorkers=1 --no-cache --no-passWithNoTests src/pages/viewer/ViewerPhase1FinalReleaseGuard.test.ts
```

For the focused TypeScript check, create a temporary project alongside a link to the installed web dependencies. Extend the absolute path to `web/tsconfig.json`, set `include` to an empty array and set `files` to the absolute paths of the ten source files in [the run record](runs.json) plus `web/src/test/setup.ts`. Use the installed compiler from the project lock. Run `tsc --pretty false --noEmit --extendedDiagnostics -p <temporary-project>` from `web/`.

To reproduce the paired faults, extract fresh copies of `web/src`, the web manifests, tsconfig, Vite config and index file by exact Git commit. Verify each source SHA-256 before replacing its unique anchor in the private copy and check the resulting hash. For the seven TSX edits use the first command. For the separate transport edit use only the filtered client contract case and the new GET case identified in [runs](runs.json). These use a mocked HTTP boundary. For the setup interruption, use the indicated constructor edit and append the identity probe from the fault record. Counts under a title filter exclude unrelated cases. Discard each private copy after the run.

| Local command | Observed | Wall s | CPU s | Max RSS KiB |
| --- | --- | ---: | ---: | ---: |
| Original suites, baseline | 22 passed, 8 failed | 238.627 | 9.387 | 129,032 |
| Original suites, candidate | 30 passed | 310.389 | 14.774 | 184,740 |
| Additional controls | 67 passed | 111.732 | 5.796 | 186,392 |
| Direct downstream guard | 4 passed | 50.238 | 2.342 | 123,064 |
| Focused TypeScript check | Passed | 137.715 | 9.417 | 261,804 |
| Baseline with seven edits | 22 passed, 8 failed | 219.661 | 9.399 | 184,880 |
| Candidate with seven edits | 22 passed, 8 failed | 297.667 | 14.256 | 190,264 |
| POST injected, old URL check | 1 passed | 69.255 | 3.561 | 173,184 |
| POST injected, URL and method | 1 passed, 1 failed | 128.373 | 6.261 | 222,848 |
| Interrupted setup, first pin | 2 failed | 99.990 | 4.669 | 212,316 |
| Interrupted setup, candidate | 1 passed, 1 failed | 96.511 | 4.700 | 185,068 |

The Vitest elapsed times include npm startup and reporter overhead on a contended CPU 3 at nice +13. The test timeout stayed at its default. CPU seconds and I/O counters cover child process deltas. Max RSS is a process high-water mark. This is a correctness repair. The compiler and negative checks add work. There is no claimed runner-minute saving.

## Review boundaries

An initial local draft timed out on one aggregate check. A second draft exposed TypeScript normalizing Vite keys and looking up the shared hook on a dispatcher. Its empty deferred iteration could have produced a false pass if checked alone. The final candidate checks the complete filename set, rejects noncanonical aliases and verifies the real receiving functions. The earlier trials are recorded separately in [runs](runs.json).

These are static guards plus narrow HTTP client contracts. They cannot prove arbitrary indirect side effects or the correctness of a backing API. New controls, label changes and query refactors require explicit review of the relevant expectations. Keep the behavioral, integration and [release checks](../../../PRE_ALPHA_TEST_POLICY.md) independent. The [product release gate](../../../PRODUCT_RELEASE_COMPLIANCE_GATE.md) still applies. No new distribution, third-party dependency, asset or runtime feature is introduced. Reverting both test commits in reverse order restores the previous checks and their known baseline failures.
