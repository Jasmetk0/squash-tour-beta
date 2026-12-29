# Universal admission reservation contract · 2026-12-17

Continuation of #2258 at `c687b8ced3232e7d054a2ca99e0e2b2372d7f8de`, pinned buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68`; AGENTS, Master v90 in #2256 `a0f19c7eec16f34934017f5c7bae97e42838821e`, assignments, #2243 reviewed. All 27 ATP seasons 2000–2026 plus agreed GS scope remain mandatory first pre-alpha; W52 and FAX reference preserved. No change to native Gen II, CI, existing data or Master. This is a versioned *policy proposal and review instrument*, not production implementation or approved conversion. IP-02 BLOCKED; exact edition approval and source rights are independent gates.

## 1. Why capacity is not admission policy

A physical bracket has slots, occupied participant positions and BYEs. A Main qualifier destination is a position in Main, not an extra Q participant. A sporting reservation is a labeled subset of a field (possibly inside another reservation), not a new physical position. The nominal quota, actual occupant, eligibility, available reserve order, conditional trigger, fallback and time at which it can change are distinct. A Performance Bye (PB) is a shape/participation exception; do not model it as another additive entry slot.

Reuse [entry/draw binding](UNIVERSAL_ENTRY_POLICY_CONTRACT.md), the existing geometry and calendar reviews, and the same frozen Tournament Ranking Snapshot. Do not copy the existing ranked field, WC, LL, or Draw authorities into a new sport template. No individual-edition algorithm by default: a template names the geometry and admission policy revision; the edition binds evidence, explicitly permitted overrides and approval. A pack ships the selected approved data/profile revisions; neither an edition Draft nor a template version implies pack readiness.

## 2. Existing research, bounded nominal-table screen

Exact 127-row [crosswalk](ATP_GEN2_RESEARCH_CROSSWALK.md) and #1919 source revision `c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8`. All files already exist and were read (127/127), exact ID joins. No new historical research, no raw sporting data copied into this PR. Apply [existing geometry reviewer](universal_catalog_review.mjs) to distinguish 123 ordinary KO and 4 grouped events. The following count labels and arithmetic projections of the existing structure tables; not underlying actual accepted participants. No assumed zero on missing or non-numeric cells.

| Screen (overlap between labels possible) | 2024 | 2025 | Total |
|---|---:|---:|---:|
| KO editions | 64 | 59 | 123 |
| Group editions (separate selection policy) | 2 | 2 | 4 |
| Exactly one recognized DA row | 59 | 47 | 106 |
| Multiple DA scenarios | 5 | 0 | 5 |
| No recognized DA row | 0 | 12 | 12 |
| SE label | 59 | 44 | 103 |
| LE label | 33 | 24 | 57 |
| NG label | 6 | 5 | 11 |
| NG mention in DA row | 9 | 5 | 14 |
| Conditional WC textual marker | 13 | 13 | 26 |
| PB label | 1 | 1 | 2 |
| Main plain DA + WC + Q destination, comparable | 18 | 27 | 45 |
| Main base sum equals entrants, within comparable | 6 | 4 | 10 |
| Main base sum below entrants, within comparable | 12 | 23 | 35 |
| Main base sum above entrants | 0 | 0 | 0 |
| Plus separate plain scalar SE and LE, comparable | 9 | 13 | 22 |
| Plus SE and LE sum equals entrants, within comparable | 9 | 9 | 18 |
| Q plain DA + WC, comparable (all DA scenarios agree on Q when multiple) | 60 | 46 | 106 |
| Q base sum equals entrants, within comparable | 60 | 45 | 105 |
| Q base arithmetic gap | 0 | 1 | 1 |

Interpretation:

- The 35 below-capacity Main base sums are **not errors**: omitted SE/LE and other reservable branches can explain them. Equality also does not prove eligibility or release policy. Only 22 have all five strict scalar projections; 4 need source-semantics review, not hand adjustment: 2025 Bucharest, s-Hertogenbosch, Gstaad, Kitzbuhel. Their NG labels and DA descriptions demand subset/standalone disambiguation. These are review IDs, not approved profiles; the text screen can miss alternate labels or qualified numeric descriptions.
- Q Metz 2025: adding the separate explicitly numeric NG row balances the nominal arithmetic. This is one concrete candidate for a standalone Q allocation versus NG within DA, **not** a proof of the historical rule or automatic instruction to add NG. Review rule edition, actual evidence and approved adaptation.
- Five 2024 multiple-DA source scenarios (Adelaide, Auckland, Montpellier, Cordoba, Dallas) must retain their alternatives until rules resolve applicable reservations, rather than selecting the first row.
- Winston-Salem 2024/25 PB belongs to geometry/conditional state and draw owner, not participant arithmetic. A+ WC and conditional WC are a versioned eligibility/activation branch; textual flags are not an exhaustive rights-cleared eligibility inventory.
- Absence of recognized DA/SE/LE/NG/WC does not establish zero or nonapplicability. Four grouped editions must use fixed participant selection/Race/age and alternate policies, not try to force an ordinary Main/Q ledger.

