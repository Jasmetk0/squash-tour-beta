# Test Suite 2.0 selection and workflow overlap

Baseline source is `buuk@580e8ffb6d095c5f932e9aa7b209dce547338a6f`.
The accompanying workflow changes only a disposable checkout and collects tests
without running the full suite. It records both the existing selector and the
explicit event used by dedicated acceptance jobs.

## Changed-test selection

The root `tests/conftest.py` compares the checked-out tree with the PR base, but
only asks Git about paths under `tests`. If one changed module contains a
selected `pr_critical` case, the hook discards other selected modules. This also
applies when the PR changes engine source in the same commit, because the hook
never considers that source edit. For explicit test file selection, the fallback
only protects the exact `pr_critical` marker expression. An unchanged, explicitly
requested test module can be deselected unless the job overrides the event name.

The concrete regression probe changes a match result test and
`calendar_tour_service.py` in the same disposable commit. It also collects an
unchanged tournament-config test file from an explicit two-file command with
and without the acceptance event. A matching count of changed tests does not
prove that every affected production contract ran.

Keep the full critical selection for source, workflow, dependency and
test-support edits. Keep the explicit selection of dedicated acceptance jobs.
If a later experiment retains narrowing for test-only PRs, prove it with the
complete Git change set, including deletions, renames and unclassified paths.
Measure the exact node-ID union and any runtime increase before changing the
ordinary selector.

## Workflow references and actual execution

| Reference | What the workflows do |
| --- | --- |
| `tests/domain/test_calendar_global_slot_contracts.py` | FAX Qualification Geometry executes the file. Native Season API, Native Global Slots, Native Tour API, Saved Revision Branch Review, Native Tour Browser and Native Full Simulation reference it as a change trigger. Their API, replay or browser scenarios remain distinct. |
| `tests/api/test_calendar_global_slots.py` | Native Global Slots executes the whole module for each configured calendar. Some of its marked cases also appear in ordinary Fast CI. The fixture calendar, exact selected node IDs and production path must all match before combining any executions. |
| `tests/domain/test_tournament_config.py` | Fast CI has a locked-environment baseline and a separate explicit tournament-security regression. Both can run when CI or dependencies change. The focused preflight pilot also executes the file. It is a cheap overlap to measure, while the separate security step documents an existing gate. |
| `tests/api/test_gen2_internal.py` | The Gen II migration workflow and proposed focused Fast CI predecessor can both execute the same native scenario. Their role differs: one reports integration evidence and the other blocks the expensive matrix early. Any consolidation must preserve triggering, stale-writer rejection, replay, and fallback on the final head. |

This audit retains every existing trigger, scenario and security check.
