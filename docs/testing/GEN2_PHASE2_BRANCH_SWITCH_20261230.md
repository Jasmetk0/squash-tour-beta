# Changing the Branch, Fork and Restore in the middle of a season (30 December 2026)

Issue #2480, sections 7.3 and 8. Branch `claude/project-thread-326ldy`, no new switch,
no new format. Active with `SQUASH_GEN2_VERIFIED_HEADS=process`, `background` or `stored`
and the compiled module, so also with the profile `fast`.

## What was wrong

1. **The open window was decoded again although it was in memory.** In S2 week 18 of the FAX
   career it holds 88 events. Decoding them is about 40 of the 45 s of an open. A change to
   another Branch, a Fork from an older revision and a Restore each paid for it again. All
   three need almost the same events as the career that is already open.
2. **A career that was left stayed in memory.** FastAPI keeps the routes of every app in
   caches of the process. The routes of a closed career reach its runtime. Each change of
   the Branch therefore added another complete career.

## What changed

- `strict_events.py`: the open career lends the next load the events it has itself strictly
  decoded. An event built by a command of this session is never lent.
- `gen2_admin.py`: the app of a closed career forgets its runtime.
- A career that is left does not return its frozen heap to the collector. Otherwise the next
  load walks about 2 GiB of lent models, 7 s.

Unchanged: the stored text of every event is read and authenticated. A lent event is used only
if it encodes to exactly this text, otherwise the text is decoded as before. Window validation,
both fingerprints and the verification of past seasons run as before. With the proofs off, with
`verify` and in a Replay nothing is lent.

## Measurement

Linux, 4 cores, 16 GiB, profile `fast`, managed app over HTTP, nothing else running except the
last test of a suite during the first run. Code of the branch `5757e269`, later commits change only
what happens after a failure. Career FAX S2 week 18, revision 272. The Fork and the
Restore go three revisions back. Order `buuk`, branch, branch, `buuk`. Seconds.

| Step | `buuk` 1 | Branch 1 | Branch 2 | `buuk` 2 |
|---|---:|---:|---:|---:|
| First open | 45.3 | 46.9 | 44.9 | 48.6 |
| Create the Fork | 48.5 | 8.5 | 8.5 | 49.6 |
| Open the Fork | 50.6 | 6.4 | 6.1 | 58.2 |
| Back to the first Branch | 61.2 | 6.4 | 6.4 | 69.6 |
| The Fork again | 67.5 | 6.2 | 6.2 | 74.9 |
| Back again | 80.2 | 6.5 | 6.4 | 73.2 |
| Restore | 59.6 | 13.9 | 14.2 | 57.0 |
| Highest memory of the process | 11.4 GiB | 2.6 GiB | 2.5 GiB | 11.4 GiB |

A Fork from 50 revisions back is created in 6 s and opened in 5 s. Going back then takes 15 to
19 s, because the events after that revision have to be decoded.

## Limits

- The first open of a career is not faster. `SQUASH_GEN2_WINDOW_READERS=1` helps there.
- Shortly after the start of a season the window is small and there is little to gain.
- Each change leaves a small number of cyclic objects (the engine of the working mirror) until
  an ordinary close. Not measured, one engine is a few hundred objects.
- Windows and a computer with 8 GiB were not measured.

## Tests

`tests/experiment_gen2/test_gen2_strict_events.py`: a real career, equal content after Restore
with and without the loan, Fork, older revisions, events of commands, a changed event, damaged
and missing texts, every condition. `tests/api/test_gen2_managed_branch_switch.py`: two Branches
in the managed app, a Working Draft that waits, a cold restart, the release of the career that
was left, a failed start.

Two independent reviews by separate agents found no accepted wrong content. Their findings (derived values that
outlived a Restore, events kept after a failed start, a failed background check) are fixed.

Repeat: `python tools/gen2_phase2/branch_switch.py PORT RUN BRANCH` against a running
`serve-managed` with its own copy of a career.

## After a long session (31 December 2026, CP-050)

The table above was measured right after a start. A player changes the Branch after hours of
play, and then two things were different. `tools/gen2_phase2/session_switch.py` plays from
season 2 week 18 through the managed app and changes the Branch in the same session. Limit of
5 GiB for the program (cgroup), profile `fast`, seconds, one run each, equal fingerprints after
every one of the 216 and 357 actions.

| After 22 weeks of play, middle of the season | `buuk` | Composed tree before | Now |
|---|---:|---:|---:|
| Create the Fork, three revisions back | 56.6 | 47.8 | 50.6 |
| Open the Fork | 48.5 | 43.9 | 8.0 |
| Back | 58.0 | 12.4 | 12.2 |
| The Fork again | 51.9 | 7.6 | 7.4 |
| Restore | 54.9 | 14.2 | 15.9 |
| Main process after the changes, GiB | 2.7 | 2.8 | 3.8 |

