# Phase 10D handoff: mixed schedules and legacy retirement

## Stage 8 — hold mixed cross-week and same-week Editions

The supported Phase 10C shapes are a single W52 cross-week 4/4/1 Edition,
a same-week W52 4/4/1 pair, and two such pairs in consecutive seasons. They are
not interchangeable. There are two independent blockers:

1. **Owned sources and approvals.**
   [`native_creation._read_edition_document`](../../src/beta_engine/experiment_gen2/native_creation.py)
   routes two same-scope entities to
   [`NativeQMainPair.__post_init__`](../../src/beta_engine/experiment_gen2/native_qmain.py).
   That requires both to be v2 with the same play/review dates and exact
   schedule; the cross-week v3 shape has explicit per-phase dates. The existing
   [preview negative `test_configured_pair_preview_refuses_unreviewed_compositions` (`cross-week` case)](../../tests/experiment_gen2/test_native_qmain_inputs.py)
   checks that two otherwise-authored entities cannot enter the runtime as a
   pair. A different, non-colliding slot does not change this. Passing one
   package at creation and adding the second ad hoc also fails:
   [`L5Runtime._preview_general`](../../src/beta_engine/experiment_gen2/runtime_l5.py)
   admits only its named reviewed Package Editions. A future owned composition
   still needs distinct authenticated Saved approval bases, exact review time
   and disjoint fields; preserve `pair_review_blocker` and the origin checks
   in `verify_live_sources` rather than merely loosening the constructor.
2. **Cold terminal evidence.**
   [`edition_inspection._scan_cross_week`](../../src/beta_engine/experiment_gen2/edition_inspection.py)
   rejects any frozen slot whose cross-week authority is not the only
   authority (`Mixed cross-week closed slot is outside this pilot`). This is
   independent of valid shared scheduling: [`next_schedule` / `freeze_slot`](../../src/beta_engine/domain/tournaments/calendar_global_slots.py)
   already gather due matches by actual physical slot, and
   [`accepted_positions`](../../src/beta_engine/domain/tournaments/native_cross_week.py)
   filters the original records to the exact Edition, frozen authority and
   week/slot. A mixed slot must produce both complete terminal projections,
   exactly once, from the **same authenticated slot**. Do not remove the
   guard, rewrite the slot into two pseudo-slots or rely on the current
   week-partitioned reader. Without the cross-week reader, Q and Main are
   split; unhindered shared scanning through `completed_tournaments` also
   enumerates both authorities and needs explicit Edition scoping. The
   experimental [ActiveRead mount](../../src/beta_engine/api/gen2_admin.py)
   explicitly refuses cross-week.

No narrower mixed Run can be enabled by configuration alone. The safe product
slice is to expose the already supported shapes only in separate reviewed Runs
when their profiles are proven; the current managed catalogue offers only its
authored W52 same-week preset and manual mode. For a future first mixed proof,
use the existing global scheduler with two reviewed disjoint 4/4/1 fields,
shared review/announcement, Q of A and play of B in W4, A Main in W5. Own a
versioned mixed source rather than reinterpret old v2/v3 approvals. Start with
a serial cold reader; prove both terminal projections even after compaction,
B's W5 and A's W6 ranking, actual A feeder after W4 Save/restart, unchanged
source under Restore/Fork, batch versus reversed match order and anchor-free
replay. Reuse the two extant HTTP journeys
([cross-week](../../tests/api/test_gen2_native_qmain_cross_week.py),
[shared same-week slot](../../tests/api/test_gen2_native_qmain_overlap.py))
as controls, not evidence that the combined case works.

## Stage 10 — do not retire stock coverage on the browser milestone

The managed real-browser smoke replaces none of these still-supported paths.
Keep shared sporting/data contracts even when the old transport is retired.

| Keep | Contract the managed smoke does not replace |
| --- | --- |
| [Stock standalone acceptance](../../tests/application/test_standalone_match_acceptance.py) | The default stock empty Run, separately authored players, old standalone API, explicit Saved/reopen and metadata. The managed manual route exercises a different L5 path; existing Run Create remains the stock default. |
| [Gen II migration/fallback and startup controls](../../tests/api/test_gen2_internal.py), [startup](../../tests/api/test_gen2_startup.py) | Existing stock saved career loads, owner and format refusal, opt-out and no unintended stock migration. Creating a new parentless Run does not exercise migration or fallback. |
| [Existing canonical Q/Main](../../tests/api/test_native_canonical_knockout.py), [Turn Pro/entry](../../tests/api/test_native_canonical_knockout_turn_pro_v87.py) | Reference draw ownership, broader FAX geometry, mid-slot recovery, historically bound points and eligibility including actual Turn Pro. A small generated preset and reviewed selection are not those paths. |
| [Cross-season and Saved Viewer](../../tests/api/test_native_cross_season_edition.py) | Public visibility and ranking across a season boundary; consecutive weeks within one season or an internal Admin projection are not substitutes. |
| [Full archive](../../tests/api/test_full_run_archive_api.py), [custom](../../tests/api/test_custom_run_archive_api.py), [archive boundaries](../../tests/api/test_run_branch_archive_boundaries.py) | Stock multi-Branch ownership, import/retry and archive scope or checkpoint contracts. The new operator checkpoint smoke restores only one exact-runtime L5 lineage to a fresh path. |

Only stock-specific table layout/dispatch assertions become retirement
candidates after the corresponding path is explicitly retired, with a precise
predecessor-to-successor coverage map reviewed on exact heads. No dependency
or test is removed here. This note uses the composed source and existing
separate test evidence; it does not claim a new mixed execution.
