# §18 · Rankingy (dílčí audit všech hlavních oddílů)

[Osnova](chapter_index.md) · [Metodika](README.md) · [§15](chapter_15.md) · [§16](chapter_16.md) · [Pre-alpha](prealpha_playability.md)

23. 12. 2026 · Master M3632–3877 · B fa4cd02dc5227768f75b3d12d3501a40ded30a68, C ae7f73098186bfb709db4db2ce9c1b5c27e51ef3. Rozsah první dávky: celý text kapitoly **dílčí atomizace**, oddělené hodnocení nativní a generic cesty, dřívější evidence §2, §6, §13–16. Hlavní sportovní otázky: jediná Q/MD slot hodnota, BYE/late replacement/W/O, Best N a závěr sezony, Protected Ranking. §26 Race je samostatný skutečně rozhodnutý Finals kontrakt; M3870 starší návrh není povinnost Elo/Power Rating.

## Důkazy

- OR · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/official.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/official.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/calendar_official.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/calendar_official.py). Generic RankingWeek W61/OfficialRankingResult default validity61; CalendarOfficialRanking uses explicit RunCalendar W and default no per-Edition override W, validates unique Edition/player, excludes retired/pre-Tour/future, ranks zeros and stable tokens, picks highest values Best N independent category, reduces capacity by active discipline zeros. Exact tie-break total→point profile→age completed dates→previous→token; zero points age profile empty. C performance diff may alter implementation structure; same contract, no claim exact benchmark. Existing §3/§6 targeted calendar evidence preserved, no rerun. `OfficialRankingPolicy` positive integer default15, current tie-break literal id. Policy validation is not UI advisory 10–18 or version migration.
- CO · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/official_ranking_transition.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/official_ranking_transition.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_official_ranking_preview.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_official_ranking_preview.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_fork_runtime_reducer.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_fork_runtime_reducer.py). Week transition creates new snapshot with effective target policy/ranking results from confirmed prior Editions; source snapshot excludes future leakage. First publication later than completion guard in OR is necessary but not alone proof it is always precisely +1, writer must bind this. Native configured C supports W52 proof path separately from old W61 bridge; ordinary multi-season ATP acceptance not established. See §6, §13.
- POL · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/official.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/official.py), `propose_next_season_policy` materializes initial Best N from previous effective or explicit override. [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/calendar_tour.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/calendar_tour.py) CalendarTourPolicy.effective_week and effective_policy selects latest valid; no arbitrary new tie-break type from Literal. Default propagation across future authored plans still provisional M3698. No assumption that helper proves complete product season Admin editing or historic branch impact preview.
- RH · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/result_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/result_history.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/zero_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/zero_history.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/input_manifest.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/input_manifest.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/transition_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/transition_authority.py). RankingResultVersion effective week provenance, validate_result_successor scope lineage and original lifetime, not retroactive revision. Native separate closure/result authorities require actual Saved evidence, no automatic full correction path verified. Rating history immutability §3/7. Current generic and native are not one artifact format.
- PA · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/canonical_tournament_points.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/canonical_tournament_points.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/point_award_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/point_award_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/result_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/result_authority.py). Canonical counters distinguish BYE and W/O, scoreline/Rally receipts as source, single Q stage+single MD stage (not round sum), both draw_type with qualifier or LL uses additive Q awards, single result/Edition+player. `_point_stage_for_draw` only downgrades if has_bye and no competitive/W/O win; T18-2 below. W/O advancement explicitly unlocks. Qualifier/Q loser relation must be validated in point table rather than inferred from chosen values. Native C configured adapter on same sporting function, B separate 61-week canonical bridge, C [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_canonical_ranked_awards.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_canonical_ranked_awards.py) has configured source and cross-week variants; evidence #2292 deliberately neutral and scoped. Legacy old SeasonPointAwards paths not assumed equivalent for every case.
- PT · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/models.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/models.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/fax_reference_bracket_topology.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/fax_reference_bracket_topology.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/native_canonical_knockout.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/native_canonical_knockout.py). Generic point-table completeness derives Q rounds from aggregate Q count, canonical native computes exact independent Q section topology. Both validate values nonnegative integer/completeness, not strict Qualified > Q loser relationship. T18-1 actual typed Edition probe. Seen earlier §14 T14-1 order of conflicting templates; separate §13 nonpublic notice mismatch and category plan. C configured uses real round geometry for supported Q/MD; test here intentionally old FAX fixture path so comparisons identical, not claim all C configured routes have same validation.
- DZ · OR, [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/ranking_zero_batch.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/ranking_zero_batch.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/zero_history.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/zero_history.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_transition_ranking.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_transition_ranking.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_closing_ranking_resolution.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_closing_ranking_resolution.py). Active finite zero duration, stable zero identity, multiple zeros each reduce Best N. Generic calendar_official calculator accepts zeros, old fixed closing also uses zeros. Native calendar closing does not (T18-3); native weekly reducer call does not supply zeros, while standalone calculator API can. Existing generic rule support is not proof native ingestion/sanction automation. §20 details open.
- CL · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/season_closing.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/season_closing.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/calendar_season_closing.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/calendar_season_closing.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/native_full_simulation_closure.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/native_full_simulation_closure.py); closing computes boundary W+1 with outgoing policy and closing-only final sources, not future W1 publication; native marker linked to previous Saved revision and summary. Native function slices BestN **without** active zero deduction, prior row zero evidence ignored. See T18-3.
- PR · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/entry_field.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/entry_field.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/ranking_snapshot_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/ranking_snapshot_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/tournaments/lucky_loser_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/tournaments/lucky_loser_authority.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/season_player_bootstrap_service.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/season_player_bootstrap_service.py). Current entry resolver cuts by actual TRS rows and NR token only, TournamentEntryApplication fields contain no selected PR case/value, draw/LL use real rank (correct for their part). Candidate records in run_owned_entry_roster/manual_exhibition/bootstrap have `protected_ranking_points=0`, not alternate entry rank or entitlement. In source/domain, API/client searches only this legacy field found; no PR Case, policy, entitlement/expiry/consumption registry, or alternate entry authorization in either pin, and native auto entry consumes actual rank and shared field resolver. Thus NOT IMPLEMENTED for the specified PR-dependent abilities in currently evidenced Run workflow, not a claim about every newer PR. Health and discipline are separate domain states, not PR implementations. §26 Finals race no PR requirement.
- NC · §16 FIND-16-004 and PA: ranking result accepts terminal_status abandoned in isolated IO, but result assembly requires full draw universe and main champion+finalist; no supported native Abandoned Edition closure proof with stage unlock w/o champion. This is absent current product path, not reason to force fake champion. Underlying status vocabulary alone does not grant sporting awards.
- UI · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/viewer_official_ranking_read_model.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/viewer_official_ranking_read_model.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/domain/rankings/tie_explanations.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/domain/rankings/tie_explanations.py). Read-only snapshot candidates and ranking tie explanation authority, details and filters not all verified. External Live ranking deferred v69, UI shouldn't present fake Live; §2 audit covers separate real Viewer data paths. No extra new browser tests in this tranche.
- HI · [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_player_career.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_player_career.py), [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/calendar_tour_notifications.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/calendar_tour_notifications.py); career-high from saved history, not all year-end or #1 aggregate UI verified. Finals Race authority and actual projection [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/finals_race_authority.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_race_authority.py) / [B](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/application/finals_race_projection.py) / [C](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/src/beta_engine/application/finals_race_projection.py) exist; detailed cutoff/replace/tie in §26.