| After 43 weeks of play, end of the season | `buuk` | Composed tree before | Now |
|---|---:|---:|---:|
| Create the Fork | 8.6 | 13.5 | 9.3 |
| Open the Fork | 1.9 | 2.8 | 2.1 |
| Back | 44.9 | 54.5 | 19.7 |
| Restore | 5.5 | 3.1 | 2.6 |

- **Events that commands have built cannot be lent.** They have the same canonical text as the
  decoded ones, but not the same content: other types of numbers and other sets of given fields. Tried
  on 9 slots, all 9 differed. So the first Fork after some weeks of play decodes the window once.
  The new Branch now takes over exactly these verified events (`strict_events.offer`), and so
  does a page of an older revision. The next command forgets them.
- **A load after a long session started no read-only children.** They were refused because the loading process
  might still grow by 2 GiB. After a season it already holds the memory of the career it has just left.
  `load_readers.py` now reserves only the difference, at least 768 MiB.
- **An independent review found a leak in the first version.** A career that was left stayed in memory
  because the heap is frozen after each step, with every cycle that refers to the runtime. There were
  two: the timer of every step created a class (`runtime_l2.py`), and the service that executes a
  reviewed command held a function bound to itself (`prepared_application.py`). Both are gone, each has
  a test, and the measuring script reports for every change whether the career was freed. It was, every time.

**The price.** After the first Fork the process keeps 3.8 instead of 2.8 GiB, although the left career is
freed. In a shorter run with the same effect 720 of 1,466 MB were empty pages between the kept events.
Python uses them again for later play, so four more changes added nothing, but it does not return
them to the system. With 5 GiB for the program about 1.25 GiB then remain free. That is
less than the 1.4 GiB which the child ahead of the Finals admission asks for, so an admission in the same
session is expected to take about 27 instead of 5 s (not measured). A restart of the application ends this.

Not solved: creating the first Fork in the middle of a season still takes 48 s and holds the window
twice, on every version about 4.5 GiB for that moment.

# Viewer pages and changes between careers

**Viewer.** With the career open in the Admin on the same Branch and head, a public page is
answered from it. Otherwise every page loaded the career from the beginning. That is the case
when only the Viewer is used and when the Admin works on another Branch, because the Viewer
always shows the first Branch.

Now the last reader keeps its strictly decoded events for the next page of the same career, or
for the Admin when it opens this career. An Admin on another Branch lends its events for one page.
Kept are only the events, never a runtime, a connection or a file handle. The next command and an
open Admin career end it, so it adds no memory to them. Which Branch and revision the Viewer may
show is decided exactly as before, on every page.

**Another career.** A closed career drops its references to itself, so it is gone before the next
load. The collection before that load then no longer walks its history.

Measured in the managed app over HTTP with `fast`, FAX S2 W18, order buuk, branch, branch, buuk on
an otherwise idle 4-core Linux machine (`tools/gen2_phase2/viewer_pages.py`). Seconds; the pages
had equal sizes.

| | `buuk` | Branch | Branch | `buuk` |
|---|---:|---:|---:|---:|
| First page, no Admin | 42.1 | 44.1 | 44.2 | 44.1 |
| Four more pages, no Admin | 46.4 to 47.3 | 6.1 to 6.4 | 6.1 to 6.2 | 50.7 to 56.8 |
| Admin opens this career after them | 46.8 | 6.4 | 6.2 | 54.9 |
| Two pages, Admin on a Fork | 45.8, 67.6 | 6.3, 6.1 | 6.0, 6.3 | 50.5, 67.0 |
| Peak memory of the process | 5.9 GiB | 2.5 GiB | 2.5 GiB | 5.9 GiB |

Two careers, the large one above and a new one at its first week, opened in turn:

| | Branch | `buuk` | `buuk` | Branch |
|---|---:|---:|---:|---:|
| Large career, first open | 44.4 | 42.6 | 41.7 | 42.4 |
| Small career | 1.9 | 6.3 | 8.3 | 1.9 |
| Back to the large one | 41.9 | 50.6 | 49.8 | 41.3 |
| Small career again | 1.9 | 13.5 | 11.7 | 1.8 |
| Peak memory of the process | 2.3 GiB | 4.0 GiB | 4.0 GiB | 2.3 GiB |

**What remains.** A load with lent events takes 6.1 s. The window is 1,336 MB of canonical text.
Encoding every lent event again takes 2.9 s of processor time in the compiled writer (measured
beside running tests), the running fingerprint 0.9 s, their comparison 0.1 s. Restore pays this
twice, before and after its write. It could only go away by trusting the objects in memory without
looking at them. That would be a change of trust and is not proposed. Moving the running
fingerprint to a thread could save at most about 0.7 s, not tried.

An independent review by a separate agent found no way to show other content. Its three small
findings (memory held during an import, the heap after a page of an older revision, a read of a
shared variable) are fixed.

