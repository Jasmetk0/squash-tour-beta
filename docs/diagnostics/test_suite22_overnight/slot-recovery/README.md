# Legacy slot recovery

[Final handoff through revision D](handoff.md) covers the additional ordering checks, the remaining failures and the offline verifier. The measurements below cover A through C.

**Four of the seven originally failing node IDs now pass. Three failures remain open.** The candidate changes test setup in two modules. Production, sports rules, saved data, workflows, markers, selection and release checks are unchanged.

## Tested revisions

| Pin | Commit | Scope |
| --- | --- | --- |
| A | `642e209574408af660c8c44713e6e6133812aad9` | Historical control |
| O | `dca7f7e0f19b588b40e7a598489c656f07da79ac` | Verify legacy Draw absence in the registry-order test |
| B | `ca628fd7a0f7f970587dad59aded2ef4a510ecff` | Provide independent W1 or W2 Health in both branch tests |
| C | `73d04b342fb6c12a924b3583e5d0ae8b8287b226` | Use the owned Draw and two semifinal slots for terminal W/O closure |

O and B touch [the slot tests](../../../../tests/application/test_authoritative_slot_matches.py). C touches [the stabilization tests](../../../../tests/application/test_authoritative_simulation_stabilization.py). This report records the local pins above. A later documentation or integration commit needs its own checks. Each change can be reviewed separately. Revert applied changes in reverse order if necessary. No data migration is involved.

## Results

| Scope | A | C |
| --- | --- | --- |
| Seven originally failing IDs, original and reverse order | 0/7 both ways | 4/7 both ways |
| Complete stabilization module, original and reverse order | 7/8 both ways | 8/8 both ways |
| Six neighboring checks | 6/6 | 6/6 |
| Recovered IDs run separately, together and reversed | All blocked at A | 4/4 in every arrangement |
| Both modules collected in each order | 104 IDs, 55 marked critical | Same IDs and markers |

The costs below are local measurements of the same seven node IDs. The restored tests reach more work. CPU contention varied between invocations.

| Pin and order | Process wall seconds | Pytest wall seconds | Pytest CPU seconds | Sum of reported phases in seconds |
| --- | ---: | ---: | ---: | ---: |
| A forward | 18.317 | 17.054 | 13.566 | 7.924 |
| A reverse | 17.439 | 16.591 | 13.400 | 8.605 |
| C forward | 27.180 | 25.984 | 19.127 | 19.077 |
| C reverse | 42.850 | 41.522 | 28.791 | 30.955 |

The only fixture-list change is removal of `monkeypatch` from ID 1. The three unrepaired functions match A byte for byte. All original assertions remain in each changed function. The final assertion blocks match the original text exactly. Collection covered both full modules. Execution was selective in the larger slot module. This work concerns the legacy SQLite application driver. No Gen II, Saved v2, browser or public API acceptance is inferred.

## Recovered contracts

### ID 1 · Terminal walkover and ranking points

The original scenario in PR 786 checked W/O progression and points. PR 788 required the v5 prize source. PR 873 had already classified this case as smoke. PR 919 required a Match Day schedule even for a four-place canonical Draw. The old setup patched three readers and supplied synthetic request and input digests. Asking for an actual schedule alone failed on missing Ranking authority.

C reads the existing lifecycle roster, calculates the W2 ranking for four new NR players and stores its payload and fingerprint as the published ranking fixture. The Ranking Snapshot, Entry Field, Draw Input, Draw, schedule proposal and adoption use the real stores and driver. Two distinct semifinal slots precede the same W/O command. The original final 90 source lines remain intact, covering a single v5 source, stage progression, separate prize treatment and no extra competitive win or loss for the W/O.

| Evidence | Original fixture | Recovered fixture |
| --- | --- | --- |
| Event and players | Same W2 run, branch and revision. P1–P4 then P2–P7 | Same identities, ordered pairs and bracket coordinates |
| Legacy calendar | Eight main places, four qualification places, four seeds | Unchanged |
| Actual main bracket | Four players, no qualification, synthetic `seed_positions=()` | Four players, no qualification, real Draw Input v2 with P1 seeded at position 1 |
| Match identity | Synthetic aliases such as `:MAIN:R1:M1` | Generated IDs such as `:main:R1-N1`. Seed metadata and digests differ |
| Prize authority | Legacy aggregate `prize_money=100000`, empty `prize_money_table` | Same inputs. Canonical configuration and total remain `not_configured`, with no pool amount |

