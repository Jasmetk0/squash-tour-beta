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

- The commit lands 1–5 s before the response, for `/save` and Execute alike
  (`last_commit_after_send_s`; receipt construction and the router's
  projection after the transaction). The commit itself is not where the time
  goes; flush/write is 0–3 s.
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

Every run is a fresh interpreter on a fresh SHA-checked copy of the same
read-only checkpoint, arms N and B alternate, nothing else runs. Cells: client
wall time to the response in seconds, with the moment the SQLAlchemy
transaction committed (seconds after the request was sent) in brackets.
**Bold** = above 120 s. The client keeps the unchanged 120 s transport for
every `/save`; other requests use a long setup transport so that a scenario can
continue, and their real duration is reported. Peak RSS is the process
high-water mark during that one request (`/proc/self/clear_refs` before each).
No request in any run had an uncertain answer; every retry is in the tables.

### 7.1 Continuation after restart from `after-W17` (order N B B N)

The harness's next steps: first cold GET, plan both W20 Editions
(`create-edition` Execute + Save each; the ARM nightly timed out on this
Execute), W18 Edition submit, approve, draw, Draw Save, and an exact retry of
that Save.

| request | 1-N | 2-B | 3-B | 4-N |
|---|---:|---:|---:|---:|
| w18 first cold inspect GET | **281.3** | **274.7** | **288.6** | **269.2** |
| w18 plan W20 #1 Execute | 114.1 (111.4) | 88.7 (87.4) | 84.0 (82.5) | 107.7 (105.2) |
| w18 plan W20 #1 Save | 101.4 (97.8) | 97.7 (94.3) | 116.4 (111.5) | 97.9 (94.4) |
| w18 plan W20 #2 Execute | 113.9 (111.6) | 81.6 (80.3) | 86.7 (85.1) | 107.6 (105.3) |
| w18 plan W20 #2 Save | 93.1 (89.5) | 97.5 (94.0) | 99.7 (95.7) | 101.8 (97.9) |
| w18 W18 Edition submit Execute | 105.3 (102.9) | 86.5 (85.1) | 79.8 (78.4) | **122.8 (118.2)** |
| w18 W18 Edition approve Execute | **129.4 (127.1)** | 114.2 (112.8) | 111.4 (110.0) | **144.2 (141.0)** |
| w18 W18 Edition draw Execute | **132.5 (130.1)** | 114.2 (112.8) | 109.4 (108.0) | **133.6 (131.0)** |
| w18-draw-save Save | 94.2 (91.0) | 99.8 (95.9) | 93.2 (90.0) | 99.5 (96.2) |
| process CPU / wall (s) | 1925 / 1933 | 1879 / 1884 | 1853 / 1858 | 1987 / 1991 |

| CPU s · peak RSS GiB | 1-N | 2-B | 3-B | 4-N |
|---|---:|---:|---:|---:|
| w18 plan W20 #1 Execute | 113.6 · 7.55 | 88.3 · 6.54 | 83.8 · 6.50 | 107.6 · 7.49 |
| w18 plan W20 #1 Save | 101.1 · 8.62 | 97.7 · 8.55 | 116.4 · 8.52 | 97.7 · 8.57 |
| w18 plan W20 #2 Execute | 113.7 · 7.62 | 81.5 · 6.61 | 86.8 · 6.57 | 107.3 · 7.56 |
| w18 plan W20 #2 Save | 92.7 · 8.43 | 97.4 · 8.36 | 99.6 · 8.33 | 101.6 · 8.38 |
| w18 W18 Edition submit Execute | 104.7 · 7.65 | 86.3 · 6.63 | 79.6 · 6.60 | 122.7 · 7.56 |
| w18 W18 Edition approve Execute | 129.0 · 7.57 | 114.1 · 6.56 | 111.1 · 6.52 | 144.0 · 7.49 |
| w18 W18 Edition draw Execute | 131.9 · 7.57 | 114.0 · 6.56 | 109.2 · 6.52 | 133.3 · 7.49 |
| w18-draw-save Save | 93.9 · 8.47 | 99.8 · 8.40 | 92.9 · 8.37 | 99.5 · 8.38 |

