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
- The first page after a week transition still reads the Saved entry lists again
  (0.4-0.6 s, about once a week). Left as it is.
- Windows, a real browser and careers of several seasons were not measured.
