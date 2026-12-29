# Sport RNG v3 for native Gen II careers · 25 December 2026

**Historical #2453 proposal and verification evidence.** See the [consolidated candidate](GEN2_RNG_V3_INTEGRATION.md) for the current routing, Saved contract and HOLD gates.

**Draft, internal only.** Baseline `c0adda32e6f395b9d2a374657316fba438ca16db`. See [the investigation](GEN2_SPORT_RNG_INDEPENDENCE_20261224.md) and Master §§9.2, 9.8, 17.4, 31.41. No runtime routing, new Saved field, migration, changed default or platform guarantee in this slice.

## Owner decisions

On 24 December Radim required the same sport across operating systems and Python versions for equal seed, sporting state, effective rules, compatible model and commands. Technical identities must be irrelevant. On 25 December Radim confirmed that **Fork preserves the seed and sporting trajectory** under those conditions. Only a deliberate alternative simulation receives a newly recorded seed. A retry or resume must reuse the seed of the original request. A new seed can still produce the same result. Branches retain separate histories and ownership.

This is a new native contract. Existing `checkpoint.v1` (absent weekly field) and `logical-week.v2` careers retain their recorded behavior, including legacy branch-sensitive draws. Do not repair them in place.

## Candidate player streams

`domain/players/sport_rng_v3.py` is an isolated primitive. Canonical UTF-8 compact JSON array [version, native generation seed, purpose, sporting player key, ...coordinates], SHA-256 via the existing canonical encoder. Version is `sport-rng.v3`. Seed is an integer in [0, 2^63) to match the generation request. For ports without exact JSON integers, preserve the decimal token without floating-point parsing. The first 13 hexadecimal digits divided by 2^52 give the same resolution as existing Turn Pro draws. No stateful cursor.

| Purpose | Coordinates | Intended consumer |
| --- | --- | --- |
| pro.open / pro.week | none / signed week | Already professional at opening / weekly decision |
| nr.open / nr.entry | none / effective entry week | Persistent tie token at first entry, stored once |
| self.level / self.group / self.attribute | none / group / attribute | Persistent self-perception error inputs |
| self.week | signed week | Weekly self-perception error input |

A signed week is elapsed Run weeks, with zero at the first week and negative values before it. W52 and W61 still control calendar and hazards. A longer horizon alone must leave the common prefix intact when effective events and decisions are unchanged. The key uses sporting identity, never display text. A keyword test cannot establish that the caller supplied a stable identity. Prove stability from the generated roster and cohort keys across renamed Runs, sibling branches and different storage formats before enabling dispatch. Never put a technical ID into the player key. Policy parameters affect outcomes. Keeping the same random inputs across parameter changes is a proposed comparison convention, not a promise of equal sport under different rules.

## Integration order and acceptance

1. **Freeze the baseline.** Keep literal legacy Turn Pro draw and tie inputs. Add two small pre-change native Saved fixtures before any serializer edits, one per weekly path. Check old bytes, revision roots, full root Replay, cold reopen, Restore, Fork and continued play against the old implementation. Mutated source or lineage must still fail closed.
2. **Versioned persistence.** Bind the contract in NativeSetup, initial world, authenticated origin validation and preview/confirmation. Absence uses the exact old path and serializes no new field. Reject unknown versions, contradictory weekly settings and origin/world mismatches before mutation. Preserve real Run/Branch IDs, package fingerprints and provenance. Runtime metadata is diagnostic. Do not remove it from authenticated legacy input. Validate Fork and Restore against the inherited version and seed. Record an explicit alternative seed at its effective boundary without regenerating the past.
3. **Wire consumers together.** Cover calendar_initial_world creation and validation, turn_pro_model draws and verify_turn_pro_decision_evidence, perception (persistent versus weekly), PlayerTurnProDecision.tie_break_token and calendar_lifecycle opening verification. Inspect fax_preseason separately for negative weeks. Include the same-week Turn Pro ranking projection regression from #2451 when composed. Do not change the default or expose a partially implemented v3 in a playable save.
4. **Portable arithmetic.** Pin integer sampling, ranges, choice and shuffle, tie ordering and all branch-sensitive probability transforms before claiming platform parity. Audit core/rng.py, native match RNG, stamina, match engine, player generation, development and self-perception. Test threshold neighbors, Python vs C++ and serial vs parallel including compiler settings. Measure performance separately. A common digest alone cannot prove arithmetic equivalence.
5. **Differential proof.** Use a small W52 and W61 prefix. Vary name, Entry v1/v2, command IDs, path, branch ID, Python metadata, scheduling and horizon individually. Compare sporting fields from the actual roster, weekly attributes, Turn Pro, NR order, Entry, draws, match and rally results, awards and rankings. Preserve separate integrity checks for each store. The existing measure_gen2_integration._sport masks every 64-hex string and removes portfolio_result. Never use that alone to validate tie tokens or Entry. Do not pin _identities for this test. Change a seed and an actual outcome field as negative controls. First divergence must identify step, entity and field.
6. **Release gate.** Only after short proofs, plan the agreed full FAX S1 matrix on supported Windows/Linux and x64/ARM runners, Python 3.11/3.12 where supported, with Python/native parity and paired cost evidence. No 20/25-season campaign for RNG. Default activation for new careers requires Radim's decision. No change to distribution scope.

## Evidence boundary

The accompanying tests exercise pure legacy functions and the proposed bytes only. They do not execute a Run, validate the prospective schema, prove platform independence or solve population depletion. Full root Replay here means the integrity audit. User-facing Match Replay continues to read the saved authoritative log.


## Verified opening identity and legacy Fork prerequisites · 25 December

The follow-up smoke tests are on the coordinator's verification branch. They make no production or persistence changes.

