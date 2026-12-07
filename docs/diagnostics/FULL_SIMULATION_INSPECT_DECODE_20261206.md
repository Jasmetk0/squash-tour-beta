# Full Simulation — Inspect / strict checkpoint decode CPU (2026-12-06)

Draft evidence for one production Draft PR. No sporting rule, schema,
fingerprint, Saved format, confirmation, authority or transport behaviour changes.

## Result

Authentic W16 fixture (1,040 players, #2006; `input.sqlite` SHA-256
`41755a18d5b72fd0bf4c04b571c3dd5ba3f4f3d41100975e72d33797ca9baf36`, the same
file as the overnight matrix; the harness reports `source_sha256`
`3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304`),
real HTTP + SQLite, restart mid-run, 900 s diagnostic transport, locked
py3.11 dependencies, ABBA order, one arm at a time on a 4-core / 15 GB box.

| Arm | Commit | Whole pass | CPU | Peak RSS |
|---|---|---|---|---|
| A1 base | `ca842d200` | 2454.6 s | 2475.0 s | 9.23 GB |
| B1 branch | `82305f04e` | 2187.6 s | 2208.1 s | 9.10 GB |
| B2 branch | `82305f04e` | 2176.5 s | 2195.8 s | 8.87 GB |
| A2 base | `ca842d200` | 2393.3 s | 2414.5 s | 9.41 GB |

Mean base 2424.0 s, mean branch 2182.1 s: **−241.9 s (−10.0 %)**; both orders
agree (−10.9 %, −9.1 %). Below the 15 % orientational ambition; not
mandatory. The measured spread between the two arms of one commit
(2454.6 vs 2393.3 s, 2.5 %) bounds the per-run noise.

Per section (mean of both arms of each commit, seconds):

| Section | Base | Branch | Δ |
|---|---|---|---|
| Inspect after Save (slot-2/3, confirm-1/2) | 21.4–23.7 | 15.8–17.2 | −26 … −27 % |
| final-inspect | 22.7 | 17.6 | −23 % |
| Save (slot-1/2/3, confirm, transition) | 113.8–148.2 | 97.6–128.3 | −11 … −16 % |
| slot-3 / confirm / transition / target (Execute-side) | 68.5–170.1 | 55.5–145.8 | −9 … −22 % |
| review (Preview), restart-Inspect (cold) | 363.4 / 196.4 | 361.8 / 195.0 | ≈ 0 |
| restart-task-read | 61.1 | 57.1 | −7 % |

Cold Inspect and the first Preview are not improved (their cost is not the
strict decode; see Remaining).

Isolated Inspect on captured W16 states (same process pattern, 3 warm GETs
after one cold GET, responses hash-identical in every run):

| State | Base warm | Branch warm | Base cold | Branch cold |
|---|---|---|---|---|
| clean (Saved == live) | 22.2–22.5 s | 15.6–15.9 s (−30 %) | 197.1 s | 197.8 s |
| dirty (Draft changed) | 51.3–55.9 s | 39.4–42.9 s (−24 %) | 221–243 s | 215–230 s |

## What changed

1. `PlayerSportingRecord.exact_catalog` — the per-player 57-attribute
   validation runs in C-level `map`/`min`/`max` instead of a Python generator.
   Same accepted set and error messages (equivalence tests incl. bool,
   range, order, missing/extra). Called tens of thousands of times per decode.
2. `parse_checkpoint_json` — for an already JSON-decoded body (`_json_decoded`,
   only from `json.loads`/standalone state) each strict part is re-encoded with
   `pydantic_core.to_json`; values it cannot write (e.g. lone surrogates) take
   the original `json.dumps`. Both texts parse to identical typed values; an
   undeclared body never uses the fast encoder.
3. Prefix-hash memo (`checkpoint_prefix_memo`, since `3a16d597b`; the first
   version is described under *Review follow-up*). The incremental canonical
   fingerprint remembers the SHA-256 state after each event prefix. Head key:
   SHA-256 of the exact canonical head bytes (`{"branch_id":...,
   "competition_root":...,"events":[`). Event key: chained SHA-256 of the event
   type and the JSON text Pydantic's json-mode serializer writes for the
   event's CURRENT value (`by_alias=False`, NaN/Infinity constants). Equal text
   means the equal json-mode value, hence the equal canonical encoding. No
   decoder hook, provenance or object reference; bounded LRU of 1024 small
   hash states; never persisted; never decides acceptance.