### T18-1 · povinné Q stages a převrácené bodování

Nová úzká sonda na obou pinech, Python 3.12 izolované kopie. models.py B `528622158e12d855637c272ad4db9d9e28218408` / C `c0a7348a2b977372b4eb0e39606402c678652f83`, native_canonical_knockout.py B `f1c3130a4a5b287e570d577b69a25b828e92ae93` / C `3ac2850a4b0de08c2f49d4f9346e938e3bc754ba`; exact hashes verified in clones. Typed synthetic SeasonCalendarEvent, FAX World Tour release-fixture guard (not actual source event), 32 MD, 16 Q participants, 4 Q spots = 4 sections of 4, no WC/BYE, Ranked. Authored table MD stages champion100/finalist60/SF30/QF20/R16 10/R32 5, Q winner **2**, Q final **4**, Q semifinal1. These intentionally artificial values contradict M3672, not design proposals.

| Vstup na B/C | generic event.points_table_complete | saved_ranked_point_table |
|---|---|---|
| přesně dosažitelné stages výše | false, chybí qualification_round | přijme všechny dosažitelné hodnoty i winner2<final4 |
| stejný + nedosažitelný qualification_round=0 | true | přijme a extra nedosažitelný stage ignoruje |

PA uses distribution stage without relational validation. No tournament played, no saved table edits; actual separate registry and sport path remain untested. This is proof component validator mismatch, not real published FAX incorrect rankings.

