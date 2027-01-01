# Admin page read: every open Draw once (30 December 2026)

## Finding

After each action the web client reads the Admin page twice, once after Execute and once
after Save. In W18 and W19 of the FAX season (22 actions over the HTTP routes, profile
`fast`) the page reads took 16.5 s and all Previews, Executes and Saves together 14.1 s.

One read asks for the next slot and for the blockers of both transitions. Each of the
three rebuilt and checked the Draw plan of every open Edition. Preview and Execute have
shared these plans inside one command for a long time; the page did not.

## Change

`L5Runtime.inspection_scope()` gives the page the scope of a command: Draw plans, feeder
sources and digests of terminal matches are derived once per read and used only for equal
complete current input. The opt-in memos of the profile keep their own switches. The
route, the JSON and every default stay as they were.

## Measurement

Linux, 4 cores, nothing else running. Every page state was read by the old and the new
scope in the same process, in alternating order, and the two response bodies compared.
The first page after opening is left out of the sums.

| Page states | Old | New | Equal bodies |
|---|---:|---:|---:|
| W18-W19, 22 actions, `fast` | 13.8 s, median 0.257 s | 6.3 s, median 0.122 s | 46 of 46 |
| W18-W19, 10 actions, no profile | 20.8 s, median 0.833 s | 18.1 s, median 0.686 s | 22 of 22 |
| Season end and four weeks of the next season, `fast` | 3.9 s, median 0.308 s | 2.7 s, median 0.037 s | 12 of 12 |

The last row was measured before the per-read limit was raised from 16 to 128 Draws. That
limit applies only without `DRAW_PLAN_REUSE`.

## Tests and limits

- `tests/api/test_gen2_page_read_scope.py` runs the production route: equal bodies, one
  plan per open Draw, a finished unconfirmed Edition, and an identical following
  Preview and Execute with and without an earlier page read.
- An independent review found no wrong result. It asked for the route, the finished
  Edition and the limit, all included.
- With `TERMINAL_DIGEST_REUSE=verify` or `CONTENT_GUARD=verify` and no compiled module the
  page now reports the same configuration error as the commands.
- The first page after a week transition still read the Saved entry lists again
  (0.4-0.6 s, about once a week). Solved later, see the last section.
- Windows, a real browser and careers of several seasons were not measured.

## Past weeks are not read again after each step

The page lists the completed seasons. For that it read and validated the transition record
of every past week again after each Execute and each Save, so the cost grew with the age of
the career. `SavedSeasons` now keeps what each single transition said and carries it over
the successful append of this Admin (`EditionInspection.append_scope`). Only new weeks are
read. There is no switch.

The transition directory of the Saved head is still proven completely on every read. A
write of another connection, an unexpected write of this one, a failed step, a Restore or
another career, Branch or calendar ends the kept rows, and all weeks are validated again.

| Listing completed seasons, `fast` | Old, median | New, median | Equal results |
|---|---:|---:|---:|
| End of the second season and four weeks more | 73 ms | 18 ms | 12 of 12 |
| Second season, W18-W19, 8 actions | 150 ms | 60 ms | 18 of 18 |

Both ways ran on the same state in one process, in alternating order. Other tests ran on
the same machine, so the absolute times are too high; read only the ratio. The part that
remains is the proof of the directory.

An independent review showed one real error in the first version: a write of another
connection during the read was taken as already known. The source is now recorded before
the read, and a test covers it. Corruption of the file that bypasses SQLite is noticed at
the next opening, no longer at the next page after an append.

## One reading of the Saved Entry lists

Needs `HISTORY_ON_DEMAND`, which the profile `fast` contains. The page shows Entry lists
that depend only on Saved data, but it read the last decision again after each week
transition and each Draw: 7 to 17 MB of text during one FAX season.

- An unsaved transition moves rows of the Saved window into the archive. That changed the
  key of the kept lists although the Saved career was the same. The same Saved head is now
  accepted as the same source. A write of another process still ends it.
- After a Save the lists are built again. Player, origin and status of each application
  are kept for the exact row they came from while it stays the last decision. An archived
  row is authenticated again each time. The decision itself is not kept, its objects take
  about 150 MiB at the end of the season. This applies to the first result format, which
  repeats every application of the season. A first version that kept whole decisions only
  for the second format saved nothing in the FAX career and was replaced.

An independent review found no way to show wrong or unsaved data. The Saved lists can stay
for the whole head because a transition is refused until every due decision is saved. The
review found one test whose substitute runtime lacked the newly used method; corrected.
`test_kept_saved_entries_equal_a_reading_of_every_page` compares every page of a real career
with and without the kept lists, over nine weeks, a restart and a Restore.

