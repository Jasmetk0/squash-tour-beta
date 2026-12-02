# Manual Draw Save at W16: why the Save replayed again, and the exact-proof fix (28 November 2026)

Follow-up to [#1945](https://github.com/Jasmetk0/squash-tour-beta/pull/1945)
(hand-off item 1), input from [#1936](https://github.com/Jasmetk0/squash-tour-beta/pull/1936)
run [46076041064](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46076041064).
Scope: the proof key between the post-command native Working context and
manual Tour Save only. Not touched: match workers, archives, #1942, the Saved
format, schemas, sporting rules, RNG, the 120 s HTTP limit and #1945's change.

## Input and exact trees

- Artifact `giant-nov27-snapshots-x64-2-seq-46076041064`: zip SHA-256
  `00d901d4…2be60` (equal to the GitHub digest); `after-W15.sqlite` SHA-256
  `3f443dd3…593a304` equals its manifest, `PRAGMA quick_check` = `ok`, Saved HEAD
  `saved-revision-93c68a95…5d`, 95 revisions, 1,040 players, opens S1 W16. Read-only;
  every run used a fresh copy whose SHA-256 was checked first.
- Tree A rebuilt with #1945's recipe on `buuk 29784d5`: tree
  `5ee76e2ce92dbef237c4f70484befd2d3915fc13` (identical to #1936 `candidate.txt`).
- **base** = A + all #1945 commits `e1ded04…f23eb3f` (tree `f33e9290…`).
- **fix** = base + this PR's source change (tree `a07c2cad…`).
- Harness `51dbde8990e0118af9827485ac12d3f27286c3e4`; #1945's
  `scripts/repro_w16_draw_save.py` unchanged. Python 3.11.18,
  `fast-ci-linux.lock.txt`, `PYTHONHASHSEED=0`, `saved_v2`, `BETA_ENGINE_MATCH_WORKERS=0`.
  Container: Linux x86-64, 4 vCPU, 15 GiB, nothing else running during timed runs.
- `prepare` on tree A: `pre-draw.sqlite` `c143b450…`, `pre-save.sqlite`
  `95add6b0…`. The file hashes differ from #1945's because SQLite rows carry wall-clock
  `created_at`/`updated_at`; the logical content is identical. Every Save
  below writes exactly #1945's bytes: head content hash `cf545ca9…d5a9`, history
  `419c25cf…`, Merkle nodes `9d4b81a4…`, 97 revisions, clean draft v98.

## Which input differs between Inspect and Save

`scripts/diag_w16_save_proof_key.py` only observes. It records the canonical hash of every top-level
key and every `content` component of (a) each payload whose complete replay
the native Working context remembers (`working_proof_signature`) and (b) the
payload manual Tour Save hashes into `proof_key` when it misses. Real cold
case: fresh process, Inspect GET, Save.

- Inspect GET proved `(saved-revision-88ef071b…, d2d2ec35…)`.
  Save looked up `(saved-revision-88ef071b…, aa5fabcf…)`: same HEAD, different
  payload.
- Of 15 keys, **exactly one differs: `content.player_tour_entry_triggers`**.
  Context: the Saved HEAD copy, 72 triggers. Save: the live rows, 80 triggers.
  The 8 new rows are the first Tour entries appended by the W16 Edition 1
  submit (trigger week ordinal 15, decision slot 1).
- Cause: `native_working_context` builds its candidate from the Saved HEAD and
  re-captures only checkpoint, Tour, application submissions, lifecycle and health.
  Save captures every component again, including `capture_saved_tour_entry_triggers`.
  The appended next-slot verifier deliberately builds the same candidate.
  After every valid submit with a first-ever entrant, the key can never match.
  This affects all such Saves at any scale, not only W16 (the API test reproduces it with 8 players).

**Is the full replay necessary here?** No. The replay never reads that
component. The observer reran the Save's actual `load_saved_calendar_sources` on the real
W16 payload three more times. A key-access trace on `content` read only
`calendar_player_sporting_checkpoint`, `calendar_standalone_match`,
`calendar_tour_authority`, `initial_world`, `player_health_state`,
`player_lifecycle` and `run_prospect_source`, and never iterated or copied
`content`. With the trigger component replaced by garbage, and with it
removed, the replay succeeded with a result equal to the original. Both passes therefore
verify the same mathematical input. The only difference is a copy of a component
neither replay consumes, so the replay in the Save repeats the inspection's proof.
Statically, no module on the replay path imports or reads the trigger component.

## The fix

`capture_live_tour_entry_triggers` (`calendar_native_tour_context.py`), called by
`native_working_context` and the appended next-slot verifier, puts the live trigger rows into the candidate exactly as
Save does. It acts only when the Saved HEAD already contains the component.
For a HEAD without it the candidate stays unchanged and the Save replays fully,
as before.

What did not change:

- Save's lookup stays `(saved_head_revision_id, canonical_hash(complete payload))`
  over every captured component and the Run/Branch metadata. Nothing is excluded
  from the key, and no new cache, proof or memo exists.
- Every physical gate of the Save still runs: Saved HEAD/Working Draft lineage
  and row hashes, Run/Branch/draft-version/Tour-fingerprint checks, capture
  of every live row (strict trigger row decode included), checkpoint read,
  origin and competition verification, flush/compare, commit. Only the repeated replay of the
  same input is skipped.
- Saved format, ownership, history, schemas and the transaction boundary are unchanged.

Deliberate side effects: the inspection's `save_projection_fingerprint` now
equals the Save receipt's `payload_fingerprint` after a first entry, so the UI
may keep its values instead of another inspection GET. A **corrupt trigger row now blocks the Tour
inspection/command context** (fail closed). Before, only the Save rejected it.
If the triggers differ while checkpoint and Tour are unchanged, the context's
"identical Saved HEAD" shortcut no longer applies and the context replays.
That adds verification and removes none.

## Paired measurement (same input SHA, fresh process each, alternating order)

`scripts/measure_w16_save_commit.py` runs #1945's timing mode unchanged.
The `/save` client keeps the **unchanged 120 s** transport. After a timeout the
driver waits for the server's own outcome. The launcher adds only an
SQLAlchemy `after_commit` timestamp. Order: cold `base fix fix base base fix`,
then warm `base fix fix base`. Each run used its own fresh process and a fresh
SHA-checked copy of the same input.
Cold = fresh process on `pre-save`, Inspect GET, Save. Warm = fresh process on
`pre-draw`, Draw, Inspect GET, Save.

| run | response (client) | Save commit after send | service wall | Save thread CPU | request peak RSS | same-process Inspect GET |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| cold-1-base | **timeout 120.0 s** | 129.6 s | 132.2 s | 130.8 s | ≥ 5.76 GiB¹ | 231.4 s |
| cold-2-fix | 79.7 s | 76.7 s | 79.3 s | 78.3 s | 7.12 GiB | 229.9 s |
| cold-3-fix | 81.6 s | 78.9 s | 81.2 s | 80.4 s | 7.12 GiB | 236.6 s |
| cold-4-base | **timeout 120.2 s** | 134.2 s | 136.9 s | 135.5 s | ≥ 5.65 GiB¹ | 238.1 s |
| cold-5-base | **timeout 120.1 s** | 131.1 s | 133.8 s | 132.5 s | ≥ 5.65 GiB¹ | 231.2 s |
| cold-6-fix | 84.7 s | 81.7 s | 84.2 s | 83.3 s | 7.16 GiB | 230.8 s |
| warm-1-base | **timeout 120.1 s** | 145.7 s | 148.6 s | 146.9 s | ≥ 5.16 GiB¹ | 53.1 s |
| warm-2-fix | 79.1 s | 76.2 s | 78.7 s | 77.8 s | 7.17 GiB | 50.9 s |
| warm-3-fix | 82.4 s | 79.1 s | 82.0 s | 81.1 s | 7.17 GiB | 53.1 s |
| warm-4-base | **timeout 121.1 s** | 128.5 s | 131.2 s | 129.9 s | ≥ 5.97 GiB¹ | 50.6 s |

¹ The peak is read when the client returns. On a timeout the server is still
working, so this is only a lower bound. #1945 measured the complete base Save
at 8.0–8.4 GiB, and my observer run of base peaked at 9.0 GiB, inflated by the
observer's own hashing. The fix peaks at 7.1–7.2 GiB for the complete request.

- **A/A spread** (commit): base cold 4.6 s, fix cold 5.0 s, fix warm 2.9 s,
  base warm 17.1 s (the warm base pair is the noisiest).
- **A/B** (commit mean): cold 131.6 → **79.1 s** (−52.5 s, −40 %), warm
  137.1 → **77.7 s** (−59.4 s, −43 %). Response: fix 79.1–84.7 s, 6/6 under
  120 s; base 0/5, every one an uncertain answer although it committed.
- The same-process Inspect GET, which neither arm changes, is equal across arms
  (cold ≈ 231 s, warm ≈ 52 s). Machine drift does not explain the difference.
  The whole container was slower today than during #1945 (its base was 102–121 s;
  here base committed at 128–146 s).
- The saving exceeds #1945's 27 s replay estimate. On a hit the Save also
  skips `decoded_global_tour_source` of the Saved HEAD, its ≈ 20 s strict
  decode, and the fingerprints inside that replay.
- **Identical Saved bytes in all 10 runs:** head content hash `cf545ca9…d5a9`,
  history `419c25cf…`, Merkle nodes `9d4b81a4…`, audit `06c21e0f…`, 97
  revisions, clean draft v98 based on `saved-revision-c55c0887…`. These equal #1945's arms.
- **Retry:** every run repeated the identical request after its response or
  timeout. Each retry got `409 expected draft version 97, found 98`, the
  inspection showed `saved=true` and the new HEAD, and there was no second
  revision. This includes all five base runs whose first answer was a timeout.
- **Restart and continuation** (`restart` on `warm-2-fix`'s committed copy):
  a fresh process inspected (first cold GET 215.4 s), checked the history
  API and continued with W16 Edition 2 (submit, approve, draw, Save). Revision 98 is
  byte-identical to both #1945 arms: content `dc6a5bb4…`, history `30fe57a0…`,
  nodes `a13d1a9b…`, audit `40f34b9f…`. It passed the harness's full
  Saved v2 ancestry check. Its Save took 78.0 s (#1945: A 117.8 s, B 104.0 s).
  That edition's submit also appends first entries, so it reuses its proof too.

## Tests (actually run)

- `tests/api/test_tour_save_first_entry_proof.py` (new, smoke). It runs on
  real HTTP/SQLite/MatchEngine, under Saved v1 and v2, on a genuinely produced
  8-player Run: first Tour entry via submit, then approve, draw, Inspect, Save.
  - **Reuse:** the Save does not replay. Its payload equals the forced original
    path (proofs cleared), and the receipt's projection binding equals the
    inspected candidate. An exact retry gets 409 without a revision. A fresh
    process continues with another command and saves again.
  - **Changed input:** after the inspection one trigger row is deleted. The
    Save then replays completely, and its outcome equals the no-proof path.
  - **Corrupt data:** a trigger row with a wrong fingerprint is rejected with
    409 and no revision, in both arms.
  - **Changed HEAD:** a proof keyed to another Saved HEAD is not reused, and
    the Save replays completely.
  - **Changed Draft:** a later draw makes the reviewed Tour fingerprint stale,
    and the old request gets 409 without a revision. The new exact payload then
    saves through the draw's own proof, with the same Saved payload as the
    complete replay.
- On `buuk` sources, i.e. without `61e2a59`, the four reuse cases fail
  (one complete replay instead of none) and the two negative cases pass.
- With this file plus `test_calendar_tour_appended_slot_verification.py`,
  `test_calendar_global_slots.py`, `test_native_full_simulation_prepared_step.py`
  and `test_saved_revision_history_api.py` on `buuk` + fix: 67 passed,
  0 failed or skipped (Python 3.11.18, pinned lock).
- **Final source head `a0e18e8`** (the only later commit is this document):
  the new file, `test_calendar_tour_appended_slot_verification.py`,
  `test_calendar_global_slots.py`, `test_native_full_simulation_prepared_step.py`,
  `test_saved_revision_history_api.py` and `test_calendar_tour_flow.py` gave
  **68 passed** in 41 min, 0 failed or skipped.
- **Combined measurement tree `fix`** (#1936 pins + #1945 + this change):
  the new file plus #1945's `test_committed_global_source_oversize.py` and
  `test_save_committed_oversize_text.py`, and `test_save_prepared_checkpoint.py`,
  the appended-slot, global-slot, prepared-step and history suites, gave
  **101 passed** in 39 min, 0 failed or skipped.

## Limitations and remaining margin

- **Remaining margin to 120 s:** worst response 84.7 s, worst commit 81.7 s.
  That leaves ≈ 35 s on this machine today. Today's base (128–146 s) was
  already slower than #1945's base on its machine (109–121 s), by about as
  much as #1945 measured the CI runner to be slower than its machine (8–18 %).
  So expect a CI margin of roughly 30 s. **This is an estimate, not CI
  evidence.**
- The fix applies when the Save's captured payload equals the proven candidate.
  Any other live component that changes without a post-command context still
  misses and replays completely. That is correct, just slower. Example: a
  component changed outside native Tour commands since the last inspection.
- Still unchanged (#1945 hand-off 2–4): the 18× checkpoint/Tour fingerprint,
  the second strict 203 MB checkpoint decode in Save, and the cold first
  Tour GET (171–238 s here). These are not this PR.
- The cold first Tour GET after a restart still exceeds 120 s (#1921
  boundary). The driver logs it with a longer setup transport, exactly as in #1945.
- Not run: the full `pr_critical`/full suite, the Ready/manual acceptance
  workflows (Draft) and the 5-season matrix. CI evidence of the new 120 s
  margin is pending.

## Reproduction commands

```bash
# trees: A as in #1945 (sha tree 5ee76e2); base = A + #1945 e1ded04..f23eb3f; fix = base + 61e2a59
export PYTHONPATH=src:.:tests/api BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 \
  BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 REPRO_HARNESS=<harness 51dbde8>/scripts \
  REPRO_SCRIPT=<#1945>/scripts/repro_w16_draw_save.py
python $REPRO_SCRIPT prepare --golden after-W15.sqlite \
  --golden-sha 3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304 --out runs/prepare
# which component differs (observer only; DIAG_REPLAY_PROBE=1 adds the read trace and garbage/absent variants)
DIAG_OUT=diag.json python scripts/diag_w16_save_proof_key.py save --case cold --mode timing \
  --input runs/prepare/pre-save.sqlite --sha <pre-save sha> --out diag/cold
# timed, per arm, each its own process: cold base fix fix base base fix; warm base fix fix base
python scripts/measure_w16_save_commit.py save --case cold --mode timing --retry \
  --input runs/prepare/pre-save.sqlite --sha <pre-save sha> --out ab/cold-1-base
python scripts/measure_w16_save_commit.py save --case warm --mode timing --retry --keep \
  --input runs/prepare/pre-draw.sqlite --sha <pre-draw sha> --out ab/warm-2-fix
python $REPRO_SCRIPT restart --input ab/warm-2-fix/post-save.sqlite --sha <its sha> --out ab/restart-fix
```
