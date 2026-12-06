# Combined engine after #2013+#2016+#2021+#2024+#2025: where the W16 pass goes (2026-12-06)

Tree I1 = `buuk ca842d200` + #2013 `055d5343` + #2016 `94bd4cd7` + #2021
`8c293526` + #2024 `292ac34b` + #2025 `3a16d597` → commit `a8dd7a32`
(assembled like `experimental-overnight-engine-20261205.yml`, see
`FULL_SIMULATION_INSPECT_DECODE_20261206.md`). Fixture: the overnight W16 input,
`input.sqlite` SHA-256 `41755a18…`, 1,040 players, 43 v13 events, live
checkpoint 211,622,530 characters. Linux, 4 vCPU, Python 3.11,
`PYTHONHASHSEED=0`, Saved v2, `BETA_ENGINE_MATCH_WORKERS=0`, nothing else
running.

## 1. Sections of the uninstrumented pass (I1 arm IB1, 1,762 s)

| Group | Requests | Seconds | Share |
|---|---|---|---|
| Admin Tour Inspect (`GET calendar-tour`) | 6 before Save (31–44 s), 6 after Save (19–21 s), 5 standalone (19–20 s), restart (182 s) | ≈ 630 | 36 % |
| `POST save` | 6 × 53–60 s | ≈ 340 | 19 % |
| Task execution incl. status reads | start, slots, transition, target | ≈ 480 | 27 % |
| Cold native Preview (review) | 1 | 175 | 10 % |
| Confirm Preview + Execute | 2 × 62 s | 125 | 7 % |

## 2. What the requests spend (cProfile per request, separate run)

* **Cold native Preview, 198.6 s profiled.** 178 s in
  `_prevalidate_cold_global_lineage`: `_to_branch_saved_revision` of the
  sporting sources 90 s (of it `verify_competition_payload` 55 s = full
  replay of two competitions), canonical-text proofs 33.7 s (193 texts: every
  ancestor is proven once in the prevalidation pass and again from a fresh
  read in the validation pass, by design for bounded memory), physical
  digests 14 s, `_incremental_checkpoint_fingerprint` 20.6 s (145 event
  encodings for 43 distinct events).
* **Inspect before Save, 45.8 s.** Strict decode of the live checkpoint
  10.5 s + of the Saved global checkpoint 7.8 s.
* **`POST save`, 63.9 s.** Strict decode of the live checkpoint again 16.2 s,
  v2 encoding 6.5 s, origin and dependency proofs ≈ 20 s.
* **Inspect after Save / standalone, 21–23 s.** Strict decode of the Saved
  global checkpoint 8.7 s (42 %).
* **Task status reads (`GET …/tasks`, 3–18 s).** `stored_text_sha256`
  re-authenticates all 14,232 Saved v2 nodes (106 MB) of the parent on each
  read. The wall time is inflated by the GIL held by the concurrently
  simulating task (sha256 of 106 MB shows 7.9 s); these reads are not on the
  critical path of the pass.

## 3. Candidates examined

