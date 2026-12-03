# Experiment 08 — round 3: incremental prefix proof (DO NOT MERGE)

Starting HEAD 84e56216780519c8ba23db880564803af8f1bb4f; common base
be945627247998984b065050d9f473dd9bd172cd. Checkout still fails DNS;
SQLAlchemy is installed locally, but no real repository or native fixture.
This is a new bounded hypothesis, not a repeat of the sealed DTO benchmark.

## Hypothesis

Production Saved v2 already authenticates actual nodes and caches snapshot-local
verification (saved_v2_store.py: authenticated_nodes, SnapshotCache,
stored_text_sha256). Persisting validated logical work rather than a whole
response tied to the entire DB may survive an append-only Save.
A trusted HMAC manifest binds exact ordered historical revision descriptors
and context/build. On a new immutable backup, authenticate the manifest,
require exact prefix equality, re-hash every distinct reachable node from
actual bytes in one read transaction, fully hash and decode every new revision
and always the current head. Only publish a refreshed proof after the read and
source stability check. Both A and B share unique-node authentication, so
the comparison isolates logical hash/JSON work. No changes to runtime, Save,
schema, CI or other branches.

This is a synthetic two-child flat schema, not the production Saved v2 DAG,
sporting validator or native HTTP route. The real engine must additionally
prove ownership, transitive dependencies, semantic replay and effective
configuration, external inputs, code/version and fork-origin binding. Proof
issuer/key must be trusted; a valid old backup plus old proof can be replayed.
A trusted generation/head would be required for rollback protection.
The diagnostic HTTP response is sent before the outer second file digest
check, safe only under the stated stable, closed immutable backup precondition.
No concurrent writers; no live-DB use. Proof uses fsync + replace, not directory
fsync/transactional publication; no durability guarantee across a crash.
All distinct node bytes are retained in a dict, not bounded like production.
A bad or absent proof should fall back to existing full validation in a future
integration, not weaken authoritative checks. No sporting rule changes.

## Executed locally

CPython 3.13.5 Linux x86_64, same sandbox and deterministic fixture as round 1.
Fixture SHA256 2cb338145c7733a6e5f9e126d17b0c415848497cf82db7e5a94670088dd2f456.
Fixture 120 revisions, shared 1 MiB value, unique 128 KiB value per revision.
Prepare once, then independent disposable copies appended to 121, 125, 133
revisions. Proof refreshed from the previous validated prefix (120 -> 121
-> 125 -> 133). Each group three alternating A/B fresh processes, same file
and prior proof for all B repeats; warm OS filesystem cache.
Actual SQLite append/commit generates fixtures outside the timing; this is
NOT a measurement of production Save. Full operation wall includes two whole
file SHA scans and B proof publication; HTTP excludes these, process wall
includes interpreter startup. Preparation initial 120 revisions:
HTTP .365739 s, CPU .391000 s, operation .393406 s, process 1.299003 s,
peak RSS 124452 KiB.

| Revisions / append | HTTP A / B s | CPU A / B s | Operation A / B s | Process A / B s | Peak RSS A / B KiB |
|---|---|---|---|---|---|
| 121 / +1 | .336507 / .035826 | .356970 / .058839 | .360862 / .061621 | 1.001511 / .713629 | 124336 / 122472 |
| 125 / +4 | .348325 / .058650 | .373952 / .084288 | .373832 / .085730 | 1.012871 / .736908 | 124320 / 123664 |
| 133 / +8 | .347741 / .062531 | .381302 / .087348 | .382438 / .090896 | 1.063311 / .747741 | 125476 / 124316 |

| Revisions | Fully materialized A / B | Physical bytes hashed A = B | Logical bytes A / B |
|---|---|---:|---|
| 121 | 121 / 1 | 16908785 | 142738508 / 1179658 |
| 125 | 125 / 4 | 17433093 | 147457140 / 4718632 |
| 133 | 133 / 8 | 18481709 | 156894404 / 9437264 |

HTTP 9.39x, 5.94x, 5.56x respectively; whole process 1.40x, 1.37x, 1.42x.
Sum of median process times for three subsequent different snapshots
A 3.078 s vs B 2.198 s (28.6% lower), excluding first proof. Including initial
B proof creation 1.299 s gives 3.497 s, greater than A 3.078 s if A never
needed the initial read. Fair comparison including initial A read has not
been measured in this round; do not infer payback over actual Save sequence.
Final proof 27992 bytes (linear in revision count). All six responses in
each group byte-hash identical; initial prepare hash matches round 1.
Six negative HTTP tests all returned 409: changed old node, missing historical
node, changed old revision descriptor, truncated history relative to proof,
invalid new logical digest and altered proof MAC. Original fixture SHA
unchanged. Both new scripts compiled. These are synthetic integrity tests.

Raw samples: revision count, mode, HTTP s, operation s, process s, CPU s, RSS KiB:
```
121 A .340795 .367319 1.073050 .364844 124336
121 B .055431 .081882 .763014 .081409 122472
121 B .035826 .061621 .713629 .058839 122512
121 A .336507 .360862 1.001511 .356970 124328
121 A .294071 .319077 .962803 .317054 124372
121 B .035080 .060216 .698761 .058223 122388
125 A .348325 .373832 1.029850 .373952 124320
125 B .042488 .072823 .701502 .072086 123680
125 B .062258 .089821 .747009 .089994 123664
125 A .291884 .317511 .971426 .317759 124324
125 A .370912 .400979 1.012871 .396450 124236
125 B .058650 .085730 .736908 .084288 123664
133 A .370256 .397750 1.042363 .396704 125476
133 B .059973 .089328 .747741 .086924 124688
133 B .062531 .090896 .712011 .087348 124316
133 A .347741 .382438 1.136148 .381302 125460
133 A .330001 .358726 1.063311 .358654 125480
133 B .095102 .124680 .923429 .124629 124172
```

## Reproduce

From repository root, Linux/Python >=3.11, new private directory:
```sh
repo="$PWD"
tmp="$(mktemp -d)"
chmod 700 "$tmp"
python "$repo/scripts/experiment_cold_sealed_projection.py" fixture "$tmp/fixture.db" "$tmp/unused" "$tmp/unused-key" --build synthetic-v1
python "$repo/scripts/experiment_incremental_prefix_bench.py" "$tmp/fixture.db" "$tmp/results"
```
Git blobs of executed scripts: 3015ba82656321a6328abb53eac658100755366f
and 2289e2f0186ab7bd721b74c6abb23bd6e1c75b07. Raw JSON in results/results.json
on the local runner, do not publish keys or DBs.

## Decision and next step

Prefix approach avoids re-preparing a full DTO after every append in this
limited model. It is not a native speedup measurement. Next: isolate the real
Saved v2 rope primitives (saved_v2_store.py) against a generated native-format
DAG with actual Encoder/materialize/authenticated_nodes, including transitive
old/middle node corruption and snapshot-scoped reauthentication. Compare
against existing optimized storage algorithm, not flat synthetic schema.
Native semantic replay and round-2 actual fixture matrix remain necessary.
Do not modify live runtime or declare merge readiness.