The test exercises the [Master W/O rules](../../../../SQUASH_ENGINE_MASTER_VISION.md#L3175-L3187) and [Match Day v2](../../../MATCH_DAY_SCHEDULE_V1.md#L32-L52). The caller supplies application evidence. Eligibility, default deadlines, Turn Pro, qualification play and ranking publication commands are outside scope. The inherited calendar and smaller owned bracket are a deliberate compatibility fixture. Neither Draw Input v2 nor Week Schedule v2 is the Saved v2 storage format.

### ID 3 · Registry insertion order

PR 750 introduced the Draw-fingerprint triple (`fc4a90863d6`) and omitted `draw_authority_fingerprint` when absent (`a30e870169d`). PR 755 retained both rules while normalizing tuples alongside adopted evidence (`78f6c05c947`). O verifies that the two opposite registry orders actually reached storage, both event IDs are loaded and neither event has an owned Draw before passing the explicit absent fingerprint. The comparison of package order, authority fingerprint and inspected schedule stays intact.

### IDs 4 and 5 · Independent branches

PR 1123 made exact-week Health mandatory. The old tests manually constructed a fresh second world and supplied lifecycle and sporting state only. B bootstraps the second world's own [Health](../../../PLAYER_HEALTH_V1.md#L29-L44), performs a real W1-to-W2 transition only in ID 4 and checks identity, provenance, independent fingerprints and equal starting profiles. A Saved fork remapper would retain a different provenance.

* ID 4 keeps tournament seeds 810 and 910, the byte digest of the legacy registry, both reloaded ranking sources and their exact match-result references.
* ID 5 keeps seeds 1 and 2, the empty second checkpoint before play, both executions and replay of the source match.

## Remaining failures

| ID | Observed behavior | Why it remains open |
| --- | --- | --- |
| 2 | Position refuses missing chronology before evaluating malformed cross-event identity. Inspect detects the identity defect. | Adding chronology changes the input. Agree on validation precedence and whether to specify distinct diagnostics. |
| 6 | The predecessor guard still refuses the premature final, using different wording after PR 870. The request also has inconsistent feeder dependencies. | No setup can produce the required old wording. Agree on a stable diagnostic before changing the negative contract. |
| 7 | A played command targeting the committed W/O reaches [the existing-group Health read](../../../../src/beta_engine/application/authoritative_slot_matches.py#L903-L925) and accesses `engine_input` on a `TournamentWalkoverAuthority`. | The runtime owner should handle the stored group type before played-match Health lookup, retaining retry and conflict behavior. |

Separate probes in disposable exports confirmed that both rejections in ID 2 left the observed slot, group, adopted authority, command and ranking history empty. In ID 6 the later rollback and conflict checks passed in a separate probe. With the previous match complete, the same final request exposed the dependency guard. No alternate wording or method was accepted in the candidate.

The executor defect in ID 7 also reproduced on an actual Draw after the W/O was committed and the database reopened. Neither pending ORM changes nor a SQLite `total_changes()` delta was observed on the tested connection. Replay preserved the result fingerprint and empty effects. This supports a conflict-dispatch bug. It does not establish API exposure, process restart behavior or general corruption risk. See the [isolated reproduction](reproduce.md).

## Fault checks and measurement limits

C distinguished 12 of 13 separate substitutions. Nine changed a production file in a discarded export and four changed a fixture or request there. The sole surviving substitution is described below.

Isolated substitutions exercised lost registry ordering, incorrect Health ownership or provenance, a one-byte registry write and a cross-branch checkpoint leak. The original checkpoint guard could already detect the leak before its missing Health error. Removing sorting only inside the private fingerprint helper survived on the normal package path because callers already sort. A separate direct reverse-input probe distinguished that helper behavior. The candidate makes no stronger ordering claim.

The W/O assertions detected a wrong withdrawn player in the **driver response**, missing tournament advancement, a fallback to v4 and swapped stage values of 60 and 100. The response substitution changed no persisted loser field. Seed 1803 changed the second physical pair to P7–P2 and was caught by the new pairing check. A stale proposal fingerprint was refused by the production precondition.

[Machine-readable evidence](evidence.json) and the [per-run records](runs.jsonl) identify the seven cases, 21 historical commits in 14 merged PRs, source lines, collections, individual runs, substitutions, failures, warnings and resource usage. All 26 installed package versions matched the Linux Fast CI lock on readback. The Ruff comparison added no findings. Existing findings dropped from 3 to 2 in stabilization and from 22 to 20 in slots.

Each invocation used a fresh Git export, separate temporary data, Python 3.11 and a shared CPU pinned to core 0 at nice +8. Restoring blocked work changes execution depth and variable CPU contention affects timing. No GitHub Actions were started for these local checks. There is no measured wall-time or runner-minute saving and no release clearance.
