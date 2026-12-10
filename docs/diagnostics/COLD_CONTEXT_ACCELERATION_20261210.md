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
* **Final head merged with current `buuk` (`a965af9`):** every 120 s run
  completed (Preview 104.0–108.9 s ×3, Inspect 108.6 / 118.9 s) where current
  `buuk` `fbf88d9` timed out every time, on a runner that was by then 15–25 %
  slower for every commit. Inspect has little margin (see *Merged with current
  `buuk`*).
* **Cold Preview, diagnostic transport, alternating fresh processes, pinned
  CPU 0:** `buuk` 118.3 / 121.3 s → branch 97.6 / 98.1 s, mean
  119.8 → 97.8 s (**−18.4 %**). Unpinned 4 vCPU: 120.2 → 95.7 s (−20.4 %).
* **Cold Inspect:** 133.8 / 122.0 → 108.1 / 105.4 s, mean 127.9 → 106.7 s
  (**−16.6 %**).
* **Peak RSS:** Preview 6,177 → 5,720 MiB (−457 MiB), Inspect 5,891 → 5,470 MiB.
* **Under 90 s:** not reached. The remaining time is dominated by the
  semantic HEAD replay (~40 s), which is real verification (see *Remaining*).
* **Equality:** every Preview response is `e71234ee…bbea0` and every Inspect
  response `1450a92e…` in both arms. Stored history after the whole W16 Full
  Simulation pass is identical in all four runs (`c64bb0aa…`).
* **Whole W16 Full Simulation pass: neutral** (two pairs, mean +2.4 s on
  ~1,880 s, within run-to-run noise): cold review −31.9 s and restart Inspect
  −25.2 s, offset by slightly slower warm steps, mostly the cost of the
  integrity fix below (+7 s per ~400 s profiled segment).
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

Harness `long.py` from `9e4d91f4f` (SHA in `harness_sha256.txt`), real
HTTP/SQLite native worker, `--timeout 900 --pressure pause`, process restart
between the two phases, pinned to CPU 0, fresh process per arm. Two pairs in
opposite order: pair 1 `buuk` then branch, pair 2 branch then `buuk`. One
pytest process ran on another CPU during all four runs (and `tests/infrastructure`
during the first `buuk` run), so the absolute times carry contention noise.
Raw lines: `cold_context_acceleration_20261210/full_pass/pair*.jsonl`; the
table is produced by `full_pass/fulltable.py`.

| section | buuk 1 | buuk 2 | branch 1 | branch 2 | mean Δ |
|---|---:|---:|---:|---:|---:|
| review (cold Preview) | 139.1 | 144.4 | 108.9 | 110.7 | **−31.9** |
| start-and-slot-1 | 119.6 | 146.6 | 131.5 | 130.0 | −2.3 |
| slot-1-save | 130.5 | 137.4 | 142.2 | 132.5 | +3.4 |
| restart-Inspect (cold) | 137.6 | 147.0 | 119.5 | 114.7 | **−25.2** |
| slot-2 | 86.9 | 109.0 | 105.8 | 92.9 | +1.4 |
| slot-2-save | 127.6 | 139.8 | 145.8 | 130.3 | +4.3 |
| slot-3 | 95.5 | 100.5 | 103.2 | 99.4 | +3.3 |
| slot-3-save | 129.7 | 136.9 | 137.3 | 130.1 | +0.4 |
| result-review-checkpoint | 31.4 | 36.0 | 37.1 | 35.8 | +2.8 |
| confirm-1 / save | 59.4 / 100.5 | 59.5 / 111.9 | 64.2 / 108.0 | 59.1 / 99.7 | +2.2 / −2.3 |
| confirm-2 / save | 59.6 / 101.4 | 60.8 / 104.2 | 70.4 / 106.0 | 62.3 / 107.0 | +6.2 / +3.7 |
| transition / save | 162.4 / 134.5 | 185.5 / 137.0 | 190.4 / 139.2 | 192.2 / 135.7 | +17.3 / +1.8 |
| target-reached | 73.7 | 83.8 | 82.7 | 88.3 | +6.7 |
| five warm Inspects | 91.2 | 91.2 | 105.9 | 97.4 | +10.5 |
| **six Saves** | 724.2 | 767.1 | 778.5 | 735.3 | +11.3 |
| **whole pass** | 1,799.5 | 1,952.4 | 1,918.0 | 1,838.7 | **+2.4** |

