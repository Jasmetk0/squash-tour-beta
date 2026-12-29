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

## Reviewed templates and Wild Cards

The ordinary compiler now accepts explicitly versioned bounded positional
reserves in the existing reviewed Q-WC edition v7. Each nominee and each
actual WC place must still be filled. Candidate reserves beyond the frozen
pool do not turn into players. The v1 default, Main-only v6, opening,
phase and template-count seed authorities keep their existing limits.

The W52 M28/Q16 case used three Main and two Q Wild Cards. Each lane
declared two reserve candidates and materialized one. Preview and Execute
agreed on both shortfalls. After Save and restart, 39 matches produced
40 results and an original-root audit. The WC selection below passed 46
tests, including v1 compatibility and legacy rejection paths.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_ordinary_template_wc_reserves.py \
  tests/experiment_gen2/test_gen2_wc_reserve_authority_v2_boundaries.py \
  tests/api/test_gen2_ordinary_template_wild_cards.py
```

Independent roster checks now cover a complete mixed package through
`native_mixed_template_review_input`. An ordinary-only review cannot
certify Finals. Mixed proposals bind by identity, including when Finals
sort before the ordinary events. The review distinguishes initial Q BYEs,
joint choices, decline methods, reserve caps and award lifetime. Names of
nominees, participant choices and dates stay in their individual bindings.
Compatibility fingerprints pin an explicit chronological order. The
Official policy digest remains usable for Saved Draw and LL verification.

Finals checks an explicit Official timeline at its own cutoff and pins
eligible feeder award periods and Entry evidence. The Race has a separate
Best N. Without an explicit timeline the review records a proposed policy.
It cannot establish that the policy ran. The mixed two-season proposal
passed the existing Node planner at `178ea2b41` with two definitions, four
review candidates and one exception. Its status was `REVIEW_METADATA_ONLY`.

The policy selection passed 80 tests. These and the WC tests are distinct
local selections, with no merge or release result implied.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_template_finals_policy.py \
  tests/api/test_gen2_ordinary_template_{policy_review,finals_review,review,periods,seed_review,ranking_periods}.py
```

## Historical boundary

The [source and review handoff](https://github.com/Jasmetk0/squash-tour-beta/blob/178ea2b410c5fdf4beeca47bdd0f081ba36c1035/docs/coordination/packages/ATP_PACKAGE_ACCEPTANCE_HANDOFF_20261228.md#L649-L825)
identifies 130 ATP events and eight separate Slams in 2000–01. The
calendar preview found 130 dated ATP events in 72 occupied week positions,
with up to three in parallel. None of the 130 has a canonical sporting
profile on the merge. The handoff supplies no approved exact bindings
for the 138. Source rights, approval, compilation and successful play
are separate checks. No historical data was embedded here.