- `tests/api/test_gen2_turn_pro_fork.py`: actual positive Turn Pro evidence, NR token, repeated Execute, cold restart and independent root audits on the two branches. [23/23 including the primitive cases on Python 3.11 and 3.12](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51819731567). The two runtime histories use the existing logical-week.v2 contract. The W2 seed 231 has zero positive decisions and seed 232 exactly one on this cohort.
- `tests/api/test_gen2_sport_rng_opening_identity.py`: [actual production preview/initial-world path on Python 3.11 and 3.12, 2/2 on each](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51821824347). Exact checkout `959a36f25e5104edb72bb3aacce6b9313e8b3a21`. W52/O1 and W61/O37, 24 generated players, generation seed 802. Independently change the Run name and extend the horizon from 2 to 5 seasons. Require distinct Run, Branch, revision and bootstrap fingerprints. Require all roster fields except the two explicit bootstrap receipt fields to match. The existing source_pool_player_id equals the actual generated player_id; the latter is `P-{start year}-{country code}-{sequence}` for this path. Supply that stable key to the isolated v3 primitive and match all tested draws, tokens and digests. New generation seed 803 changes source generation and candidate draws. The old opening draw still demonstrably consumes technical Run ID.
- This proves the opening keys for native generated pools under those changes, within each tested runtime. It does not assert equal initial Turn Pro lifecycle in legacy careers, cross-runtime equality of the complete roster or actual playback under v3. It does not cover imported/manual players, prospective cohorts or Entry-result-format changes. Keep non-sporting metadata authenticated.

### Portable arithmetic and seed composition boundary

- `core/rng.py` delegates randint/choice/shuffle/uniform to Python's random.Random. Its v1 child derivation uses pipe-separated str(part) material, so a literal pipe inside one coordinate aliases two coordinates. Do not silently change that legacy encoding. New typed, versioned seed material must distinguish coordinate types and boundaries.
- `experiment_gen2/match_rng.hpp` already contains an optimized integer MT19937 implementation seeded through init_by_array, exact 53-bit binary64 draws and BLAKE2b-128 child material. `test_gen2_match_rng.py` checks its sequence against the Python wrapper (including two MT state cycles, first_randoms and mixed draws); this is relative parity against that interpreter, not an absolute future-version contract. Pin external literal seed/draw/range vectors for the selected algorithm and the independent reference/fallback. Native supports 128-bit nonnegative seeds and limited randint spans; it has no shuffle method. Do not assume it can replace the whole generation RNG. Prefer reusing this established fast path for match draws if the new contract permits it; do not insert SHA-256 per rally or require native module availability. Measure any new dispatch and verify fallback with the same literal vectors.
- `turn_pro_perception._normal` uses log, sqrt, cos and pi; readiness uses exp and Turn Pro uses log1p/expm1. Match/stamina and population weighting also need their own arithmetic audit. Matching RNG integer material is insufficient if these computations differ at a decision threshold. A portable implementation must define the exact transform/rounding and test values around every decision boundary; don't silently change calibrated distributions to achieve equality. Preserve previous model paths exactly.
- The current opening roster identity test cannot be reused for later-born prospects unchanged. `native_calendar_cohort_service.build_native_calendar_cohort` feeds the technical run_id into variation, volume, prospect identity and five seeds. The cohort sporting key and its volume/profile source must be redesigned together for new careers, with explicit storage ownership preserved. Existing later-born personality omissions are neutral in Turn Pro; adding traits requires separate versioned treatment and a real birth-to-Turn-Pro regression.

Next: coordinate the frozen Saved fixtures prepared by Codex before changing the version fields or dispatch; use both follow-up tests in the next RNG integration candidate. The verification workflows stay diagnostic-only.


### Cross-runtime opening witness

[Exact test checkout `1575f31ae1546ff0efb180275463ec1faae2e73b`](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822221205): 24/24 cases in all three jobs, Linux x64 Python 3.11.18 (5.62 s) and 3.12.16 (5.62 s), Windows x64 Python 3.12.10 (6.12 s). Compared the actual emitted JSON witness objects across all three jobs, including complete roster digests, candidate stream digests and every per-player digest, two calendars and two generation seeds. All identical. Only the two technical bootstrap receipt fields are excluded from the player projection; separate assertions require distinct owners/receipts under renaming and horizon extension. The projection is generated using an independent JSON encoder, without masking arbitrary hashes.

| Calendar | Generation seed | Roster SHA-256 | Candidate streams SHA-256 |
| --- | ---: | --- | --- |
| W52/O1 | 802 | `c43d934ec42767973e95a062b05ea0bfe3a027d3ea2edd87f767b64c96041650` | `cc7a1847b96b1ea755205b02046fe57dfa0f7e0c2d118a01a98b3482625168b3` |
| W52/O1 | 803 | `56b41fb01473d349f1dc91015f2115acf6e8802cc32875301bcfff8d878cf625` | `eebfdc769c013481883f4d684fee98239352db4c452b57086798b2e2e409dccf` |
| W61/O37 | 802 | `c7f6c5ef827110cc669aabb3c156ceafa2f24c7c7a7af1a8cfbab3aee27de1a6` | `6be33e1396fadff017b686106fd41c1b834b581a6e83f1694df46e48012c21e0` |
| W61/O37 | 803 | `96467a5e21c247fc0ae53f3735dc042b5cf708375540f809e31097407e27ce84` | `5bfef1fc62c9cf363968bbe70868b5cee9a814beeda8a4851f13ae597fe6651d` |

Literal observed hashes are now pinned in the smoke test as compatibility witnesses. This is a tiny sample of actual legacy opening generation plus candidate v3 draws, not a fully dispatched v3 career or proof of OS parity for all sport. No change to lifecycle, Saved format, native match RNG or defaults.
