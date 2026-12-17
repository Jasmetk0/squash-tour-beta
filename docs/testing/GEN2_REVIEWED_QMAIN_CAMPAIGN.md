# Reviewed native Q/Main campaign composition

`native_qmain_reviewed_campaign.v1` is an explicit Category source for native
synthetic Q/Main. It composes 2–12 separately reviewed pair windows on the
exact W52 Run calendar. It does **not** make arbitrary Edition geometry,
external package data, or cross-season play admissible.

| Frozen template | Existing exact pairing |
| --- | --- |
| `same-week-standard.v1` | Two standard 4/4/1 same-week Editions sharing their exact slots. |
| `same-week-padded.v1` | Two 13 Main / 12 Q / four-qualifier v4 Editions sharing their exact slots. |
| `shared-qualification.v1` | 4/4/1 same-week and next-week Main sources share their Q slots. |
| `shared-qualification-main.v1` | 8/4/2 same-week and 4/4/1 next-week Main share the exact Q/Q and Main/Q slots. |

The Create preview verifies that every original entity is self-contained and
owned by the exact source scope. Entities group by announcement date; a
window matches exactly one existing validator. Distinct Edition IDs, complete
round/point tables, chronological non-overlap from review through play, and
the legal same-season bounds all apply. The native origin freezes each
template name, review week and member fingerprint; reopening/replay derives
the same plan from the authenticated Package rather than from mutable live
configuration. Earlier package scopes retain their previous shapes and
evidence. Availability remains explicit Linux CLI/native Tour development,
not a new default or acceptance of any #2258 external source.

Both Edition fields still require independent clean Saved approvals in the
same review week. They may not book the same player in that window. Active
professional participants may legitimately re-enter a later non-overlapping
window. Draw, BYE, seeding, played results and publication use the existing
match ledger; no separate tournament executor was added.

The acceptance fixture generates the standard, mixed, mixed-geometry and
padded windows at W4, W12, W28 and W52, plays 8 Editions / 79 actual matches,
and checks closing ranking publication at S2 W1 and independent replay.
The reusable helper can also author a separately reviewed later-year window
and can retain a third Run year for proving both first and second closing
publications; calendar carry-over alone is not a played season.

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/experiment_gen2/test_native_qmain_reviewed_campaign.py \
  tests/api/test_gen2_native_qmain_reviewed_campaign.py
```
