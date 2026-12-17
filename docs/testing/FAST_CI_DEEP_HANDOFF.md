# Test Suite 2.2 Deep Development handoff

The integration candidate is an isolated review branch. It does not update
`buuk`, change branch protection, merge any PR or authorize a hosted run.

## Exact independent workstreams

| Work | Pinned evidence | Boundary |
| --- | --- | --- |
| Public Saved Viewer | [`da8c777a`](https://github.com/Jasmetk0/squash-tour-beta/commit/da8c777a5cde07b7715fbe940df4ffab1fadc79c), tree `e2131f84f9ee0210c4c7016b22d26a8ac4eb1174` | Read-only product/API only; no workflow changes. Full Node 20.20.2 suite 4,232/4,232 and web build green. Historical roster absent is not replaced with the latest roster; master-approved public data only. |
| Initial browser proof candidate | [`4a47e75d`](https://github.com/Jasmetk0/squash-tour-beta/commit/4a47e75d3f003c8791f85039208c2feaab1a1029) | Isolated CI-only snapshot. The consolidated version additionally verifies live archive metadata (ID/digest/run/attempt/head/size/expiry). Neither has newly run on Actions. |
| Native Gen II slot contract | [`5fce044a`](https://github.com/Jasmetk0/squash-tour-beta/commit/5fce044a065ba3b538cd6bebcce24bcce1c7914b), direct child of #2261 `c2b20fa8` | Test/docs only; 11 targeted passes, 90.34 s; batch versus reverse slots through actual cold journal recovery and Save; independent audits. No stock career in the generated L5 fixture. |
| Native Restore investigation | [`a2688017`](https://github.com/Jasmetk0/squash-tour-beta/commit/a2688017d350658e180a998a4f89552b7fd1428b), child of the green Gen II test branch | Opt-in red witness, not default coverage: both signed histories independently audit; re-signing changes weekly development input and one actual attribute after otherwise equivalent sporting continuation. Exact signed replay is not shown broken. No runtime fix or retired Gen I coverage. |

## Staging decisions

* Keep the Viewer scope small: comparisons render verified public profile
  identity/status/age only; the dedicated endpoint binds the exact Saved
  revision before emitting the redacted roster. Retain the selected calendar
  context. The candidate does not certify unrelated old directory/profile
  readers or arbitrary historical season-index mapping across compatibility
  snapshots. Do not blanket-update legacy Reveal semantics.
* Keep all existing required protection and separate product/browser lanes.
  The candidate does not trigger browser jobs internally. For independent
  owners that finish after short Fast CI, confirm the owner result on the
  same merge and use candidate Final-only rerun as an explicit hosted
  acceptance scenario. Fork metadata, partial reruns, owner archive
  retention and Jobs API rendering of the proof step still need real
  hosted verification. [Detailed acceptance matrix](FAST_CI_FINAL_ADOPTION.md).
* Preserve strict hosted image matching. One earlier same-image runner probe
  on Ubuntu `20261129.15.1` qualified neither cross-image compatibility nor
  a pinned runtime switch. [Runtime qualification plan](FAST_CI_USERLAND_QUALIFICATION.md).
* No Gen I test is retired by adding a native sentinel. Retain shared
  deterministic rules, crash recovery, exact migration, compatible reads and
  fallback contracts until supported product paths are explicitly decided.
  Before changing weekly-development RNG, decide if restored equivalent
  sporting state should preserve the old draw even when the new signed
  receipt surface differs. Keep old policy replay and integrity verification.

## Next approved evidence, not an instruction to dispatch

Pin the reviewed product/CI tree and stable target base first. Separately
approve small representative scope cases (docs, frontend, configured browser
owner with a real exact merge and wrong/expired evidence handling, Final-only
retry, cancellation) before one final mixed full-matrix proof. Use the
unpartitioned selection/witness proof on the final merge and retain existing
independent release/browser gates. No automatically repeated runner-lottery
or expensive full matrix for an intermediate commit.
