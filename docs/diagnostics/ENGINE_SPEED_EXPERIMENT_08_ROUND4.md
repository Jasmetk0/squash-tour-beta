# Experiment 08 — round 4: actual rope primitives, generated DAG (DO NOT MERGE)

Starting head 8fe199d8100d415dcdb0f67b1d1a3d9306a49768; common base
be945627247998984b065050d9f473dd9bd172cd. The full checkout remains unavailable.
Retrieved actual saved_v2_store.py through the GitHub connector, blob
414d35cb8a7d80f6b8dbea2a726c4dd992fa86ca. The locally loaded excerpt
saved_v2_excerpt.py (SHA256 42dde6d263047b8f870fb5e8a7cea76ad4a62cafcc11cffcddd21823180b441e)
uses manually copied constants/imports and these exact source sections, verified
by independently comparing trimmed ASCII SHA1 and length locally and remotely:

| Section | Length | SHA1 |
|---|---:|---|
| class SavedV2IntegrityError through connection_fetch (before index header) | 13807 | 5b197c59fff44d26fc38d7cfe9dff9478d808eb8 |
| SnapshotCache methods/slots (before GUARD_TRIGGERS) | 1401 | c0539ce5c97f6e8fd4384a4b762f00c2257418b2 |
| _RunView and _DerivedView (before run_is_v2) | 849 | aaa01e580f32234023485ea0291edfc77892b7bf |

No substitution for materialize, authenticated_nodes, node_body, parse_node,
envelope, connection_fetch, VerifiedBodies or the cache methods. The excerpt
does not include the full module, SQLAlchemy hooks, Encoder, transaction guard
installation, logical digest index, or the real API. Both A and B explicitly
construct a bounded production SnapshotCache + _RunView inside the same
read-only SQLite transaction. These are storage primitive tests, NOT an
actual native Tour Inspect comparison. The DAG is generated manually with
the actual node_body writer, rather than via Encoder; it is not a native
sporting fixture.

A materializes and hashes every exact logical text; B authenticates every
reachable node for previously verified exact envelope/descriptor prefix
and materializes and hashes only new rows and HEAD. HMAC proof binds context,
Run and source module SHA256. Proof is published after successful read.
This is a diagnostic head-text HTTP server, not the native response DTO.
No production writes or workflow changes. Trusted issuer, stable closed
backup, no writers, and same code/config are preconditions. Proof binding
does not yet include all code/config/external dependencies or freshness
generation; rollback of old valid snapshot/proof and compromised key are
not covered. Real semantic verification, forks/restores, guard lifecycle,
crash durability and concurrency remain unproven.

## Measured locally

Python 3.13.5 Linux 6.18.64 x86_64, shared local sandbox, OS cache not flushed.
Initial 120 revisions, final 128; shared ~1 MiB nested DAG (32 leaves, 4
groups, shared root), each revision has 128 KiB unique leaf, parent and root.
Fixture created outside timing. Final DB 18,067,456 bytes, SHA256
244af7096117260c8fd9c15fa253c1071e1a8ef27519a8854efa02706629c7fd.
One initial A and prepare, three alternating fresh-process pairs on 128 rows.
Full process wall includes imports and startup; operation wall includes proof
write for B; first HTTP does not. No actual Save cost measured.

| Metric (median) | A | B |
|---|---:|---:|
| HTTP s | .162193 | .076027 |
| Operation wall s | .162891 | .078533 |
| CPU s | .162028 | .076244 |
| Process wall s | .928861 | .780791 |
| RSS KiB | 143260 | 140452 |
| fetch calls | 385 | 385 |
| fetched nodes | 421 | 421 |
| fetched chars | 17867133 | 17867133 |
| materialized revisions | 128 | 8 |
| logical chars hashed | 151016466 | 9438536 |

HTTP 2.13x (-53.13%), process wall -15.94%, peak RSS -1.96%.
A substantially smaller speedup than the flat synthetic JSON model: the real
storage baseline already reuses authenticated parsed nodes and derived
flattened pieces. No reduction in actual source fetch work. Proof 32,353 bytes.
Initial A operation .271591 s / CPU .271377 s / process 1.282445 s / RSS
140452 KiB; initial prepare .170051 / .169861 / .877266 / 140568. Initial
HTTP .270481 vs .167279. Both fully materialized 120 rows. One sample each
with noisy shared host scheduling; do NOT infer negative proof-creation
overhead or a robust break-even from these samples.

Raw samples: mode, HTTP s, operation s, CPU s, process s, RSS KiB:
```
A .213250 .214072 .212463 .944373 143256
B .185247 .188427 .188223 1.120317 140436
B .073015 .075389 .074489 .758667 140572
A .154586 .155285 .152058 .928861 143260
A .162193 .162891 .162028 .878455 143260
B .076027 .078533 .076244 .780791 140452
```

All six final HTTP head-text responses have SHA256
f5dbe0775a769c7a22bbaf3d3e77cf3897dc5ba7b94abc58f796f97982b4df4e.
Initial A/prepare hash 4dcc824f5abf6673820f1eb722b523141df99996d21b58dcd1774773cfa9f86c.
All eleven HTTP negative tests returned 409: changed, missing and foreign-Run
historical transitive leaf (not an envelope root), changed old descriptor,
invalid new digest in both A/B; altered MAC in B. Final fixture SHA unchanged.
The script compiled. Runner SHA256
6eb899f1f15f0d3b8d921b0824f6e48d61aa26fcf85e011d3c7fc4595333a105;
Git blob 00f0a6ac33623ddfe5aba40c60e5d8086ed2d15b.

## Reproduction on a complete checkout

Linux/Python >=3.11 with project dependencies. In repository root:
```sh
tmp="$(mktemp -d)"
chmod 700 "$tmp"
python scripts/experiment_native_rope_prefix.py matrix --output "$tmp/rope"
```
The default loads the actual complete saved_v2_store.py by file path.
Local measured command (with the verified excerpt in private temp dir):
```sh
python experiment_native_rope_prefix.py matrix --store saved_v2_excerpt.py --output result4
```
On complete checkout the source module differs from local excerpt in identity
and import overhead, so exact timing is not claimed transferable.
The script generates both fixtures and never touches an existing Run.
Only publish results.json, not key, DB or proof.

## Decision and next step

The old-prefix idea still reduces materialization at storage level with a
much stronger baseline. It does not show production Tour or Save acceleration.
A new hypothesis suggested by identical 385 fetch calls: batch authentication
of the union of reachable roots within a single snapshot, without any
persistent trust, while respecting the production memory budget. Compare
against existing optimized per-root reads using the same actual primitives
and generated DAG, including transitive missing/corrupt nodes and unrelated
Run exclusion. This removes the external-key trust risk if viable.
Do not repeat the same synthetic HTTP benchmark. Actual native semantic replay
and the round-2 actual fixture matrix remain necessary before integration.
