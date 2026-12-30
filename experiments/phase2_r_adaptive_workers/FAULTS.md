# R4 · Failure and integrity boundaries

Base `ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. Run from the isolated R checkout with the lab venv activated. Use the same dependencies as the R harness.

```powershell
$env:PYTHONPATH="src;."
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"
python -B -m pytest -p no:cacheprovider -o addopts= -q -rs experiments/phase2_r_adaptive_workers/tests/test_faults.py
python -B -m pytest -p no:cacheprovider -o addopts= -q -rs experiments/phase2_r_adaptive_workers/tests/test_process_faults.py
```

## Scope and evidence

The first command exercises stock control flow with injected budgets, fake stores and process substitutes. It also checks real MatchEngine results, validation and the stock verifier in one process. Its initial Windows CPython 3.12.10 run passed 31 cases. A mock lifecycle assertion covers Replay exclusion, setting changes, the active store and reopening. It cannot certify persistence.

The second command requires real spawned children. The first Windows attempt skipped all 15 cases under the unmodified stock budget. A separate spot check found 1,385,603,072 bytes available and zero admitted helpers. See the R results for subsequent evidence. A skip supplies no process evidence. Each case checks stock admission before starting, including the absence of unknown helpers. A single surviving helper isolates one faulty connection. The reordering case starts two. Never prescribe one helper as a throughput policy on the basis of these tests.

`faults.GuardedWorkers` inherits the pinned production dispatch, queues, timing, verification, result ordering and cleanup. It adds the same R reply checks independently of admission. It uses four deterministic BO5 cases from `tools.bench_match_engine`, Python workers and complete result graphs. These are isolated worker tests. Neither suite creates a career or runs a tournament. Store smoke, the actual policy overlay, pressure experiments, performance and native acceleration need separate evidence.

| Fault | Expected observation |
| --- | --- |
| Partial spawn failure | The constructor reaps its previously started child. |
| Greeting paused or incompatible | Parent plays while paused, then accepts a genuine reply after release. Incompatible greetings retire the child. |
| Child dead before dispatch, closed pipe, damaged transport checksum | Parent replays missing work in order from the same frozen inputs. |
| Death after receipt | A gate acknowledges receipt before ending only that owned child. The queued match completes in the parent. |
| Late reply | Backdate the dispatch after Preview clock reset and release the finished answer. The production 60 s deadline stays unchanged. A separate clock test covers the exact boundary. |
| Valid transport checksum with invalid tag, type, fingerprint or duplicate result | Abort with an integrity error, close the pool and return no batch. A duplicate after an earlier valid result does not count twice. |
| Worker zero held, worker one first, close during consumption | First valid index is 1. Complete missing work once in the parent. Compare all four ordered objects and serialized logs with serial. |
| Superseded Preview, repeated Execute | Drop late old replies. Prepare once for the matching Preview and prepare afresh for a new Execute. This concerns calculation only. |
| Unknown budget, one slot, concurrent helper or older slot workers | Decline spawning under the stock rule. Exercise 0, 1 and 2 slots with injected counts. |

A test-only pipe wrapper pauses a real greeting, receipt or answer using process events. No sleep selects which result wins. Every test holds the actual process objects across queue removal, closes the pool in a finally block, checks liveness and attempts emergency cleanup of its own leaked child before reporting failure. The timeout injection validates rejection logic without claiming a real 60 s stall was observed.

## Additional guard and limits

The stock writer and RNG settings are extended with the math and extension switches. Internal startup may synchronize the two writer settings. A later change of either setting, or disabling the extension, must invalidate the child configuration before reuse.

The guard rejects unknown tags, incomplete envelopes and unavailable graph encoding before stock decode. Only private pipes from the engine's own spawned processes are in scope. Header checks cannot make pickle safe for untrusted input. The stock transport checksum identifies unusable frames. A checksum failure retires the child and retries locally. Once the frame is intact, validation errors propagate. The guard checks participant, format, match and anchor identities, log links and counts. In fast mode it recomputes the canonical fingerprint before publication while bypassing the fingerprint cache. In verify mode the stock independent replay already performs that comparison.

A consistent digest cannot independently prove how the sporting RNG was used. The changed-seed negative control deliberately keeps context, log anchor and reply unchanged. Stock verify must reject it. Preserve full differential evidence and independent Replay for any integration decision. No production files or timeout changes are needed.

## Observed Windows results

74 focused non-fault-process tests passed including 31 in test_faults, nine controller checks and the separate accounting controls. On the first real fault run after the agent preflight, cleanup blocked after five completed cases. An Event can wait for acknowledgement after deliberately killing its waiter. Stopped the verified R test parent only. Replaced that test handshake with one-way semaphores. No engine timeout or runtime process settings changed. The next invocation had 15 budget skips. At 2,324 MiB available before the next test process, 14 passed and the partial-spawn case was skipped. Reran only that case with adequate admission (2,102 MiB before pytest), PASS. All 15 distinct cases now have real Windows evidence. These were separate invocations. See evidence/r4-tests.json. No Linux, MSVC or physical 8 GiB claim.

The independent recovery test on 0941532f9fafa67d98effeea9c8fd24882548d3f used the Zig archive and the following command arguments after the lab module name.

```powershell
python -B -m $lab "$p/z" "$p/r4recovery" --cases recovery --modes serial A stock B --pairs 1 --profile --model "$d/evidence/zig-fit.json"
```

All four runs matched for repeated Execute, Save and reopen, Fork, Restore to Draw, source isolation and unanchored Replay. Stock spawned two helpers but there were no accepted child matches in this short scenario. The larger FAX verification is independent of this recovery check.
