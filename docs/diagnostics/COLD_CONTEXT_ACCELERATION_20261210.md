# Cold context acceleration — W16 cold Preview under 120 s (2026-12-10)

Evidence for one production Draft PR (branch `claude/keen-pasteur-23wdkd`,
base `buuk` `6dc89a3`, after #2013/#2024/#2025/#2038/#2039). No sporting rule,
schema, Saved format, stored byte, fingerprint value, timeout, transport bound,
authority or verification step changes. No verified flag is stored and no
Preview value is reused by a writer. Timings are diagnostic, never a pass
criterion.

## Result

* **Standard 120 s transport, W16 cold Preview: reached.** Current `buuk`
  times out (120.1 s, as on assignment). This branch completed every 120 s
  transport run: 101.1 s and 102.8 s pinned to CPU 0, 100.5 s unpinned on
  4 vCPU, with the same response as `buuk`. Cold Inspect under 120 s: 99.3 s.
* **Cold Preview, diagnostic transport, alternating fresh processes, pinned
  CPU 0:** `buuk` 118.3 / 121.3 s → branch 97.6 / 98.1 s, mean
  119.8 → 97.8 s (**−18.4 %**). Unpinned 4 vCPU: 120.2 → 95.7 s (−20.4 %).
* **Cold Inspect:** 133.8 / 122.0 → 108.1 / 105.4 s, mean 127.9 → 106.7 s
  (**−16.6 %**).
* **Peak RSS:** Preview 6,177 → 5,720 MiB (−457 MiB), Inspect 5,891 → 5,470 MiB.
* **Under 90 s:** not reached. The remaining time is dominated by the
  semantic HEAD replay (~40 s), which is real verification (see *Remaining*).
* **Equality:** every Preview response is `e71234ee…bbea0` and every Inspect
  response `1450a92e…` in both arms. Stored history: see *Whole W16 Full
  Simulation pass*.
* **A pre-existing integrity defect was found and fixed** in the value-keyed
  checkpoint prefix memo (#2039): histories differing only in `inf`/`-inf`/`nan`
  shared a memo key (see *Prefix memo: ambiguous null*).

## Inputs and exact revisions

* **Fixture:** authentic W16 Saved-draw database (#2006; 97 revisions, week 16,
  1,040 players). `input.sqlite` SHA-256
  `41755a18d5b72fd0bf4c04b571c3dd5ba3f4f3d41100975e72d33797ca9baf36`, checked by
  the harness before and after each copy; opened read-only.
* **Machine:** 4 vCPU / 15 GB cloud container, Python 3.11.18, locked fast-ci
  dependencies (pydantic 2.14.2, pydantic-core 2.50.2), glibc 2.39.
* **Arms:** B = `buuk` `6dc89a36`; F = branch `cd669a5c` (code identical to the
  PR head; later commits are documentation only).
* **Harnesses:** `scripts/profile_semantic_replay_ab.py` (SHA-256 `e382f4e4…c4cf`,
  unchanged) for cold Preview/Inspect; the whole pass uses
  `9e4d91f4f:scripts/profile_native_full_simulation_long.py` (SHA-256
  `0e1e1067…7f64732`, the harness of the #2039 evidence).
* **Options:** `BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0`, one fresh
  process per run, one measured process at a time.
* **Load during the A/B:** a pytest process ran on CPUs 2–3 during the cold
  batch (logged in `batch.log`). Absolute values are therefore a few per cent
  high for both arms; the alternation keeps the comparison fair.

## What was slow (profiles, py-spy 100 Hz, pinned)

| Section (profiled seconds) | `buuk` | branch (v4) |
|---|---|---|
| canonical proof pass of 97 texts | 27.4 | 21.4 |
| — `verify_canonical_text` | 21.0 | 14.4 |
| HEAD component replay (semantic) | 37.6 | 40.7 ¹ |
| ancestors' validation, oldest first | 47.8 | 26.8 |
| — content hash of each revision | 9.9 | ~0 |
| — origin projections (`verify_tour_origins` & co.) | 16.6 | 8.0 |
| context: live checkpoint row | 5.4 | 4.7 |
| context: replayed checkpoint fingerprint | 4.05 | 1.1 |

¹ unchanged code; ±10 % sampling/run noise. Stacks: `cold_context_acceleration_20261210/profiles/`.

Checked hypotheses from the assignment:

* *Replayed checkpoint fingerprint in the new scope (~6 s):* confirmed (4–6 s).
  The replay appends one slot at a time to an identity-shared hash chain whose
  new prefix states were never recorded in the value-keyed prefix memo, so the
  context read re-encoded every event appended by the replay. Fixed (4.25 → 1.1 s).
* *Canonical hashing of the live checkpoint row (~5 s):* confirmed (4.4–4.7 s).
  Not reduced: see *Rejected experiments*.
* *Repeated decoding of origin projections (~5.8 s):* confirmed and halved.
* *Content hash of historical revisions:* confirmed (8–10 s), removed by
  computing it in the pass that already streams every text.
* *Other redundant native-context work:* piecewise region comparison/hashing
  and the one-walk proof of appended values (below).

## Changes and why each is exact

1. **Piecewise comparison and hashing of large proven regions**
   (`text_regions.py`, `canonical_text.py`, `canonical_span_resume.py`,
   `repositories.py`). Equality of two ~100 MB regions was computed by first
   copying both slices; span and content hashes encoded a whole copy. Now
   `regions_equal` compares 256 Ki-character pieces with `str.startswith` at an
   offset and `sha256_update_text` encodes piecewise. UTF-8 encodes each code
   point independently, so the bytes and the verdict are identical; a lone
   surrogate still raises. The ASCII byte cache of proofs is no longer needed.
   The background text SHA uses 1 Mi-character chunks (was 8 Mi).
2. **One-walk proof of appended values** (`canonical_text.py`). A new history
   element without a reference was decoded whole, re-encoded, and decoded once
   more per layout level. When the reference's sibling has the same container
   shape, the element is now walked once with the same strict container grammar
   (each small member decoded and re-encoded once). The hint is a shape only;
   nothing is compared with or taken from it. Differential check: 16,000
   generated texts (with damage) gave the same verdict and layout as the `buuk`
   implementation, and verdict == `canonical_json(json.loads(t)) == t`
   (`test_the_hinted_walk_of_appended_values_has_the_definition_verdict`
   asserts the verdict and that every span is the canonical encoding of the
   value at its path).
3. **Split retained origin projections** (`calendar_tour.py`). Receipts are
   86 % of a W16 projection and were decoded for every origin check. A retained
   projection is now `rest` JSON plus one JSON text per receipt (from the
   actual text's proven spans when available, else `json.dumps`). Readers that
   need only the calendar, fingerprints, Editions or prospect source decode
   `rest`; the receipt-prefix comparison decodes each distinct receipt text once
   per walk (walk-private, bounded at 32 Mi characters) and compares values with
   the same `==` as before. A split reader never sees a partial receipt list
   (the key is absent). Sizes count every retained character.
4. **Content hash frame in the proof pass** (`exact_text_digest.py`,
   `repositories.py`). The proof pass already hashes each historical text in a
   helper thread for its release. The same encoded chunks now also feed
   `sha256(prefix + text + suffix)`, where prefix/suffix are the canonical
   envelope bytes around the payload derived from the row's own columns. The
   validation pass reuses that digest only inside the same walk, for the same
   bound `sha256(text)` (bound to the actual characters, never declared), the
   same length and byte-identical frame bytes it derives from the decoded
   record; otherwise it hashes as before. Bounded memo (4,096 entries, 16 MiB
   of frames), digests and frames only.
5. **Prefix states of incrementally extended checkpoint chains**
   (`calendar_global_slots.py`, `checkpoint_prefix_memo.py`). The chain keeps
   its value keys in lockstep with its hash states; each appended event's key
   is computed from its value at the moment it is encoded. Keys and states
   always describe the same encodings, so an in-place mutation never lends a
   state to another value (tested both ways).
6. **Prefix memo: ambiguous null (pre-existing defect, fixed).** The memo key
   text is `to_json(event, inf_nan_mode="constants")`, but for a model pydantic
   uses the model config and writes `inf`, `-inf` and `nan` all as `null`
   (`to_json(M(x=inf), inf_nan_mode="constants") == b'{"x":null}'`). Two
   histories differing only in such floats shared a key, and a later fingerprint
   resumed the other history's state. Reproduced on untouched `buuk` with an
   in-place `inf`/`nan`/`-inf` event. Now an event whose key text contains
   `null` gets a key only when its `exclude_none` serialization has no `null` at
   all (that serialization omits only `None` model fields and still writes every
   non-finite float as `null`); otherwise the history is hashed in full. On W16
   no event is excluded; the extra check costs ~0.45 s per full history.

## Rejected experiments

* **Live checkpoint by exact serialization:** comparing the row with the
  model's serialization cannot rule out `inf`/`nan` (same `null` issue), and an
  exact guard needs a second 200 MB serialization (~1.8 s), leaving < 1 s gain.
  Reverted in the branch (`ce5619f`).
* **glibc allocator tunables** (`MALLOC_MMAP_THRESHOLD_`/`MALLOC_TRIM_THRESHOLD_`):
  a 110 MB string join is 41 → 15 ms (`joinbench.py`), but the whole Preview
  only 110.0 → 108.9 s. Not proposed.
* **Encode-split layouts** for `_container_layout`: re-encoding with sorted keys
  is slower than the stdlib decode it would replace (profile: 3.2 s encode vs
  2.1 s decode of the same bytes). Not implemented.
* **Text-based receipt comparison** instead of `model_dump`: not equivalent to
  the value `==` (1 vs 1.0, True vs 1) without the slow fallback. Not done.

## Development progression (single runs, pinned CPU 0)

`buuk` 120.1 s timeout / 127.7 s unpinned → v1 piecewise regions 116.6 s →
v2 split origins (profiled only) → v3 hinted walk 120.3 s (pytest on CPUs 1–3)
→ v4 content-hash frame + chain recording 110.0 s → v5 null guard 106.9 s.
Raw lines: `cold_context_acceleration_20261210/dev_runs/development_runs.jsonl`.

## Whole W16 Full Simulation pass

PENDING — filled in from `full1-B` / `full2-F`.

## Safety and tests

Actual executions on the final code (`cd669a5`):

* Component: `tests/infrastructure` (all; one failure,
  `test_ranking_revision_install.py::test_install_recapture_retry_and_original_command_replay`,
  fails identically on untouched `buuk`: "Ranking restore target is read-only").
* New/changed tests: `test_text_regions.py`, `test_split_origin_projection.py`
  (split equality, proven-span vs re-encoded receipts, no partial receipt list,
  prefix comparison == list comparison, fresh decodes, receipt-decode character
  budget, hinted-walk verdict and spans), `test_exact_text_layout_reuse.py`
  (framed digests at every chunk boundary, type checks, scope-only reuse, exact
  key match, entry and frame-byte bounds), `test_checkpoint_decode_cpu_reuse.py`
  (grown chain seeds the next operation, mutation inside a grown chain, keys
  never identify non-finite floats or `None` list/mapping values, inf/nan/-inf
  histories never share a state), `test_cold_lineage_exact_layout_reuse.py`
  (real SQLite cold walk equals the unshared read, ancestors reuse the frame
  digest and it equals the stored content hash, damaged oldest/middle/newest
  ancestor still fails closed cold and after a successful read, digest worker
  failure fails closed and caches nothing).
* Real HTTP/SQLite API groups: cold lineage, Saved v2 (HTTP, bounded, direct
  reads, digest reuse), long-run cold lineage, compact/deferred origins,
  admission bound, checkpoint decode reuse, record composition, GC pause,
  Saved history/branch review, Viewer boundary, branch checkpoints: **131
  passed**. Fork (admin fork, append equivalence, baseline install/preparation,
  public continuation, materialized audit, legacy archive), global slots and
  full simulation groups: see the PR handoff for the final counts.
* Corruption, retry, rollback, Restore, Fork and Run/Branch isolation are
  exercised by those existing real-SQLite suites; no negative check was removed
  or weakened. Concurrency: the new memos are `ContextVar`-scoped to one walk;
  the process prefix memo keeps its lock and its 1,024-state bound.
* Memory budgets: every new structure is bounded and tested (framed memo,
  receipt decodes, split projections within the existing 256 MiB walk budget).
  Peak RSS fell ~450 MiB.
* Overlap: merges cleanly with #1950, #2040 and #2041; #2021 already conflicts
  with `buuk` in a file this branch does not touch.

## Remaining and next dependency

* HEAD component replay (~40 s) is semantic re-execution (match calculation,
  slot application, checkpoint parse 8 s). Further reduction means changing
  what is verified or how, which needs an owner decision.
* Proof pass and ancestor validation each materialize all 97 texts (~6 s each)
  and compare ~10 GB of identical regions (~3.7 s). A rope-aware proof that
  uses content-addressed node identity instead of byte comparison could remove
  most of both; it is a larger change of the proof model.
* Save path (six Saves ≈ 671 s, ~40 % of the whole pass): owned by #2021
  (Save-boundary derivation) and #1950 (SQLite writes); not changed here.

## Reproduce

```bash
export PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0
taskset -c 0 python scripts/profile_semantic_replay_ab.py <w16-dir> <out> review --timeout 120 --label X
taskset -c 0 python scripts/profile_semantic_replay_ab.py <w16-dir> <out> inspect --timeout 3600 --label X
taskset -c 0 python long.py <w16-dir> <out> --timeout 900 --pressure pause   # 9e4d91f4f harness
```

`cold_context_acceleration_20261210/` holds the batch scripts (with this
machine's scratch paths), `cold_ab.jsonl`, the development runs, gzipped py-spy
stacks with `prof.py`, `joinbench.py` and the harness hashes.
