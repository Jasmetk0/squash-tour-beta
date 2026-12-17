# Avoid repeating covered frontend cases (candidate)

The original full-scope workflow runs the stable 14-file group, the
explicitly selected changed/colocated test files and full Vitest on the same
inputs. The candidate runs the unchanged stable selection alone on narrow
scope. For qualified full scope it collects the union of stable and explicit
case identities with the already-installed pinned Vitest, then runs the full
suite once. It requires the exact multiset of active cases from those targets
to appear as successful completed assertions in the full Vitest report. It
also requires every targeted file, all report outcomes and counts, normal
absolute case paths relative to the checked-out web tree, exact bytes in the
original FD3 receipt, clean checkout, matching PR head/base, and successful
build. Test counts and parts of labels alone do not prove coverage.

The proof is limited to the currently locked Vitest 4.1.12 with the stock
`vitest run` script and no npm pre/post test hooks. There is no install fallback
during collection (`npm exec --offline --no`). A changed package script,
unsupported installed runner, named projects or proven wholly disabled target
retains the original separate invocations. The actual pinned runner omits
declared skips/todos from its active inventory; they do not have to pass, but
dropping, substituting, skipping or leaving pending any formerly active
targeted case fails the proof. Malformed, stale, absent, replaced or duplicate
reports do not produce a success receipt. A rename or deletion still follows
the original Git path proof and deletion rejection. JSON proof is generated
in a fresh private directory and is not an independent attestation of an
unreviewed PR. The workflow/build/freshness contract and Final receipt
fields are unchanged.

The local workflow regression suite operates the literal Bash commands against
disposable Git merge checkouts with positive routes and negative controls for
missing files/cases, duplicate files/fields, replaced/ambiguous names, stale
checkout, invalid JSON outcomes, pending/skipped active cases, invalid durations,
bad counts, symlink/missing reports, and unsupported scope. A real pinned-runner
probe exercised one passing, two skipped and one todo case and confirmed
that only the passing case appeared in the active name list.

## Local before/after fixture and limits

The green comparison uses product commit
`9f6bfceee55ff132f2e93beb215b38e462c8c730` (web source tree
`e13634bd8762e24716def992b5dae0388e26ef3d`, npm lock blob
`4b7820ffc1d81fb7f1a09c9a80653034b6b1bbf8`, Vite config blob
`65c1adf3deeed7dd2ceaa10b943c1e992b84e089`), Node 20.20.2 and Vitest
4.1.12 in a clean checkout. The baseline uses the original stable, changed
and full invocations. JSON reporting is also enabled on its three invocations
for independent case/outcome comparison. The candidate invokes the actual
combined collector-and-full-run helper, including verification and receipt
diagnostic, against the same source and package pin. The explicit local probe
targets were `ViewerSearchPage.test.tsx` and
`ViewerReadModelRouteIntegration.test.tsx`, as well as the unchanged stable
files. Timing does not include installing dependencies, starting a GitHub
job, building Vite, Python/backend shards or browser acceptance. CPU is summed
waited child user+system time; RSS is the Linux maximum waited-child RSS, not
whole-job or summed worker RAM.

One chronological ABBA comparison completed. All four full-suite
invocations passed the same **4,232** cases in **417** files. The execution
comparison is an exact multiset of relative file, hierarchical name and
outcome, with SHA-256
`2eb12fb102ff8d92430308a8170feae5ace57f18a446c21efc56e3518d88eccd`.
The original dedicated commands passed **254 stable** and **31 changed-only**
cases. In both pairs the new collector and full evidence contained the same
**285** active cases across **16** files; the case/outcome multiset for the
targeted intersection hashes to
`eb1d07c9557583cdc445db64e150cfda5db77c0aa5588612591e171c39ab5160`.
Both combined invocations emitted the same required-case proof fingerprint
`81f1c5e97ba3a64c672442a95b7dbf2ee52a43e20732d6611796b42b3cd32728`.

| Order | Pipeline | Wall (s) | Waited child CPU (s) | Max waited-child RSS (KiB) |
| --- | --- | ---: | ---: | ---: |
| A1 | Original three invocations | 166.063 | 1073.133 | 667,088 |
| B1 | Targeted collection plus one full run | 151.389 | 1022.210 | 778,516 |
| B2 | Targeted collection plus one full run | 141.720 | 1035.956 | 741,416 |
| A2 | Original three invocations | 157.909 | 1089.975 | 744,488 |
| A median | Original | 161.986 | 1081.554 | 705,788 |
| B median | Candidate | 146.554 | 1029.083 | 759,966 |

The median local saving is **15.431 s wall (9.5%)** and **52.471 s CPU (4.9%)**.
Both chronological pairs independently saved wall and CPU. Maximum child RSS
grew 111,428 KiB in AB, but fell 3,072 KiB in BA; the large increase did not
reproduce, although the median was higher. We do not claim RAM neutrality
or a causal memory regression. The transient artifact is about 1.6 MiB of
JSON output per full run, not a retained Actions artifact. Added preflight
test cost, whole-workflow wall time, queueing, browser jobs and billed GitHub
time are not measured here.

Recommend including the independently reviewable optimization as a candidate,
keeping the conservative legacy path, and observing actual RSS and exact
differential coverage in the next separately approved hosted acceptance.
Do not start a hosted run solely to chase this measurement or change branch
protection. The complete local Bash/git selector suite passed **63 tests**;
the changed workflow passed `actionlint`. A preliminary older-tree full run
was red on three stale source guards unrelated to this optimization; it was
not used for timing and did not trigger a second full invocation.
