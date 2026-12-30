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
- Another career, not another Branch, still opens from the beginning, now without the memory
  of the one that was left.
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
