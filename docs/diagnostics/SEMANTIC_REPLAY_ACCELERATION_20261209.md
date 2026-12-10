# Semantic replay acceleration — composed canonical fingerprints (2026-12-09)

Evidence for one production Draft PR (Jasmetk0/squash-tour-beta#2039, branch
`claude/trusting-archimedes-df9yam`). No sporting rule, schema, Saved format,
fingerprint value, confirmation, authority, transport bound or verification
step changes. Timings are diagnostic, never a pass criterion.

## Result

On the authentic W16 fixture the cold native lineage validation replays the
HEAD component (121 receipts/commands). About half of that replay was canonical
encoding of the SAME player records again and again: 85,760 record occurrences
in the HEAD checkpoint, 16,529 distinct values. Inside the existing private
replay scope, the canonical JSON of each exact record value is now encoded
once. The enclosing slot, week and event encodings are composed from those
bytes, byte-identically.

* **HEAD component replay, the target of this task:** committed trees, two
  alternating fresh processes per arm, GC paused:
  * on current `buuk`: 47.7 → 33.3 s (**−30.3 %**);
  * on `buuk` at assignment: 48.4 → 33.2 s (−31.5 %).
* **Cold Preview, current `buuk` `a4c0a8e` → this PR:** clean machine, pinned
  CPU 0: 134.6 → 119.3 s (**−11.4 %**).
* **Cold Inspect, same comparison:** 138.9 → 123.5 s (−11.1 %).
* **On `buuk` at assignment** (before #2024/#2038): Cold Preview −24 %
  (418.7 → 316.4 s), cold Inspect −14 %.
* **Standard 120 s transport:** W16 cold Preview **still times out**, by about
  1–3 s, both pinned and unpinned (see *120 s transport*).
* **Whole Full Simulation pass:** see *Whole W16 Full Simulation pass*.
* **Equality:** every response, replay evidence digest and stored history hash
  is identical between arms.

## Inputs and exact revisions

* **Fixture:** authentic W16 Saved-draw database from #2006 (97 revisions,
  week 16, 1,040 players), artifact 15848348524 of run 47348072304.
  `input.sqlite` SHA-256
  `41755a18d5b72fd0bf4c04b571c3dd5ba3f4f3d41100975e72d33797ca9baf36`. It is
  checked before and after every copy, and the input is opened read-only.
* **Machine:** 4 vCPU / 15 GB cloud container, Python 3.11.18, locked
  `.github/requirements/fast-ci-linux.lock.txt`.
  * One measured process at a time, pinned to CPU 0 (`taskset -c 0`) unless
    marked *unpinned*.
  * Fresh process and fresh fixture copy per run.
  * Concurrent load is stated for every table.
* **During the work** the owner merged #2024 and #2038 into `buuk`
  (`a4c0a8e`) and merged `buuk` into this branch (`996001f`). The source tree
  of `a4c0a8e` is identical to the local integration tree G below
  (`git diff 00721302 a4c0a8e -- src scripts` is empty). G and GB measurements
  are therefore measurements of current `buuk` without and with this change.

| Arm | Commit | Tree | Content |
|---|---|---|---|
| A | `5a15b08c30cfee19250989bfdaf4d6b5c432d473` | `56a330d4` | `buuk` at assignment |
| B | `a9f27916e4026f95896a911bc786bfa0b8b8fe2c` | `b7fc440c` | A + first change |
| G | `00721302dfcc810506e9b104f57f74e70f3ceaf1` (local) | `80038f5a` | A + #2024 + #2038 (same `src` as current `buuk`) |
| GB | `4df04d57d9923b5d849f92a6e69fd3196f4f028f` (local) | `1b4b9f67` | G + first change |
| NB | `a4c0a8eadaf74e0eed080fa3fabdae017c7db5fe` | `cc7e37a1` | current `buuk` |
| H | `9b1aed9623f04c53e1887e7889a565008bc68a02` | `69de49a4` | this branch, all source changes (incl. `11b5244`) |
| FIN | `e5ab7df9…` | `0949bf80` | H + structural lint refactor (same decisions) |