Tests: `test_viewer_pages_decode_the_same_events_once` in
`tests/api/test_gen2_managed_branch_switch.py` (both trust modes, an older revision, a command,
the Admin taking over, a Fork) and `tests/api/test_gen2_saved_reader.py`.

# The same on `buuk` without the rest of the branch (set C2)

Ported by hand onto set C1 of CP-027, without the background check and the window readers, which
are experiments. A third independent review by a separate agent found no porting error and no way to
accept other content. Three of its five small findings are fixed here as well:

- A career whose Working Draft was refused on open was not released, because the kept exception
  referred to it. `_repeat_draft` returns only the text of the reason now.
- After a Restore the page starts with new projections of played Editions, as on `buuk`.
- A Viewer page whose load fails leaves no events to the next page.

Two stay as they are. If a change of the Branch fails before the load begins, the cyclic garbage of the
career that was left waits for the next open or close. Lent events are bound to the file, the run and
their exact text, not to the arithmetic of the career: that could only differ in a file rebuilt on purpose
with the same events, which was not tried.

# Repeated Fork and Restore in a long career (31 December, CP-040)

Before they write, Fork and Restore verify the target position completely. Besides the past Finals they read
the player states (Lifecycle and Health) of every week of the career: 358 weeks and 10.5 s after five
seasons, each time.

Commit `ccba01e10`: a process remembers which weeks it has completely verified. The next check reads and
authenticates their stored bodies again, but parses only the last known week and every newer one. If stored
data does not match, the complete check runs as before and reports it the same way.

| FAX career after five seasons, `fast`, Linux, one run | Before | After |
|---|---:|---:|
| Check of the player history, first in a process | 10.5 s | 10.5 s |
| Check of the player history, every later one | 10.5 s | 0.1 to 0.2 s |
| Fork from an older position, first in a process | 30.4 s | 23.6 s |
| Restore of the same position after the Fork | 20.8 s | 10.2 s |

The Fork also gains from commit `f956009d2`. A load decodes every past Edition several times and each time builds
the plan of its Draw, only to check that it can be built: 375 different Draws, 733 builds at the open and 592 more at
the Fork. All plans would need about 250 MB, so a load keeps 128. Now the process keeps 64 bytes for each Draw that
passed, the digests of the complete binding and Draw, and digests both again at every use (`DRAW_PLAN_REUSE`, part
of `fast`). The first open gains about 2 s, which is within the noise.

- The weeks: only with `VERIFIED_HEADS=process` or `background`, so with the profile `fast`. Without it, in an audit, in a
  Replay and in the modes `stored` and `verify` everything is read.
- What stays in the first Fork or Restore after a start: 10 s of player history and about 10 s of past Finals.
  Both grow with the number of seasons.
- `test_gen2_history_audit.py`: nine forged histories and a changed, exchanged or missing week are refused also
  after an earlier successful check, with the same message.
- `test_native_canonical_knockout_contracts.py`: a load that knows an Edition refuses a change of any single value
  of its binding or Draw with the same message as before (150 values in the test, all 1,016 once by hand).

# The first Fork or Restore in a long career (31 December, CP-043)

After ten seasons the first Fork or Restore of a process verified an older position for 50 seconds. In the last
21 to 25 of them one process parsed the player states of 664 weeks while the other processors had nothing to do.

`history_readers.py`: when the verification starts, a few read-only children begin with these weeks. They run the
same function as the audit (`k27.check_weeks`) and answer only who was born when. The verifying process

- uses an answer only for exactly the digests it was given for, together with both weeks before them,
- reads and authenticates every body again at its turn, computes the running Health digest itself, parses the last two
  weeks itself and makes every final comparison itself,
- checks weeks itself that no child has begun, and repeats a week a child could not answer, so a failure is reported
  by the same code in the same order.

| Older position after ten seasons, `fast`, Linux, 4 cores, order new, old, old, new | Before | After |
|---|---:|---:|
| Complete verification | 53.1 and 49.7 s | 27.2 and 28.5 s |
| Of it the player history, after the past Finals | 25.0 and 21.2 s | 0.2 and 0.2 s |

The final form leaves the readers of past Finals their memory and may start fewer children. On the integration branch with
every finished set a whole Restore then took 32.7 s (one run, 52 s before the change), the same one again 10.8 s, with the
same roots. A child held 118 MiB.

It works only with `ARCHIVE_READERS=load` and `VERIFIED_HEADS=process`, both part of `fast`, and from 96 unknown weeks on.
A Replay, `internal audit` and every other mode are unchanged. No stored format changes.

An independent review by a separate agent found one lost refusal in the first form: a Lifecycle body damaged after a child
had read it was reported only by the next audit. It also found that a broken child could swap births between weeks and that
the children took memory from the readers of past Finals. All are fixed, with tests that fail without the fixes.

Tests: `test_history_readers.py` (real children, a killed and a silent one, the conditions of a start) and
`test_gen2_history_audit.py` (nine forged histories and damage in every week, before the start and after the answers, are
refused with the same message with and without children).