## 3. Shared versioned components and ownership

| Component proposed | Meaning and lifecycle | Reuse / missing |
|---|---|---|
| AdmissionPlanPolicy | Stable ID + immutable revision, applicability (period/category/format and source/approval status), declared required buckets for each phase; allowed override fields. | Registry/binding proposal; per-edition evidence, not new algorithm. |
| GeometryPolicy | Physical slots, entrants, Q sections, destination count, BYE/PB and grouped graph. | Previous geometry contract; PB conditional branch needs explicit support. |
| SeatReservation | ID, phase, kind, count or unknown, root vs subset parent, conditions, sanctioned release target and decision phase. | New generalized contract; do not infer DA by subtracting an incomplete set. |
| EligibilityPolicy | DA/ranking, SE/LE/NG/A+ eligibility, source time, application lineage, conditions and priority. | Existing ordinary two-window and ranking authorities. Historical special conditions not implemented merely by modeling counts. |
| ReservationRealization | Resolved condition, used/remaining seats, selected eligible players and immutable assignment history, pre-window fingerprint. | Existing field/WC/LL/Draw; new special-reserve integration only by owning engine agent and reviewed contract. |
| ReleaseReceipt | Actual authority command, edition/run/branch, version, prior field and clock evidence, slot and amount, recorded order, accepted eligibility, atomic batch, replay. | Never trust an unauthenticated boolean from a profile. No automatic release on missing data. |
| EditionBinding | Profile/geometry/admission revision, approved parameters, exact provenance and approval for concrete edition revision. | Keep historical evidence separate from approved squash adaptation and rights; Draft allowed. |
 
The proposal uses DA (direct acceptance), Q (qualified Main destinations), WC, SE (special exempt), LE (late entry), NG (Next Gen reservation), A+ (conditional WC), explicit OTHER only with declared policy. A root occupies actual entrant capacity; child subsets do not increase that capacity and must be disjoint or have a future explicit overlap model. All required counts must be present as integers or unknown, not inferred zero; explicit nonapplicability differs from zero. Independent Main and Q ledger sums equal their own entrant capacities, and Q destinations in Main reconcile to qualifier output count from geometry; Q entrant capacity cannot be confused with destination count. Group selection is not this ledger. A cap, trigger, no-qualifying decision, or partial source observation is not a license to invent an exact value.

## 4. Existing code at pinned integration base

Source inspection only; no new native tests. Paths below under `src/beta_engine/domain/tournaments/`.

- `entry_field.py` blob `2a963f90f6f410f80e09eef5099c1a3b42c83045`: `TournamentEntryFieldCapacity` has physical Main size, Q draw size, qualifier spots, Main WC and BYE slots; `direct_main_slots` subtracts Q/WC/BYE. Fixed participant mode rejects Q/WC/BYE. No generalized Main SE/LE/NG/A+ bucket, or independently declared Q WC quota in this capacity class; do not flatten them into DA/WC without approved semantics. Field partition has unique player IDs, Q/DA and withdrawn partition; caller supplies eligibility rather than a universal ATP resolver.
- `wild_card_authority.py` blob `43517cb76d10d123ea19a13aabc16c9b9e9f9232`: already models original/reserve/unfilled WC, release because direct acceptance, ordered reserves and unavailable players. Preserve and invoke it, do not implement a competing wildcard chooser. Master §15.1 requires RWC first, durable WC history, implicit definitive acceptance, and atomic shared pre-window state. Only after RWC exhaustion apply ordinary replacement authority. The model's existence does not prove complete end-to-end.
- `lucky_loser_authority.py` blob `9dcffb92a8d2385d4f7d33d73fe85051ca048766`: slot/qualification-start & withdrawal authority, terminal evidence, LL candidate round/rank and linked fingerprints. Match evidence does not itself establish full accepted sporting status/eligibility; keep existing LL selection owner and its final fallback. Never fill a frozen field by changing capacity labels.
- `tests/domain/test_tournament_entry_field.py` blob `e428b84fb3be7879b7b53029274c9eaef6409436`: source confirms two-window direct cut, late Q promotion after vacancy, deterministic atomic multi-withdrawal, idempotent retry, NR stable ordering and stale rejection. These tests are not newly run.
- Prior #2083 / #2085 / #2111 evidence remains a dependency, see earlier entry contract (73/44 reported author tests, 22 actual prior job tests; no new execution). An original Main application continues into Q; Turn Pro at original entry is not bypassed by replay or a later Q application. No modification of their branches or Codex native creation.

