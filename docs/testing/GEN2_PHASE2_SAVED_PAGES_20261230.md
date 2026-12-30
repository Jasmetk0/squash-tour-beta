# History pages of a Saved position (30 December 2026)

Issue #2480, section 7.3. Base `buuk` a67574fa6, branch `claude/project-thread-326ldy`.
Tool: `tools/gen2_phase2/saved_pages.py`.

## What was slow

A FAX career at the end of its first season (629 revisions, 76 Editions), profile `fast`,
pages read in the server thread. Seconds, one page at a time.

| Page of a Saved position | First | Again on `buuk` | Again on the branch |
|---|---|---|---|
| Entry list, newest position | 4.7 | 4.9 and 4.7 | 0.03 and 0.02 |
| Entry list, middle of the season | 15 to 18 (opens the older revision) | 3.6 and 3.4 | 0.02 |
| Entry list, early position | 9 to 10 (opens the older revision) | 0.50 and 0.48 | 0.02 |
| Results of one player (four Editions) | 13 to 14 | 0.1 to 0.2 | the same |
| Results of one Edition | 5.3 to 6.0 | 0.02 | the same |
| Results of one player after the next Save | 12.8 | read again in full, 12.6 | 0.24 to 0.27 |

The first five rows are one ABBA series of two runs per version on an otherwise idle
machine. The digests of all six page kinds at all three positions were equal in all four
runs. The last row is one run of the branch (`--save 3`); its 12.6 s is the same page with
all kept evidence dropped, with an equal digest.

## Causes and changes

1. The Entry list proved every listed Edition by its own complete Saved decision (about 60)
   on every opening. `ShownEditions` now keeps the list and its proven rows in the kept
   reader of the exact position.
2. After each Save a page of the newest position decoded its closed Editions again. It now
   asks the cache the Admin already has (`ClosedSeasons`), which survives an append of this
   Admin and nothing else. After any other write each page reads its own Edition strictly,
   until the next overview.

Neither changes what is checked the first time, any stored byte or any command. Readers of
older revisions keep using only their own archive.

## Editions finished in the open Admin

The first page of a closed Edition decodes its slots strictly, 1.4 to 7.8 s here. An
Edition that was played in the open Admin had already been projected from its validated
live objects in every overview. `LiveEvidence` now hands the last projection to
`ClosedSeasons`, which adopts it when the closed authority has exactly the same digest and
the cache only saw an append of this Admin.

Played through the Admin on copies of the FAX career, two processes at once: five week
changes closed ten Editions, all ten were adopted, every row was equal to its strict decoding, and
the first detail page took 3 to 15 ms. After a restart, a Restore or any foreign write the
archive is decoded as before. The page then shows what this process computed and saved, not
what it read back from the file. That was already so for an Edition whose week is still open.

## Rejected: reading the four Editions of a player page at once

Same machine, page of four Editions, spawned readers, peak PSS of the whole tree:

| Readers | Time | Peak |
|---|---|---|
| none (today) | 12.9 and 13.7 s | 1.2 GiB |
| 2 | 9.1 s | 2.8 GiB |
| 3 | 8.3 s | 3.5 GiB |
| 4 | 7.5 and 7.9 s | 3.9 GiB |

Results were equal. Four seconds are not worth 1.6 GiB on a computer with 8 GiB.

## Limits

- The first opening is as slow as before. It is the strict decoding of the played slots.
- In the Viewer the kept rows belong to an exact revision. As with match results already,
  damage of the file after the first page is found when the revision is loaded or its
  evidence is read again, not by a page answered from memory.
- The walk through all 629 revision headers costs about 20 ms a page. It is not changed.
- Linux only. No browser and no Windows measurement.

## Tests

With the profile `fast`, 154 Gen II test files on the previous head `deedbb660`: 2,037
passed, 16 failed. The same 16 fail on a clean `buuk` with `fast`; the ones examined assume
that the profile is off. After the change, on `3da2847c5`, the two changed test files and
the managed history, Saved entries, Viewer and closed Edition tests were run without the
profile (all passed, two browser tests skipped) and with it: three files have the same six failures
as `buuk` with `fast`. The new test cases cover a Save, an own and a foreign write, a freed
cache, an older revision and a refusal.
