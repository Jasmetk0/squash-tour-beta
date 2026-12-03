# Experiment 08 — round 9: cold repeated canonical proof audit (DO NOT MERGE)

Start HEAD a7e58718745d57dab49d0e2293c73bae68596500, common base
be945627247998984b065050d9f473dd9bd172cd. Batch prefetch remains rejected.
Git checkout still blocked by DNS (retried). Read actual source at starting HEAD.

## Source audit (not measured native frequency)

* repositories.py (blob 296c5051c7c38deb408a25fe0d473702ff08b5ca)
  lines 2898–2995: _prevalidate_cold_global_lineage walks metadata,
  avoids a pointless digest on an unproven cold v2 row, then proves canonical
  text oldest first including HEAD. Each historical text is released.
  Lines 3011–3064: HEAD/boundary replay, then the ordinary oldest-first
  validation reloads the payload, binds refreshed digest, validates and
  releases this row and parent. Lines 487–530: content hash calls PROOFS.prove
  again and hashes canonical envelope plus proven payload, not the physical
  payload hash alone. Lines 2625–2688 and 2786–2840: signature, owner,
  dependency, closure and sporting gates remain independently mandatory.
* native_fork_runtime_state.py (940f644cc452916cbf7cdc6c311d28913012cc0d)
  lines 157–259: may_hold_validation_proof avoids cold work; release collects
  text, binds physical digest to actual envelope, expires text and drops
  operation proof to bound memory. Lines 455–520: actual row authentication
  and StoredTextDigest, re-fetch/re-hash of reachable nodes, not a bypass.
* exact_text_digest.py (ec4b1f487c969489156f02f7910b870aa10890d7):
  exact row-text SHA is already memoized where the actual snapshot holds
  the string. Do not claim all physical SHA work is redundant.
* canonical_text.py (2320054e06c010e5a4fea9e8c0c95270ee2d0d49):
  lines 44–52, 310–402, 255–285. Operation proof identity memo and bounded
  process cache (4 references, 96 MiB) use exact string equality; scope
  keeps newest reference. Release removes operation proof of the old text.
  A second oldest-first traversal can miss the first proof. Actual frequency
  and cost depend on reference hits and layout; not established by code
  inspection alone. Proof includes layout.same and reference span hashes,
  which encode reference-specific sharing facts. A bare digest-to-proof
  reuse could incorrectly share decoded values relative to a different
  predecessor; do not implement it without examining decode_sharing and
  scope/ownership/byte identity. Do not retain all decoded history.
* The physical digest, canonical JSON property, content hash and semantic
  replay are distinct. A digest of a payload does not replace the content
  hash envelope. Do not skip any gate.

## New instrumented diagnostic

scripts/experiment_cold_repeat_probe.py wraps the real code only in an
isolated fresh process, reuses existing measure_cold_tour_read.py (copies
fixture, checks its SHA and complete expected DTO). No production source
changes. Separate counts for proof requests, actual canonical verifier
invocations, physical materialize, authenticate and release. Tracks repeated
successful canonical verifier inputs by SHA256/length and repeated materialize
keys by Run/root/chars, phase of first occurrence and repeat duration. Phases:
cold_prepass (includes HEAD/boundary replay), cold_ancestor_validation,
ordinary. No full payloads retained by probe, bounded 8192 diagnostic keys;
extra untracked inputs counted. Hash for instrumentation is NOT authority
and adds work, reported separately. Timings inclusive and nested; do not
sum them or treat instrumented HTTP as baseline performance. Failed proof
returns counted; thrown calls propagate (not counted). Single request
diagnostic; not designed for concurrent request metrics. Hook coverage
does not guarantee every possible imported alias or call path is tracked;
production execution required to verify coverage. A repeated materialize
call is not necessarily expensive; read its actual inclusive time.

## Locally executed evidence

CPython 3.13.5 Linux. py_compile and --selftest passed: mock verifier
cross-phase repeated input (5 chars), bounded overflow, failed return,
exception propagation and phase reset. Not an engine test.