## 5. Synthetic review instrument and acceptance

[universal_admission_reservation_review.mjs](universal_admission_reservation_review.mjs) exports a read-only aggregate reviewer and synthetic validator. No engine dependency; numbers in self-tests are invented test fixtures, not a reconstruction of actual ATP. The expected bucket ID/kind/parent list is selected from a declared template, not learned from the observed rows; known incomplete count, missing configured bucket, unresolved condition or approval/rights results in Draft. Invalid shape, duplicate buckets, unknown vs explicit no-Q conflict, over-capacity and subset overflow fail closed. `structurally_complete` means the fixture meets this limited review, not product approval. Full policy registry must authenticate expected list, required fields, geometry, evidence, conditions and exact approval; the prototype doesn't prove this authentication.

`releaseUnused` reviews simple aggregate synthetic transfer receipts and conservative capacity conservation, without a player or priority resolver, no implicit release. For root transfer debit/credit; child transfer removes subset label but does not increment parent. Refuses draft, bad scope, unaccepted/beyond-lock receipts, WC priority unresolved, duplicate receipt ID, unknown and overrelease, composite/chained release. The receipt flags are test doubles; production requires authenticated command fingerprints, transaction-local actual occupancy, stable slot lineage, prior/retry state and deterministic atomic reducer. It is not a replay implementation, save schema or substitute for existing replacement authority. Draft editing remains permitted separately from lock/qualification/draw execution.

| Gate | Required runtime acceptance (not run here) |
|---|---|
| R1 ordinary capacity | Main entrant count and physical BYEs separate; Q field capacity and qualifier outputs separate; no duplicate athletes across final active phases; qualifiers attach to Main exactly once. |
| R2 reservation realization | Eligibility and temporal source at actual cut; unused SE/LE returns through approved authority; NG subset versus standalone verified; conditional A+ branch explicit. No silently invented count or inferred applicability. |
| R3 WC / RWC | DA promotion releases original WC while preserving history; available stored RWC order first; atomic batch and idempotent accepted command, no duplicate entry; eventual ordinary replacement only after reserves exhausted. |
| R4 LL | Post-Q withdrawal fills valid slot only through existing authentic Q loss evidence/eligibility, then permitted fallback if exhausted; no post-lock replacement outside approved rules. |
| R5 replay and Draft | Incomplete plan visible and saveable as Draft, earliest dependent operation blocked with reason; deterministic same accepted revisions, same input and same field/geometry after restart. |
| R6 approval | Source rights, approved squash adaptation and Radim's exact edition revision all separate; no bulk approval from arithmetic or template approval. |

Run offline with authorized source copies and existing crosswalk (Node CLI provided, not executed here):

```sh
node docs/coordination/packages/universal_admission_reservation_review.mjs --self-test
node docs/coordination/packages/universal_admission_reservation_review.mjs \
  docs/coordination/packages/ATP_GEN2_RESEARCH_CROSSWALK.md <authorized-research-root>
```

Pure JS cores executed directly in connector-side V8 against exact existing profiles: 47/47 synthetic assertions (including source-screen cases), 127/127 joins. No local executor available; Node CLI, Python suite, CI and real Gen II play not run. Aggregate only; no real quota values persisted.

## 6. Ordered handoff

1. Keep common simple geometry/entry/calendars and FAX behavior unchanged. Coordinator first selects approved ordinary 2024 and 2025 pilot candidates with complete nominal source policy; documentation numbers are not a readiness count.
2. Resolve NG and SE/LE semantics through already collected period rules and exact edition evidence; separate rare cases (Metz, the four Main projections, five alternative DA scenarios, Winston-Salem PB and A+ conditions). Product approval may select an explicit common squash adaptation, not hide historical deviations. Only then request exact edition approval.
3. Owning engine agent, separately, connects authenticated policy to existing field/selection/replacement/Draw APIs with R1–R5 checks, first on synthetic then authorized approved 2024/25 editions. Native Gen II creation and existing #2083/#2085/#2111 dependencies remain independent, no changes here.
4. Evaluate reuse by historical rule period and category, then extend through remaining ATP seasons, not 1,600+ custom algorithms. Every edition is still checked for identity, applicability, missing data, special-case exception and Radim's approval. FAX must stay reference-playable, FIFA/PSA can reuse capacity/subset mechanics only when appropriate (their team/fixed selection, group/KO or other rules not ATP defaults).

No production pack, source record, core, CI, Master change, no merge.