Isolated cost on the 204 MB W16 checkpoint: strict decode 9.2 → 7.0 s,
`exact_catalog` 2.0 → 0.5 s, repeated fingerprint 4.0 → 1.0 s (value key;
0.05 s with the withdrawn byte key), cold fingerprint 4.2 → 5.0 s (keys).
The A/B numbers above were measured with the first (byte-keyed) version.

## Added value on top of the production combination (2026-12-06)

Integration trees assembled exactly like
`.github/workflows/experimental-overnight-engine-20261205.yml` (branch
`experiment/overnight-engine-matrix-20261205`), including its fixed resolution
of the #2016/#2021 conflict in `native_fork_source_projection.py` (exact
blobs `edca3998…`/`1ec1e373…`, helper `remember_live_value_fingerprint` from
#2021). Script: `build_integration.sh` (same steps, local).

* I0 = `buuk` `ca842d200` + #2013 `055d5343` + #2016 `94bd4cd7` + #2021
  `8c293526` + #2024 `292ac34b` → commit `6657dfac`, tree `ccb94fd3`.
* I1 = I0 + #2025 `3a16d597` → commit `a8dd7a32`, tree `2c7f2f52`. #2025
  merges without conflict; #2016/#2021 also edit
  `calendar_sporting_checkpoint.py` (live-row rebind by raw digest, Save
  fingerprint transfer), orthogonal to the part encoder and fingerprint memo.

Same harness as the overnight matrix (`h/long.py` is byte-identical to
`9e4d91f4f:scripts/profile_native_full_simulation_long.py`), same fixture
SHA-256, 900 s diagnostic transport, one arm at a time, order I0 I1 I1 I0:

| Arm | Tree | Whole pass | CPU | Peak RSS |
|---|---|---|---|---|
| IA1 | I0 | 2003.5 s | 2024.9 s | 9,734 MiB |
| IB1 | I1 | 1762.3 s | 1780.2 s | 9,473 MiB |
| IB2 | I1 | 1757.6 s | 1776.8 s | 9,482 MiB |
| IA2 | I0 | 1965.6 s | 1990.2 s | 9,566 MiB |

Mean I0 1984.6 s → I1 1760.0 s: **−224.6 s (−11.3 %)** added by #2025
(pairs −12.0 % and −10.6 %). Against plain `buuk` (2424.0 s, measured on the
same machine above) the combination with #2025 is −27.4 %. All 112 history
tables and the sporting outcome are identical in all four arms and equal to
the plain `buuk` run A1.

Per section (seconds, mean of both arms):

| Section | I0 | I1 | Δ |
|---|---|---|---|
| Inspect after Save (×4) + final | 23.7–25.0 | 18.5–19.8 | −16 … −26 % |
| Save (×6) | 114.0–138.2 | 103.7–122.2 | −8 … −14 % |
| Execute-side (slots, confirm, transition, target) | 71.0–161.2 | 56.6–141.8 | −12 … −24 % |
| review (cold native Preview), restart-Inspect (cold) | 174.6 / 184.5 | 174.1 / 185.0 | ≈ 0 |

Short filter first (Inspect on captured states, order I0 I1 I1 I0 I1 I0,
complete response hashes identical): warm clean 23.2–23.6 → 18.6 s, warm dirty
50.8–54.2 → 40.4–44.4 s (both −20 %); cold within noise.

## Review follow-up (2026-12-06)

The independent review asked for proof of immutability, byte binding,
identifier encoding, replacement/truncation/reordering, reference lifetime,
memory bounds and `to_json` equivalence including invalid input.