| sum per run (s) | 1-N | 2-B | 3-B | 4-N |
|---|---:|---:|---:|---:|
| all five Executes | 595.2 | 485.3 | 471.3 | 615.8 |
| all Saves incl. retry | 294.1 | 301.5 | 315.4 | 305.1 |
| all other GET + preview (excl. the cold GET) | 752.7 | 810.6 | 773.0 | 792.1 |
| all requests | 1923.3 | 1872.1 | 1848.3 | 1982.2 |

- Executes: mean −127 s per run (−21 %). Every Execute is faster in both B runs
  than in both N runs: plan −25/−27 s, submit −31 s, approve −24 s, draw −21 s.
- The worst Execute falls from 129.4–144.2 s (N; 5 of 10 Executes above
  120 s) to 109.4–114.2 s (B; none above 120 s). **That is only a 6–11 s margin
  on this machine.**
- Saves are unchanged within the A/A spread (B/B plan Save 97.7 vs 116.4 s).
- All other requests (Saves, GETs and previews, the cold GET excluded) are
  +28 s in B's mean (1100 vs 1072 s), against an N/N spread of 50 s for the
  same sum. The instrumented pair in 7.3 shows no moved work for the
  same kind of request (identical call counts), so this is attributed to
  machine variance, but a small real shift cannot be excluded from four runs.
- Process total: N 1933 / 1991 s, B 1884 / 1858 s (−91 s mean).

### 7.2 W17 → W18 transition (order B N N B, then N B N B)

From `w17-pre-transition`: cold GET, preview, transition Execute, the
harness's exact replay of the same Execute (it repeats every `transition`;
the receipt is found after the pre-write context, so this request is
unchanged by the fix and serves as an in-process speed reference), GET, Save,
exact Save retry.

| request | 1-B | 2-N | 3-N | 4-B | 5-N | 6-B | 7-N | 8-B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| transition inspect GET | **294.1** | **263.2** | **250.3** | **246.4** | **248.8** | **250.8** | **251.1** | **250.6** |
| transition execute preview | 35.1 | 32.9 | 30.8 | 30.3 | 29.1 | 31.4 | 31.1 | 30.0 |
| transition execute Execute | **161.3 (157.9)** | **143.9 (141.6)** | **141.1 (138.9)** | 116.5 (114.9) | **138.0 (135.9)** | 116.1 (114.4) | **138.7 (136.6)** | 115.8 (113.8) |
| transition execute Execute (exact replay) | 112.7 (111.3) | 79.8 (78.5) | 78.4 (77.3) | 79.5 (78.3) | 78.4 (77.4) | 83.3 (82.1) | 81.5 (80.5) | 82.1 (81.0) |
| transition-save inspect GET | 96.4 | 86.1 | 80.5 | 81.7 | 82.3 | 86.5 | 83.6 | 83.0 |
| transition-save Save | 112.3 (109.1) | 102.6 (99.5) | 99.1 (96.2) | 100.6 (97.6) | 98.8 (96.0) | 103.8 (100.9) | 100.6 (97.9) | 103.6 (100.3) |
| process CPU / wall (s) | 853 / 856 | 747 / 750 | 718 / 721 | 692 / 695 | 712 / 716 | 709 / 713 | 725 / 727 | 707 / 710 |

| CPU s · peak RSS GiB | 1-B | 2-N | 3-N | 4-B | 5-N | 6-B | 7-N | 8-B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| transition execute preview | 34.9 · 3.75 | 32.6 · 3.75 | 30.7 · 3.75 | 30.2 · 3.75 | 29.0 · 3.75 | 31.1 · 3.75 | 30.9 · 3.63 | 30.0 · 3.75 |
| transition execute Execute | 160.5 · 7.55 | 142.9 · 8.47 | 140.2 · 8.47 | 115.7 · 7.55 | 136.9 · 8.47 | 115.3 · 7.55 | 137.9 · 8.36 | 115.0 · 7.55 |
| transition execute Execute (exact replay) | 112.6 · 6.07 | 79.7 · 6.07 | 78.3 · 6.07 | 79.2 · 6.07 | 78.1 · 6.07 | 82.9 · 6.07 | 81.4 · 5.96 | 81.9 · 6.07 |
| transition-save Save | 112.1 · 9.36 | 102.2 · 9.35 | 98.9 · 9.36 | 100.3 · 9.36 | 98.4 · 9.36 | 103.6 · 9.35 | 100.3 · 9.27 | 103.4 · 9.35 |

