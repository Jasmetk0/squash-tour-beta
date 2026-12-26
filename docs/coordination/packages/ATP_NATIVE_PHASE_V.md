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

Review the [initial Phase V delta](https://github.com/Jasmetk0/squash-tour-beta/compare/e7b0261ff0eebc80725a7fcfdcf6ba073e05ca7d...18224fc15d4937ef311260747de89a9b4f1e533b) separately from the #2415 baseline. The optional quality follow-up at `434390a0`, #2428 cohort eligibility, #2436 and #2447 test infrastructure, player RNG and performance work remain separate. Keep the review and rights sources #2258, #2396 and #2397 → #2422 separate as well.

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

The large case is isolated via `tests/api/test_gen2_bound_main_seeds.py -k large`. Use the PR log for exact tested revisions. The managed operator test below exercises one pinned selection. Arbitrary file import and interactive catalogue selection remain outside that proof. The 1,986-match, eight-large-field checkpoint plan is a technology test. S3W1 and the full 27-season owner gate remain outstanding.

## Focused integration evidence

| Tested source | Result |
| --- | --- |
| [efedbcd9](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51821627042/job/160209673138) | 79 domain tests passed. Three integration cases passed and two failed. This run is red. |
| [dc30d44d](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822141230/job/160211366844) | Both failed cases passed after forwarding the independent Q witness and using the existing isolated L5 reader. W61 reopened the original ordinal 60 publication after rollover, with 11 matches, 12 results and 524 rallies. The separate W52 policy comparison covered 22 matches on the original and restored lineages. |
| [ffd15649](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822338391/job/160211957392) | 12 passed including four publication dates across Best N, two reviewed nomination lists and reduced Main seeding. The synthetic M32/Q32 case completed 59 matches and 3,005 rallies. |
| [18224fc1](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822540821/job/160212595417) | Three passed including the explicit LL reference, refusal without a role, and ordinary ranking fallback. Verified six LL candidates against the frozen Q admission publication and actual played losses. |

These are successive checkpoints. Review later test results and outstanding findings on the Draft PR before considering integration.

## Further checkpoints on the same candidate

The [following changes](https://github.com/Jasmetk0/squash-tour-beta/compare/1b440fb1333759529e2c9e3d99a479da6bcf362a...98eb84e3e4d9ddcdf8dc95ac248758909af063a1) keep the same Gen II creation and player RNG contracts. The older checks are attached to their own revisions.

| Tested code | Observation |
| --- | --- |
| 729868b4 | Split edition definitions from runtime Entry and simplified validation branches. [167 targeted tests](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51824289579), [19 offer, release and W/O tests](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51824516233), [10 combined tests](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51824524941) and [Chrome](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51824506767) passed. Selections overlap. |
| 1b440fb1 → 729868b4 | [Cross-version probe](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51824707791). Five compiled package digests identical. Preserved Saved head, edition state and tour fingerprint. Continued from 11 to 22 matches and replayed from the opening. |
| 91f97697 | [Small field](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51825154166) and [large field](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51825525875) tested LL seats with 28 and 112 candidates. The unchanged tournaments completed 59 and 239 matches respectively. [Seven regressions](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51825195601) included the existing WC path. |
| bb6c44ae → 068ab681 | [Managed operator](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51826083135) followed by [101 checks](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51826366948) with pinned source and ranking readback. 11 matches and 517 rallies on the synthetic W52 field. |
| 98eb84e3 | [Two tests](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51826610840) compiled one selection with eight Main 128 / Q128 editions. The first six use 16 Main seeds. The final two use 32 starting in S2W33. A conflicting definition under one revision fails. S2W4 uses the prior publication at ordinal 51. Saved the calendar, restarted at S1W2 and replayed from root. No matches played in that probe. |

### How to reproduce

* Run `tests/api/test_gen2_managed_split_template.py` in isolation with the normal managed loopback test harness. The exact server-owned profile ID is `synthetic-w52-phase-entry-v1`. Its phase policy uses direct admission with independent Main and Q Entry and seed dates. No nominations. The operator reads the capability by ID, previews and confirms through the standard managed routes, reopens after Draw and checks the published ranking and full audit. The public catalogue stays unchanged. No uploaded path or third-party package is accepted.
* Run `tests/api/test_gen2_bound_main_seeds.py -k small` before the large case. After all Q results and before opening Main, `preview_template_seats` maps direct and qualified withdrawals to physical slots on a clean Saved v14 Draw. It validates the revision, process window, chronology, complete responses and frozen order, then uses the common vacancy proof and candidate selection. WC withdrawals require the separate reserve decision. No reseeding, successor Draw or persisted change follows. The subsequent matches are played on the original bracket.
* Run `tests/api/test_gen2_ordinary_tier_transition.py` for the short eight-field check. It uses separate artificial schedules and leaves the original 1,986-match plan unchanged. See [the offline comparison](https://github.com/Jasmetk0/squash-tour-beta/pull/2422#issuecomment-8072879525) for its narrower structural correspondence. No historical sporting, commercial or distribution clearance.

## Saving Lucky Losers after qualification

Use `preview_template_seats` on a clean Saved v14 Draw after Q and before a later Main week. For a full Main, confirm the matching preview through `resolve-live-entry` with `native_template_seats.v1`, the signed selection, ranking policy digest, full frozen window and preview fingerprint. Send the original Saved head and explicit confirmation. The operator must Save the change. The preview by itself remains read-only. This is a service contract. The managed browser has no seat-selection control yet.

* Rebuild eligibility from played Q losses and the selected published ranking. Validate complete responses, the physical slot, the original Draw, the withdrawal chronology and the command receipt. Preserve seed positions of surviving seeds. An incoming LL gets no seed.
* Retain a reversible slot delta on the binding. Archived Q slots verify against the predecessor. Main feeders, awards and publication use the successor. A withdrawn qualifier retains earned Q points. The original Draw and prior publications remain recoverable. An absent delta is omitted on the wire.
* Accept one confirmed batch of direct and qualified vacancies per Draw. Defer a WC vacancy to its reserve review. No repeat window, padded Main, same-week substitution, waiver of reserve priority or automatic historical LL policy is authorized here.

Run `python -m pytest -vv -s tests/api/test_gen2_saved_template_seats.py -k small` first. The small test combines four ranking references with the Best N transition. It checks a changed fingerprint, stale reuse, manual Save, restart, replacement participation, both point components, published totals, Fork, two restores, audits of both histories and SQLite integrity. Use `-k multiple` for batches and `-k large` for the separate 128/128 acceptance. Keep the synthetic inputs out of production packs.

The [small case](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51835976260/job/160255435861) ran 29 matches and 1,643 rallies on `afdb5f89006e94bec86af582cd3ab457d62a7f39`. The [compatibility probe](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51836259350/job/160256353359) created a Save at `813f54fc` after 11 matches, reopened it at `afdb5f89`, played 11 more and replayed from root. All five selected package digests matched, 41 named imports resolved and 15 targeted regressions passed. The probe covers this specific earlier Gen II snapshot.

The multiple case uses a synthetic Main 32 / Q64. Only six final-round losers are marked available. It previews two, three and six direct vacancies, rejects an exhausted list, and commits the six-place batch. The expected number of result rows is the initial direct and WC field plus all Q players minus pre-play direct withdrawals. A player appearing in both stages has one result row. The count of matches follows the knockout trees independently.
