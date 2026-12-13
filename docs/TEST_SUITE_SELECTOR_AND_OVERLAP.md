# Test Suite 2.0 selection and workflow overlap

Baseline source is `buuk@580e8ffb6d095c5f932e9aa7b209dce547338a6f`.
The accompanying workflow collects and compares exact pytest node IDs on
disposable Git changes. The workflow retains the evidence as an artifact.

## Critical selection and explicit acceptance

On the baseline, the root `tests/conftest.py` looks only at changed paths under
`tests/`. A mixed engine-and-test edit reduced critical collection from 5,098
to three cases. An explicit two-file acceptance invocation selected three of
its 27 requested cases. A test-only edit can also affect other modules. For
example, three critical test modules import the `prepared` fixture from
`test_storage_fault_resilience_http.py`.

Remove the PR-specific pytest collection hook. Fast CI uses its existing
`pr_critical` marker and partition planner for applicable backend changes.
Dedicated acceptance jobs keep their own pytest paths and marker expressions.
The separate manual Full Test Suite still covers the full regression inventory.

The audit compares a mixed PR, a test-only edit of the shared fixture provider,
and explicit invocations with and without the critical marker. It requires
identical node-ID sets for each reference/candidate pair and checks that all
three existing fixture consumers appear in the test-only critical collection.
These checks supersede the unit tests for the deleted hook.

## Workflow references and actual execution

| Reference | What the workflows do |
| --- | --- |
| `tests/domain/test_calendar_global_slot_contracts.py` | FAX Qualification Geometry executes the file. Native Season API, Native Global Slots, Native Tour API, Saved Revision Branch Review, Native Tour Browser and Native Full Simulation reference it as a change trigger. Their API, replay or browser scenarios remain distinct. |
| `tests/api/test_calendar_global_slots.py` | Native Global Slots executes the whole module for each configured calendar. Some of its marked cases also appear in ordinary Fast CI. The fixture calendar, exact selected node IDs and production path must all match before combining any executions. |
| `tests/domain/test_tournament_config.py` | Fast CI has a locked-environment baseline and a separate explicit tournament-security regression. Both can run when CI or dependencies change. The focused preflight pilot also executes the file. It is a cheap overlap to measure, while the separate security step documents an existing gate. |
| `tests/api/test_gen2_internal.py` | The Gen II migration workflow and proposed focused Fast CI predecessor can both execute the same native scenario. Their role differs: one reports integration evidence and the other blocks the expensive matrix early. Any consolidation must preserve triggering, stale-writer rejection, replay, and fallback on the final head. |

This audit retains every existing trigger, scenario and security check.