| Candidate | Upper bound on W16 | Verdict |
|---|---|---|
| Reuse the decoded oversize (211 MB) checkpoint across requests, keyed by the SHA-256 of the actual row | ≈ 16 decodes × (8.7–16 s) | **Not in Gen I.** Measured: decode 23.2 s cold, retained copy +348 MiB (model alone +832 MiB), and every hit needs the defensive `deepcopy` (4.4 s) because 49 of 129 reachable model types are not deeply immutable. Net ≈ 5–6 s per hit for ≈ 0.35–0.8 GiB resident per entry at a 9.5 GiB peak. Needs an owner decision on a memory budget; the real fix is immutable shared history (Gen II, cf. #1991, #2031). #1907 covers the ≤ 64 MiB case. |
| Skip the second canonical-text proof of each ancestor in cold lineage (digest-keyed proof reuse) | ≈ 13–17 s per cold walk | Possible, but it sits inside the #2004/#2013 cold-lineage design (texts are deliberately released after the first proof) and must retain every layout or text. Left to that owner; documented here. |
| Task status reads re-authenticate the parent HEAD | wall 3–18 s per read | Physical integrity of an unchanged parent per snapshot is a contract; the cost is mostly GIL contention, not critical path. No change. |
| Value-hash collecting replays skip the #2025 prefix memo | ≤ 102 of 145 encodings per cold walk (on paper) | Implemented and measured: **null** (every encoding is of a new value), see §4. |

## 4. Value-hash states in the prefix memo (this Draft PR)

`calendar_native_competition._verify_competition_payload` sets
`collect_checkpoint_value_hashes`; #2025's value-keyed memo was bypassed for
every collecting chain, so the cold lineage replay re-encoded events whose equal
value it had already encoded. Each remembered prefix now also stores its
value-hash state. Its head is a pure function of the canonical head text and
each contribution a pure function of the event value, so the existing key
applies; a collecting chain resumes only a prefix that has that state.

### Measured: null

I2 = I1 + this change (commit `dc5156d77`, same diff as `5c81cc54f`). One
cold request per process on a fresh copy of the fixture (`h/cold_ab.py`:
first `GET calendar-tour`, or the native Full Simulation review Preview),
order I1 I2 I2 I1 I2 I1 I1 I2, nothing else running:

| Request | I1 runs | I2 runs | Mean I1 → I2 |
|---|---|---|---|
| cold Inspect | 180.22, 186.73 s | 181.87, 182.52 s | 183.5 → 182.2 s (−0.7 %) |
| cold native Preview | 178.33, 175.27 s | 178.07, 177.52 s | 176.8 → 177.8 s (+0.6 %) |

Both differences are inside the run-to-run spread (up to 6.5 s within one
arm). Complete HTTP responses are byte-identical between the arms (SHA-256
`1450a92e…` Inspect, `e71234ee…` Preview). Peak RSS is unchanged
(5.3–5.7 GiB). **Not proposed for merge.**

Why (instrumented cold Preview, identical counts on I1 and I2, `h/count_enc.py`
and `h/key_probe.py`): of 169 canonical encodings, 71 are in collecting calls
and each of them is the ONE new event a replay step appends to an identity
chain (42 + 20 + 9 steps): already minimal, nothing for a value memo to skip.
The other 98 are two plain fingerprints of 42-event histories (50 + 48). Their
memo keys share the head and the first two events and differ from event 3 on,
so they are genuinely different values and the memo correctly misses. The
145-encodings-for-43-events figure from the profile therefore does not
indicate repeated work. The candidate is kept on this branch as evidence so
it is not repeated without new evidence.

## 5. Pre-existing observation (not caused by these PRs)

Every long run, including plain `buuk` (arms A1/A2), logs 4–6 tracebacks
`sqlite3.OperationalError: database is locked` from
`full_simulation_invocation_lease.heartbeat → renew_invocation_lease →
BEGIN IMMEDIATE` while a long writer transaction holds the lock. The task
continues and the history is identical, but a heartbeat that cannot renew
during a long Save is a latent lease-expiry risk on slower machines. Reported
here, not changed.

## 6. For the Generation II agent: gains not reachable in the current architecture

Measured on the combination above (1,760 s W16 pass):

1. **Strict re-decode of an unchanged 211 MB checkpoint in every request**
   (≈ 16 decodes, 8.7–16 s each, ≈ 15 % of the pass). Correctness depends on
   each request owning a private mutable model graph (49/129 reachable types
   are not deeply immutable), so reuse costs a 4.4 s deepcopy and
   0.35–0.8 GiB resident per entry. An immutable, structurally shared history
   (decode once per digest, share read-only) removes both.
2. **Cold lineage validation** (≈ 175–185 s twice per pass: review Preview and
   restart Inspect). Two full competition replays (55 s), proving every
   ancestor's text canonical twice for bounded memory (34 s), physical digests
   (14 s). An authenticated append-only ledger with incremental proofs (cf.
   #2031) would validate only the appended suffix.
3. **Save** (6 × 53–60 s): live decode again (16 s), v2 encoding (6.5 s),
   origin/dependency proofs (≈ 20 s), all over the complete history.

None of these is a duplicate of a cheaper existing check that could be
dropped without weakening a contract; each repeats necessary work only because
the representation cannot be shared or verified incrementally.

## Reproduction

Scripts (session scratchpad, quoted in the PR): `prof_combo.py` (per-request
cProfile of review/start/Save/Inspect), `cold_ab.py` + `cold_ab.sh` (cold
ABBA), `count_enc.py`, `key_probe.py`, `cache_cost.py` (decode/copy/RSS of
the live checkpoint).