The whole second FAX season over HTTP (see `GEN2_PHASE2_PLAYER_SEASON_20261230.md`), same
machine, equal fingerprints after all 524 actions:

| | Before, two runs | After, one run |
|---|---:|---:|
| All | 618 / 619 s | 566 s |
| Pages after an execute | 113 / 113 s | 83 s |
| Pages after a save | 132 / 132 s | 91 s |
| of these, both pages of the 56 week transitions | 78 / 79 s | 23 s |
| Peak PSS of all processes | 4,181 / 4,296 MiB | 4,143 MiB |

## Long careers: decisions of the second format and dates of all planned Editions

The same weeks were profiled in season 2 of a career with 75 planned Editions and in
season 6 of one with 750. The pages after a Save grew most, and most of it in the Entry
overview:

- In the second result format (opt-in for new careers) the list of a drawn Edition stays in
  the decision before its Draw. Every overview decoded all these decisions again.
  `shown_decisions.py` now keeps the shown columns, the identity of each complete list and
  the closed rows, under the rule already used for the first format: an archived row is
  authenticated again each time, and only the exact row is answered from what was kept.
- Every overview and every Preview resolved the Entry dates of all planned Editions again,
  several times. `PortfolioEdition.dates()` now resolves them once per Edition object. A copy
  with another timing is another object. Nothing is stored on the Edition itself.

Season 6, 47 actions over HTTP, second format, `fast`, Linux with 4 cores, order old, new,
new, old, equal stored roots after all 47 actions:

| | Old | New |
|---|---:|---:|
| All | 49.2 / 48.9 s | 44.9 / 46.7 s |
| Pages after a save | 12.6 / 12.6 s | 9.3 / 9.5 s |
| Pages after an execute | 7.5 / 7.3 s | 7.0 / 7.1 s |
| Previews, executes and saves | 29.1 / 29.0 s | 28.6 / 30.1 s |
| Peak of the main process | 1,915 / 1,956 MiB | 1,951 / 1,956 MiB |

A career in the first format gets the dates only; that share was not measured on its own.

An independent review found that a first version accepted one kind of inconsistent evidence
the old code refused: a closed Edition still listed in the last decision while neither its
own decision nor the closing one mentions it. It is refused again and has a test that fails
without the check. The package fingerprint is still computed for every overview (about
65 ms with ten planned seasons), because the code asks for no cache
across Saved heads.

## The schedule of the next slot, once for three questions

The page after an Execute, the page after its Save and the next Preview asked for the
matches of the next slot, and the pages twice for the played qualification of each open
Edition, each time from the same frozen objects. In 22 actions of S2 every later question
was about the very same state and checkpoint. `schedule_reuse.py` gives the last answer
again for these objects only. It belongs to `DRAW_PLAN_REUSE` (in the profile `fast`), is
never used in a Replay, and its mode `verify` computes every answer again and compares: no
difference in 22 actions of a real career.

`SavedSeasons` also keeps its complete proven result over an Execute, because an unsaved
step leaves the Saved head alone. After a Save, a failed step or a write of anybody else
the directory is proven again as before.

Season 2 from W18, 47 actions, first Entry format, `fast`, Linux with 4 cores, order old,
new, new, old, equal stored roots after all 47 actions:

| | Old | New |
|---|---:|---:|
| All | 45.2 / 44.0 s | 42.3 / 37.1 s |
| Pages after a save | 6.6 / 6.6 s | 4.6 / 4.1 s |
| Pages after an execute | 7.2 / 7.2 s | 5.8 / 5.3 s |
| Previews | 10.3 / 10.4 s | 9.9 / 8.8 s |
| Executes and saves | 21.1 / 19.8 s | 22.0 / 18.9 s |
| Peak of the main process | 2,416 / 2,423 MiB | 2,426 / 2,415 MiB |

The first new run was slower in the executes, which this change does not touch, so only the
pages are a safe claim. An independent review found no wrong answer, but a closed window
that could stay in memory for weeks when no later week asked again. The kept answers now go
with the state they are about, at the end of every step. That fix came after the
measurement; it only drops values.

# Opening a tournament closed long ago (31 December, CP-044)

Closed tournaments are read from the event archive on demand. To show one of them the server read the whole closed
segment it lies in: up to 84 slots and 1.3 GB of text in a FAX career, although the tournament itself has about 80 MB.
Every slot was inflated, compared with its digest, decoded to text and only then dropped because it never names the
tournament. The next tournament of the same weeks did all of it again.

- `history_lookup.slot_editions` finds the tournaments of a slot from its authorities, which stand at the end of the text.
  It is a filter: a text it does not understand is decoded strictly as before.
