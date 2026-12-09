# Semantic replay acceleration — composed canonical fingerprints (2026-12-09)

Draft evidence for one production Draft PR (branch
`claude/trusting-archimedes-df9yam`). No sporting rule, schema, Saved format,
fingerprint value, confirmation, authority, transport bound or verification
step changes. Timings are diagnostic, never a pass criterion.

## Result in one paragraph

On the authentic W16 fixture the cold native lineage validation replays the
HEAD component (121 receipts/commands) and about half of that replay was
canonical encoding of the SAME player records again and again (85,760 record
occurrences in the HEAD checkpoint, 16,529 distinct values). Inside the
existing private replay scope the canonical JSON of each exact record value is
now encoded once and the enclosing slot/week/event encodings are composed from
those bytes, byte-identically. HEAD component replay: **55.3 → 34.1–36.8 s
(−36 %)** in alternating fresh processes on buuk + #2024 + #2038. Whole cold
Preview: **−24 % on buuk** (418.7 → 316.4 s) and **−8 % on buuk + #2024 + #2038**
(153.8 → 141.1 s); cold Inspect −14 % / −9 %. The standard 120 s transport
still times out for W16 cold Preview with or without this change (about 21 s
missing; see *Remaining*). Every response, replay evidence and stored history
hash is identical between arms.

## Inputs and exact revisions

* Fixture: authentic W16 Saved-draw database from #2006 (97 revisions, week 16,
  1,040 players), artifact 15848348524 of run 47348072304.
  `input.sqlite` SHA-256
  `41755a18d5b72fd0bf4c04b571c3dd5ba3f4f3d41100975e72d33797ca9baf36`
  (checked before and after every copy; the input is opened read-only).
* Machine: 4 vCPU / 15 GB cloud container, Python 3.11.18, locked
  `.github/requirements/fast-ci-linux.lock.txt`. One measured process at a
  time, pinned to CPU 0 (`taskset -c 0`), fresh process and fresh fixture copy
  per run. During the cold Preview/Inspect runs two pytest processes ran on
  CPUs 2 and 3 (same for every arm, alternating order); the Full Simulation
  pass and the committed-tree phase runs had the machine to themselves.
* Arms:

| Arm | Commit | Tree | Content |
|---|---|---|---|
| A | `5a15b08c30cfee19250989bfdaf4d6b5c432d473` | `56a330d4` | `buuk` at assignment |
| B | `a9f27916e4026f95896a911bc786bfa0b8b8fe2c` | `b7fc440c` | A + this change |
| G | `00721302dfcc810506e9b104f57f74e70f3ceaf1` (local merge) | `80038f5a` | A + #2024 `b0517802` + #2038 `b31e491e` |
| GB | `4df04d57d9923b5d849f92a6e69fd3196f4f028f` (local) | `1b4b9f67` | G + this change (cherry-pick of `a9f2791`) |

G/GB are local integration trees only (never pushed): `git merge` of the two
open PR heads into `buuk`, no conflicts. Later commits on this branch change
only tests and this document.

## Where the HEAD replay time went (before)

py-spy (100 Hz) of `_to_branch_saved_revision(validate_components=True)` for
the HEAD revision, G tree, GC paused, 4,561 samples ≈ 45.6 s. Each sample is
attributed to the innermost matching frame:

| Category | G (before) | GB (after) | Kind |
|---|---|---|---|
| Fingerprint: canonical encode + SHA-256 | 21.8 s (47.8 %) | 12.1 s (38.6 %) | implementation overhead |
| Decode / strict parse of stored components | 9.4 s (20.7 %) | 8.1 s (25.8 %) | mandatory validation of stored bytes |
| Object construction / validation / copy | 7.2 s (15.8 %) | 4.0 s (12.7 %) | implementation overhead |
| Development / lifecycle / health / intake / ranking | 2.7 s (5.9 %) | 2.4 s (7.6 %) | sporting work |
| Match recomputation (MatchEngine; inclusive 3.3 s / 3.6 s) | 2.1 s (4.7 %) | 2.3 s (7.4 %) | sporting work |
| Text proof / span hash of stored bytes | 1.6 s (3.4 %) | 1.8 s (5.8 %) | mandatory proof |
| Value comparison (`__eq__`) | 0.8 s (1.8 %) | 0.7 s (2.2 %) | mandatory comparison |

