# Gen II post-Restore development: shadow experiment, no adoption

Pinned to the opt-in witness at `a2688017d350658e180a998a4f89552b7fd1428b`
(runtime #2261 `c2b20fa89d4e735b6bcf7beb8355287e9fc010e8`). Only test code
and documentation change. There is no runtime selector, Saved schema change,
migration, algorithm change in existing careers, or new acceptance gate.

## What affects randomness today

| Site | RNG input / output boundary |
| --- | --- |
| `api/gen2_admin.py`; `calendar_global_slots._freeze_slot`; `calendar_continuation_match.continuation_anchor` | Fresh Restore/Save receipt identities flow through the played Saved source/reviewed command and rally/log bindings. These are correct provenance and must remain exact. The complete sporting checkpoint includes that evidence. |
| `calendar_sporting_week.develop_and_recover`; `calendar_native_sporting_intake.project_native_sporting_birth_advance` | The existing development fraction hashes policy ID, **full checkpoint fingerprint**, explicit seed, player ID and attribute. Actual levels, age/lifecycle, annual calibration, week width, form and match counts still affect growth/recovery independently. This is the identified leak of administrative identity into development randomness. |
| `draw_authority._draw_subseed`; `canonical_knockout_feeders.CanonicalKnockoutFeederPlan.match_seed`; `calendar_global_slots.match_seed` | Explicit draw seed plus event/draw kind (including named substreams), or stable draw/edition, sporting season or week and match node. They do not salt from the just-written Saved receipt. Frozen qualification/entrant/order/policy inputs can legitimately change a draw without a seed change. No change here. |
| `calendar_global_slots._simulate_slot_match`; `matches.match_engine.MatchEngine.simulate` | The engine receives the reviewed seed and branches by match ID and ordered participants, then sets/rallies/intervals. Log anchor is retained for authentication, not the sampled sequence for this exercised path. Exact effective rules, attributes, match state and effective Health still change decisions. The same three matches had equal sporting results but differently signed log evidence in the witness. |
| `application/native_full_simulation.child_id`, `child_seed`, `_plan_step` | Existing native Full Simulation v2 derives each child ID from **the entire reviewed parent DTO plus positional index**; then derives the child seed from root seed plus that child ID. A new review ID, audit reason or expected Saved revision (same root seed) can re-key a transition's seed before the weekly kernel runs. Exact retry does not re-key it. These are unit-level derivation witnesses, not a played alternate season. Global Slot matches still get their dedicated derived match seeds. |
| `turn_pro_model.turn_pro_draw` and `initial_turn_pro_draw` | Separate established domains: ordinary draws explicitly include Run **and Branch**; opening draws include Run only. Do not equate Branch semantics with fresh Saved revisions; do not strip these scopes without a separate product decision and replay proof. |
| `calendar_prospect_birth.build_calendar_prospect_birth_event` | Profile, development and potential seeds are recorded and revalidated against the frozen birth source. The experiment reuses only the prior-roster weekly development kernel, not newborn generation, lifecycle, Health, qualification, rankings or publication. |

## Shape of a possible policy

1. Preserve every signed byte, head/root, owner, optimistic check, receipt,
   ancestry validation, log anchor, affected effective input and old event
   decoder. Only **what is passed to the stochastic draw** is a design choice.
2. Keep the existing RNG for every existing schema/record. If a new policy is
   approved, choose it at an explicit supported boundary, persist its **RNG
   version** in a new signed event schema, commit typed seed and namespace
   inputs, and rederive them independently from the authenticated predecessor.
   Unknown/missing versions in the new schema fail, not silently use today's
   default. Old events continue old byte-exact independent audit; ordinary
   historical Replay still reads recorded events.
3. This shadow uses one new, structured and versioned namespace per completed
   Run week: domain, operation scope, calendar schema, anchor year/offset/width,
   season index and week. It intentionally ignores pure horizon extension and
   any receipt/Save/Restore/revision or Run/Branch storage ID. The unchanged
   arithmetic takes the exact policy, players, ages, retirement and played
   counts, and uses the caller's recorded seed, policy label, player and attribute
   name with this salt. It is not a cache key or authority. Equality of the
   namespace alone does not imply equality of sporting outcomes. Using a full
   roster/state hash would needlessly perturb an unaffected player's fraction
   whenever a different player changed. The chosen namespace is exploratory;
   the final encoding and seed domain are not ratified.
4. Before proposing write adoption: require golden old/new version fixtures
   through real fresh restart and independent audit, true approved seed
   alternatives versus retries, both season boundary and midseason scopes,
   changed effective state/rules, ordered and reversed simultaneous slots,
   tampered metadata/foreign lineage rejection, and PAQ-128 specification of
   root-to-event substreams. Freeze one canonical cross-language byte format
   (calendar axes, exact integer encoding, labels, domain separation) if a C++
   implementation must compute this too. For Full Simulation, select a stable
   logical child key (operation and calendar coordinate, event/slot where
   applicable) separate from the signed receipt and mutable progress index;
   preserve v2 parent/child seed checks for old tasks. This is separate from
   the weekly shadow. Don't use the shadow to replay, write, accept or normalize
   historical rows.

**Product decision:** PAQ-127 promises identical outcomes for the exact saved
starting state, configuration/version, seed and command. Both original
histories meet that promise under their own reviewed signed predecessor.
Does Restore of equivalent *sporting* state additionally retain the same
weekly random stream, even though its newly signed state differs? Should
forks share the same root sporting namespace until an explicit alternative,
or intentionally advance a deterministic branch namespace? Keep the current
behavior until the Product Owner and coordinator choose; PAQ-128 covers seed
derivation and recording. Explicit “Opakovat” must still choose and record
a new seed, and retry/resume of the same command must keep its recorded seed.

## Reproduce the shadow

```sh
PYTHONPATH=src python -m pytest -o addopts= -q \
  tests/domain/test_gen2_week_rng_identity_prototype.py \
  tests/domain/test_calendar_sporting_week_kernel_equivalence.py \
  tests/domain/test_calendar_native_sporting_intake.py \
  tests/application/test_native_full_simulation_contract.py
PYTHONPATH=src python -m pytest -o addopts= -q \
  tests/api/gen2_native_restore_continuation_diagnostic.py -k shadow
```

The latter deliberately reuses the opt-in eight-player public synthetic
witness with normal signed writes and independent anchor-free audits (10
commands / 8 revisions before Restore, 14 / 13 after). After each audit the
inspection opens read-only, obtains the exact *completed* week's authenticated
Lifecycle via K-27, and reconstructs the stored developed/recovered stages
with the legacy control. It then projects the alternative in memory only. The
assertion retains the real 128→129 `Positioning` discrepancy while checking the
two complete eight-player shadow developments and recoveries agree. Current
runtime remains red for stronger cross-ancestry parity. The sibling test
`-k reproduces_owned_publication` remains intentionally red; a default
test discovery does not select this diagnostic file. No real FAX/ATP,
performance improvement or full sporting policy acceptance is established.
