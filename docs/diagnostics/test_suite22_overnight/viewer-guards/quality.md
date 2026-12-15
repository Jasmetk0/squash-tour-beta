# Viewer source guard follow-up

Draft PR #2227 received five CodeScene findings in check [152260793543](https://github.com/Jasmetk0/squash-tour-beta/pull/2227/checks?check_run_id=152260793543) on `a5a00f02cfb2e5773c163f8629372ab68e87a40f`. Test code `4f19bdc5be9edfb7669707da2d2e8d73836aca58` addresses those findings in five test files. The earlier [qualification](README.md) stays tied to its own test pin. This local replay makes no claim about the provider's result on the new code.

## Refactoring and checks

- Local forms now pair each exact opening element with its expected submit handler. A TypeScript syntax predicate recognizes both ordinary and self-closing inputs. The separate input check retains rejection of spreads and unapproved types. The event check retains exact click and submit counts and the first-statement default prevention.
- Ranking helper and Tour dispatcher checks now consume parsed TypeScript source files. The component and reader contracts keep names, required exports and direct bindings together. The published page checks keep domain and component paired. `exported: false` leaves the export optional for the same inner functions as before.
- The two query call sites use a typed expectation with named variable, key, reader and enabled condition. The guard still checks every property in order, including retry and focus behavior, and rejects spreads.

| Finding | Reported | Threshold | Local syntax estimate before | Local syntax estimate after |
| --- | ---: | ---: | ---: | ---: |
| Event check complexity | 10 | 9 | 10 | 6 |
| Mean controls complexity | 4.38 | 4 | 4.75 | 3.90 |
| Primitive reader arguments | 57.9% | 30% | 57.69% | 16.67% |
| String reader arguments | 57.9% | 39% | 57.69% | 16.67% |
| Query parameters | 5 | 4 | 5 | 2 |

[Local evidence](quality-replay.json) counts decisions within each named function using the TypeScript 5.9.3 syntax tree. The estimate includes nested callbacks, optional chains and nullish operators. The argument estimate counts direct string annotations over all declared parameters, 15 of 26 before and 3 of 18 after. Counting the two additional string-valued selector parameters (one union and one keyed type) would give 5 of 18 on the new pin. The local syntax estimates differ from the original provider values. A fresh provider check is needed.

The five-file comparison retained all 34 raw import declarations, 37 mutation tuples, 27 regular expressions and the ordered sequence of 99 static matcher names. The transport and cleanup section is unchanged. [Independent review](quality-independent.json) checked the actual component names, export requirements, query tuples and caller wiring.

## Reproduction and local costs

Use the [original commands](README.md#local-reproduction) at the new test pin with the same lock, default timeouts, one worker and no cache. For the deliberate failures use separate disposable copies and the exact anchors in [faults.json](faults.json). For the interruption probe, use the revised source and result hashes in `interrupted_input` in the local evidence. Apply the same response edit and append the same literal string including its line breaks.

| Local command | Outcome | Exit | Wall s | CPU s | Max RSS KiB |
| --- | --- | ---: | ---: | ---: | ---: |
| Five original Viewer suites | 30 passed | 0 | 227.023 | 15.126 | 185,440 |
| Additional controls | 67 passed | 0 | 89.511 | 6.158 | 186,576 |
| ViewerPhase1FinalReleaseGuard | 4 passed | 0 | 38.227 | 2.451 | 122,880 |
| Focused TypeScript check | Passed | 0 | 97.226 | 8.470 | 262,572 |
| Seven simultaneous TSX edits | 22 passed, 8 failed | 1 | 187.858 | 13.484 | 189,056 |
| Countries reader changed to POST | 1 passed, 1 failed | 1 | 80.879 | 5.480 | 183,412 |
| Invalid Response then fetch identity check | 1 passed, 1 failed | 1 | 41.881 | 4.998 | 190,228 |

All 101 clean cases matched the earlier [case list](cases.json) by path, ordinal, full title and status. The isolated fault replays retained the same failures and relevant assertions. The old URL check still accepted the wrong HTTP method, while the GET check detected it. The interrupted setup still raised its intended RangeError and the following test saw the original fetch. The three intentional failures exited 1. The focused TypeScript check covered the same ten test and helper files, setup and their imports.

These measurements used a shared local CPU. No runner-minute saving, full frontend result, production runtime change or release approval is inferred. The independent release gate and earlier static guard limitations still apply.
