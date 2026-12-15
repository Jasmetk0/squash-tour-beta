# Legacy slot recovery through revision D

**Four of the seven originally failing tests pass at D. IDs 2, 6 and 7 still fail.** The extra check in ID 3 detects all ten injected faults in the ordering experiment. The previous version detected two. The injections ran in disposable exports and are counted separately from the original failures.

## Scope and revisions

Only [the stabilization tests](../../../../tests/application/test_authoritative_simulation_stabilization.py), [the slot tests](../../../../tests/application/test_authoritative_slot_matches.py) and this diagnostic directory changed. The production tree, sports rules, saved formats, workflows, markers and release checks are unchanged.

| Revision | Commit | Change |
| --- | --- | --- |
| A | `642e209574408af660c8c44713e6e6133812aad9` | Historical control with seven failures |
| O | `dca7f7e0f19b588b40e7a598489c656f07da79ac` | Verify both legacy registry orders and absent owned Draw evidence |
| B | `ca628fd7a0f7f970587dad59aded2ef4a510ecff` | Bootstrap independent Health in each two-branch fixture |
| C | `73d04b342fb6c12a924b3583e5d0ae8b8287b226` | Restore terminal W/O closure using an owned Draw and adopted Match Days |
| `order-C` | `b70f696c3815f7e519e621878ab182d1445b7dbd` | Add the [A through C report](README.md) with no change to the tested code |
| D or `order-D` | `20c884c972ceb75b7c652cbe12ed3f260faf08af` | Check direct reversed input and the historical digest in the existing ID 3 |

The prefix `order-C` in the additional reports identifies the documentation child of C. The earlier [evidence](evidence.json) and [63 run records](runs.jsonl) retain their own revision names. This handoff is a documentation follow-up to D.

## Tests without injected faults