### T18-2 · award stage při pozdním placement, BYE, W/O

New component probe `_point_stage_for_draw` using real typed TournamentMatchResultAuthority records but an intentionally small synthetic result namespace (not a complete TournamentResultAuthority/history). 8-slot 3-round stage geometry, X loses semifinal (round2) as first competitive match to P, plus unrelated R1 and final receipts to provide physical rounds, three cases differing only X's prior receipt. B/C exact same canonical_tournament_points.py blob `cd271c92940cd026a5b8734bf509f143a9e9893d`.

| X path | Expected M2851/M3674/M3187 | B/C actual point stage |
|---|---|---|
| late placement, no prior BYE receipt | first round = quarterfinal | semifinal |
| explicit X BYE receipt | quarterfinal | quarterfinal |
| explicit X W/O win receipt | semifinal | semifinal |

Confirms normal BYE downgrade and W/O exception in component. Late placement without explicit BYE fails conditional rule. **Not a fresh production late-replacement test:** need trace late LL/reserve repair following an existing BYE and whether actual canonical result builder recalculates BYE assignment to new entrant; if all late replacements receive synthetic BYE evidence, path may avoid this gap, but helper doesn't encode started-round/no-win rule itself. Never synthesize a played win; physical slot status matters. Earlier §15 IDs MA-15-0138–0141 and §16 MA-16-0030 updated rather than duplicating M3674.

### T18-3 · aktivní Disciplinary Zero v Native Closing Ranking

Both piny exact calendar_season_closing.py blob `ffc9c01c5aa42ebfb8281c0650a80bfc5601e1a6`; calendar_official B `8032358559af4c5e51934923a328cbf64bdf499a`, C `cd2cd9d33af56e35122c113e3b6927e0ba3f633b`. Synthetic RunCalendar W7/O1, two seasons, player A entered S1W1, BestN=1 used both seasons, E1 100 pts finished S1W2 first publication W3, zero effective S1W6 duration3, still active S2W1. Calculate official S1W7 with this zero, official next S2W1 with prior and zero. Independently calculate_calendar_season_closing with outgoing completed W7, same policy, player/results and previous (which carries active zero); its API has no dedicated zero argument.

| B/C identical | points | zero |
|---|---:|---|
| Official S1W7 |0|1|
| Official S2W1 |0|1|
| Native Season Closing S1 |100|not represented|

Closure returned E1 despite still-active zero. This demonstrates direct component inconsistency of two rankings using same policy and boundary; not an observed mis-awarded real FAX season. If one native path lacks zero ingestion entirely, that is an additional integration gap, not a reason to ignore the zero in closing. Old fixed-W61 closing calculator uses zeros (different path).

## FIND-18-001 · P1 · Q point table validace má protichůdné autority a negarantuje vyšší Qualified reward

T18-1. Generic calendar requires unreachable Q stage from aggregate size across sections; native independent geometry correctly omits it. Users can be forced to enter irrelevant table cells in generic workflow and still pass economically reversed Qualified/LL point table. PA will use authored numbers as provided. Fix reachability calculation from actual per-section geometry in a single shared table contract and validate strict M3672 relation (Qualified > reachable loser awards); keep explicit authoring/EA history separate. This does not decide actual FAX or ATP point values.

## FIND-18-002 · P1 · Bodový unlock podmiňuje downgrade existencí BYE receipt

T18-2. Positive for ordinary BYE and W/O; absence of competitive win alone after late replacement does not trigger first-round stage, if no explicit BYE assigned to replacement. Actual historical late placement feeder/replacement integration must be tested separately. Candidate rule: use per-draw actually earned advancement (competitive win or W/O) and explicit player start/placement, preserve original physical stage for Prize Money and record qualifying origin. Do not change sport policy or repurpose actual result stage globally.

