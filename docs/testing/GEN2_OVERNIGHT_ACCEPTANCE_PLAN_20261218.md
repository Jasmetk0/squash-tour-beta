# Overnight Generation II: exact local acceptance and dependency boundaries

Use a fresh disposable Linux checkout of the exact candidate (record SHA
and tree). Do not start a hosted workflow or change branch protection for
this plan. Use the repository lockfiles and the already reviewed local
Chromium; test against generated data only. Ordinary Merge stays with
the owner/coordinator. This is a staged local acceptance plan, not a
claim that the pre-alpha or a production rollout is approved.

## One combined product tree

The earlier full web proof was 429 files / 4,323 cases on `c8f2bfc3`;
subsequent deltas include more cases, so those counts cannot be reused
as final-head acceptance. The initial combined checkpoint
[`e30cea93`][combined] has 54 focused controls including shared bracket
and field paths and separate exact live witnesses. The remaining small
combined proof mixes ordinary and non-default paths once:

```bash
export PYTHONPATH=src:.
export PYTHONDONTWRITEBYTECODE=1
# Install only through the fixed versions/lock before the checks.
(cd web && npm run build)
(cd web && ./node_modules/.bin/vitest run --maxWorkers=1 \
  src/pages/gen2/ManagedTourCareer.test.tsx \
  src/pages/gen2/ManagedViewerEntries.test.tsx \
  src/api/gen2ManagedAutoEntry.test.ts)
# Set CHROME_BIN explicitly to the trusted local Chromium if needed.
SQUASH_MANAGED_BROWSER=1 python -m pytest -ra \
  tests/api/test_gen2_native_initial_wild_cards.py \
  tests/api/test_gen2_public_entry_forecast.py \
  tests/api/test_gen2_managed_viewer_entries.py \
  tests/api/test_gen2_managed_opening_status.py::test_real_browser_renders_opening_without_exposing_controls_before_full_read \
  tests/api/test_gen2_managed_viewer_score_guard.py \
  tests/api/test_gen2_managed_runner_underfill.py \
  tests/api/test_gen2_native_qmain_overlap.py
```

Check actual WC/RWC ranking and all native fixture replays; immutable
Saved, Restore and forking authority in the Viewer; correct two-player
score totals and no Health/rally/private fields; exact scope of both
forecast versions; no unauthorized action after a genuine CLI underfill.
Do not interpret the standard Managed Viewer browser fixture as a public
playthrough of custom synthetic WC/RWC, or a mixed WC+forecast Package
fixture. That combined forecast mode explicitly refuses unreviewed facts.

## Keep independent evidence independent

| Track | Validated scope / dependency |
|---|---|
| Product baseline [`f348b743`][core] | Root isolated product and previous exact tests; `buuk@fa4cd02d` and #2261 `c2b20fa8` are ancestors. No claim about protected FAX/W61 or public network Viewer. |
| Local Fast CI [`152287ef`][ci] | Separate reconciliation; owner #2257 is not bundled. Strict local shard/producer integrity proved, real hosted check identity/cancellation/partial-rerun and runner equivalence still gated. |
| Native package decisions | #2258 is owned separately. Synthetic public forecasts and reviewed initial WC/RWC say nothing about historical source clearance, the combined policy or automatic sanctions. |
| Post-Draw evidence [`dc858416`][postdraw] | Exact signed Freeze, detached changed feeder, separate candidate response and scheduler-availability evidence. No active substitution, policy/default or sports log rewrite. |
| Storage [`db992c49`][storage] | Selected #2207 codec partition on exact generated copy; separate owner/conflict scope. No real Drive, Windows, private data or default migration. |
| Season [`5f991c7c`][large], [`03fb0d6f`][twoseason] | Distinct real synthetic automatic trajectories, truthful different populations and workloads. Code/report only; no binary career uploads. |