Actual storage integration smoke: loaded same verified saved_v2_excerpt.py
(SHA256 42dde6d263047b8f870fb5e8a7cea76ad4a62cafcc11cffcddd21823180b441e)
and round 8 shared128 fixture (SHA256
c0ea6908ff9d9721a0f9326ed36944cfc931f6d67e5823786a411ce1b5e081e0).
In a single explicit read-only SQLite transaction with one actual
_RunView(SnapshotCache(0),RUN), intentionally walked 128 envelopes twice
using actual materialize and verified each logical SHA on both passes.
Instrumented materialize (not canonical verifier) only. First phase
128 calls / 151,016,466 chars / 116.225 ms inclusive. Second phase
128 repeated keys / same chars / 5.522 ms inclusive; key overhead 0.087 ms.
One controlled sample, not A/B, not production cold call graph: derived
pieces already available in snapshot, no realistic cache eviction or
semantic gates. Source unchanged. Shows repeated materialization itself
can be cheap; do not optimize merely because counters report repeated calls.
No native canonical verification measurement, no new speed claim.

Runner blob b2788a13e3598a5a07eff8ec2cf0742109e6afcf, SHA256
3a4b6295622e30e458239ea024f37fef64b43f37a11ccac05ffa5db3fa35a628.
Local command: python -m py_compile experiment_cold_repeat_probe.py;
python experiment_cold_repeat_probe.py --selftest.

Reproduce controlled storage smoke from complete checkout:
```sh
PYTHONPATH="$PWD/scripts:$PWD/src:$PWD" python - <<'PY'
import sqlite3,tempfile
from pathlib import Path
from experiment_cold_repeat_probe import Probe,root_key
from experiment_native_rope_prefix import load_store,fixture,RUN,sha
st=load_store(Path('src/beta_engine/infrastructure/db/saved_v2_store.py'))
with tempfile.TemporaryDirectory() as d:
    path=Path(d)/'generated.db'; fixture(st,path,0,128)
    before=sha(path.read_bytes())
    p=Probe(); st.materialize=p.wrap(st.materialize,'materialize',root_key)
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        db.execute('BEGIN')
        rows=db.execute('SELECT envelope,logical FROM revisions ORDER BY seq').fetchall()
        verified=st._RunView(st.SnapshotCache(0),RUN); fetch=st.connection_fetch(db)
        def walk():
            for env,digest in rows:
                r,n=st.parse_envelope(env,run_id=RUN)
                text=st.materialize(fetch,run_id=RUN,root=r,expected_chars=n,verified=verified)
                assert st.sha256_hex(text)==digest
        p.phase(walk,'controlled_first_pass')()
        p.phase(walk,'controlled_second_pass')()
    assert sha(path.read_bytes())==before
    assert p.report()['rows'][1]['repeat_calls']==128
    print(p.report())
PY
```

## Actual native reproduction / next decision

Use clean checkout of this Draft, Linux, dependencies installed, closed
retained before-restart.sqlite and matching FIXTURE.json from giant load runner:
```sh
python scripts/experiment_cold_repeat_probe.py --selftest
python scripts/measure_cold_tour_read.py FIXTURE.sqlite FIXTURE.json plain.json
python scripts/experiment_cold_repeat_probe.py --fixture FIXTURE.sqlite --metadata FIXTURE.json --output repeat-probe
```
Only publish JSON results; input copy made by existing runner. Need status
200 and exact expected DTO on both. Inspect canonical_verify rows (especially
cold_ancestor_validation repeat_from_cold_prepass, repeat_chars,
repeat_seconds), compare materialize and authenticate counts/durations,
check untracked count. If duplicate actual canonical verifier work is not
material, abandon hypothesis. If material, design a bounded reference-safe
proof strategy, preserving physical authentication, content hash and
semantic replay; require native A/B and corruption/fork/restore before
integration. No further generated benchmarking in lieu of native evidence.
No production runtime/CI changes.