## FIND-18-003 · P1 · Native Season Closing ignoruje aktivní Disciplinary Zero

T18-3 directly shows mismatch 0→100 in closing while identical effective policy/coverage boundary still active zero. Generic calendar official calculator can calculate zeros, native closing function lacks zero input/preservation. Native ordinary Week Transition and result source integration require proof rather than assuming this separate calculator is automatically used for every read. Ensure same outgoing-season ranking eligibility/zero identity, including last-week corrections and final closure without opening next season. No historical snapshots should be rewritten.

## FIND-18-004 · P1 · Protected Ranking není implementovaný entry/lifecycle kontrakt

PR only zero-valued legacy protected_ranking_points field; raw TRS correct for seed/LL but misses alternate PR entry acceptance and case authority. M3744/3798/3815/3829/3831 are approved, including Final Commitment consumption, multi-case coexistence, same-case relapse and no use reset. Claim limited to pinned B/C. Keep PR out of Official Ranking, use exactly one selected eligible case per Edition, immutable case-specific policy/evidence, separate disciplinary exemption. Health thresholds and unresolved causal proof remain open. No new PR amounts or requirements proposed.

**PROPOSAL-18-001 · vlastní doporučení:** single per-Edition ranking award and per-player source ledger for ordinary and native, common reachability/point geometry, separate actual tournament stage vs ranking unlocked stage, explicit ranking-era activation/expiry, per-case PR admission and consumption evidence. First test realistic small Q/MD events with late replacement/WO and contradictory table, then close season with active zeros and correct outgoing/incoming policy. Internal FAX 25-season long-run proof and coherent ATP package data can proceed in parallel, not substitutes for these edge rules. Preserve frozen historical snapshots and exactly one result per Edition, no re-scoring arbitrary existing careers. This is a recommended architecture, not approved rule changes.

## Inventura (dílčí; přesné opakované požadavky již v §15/16)

