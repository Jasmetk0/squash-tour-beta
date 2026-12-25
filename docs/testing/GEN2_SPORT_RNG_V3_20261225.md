# Sport RNG v3 for native Gen II careers · 25 December 2026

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