- Transition Execute: N 143.9 / 141.1 / 138.0 / 138.7 s (all four above 120 s,
  A/A spread 5.9 s); B 116.5 / 116.1 / 115.8 s (spread 0.7 s): **−24.3 s
  (−17 %)**, from always above to always below 120 s, with **only a 3.5–4.2 s
  margin**. Commit 113.8–114.9 s after send.
- Run 1-B ran during a slow period of the container: its unchanged replay
  reference took 112.7 s against 78–83 s in every other run, its cold GET
  294 s against 246–263 s and its whole process 856 s against 695–750 s. Its
  Execute (161.3 s) is reported, not used for the means. Normalised by that
  reference, Execute/replay is B 1.43 / 1.46 / 1.39 / 1.41 against N
  1.80 / 1.80 / 1.76 / 1.70.
- Replay +2.1 s, Save +2.4 s, the GETs +2–4 s in B's mean (see 7.3). Total per
  run: N 721–750 s, B 695–713 s (−22 s mean, 1-B excluded).
- Execute peak RSS: N 8.36–8.47 GiB, B 7.55 GiB (−0.9 GiB). Save 9.3 GiB in both.

### 7.3 The same transition, instrumented, one run per arm

`--mode identity`, same input. Difference B − N of inclusive CPU per function,
largest first:

| request | N wall | B wall | B − N per function (CPU s, calls N→B) |
| --- | ---: | ---: | --- |
| transition Execute | 141.7 | 116.3 | Saved HEAD decode −20.4 (**2→1**); strict checkpoint decode −11.6 (3→2); `json.dumps` −11.6; fingerprints −6.1 (37→34); peak RSS 8.38 → 7.45 GiB |
| exact replay Execute | 83.4 | 82.6 | all within ±1.4, identical call counts |
| GET before Save | 84.2 | 87.0 | +2.9 total, spread over `verify_tour_origins` +1.6, `json.loads` +1.0, … ; identical call counts |
| Save | 101.2 | 107.0 | +5.6 total, spread over origins +2.2, match capture +1.6, Tour capture +1.5, `json.*` +2.2, flush +0.8; **identical call counts** (`json.dumps` 63,802 in both) |

The fix removes exactly the second decode and nothing else. No request
afterwards performs more calls; their small increase is distributed
proportionally over unrelated functions, the signature of slower execution
rather than moved work. GC: 514 vs 513 collections, 2.42 s in both.

### 7.4 W16 Draw Save after the first Tour entry (control, order N B)

Fresh process on `w16e1-pre-save`: cold GET 208.0 / 210.7 s, then Save
**71.6 (69.5) / 73.6 (71.4) s**, 7.06 GiB in both, retry 409 in both. The Save
path is untouched by this change and, with #1946 in both arms, its HEAD
replay is already skipped; the arms are equal as expected. (#1946 measured
76–85 s for the same Save on its machine.)

### 7.5 Identical results

In every case all runs of both arms end with the identical Saved HEAD,
revision count, head content hash, history digest, audit digest, Merkle node
digest and clean Working Draft (w18: `saved-revision-66aa0122…`, 114
revisions, content `05a6dd4c3596…`; transition: 111 revisions, content
`7680ac88d140…`; Draw Save: 97 revisions, content `b65c54def223…`). Every
exact Save retry returned `409` without a new revision, and the following
GET reported `saved=true` with the same HEAD.

## 8. Tests (actually run)