`38b4fe1` and `117780f`, after FIN, only restructure `_plan`, the `_entry` miss
path and `_record_element` for SonarCloud and CodeScene: same decisions, same
bytes, identity hit path unchanged. They were not separately benchmarked; the
targeted equivalence suites (44 tests) pass on each.

## Where the HEAD replay time went (before)

py-spy (100 Hz) of `_to_branch_saved_revision(validate_components=True)` for
the HEAD revision on the G tree, with GC paused: 4,561 samples ≈ 45.6 s. Each
sample is attributed to the innermost matching frame (`categorize.py`):

| Category | G (before) | GB (after) | Kind |
|---|---|---|---|
| Fingerprint: canonical encode + SHA-256 | 21.8 s (47.8 %) | 12.1 s (38.6 %) | implementation overhead |
| Decode / strict parse of stored components | 9.4 s (20.7 %) | 8.1 s (25.8 %) | mandatory validation of stored bytes |
| Object construction / validation / copy | 7.2 s (15.8 %) | 4.0 s (12.7 %) | implementation overhead |
| Development / lifecycle / health / intake / ranking | 2.7 s (5.9 %) | 2.4 s (7.6 %) | sporting work |
| Match recomputation (MatchEngine; inclusive 3.3 s / 3.6 s) | 2.1 s (4.7 %) | 2.3 s (7.4 %) | sporting work |
| Text proof / span hash of stored bytes | 1.6 s (3.4 %) | 1.8 s (5.8 %) | mandatory proof |
| Value comparison (`__eq__`) | 0.8 s (1.8 %) | 0.7 s (2.2 %) | mandatory comparison |

**What the categories mean:**
* **Sporting recomputation** (matches plus development, lifecycle, health and
  ranking) is about 6 s, ≈ 13 % of the HEAD replay. The rest is encoding,
  decoding and model construction.
* **Repeated derivation of the same sporting state** is already avoided by
  #2013/#2025/#2034/#2037 (identity memo, prefix memo, match reuse).
* **Input preparation and context reconstruction** fall under decode and
  construction.

**Instrumented counts on G, one HEAD replay:**
* checkpoint events encoded 104× (495 MB of canonical JSON, ≈ 7.6 s);
* `GlobalSlot.snapshot_fingerprint` 168× (313 MB, ≈ 4.9 s);
* roster `records_fingerprint` and intake fingerprints ≈ 3 s;
* `GlobalSlot.model_validate_json` 56 calls for 28 distinct texts.

**Microbenchmark** (`micro_encode.py`, W16 HEAD checkpoint, 42 events): the
per-event canonical encoding of the whole history takes 14.21 s with the
original expression. It takes 2.54 s composed with a cold record memo, and
1.31 s warm, including the comparison text.

## What changed

