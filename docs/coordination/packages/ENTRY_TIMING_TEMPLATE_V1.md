# Versioned ordinary entry timing template V1 — 23 Dec 2026

**Staged / HOLD.** Independent sibling of #2398 and #2400 against
`buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68`; three added paths,
no changes to existing runtime or Saved schemas. Implements in-Run relative
timing subset of #2258 UNIVERSAL_ENTRY_POLICY_CONTRACT and historical
timeline. No historical source collection, package, approval or IP-02 clearance.

## Rules and boundaries

Master §§14/15.1: announcement at least one full week before first actual
operation, sequential Main and Q Entry windows, one frozen Tournament Ranking
Snapshot for the whole field, seed and replacement process. Default snapshot
is data completed week before Main close, published at Main close;
Admin may choose another existing snapshot. Final Commitment and Draw timing
must remain explicit. Newer owner decision allows shared versioned ATP
templates + exact edition roster and separately approved exceptions; no
approval of dual snapshots.

`EntryTimingTemplate` records integer Run-week offsets from **first play**,
Main/Q durations, explicit announcement, first operation (may precede Main
open), commitment, draw, and the snapshot-reference rule. No fixed modern
ATP dates or one-size-fits-all source defaults. Unknown required values stay
outside the complete V1 model. Template hash and the exact schedule/edition
binding are separate; resolved plan includes Run calendar and first play.
Caller must authenticate schedule fingerprint and actual published position.

`project_entry_timing_template` retains nominal ordinals, resolves valid
nonnegative positions through the existing `EditionEntryTiming` /
`resolve_entry_timing`, and compares the existing resolved weeks. A week
before Run origin is retained as a negative ordinal and blocks this
in-Run adapter. The integrated #2360 already has PrestartEntryTiming and
prestart public notice / ranking / draw binding (#2083/#2085 ancestry).
Reuse those owners when wiring the integrated tree; do not generate fake
previous-year rankings or a second lifecycle. Same-week Draw ordering at
play must be resolved by the real slot authority, not this weekly plan.

Existing #2258 text screen: 67/115 ordinary ATP 2024/25 rows have distinct
explicit Main/Q rank-date strings; not source correctness or rights proof.
Source separate-reference proposals preserve both offsets but return
SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY (even if dates coincide).
Future-to-initial-cut publication also blocks, never picks latest available.
User decision required only on an actual proposed split/adaptation, not
reopening the existing Master rule. This uses synthetic offset values and
does not assign a historical rule to any real ATP edition.

`verify_template_ranking_candidate` checks the exact existing v2 ranking
authority's Run/Branch/edition and publication week against a recomputed
template projection; it never creates snapshots, changes the rank order,
issues a publication, or establishes source authenticity. The application
owner must verify published/adopted history and accepted operations.
Entry eligibility, capacity, nominations, reserved seats, commitment,
repair and locks still belong to their existing authorities; no new
selection algorithm. `sporting_execution_ready` always false.

## Evidence and verification

31 prepared pytest cases, including cross-season W52/W61 timing through
actual resolver, explicit earlier snapshots, negative prestart and future/split
guards, invalid input and identity, actual existing frozen-ranking →
EntryField → Main withdrawal / Q backfill component tests, and two full
synthetic 27-season first-play-week matrices (1,404 positions W52 + 1,647 W61).
The latter are 3,051 relative timing checks, not season simulations or real
ATP data. Separate connector-side arithmetic reference checks all 3,051
positions with roundtrip ordinal conversion: 8 prestart / 1,396 in-Run W52;
8 prestart / 1,639 in-Run W61. Not Python execution.

`PYTHONPATH=src python -m pytest tests/domain/test_entry_timing_template.py`

Local executor previously failed. Existing #2398 and #2400 exact-head GitHub
workflows are still queued; this follow-up is staged without opening a
third PR/adding another broad CI run. Inspect current queue and review exact
staged source before opening its independent Draft PR against buuk. No
test outcomes claimed for this implementation. No merge or branch deletion.
