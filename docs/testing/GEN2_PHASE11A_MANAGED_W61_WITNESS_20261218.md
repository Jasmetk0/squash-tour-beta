# Phase 11A: managed native W61 season-boundary witness

This is **a small generated test career on the FAX clock**, not a reference FAX
calendar or 80-edition product acceptance. Uses the existing built-in World
source and the existing, explicitly generated same-week v2 Category fixture.
No approved tour fixture, point schedule, licensing or RNG policy is changed.

The exact backend key `synthetic-fax-clock-w61-v1` is available only through
the managed exact-profile endpoint. It is not in the default Admin catalogue,
so no stock UI, W52 choice or pre-existing creation receipt changes. The
backend owns the fixed profile including its 61-week calendar starting at Year
Week 37. The reviewed synthetic qualification and main draw are both in S1
W61; no inference about authentic W61 timing or FAX points is made.

Opt-in run against the exact product slice:

```bash
PYTHONPATH=src:. python -m pytest -o addopts= -q -p no:cacheprovider \
  tests/api/gen2_managed_fax_clock_acceptance.py
```

Actual Linux/Python 3.11.18: **1 passed in 34.62 s**. Native Preview and
creation produced an L5-only SQLite, traversed S1, played six real matches
(two rounds of qualification and Main; actual qualifier fed Main), confirmed
and published points after the explicit Season Transition to S2 W1. A
plain Week Transition correctly refused the season boundary; the witness
uses the existing explicit command, not a bypass. Cold-reopened after the
qualifying Save and after S2 publication. Restore to the qualifying
revision preserved the original S2 ranking and resumed the correct Main
slot. SQLite integrity and foreign-key checks passed; the reached
post-Restore branch replayed **68 steps without an anchor**. This is
not equality of weekly growth across differently signed continuations.

Remaining production scope is the exact authorized FAX package and known
real checkpoints, including authentic early announcement authority,
qualification point tables, longer/parallel formats and approved
reference acceptance. Existing reviewed source policy remains unchanged.

W52 control: the existing managed reviewed draw passed (including its pinned
previous source and Preview fingerprints). The separate catalogue inventory
test is already red on exact #2262 `7615b038`: its expected set omits the
existing Auto Entry and Entry Portfolio profiles. Reproduced the exact same
two extra IDs both on #2262 and here. The new exact-key W61 profile is absent
from both ordinary catalogue payloads and is not the reason for that failure.