[combined]: https://github.com/Jasmetk0/squash-tour-beta/commit/e30cea93314543d3a6cadb6b672cda5c3826ed32
[core]: https://github.com/Jasmetk0/squash-tour-beta/commit/f348b74349ed5130f9ac5e6f2fc00cb48d793ae1
[ci]: https://github.com/Jasmetk0/squash-tour-beta/commit/152287ef0cd6e3d03facbd65099ae4bc1d4a3122
[postdraw]: https://github.com/Jasmetk0/squash-tour-beta/commit/dc858416a62f310b2d62f43b40490221f91c6857
[storage]: https://github.com/Jasmetk0/squash-tour-beta/commit/db992c49c194101b06af12a01fd5b9b3a59bc518
[large]: https://github.com/Jasmetk0/squash-tour-beta/commit/5f991c7cad5888e1e6405f3a27796a448fc69745
[twoseason]: https://github.com/Jasmetk0/squash-tour-beta/commit/03fb0d6f6629ccab1c1e80da5af1cc485288e391

## 00:41 Prague — incremental operator and exact read candidate

The next isolated combined source `eb5166dde6d898b5c9cdf65321525b71c8c10767` (tree `6a51563eb99348c5dd4cb29743da1e945bb1fccc`)
adds (1) the authenticated Entry receipt reuse, (2) rejection of incomplete
local pause/stop marker prefixes, and (3) the explicitly optional clean Saved
JSONL progress. They do not change signed authority, command types, the default
runner/reporting policy, or release gating.

**16 focused tests in 39.36 s**, including actual API/SQLite hot and cold runner
witnesses, hard cutoff and underfill, no new Execute after a lost progress
observer, explicit marker parsing, and exact Portfolio read/failure parity.
Ruff and Git diff check are clean. This is a leaf test run, not a replacement
for the previous exact 37 UI/17 backend/Chromium evidence. The verified 1,000
player × two-season workload uses the previous accepted product throughout
(no mid-career code swap).

## 00:44 Prague — combined read-only Viewer continuation

Exact source `964f5bfc77763d84ef309c047285f184760331d1` (tree `6165c83eb9d5c8b2de4d9f78b21ac3a60964870b`) also reuses
the selected authenticated Entry decision when the same Saved Viewer
publication would otherwise fetch it again. No shared or cross-head
receipt cache; other Editions still require their exact receipts. A dense
week no longer strands a bounded ranking-history request: a short-lived,
in-memory opaque continuation resumes fully verified ordering and retains
the original Saved boundary. New Saves do not rebase it; Restore invalidates
an abandoned anchor. A lost or expired receipt offers a safe restart.

**14 focused Python checks (35.13 s)**, including one real signed SQLite/
HTTP fixture exercising new Save, process loss and Restore, plus **40
focused Vitest checks (5.77 s)**. Ruff and diff check passed. The dense
pure fixture checked two adjacent 140-revision weeks and returned only
canonical publications. The actual HTTP child lowers the scan cap in test
only and never replaces an authority check. Production build and browser
acceptance of this exact later source remain separate; not yet claimed.

## 01:00 Prague — exact new Viewer/browser and receipt protections

Exact source `ca5a07671c2706e442a96b705d0388e56beed8bc` (tree `4dfd3c7c84accb9bf3e7290f8c061b523ae8a193`) passed the
locked production tsc/Vite build and **40 scoped Vitest tests** (6.83 s).
One real local Chromium + signed SQLite/HTTP scenario passed in **42.29 s**:
the browser used a dedicated same-origin header (not the URL query), followed
a canonical publication, and recovered from a lost ticket via an explicit
restart. The existing pinned revision/Restore proof still ran, with no browser
writes and no application authority bypass. Vite still emits the stock
3,639.80 kB initial JS chunk (915.51 kB gzip); no browser speedup is claimed.

The separate same-code explicit-resume test set passed four focused checks in
25.60 s, including actual old-code reproduction and the new refusal before
Preview when the operator's private receipt claims a different Saved Week.
The accepted one-season/scale product source remained fixed throughout its
first measured run: no browser or CLI leaf was switched into that workload.
