# Phase 10F: exact neutral Q/Main with padded brackets

The original v1–v3 Edition inputs and their Saved sources keep the same
geometry, clocks, hashes and draw algorithms. The new authored
`native_qmain_edition.v4` fixture is deliberately bounded: 13 real Main
entrants and 12 real Qualification applicants feed four Q places. Main
has 16 physical positions (three initial BYEs) and four canonical seeds.
Q1–Q4 each have three real entrants, four physical positions, one seed
and one initial BYE. The approved field therefore contains 21 distinct
eligible professionals, not 28 physical positions and not invented
players. Eight Q matches and 12 Main matches are real play.

This isolated Category uses `native_qmain_adoption.v4`,
`native_configured_qmain_player_draw.v3` and
`native_canonical_draw_binding.v5`. It reuses the already versioned
padded Draw Input v12 and `padded_qualification_sections.v3` algorithm,
the canonical Feeder plan, Global Slots and Ranked point authority.
The runtime approves and signs the actual field, not user-supplied Q
winners. BYE nodes have no MatchEngine record and produce no real win.
Under Master §§15.4/18, a player who loses their first actual match
after a BYE gets the first-round points for that draw component.

The full local fixture plays at W52 in a generated W52 Run, cold-opens
after the Q Save, matches actual Q1–Q4 winners to their frozen Main
slots, and proves no Season Transition while Main is unfinished.
After real terminal confirmation, the points first publish in S2 W1
and the completed season remains visible on a fresh process. An audit
from origin, without an anchor, and separate inspection of the complete
20 Match records are required. No historical ATP or FAX data was used.

Master §6.8 forbids one Edition crossing the season boundary. The
separate CLI negative rejects S1 W52 Qualification + S2 W1 Main
before a career database is created. This does not forbid S1 W52 play
from appearing in the first Official ranking of S2. A separate six-match
case uses a W52 calendar starting at Year Week 2: Qualification plays
in Season Week 51 / Year Week 52, then Main plays in Season Week 52 /
the next calendar Year's Week 1. Both phases remain in S1; the points
first count in S2 W1. It cold-opens from the Q Save and again after
publication, and independently replays all 58 commands from origin.

```bash
PYTHONPATH=src:. python -m pytest -q \
  tests/experiment_gen2/test_native_qmain_padded_inputs.py \
  tests/api/test_gen2_native_qmain_padded.py
```

This is a neutral synthetic Package fixture and a native CLI/HTTP proof,
not browser package discovery, arbitrary bracket admission or product
acceptance for a historical Package.

## Two separately approved Editions in the same week

The new explicit Category scope `native_qmain_padded_pair.v1` admits exactly
two of these v4 Editions in the same W52 review, announcement and play
weeks with identical physical round-slot schedules. Earlier Category
scopes do not accept this pair. Each Edition's 21 professionals are
approved separately from a distinct exact Saved base; both approvals
are mandatory and simultaneous fields cannot share players. Both source
bindings and receipts remain authenticated after compaction.

The loopback fixture plays eight, eight, ten, eight, four and two actual
matches across the six original Global Slots. It cold-opens after the Q
Save, checks the 40 complete Match records, confirms both Editions and
publishes points from both disjoint fields in one Official ranking. There is one unchanged pre-slot
checkpoint across each group of simultaneous matches. Full anchor-free
replay checks 14 commands. Test fixture `PaddedPairCase` also provides
reusable creation, Saved approval and slot-play helpers with a default
80-player synthetic pool, at least 42 distinct active professionals, and
an explicit `play_week`.

A separate reduced order-invariance proof copies one exact Saved W4
input and plays only the first shared slot: eight Qualification matches
in one batch versus eight individual matches in reverse order. Both
copies Save and cold-open against an identical frozen snapshot.
All eight full Saved Match record hashes and the final sporting checkpoint
agree, although the administrative Save heads differ. The original source
remains unchanged. The existing RNG policy is used on both arms.

```bash
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_native_qmain_padded_pair.py
```
