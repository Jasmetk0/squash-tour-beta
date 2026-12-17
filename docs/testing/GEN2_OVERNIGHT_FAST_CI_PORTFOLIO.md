# Overnight: native Portfolio acceptance in Fast CI

This isolated local slice is based on the verified Phase 10K product
`f1d8d0ddd93d78e94165dc10e550dd9e68b1b59d`. It carries the two earlier
#2257 reconciliation commits from
[`52bd955e4eeb10d16993210af2cdec0d6da46685`](https://github.com/Jasmetk0/squash-tour-beta/commit/52bd955e4eeb10d16993210af2cdec0d6da46685)
onto that product tree. The owner tip remains
`f21a233338a613a0487f24126363b9198e2c446b`. This is not a wholesale import
of its older runtime, workflows, or proof artefacts.

## Concrete integration blocker closed locally

The Fast CI adoption checklist requires a verified sentinel for the new
runtime. The pinned product has real Gen II Portfolio endpoint tests, but
those two journeys previously had no `pr_critical` marker. The existing
planner selects that marker, so a valid selection and aggregate could omit
both of these verified paths. Select exactly two existing cases:

- `test_portfolio_real_multi_edition_public_notice_decisions_and_play`
  verifies provisional Entry, immutable Saved notices, both owned Editions
  actually playing, qualification and live ranking, cold reopen, independent
  replay, and the unchanged ordinary v1 decision path.
- `test_concrete_same_venue_collision_keeps_both_draws_and_blocks_actual_slot`
  verifies the opt-in rule: independently signed Main cutoff and Final
  Commitment evidence, preserved Draws, actual same-slot overlap refused,
  clean Save, cold reopen and independent replay.

Both run on small generated careers through actual loopback HTTP and
SQLite. Do not select Chromium, private/reference FAX, the full W52
benchmarks, or all Portfolio integration cases merely to add these two
sentinels. Both full node IDs are named in the current aggregate validator.
A same-count unrelated replacement or an unplanned skip of either sentinel
is rejected locally. The immutable earlier witness remains exactly
**5,159 distinct IDs**, SHA-256
`926a45598faf755de68125b8712007c3751fb0338d681767634ebd5041c621f5`.
The inherited preview's `5,169` prose in its last paragraph was a typo;
the JSON witness, digest and validator minimum are untouched.

## Verification and boundaries

The actual locked-Python local planner in audit mode collected **5,798
selected cases**, including both exact sentinel IDs and all 5,159 historic
IDs, with 13 nonempty partitions (`[2,278,438,318,657,371,466,492,508,868,450,595,355]`).
The collection took 58.68 s on this Linux run; this is not hosted duration
or total suite execution. The two selected real local cases passed in 78.58 s
(2 passed, 5 deselected). The focused verifier, frontend Git and integration
diagnostic suites passed 192 cases in 11.73 s. Ruff and `git diff --check`
were clean on the changed files. Neither sentinel became an allowed skip.

```bash
PYTHONPATH=src:. python tools/run_pr_critical_shard.py --audit --telemetry-dir /tmp/portfolio-collection
PYTHONPATH=src:. python -m pytest -m pr_critical tests/api/test_gen2_native_entry_portfolio.py
PYTHONPATH=src:. python -m pytest tests/tools/test_fast_ci_evidence.py \
  tests/tools/test_owner_ref_integration_preview.py tests/application/test_fast_ci_frontend_git.py
```

The previous #2257 live workflow reconciliation problems (nine textual
conflicts at the pinned product/owner pair, and real hosted runner-image
equivalence) were deliberately not overwritten. The later exact-tree
protected-base/owner review, separately authorized hosted checklist,
browser/release scope and required-check decision still stand. This slice
does not edit a workflow, authenticate synthetic evidence as hosted, start
GitHub Actions, merge, or alter branch protection.
