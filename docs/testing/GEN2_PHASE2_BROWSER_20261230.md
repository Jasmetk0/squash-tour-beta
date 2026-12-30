# Clicks in the real Admin page (30 December 2026)

Issue #2480. `buuk` a67574fa6 against branch `claude/project-thread-326ldy` at 2c705e1e9, both
with the profile `fast` and the same built web client. Linux, 4 CPUs, headless Chromium.
Tool: `tools/gen2_phase2/browser_clicks.cjs`.

The career was created by the managed app (FAX reference season, 1,040 players), played to
the end of ordinal week 78 and copied for each run.

## Nineteen steps, 57 clicks

Review, Execute and Save of one week change and eighteen slots. Order `buuk`, branch, branch,
`buuk`; nothing else running.

| | `buuk` | Branch |
|---|---|---|
| All clicks | 37.8 and 34.2 s | 30.1 and 25.6 s |
| of it page reads (`GET calendar-tour`) | 15.9 and 14.4 s | 6.8 and 5.7 s |
| of it commands (preview, execute, save) | 19.5 and 17.4 s | 20.8 and 17.6 s |

One click needs only 30 to 90 ms beyond its server requests. The browser is not the bottleneck.

## Opening the career in the middle of a season

Request `opening-status`, six new processes in the order branch, `buuk`, readers, readers,
`buuk`, branch. Peak is the PSS of the whole process tree.

| | Time | Peak |
|---|---|---|
| `buuk` | 50.0 and 46.1 s | 2.4 GiB |
| Branch | 47.4 and 47.5 s | 2.3 GiB |
| Branch with `SQUASH_GEN2_WINDOW_READERS=1` | 30.4 and 29.7 s | 3.4 and 3.5 GiB |

In the click series the branch opened in 53.9 and 53.4 s against 50.4 and 48.7 s. The separate
series does not confirm a difference. `WINDOW_READERS` stays off and outside the profile.

## A page request nobody asked for

Between two tournaments the page follows no Edition, so `followedEdition` in
`web/src/pages/gen2/ManagedTourCareer.tsx` falls back to the first Edition of the season. That one
was closed long ago, and `useSelectedClosedEdition` immediately reads its matches. After opening
this career the read took 2.5 to 3.3 s, and the first Review waited behind it: 4.5 s in the first
`buuk` run instead of about 1.8 s. The client belongs to the coordinator and was not changed.
Possible fixes: read the evidence only for an Edition that the operator has picked, or fall back
to the next Edition that has not been played.

## Limits

One career, one place in the season, one machine. No Windows, no visible browser window, no
computer with 8 GiB.