| Point | Finding on `a0678e064` | Resolution (`3a16d597b`) |
|---|---|---|
| Immutability | **Not structural.** 49 of 129 model types reachable from `GlobalCompetitionCheckpoint` are not frozen or hold `list`/`dict` (`MatchResult.sets`, `RallyEvent.side_incidents`, `CalendarEvent.template_snapshot`, ...). The byte-keyed memo could store a mutated object's state under pristine bytes (poisoning later operations) or give a mutated object the pristine hash. | Key computed from the current value; tests mutate a nested `dict` in place before and after a state is remembered. |
| Byte binding | `note_checkpoint_part_text` held strong references in the replay scope and relied on identity. | Removed; no references to models remain (test checks referrers). |
| Run/Branch/schema encoding | `'|'.join(...)`: `("a|b","c")` and `("a","b|c")` produced the same key although `branch_id` is in the hashed head. | Head key = digest of the exact canonical head bytes. Tests: pipe, empty, NUL/newline, quotes/backslash, non-BMP, 300-char identifiers. |
| Change, replacement, truncation, reordering | covered | covered again, incl. swapped first/last event. |
| Memory | bounded (1024) | bounded LRU (1024 states of ≈ 0.2 KiB); test with limit 2. |
| `to_json` vs `json.dumps` | equivalent for `json.loads` outputs | now explicit `by_alias=False, inf_nan_mode='constants'`; tests: typed equality for float/int/Unicode/control/escape edge values, NaN/±Infinity; identical accept/reject (type and message) for 13 leaves × 12 invalid replacements of a real event; documented divergence (None/non-str keys, sets, bytes) only for values a JSON decoder never produces — never declared `_json_decoded`. |
| Serializer equivalence (memo key) | — | byte-equal `to_json(model) == to_json(model.model_dump(mode="json"))` for the root and every event of a real checkpoint (0 mismatches on the 42 W16 events); loose `dict[str, object]` pairs (set/list, tuple/list, None/"None" keys, ±0.0, 1/1.0/True, NaN/None) never share a key with a different canonical value. |
| CodeScene (Low Cohesion, Deep Nested Complexity in `calendar_global_slots.py`) | 2.55 → 2.11 | memo moved to its own module; one flat helper `_resume_from_memo` remains. CodeScene on `3a16d597b` no longer reports `calendar_global_slots.py`. |

## Correctness evidence

- All four full passes: all 112 history tables (rows + SHA-256) identical
  between A1, B1, B2, A2 (same restart, Save, confirmations, transition).
- Isolated Inspect: complete response body hashes identical (`797ce4dc95b9e9c5`
  dirty, `5eac738daec9507c` clean) in every A and B run.
- New tests (37 passing incl. related decoded-body tests):
  `tests/domain/test_sporting_record_catalog_validator.py`,
  `tests/api/test_checkpoint_decode_cpu_reuse.py` (real HTTP/SQLite produced
  v13 checkpoint), existing `tests/infrastructure/test_calendar_checkpoint_decoded_body.py`.
- Existing suites run on the final head (`pytest`, py3.11 locked venv): 57 passed in
  2087 s — `tests/api/test_calendar_global_slots.py`,
  `test_calendar_global_slots_boundaries.py` (all-weeks season boundary,
  restart/extension, partial-native fork independence),
  `tests/api/test_saved_revision_history_api.py`,
  `tests/domain/test_sporting_record_catalog_validator.py`.
- NOT run: `tests/api/test_calendar_tour_flow.py` and the rest of `tests/domain`
  (a combined run was aborted after ~90 min of slow progress without a failure);
  the repository CI gates were not run locally.

## Scope / overlap

Not touched: #1991, #1992, #2013 (origin hashing / `verify_tour_origins`),
#2016 (Task Center), #2021 (`native_working_context`), #2024, #2005, #1925.
Experiment reverted before this PR: sharing validated parts between Saved and
live decode (`e31147876`, reverted by `82305f04e`) — no measurable gain at W16
scale because no cheap proof of the Saved payload bytes exists there.

## Limitations / observations

- One history depth/population only (W16, 1,040 players); no second depth.
- 120 s standard transport was not measured separately: base and branch both
  need the 900 s diagnostic transport for the cold operations (cold Inspect
  ≈ 195 s, Preview ≈ 360 s), unchanged by this PR.
- Two-arm ABBA, single machine; noise ≈ 2–3 %.
- The invocation-lease heartbeat logs `database is locked` during long Save
  writes on both base (6, 6 lines) and branch (5, 4): pre-existing, unaffected.

## Remaining potential (not done, overlap or no safe proof)

- Cold Inspect / Preview (~195 s / ~360 s) is dominated by first-time proof
  and origin work (#2013 area), not by strict decode.
- Dirty Inspect still decodes the live row a second time; reuse needs a cheap
  proof of origin/immutability that is unavailable at this scale.
- Remaining decode time is pydantic `validate_json` (~3 s) and the rally/
  stamina hash validators; `load_tour` deepcopy (~1.6 s, overlaps #1825);
  `cp == saved` deep equality (~2.4 s).
