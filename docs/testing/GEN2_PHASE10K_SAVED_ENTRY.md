# Historical published Entry lists in managed Gen II

Inside a managed Run, load **Saved revisions**, select a revision, and open
**Published Entry lists**. Open an Edition to see its paged published
applicants and the calendar week/slot of the last available publication.
"Applied in Main Entry window" is the origin of the application, not admission
to the Main Draw. Provisional and confirmed applications remain distinct.

This uses the existing authenticated `sport-history` read surface with
`kind=entry-editions` and `kind=entry-applications&edition_id=…`. Both reads
bind the exact branch, revision and content root. The revision is read through
the authenticated immutable probe, never the active Working Draft. No list is
shown for an unannounced Edition or one that had no completed decision slot at
the selected position. A later draw, commitment, or application cannot appear
when reading an earlier revision. Each Edition keeps the week and slot of its
own last published list; another Edition’s later slot is not attributed to it.
No priority order is inferred from internal
storage order; displayed applicants are ordered by the historical public name.

Only the already published portfolio facts are projected. There is no new
store, mutation, extra private exposure, or guessing from an unrelated legacy
tournament. This is a publish-safe read used in the Managed Saved-history UI;
the separate stock Viewer is unchanged.

The regression executes an actual decision in an owned 72-player synthetic
portfolio, reads the old revision while that decision is only in the Working
Draft, signs the Save, advances through two later draws, and reopens the same
SQLite database. The old list and its historical page remain identical; a real
Chromium smoke opens the older list from the managed UI with zero writes.
