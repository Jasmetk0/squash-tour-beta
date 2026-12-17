# Phase 10C pilot: one authored native Q/Main Edition

This is bounded synthetic engineering evidence, not a rollout. The project already
has canonical knockout feeder/simulation logic and a Main-only natively created
Tour. This slice joins them on a parentless L5 career with one explicit package,
not by migrating a stock career or introducing another tournament engine.

## Scope

- Uses the existing Category document and native creation CLI under exact
  preview/confirmation. The candidate must not consult later package bytes or
  authorize a changed file by reusing the original preview fingerprint.
- The authored fixture is an 8-entrant Main with 4 Qualification entrants
  in two sections, one qualified winner per section, and zero Main BYEs
  or wild cards. Both phases occupy explicitly ordered slots in **one**
  W61 play week, after earlier announcement. There is no claim of registering
  total historical ATP editions, importing historical schedules or supporting
  arbitrary cross-week packages.
- Entry, allocation and Draw are derived together in one reviewed operation
  against the exact saved native Run, current professional lifecycle and
  official ranking. This is not a new self-service entry user interface.
- Match authority comes from the existing frozen same-slot MatchEngine path.
  No test-supplied result can become a qualifier. Ranked awards are produced
  from accepted records and enter the next actual published week.
- Independent anchor-free replay is the authoritative control, not equal
  regenerated player attributes after signing a new Restore. Preserve
  rollback/ownership and original source scope. RNG policy is unchanged.
- Suite eligibility is not decided by this note. Keep the existing Main-only
  and stock/migration regression paths. The end-to-end pilot test is a scoped
  local smoke, not an instruction to schedule extra GitHub Actions.

## Reproduce the actual pilot

On the isolated candidate with the repository's locked CPython 3.11 dependencies:

```sh
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_native_qmain_pilot.py
```

The test writes only disposable generated source/SQLite files. It exercises
exact CLI preview/commit, changed source rejection, actual native HTTP
review/Execute/Save, invalid owned-field selection, Qualification, process
restart, the Main feeder, points publication, source Fork and two Restore paths,
then audits both lineages from root in fresh CLI processes. It also executes
the first Main slot on the child after restoring the Saved Qualification,
so the child actually consumes that historical feeder. The full baseline
review remains in [the previous validation handoff](https://github.com/Jasmetk0/squash-tour-beta/blob/a55874536367d8499d5f2f772ec50dfbe683d4ad/docs/testing/PHASE10C_VALIDATION_HANDOFF.md).

## Moving coverage without deleting a contract

| Existing evidence | This pilot now exercises | What must remain |
| --- | --- | --- |
| `test_actual_q_main_partial_save_restart_and_terminal` | Same-week Q→Main feeding, real slots, Ranked awards, Saved reopen, and replay on a tiny parentless L5 store. | Existing Gold/Platinum geometry, partial-match reopen, source corruption checks, horizon extension, full ranking parity and stock Viewer context. |
| `test_v87_saved_fax_draw_admits_only_professionals` and the Turn Pro AI variant | Rejects an active but not yet professional player in the explicit approved synthetic field. | Existing external Saved Draw and real AI Turn Pro acquisition; these are not proved by an initial generated population. |
| `test_internal_gen2_migration_play_replay_and_gen1_fallback` | New career needs no Gen I schema, fixture or migration; Save/Restore/Fork and main score persist natively. | Migration, original checkpoint/fallback behavior and its rejection paths as long as those routes are supported. |
| `test_real_cross_season_edition_preannounce_play_rank_and_saved_viewer` | None for cross-season qualification or native Viewer projection. | Entire cross-season and public history test until natively covered. |

Retire only a distinct legacy implementation assertion after the old
entry point is officially unsupported and its unique recovery behavior
has a tested replacement. Keep the existing cases until the coordinator
records the predecessor-to-successor mapping and independently confirms
the replacement on the same supported scenario. Do not equate this pilot
with every prior Gen I or FAX contract.

## Local evidence on 17 December 2026

The calibrated test inputs and production code at local
`f5865bb76214f27617334a6768d90d25b2311f38` passed **22 focused tests in
57.04s** on locked CPython 3.11.18: the full real HTTP/SQLite Q/Main case
and 21 input/owner/clock tests. The new pilot validates shared CalendarEvent
dates and availability of a following ranking week at creation preview.
No database is created on a changed-input confirmation or invalid preview.

The 16 generated-player case admitted ten actually eligible professionals:
both Q matches had real accepted winners, those winners entered Main and
their Q losers did not. The seven Main matches were real accepted records.
W5 ranking exactly matched the separate Qualification and Main components,
not merely the total points. The child played the first Main slot after
restoring the exact Saved Q state; both source and child completed independent
anchor-free audits, and source HEAD never moved on child operations.

The test-only slice parent is
`36f44c552d846661a98610f7e0d5efd6743b3325` (itself pinned to
`c2b20fa89d4e735b6bcf7beb8355287e9fc010e8`). The earlier consolidated
candidate `a55874536367d8499d5f2f772ec50dfbe683d4ad` already contains
that test slice. An explicit local three-way from their byte-identical test
surface had **zero changed-path overlaps**; this does not change either
branch or certify hosted acceptance. Scoped collection/reproducibility
and Saved-depth measurement are separate branches, not runtime dependencies.

The wider native/feeder compatibility set reported **107 passed** (including
ordinary Main-only creation, ranked play, slot-order parity and historical
canonical domain/award contracts). That run started at `f3d28c2` before the
pilot-only date guard was finalized. The 22-case final run above separately
covers the resulting guard and real pilot path; counts overlap and should
not be added.