1. **`domain/canonical_records.py` (new).** Inside `replay_value_scope` only:
   * **Record memo.** The canonical bytes of an exact `PlayerSportingRecord`
     or `CalendarContinuationMatch` are memoized under
     SHA-256(qualname ‖ 0 ‖ `to_json(record, by_alias=False,
     inf_nan_mode="constants")`). The key is the record's CURRENT json-mode
     text, the same injective key argument as `checkpoint_prefix_memo`
     (#2025). An identity fast path keeps the object alive, so its id cannot
     be reused.
   * **Composition.** A model's canonical JSON is composed as `{` + sorted
     `key:value` members + `}`. Record arrays are `[` + joined record bytes
     + `]`, and nested composable models recurse. The comparison text used by
     `collect_checkpoint_value_hashes` is composed the same way.
   * **Where it applies.** Only exact declared types with no computed fields,
     model or field serializers, `exclude` or `exclude_if`.
   * **Fallback.** Any subclass, list instead of tuple, extra key or encoder
     error takes the original `json.dumps(model_dump(mode="json"))` path,
     which raises exactly as before.
   * **Bounds.** At most 256 MiB of retained bytes and 262,144 identities,
     FIFO.
2. **`calendar_global_slots.py`:**
   * The incremental checkpoint fingerprint, `appended_checkpoint_fingerprint`
     and `GlobalSlot.snapshot_fingerprint` use the composed bytes.
   * `freeze_slot` validates identical slot JSON text once per replay scope
     (`_validated_slot_json`: SHA-256 of the complete text, successes only,
     8 entries).
   * `GlobalCompetitionCheckpoint.players` and `.tournaments` are memoized per
     object with `identity_value`.
3. **`records_fingerprint` and `CalendarNativeSportingBirthAdvance.fingerprint`**
   use the composed hash inside the scope.
4. **`11b5244`.** A checkpoint fingerprint chain that also collects the
   comparison hash (the cold validation) now records the prefix states it
   computed from the actual bytes in `checkpoint_prefix_memo`, under their
   value keys. A later operation on an equal history can then resume it. Such
   a chain itself still never resumes. In the cold Preview profile the
   remaining effect is partial, because the HEAD chain grows incrementally;
   see *Remaining*.

Outside the replay scope every caller runs its original code. Nothing is
persisted and nothing becomes a validation proof. No stored `verified` flag or
attestation is read. Every replay still recomputes, re-validates and compares
every command exactly as before.

## Equality and safety evidence

* **Byte equality on real data.** On the W16 HEAD checkpoint, every one of the
  42 events (canonical bytes and comparison text) and all 28 slot snapshots
  were composed and compared with the original encoding. The full checkpoint
  fingerprint equals the stored one.
* **`tests/api/test_canonical_record_composition.py`** (new, 7 tests, real
  HTTP/SQLite Saved v2 checkpoint) covers:
  * every reachable model composed == original (cold memo, warm memo, deep
    copies), slot snapshots, roster and advance fingerprints, inside and
    outside the scope;
  * changed records (form, Unicode id, attribute order and length) never reuse
    bytes;
  * in-place mutation via `object.__setattr__` cannot leak old bytes to an
    equal fresh value;
  * subclass, excluded, serialized and computed fields fall back to the
    original path;
  * a lone surrogate raises `UnicodeEncodeError` exactly as before and is not
    remembered;
  * tiny bounds keep results exact;
  * `_validated_slot_json` shares only identical text, re-raises errors, is
    bounded and is inactive outside the scope;
  * the terminal players/tournaments memo.
* **`tests/api/test_checkpoint_decode_cpu_reuse.py`** has a new test for
  `11b5244`: a collecting chain records exactly one state per event, an
  equal-history read encodes no event, and a truncated history encodes only
  the remainder. It fails without the change.
* **Replay evidence digest.** The digest of the full cold lineage
  (`evidence_sha256` `d1f377a1…9578`, over every revision id/hash and the
  replay evidence keys) is identical in all 25 recorded phase runs (every arm, `phases_*.jsonl`).
* **Responses.** Cold Preview response SHA-256 `e71234ee…bbea0` and cold
  Inspect `1450a92e…f742` are identical in every run of every arm.
* **Whole-pass history.** The physical-table/revision/audit/node digest is
  identical in every pass (see the full-pass section).
* **Existing tests.** Two counted raw `json.dumps` / `_canonical_bytes` calls
  as "one event encoding". Their counters now count one composed encoding as
  one, with the assertions unchanged.

## Cold lineage phases (committed trees, GC paused inside the harness)

`scripts/profile_cold_lineage_phases.py` runs the repository's
`_validated_branch_revision_lineage_in_session` directly and times the HEAD
component replay and the ancestors. The order was G GB GB G B A A B on an
otherwise idle machine; raw lines are in `phases_committed_alternating.jsonl`.

| Arm | HEAD replay | Ancestors | Total | CPU | Peak RSS |
|---|---|---|---|---|---|
| G | 46.11 s | 41.93 s | 123.28 s | 122.5 s | 5,639 MiB |
| GB | 33.21 s | 45.45 s | 114.06 s | 113.2 s | 5,734 MiB |
| GB | 33.36 s | 42.19 s | 111.42 s | 110.7 s | 5,746 MiB |
| G | 49.34 s | 41.69 s | 128.59 s | 127.7 s | 5,645 MiB |
| B | 32.67 s | 60.09 s | 134.69 s | 133.8 s | 4,786 MiB |
| A | 48.37 s | 60.58 s | 151.16 s | 150.2 s | 4,702 MiB |
| A | 48.47 s | 64.24 s | 154.67 s | 153.9 s | 4,706 MiB |
| B | 33.64 s | 59.62 s | 134.53 s | 133.7 s | 4,801 MiB |

**Effect on the HEAD replay:**
* G → GB: 47.73 → 33.28 s (**−30.3 %**); whole lineage 125.9 → 112.7 s
  (−10.5 %).
* A → B: 48.42 → 33.16 s (**−31.5 %**); whole lineage −12.0 %.

Ancestors are unchanged. An earlier alternating repetition on the
uncommitted GB source gave −36 % (55.3 → 35.4 s, with pytest running
concurrently; `phases_uncommitted_alternating.jsonl`).

## Cold Preview / Inspect A/B (fresh process per run, alternating)

`scripts/profile_semantic_replay_ab.py`, 3600 s diagnostic transport unless
noted.

**Current `buuk` vs this PR, otherwise idle machine, pinned CPU 0**
(`cold_pinned_clean_current_buuk.jsonl`):

| Arm | Mode | Commit | Wall | CPU | Peak RSS | Response |
|---|---|---|---|---|---|---|
| NB | Preview | `a4c0a8ea` | 135.8 s | 134.9 s | 5,973 MiB | `e71234ee` |
| H | Preview | `9b1aed96` | 120.0 s | 119.2 s | 6,130 MiB | `e71234ee` |
| H | Preview | `9b1aed96` | 118.6 s | 117.9 s | 6,170 MiB | `e71234ee` |
| NB | Preview | `a4c0a8ea` | 133.3 s | 132.6 s | 5,964 MiB | `e71234ee` |
| H | Inspect | `9b1aed96` | 122.1 s | 121.3 s | 5,831 MiB | `1450a92e` |
| NB | Inspect | `a4c0a8ea` | 140.4 s | 139.4 s | 5,728 MiB | `1450a92e` |
| NB | Inspect | `a4c0a8ea` | 137.4 s | 136.4 s | 5,751 MiB | `1450a92e` |
| H | Inspect | `9b1aed96` | 124.9 s | 124.2 s | 5,895 MiB | `1450a92e` |
| H | Preview, 120 s | `9b1aed96` | 120.2 s | 119.6 s | 6,145 MiB | TimeoutError |
| H | Preview, 120 s | `9b1aed96` | 120.1 s | 119.7 s | 5,896 MiB | TimeoutError |

Cold Preview: 134.6 → 119.3 s (−11.4 %). Cold Inspect: 138.9 → 123.5 s
(−11.1 %). Peak RSS is +150–200 MiB (+3 %), from the bounded record memo.

**Unpinned, all 4 vCPU, otherwise idle** (`cold_unpinned_4cpu.jsonl`; the
#2038 background SHA-256 thread may use another core):

| Arm | Mode | Wall | CPU | Outcome |
|---|---|---|---|---|
| NB | Preview | 136.0 s | 137.9 s | `e71234ee` |
| H | Preview | 122.9 s | 125.4 s | `e71234ee` |
| H | Preview, 120 s | 121.8 s | 124.2 s | TimeoutError |
| NB | Preview, 120 s | 120.1 s | 122.5 s | TimeoutError |

**Final head FIN, pinned CPU 0, while the final-head pytest groups ran on CPUs
1–3** (`cold_pinned_final_head_concurrent_tests.jsonl`; noisier, especially
the last NB run):

| Arm | Mode | Wall | CPU | Outcome |
|---|---|---|---|---|
| NB | Preview | 131.9 s | 130.9 s | `e71234ee` |
| FIN | Preview | 123.4 s | 122.5 s | `e71234ee` |
| FIN | Preview | 128.7 s | 127.7 s | `e71234ee` |
| NB | Preview | 147.7 s | 146.7 s | `e71234ee` |
| FIN | Preview, 120 s | 120.1 s | 119.3 s | TimeoutError |

**On `buuk` at assignment, first batch, two pytest processes on CPUs 2–3 for
every arm** (`cold_pinned_batch1.jsonl`, 20 runs; the absolute values there
are 10–15 % above the clean runs):

| Comparison | Before (mean) | After (mean) | Δ |
|---|---|---|---|
| Cold Preview A → B | 418.7 s | 316.4 s | −24.4 % |
| Cold Preview G → GB | 153.8 s | 141.1 s | −8.2 % |
| Cold Inspect A → B | 196.4 s | 169.7 s | −13.6 % |
| Cold Inspect G → GB | 156.7 s | 142.8 s | −8.9 % |

The larger gain on old `buuk` comes from cyclic-GC work proportional to the
avoided allocations. #2024 pauses GC, so on current `buuk` only the CPU work
remains.

## 120 s transport

The goal of W16 cold Preview under the standard 120 s transport is **not
reached**. With this PR the request needs 118.6–123.4 s pinned and 122.9 s
unpinned, and every 120 s transport run timed out (120.1–121.8 s). Current
`buuk` needs 133–148 s. About 3–8 s more would be needed for a reliable pass.

## Whole W16 Full Simulation pass

**Alternating rerun on current `buuk`.** Four fresh processes in the order NB, FIN, FIN, NB, run one at a time on CPU 0 (`taskset -c 0`). Nothing else ran on the machine except, during some arms, one pytest process on CPUs 1–3. The harness, fixture and options were the same for every arm:

* harness: `9e4d91f4f:scripts/profile_native_full_simulation_long.py`, SHA-256 `0e1e1067…7f64732`;
* fixture: W16 `41755a18…`;
* options: `--timeout 900 --pressure pause`, `BETA_ENGINE_MATCH_WORKERS=0`, `PYTHONHASHSEED=0`.

NB is `a4c0a8ea` (current `buuk`). FIN is `e5ab7df9` (the PR source as measured). The batch scripts are `batch7.sh` and `batch8.sh`, with the log in `full_pass/batch7.log`. Raw data per arm is in `full_pass/full11-NB`, `full12-FIN`, `full13-FIN` and `full14-NB`.

| Section | NB #1 | FIN #1 | FIN #2 | NB #2 | NB mean | FIN mean | Δ |
|---|---|---|---|---|---|---|---|
| review (cold Preview path) | 141.8 | 113.8 | 121.9 | 148.6 | 145.2 | 117.9 | −18.8 % |
| restart-Inspect (cold) | 148.1 | 119.5 | 130.7 | 145.4 | 146.8 | 125.1 | −14.8 % |
| start-and-slot-1 | 115.6 | 105.0 | 111.3 | 111.3 | 113.5 | 108.2 | −4.7 % |
| slot-2 | 94.7 | 80.2 | 91.7 | 81.5 | 88.1 | 86.0 | −2.4 % |
| slot-3 | 88.9 | 89.4 | 86.4 | 86.2 | 87.6 | 87.9 | +0.4 % |
| result-review-checkpoint | 30.5 | 29.3 | 35.9 | 35.0 | 32.8 | 32.6 | −0.5 % |
| confirm-1 / confirm-2 | 114.2 | 105.6 | 108.6 | 108.0 | 111.1 | 107.1 | −3.6 % |
| transition | 164.6 | 152.1 | 158.8 | 149.8 | 157.2 | 155.5 | −1.1 % |
| target-reached | 88.1 | 68.7 | 74.4 | 58.7 | 73.4 | 71.6 | −2.5 % |
| all six Saves together | 697.7 | 658.6 | 683.8 | 645.3 | 671.5 | 671.2 | ≈ 0 |
| warm Inspects + pause + task read | 93.0 | 86.8 | 88.4 | 86.2 | 89.6 | 87.6 | −2.2 % |
| **whole wall** | 1789.5 | 1620.0 | 1703.5 | 1668.1 | **1728.8** | **1661.8** | **−3.9 %** |
| whole CPU | 1768.3 | 1601.4 | 1684.2 | 1649.7 | 1709.0 | 1642.8 | −3.9 % |
| peak RSS MiB | 9435 | 9297 | 9253 | 9403 | 9419 | 9275 | −1.5 % |

All times are in seconds.

**The work did not move to another operation.**
* The gain is in the two cold validations, review and restart-Inspect, at about −22 s and −27 s.
* The Saves (671.5 s vs 671.2 s), warm Inspects, transition and target sections are unchanged within run-to-run noise. The same section varies by up to ±15 % between two runs of the same arm, for example transition-save at 108–138 s on NB.
* Peak RSS of the whole pass is set by the Save/transition phase. It did not rise. The +150–200 MiB measured above applies only to the isolated cold requests.

**Exact equality.** All four arms ended on the same final head `saved-revision-94e0fe559b2fd799d24fb91a02e2cb20` (3 slots, 14 matches). Their history digest over all physical tables, revisions, audit and nodes is the same: `412b4363808c3bb5c619c2494b9c11115314292cb5a208112e7bbdf8d7763fae`. The earlier single-run arms A, B, G and GB below produced the same digest, so stored history is byte-identical across old `buuk`, current `buuk` and this PR.

**Interrupted arm.** The first FIN attempt was killed by a platform worker restart at 21:49 UTC. Its partial data is kept as `full_pass/aborted-full12-FIN` and is not used. The arm was rerun from scratch.

**Earlier single runs** (`full_pass/full1-B`, `full2-A`, `full3-GB`, `full4-G`, `batch2.log`). One run per arm, with one concurrent `pr_critical` pytest on CPU 2 for some arms:

| Arm | Whole wall |
|---|---|
| A (`buuk` at assignment) | 2095.3 s |
| B (A plus this change) | 2199.9 s |
| G | 1870.2 s |
| GB | 1757.7 s |

Section noise in that set was ±10 %, and the concurrent load was uneven, which is why the alternating rerun above is the result to use.

## Remaining (measured, not changed here)

**Profile of the PR head cold Preview** (py-spy 100 Hz, H tree, pinned CPU 0;
`profiles/cold_preview_pr_head_9b1aed96.collapsed.gz`; profiled seconds are
≈ 10 % inflated):

| Part | Profiled time |
|---|---|
| Revision text proofs (first pass) | 27.8 s (21.0 s canonical text proof, 6.0 s Saved v2 text load) |
| HEAD component replay | 37.5 s |
| Ancestors | 46.5 s |
| Native context after validation | 13.3 s |
| Concurrent background SHA-256 thread (#2038) | 15.4 s |

**Native context after validation, 13.3 s:**
* **Replayed checkpoint fingerprint in a new scope, 6.1 s.** The prefix memo
  resumes only part of the history: `11b5244` records states for chains
  started from scratch, while the HEAD replay grows its chain incrementally.
  Keying every appended event as well costs about as much as it saves
  (≈ 36 ms per event key), so it was not done.
* **`_live_checkpoint_matches_saved`, 5.3 s.** It hashes the canonical value
  of the 204 MB live row (`json.loads` + sorted `json.dumps`). The live row is
  not stored in canonical key order, so no exact text shortcut exists.

**Ancestors** (`instr_origin.py`): all 222 `_origin_inputs` calls of the walk
are cache hits. Each hit re-decodes the retained JSON projection (5–11 MB,
508 MB in total for 90 rows), ≈ 5.8 s. Retaining pickle bytes instead would
save ≈ 30 % of that (`instr_proj.py` as of commit `6b5f813`; the kept copy measures only the JSON decode). It was not done: the cache's "fresh
values per caller" isolation is deliberate, and the gain is small.

**Other ancestor costs:**
* revision content hash over stored bytes, ≈ 8.5 s;
* strict checkpoint/Tour decode of each ancestor;
* the text proofs.

These belong to the stored-bytes verification of #2013/#2038.

**Candidates for a next step:**
1. Decode only the receipt prefix of an origin projection (the
   `verify_tour_origins` receipt-prefix compare is the main reader).
2. Overlap the per-revision content-hash SHA-256 with decoding on another core,
   in the style of #2038's background digests.
3. A process-wide, value-keyed (identity-free) record memo for the
   post-validation context read, ≈ 1–1.5 s.

## Overlap check

* #2038 and #2024 are now in `buuk`. This PR does not change their files'
  behaviour.
* #2021, #2031 and #1992 do not touch the changed source files.
* #2033 (diagnostic, do-not-merge) touches `calendar_global_slots.py` and
  `checkpoint_prefix_memo.py`. A textual conflict there is possible, not a
  semantic one.
* The #2024 Preview-to-writer reuse is not repeated, and the #2024 GC pause is
  not duplicated.
* No alternative match-engine experiment touches these files; MatchEngine and
  its inputs are unchanged.

## Reproduce

```bash
export PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0
# cold Preview / Inspect (fresh process each); --timeout 120 = production transport
taskset -c 0 python scripts/profile_semantic_replay_ab.py <w16-dir> <out> review --label X
taskset -c 0 python scripts/profile_semantic_replay_ab.py <w16-dir> <out> inspect --label X
# lineage phases (HEAD replay vs ancestors), optional --profile-head out.pstats
taskset -c 0 python scripts/profile_cold_lineage_phases.py <w16-dir> <out> --label X
# whole pass: 9e4d91f4f:scripts/profile_native_full_simulation_long.py
# (SHA-256 0e1e1067dd4288ada699ceb604465e168ec361f0959424c3d9fff0aac7f64732)
taskset -c 0 python long.py <w16-dir> <out> --timeout 900 --pressure pause
python docs/diagnostics/semantic_replay_acceleration_20261209/fullcmp.py <out-1> <out-2> ...
```

* `<w16-dir>` holds `input.sqlite` and `input.json` (`{"sha256": …, "week": 16}`).
* Harness SHA-256 values: `profile_semantic_replay_ab.py` `e382f4e4…c4cf` and
  `profile_cold_lineage_phases.py` `ae6bffce…ccf8`. They are identical to the
  committed scripts.
* `semantic_replay_acceleration_20261209/` holds:
  * the batch scripts (`batch*.sh`, run in that order) and their logs;
  * every raw JSONL line;
  * the full-pass section jsonl files;
  * the instrumentation and microbenchmark scripts;
  * the gzipped py-spy stacks (analysed with `stacks.py` / `categorize.py`).
    `instr_origin.py` / `instr_proj.py` wrap the fixed harness
    `scripts/profile_cold_lineage_phases.py` and pass their arguments to it
    (run from the repository root, e.g.
    `python docs/diagnostics/semantic_replay_acceleration_20261209/instr_origin.py <w16-dir> <out-dir> --label instr`);
    `stacks.py … under <text>` matches a plain substring of the frame name.
* The four unpinned runs were the same `run` function as `batch7.sh` without
  `taskset`, with labels `NB-4cpu` / `H-4cpu`.
