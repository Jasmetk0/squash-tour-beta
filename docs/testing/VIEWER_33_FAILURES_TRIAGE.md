# Viewer frontend: triage of the 33 failures

At exact `c2bd04aa3060d1448b42970ea63da565394fe70d` under Node 20.20.2,
the full Vitest baseline reproduced **4,145 passed, 33 failed, no skips**.
Comparing `web/` with `buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68`
showed only the CI selector and an already fixed Admin Diagnostics test.
That makes the failing Viewer sources shared with that base; it does not
make the product behavior right or the assertions obsolete by default.

## App scenarios (25)

| Failed scenario(s) | Count | Classification and retained proof |
| --- | ---: | --- |
| MSA Home active-run status, no duplicate nav | 1 | Fixture/async: provide correct independent legacy and Product Run identities, wait for the checked Saved summary, retain route uniqueness |
| Run Browser active run | 1 | Stale accessible label; still verify active Run |
| Navbar query submission and empty submission | 2 | Stale locator; scope to the results panel, keep canonical URL and no fabricated results |
| Rivalries/H2H subroutes | 1 | Old placeholder; verify explicit selected-publication H2H and preserve conservative non-authoritative globals |
| Predictor without Run and missing-player route | 2 | Copy/fixture and wrong negative matcher; verify real no-data/failure state, no invented numeric result and coherent links |
| Predictor discovery and affirmative numerical comparison | 2 | **Unresolved product/contract mismatch**. Legacy active-run input and non-public detailed fields cannot be promoted to Master-approved Public data merely by mocking them. Both cases remain red, unchanged. See [boundary handoff](VIEWER_PUBLIC_COMPARISON_BOUNDARY.md). |
| Search players, countries, tournament links, empty/no-match | 4 | Source fixtures and old DOM; model verified Saved players/countries/calendar and optional history, assert no ambiguous unqualified week link or raw payload |
| Viewer Home real summary | 1 | Invalid fixture totals and W61 ordinal; keep source-bound counts and safe links |
| Current Week exact-event and empty-event states | 2 | Foreign/default branch fixture and stale copy; preserve exact selected week and verified empty state |
| Stats/Records without and with active Run | 2 | Deferred route assertions superseded by Saved title/tournament/country projections; assert actual sources and preserve still-deferred routes |
| Malformed public player identities | 1 | Stale assumption: a malformed draft is unavailable; assert no unverified name/link |
| Rankings without and with active Run | 2 | No. 1 moved from a placeholder to actual publication; cover lazy detail and no guessed leader |
| Players directories without and with active Run | 2 | Saved fixture and stale placeholders; assert all directory routes, Active/Retired boundaries and no private fallback |
| Country directories without and with active Run | 2 | All/Hosting use separate scoped Saved projections; remaining deferred routes keep their boundaries |

These repairs were checked against Master §§2.2, 2.5, 6.3, 7.2, 23.6–23.7,
31.17 and 31.41; fixtures neither decide the open reveal UX nor certify a
release. The App files now contain four additional focused scenarios rather
than an omission or selector exception.

## Static source guards (8)

| File / original failures | Count | Classification and retained proof |
| --- | ---: | --- |
| PlayerCountryRouteSourceGuard | 1 | Local paging/filter/retry is not mutation; keep reader allowlist and blocked network controls |
| ViewerRunScopedModuleFinalGuard | 1 | Distinguish the pure helper dependencies from imported scoped production pages |
| ViewerShellNavigationSourceGuard | 2 | Comments are not user-facing copy; local URL parameter removal is not an API operation |
| ViewerTopLevelRouteSourceGuard | 3 | Distinguish browser-local controls from backend actions and exact approved pure ranking imports from run-scoped pages |
| ViewerDeferredCanonicalSourceGuard | 1 | Published Tour wrappers delegate identity checking to the rendered leaf; test the precise delegation/leaf boundary |

The guard additions include 19 runnable negative/positive controls.
They reject opaque dynamic imports, API client re-exports, opaque or
network form behavior, context-shadowed deletes and unknown readers.
A static guard is not a substitute for browser/API acceptance or Saved
provenance. No skipped test, removed route guard or product patch is part
of the CI candidate.