(GB column: 3,122 samples ≈ 31.2 s of the GB-pyspy3 run.) Actual sporting
recomputation (matches plus development/lifecycle/health/ranking) is about
6 s, ≈ 13 % of the HEAD replay; repeated derivation of the same sporting
state is already avoided by #2013/#2025/#2034/#2037 (identity memo, prefix
memo, match reuse); the rest is encoding, decoding and model construction.

Instrumented counts on G (one HEAD replay): checkpoint events encoded 104×
(495 MB of canonical JSON, ≈ 7.6 s), `GlobalSlot.snapshot_fingerprint` 168×
(313 MB, ≈ 4.9 s), roster `records_fingerprint` and intake fingerprints
≈ 3 s, `GlobalSlot.model_validate_json` 56 calls for 28 distinct texts
(`prepare_global_slot` runs once in the replay step and again in the command
executor, which compares both slots).

Ancestors (oldest-first, 39.5–45 s) are stored-bytes work (text proofs, span
hashes, strict decode) inside #2038's area and are not changed here.

## What changed

1. `domain/canonical_records.py` (new). Inside `replay_value_scope` only:
   * the canonical bytes of an exact `PlayerSportingRecord` or
     `CalendarContinuationMatch` are memoized under
     SHA-256(qualname ‖ 0 ‖ `to_json(record, by_alias=False,
     inf_nan_mode="constants")`) — the record's CURRENT json-mode text, the
     same injective key argument as `checkpoint_prefix_memo` (#2025); an
     identity fast path keeps the object alive so its id cannot be reused;
   * a model's canonical JSON is composed as `{` + sorted `key:value` members
     + `}` where record arrays are `[` + joined record bytes + `]` and nested
     composable models recurse; the comparison text used by
     `collect_checkpoint_value_hashes` is composed the same way;
   * composition applies only to exact declared types with no computed
     fields, model/field serializers, `exclude` or `exclude_if`; any subclass,
     list instead of tuple, extra key or encoder error takes the original
     `json.dumps(model_dump(mode="json"))` path (which raises exactly as before);
   * bounded by 256 MiB of retained bytes and 262,144 identities, FIFO.
2. `calendar_global_slots.py`: the incremental checkpoint fingerprint,
   `appended_checkpoint_fingerprint` and `GlobalSlot.snapshot_fingerprint`
   use the composed bytes; `freeze_slot` validates identical slot JSON text
   once per replay scope (`_validated_slot_json`, SHA-256 of the complete text,
   successes only, 8 entries); `GlobalCompetitionCheckpoint.players` and
   `.tournaments` are memoized per object with `identity_value`.
3. `records_fingerprint` and `CalendarNativeSportingBirthAdvance.fingerprint`
   use the composed hash inside the scope.

Outside the replay scope every caller runs its original code. Nothing is
persisted, nothing becomes a validation proof, no stored `verified` flag or
attestation is read, and every replay still recomputes, re-validates and
compares every command exactly as before.

## Equivalence and safety evidence

* Byte equality on real data: on the W16 HEAD checkpoint every one of the 42
  events (canonical bytes and comparison text) and all 28 slot snapshots were
  composed and compared with the original encoding (`exp_equiv`, scratch);
  the full checkpoint fingerprint equals the stored one.
* `tests/api/test_canonical_record_composition.py` (new, 7 tests, real
  HTTP/SQLite Saved v2 checkpoint): every reachable model composed == original
  (cold memo, warm memo, deep copies), slot snapshots, roster and advance
  fingerprints; changed records (form, Unicode id, attribute order/length)
  never reuse bytes; in-place mutation via `object.__setattr__` cannot leak
  old bytes to an equal fresh value; subclass / excluded / serialized /
  computed fields fall back; lone surrogate raises `UnicodeEncodeError`
  exactly as before and is not remembered; tiny bounds keep results exact;
  `_validated_slot_json` shares only identical text, re-raises errors, is
  bounded and inactive outside the scope; terminal players/tournaments memo.
* The replay evidence digest of the full cold lineage (`evidence_sha256`
  `d1f377a1289761edd844a25eb25aa59beccf7d12020505607a7a0700f9969578`, over
  every revision id/hash and the replay evidence keys) is identical in all
  G/GB/A/B phase runs; cold Preview response SHA-256 `e71234ee…bbea0` and cold
  Inspect `1450a92e…f742` are identical in every arm.
* Two existing tests counted raw `json.dumps` / `_canonical_bytes` calls as
  "one event encoding"; their counters now count one composed encoding as
  one (assertions unchanged): `test_checkpoint_decode_cpu_reuse.py`
  (equal history skips every event encoding; an appended event encodes only
  the new one) and `test_native_week_transition_performance.py` (warm append
  encodes only the new event).

## Cold Preview / Inspect A/B (fresh process per run, alternating)

`scripts/profile_semantic_replay_ab.py`, 3600 s diagnostic transport unless
noted; raw lines in `semantic_replay_acceleration_20261209/cold.jsonl`.

| # | Mode | Arm | Wall | CPU | Peak RSS | Response |
|---|---|---|---|---|---|---|
| 1 | Preview | A | 417.6 s | 414.4 s | 5,738 MiB | `e71234ee` |
| 2 | Preview | B | 308.8 s | 306.4 s | 5,956 MiB | `e71234ee` |
| 3 | Preview | B | 324.0 s | 321.9 s | 5,916 MiB | `e71234ee` |
| 4 | Preview | A | 419.8 s | 416.6 s | 5,749 MiB | `e71234ee` |
| 5 | Preview | G | 156.5 s | 155.4 s | 5,965 MiB | `e71234ee` |
| 6 | Preview | GB | 140.9 s | 139.7 s | 6,195 MiB | `e71234ee` |
| 7 | Preview | GB | 141.4 s | 140.4 s | 6,145 MiB | `e71234ee` |
| 8 | Preview | G | 151.0 s | 149.8 s | 5,976 MiB | `e71234ee` |
| 9 | Inspect | B | 166.8 s | 165.1 s | 5,454 MiB | `1450a92e` |
| 10 | Inspect | A | 198.2 s | 196.6 s | 5,350 MiB | `1450a92e` |
| 11 | Inspect | A | 194.5 s | 193.2 s | 5,305 MiB | `1450a92e` |
| 12 | Inspect | B | 172.7 s | 171.2 s | 5,457 MiB | `1450a92e` |
| 13 | Inspect | GB | 142.5 s | 141.7 s | 5,904 MiB | `1450a92e` |
| 14 | Inspect | G | 156.9 s | 155.9 s | 5,724 MiB | `1450a92e` |
| 15 | Inspect | G | 156.5 s | 155.3 s | 5,751 MiB | `1450a92e` |
| 16 | Inspect | GB | 143.1 s | 142.1 s | 5,855 MiB | `1450a92e` |
| 17 | Preview, 120 s | GB | 120.1 s | 119.4 s | 5,852 MiB | TimeoutError |
| 18 | Preview, 120 s | G | 120.2 s | 119.4 s | 5,721 MiB | TimeoutError |
| 19 | Preview, 120 s | GB | 120.1 s | 119.2 s | 6,128 MiB | TimeoutError |
| 20 | Preview, 120 s | G | 120.1 s | 119.2 s | 5,729 MiB | TimeoutError |

| Comparison | Before (mean) | After (mean) | Δ |
|---|---|---|---|
| Cold Preview A → B | 418.7 s | 316.4 s | −102.3 s (−24.4 %) |
| Cold Preview G → GB | 153.8 s | 141.1 s | −12.6 s (−8.2 %) |
| Cold Inspect A → B | 196.4 s | 169.7 s | −26.6 s (−13.6 %) |
| Cold Inspect G → GB | 156.7 s | 142.8 s | −13.9 s (−8.9 %) |

Peak RSS rises by 100–230 MiB (+2–4 %; the bounded record memo). The much
larger gain on plain `buuk` comes from cyclic-GC work proportional to the
avoided allocations; #2024 pauses GC, so on G only the CPU work remains.

## Cold lineage phases (GC paused inside the harness)

`scripts/profile_cold_lineage_phases.py` runs the repository's
`_validated_branch_revision_lineage_in_session` directly and times the HEAD
component replay and the ancestors; raw lines in
`semantic_replay_acceleration_20261209/phases*.jsonl`.

Alternating G, GB, GB, G (GB = the same source as `4df04d57`, measured before
it was committed, so `head` reads the G merge):

| Arm | HEAD replay | Ancestors | Total | CPU | Peak RSS |
|---|---|---|---|---|---|
| G | 55.32 s | 44.95 s | 133.88 s | 135.6 s | 5,639 MiB |
| GB | 36.76 s | 43.77 s | 114.64 s | 116.1 s | 5,751 MiB |
| GB | 34.07 s | 44.14 s | 110.87 s | 112.9 s | 5,744 MiB |
| G | 55.28 s | 41.57 s | 131.62 s | 133.9 s | 5,665 MiB |

HEAD replay −19.9 s (−36 %), ancestors unchanged, whole lineage −15 %.
Committed-tree repetition: see *Committed-tree phases* below.

PHASES_COMMITTED_PLACEHOLDER

## Whole W16 Full Simulation pass

FULL_PASS_PLACEHOLDER

## Remaining (not changed here)

* Cold Preview on GB is ≈ 141 s: lineage ≈ 111–115 s (HEAD replay ≈ 35 s,
  ancestors ≈ 44 s, revision text proofs ≈ 30 s) plus the native context
  after validation (≈ 8 s: the live checkpoint row is not stored in canonical
  key order, so `_live_checkpoint_matches_saved` must hash its full 204 MB
  canonical value, ≈ 3.7 s; the replayed checkpoint's fingerprint in a new
  scope, ≈ 3.9 s) and process start/plan.
* HEAD replay after this change: strict parse of the stored checkpoint
  (≈ 17.5 %, mandatory), decoded checkpoint fingerprint (≈ 9.5 %), Tour
  fingerprint (≈ 5.4 %), slot JSON validation (≈ 4 %), composite proven-hash
  keys (≈ 4 %). Candidates: a value memo for Tour receipt/edition encodings
  in `_incremental_tour_fingerprint`; sharing the record memo between the
  decoded and the replayed checkpoint fingerprints is already in place.
* Ancestor proofs/span hashes belong to #2038's area.

## Overlap check

#2038, #2024, #2021, #2031 and #1992 do not touch the changed source files.
#2033 (diagnostic, do-not-merge) touches `calendar_global_slots.py` and
`checkpoint_prefix_memo.py`; a textual conflict there is possible, not a
semantic one. The #2024 Preview-to-writer reuse is not repeated; the #2024 GC
pause is not duplicated. No alternative match-engine experiment touches these
files (MatchEngine and its inputs are unchanged).

## Reproduce

```bash
export PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0
# cold Preview / Inspect (fresh process each); --timeout 120 = production transport
taskset -c 0 python scripts/profile_semantic_replay_ab.py <w16-dir> <out> review --label B
taskset -c 0 python scripts/profile_semantic_replay_ab.py <w16-dir> <out> inspect --label B
# lineage phases (HEAD replay vs ancestors), optional --profile-head out.pstats
taskset -c 0 python scripts/profile_cold_lineage_phases.py <w16-dir> <out> --label B
# whole pass: 9e4d91f4f:scripts/profile_native_full_simulation_long.py
taskset -c 0 python long.py <w16-dir> <out> --timeout 900 --pressure pause
```

`<w16-dir>` holds `input.sqlite` and `input.json` (`{"sha256": …, "week": 16}`).
