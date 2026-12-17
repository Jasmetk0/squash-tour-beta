# Phase 10G: Saved identity and sporting determinism on Linux

This is a diagnostic on generated files, not a simulator, seed-policy, schema or
default change. No existing Saved IDs, published scores, authenticated log links
or stored careers are rewritten.

## Contract and mechanism

Master §17.4 guarantees the same result from the **same Saved starting state**,
rules, compatible model, seed and command. It does not say that the same world
seed alone guarantees identical results from two independently operated Runs.
After a different Save ID has entered an authenticated event, the two Saved
inputs really do differ. That is a coupling worth reviewing, even when exact
replay and retry on each Saved history remain reproducible.

The path is:

1. `api/gen2_admin.py:save` issues `gen2-saved-` plus a random UUID.
2. `experiment_gen2/native_qmain.py` freezes the real Q/Main feeder plan
   with the reviewed Saved revision ID **and** content root. A
   `GlobalSlot.snapshot_fingerprint` incorporates the frozen execution
   authorities, and the slot's accepted match provenance also includes the
   reviewed `source_saved_head`. This is real ledger provenance, not a
   random draw configuration field.
3. `experiment_gen2/runtime_l5.py:cp_fingerprint` and
   `experiment_gen2/l5hash.py:CheckpointHash` retain the exact SHA-256 of the
   canonical checkpoint, including event payloads. In the two real signed
   stores the checkpoint is equal up to revision sequence 6. It first differs
   at sequence 7, after the first W4 slot was recorded, before physical
   player values differ. Weekly advance events also carry validated
   `source_saved_head` provenance; those were not this run's first difference.
4. `domain/players/calendar_sporting_week.py:develop_and_recover` mixes the
   checkpoint fingerprint into each development roll together with the policy,
   command seed, player ID and attribute. As play progresses, actual player
   state can therefore change with a different Save UUID stream.
5. The canonical Q/Main match seed itself excludes Saved IDs:
   `domain/tournaments/canonical_knockout_feeders.py:match_seed` derives it
   from the frozen package draw seed, Edition, season and match node. A later
   real match can still have other attributes/participants/Health given the
   same number. `calendar_global_slots.py:calculate_match` projects that
   authentic sporting state into MatchEngine, with log provenance separately.

Do not turn this observation into a change to the historic checkpoint SHA or
recompute the old world. If owner/lead want equal sporting outcomes across
independently exercised copies despite different technical journaling IDs, they
should first specify an explicit versioned sporting random stream. It would
retain the unchanged v1 for every existing Run and bind the new choice at new
Run creation. The new input needs exact model/config, pre-slot sports inputs,
and an approved relationship among Run seed, operator alternatives, immutable
history, Restore and independent Branches; stripping every fingerprint or
unconditionally dropping all identities is not a safe patch.

## Controlled real result

Pinned executable runtime: Phase 10F
[`2b882c2`](https://github.com/Jasmetk0/squash-tour-beta/commit/2b882c273a64ec9b05e13d572ac59c12bacbe0c0).
Two independently created synthetic 64-player W52 careers had identical
opening receipt, world/roster/player IDs, package source, population seed 802,
ordinary command seed 231, Edition identities, draw node identities and match
participants. The test substituted two sequences of valid v4 UUIDs at the
actual Admin Save issuer, and changed no other input. It used the real ASGI
routes and SQLite (not a network or performance benchmark). No checkpoints or
ledger data were edited after Save. All 36 match seeds were identical.

| Observation | UUID sequence A | UUID sequence B |
| --- | ---: | ---: |
| Real games | 36 | 36 |
| Real rallies | 1,930 | 1,932 |
| Anchor-free replay commands | 82 | 82 |
| Saved revisions, including the opening | 71 | 71 |

Five MatchEngine contexts differed; none of the 36 matches used different
participants. The actual signed checkpoint hashes first differed at Saved
sequence 7 (W4 first slot); the full player state was still identical there.
The first player-state difference was Saved sequence 9 (W5 transition);
both arms still used weekly seed 231. The attached
[W52 evidence](evidence/gen2-saved-identity-w52-20261217.json) reconciles
these rows with the two closed SQLite revision headers, not a local
window-only hash.

This replicates the mechanism behind the earlier 1,931/1,930 observation
with a controlled intervention; the exact earlier UUID streams and full
sporting inputs for that pair were not retained, so it does not reconstruct
those old totals or claim other differences in those original runs were
impossible. The two new lineages each passed **their own** exact replay.
There is no observed same-Saved-input regression under Master §17.4.

An independent read-only reopen of both exact generated snapshots verified
one sampled first-slot accepted record had identical MatchEngine input,
Health, match seed and rally count while its Saved source/anchor already
differed. Direct comparison of authenticated W5 player attributes checked
**13 changed attribute values in 10 of the 64 players**.

The [bounded repeat control](evidence/gen2-saved-identity-first-cohort-20261217.json)
created a third fresh career with precisely the A UUID sequence. Its opening,
full observed state/receipts and all 12 authenticated match hashes equaled A;
all three completed independent 14-command replay. A vs B still diverged
in their W5 attributes, but all 12 actual first-cohort inputs/Health/seeds
and 565 rallies stayed equal. That bounded negative result narrows the
failure mode: altered technical provenance alone does not immediately
alter MatchEngine results, and physical changes are only relevant when
later fields actually consume them.

```sh
# Default invocation plays just the first 12 matches in each arm. The
# repeat control uses a third fresh career with precisely the A UUIDs.
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.saved_identity --repeat-control
# Larger reproduction plays all 36 matches in each arm and publishes S2 W1.
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.saved_identity --full-year
```