| ID | Contract recovered at D | What remains outside the check |
| --- | --- | --- |
| [1](../../../../tests/application/test_authoritative_simulation_stabilization.py#L97-L330) | An owned four-place Draw preserves the original P1–P4 and P2–P7 bracket positions. Two semifinal slots precede the terminal W/O. One v5 source records stages, points, an unconfigured prize table and no extra competitive win or loss. | The calendar still has eight Main and four Qualification places. The inherited fixture supplies the four direct players. It seeds a calculated ranking row and exercises neither publication commands nor qualification play. |
| [3](../../../../tests/application/test_authoritative_slot_matches.py#L2955-L3014) | Both persisted registry orders yield the same package IDs, expected authority digest and inspected schedule. The test passes reversed items directly to the authority helper. | The two W1 packages retain W2 calendar entries. This checks ordering and the digest representation. It does not execute a two-event week. |
| [4](../../../../tests/application/test_authoritative_slot_matches.py#L3799-L3934) | A fresh second world carries its own W1 Health into W2. Both branches retain their ranking sources and exact result references. The legacy registry bytes are unchanged after play. | The stored sources are read back in the same session. |
| [5](../../../../tests/application/test_authoritative_slot_matches.py#L4204-L4288) | The second world's W1 Health already covers the requested week. The second checkpoint starts empty. Both branches execute and the source match replays. | These are constructed worlds with different seeds. Neither branch test exercises Saved fork or restart. |

The two runs named `full` and `reverse` cover exactly the four recovered IDs and six neighboring checks, in opposite orders. The three open IDs ran separately. The [earlier collection](evidence.json) of 104 IDs including 55 marked critical applies to A and C. D had selective execution only.

| Clean invocation | Passed | Failed | Process wall seconds |
| --- | ---: | ---: | ---: |
| `order-D-control` | 1 | 0 | 7.356 |
| `order-D-recheck` | 1 | 0 | 11.270 |
| `order-D-open` | 0 | 3 | 14.169 |
| `order-D-full` | 10 | 0 | 39.997 |
| `order-D-reverse` | 10 | 0 | 31.458 |
| `order-C-control` | 1 | 0 | 7.715 |
| `order-C-recheck` | 1 | 0 | 8.661 |

The isolated D controls bracketed the injections. Both clean `order-C` controls ran later on the pinned earlier code. An earlier launch stopped at the environment guard before pytest and contributed zero tests. The recorded processes shared CPU 0 at nice +8. Times describe this local run only.

## Original failures for runtime review

All three functions remain byte-identical to A. The exception type, value, source and terminal line match the historical records. Setup and teardown succeeded. The failures occurred during the call phase.

| ID | Observed failure | Decision or fix needed |
| --- | --- | --- |
| [2](../../../../tests/application/test_authoritative_slot_matches.py#L1842-L1864) | Position reports missing chronology before evaluating the copied event's foreign match identities. The expected identity message is absent. | Agree which rejection has priority. Retain the no-write checks and test each invalid input separately. |
| [6](../../../../tests/application/test_authoritative_slot_matches.py#L4291-L4362) | The earlier match is incomplete. The guard rejects the final with wording that no longer matches `complete predecessor`. The two named feeders also have only one declared dependency. | Agree the diagnostic contract and separate the feeder case so the rollback and retry checks can run independently. |
| [7](../../../../tests/application/test_authoritative_slot_matches.py#L4691-L4824) | A played command targeting a completed W/O raises `AttributeError` on `TournamentWalkoverAuthority.engine_input`. | Check the stored group type before [both played-only reads](../../../../src/beta_engine/application/authoritative_slot_matches.py#L903-L925). Preserve receipt validation, exact retries and conflict handling. See the [earlier fresh-connection reproduction](reproduce.md). |

## Paired injected faults for ID 3

[Two upstream package sorts](../../../../src/beta_engine/application/authoritative_run_simulation_driver.py#L9490-L9536) feed the [authority helper](../../../../src/beta_engine/application/authoritative_run_simulation_driver.py#L10174-L10240) in canonical order. Comparing the digests of those two inputs alone let an omitted helper sort survive. D first checks the expected sequence of the original event and its `-SECOND` copy, then compares both reversed and normal helper inputs with an independently calculated digest.

Each cell below shows the failing assertion line in the slot test module, or **survived** if the faulty run passed. Each row represents one substitution applied identically at each revision.

| Fault | Deliberate change | `order-C` | D |
| --- | --- | ---: | ---: |
| `registry_order` | Sort registry keys on write | 2967 | 2983 |
| `package_order` | Make both upstream sorts preserve input order | 2988 | 2998 |
| `normalized_order` | Remove the helper sort | survived | 3000 |
| `descending` | Sort normalized items in descending order | survived | 3000 |
| `first_only` | Keep only the first tournament | survived | 3000 |
| `drop_points` | Replace the point authority with null | survived | 3000 |
| `scope_dropped` | Drop the branch from the scope | survived | 3000 |
| `null_draw` | Emit an explicit null for an absent Draw fingerprint | survived | 3000 |
| `no_tournaments` | Emit an empty tournament list | survived | 3000 |
| `constant` | Return a constant digest | survived | 3000 |
| **Detected** | **Ten selected faults per revision** | **2/10** | **10/10** |

Revision `fcb42eaf4bf0fe718e58e49166cd3acbfd4f7c5e` is the parent of the change introducing the Draw-fingerprint triple. Its driver at lines 709–726 hashes package bodies without the persistence path, includes each frozen point authority, and binds run, branch and week ordinal. The [encoder](../../../../src/beta_engine/domain/simulation_slots.py#L19-L22) uses compact JSON with sorted object keys and SHA-256. Tournament array order remains significant.

The new reference uses current model dumps. A shared serialization change could affect both computations. It covers populated point authorities and absent owned Draw fingerprints. Historical saved bytes, typed canonical evidence and a present Draw require separate checks. The ten selected faults do not measure suite-wide mutation coverage.

## Check the archived reports

Run the [offline verifier](verify.py) from the repository root with Python 3.11 or later.

```bash
python -B -O docs/diagnostics/test_suite22_overnight/slot-recovery/verify.py
```

The [additional index](order-evidence.json) records pins, manifests, fault edits and digests. The [additional reports](order-runs.jsonl) preserve 25 initial and two supplemental invocations, including exact node IDs, markers, phases, edits, exceptions, warnings and costs. The verifier checks the archived hashes and expected outcomes without importing the engine or invoking pytest. A successful verification confirms that the three open failures are recorded.

The changes can be reverted in reverse commit order without migrating data. Gen II, Saved v2, API, browser and release validation remain outside this review.