| ID | M | Pravidlo | B | C | Důkaz | PR |
|---|---|---|---|---|---|---|
| MA-18-0001 | 3638 | Official Ranking se aktualizuje týdně | PARTIAL | PARTIAL | OR CO | Ø |
| MA-18-0002 | 3640 | Nový snapshot při transition vždy i při shodě pořadí/bodů | PARTIAL | PARTIAL | OR CO | Ø |
| MA-18-0003 | 3642 | Autoritativní ranking source až po úplném turnaji nebo formálním abandoned | PARTIAL | PARTIAL | RA NC | Ø |
| MA-18-0004 | 3642 | Suspended neaktivuje body | NOT YET AUDITED | NOT YET AUDITED | NC §16 | Ø |
| MA-18-0005 | 3644 | První Official snapshot až následující week po konci | PARTIAL | PARTIAL | OR CO | Ø |
| MA-18-0006 | 3644 | Žádný mezistav Official s připsanými body uprostřed weeku | PARTIAL | PARTIAL | CO | Ø |
| MA-18-0007 | 3646 | Samostatný Week Transition vytvoří snapshot před interními sloty | PARTIAL | PARTIAL | CO §6 | Ø |
| MA-18-0008 | 3648 | Vypočtené body, rank, snapshot přímo read-only | PARTIAL | PARTIAL | OR CO RH | Ø |
| MA-18-0009 | 3648 | Admin může přímo zadat disciplinární ranking event | PARTIAL | PARTIAL | DZ | Ø |
| MA-18-0010 | 3648 | Oprava skrze výsledek/status/policy/cause, ne přepis bodů přímo | PARTIAL | PARTIAL | RH | Ø |
| MA-18-0011 | 3650 | Pozdní oprava ne mění dřívější snapshot, effective week nového | PARTIAL | PARTIAL | RH | Ø |
| MA-18-0012 | 3650 | Historická alternativa jen branch/regenerace | PARTIAL | PARTIAL | §7 RH | Ø |
| MA-18-0013 | 3652–3654 | Ranked Edition má kompletní předem zveřejněnou bodovou tabulku pro Official/BestN | PARTIAL | PARTIAL | PT T18-1 | Ø |
| MA-18-0014 | 3655 | Unranked nula ranking bodů a mimo Best N | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0015 | 3655 | Unranked plnohodnotné ostatní sportovní následky | PARTIAL | PARTIAL | §13 §16 §17 | Ø |
| MA-18-0016 | 3656 | Ranked default, Unranked výslovný, nezávislé na category | PARTIAL | PARTIAL | §13 PT | Ø |
| MA-18-0017 | 3657 | Package Unranked Only nelze Edition override | PARTIAL | PARTIAL | §13 | Ø |
| MA-18-0018 | 3659 | Unranked stamina/fatigue/health/injury/form/development | PARTIAL | PARTIAL | §11 §13 | Ø |
| MA-18-0019 | 3659 | Unranked titles/history/stats/records/H2H | NOT YET AUDITED | NOT YET AUDITED | §21 | Ø |
| MA-18-0020 | 3659 | Unranked AI počítá bodový přínos nula | PARTIAL | PARTIAL | §15 | Ø |
| MA-18-0021 | 3659 | Unranked AI prestiž/prize/title/representation motivace | NOT YET AUDITED | NOT YET AUDITED | §15 | Ø |
| MA-18-0022 | 3661 | Odebrání Ranked statusu po konci ne přepis historie/tehdejší AI | PARTIAL | PARTIAL | RH | Ø |
| MA-18-0023 | 3661 | Od effective bodu nové snapshoty body vyloučí transparentně | PARTIAL | PARTIAL | RH OR | Ø |
| MA-18-0024 | 3663 | Abandoned jen skutečně odemčený stage při ukončení | NOT IMPLEMENTED | NOT IMPLEMENTED | NC RA | Ø |
| MA-18-0025 | 3663 | Bez dokončeného finále nikdo automaticky champion points (i udělen titul) | NOT IMPLEMENTED | NOT IMPLEMENTED | NC RA | Ø |
| MA-18-0026 | 3665 | Q+MD jedné Ranked Edition jeden výsledek a právě 1 Best N místo | IMPLEMENTED | IMPLEMENTED | PA OR | Ø |
| MA-18-0027 | 3667 | Jedna Q složka dle konečného Q stage | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-18-0028 | 3668 | Jedna Main složka dle konečného MD stage | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-18-0029 | 3670 | Nekumulovat body za jednotlivé výhry/kola, jen nejvzdálenější stage v každé složce | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-18-0030 | 3670 | Sečíst Q a MD složku | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-18-0031 | 3672 | Úspěšný qualifier i LL zachová skutečné Q body k MD | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-18-0032 | 3672 | Qualified hodnota > neúspěšný kvalifikant/LL | INCORRECT | INCORRECT | PT T18-1 | Ø |
| MA-18-0033 | 3672 | Q loser bez MD má jen Q složku | IMPLEMENTED | IMPLEMENTED | PA | Ø |
| MA-18-0034 | 3676 | Publikovaná tabulka je actual AI vstup pro porovnání turnajů | PARTIAL | PARTIAL | §15 | Ø |
| MA-18-0035 | 3676 | Chybějící/incomplete point table pouze neverejný Admin Draft | PARTIAL | PARTIAL | §13 T13-1/2 PT | Ø |
| MA-18-0036 | 3676 | Prize money není náhrada ani další ranking publikace blocker | PARTIAL | PARTIAL | §14 §19 | Ø |
| MA-18-0037 | 3678 | Přesné číselné tabulky kategorií/kol otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0038 | 3682 | Výchozí validity W celého Run roku, od prvního Official weeku | PARTIAL | PARTIAL | OR NAT | Ø |
| MA-18-0039 | 3684 | Výjimečný Edition validity override uložit a výrazně upozornit | PARTIAL | PARTIAL | OR UI | Ø |
| MA-18-0040 | 3684 | Odhad 0.1% výjimek není závazný algoritmus | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0041 | 3686 | Official S1 Best15 default, nikoli pevně všude | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0042 | 3688 | Další sezona návrh efektivního BestN předchozí | PARTIAL | PARTIAL | POL | Ø |
| MA-18-0043 | 3688 | Samostatný sezonní BestN override + historická policy | PARTIAL | PARTIAL | POL OR | Ø |
| MA-18-0044 | 3690 | Žádný povinný turnaj, výběr nejvyšších platných výsledků | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0045 | 3692 | Disciplinary Zero povinná dočasná položka zabírá 1 BestN | PARTIAL | PARTIAL | DZ T18-3 | Ø |
| MA-18-0046 | 3692 | Délka X dle závažnosti a ruční Admin override | PARTIAL | PARTIAL | DZ §20 | Ø |
| MA-18-0047 | 3692 | Po vlastní expiraci automaticky odstraněna nezávisle na Edition validity | IMPLEMENTED | IMPLEMENTED | DZ | Ø |
| MA-18-0048 | 3694 | Více zeros nezávisle složeny | IMPLEMENTED | IMPLEMENTED | DZ | Ø |
| MA-18-0049 | 3694 | Samostatné effective a expiry, každá vlastní slot | IMPLEMENTED | IMPLEMENTED | DZ | Ø |
| MA-18-0050 | 3694 | Exact timing, délka dle policy a odečet bodů otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0051 | 3696 | Každá sezona vlastní editovatelná pravidla vč. BestN | PARTIAL | PARTIAL | POL | Ø |
| MA-18-0052 | 3696 | Mid-season edit s warning a impact | PARTIAL | PARTIAL | POL UI | Ø |
| MA-18-0053 | 3698 | Pracovní směr propagace do budoucích inheriting sezon, override chráněn | NOT YET AUDITED | NOT YET AUDITED | POL | Ø |
| MA-18-0054 | 3698 | Materializace/preview a prepared plan detail otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0055 | 3702 | Od zvoleného weeku dál, starší official zachovány | PARTIAL | PARTIAL | OR POL | Ø |
| MA-18-0056 | 3703 | Zpětně určit první affected state a ukázat dopady rank/entry/seed/draw/results/stats | NOT YET AUDITED | NOT YET AUDITED | POL §7 | Ø |
| MA-18-0057 | 3705 | Zpětná změna přes branch/regeneraci od bodu, new branch doporučena | PARTIAL | PARTIAL | §7 | Ø |
| MA-18-0058 | 3707 | Jedinečné pozice bez shared places | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0059 | 3711 | Tie first ordered result points profile | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0060 | 3712 | Tie next profile stáří, přednost novějším | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0061 | 3713 | Tie předchozí Official rank | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0062 | 3714 | Tie uložený stable token, ne RNG při zobrazení | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0063 | 3716 | Zero-point dříve ranked před new bez previous | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0064 | 3716 | Oba noví zero-order podle uloženého tokenu, ne DB pořadí | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0065 | 3718 | Tie-break součást verzované season Ranking Policy | PARTIAL | PARTIAL | POL OR | Ø |
| MA-18-0066 | 3718 | Snapshot uchová skutečné pořadí i policy, bez zpětného přepisu | PARTIAL | PARTIAL | OR RH | Ø |
| MA-18-0067 | 3720 | Viewer/Admin vysvětlí rozhodující tie-break vrstvu | PARTIAL | PARTIAL | OR UI | Ø |
| MA-18-0068 | 3722 | BestN whole integer min1 | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0069 | 3722 | 10–18 bez warning, mimo pásmo advisory yellow/orange/red roste | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-18-0070 | 3722 | Red advisory není hard block pro valid N | PARTIAL | PARTIAL | OR UI | Ø |
| MA-18-0071 | 3722 | Přesné warning barvy/práhy otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0072 | 3726 | Oficiální klasifikace všech Tour-entered ne-retired včetně nulových/inactive | IMPLEMENTED | IMPLEMENTED | OR | Ø |
| MA-18-0073 | 3728 | Samostatný junior ranking není nyní povinný | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0074 | 3730 | Juniorský filtr Tour players podle stejných MSA bodů | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-18-0075 | 3730 | Pre-Tour prospecti mimo ranking, samostatná sekce | PARTIAL | PARTIAL | OR §9 | Ø |
| MA-18-0076 | 3732 | Retired v aktuálním rankingu není, historický profil/snapshots zůstávají | PARTIAL | PARTIAL | OR RH | Ø |
| MA-18-0077 | 3734 | Starší poslední turnaj ≥30 týdnu vizuálně odlišit | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-18-0078 | 3736 | Toto není automatický Inactive lifecycle status | NOT YET AUDITED | NOT YET AUDITED | §12 | Ø |
| MA-18-0079 | 3738 | PR vedle skutečného rank, actual rank jediný Official | NOT YET AUDITED | NOT YET AUDITED | PR | Ø |
| MA-18-0080 | 3742 | PR je temporary entry value bez ranking points/falešného Official ranku | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0081 | 3744 | Health nárok injury/illness podle účinné PR policy | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0082 | 3744 | Ostatní závažné nedobrovolné překážky explicitně Admin | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0083 | 3744 | Dobrovolná pauza nebo disciplinary ban nezakládají PR | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0084 | 3744 | PR entry ano, seeding/LL jen actual TRS | PARTIAL | PARTIAL | PR §15 | Ø |
| MA-18-0085 | 3744 | Přesný timing a některé detaily případů otevřeny | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0086 | 3752 | Official default 30 qualifying weeks absence, policy-specific | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0087 | 3754 | Počítat jen týdny skutečně unable play kvůli schválené překážce | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0088 | 3756 | Neúspěšný návrat stejné příčiny nepřepíše nasbíranou absenci | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0089 | 3756 | Týdny pokusu o návrat do absence nepočítat | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0090 | 3756 | Nezneužít pravidlo pro střídání dobrovolné pauzy a hraní | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0091 | 3758 | Taxonomie, evidence, max failed returns a mezera otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0092 | 3762–3765 | Sezonní editovatelná PR policy s min absence a calculation window | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0093 | 3766 | Korekce/zaokrouhlení nastavení | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0094 | 3767 | Použití dle absence v policy | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0095 | 3768 | Policy entry purposes v povoleném scope (ne blanket seeding override) | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0096 | 3769 | Activation/expiry a povolené kategorie | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0097 | 3770 | Consumption, tie, vztah k actual ranking v policy | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0098 | 3772 | PR Case od začátku uznané absence i před kvalifikací | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0099 | 3774 | PR Case immutable snapshot původní policy | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0100 | 3776 | Nový case nová policy; zpětný edit preview/fork/regenerate | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0101 | 3780–3790 | Pracovní výpočet průměru prvních15 official ranků, ×1.10 a ceil horší | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0102 | 3792 | Window se neposouvá při testovacím návratu, skutečné výsledky uvnitř | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0103 | 3794 | Final kalibrace hodnoty PR otevřená | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0104 | 3801–3804 | Official default tiers 30–45→8,46–60→10,61+→12 uses | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0105 | 3806 | Tiers configurable sezonní policy, konkrétní case fixed | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0106 | 3808 | Přihláška samotná nespotřebuje PR, pouze přijetí právě díky PR | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0107 | 3810 | Pokud actual rank stačí, PR nespáleno | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0108 | 3811 | Withdrawal před decision cutoff bez consumption | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0109 | 3812 | Late WD/WO/no-show po acceptance přes PR use spálí | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0110 | 3813 | Nejvýše jeden use za Edition i Q→MD | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0111 | 3815 | PR spotřeba Final Commitment Deadline či pozdější definite replacement acceptance | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0112 | 3815 | Omluvené late WD nevrací use automaticky; discipline separátně | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0113 | 3817 | Skutečný ranking přednost při stejném entry ranku | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0114 | 3819 | AI strategic PR podle turnaje/actual rank/remaining/expiry/health/calendar | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0115 | 3819 | Admin override konkrétní PR rozhodnutí | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0116 | 3821 | Aktivovat prvním návratovým turnajem do 183 weeks default | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0117 | 3821 | Po neaktivaci do deadline PR zanikne, běžný návrat možný | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0118 | 3823 | Pracovní post-return validity 61 weeks i normal/WC acceptance | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0119 | 3823 | PR vyčerpáním uses skončí dřív | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0120 | 3825 | Official default World Tour/Elite ordinary individual | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0121 | 3825 | Default vyloučeny WC/Finals/team/continental/Challenger/Development | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0122 | 3825 | Povolený competition seznam historicky konfigurovatelný | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0123 | 3827 | Přesná taxonomie, health prahy, kalibrace hodnoty otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0124 | 3829 | Relapse stejného zranění původní PR Case se snapshotem | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0125 | 3829 | Pokus o návrat neobnovuje uses | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0126 | 3829 | Nezávislé injury nový case s vlastním nárokem; nejistota k review | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0127 | 3831 | Více PR Cases současně nezávislý value/expiry/uses/policy | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0128 | 3831 | Jedna přihláška/Edition zvolí jeden case, ne součet | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0129 | 3831 | Consumption jen vybraného case | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0130 | 3833 | PA timing/continuation/concurrency fixed default, později policy | NOT IMPLEMENTED | NOT IMPLEMENTED | PR | Ø |
| MA-18-0131 | 3839 | Historie #1, career-high, týdny #1 a year-end #1 | PARTIAL | PARTIAL | HI | Ø |
| MA-18-0132 | 3845 | Samostatný Season Closing každý rok vč. výsledků W | PARTIAL | PARTIAL | CL | Ø |
| MA-18-0133 | 3845 | Odcházející policy, odlišný od nového Official W1 | PARTIAL | PARTIAL | CL T18-3 | Ø |
| MA-18-0134 | 3847 | Closing navázaný na Season Closure Marker a sezonní summary | PARTIAL | PARTIAL | CL | Ø |
| MA-18-0135 | 3847 | Closing není entry/seeding/AI input | PARTIAL | PARTIAL | CL | Ø |
| MA-18-0136 | 3847 | Closing pouze season summary, ne default seznam Leaderboards | PARTIAL | PARTIAL | CL UI | Ø |
| MA-18-0137 | 3853 | Official default pohled Ranking page | PARTIAL | PARTIAL | UI | Ø |
| MA-18-0138 | 3854 | Live podle dokončených uložených výsledků aktuálního weeku (pozdější scope) | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-18-0139 | 3856 | Live přepne Viewer na nejnovější Saved Viewer Branch stav (pozdější) | NOT YET AUDITED | NOT YET AUDITED | UI §8 | Ø |
| MA-18-0140 | 3858 | Live historii neukládat, odvodit z posledního Official a Saved výsledků/current expiry | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-18-0141 | 3858 | Live cache případná, ne authority | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-18-0142 | 3860 | Přesný Live výpočet a intra-week expiring/ongoing otevřené | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0143 | 3862 | Live není povinný v PA, UI nesmí falešný live výpočet nabízet | PARTIAL | PARTIAL | UI | Ø |
| MA-18-0144 | 3866 | Country Ranking budoucí cílová funkce | NOT YET AUDITED | NOT YET AUDITED | UI | Ø |
| MA-18-0145 | 3868 | Výpočet Country Ranking otevřený | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0146 | 3870 | Starší návrh ostatních ranků potvrdit zvlášť, Race viz §26 | UNDECIDED | UNDECIDED | M | Ø |
| MA-18-0147 | 3872 | Budoucí FAX Game veřejný rating odvozený z veřejných výkonů, ne interní OVR | NOT YET AUDITED | NOT YET AUDITED | §2 | Ø |
| MA-18-0148 | 3874 | Název/perioda/atributy/vzorec/UI budoucího webu otevřené | UNDECIDED | UNDECIDED | M | Ø |

