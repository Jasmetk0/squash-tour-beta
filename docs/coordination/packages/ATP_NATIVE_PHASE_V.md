# ATP Earth Phase V integration

Internal synthetic candidate. HOLD pending review. No historical edition, release right or new sporting default is approved here.

## Composition

The starting point is the existing GitHub test commit [e7b0261f](https://github.com/Jasmetk0/squash-tour-beta/commit/e7b0261ff0eebc80725a7fcfdcf6ba073e05ca7d) for #2415 at `fb932054` on `buuk` at `c0adda32`. The latter contains #2420 and #2421. The #2415 ancestor already contains the `94fe1375` correction. Retain the integrated `rankings_at(..., identity_only=...)` interface.

The following source changes were combined into a single line of work. The indicated tips are provenance. The source branches were left intact. Do not separately reapply overlapping changes.

| Scope | Source PR and revision |
| --- | --- |
| Dated Best N, validity, Admin, cold evidence | [#2423](https://github.com/Jasmetk0/squash-tour-beta/pull/2423) `aeef13ff`, [#2426](https://github.com/Jasmetk0/squash-tour-beta/pull/2426) `fc8f61f6`, [#2427](https://github.com/Jasmetk0/squash-tour-beta/pull/2427) `e01c70a9`, [#2435](https://github.com/Jasmetk0/squash-tour-beta/pull/2435) `0607a19e`, [#2443](https://github.com/Jasmetk0/squash-tour-beta/pull/2443) `1e10ab98`, [#2444](https://github.com/Jasmetk0/squash-tour-beta/pull/2444) `77c3e1ed`, [#2448](https://github.com/Jasmetk0/squash-tour-beta/pull/2448) `ed2aa80c`, [#2451](https://github.com/Jasmetk0/squash-tour-beta/pull/2451) `44dd96ab` |
| Four admission and seeding dates, reviewed places and LL reference | [#2429](https://github.com/Jasmetk0/squash-tour-beta/pull/2429) `e15a66f1`, [#2431](https://github.com/Jasmetk0/squash-tour-beta/pull/2431) `9d0caa26`, [#2432](https://github.com/Jasmetk0/squash-tour-beta/pull/2432) `ff928efa`, [#2437](https://github.com/Jasmetk0/squash-tour-beta/pull/2437) `aae0e66e`, [#2439](https://github.com/Jasmetk0/squash-tour-beta/pull/2439) `9adfe5a2` |
| Qualification evidence, replacement review, W/O and reserve priority | [#2425](https://github.com/Jasmetk0/squash-tour-beta/pull/2425) `d68c79d6`, [#2433](https://github.com/Jasmetk0/squash-tour-beta/pull/2433) `5728380e`, [#2434](https://github.com/Jasmetk0/squash-tour-beta/pull/2434) `fcfdb48f`, [#2438](https://github.com/Jasmetk0/squash-tour-beta/pull/2438) `5f25a4dd`, [#2440](https://github.com/Jasmetk0/squash-tour-beta/pull/2440) `cfb61ee0` |
| Direct Main and short-field contracts | [#2430](https://github.com/Jasmetk0/squash-tour-beta/pull/2430) `94c49d98` |
| Reservations, release and conditional Main offer | [#2442](https://github.com/Jasmetk0/squash-tour-beta/pull/2442) `8db5d1f0`, [#2445](https://github.com/Jasmetk0/squash-tour-beta/pull/2445) `f0f01df8`, [#2446](https://github.com/Jasmetk0/squash-tour-beta/pull/2446) `ad11a6dc`, [#2449](https://github.com/Jasmetk0/squash-tour-beta/pull/2449) `81b87da2` |
| Staged workload and cold checkpoint checks | [#2424](https://github.com/Jasmetk0/squash-tour-beta/pull/2424) `efa9e501` |

Review the [Phase V delta](https://github.com/Jasmetk0/squash-tour-beta/compare/e7b0261ff0eebc80725a7fcfdcf6ba073e05ca7d...18224fc15d4937ef311260747de89a9b4f1e533b) separately from the #2415 baseline. The optional quality follow-up at `434390a0`, #2428 cohort eligibility, #2436 and #2447 test infrastructure, player RNG and performance work remain separate. Keep the review and rights sources #2258, #2396 and #2397 → #2422 separate as well.

## Boundaries enforced by the candidate

- The compiler checks every selected publication against the policy effective at its own week. The alternate Draw review forwards the independent Qualification policy witness through the second comparison. The stored original Draw stays unchanged. Calendar rollover checks retrieve the actual publication by ordinal from the reopened Saved history.
- Phase admission uses the Main and Qualification publications. Subsequent seeding can reorder only admitted players. Eligible Lucky Losers are derived from played qualification evidence and the explicit ranking role in the signed selection. A split Draw without an LL role cannot infer one. Existing replacement previews retain their own version restrictions.
- The concrete conditional reservation and the phase nomination path retain separate authority checks. Unsupported combinations fail at compilation. Direct-only entry remains a domain path. A synthetic ordinary portfolio still requires qualification.
- An optional `main_seed_policy` of `template-count.v1` selects fewer complete Main seed tiers in a new revision of a full knockout. It uses the explicit `template-count.v2` qualification source and the shared v14 Draw Input. The binding carries the edition ID and exact format. The compiler, Preview, source event, Draw Input and Draw validate the selection. Missing policy fields are omitted from legacy payloads. Padded Main, other reserved places, non-binary reduced counts and implicit overrides remain outside this rule. There is no new RNG or match algorithm.
- A simulated 128/128 bracket with 16 Main seeds exercises an obstacle shared by the four 2000 Slam profiles. Field size, nomination counts, points, calendar and players in the test are synthetic. Neither this case nor an ordinary 32/32 schedule assigns any historical edition. The two irregular Q occupancy examples in [the review](https://github.com/Jasmetk0/squash-tour-beta/pull/2415#issuecomment-8070115852) remain outside balanced allocation.

## Verification

Run the focused checks from the repository root with the pinned Python dependencies and `PYTHONPATH=src`.

```sh
python -m pytest -q tests/domain/test_phase_rankings.py tests/domain/test_reserved_phase_rankings.py tests/domain/test_phase_lucky_loser_reference.py
python -m pytest -q tests/api/test_joint_main_offer_rollover.py tests/api/test_gen2_ordinary_template_seasons.py::test_independent_qualification_policy_witness_across_a_best_n_change
python -m pytest -q tests/api/test_gen2_bound_main_seeds.py -k 'not large'
python -m pytest -q 'tests/api/test_gen2_phase_publications.py::test_live_phase_draw_and_recovery[ll-reference]'
```

The large case is isolated via `tests/api/test_gen2_bound_main_seeds.py -k large`. Use the PR log for exact tested revisions. The native CLI Preview and confirmation path, real squash matches, SQLite reopening, Restore, Fork and root Replay are separate from ordinary Admin import acceptance. The 1,986-match, eight-large-field checkpoint plan is a technology test. S3W1 and the full 27-season owner gate remain outstanding.

## Focused integration evidence

| Tested source | Result |
| --- | --- |
| [efedbcd9](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51821627042/job/160209673138) | 79 domain tests passed. Three integration cases passed and two failed. This run is red. |
| [dc30d44d](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822141230/job/160211366844) | Both failed cases passed after forwarding the independent Q witness and using the existing isolated L5 reader. W61 reopened the original ordinal 60 publication after rollover, with 11 matches, 12 results and 524 rallies. The separate W52 policy comparison covered 22 matches on the original and restored lineages. |
| [ffd15649](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822338391/job/160211957392) | 12 passed including four publication dates across Best N, two reviewed nomination lists and reduced Main seeding. The synthetic M32/Q32 case completed 59 matches and 3,005 rallies. |
| [18224fc1](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822540821/job/160212595417) | Three passed including the explicit LL reference, refusal without a role, and ordinary ranking fallback. Verified six LL candidates against the frozen Q admission publication and actual played losses. |

These are successive checkpoints. Review later test results and outstanding findings on the Draft PR before considering integration.
