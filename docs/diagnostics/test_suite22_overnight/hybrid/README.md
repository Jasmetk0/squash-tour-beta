# Verify the same hybrid task through operator review and restart

## Decision

Keep the six independent hybrid browser impact checks, the real Chromium scenarios and their existing dispatch rules. The changes here are confined to observers and tests. The browser exercises the authoritative legacy simulation path. It provides no evidence of an L5 migration. No entry, ranking, simulation, Save or persistence code changes. These measurements establish a correctness improvement. They do not establish a speedup or authorize a release.

One of the original 67 passing contracts accepted a foreign task in the explicit Week 2 handoff. The code fetched the original task ID and trusted the task in the response. The negative test caught the stub's own assertion on the fourth GET to Save preview. The observer had already accepted the wrong task. A separate [boundary replay](observations.json.gz) supplied complete responses instead. On the original code **17 of 26** invalid inputs reached an intercepted target request. On the first change all 26 were rejected before that request. The clean input reached it on both. No such request left the local test.

## What must agree

1. The proof starts with the scope, original Full Simulation parent command, task, positive revision, checkpoint and original horizon. Check task ID even on a poll. A targeted operator error must come from the observer at the expected request prefix. An unexpected read or write fails the test immediately.
2. Before approving a target, compare the three distinct matches and their outcomes with the archived published Edition. Bind the Saved HEAD and the actual Week 2 publication to the caller's prior reviews. Comparing two readings of the same wrong answer would otherwise pass.
3. Issue the explicit target and repeat the same command. Check the original final week, target scope and positive applied revision on both receipts, including the change to the replay flag. The command can change the pending parent's preview fingerprint. It must leave the sporting, ranking and Saved authorities intact.
4. Resume the same task through the operator UI. Verify its terminal state, advanced task revision, original command, Week 2 and absence of an error or further operator action. Read back the publication, matches and Save identity. Require exactly one original parent in the history, with its original horizon, effective target, target revision and terminal status. Only then write terminal evidence.

The task revision and the applied target revision have different meanings. Their checks use separate sources. The synthetic week used for some type faults deliberately exposes boolean equality with 1. The independent connected control uses the production fixture's original horizon of season index 49 and week 61.

## Recorded scope

All four source trees have `src` tree `41f77a2afaa75c05babbccc4b4ef52906d079c29` and Fast CI lock SHA-256 `4602ae214a9ad7a72dc975767e064e9a8034f8b5b28780cb7a843ca9bed38b4f`. Local Linux, CPython 3.11.16 and pytest 9.2.0. [Observations](observations.json.gz) include forward and reverse node order, traced runs, per-module runs for the three candidates, exit status, wall and CPU time, peak RSS, I/O, fixture differences and log hashes. Each trace records all six modules. Every original node and marker remains. All 97 additions use the critical marker. The only 14 existing fixture changes add pytest monkeypatch isolation for W61. The original trace left 14 added path entries and changed an imported module binding. Each subsequent trace restored both.

| Code pin | Critical cases | Independent observations |
| --- | ---: | --- |
| [642e209574408af660c8c44713e6e6133812aad9](trace-642e2095.json.gz) | 67 | One expected rejection came from the stub |
| [25c1b5845fcb3c0b8e8fc6e9181c59a637f780ef](trace-25c1b584.json.gz) | 92 | [Review](review-25c1b584.json.gz) confirmed preservation of the 64 original negative inputs and found ten further cases reaching terminal evidence |
| [6984fb6a96559597adcf938ef2d0cc238bd682df](trace-6984fb6a.json.gz) | 129 | [Review](review-6984fb6a.json.gz) confirmed rejection of all 37 expanded cases. Omitting the terminal check still passed the unit suite |
| [7ace3f6a54587f06a30e8bc5fe4874f06db5fa0c](trace-7ace3f6a.json.gz) | 164 | [Review](review-7ace3f6a.json.gz) confirmed 33 new rejections originating in the observer and two clean controls, including the linked terminal checks |

The last set connects the start, original preview horizon, approvals, operator action, terminal polling and final history read at the observer level. The scripted happy path makes 16 requests and an inert click. The connected review also varied the earlier production-shaped horizon. A scripted request and an inert tab cannot demonstrate a real browser, asynchronous worker or restart. The dedicated workflow still owns those observations.

## Fault sensitivity

Each probe used a fresh export with five consumer modules, an isolated home, exact test bytes from Git and a new process. The two progression-only cases in the sixth module run in the full controls. An early harness missing the source tree produced import errors, which count for nothing. The corrected [first pilot](faults-25c1b584.json.gz) caught all 22 changes with 90 healthy tests on either side. The [final run](faults-7ace3f6a.json.gz) caught all 42 changes with 162 healthy tests before and after. The first 22 are repeated probes. The final set removes individual guards or calls in disposable observer copies and inserts unexpected simulated GET and POST requests. Every negative run exited with pytest status 1 and failed the predeclared cases. Collection errors, unrelated failures alone and timeouts cannot qualify. Each record includes the line in the pinned observer, operation, mutated source digest and complete failing IDs.

Omitting only the call to the terminal observer now fails ten cases. Omitting the final history check fails nine. The targeted IDs can be found under `expected_at_least`. No altered observer or product implementation is shipped.

## Reproduction and limits

~~~sh
PYTHONPATH=src:. python -m pytest -p no:cacheprovider -o addopts= -vv --tb=short \
  tests/application/test_real_hybrid*contract.py
gzip -dc observations.json.gz | python -m json.tool
~~~

For the reverse run take column zero of each entry in `collected` from the chosen trace and pass the reversed list as separate arguments. The trace's `stub` observations on the fixed pins include deliberate positive stopping points. Their meaning is different from the original false pass. For an isolated removal probe on the last code pin use a fresh disposable export, change only the indicated observer line to an indented pass, and pass the five module arguments from the fault record. Discard altered exports after use.

Eight browser workflows refer to the common caller. The explicit Week 2 path is in `prealpha-hybrid-format-browser.yml`. The W61 boundary, worker weeks, same-parent restart and the other caller variants remain separate. The missing helper-only trigger for the explicit path on the base is covered by the independent browser input proposal. This change touches the common caller directly. No job should treat a skipped browser step as execution.
