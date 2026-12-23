# Universal ordinary knockout award template V1 — 23 Dec 2026

**Draft / HOLD.** Independent sibling of #2398, based on the same buuk
`fa4cd02dc5227768f75b3d12d3501a40ded30a68`; no dependency on its pending
seed-policy code or ongoing Gen II integration. Implements the fixed-stage
knockout subset of #2258's existing UNIVERSAL_AWARD_POLICY_CONTRACT and
synthetic probe. ATP 2000–2026 remains the target; no real source ingestion,
edition approvals or rights clearance, no Master change or production pack.

## Contract

- A strictly typed, frozen, exact revision of a fixed-stage award table has
  explicit ranking status and physical Main / per-section Q capacities.
  Immutable ordered stage records represent every expected stage. Explicit zero
  is valid, missing is not; ranked and unranked are distinct. Legacy aliases,
  duplicates, omitted/extra stages, negative/boolean/fractional values and
  ascending awards reject. An unranked event cannot carry any point table.
- An edition selection pins format fingerprint + award ID, revision and
  fingerprint. A supplied format's exact physical Main and Q capacities must
  agree. Different editions/formats with the same physical stage vocabulary
  can reuse one award revision (e.g. padded 28 and full 32 Main).
  The caller must authenticate the format, authorization/effectivity and
  actual entry/result context; a digest string alone is not evidence.
- Reuse the domain `knockout_loss_point_stage` and
  `normalize_ranking_points_table`. Physical Q loss rounds are preserved in
  the immutable template; current compact stage vocabulary can collapse
  earlier Q rounds **only when the values agree**. Distinct early Q awards
  remain valid authored data but yield Q_STAGE_COLLISION and no native table.
  No modification to historical Draw, result, award or ranking schemas.
- `canonical_point_distribution` is a projection/hint; None is a blocked
  adapter, empty tuple an explicitly unranked event. No persistent authority,
  award issuance or future ranking publication. `sporting_execution_ready`
  is always false. Ranking validity, historical Best N, special bonuses,
  Race, group/hybrid, disciplinary and entry policy are separate; no inferred
  2000-era bonus or contemporary scoring rule.

The existing `scheduled_point_distribution` implementation in buuk and
`#2360@fb734d9d9186ad0b1545d212836a460d93d78c12` is text-identical. Tests
compare candidate distribution against that existing real mapper rather
than overwrite it. A later adapter should reuse the established result and
rank owners in the integrated candidate, preserving replay and old awards.

## Targeted tests and evidence

`PYTHONPATH=src python -m pytest tests/domain/test_knockout_award_template.py`

33 prepared cases: seven shape/mapper comparisons (no Q, one to seven Q
rounds, Main2–128), deep collision, explicit zero vs unranked, exact
cross-edition/version binding, eleven invalid template cases, four invalid
point values, five format conflicts, malformed-copy/binding guard,
two W52/W61 actual point-composer and calendar-ranking component cases.
The latter use synthetic completed-result fixtures (not MatchEngine games):
award totals 137/106/73/66, Q + Main and LL composition, no early publication,
and expiry on the respective existing clock. No actual persisted Save/reopen,
native season, matched historical table approvals or whole release claims.

Local executor provisioning failed. Python tests pending exact GitHub CI;
static review and file readback are not test execution. Do not equate any
green domain checks with ATP career acceptance.

## Next steps

Integrate the fixed-table adapter only on the accepted joint engine; extend
separate group/hybrid and historically bonus-bearing policy after Master
and exact authorized historical rules are reviewed. Keep #2397 approval
packet roster + independent source-use gate. No production table is
materialized from a template without the complete binding and owner approval.
