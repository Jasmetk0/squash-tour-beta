# Historical native Finals awards after rolling-ranking expiry (#2319)

Stacked on #2318 `3cc44b571b19f5872eb9fd6096c9ac1ba8d33236`.
Production code: `1dc894e914264adc250b144ffde230b485d0dddb`.

## Defect and implementation

The L5 live ranking summary is intentionally pruned as new Editions close.
It is not a permanent source of all ranked awards. Rebuilding the historic
Finals Race at reopen from `ranking_results(...historic_cutoff...)` can
therefore lose the already-expired, originally published feeder awards.
The underlying closed `tour.results` sequence still holds them.

Add a generic read of the exact selected, published Edition results from
the authenticated archive and current confirmed window. It authenticates
the existing closed result projection, verifies the live summary against
its source if present, decodes only the requested closed Edition records,
scopes terminal event reconstruction to requested active Editions, checks
the actual Run calendar and Saved cutoff, and refuses duplicate, missing
or not-yet-published awards. The stored Finals receipt must still match
the rederived Race and exact field (including complete awards/terminal
source authority and direct winners). No stored schema, seeds, sport
rules, ranking expiry policy or prior revision identities are changed.

The live-ranking path remains unchanged. This closes a correctness gap,
not a measured performance gain; historical verification still authenticates
the closed archive.

## Verification to date

- [50621712764](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50621712764):
  real W52 synthetic Finals through following-season W13 and independent
  replay passed; benchmark runner acceptance passed (20.61 s).
  The initial focused unit lane failed because the uninitialized test
  fixture lacked the ordinary live ranking cache attribute. No production
  behavior was relaxed.
- [50621833253](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50621833253):
  53 focused tests passed (3.08 s), including the real SQLite expired
  archive read, post-read deletion rejected, duplicate player awards rejected,
  scoped active Edition projection and draft refusal.
- Initial baseline [50621715832](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50621715832)
  also passed (95.71 s): progressing the clock alone did not prune the old
  summary, since pruning occurs when another Edition closes. The stronger
  acceptance at `fd20d4763d2e7e254fb742a1b7bc93d760d32b64` adds a real
  next-season W14 Edition and requires SQLite's actual rolling summary
  to retain only that later Edition before physical reopen and replay.
  Baseline [50622124026](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50622124026)
  and candidate [50622125998](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50622125998)
  completed: old implementation failed on physical reopen in 327.24 s with
  `Finals award differs from published contribution`, wrapped by
  `Finals admission differs from the exact cutoff sources`; the corrected
  implementation passed the same real career and independent replay in
  343.07 s. The actual SQLite summary eviction is verified, not inferred
  from ranking age. No private FAX data were used.

## Follow-up

Full private W61 1,040-player acceptance of the new native 76-edition
reference remains outstanding. The old Antigravity run was useful evidence
for the 75 ordinary Editions, history window and memory pressures, but
did not persist Finals into the native ledger. No private career is uploaded
or modified here.

Multiple Finals reservations still require versioned package/entry ownership
and explicit scheduling order. In particular, the current Portfolio appends
its one Finals after ordinary Editions; if later-season ordinary Editions
exist before it in sequence order, prefix closure can keep a completed
earlier Finals (and associated slot history) open until those later Editions
close. Do not silently change historical schedule/replay identities; design
an opt-in versioned chronological ordering before expanding hybrid ownership
to the 25-season reference.