Dílčí vzorek 148 ID, 134 účinných, 118 B / 118 C posouzených. M3674 navazuje na existující MA-15-0138–0141 a MA-16-0030; M3837/3841 viz M3640/3650, PR M3748/3750/3798/3833 navazují na earlier PR case/eligibility položky. Další volné ID MA-18-0149. Zbývají kombinované detaily/end-to-end U; pokračovat §19/20/21 a další neprověřené kapitoly.

### Doplnění pozitivní kontroly T18-3 (23.12.)

Přesný B/C identický blob `672fd9145a61fb7c7afbecfbeb013b6b7030b53d` [tests/infrastructure/test_season_closing_fork_proof.py, L37–143](https://github.com/Jasmetk0/squash-tour-beta/blob/ae7f73098186bfb709db4db2ce9c1b5c27e51ef3/tests/infrastructure/test_season_closing_fork_proof.py#L37-L143) obsahuje Week60/61 výsledky, active zero effective W61 duration2, next-season boundary a fork source/zero identity. Jde o statickou kontrolu generického fixed W61 closing resolver, **ne nový běh ani native runtime pass**. Vhodný vstup po opravě pro úzký native active/expired-zero Save/reopen/Replay. Dřívější negativní T18-3 100 vs 0 zůstává. Native musí používat W reálného Run kalendáře, nikoli pevně 61.