* **History equality: all four runs identical.** Every run ends at
  `saved-revision-94e0fe55…`, 103 revisions, history `c64bb0aa17477b1e…`,
  audit `ef309bea1ec1…`, nodes `b3ea27aceea8…`, the same per-table digests and
  the same clean working draft; every request returned the same status.
* **Whole pass: unchanged within noise** (+2.4 s on ~1,880 s; the same commit
  varies by 80–150 s between runs). Peak RSS of the whole pass 9.35–9.69 GiB in
  both arms (dominated by the warm worker, not the cold read).
* **Cold steps are faster in both pairs:** review −31.9 s, restart Inspect
  −25.2 s.
* **Warm steps are slightly slower** (about +1–6 s per step, five warm Inspects
  +10 s, six Saves +11 s, i.e. within noise individually but consistent in
  sign). A sampled profile of the first segment (py-spy 50 Hz, both arms,
  `profiles/spy_before_restart_{B,F}.txt.gz`, `profiles/spydiff.py`) attributes
  it: `_event_key` self time 9.2 → 16.5 s (+7.3 s) — the second serialization of
  the ambiguity guard below, which runs for every event whose text contains
  `null` (all `GlobalSlot` events) whenever a decoded history is keyed
  (`_resume_from_memo`, for every freshly decoded checkpoint value of an operation); the background framed
  digest +5.3 s CPU (outweighed by −10.6 s of content hashing, and parallel
  when more than one CPU is available). In that segment the branch was 17 s
  faster overall.
* **Why the guard stays:** without it, two histories that differ only in
  `inf`/`-inf`/`nan` versus `None` get the same memo key and therefore the same
  checkpoint fingerprint in a process that has seen one of them — an integrity
  defect that already exists on `buuk` (reproduced by
  `test_histories_differing_only_in_non_finite_floats_never_share_a_state`).
  Cheaper sound alternatives examined: a serializer that writes `NaN`/`Infinity`
  for models (not possible: Pydantic reuses each class's prebuilt serializer and
  its config, so nested models keep writing `null`; a patched core schema or
  `SchemaSerializer` config is ignored), restricting the check to float-bearing
  fields (the two float-bearing fields, `players` and `accepted`, are ~99 % of
  the bytes), `exclude_none` text as the key (not injective for model unions and
  `Any` fields, which `GlobalSlot` has), schema-level finite floats (115 of 117
  float fields allow `inf`/`nan` and the models are mutable). None is both sound
  and cheaper; this is a candidate follow-up (see *Remaining*).

## Merged with current `buuk` (`fbf88d9`) — final head

`buuk` advanced by #2040 (storage fault classification, `synchronous=FULL`)
and #1807 (terminal tournament index) after this branch started; it was
merged without conflicts (`a965af9`). Idle machine, pinned CPU 0, fresh
alternating processes, branch head M = `a965af9`, N = `buuk` `fbf88d9`:

| run | N (`buuk`) | M (merged head) |
|---|---|---|
| Preview, 120 s transport ×3 | TimeoutError ×3 (120.1–120.2 s) | **ok ×3: 108.9, 107.4, 104.0 s** |
| Inspect, 120 s transport ×2 | TimeoutError ×2 | **ok ×2: 118.9, 108.6 s** |
| Preview, diagnostic | 133.4 s | 105.9 s (−20.6 %) |
| Peak RSS (Preview) | 6,132–6,182 MiB | 5,692–5,763 MiB |

Responses are again `e71234ee…` (Preview) and `1450a92e…` (Inspect). Under
load (three pytest processes on the other CPUs) the merged head also passed
every 120 s run (Preview 114.9 / 108.1 s, Inspect 119.9 s) and `buuk` timed
out every time.

