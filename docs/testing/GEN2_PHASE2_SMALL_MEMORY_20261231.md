# A long career on a computer with 8 GiB (31 December 2026, CP-045)

Issue #2480. Branch `claude/project-thread-326ldy`, commits after `d3a7d9d82`. Profile `fast`, Linux, 4 cores.

## What was slow

All earlier times of the first open are from a machine with 16 GiB. The number of read-only children that check past
Finals beside the loading process depends on the free memory. Each reserved 1,280 MiB, the loading process 2,048 MiB.
Where 5 GiB are left for the program, as on a computer with 8 GiB and Windows, only one child started instead of three.
A career after ten seasons then opened in 229 s.

## Change

A child only answers which matches a valid slot contains, but it built the models of all matches of the slot at once.
`slot_parts.py` validates one match after the other:

1. The text is cut into the matches and the rest. Each match is validated by its own strict model, two levels deep as
   inside its slot, because the parser limits the nesting. Only its five identity fields are kept.
2. The rest, with an empty list of matches, is validated by the strict slot model.
3. The checks of the slot over its matches (order, no duplicate, scheduled, owner, frozen snapshot) run in the slot's own
   `canonical_evidence` on the five fields.

If all pieces are complete JSON values and the rest is a complete document, the whole text is exactly this document with
these matches, wherever it was cut. A rest that could repeat the member `accepted` is not decided this way. Everything
not decided, also every invalid slot, is validated as a whole as before, so failures are reported by the same code.

| Largest slots of ten seasons, one child | Whole slot | In parts |
|---|---:|---:|
| 80 matches: peak memory, time | 742 MiB, 1.66 s | 251 MiB, 1.43 s |
| 60 matches: peak memory, time | 752 MiB, 1.39 s | 271 MiB, 1.02 s |

A child held at most 381 MiB in the open of ten seasons, 429 MiB in a separate run over 70 of the largest slots. The three
kinds of children that use this now reserve 640 MiB: those of a load, of Finals admission and the one working ahead of it.

## Result with 5 GiB for the program

| | Before | After |
|---|---:|---:|
| First open after ten seasons, quiet machine | 229 and 233 s | 132 s |
| Peak of the loading process during that open | 1.5 GiB | 0.9 GiB |
| All processes together during that open | 2.3 GiB | 1.8 GiB |
| First Restore after it, one run each | 54.6 s | 49.3 s |
| Finals admission in season 2, one run each, short session (see CP-050 for a whole season) | 42.7 s | 6.4 s |
| Season 2 from W19 to W56 with the Finals, one run each | 385 s | 338 s |

The rows from Restore on are from the first form, where only the children worked in parts. Its opens took 138, 141 and,
from a cold file and beside tests, 198 s. Now the loading process validates its share of the past in the same way.

The same open with 14 GiB, order new, old, old, new: 131.8, 141.6, 133.5 and 127.1 s, peak of the loading process 0.9 instead
of 1.5 GiB. With enough memory the change saves mainly memory.

The opened state and the digests of the played career are the same. Admission gains because the child that works ahead of
it never started before: it needed 4.5 GiB of free memory beside the career, now 2.8 GiB. One core was busy with tests
during the played season and the Restore.

## How 8 GiB were simulated

A control group limits the program and its file cache to 5 GiB, and the free memory the program sees is this limit minus
the resident memory of its processes. There is no swap. It is not a real computer with 8 GiB, and not Windows.

## Review and tests

An independent review by a separate agent tried to have an invalid slot accepted, with 45 crafted texts and 916 random
changes of real slots. It found one way: the parser limits the nesting, and a match alone was two levels less deep. A
deliberately built record with a correct digest could use that. It is closed and tested for both sides of the limit.

`tests/experiment_gen2/test_slot_parts.py` compares both ways for every slot of a small real career and for more than a
hundred single changes, the checks over all matches, broken cuts, repeated members and the nesting.

## CP-046: match helpers beside a full parent

The children that play matches started only with 1.9 GiB of free memory: 1.5 GiB for later growth of the simulating process
and 192 MiB for each of at least two children. The figures below show that both were too careful for a long session.

- A simulating process in a long session holds 3.05 to 3.26 GiB from season 7 on and hardly grows any more.
- A child holds about 65 MiB, in season 10 57 MiB, shared pages included.

With 5 GiB for the program this leaves about 1.8 GiB, just below the limit, and all matches were played by one process. The
children now need 512 MiB to stay free and 128 MiB each, that is 768 MiB for two and 1 GiB for four. A slot that finds no
room is no longer the last one to ask. How matches are distributed is unchanged.

| Four or three tournament weeks, order as measured | Before | After |
|---|---:|---:|
| Season 2, W19 to W22, limit 2,400 MiB, old new new old: 2 children before, 4 after | 36.3 and 36.3 s | 32.3 and 33.2 s |
| Season 10, W20 to W22, 1.86 GiB free at the start, new old old new: 0 children before, 4 after | 38.1 and 36.0 s | 28.7 and 26.7 s |

A freshly opened career in season 10 holds only 1.7 GiB. There the children started before this change too. The digests of
the season 2 runs are the same. The season 10 runs begin with a Restore whose new revision has its own name, so their
digests cannot be compared; the results of the children are compared by the tests of this module.

## CP-050: Finals admission after a season in one session

The 6.4 s above came from a session of a few weeks. In CP-049 a whole second season was played in one session, and with the
same 5 GiB admission took 27 to 28 s. The simulating process then holds 2.7 GiB or more, about 2.1 GiB are free, and the child that
works ahead asked for 2.8 GiB. From the middle of the season on it did not start any more.

It now asks for its own 640 MiB and 768 MiB that stay free. In these runs it held at most 324 MiB. What it validates, how the
answers are used and the limit for the whole process tree are unchanged.

| Season 2, 524 actions through the Admin, 5 GiB | `buuk` | Composed tree | with this change |
|---|---:|---:|---:|
| Finals admission | 53.8 / 50.7 s | 27.8 / 27.1 s | 4.9 s |
| All actions | 971 / 977 s | 618 / 580 s | 539 s |
| Largest process tree | 3.4 / 3.2 GiB | 3.2 / 3.1 GiB | 3.2 GiB |

Order: composed, `buuk`, `buuk`, composed, then one run with the change. Equal fingerprints after all 524 actions. The
difference in the last row of times is larger than what admission explains (22 s), the rest is noise between runs. Linux,
four cores, limit by a cgroup. Windows and a real computer with 8 GiB were not measured.