- `ArchiveFacts` remembers for the digest of an authenticated text which tournaments it is about. This reader, the strict
  check of past Finals and the read-only children teach it. It lives with one open store.
- A slot known to be about other tournaments is not inflated again. Its stored bytes are read and proven again
  (`prove_row`), so damage anywhere in the segment is still reported with the same error at the same place.
- The matches of the tournament itself are decoded strictly every time, as before.

| Six tournaments of one segment after ten seasons, `fast`, Linux, 4 cores | Before | After |
|---|---:|---:|
| First tournament | 6.37 and 5.94 s | 5.61 and 5.41 s |
| The next five, mean | 5.32 and 4.98 s | 2.55 and 2.37 s |
| All six | 33.0 and 30.8 s | 18.3 and 17.3 s |

Order old, new, new, old; the bytes of all responses are equal. The first pair is older than the fixes from the review.
A short segment gains less: eight tournaments from the end of a season took 18.8 instead of 20.8 s. What remains is
mostly the strict decoding of the tournament's own matches.

It needs `ARCHIVE_FACTS` (part of `fast`). In its mode `verify` everything is
inflated and every answer compared. A Replay is unchanged, and so is every stored format.

One thing differs for a deliberately forged archive with matching digests: an invalid slot of another tournament that
names the shown one somewhere used to fail the page and is now passed over. The shown evidence cannot change, because
it is built only from strictly decoded slots bound to the confirmed state. A complete Replay
refuses such an archive, because it calculates every slot again.

An independent review by a separate agent compared old and new evidence for every selection of a small career and for a
real FAX career of 183 closed events and found no difference. It found four small things; an unhandled deep nesting, a
second copy of a large text in memory and the narrower test in `verify` are fixed. A row whose stored body is text instead
of bytes still fails with another message than before.

Tests: `tests/experiment_gen2/test_closed_edition_reuse.py`, `tests/api/test_gen2_closed_seasons.py`.

# Opening a tournament of the last weeks (1 January 2027, CP-058)

## Finding

A closed tournament keeps its matches in the active window for some weeks. Opening one of them asked the
checkpoint for `tournaments`, which are all tournaments of the window, and each of them calculates the fingerprint
of every one of its matches. In week 27 of FAX season 2 that was most of the wait. The public scores and the results
of a Saved position (`_read_played`) did the same.

## Change

- Both ask for `tournaments_for` the wanted Edition only.
- They run in the same scope as the reader of archived weeks (`_closed_week` and the compiled writer), so a model is
  fingerprinted once and by the C++ module where it is built. Nothing is kept after the read.
- No option, no change of a stored text or of an answer.

With `HELD_WEEKS` a tournament may begin before the window. Such a one is still read from the archive as before.

## Measurement

Linux, 4 cores, `fast`, one process per run, order before, after, after, before. Seconds for
`/closed-history` of one tournament, equal response bytes in all runs:

| Edition | before | after | `HELD_WEEKS` before | `HELD_WEEKS` after |
|---|---:|---:|---:|---:|
| E01 (largest) | 7.73 / 7.98 | 0.96 / 0.95 | 5.45 | 5.21 |
| B11 | 4.39 / 4.51 | 0.42 / 0.41 | 2.69 | 2.73 |
| B13 | 3.61 / 3.74 | 0.30 / 0.31 | 2.12 | 0.31 |
| B12 | 3.25 / 3.36 | 0.24 / 0.23 | 1.78 | 1.72 |
| B14 | 3.06 / 3.09 | 0.21 / 0.22 | 1.57 | 0.21 |
| D01 (archived) | 6.87 / 7.15 | 6.87 / 6.84 | 6.83 | 6.76 |

The `HELD_WEEKS` columns are one run each. The same reads through Chromium beside running tests
(`tools/gen2_phase2/browser_play.py --script browser_read.mjs`): E01 9.8 to 1.7 s, B14 3.6 to 0.5 s.

## Review and limits

- An independent review compared old and new code on six tournaments of real careers and with damaged evidence of the
  wanted tournament: equal answers and equal refusals.
- A damaged different tournament of the window no longer blocks this page. It is refused on its own page, and by every
  complete check as before.
- Tournaments closed long ago (D01) and the first ranking of an old Saved position (10 to 17 s) are as slow as before.
- Windows was not measured.

## A test that could hang

`test_gen2_match_workers.py` hung once in the complete suite. Its fixture closed a pipe while the sender thread of
the helper under test was still writing. The number of the pipe was given to the next test, whose reader took the
length of the foreign answer (315,756 bytes) and then only the 41 bytes of a greeting. A real helper is a process of
its own and never closes its pipe while it sends. The fixture leaves the pipe open now.
