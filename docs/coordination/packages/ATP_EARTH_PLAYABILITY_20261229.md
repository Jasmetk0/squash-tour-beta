# ATP Earth playability · 29 December 2026

Review branch `review/atp-earth-playability-20261229` starts at
`a67574fa6f28b89820ff3126b68d9f07d05cae7f`. Results here are local. Radim owns
the sporting decisions and merge. The [22 December decision](../GEN2_COORDINATION_CHECKPOINT_2026_12_22.md)
requires approval of versioned templates with exact edition sets and explicit
exceptions. Two historical seasons are a milestone towards 27.

## Frozen Main replacements and Finals

* **Reproduced on the merge.** Two Lucky Losers filled the saved physical
  places of one direct player and one qualifier. The event produced 11
  awards. Finals compared those awards with the 12 original applicants
  and rejected admission with HTTP 409. Player history also listed a
  zero-match result for the withdrawn direct player.
* **Change.** For a frozen template repair, Finals validates the successor
  against the original draw and counts unique concrete players in Q and
  the repaired Main. Player history uses those same saved places. Cases
  without this repair retain their existing field and award checks.
* **Evidence.** The synthetic W52 case completed 6 Q and 5 Main matches
  (538 rallies), published 11 results, admitted 8 finalists and completed
  12 group and 3 knockout matches. Both replacements retained Q points.
  The withdrawn qualifier retained Q only. The withdrawn direct player
  received no result. On a stopped copy of the affected save, player
  history changed from 1 row to 0 for that player and remained at 1 for
  the other three. This exercises the existing equal-points Race.

Run from the repository root with the pinned Python dependencies.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_saved_template_seats.py::test_finals_after_a_direct_and_a_qualified_main_withdrawal \
  tests/api/test_gen2_ordinary_template_finals.py
```

## Historical boundary

The [source and review handoff](https://github.com/Jasmetk0/squash-tour-beta/blob/178ea2b410c5fdf4beeca47bdd0f081ba36c1035/docs/coordination/packages/ATP_PACKAGE_ACCEPTANCE_HANDOFF_20261228.md#L649-L825)
identifies 130 ATP events and eight separate Slams in 2000–01. The
calendar preview found 130 dated ATP events in 72 occupied week positions,
with up to three in parallel. None of the 130 has a canonical sporting
profile on the merge. The handoff supplies no approved exact bindings
for the 138. Source rights, approval, compilation and successful play
are separate checks. No historical data was embedded here.
