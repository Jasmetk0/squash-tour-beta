# Native Tour Execute: decode the unchanged Saved HEAD once per transaction (29 November 2026)

Follow-up to [#1945](https://github.com/Jasmetk0/squash-tour-beta/pull/1945) and
[#1946](https://github.com/Jasmetk0/squash-tour-beta/pull/1946), driven by the
nightly triple [46193341140](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46193341140).
Scope: the late-season HTTP/SQLite path Inspect → Execute → explicit Save. One
confirmed duplicate is removed. Not touched: match workers, timeouts (120 s
transport), sporting rules, RNG, schemas, the Saved format, Saved bytes, the
Save transaction, #1945/#1946 code, Tour reads (#1921) and archives.

## 1. The measurement tree of the nightly triple and of this experiment

Run 46193341140 (`.github/workflows/cross-platform-giant-matrix.yml` at
`ee50a21`, branch `test/cross-platform-giant-latest-20261128`) ran three
`pool-3` jobs (3 match workers): linux-x64, linux-arm64, windows-x64. Its
local recipe, rebuilt here byte for byte:

```
base 29784d51d01d9d747705be8abae30f0c82706c1e
cherry-pick -x ea9978fb3e41558fef5e9f00778f2cc18cf513ba dfb2e3a0d98bfca700ce1f9d801929ccec2544bf
merge --no-ff, in order:
  1372c31849e242cc2ca0f0a2d67cd73af04c816f (#1907)  47beee7a2a999cce7d9fd71aea0412e95b1d56ac (#1875)
  091ac6c79852ddd1fc976c0fff808795703359f5 (#1899)  1935e53555c1f6d3d11481d3e83cb9687bceb3cd (#1916)
  18bf7156cb056e25a5fb22a306609597a2517fd0 (#1920)  c1513a52ab725c67764ca693c4e262efd7612253
  6e3dca6c214ca16ccbcb20812576398cf3171a86 (#1944, includes #1909)
  f23eb3f48ad8247bd6fe21071d91140f27c6f8c0 (#1945)  2ce6fc581a85303d7ffbb49dfd6b75109857ffb2 (#1938)
GIT_AUTHOR_DATE = GIT_COMMITTER_DATE = 2026-11-28T09:00:00Z, "Diagnostic build"
```

The result has tree **`87a5e99fbdbf7e844edef51f8fa91bc73effb0e7`**, identical to the
x64 job's `configuration.json` (`candidate 644aa3f…`; the HEAD differs only in
commit metadata). Harness `51dbde8990e0118af9827485ac12d3f27286c3e4`.

Both arms of this experiment add #1946 at **`6dda3fcc3b5b16823005fb53b3d75360315f82d1`**
(`git merge --no-ff`), so its Save gain is in the baseline and is not
attributed to this change:

| arm | content | tree |
| --- | --- | --- |
| **N** (base) | nightly tree + merge `6dda3fc` | `04eb42b888f6982d58e0c822b055a9d58e2f40be` |
| **B** (fix) | N + this PR's source commit `e486e85` (cherry-pick) | `70fb6da3a00453a7389ddcc8ac49de11082fac0f` |

`6dda3fc` is based on `buuk 76cc5ec`, so the merge also brings the `buuk`
changes since `29784d5`. In `src/` these are only the run-branch archive
modules (`run_branch_archive*`, `admin_run_archives.py`); the rest is web and
tests. They are not on the measured path and are identical in both arms.

Python 3.12.3 (CI 3.12.10), `fast-ci-linux.lock.txt`: `pip freeze` equals the
x64 job's `dependencies.txt` except `pip` itself. `PYTHONHASHSEED=0`,
`BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2`, `BETA_ENGINE_MATCH_WORKERS=0`
(sequential; worker equality is the nightly's own A/B gate and no measured
request except `next-slot` plays a match). Container: Linux x86-64, 4 vCPU,
15.7 GiB, one measured process at a time (a request peaks at 6–9 GiB).

## 2. What the nightly triple shows

| job | outcome | last request |
| --- | --- | --- |
| linux-x64 | failed after 19,648 s | request 917, W19 **Draw Save** (after submit/approve/draw of the W19 Edition): client timeout 120.1 s, 120.0 s CPU. Its approve/draw Executes took 106.4 and 107.2 s. Earlier spikes: W17 plan Save 101.6 s, W18 Save 111.5 s |
| linux-arm64 | failed after 18,343 s | request 840, the first **Execute** after the W17 → W18 transition Save (the W20 `create-edition`): client timeout 120.1 s, 116.9 s CPU |
| windows-x64 | cancelled at the 360 min job cap | at W18; its Save #112 had taken 117.0 s, the last one 72.8 s |

Without #1946 the x64 Draw Save repeats #1945's pattern. With #1946, the local
fixture below shows that **Executes**, not Saves, are now the requests that
cross 120 s.

## 3. Fixture: verified after-W15 → W16 → W17

Input: artifact 15245414522 (`giant-nov27-snapshots-x64-2-seq-46076041064`),
`after-W15.sqlite` SHA-256 `3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304`
(equal to its manifest), Saved HEAD `saved-revision-93c68a95…`, 95 revisions,
1,040 players, opens S1 W16. Read-only; every run used a fresh SHA-checked copy.

`scripts/profile_late_save_path.py advance` (arm N) runs the pinned harness's
own week loop for W16 and W17 (`_plan_edition`, submit/approve/draw + Save per
Edition, every slot + Save, confirm + Save, transition + Save) with
deterministic Saved/audit ids and ends with the harness's
`verify_saved_v2_sqlite_history` (passed). Read-only backups:

| checkpoint | state | SHA-256 | Saved HEAD, revisions |
| --- | --- | --- | --- |
| `w16e1-pre-save` | W16 Edition 1 submitted (first Tour entries), approved and drawn, before its Save | `f3dc1c95f5d01834a12c65b964f5012202737cf97c29f6478f2e6da3b9ea7b8b` | `saved-revision-e8c19f96…`, 96 |
| `w17-pre-transition` | W17 Edition confirmed and saved, before the W17 → W18 transition | `c39e025f3f62313e0a2292807b1d5d308ec7de7d71c8199ac66ab36655b46aed` | `saved-revision-55d90835…`, 110 |
| **`after-W17`** | transition Saved, opens S1 W18 (reusable late checkpoint) | `a4931585321e99554083de61977605d012e8774b6955e29aa2bcaa9c0ff95492` | `saved-revision-15c3bfb1…`, 111 |

The checkpoint files are not committed (0.5–0.65 GB each); they are
reproducible with the commands in section 10 from the verified after-W15 input.

## 4. Attribution per request (instrumented pass, arm N)

The advance run used `--mode identity`: inclusive wall/thread-CPU wrappers on
named functions, plus the identity of every large repeated computation (the
SHA-256 of a strict decoder's exact input text, of a canonical encoder's
output above 1 MB, and the fingerprint value with its object id and call site).
Instrumented times are for attribution only. Nested entries overlap and must
not be summed. Categories: **H** history/physical verification, **D** strict
decoding, **E** canonical encoding, **F** fingerprints, **R** replay and
verification, **W** write.

| CPU s (calls) | cold first GET W16 | W16 E1 Draw Save | W17 draw Execute | W16 transition Execute | W17 plan Execute | W17 confirm Save |
|---|---:|---:|---:|---:|---:|---:|
| request wall s | 209.2 | 81.0 | 133.9 | 137.7 | 97.3 | 91.8 |
| H lineage (validated) | 189.6 (1) | 3.0 (1) | 8.1 (2) | 5.8 (2) | 6.5 (2) | 3.7 (1) |
| H row_text_sha256 | 0.7 (2165) | 6.6 (359) | 16.0 (711) | 7.7 (662) | 7.9 (668) | 7.9 (403) |
| H actual_dependency_signature | 0.1 (261) | 7.5 (92) | 0.3 (194) | 0.2 (190) | 0.2 (192) | 9.2 (105) |
| D Saved HEAD decode (decoded_global_tour_source) | 5.3 (1) | – | 44.9 (2) | 36.7 (2) | 39.3 (2) | – |
| D live checkpoint read | 0.7 (1) | 16.9 (2) | 1.3 (2) | 24.7 (3) | 1.5 (2) | 20.5 (2) |
| D strict checkpoint decode | 8.0 (6) | 11.9 (1) | 23.9 (2) | 37.5 (3) | 20.6 (2) | 14.3 (1) |
| D json.loads | 17.7 (20213) | 15.3 (30997) | 31.2 (18963) | 23.0 (19179) | 17.5 (18916) | 18.6 (37895) |
| E json.dumps (all) | 35.4 (48420) | 18.6 (36094) | 38.1 (27325) | 42.3 (30122) | 32.0 (29390) | 22.5 (43992) |
| E canonical_json | 0.0 (2164) | 2.7 (603) | 6.4 (412) | 5.0 (404) | 5.3 (408) | 3.1 (681) |
| F canonical_hash | 14.4 (4838) | 8.6 (626) | 15.8 (1793) | 19.2 (3154) | 10.9 (2089) | 10.7 (743) |
| F _replay_fingerprint | 24.6 (1300) | 4.7 (3) | 12.6 (28) | 15.7 (37) | 14.9 (88) | 5.5 (3) |
| F working_proof_signature | – | – | 8.9 (2) | 3.8 (1) | 4.0 (1) | – |
| R native_working_context | 0.4 (1) | – | 16.7 (2) | 18.9 (2) | 14.1 (2) | – |
| R verify_tour_origins | 12.7 (87) | 30.2 (2) | 54.7 (2) | 27.2 (1) | 26.7 (1) | 31.7 (2) |
| R capture_tour | – | 22.9 (1) | – | – | – | 27.9 (1) |
| R verify_saved_global_origins | 16.6 (87) | 12.6 (1) | – | – | – | 9.6 (1) |
| R saved_checkpoint (live replay) | 56.3 (6) | – | 5.0 (1) | 7.2 (1) | 7.0 (1) | – |
| W Session.flush | – | 2.7 (2) | 0.0 (1) | 1.5 (4) | 0.0 (1) | 2.9 (2) |

Notes:

- The `/save` commit lands 2.6–3.3 s before the response; the Execute commit
  1.1–2.2 s before it (`last_commit_after_send_s`). Session.commit itself is
  not where the time goes.
- **Cold first GET after a restart (209 s):** 190 s is the complete lineage
  walk of the Saved history (`lineage (validated)`), including six historical
  checkpoint replays (56 s) and 87 origin verifications. This is the #1921
  boundary. This PR does not change it; it remains above 120 s.
- **Every Execute** (82–138 s here) runs `_context` twice in one
  `BEGIN IMMEDIATE` transaction: before the write and in `_verify_installed`.

## 5. Which repeated computations really read the same verified bytes

From the identity records of the same pass:

| request | repeated work | same input? | cost |
| --- | --- | --- | --- |
| every Execute except a proven `next-slot` (plan, submit, approve, draw, confirm, transition) | `decoded_global_tour_source` of the **Saved HEAD**, pre-write and post-write context | **yes**: equal `canonical_json` output of the 203.6–228.4 MB checkpoint component (e.g. `dd10a4dd…` twice at W16, `b43471ab…` twice in the W16 transition, `206549ce…` twice in the W17 draw), equal checkpoint fingerprint (`7f270887…`, `fcc5c868…`, `b435c2be…`), same Saved revision, same transaction | 16.5–22.5 s per copy (≈2.5 s canonical encode for the cache key, 8.4–12.7 s strict decode, 4.0–6.0 s fingerprint, the Tour) |
| W16 transition Execute | fingerprint of the **new live** checkpoint `b435c2be…` computed 4×: live decode, `load_checkpoint`, `native_working_context` (`model_dump` + hash), `saved_checkpoint` | same value, but four **different objects** (decode, dump, replay) | 3.3–5.3 s each |
| manual Save | the complete 223–249 MB payload encoded 3×: `canonical_hash(payload)` for the proof key, `_to_json(payload)` for the row, `canonical_json` in `seed_actual_payload` | same text (output SHA = proof hash, e.g. `0e85b25a…`, `62eb53ba…`) | 2.6–3.8 s each |
| Inspect GET after a command | `working_proof_signature` once; `save_projection_fingerprint` returns early (`run_prospect_source` present) | — | no duplicate here |

### The older hypotheses, re-measured after #1946

- **18 fingerprint computations in Save:** no longer true. A W16/W17 Save now
  computes 3 (`_replay_fingerprint`, 4.7–5.5 s total). The hits in #1945 came
  from the successor replay, which #1946 removes on a first-entry Save.
- **Two strict decodes of the 203 MB checkpoint in Save:** no longer true.
  A Save now decodes only the live row (`read_checkpoint_for_save`, 11.9–14.6 s);
  the Saved HEAD decode went with the replay. The double decode now lives in
  **Execute** (above), on the Saved HEAD.

## 6. The change

`calendar_tour_saved_source_reuse.py` and four call sites in
`CalendarTourService`: `execute` creates one carrier dict per transaction and
passes it to the pre-write `_context` and to `_verify_installed` (and the
`include_inspection` fallback). In `_context_from_saved`, the pre-write context
records its decode of the Saved HEAD; the post-write context reuses it only if
its own, freshly executed lineage gate returned the identical state:

- the same SQLAlchemy root transaction object;
- the same Run/Branch, Saved HEAD id = revision id, sequence, parent, content
  hash algorithm and content hash;
- the same declared checkpoint and Tour fingerprints (v13/v5 only);
- the same clean Working Draft (id, version, base revision).

Otherwise it decodes exactly as before (original fallback). The values reused
are the private frozen strict models that the same transaction's pre-write
context decoded from the HEAD it had physically authenticated, the same trust
boundary `calendar_tour_appended_slot_verification` already uses. Their
declared fingerprints are primed into the post-write projection scope exactly
as `decoded_global_tour_source` primes them after a decode.

Still executed on every post-write context, unchanged: the physical lineage
gate (Run, Branch, HEAD, Working Draft, row hashes), fresh strict reads of the
live checkpoint, Tour, match, lifecycle, Health and Entry rows, the complete
native live replay against the Saved prefix, Tour origin verification and
lifecycle/Entry coupling. Nothing is stored on the repository, no cache key or
proof is added, and Saved bytes, the SQLite format and sporting results are
unchanged. Forks (`NativeForkRuntimeService`), legacy schemas and Native Full
Simulation's own `_verify_installed` calls never see a carrier.

### Where sharing was excluded

- **Across requests** (GET → preview → Execute → GET → Save each decode the
  same Saved HEAD again): excluded. Nothing binds a decode to a later
  transaction except a new retained proof, and the 64 MiB retention bound is a
  deliberate memory limit (a request already peaks at 6–9 GiB).
- **The 4× live checkpoint fingerprint in one Execute:** the copies are
  different objects (strict decode, `model_dump`, replay result). Sharing the
  value would need a value-equality proof, i.e. new proof logic; recorded as
  the next candidate, not done here.
- **The 3× payload encoding in Save:** `canonical_hash` uses
  `ensure_ascii=False`, the row uses `ensure_ascii=True`. They are equal only
  for printable-ASCII text, which needs its own guarded equivalence; smaller
  (≈6 s) and not done here.

## 7. A/B and A/A (same machine, fresh processes, copies of the same SQLite)

_Pending: the measurement batch and the final-head test run are still in progress; this section is filled before the Draft PR is opened._

## 8. Tests (actually run)

_Pending: the measurement batch and the final-head test run are still in progress; this section is filled before the Draft PR is opened._

## 9. Recorded separately

### FIFA failure (not this change)

#1946's `Backend PR critical` (job 141159550086) stopped at
`tests/application/test_fifa_2023_ranking_outcome_validation.py::test_fifa_2023_ranking_dataset_is_reproducible_and_registered`
with `assert 2081 == 1494` (count of FIFA Earth research observations). On a
clean `buuk 76cc5ec` worktree here, both tests of that module fail the same way
(`2081 == 1494`). It is pre-existing on `buuk`, data-only and unrelated to the
Save/Execute path. Not changed by this PR.

### Findings in #1946's diagnostic scripts

- `diag_w16_save_proof_key.py` observes the Save only through
  `load_saved_calendar_sources`, which runs only on a proof **miss**. On the
  fixed tree a Save that hits writes no `save` row at all, so an absent row is
  not evidence of a hit; a hit counter is needed for that conclusion.
- Its `working_proof_signature` observer re-hashes every payload component
  (the 203 MB checkpoint included) on **every** context, i.e. every GET,
  preview and Execute. Timings and RSS from that diagnostic run are not
  comparable with uninstrumented runs (#1946 says so for RSS only).
- With `DIAG_REPLAY_PROBE=1` the three extra replays run inside the Save
  transaction and reuse the Save's own `_predecoded_checkpoint` model; the
  transaction is held about three replays longer.
- `measure_w16_save_commit.py` counts any `after_commit` of any thread inside
  the Save window. That is correct only while no other request runs, which
  holds for its driver.

None of these changes #1946's conclusions; they limit what its diagnostics can show.

## 10. Reproduction commands

```bash
# 1. trees (section 1); author/committer "Diagnostic build", dates 2026-11-28T09:00:00Z
git checkout --detach 29784d51d01d9d747705be8abae30f0c82706c1e
git cherry-pick -x ea9978fb3e41558fef5e9f00778f2cc18cf513ba dfb2e3a0d98bfca700ce1f9d801929ccec2544bf
for pin in 1372c31849e242cc2ca0f0a2d67cd73af04c816f 47beee7a2a999cce7d9fd71aea0412e95b1d56ac \
    091ac6c79852ddd1fc976c0fff808795703359f5 1935e53555c1f6d3d11481d3e83cb9687bceb3cd \
    18bf7156cb056e25a5fb22a306609597a2517fd0 c1513a52ab725c67764ca693c4e262efd7612253 \
    6e3dca6c214ca16ccbcb20812576398cf3171a86 f23eb3f48ad8247bd6fe21071d91140f27c6f8c0 \
    2ce6fc581a85303d7ffbb49dfd6b75109857ffb2; do git merge --no-ff --no-edit -q "$pin"; done
git rev-parse 'HEAD^{tree}'      # 87a5e99fbdbf7e844edef51f8fa91bc73effb0e7 (= nightly x64)
git merge --no-ff --no-edit -q 6dda3fcc3b5b16823005fb53b3d75360315f82d1   # arm N, tree 04eb42b8…
git cherry-pick -x e486e85        # arm B (this PR's source commit), tree 70fb6da3…

# 2. environment (both arms, from the root of the tree under test)
export PYTHONPATH=src:.:tests/api BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 \
  BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
  REPRO_HARNESS=<harness 51dbde8>/scripts REPRO_SCRIPT=<tree N>/scripts/repro_w16_draw_save.py
TOOL=<this PR>/scripts/profile_late_save_path.py

# 3. fixture from the verified after-W15 artifact (arm N, about 2 h; --mode identity = section 4)
python $TOOL advance --mode identity --golden after-W15.sqlite \
  --golden-sha 3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304 --out runs/advance

# 4. one measured case per fresh process, alternating arms (section 7)
python $TOOL measure --case w18 --mode timing --retry --input runs/advance/after-W17.sqlite \
  --sha a4931585321e99554083de61977605d012e8774b6955e29aa2bcaa9c0ff95492 --out ab/w18-1-N
python $TOOL measure --case transition --mode timing --retry --input runs/advance/w17-pre-transition.sqlite \
  --sha c39e025f3f62313e0a2292807b1d5d308ec7de7d71c8199ac66ab36655b46aed --out ab/transition-1-B
python $TOOL measure --case draw-save --mode timing --retry --input runs/advance/w16e1-pre-save.sqlite \
  --sha f3dc1c95f5d01834a12c65b964f5012202737cf97c29f6478f2e6da3b9ea7b8b --out ab/draw-save-1-N
# attribution of the same transition per arm: --mode identity
```

`scripts/profile_late_save_path.py` is diagnostic only and never a pass
criterion. It reuses #1945's `repro_w16_draw_save.py` helpers (copy with SHA
check, read-only backup with `quick_check`, Saved history digests,
deterministic Saved/audit ids) through `REPRO_SCRIPT`. The copy committed here
differs from the one used for the runs only in its module docstring.

## 11. Limitations and next dependency

_Pending: the measurement batch and the final-head test run are still in progress; this section is filled before the Draft PR is opened._
