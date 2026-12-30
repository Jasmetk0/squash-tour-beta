# A whole season through the Admin (30 Dec 2026)

What does all work of this branch save a player together? The second FAX season (W5 to the
Finals, 524 actions) was played over the HTTP routes of the Admin. Every action is a
preview, an execute, the page, a save and the page again. Then the career was closed and
opened. Both versions used the profile `fast`.

`buuk` a67574fa6 (A) against this branch at 94ac8ee32 (B), order A B B A. Linux, 4 cores,
16 GiB, nothing else running. Server time only, no browser.

| | A1 | B1 | B2 | A2 |
|---|---:|---:|---:|---:|
| All, s | 925 | 618 | 619 | 816 |
| Preview, execute, save, s | 455 | 373 | 373 | 394 |
| Pages, s | 470 | 245 | 245 | 422 |
| One action, median / p90, s | 1.47 / 3.32 | 0.93 / 2.32 | 0.93 / 2.33 | 1.26 / 2.85 |
| Opening the finished season, s | 26.2 | 20.3 | 18.9 | 22.1 |
| Peak PSS of all processes, MiB | 4,211 | 4,181 | 4,296 | 4,210 |

A1 was about 13 % slower than A2, also in parts this branch does not touch. Counted against
A2 the branch saves 24 % of all, 42 % of the pages and 5 % of the commands.

Saved root, Checkpoint and Tour fingerprints after each of the 524 actions are equal in B1,
B2 and A2. A1 cannot be compared: the Admin names each Save with a random `uuid4`, which
enters the later fingerprints. The tool replaces that name by a counter since B1.

Repeat it on a copy of a career with `tools/gen2_phase2/player_season.py`.

## Without the profile, as the app runs today

The first three weeks of the same season (W5 to W8, 39 actions), same tool and machine.
`buuk` a67574fa6 (A) and this branch at a74f8a1b6 (B). Order: A B B A without a profile,
then one run of each with `fast`.

| | A, no profile | B, no profile | A, `fast` | B, `fast` |
|---|---:|---:|---:|---:|
| All, s | 262 / 267 | 236 / 244 | 51 | 35 |
| One action, median, s | 4.4 / 4.3 | 3.9 / 4.0 | 1.1 | 0.8 |
| First opening, s | 33 / 37 | 30 / 38 | 2.6 | 2.2 |
| Opening after W8, s | 36 / 40 | 35 / 37 | 8.1 | 7.2 |
| Peak PSS of all processes, MiB | 5,363 / 5,338 | 5,316 / 5,388 | 1,650 | 1,613 |

The fingerprints after each action are equal in all six runs, so the profile changes neither
the sport nor the saved career. Switching it on is by far the largest gain a player can get;
the work of this branch adds about a third on top of it. Not measured here: Windows and the
later, larger weeks. A whole season with `fast` peaks at 4.1 GiB.