Sampled profiles of a cold Inspect before and after the merge
(`profiles/spy_inspect_{pre,merged}.txt.gz`, 100 Hz) differ by at most ~1 s
per function: the merge adds no measurable cost. The absolute times of the
afternoon runs are higher than the morning batch for every commit: the
original pair run again at 18:47 UTC took 149.2 s (`buuk` `6dc89a3`, morning
118.3 / 121.3 s) and 112.7 s (`cd669a5`, morning 97.6 / 98.1 s). The runner
(a shared cloud VM) was 15–25 % slower in the afternoon for every commit; the
relative gain is unchanged (−24 %), and the merged-head 120 s runs above were
taken in that slower period.

**Margin:** Preview now has 11–16 s of headroom on this runner; Inspect
completed every time but with as little as 1 s. Inspect is therefore
*reliable on this runner so far*, not *with margin*; the next reduction
should target what Inspect does beyond Preview (see *Remaining*).

## Safety and tests

Actual executions on the branch code before the merge (`cd669a5`); the merged
head (`a965af9`) results follow the list:

* Component: `tests/infrastructure` (all): **1,098 passed, 1 skipped (Windows-only
  reader), 1 failed**,
  `test_ranking_revision_install.py::test_install_recapture_retry_and_original_command_replay`,
  fails identically on untouched `buuk`: "Ranking restore target is read-only".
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
  passed** (group A). Fork (admin fork, append equivalence, baseline
  install/preparation, public continuation, materialized audit, legacy
  archive), global slots, global slot boundaries, population sporting
  checkpoint, full-simulation operations API, native full simulation
  (appended slot, prepared step, tasks) and native canonical knockout:
  **91 tests, all passed** (group B; the first process was killed by a
  worker restart near its end, and the files it had not finished were run
  again whole in a second process).
* Whole W16 pass: four runs, identical stored history (see above).
* Corruption, retry, rollback, Restore, Fork and Run/Branch isolation are
  exercised by those existing real-SQLite suites; no negative check was removed
  or weakened. Concurrency: the new memos are `ContextVar`-scoped to one walk;
  the process prefix memo keeps its lock and its 1,024-state bound.
* Memory budgets: every new structure is bounded and tested (framed memo,
  receipt decodes, split projections within the existing 256 MiB walk budget).
  Peak RSS fell ~450 MiB.
* Overlap: #2040 is now merged into `buuk` and merged into this branch
  without conflicts; the branch also merges cleanly with #1950 and #2041; #2021
  already conflicts with `buuk` in a file this branch does not touch.

Merged head `a965af9` (branch + `buuk` `fbf88d9`):

* Group A plus `buuk`'s new storage-fault HTTP, crash-phase recovery and
  terminal tournament index tests: **156 passed**.
* Group B: **91 passed** (43 + 48 in two processes, no restart).
* `tests/infrastructure`: **1,106 passed, 1 skipped (Windows-only reader),
  1 failed** (the same pre-existing `buuk` failure).

## Remaining and next dependency

* HEAD component replay (~40 s) is semantic re-execution (match calculation,
  slot application, checkpoint parse 8 s). Further reduction means changing
  what is verified or how, which needs an owner decision.
* Proof pass and ancestor validation each materialize all 97 texts (~6 s each)
  and compare ~10 GB of identical regions (~3.7 s). A rope-aware proof that
  uses content-addressed node identity instead of byte comparison could remove
  most of both; it is a larger change of the proof model.
* Save path (six Saves 724–779 s here, ~40 % of the whole pass; each Save is
  a context GET ~28–50 s, the POST ~53–70 s and a GET ~19–27 s): owned by #2021
  (Save-boundary derivation) and #1950 (SQLite writes); not changed here.
* Cold Inspect has the least margin (down to ~1 s on a slow runner). It
  runs the same cold lineage validation as Preview plus the Inspect context
  (about 10 s more); the profiles above show where. The next safe targets are
  the same as for Preview: the second materialization of all 97 texts and the
  identical-region comparisons (rope-aware proof), then the HEAD replay.
* Event-key ambiguity guard (+~7 s per ~400 s warm segment): a sound,
  cheaper guard needs a serializer that writes non-finite floats as constants
  for nested models (a shadow serializer generated from the event schema, with
  an equality test against json-mode output) or a per-scope key reuse with a
  mutation-safety argument. Both are larger than this PR and need review.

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
