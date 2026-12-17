# Phase 10C: configured native Q/Main

**Synthetic engineering candidate, not package or release acceptance.** Start
from the isolated W61 pilot at `bd7f7424fa3b32dbe8a279d7a1e9776846daacd4`
and keep that version readable and replayable. Historical research and
edition approvals remain in #2258; unrelated runtime stabilization remains
in #2261. Neither is included in this branch.

## Contracts

- A new authored configuration uses the existing canonical Category
  document, actual reviewed preview/confirmation and the stored versioned
  configuration. Unreviewed scope or caller-supplied winner or eligibility
  flags cannot become a Draw.
- Calendar width, geometry, explicit round slots, and point stages are
  validated together. The package does not choose hidden historical defaults.
  The shared Entry and Draw define positions, the shared frozen slot
  machinery owns matches, and the shared Ranking rules publish actual awards.
- W52 publication and validity use the actual Run clock. Preserve the
  earlier W61 pilot's source, point and canonical serialization behavior.
  A saved configuration with no following publication week is not valid.
- No new RNG policy, full historic calendar sources, or changes to
  existing supported stock Viewer/Admin routes.

## Reproduce

From the checkout's existing locked Python environment:

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/api/test_gen2_native_qmain_composition.py \
  tests/api/test_gen2_native_qmain_pilot.py
```

The W52 case uses real native creation and a real L5-only SQLite file.
It picks professional entrants from the published saved roster and
checks the configured Q winners enter Main while Q losers do not.
Negative checks cover foreign, duplicate, incomplete lists and invented
qualification winners. It confirms the actual ranking in the next week,
opens the Saved Q and finished states in separate OS processes, and runs an
independent anchor-free CLI audit. The original W61 test keeps separate
coverage for source and child after Restore/Fork.

## Subsequent evidence boundaries

Same-week proof does not make cross-week play safe automatically. The
global scheduler's candidate window, L5 closed-event retention, the
frozen source plus physical week and slot evidence, and terminal ranking
publication must all agree. Keep those invariants rather than skipping
a Q week or substituting a generated participant. Do not equate an
unexecuted format or a freely authored ATP example with an enabled package.

## Stage 4: a second played geometry

A separate W52 fixture uses 4 Main entrants, one four-person Qualification
section, one qualifier and seven distinct professionals. It plays 3 real
Qualification and 3 real Main matches, asserts exact 1/2/7 Q stage awards and
next-week publication, saves after Qualification and independently replays all
commands. The optional explicit Main seed count may only confirm the existing
standard, not introduce a historical override.

The first live attempt correctly stopped at adoption: ordinary single-section
Draw retains unsectioned physical match IDs, while the neutral source labeled
its logical feeder Q1. We kept exact Draw replay, node bytes and seed identity,
verified the ordinary single-section topology, and mapped only its logical
feeder alias. The full retry passed (29.26s); this does not change legacy
multi-section FAX or W61 pilot fingerprints.

## Stage 5: consecutive-week W52 Q/Main

A separate Category entity v3 and canonical Draw binding v4 pin each full
physical round position: Q on W4 slots 1/2, Main on W5 slots 1/2. The normal
frozen-slot reader validates accepted Q while advancing the same Edition;
the terminal result and Ranking date come from Main, not the first Q slot.
The historical match IDs, hash scheme and sporting RNG policy are preserved.

The synthetic scope is one 4 Main / 4 Q / 1 place Edition, exact consecutive
weeks of one season, ordinary authenticated Admin reads. Do not select
experimental cooperative/ActiveRead v2 for this new cross-week shape:
it has its own one-week scanner and is explicitly not supported here.
The normal closed-evidence reader keeps only the relevant pending slot
history, not arbitrary precomputed results. The two earlier same-week
binding versions keep their existing readers and policy.

The live test rejects leaving W4 with no Q or with Q only partially played,
recovers the mid-Q Saved state, finishes Q then reopens W5 before Main,
and reopens W6 with all six historical rows at the original physical
weeks/slots. Points appear only after Main. A child fork restores completed
Q at W4, actually plays the first Main slot from that inherited feed,
and source and child each independently replay from the native root.
This is not season-spanning or arbitrary historical calendar support.

## Stage 6: two reviewed editions share one W52 slot ledger

One explicitly authored Category may contain two distinct same-week W52
4/4/1 v2 entries with the same round positions. Each edition has its own
reviewed field and its own already-authenticated Saved source, both in
the required common approval week. The second approval rejects a reused
entrant; progression rejects a missing saved approval. One global scheduler
runs both. Cross-week packages were not included in this paired configuration.

The fresh L5 fixture prepares two disjoint seven-person groups and copies its
one reviewed W4 start. Two real arms play 12 matches each: batch Next Slot
versus the reverse order of individual matches **inside the same slot**.
All complete accepted match hashes (rallies, timeline, stamina), one common
frozen checkpoint per shared slot, and published Main and Qualification
points match between arms; both independently replay, and the original
Saved fork input is unchanged. Actual proof: 1/87.28s. All 43 focused input
tests passed. The experiment does not claim general parallel command
ordering, a speedup, or arbitrary overlapping editions.

## Stage 7: two real W52 seasons, recurring pairs, expiry and Restore

A separate four-edition source manifest groups two reviewed 4/4/1
Editions in Season 1 and two distinct instances in Season 2. Within each
overlap the fields stay disjoint; professionals may genuinely enter again
the following season. This is a fixed authored two-season calendar, not
general recurrence or automatic creation of new editions.

The real native career crosses **two 52-week season transitions** and
reaches S3 W2. Season 1 publishes at W5. The second pair plays one week later
the following season: at S2 W4 the old points still count, at S2 W5 the old
points are explicitly expired and ranking points are zero, and actual S2
Main results publish at W6. The four archived editions each expose six
real matches and both season completions survive restart. A child restores
the exact S1 Saved ranking and source head is unchanged. The source and
restored child independently replay **121 commands each** from root.

Exact live test `tests/api/test_gen2_native_qmain_season_campaign.py`:
1 passed in 105.68s; 96 focused source and canonical-domain tests also
passed (four pre-existing enum warnings). This is synthetic sport on a
real W52 chronology, not a fully populated ATP or FAX season, package-rights
approval, ordinary Admin integration, or a performance comparison.
