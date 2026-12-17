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
from appearing in the first Official ranking of S2.

```bash
PYTHONPATH=src:. python -m pytest -q \
  tests/experiment_gen2/test_native_qmain_padded_inputs.py \
  tests/api/test_gen2_native_qmain_padded.py
```

This is a neutral synthetic Package fixture and a native CLI/HTTP proof,
not browser package discovery, arbitrary bracket admission or product
acceptance for a historical Package.