Python 3.12.3, pinned `fast-ci-linux.lock.txt`, `BETA_ENGINE_NEW_RUN_SAVED_STORAGE`
unset (as in CI's gates; the new test selects v1/v2 itself).

`tests/api/test_tour_execute_saved_source_reuse.py` (new, smoke): real
HTTP/SQLite/MatchEngine on a genuinely produced 8-player Run, Saved v1 and v2,
deterministic Saved/audit ids per arm so that both arms mint identical ids.
Each case compares the default path with the forced original path (the
post-write context decodes again).

- **Identical results:** submit, approve, draw, every slot, confirm and
  transition, Save after each step. Every Execute result, the final Saved
  payload, the inspection, the live checkpoint and Tour rows and the complete
  Saved history (ids, sequence, content hash) are equal. The original path
  decodes exactly once more per reusing Execute; submit, approve, draw,
  confirm and transition each reuse once, a proven `next-slot` never needs it.
- **Changed input:** the HEAD moved to its parent between the pre- and
  post-write context, inside the real transaction: no reuse, 409, complete
  rollback, the same response as the original path.
- **Corrupt data:** the Saved HEAD row rewritten (change summary) between the
  contexts: the post-write lineage gate still rejects it with 409 and rolls
  everything back, although the reuse binding itself would have matched. The
  physical Saved check is therefore not bypassed.
- **Rollback:** a fault after the post-write verification: 409, nothing written,
  the reuse had happened; the same request then succeeds with a fresh carrier.
- **Retry after a lost response:** the identical Execute again returns the
  identical receipt; the identical Save again returns 409 without a revision.
- **Restart:** a fresh process continues with the next command (which reuses
  again) and Saves; results equal the original path.
- **Fork:** a native fork is created; its reads keep their own path, the
  carrier is never offered for the fork, and the fork state is unchanged by
  the original Branch's next command.

Runs (all actually executed, 0 failed, 0 skipped):

- Final source head (`buuk 76cc5ec` + this PR, code commit `e486e85`):
  the new file, `test_calendar_tour_appended_slot_verification.py`,
  `test_calendar_global_slots.py`, `test_native_full_simulation_prepared_step.py`,
  `test_saved_revision_history_api.py`, `test_calendar_tour_flow.py`:
  **72 passed**. (An earlier run with `BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2`
  left exported by the measurement environment failed 5 v1-tampering cases of
  `test_calendar_global_slots.py`; with the variable unset, as in CI, all 28 pass.)
- Combined measurement tree B (nightly + #1946 + this change): the new file,
  #1946's `test_tour_save_first_entry_proof.py`, #1945's
  `test_save_committed_oversize_text.py` and
  `test_committed_global_source_oversize.py`, `test_save_prepared_checkpoint.py`,
  `test_calendar_tour_appended_slot_verification.py`: **60 passed**.
- On `buuk` without the change the new file cannot run (the reuse module does
  not exist); its decode-count assertions are what the change adds.
- Not run: full `pr_critical`, the full suite, Ready/manual workflows (Draft).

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
differs from the one used for the A/B runs only in its module docstring; the
fixture `advance` ran with an earlier copy that lacked only the `w18` case and the
per-process totals (the `advance` code path is identical).

## 11. Limitations and next dependency

- **Target only partly met.** On this machine the problematic Executes are now
  under 120 s in every clean run, but with a thin margin: transition 3.5–4.2 s,
  W18 approve/draw 6–11 s. The nightly x64 runner was faster than this
  container (its W19 approve/draw took 106–107 s without #1946 and without
  this change), so the CI margin is probably larger. **That is an estimate,
  not CI evidence.**
- **Next confirmed duplicate (recommended next task):** inside one transition
  Execute the fingerprint of the same new live checkpoint is computed 4×
  (3.3–5.3 s each, about 16 s), on four different objects (strict decode,
  `load_checkpoint`, `model_dump` in `native_working_context`,
  `saved_checkpoint`). Removing it needs a value-equality proof between those
  objects or one shared strict decode, which is an owner-reviewed proof
  boundary.
- **Also measured, not changed:** 3× canonical encoding of the complete
  223–249 MB payload in Save (≈6–9 s; `ensure_ascii` differs between the proof
  hash and the row text); the Saved HEAD decoded again in every separate
  request (GET, preview, Execute, Save inspection), excluded because it needs
  a cross-transaction proof or a larger retention budget.
- **Cold first GET after a restart: 246–294 s**, almost entirely the full
  Saved lineage walk (#1921 boundary). Unchanged and still above 120 s; the
  driver logs it with the long setup transport, exactly as #1945/#1946.
- Workers: measured with `BETA_ENGINE_MATCH_WORKERS=0` (the nightly used 3).
  Only `next-slot` plays matches and it does not take this path; the worker
  code is unchanged.
- Python 3.12.3 here vs 3.12.10 in CI; same pinned wheels.
- Not run: the full `pr_critical` and full suite, the Ready/manual acceptance
  workflows (Draft) and the five-season matrix. A new nightly on the combined
  tree is the CI evidence still missing.
- The fixture checkpoints (0.5–0.65 GB each) are not committed; section 10
  rebuilds them deterministically from the verified after-W15 artifact, and
  their SHA-256 values are listed in section 3.
