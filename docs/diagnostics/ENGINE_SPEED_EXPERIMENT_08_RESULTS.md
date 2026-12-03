# Experiment 08 — sealed immutable snapshot projection (DO NOT MERGE)

## Hypothesis and scope

The real cold path authenticates every reachable Saved revision, materializes
logical v2 texts and performs semantic validation. See
`saved_v2_store.py` (materialize, authenticated_nodes, stored_text_sha256,
SnapshotCache) and `tests/api/test_saved_v2_bounded_cold_lineage.py`.
Skipping oldest/middle ancestors is invalid. The current snapshot-local cache
is not a persistent proof. Master §§7, 8, 17.4, 31.18, 35.6 require isolation,
atomic explicit Save, deterministic history and fail-closed lineage validation.

Alternative: on a previously fully validated **immutable standalone SQLite
backup**, seal the exact HTTP response with HMAC-SHA256 using an external trusted
key. Bind to whole-file SHA-256, route, build and backend. On restart, rehash
actual source bytes and verify MAC before serving the identical response.
This replaces repeated semantic work with a linear physical-byte scan; it moves
full validation to preparation, does not remove it. No change to production
storage, runtime, Save, rules, CI or normal branches. No live-DB fast path.

The protection is conditional on a stable externally immutable backup, trusted
producer, key, build and configuration. It rejects SQLite sidecars and detects
ordinary file changes during hashing. It is not a defense against a compromised
producer/key, adversarial concurrent file mutation, replay of an old valid
backup, or changed external configuration. Production use would require
transactionally bound snapshot/epoch and build/config/dependency identity,
authentication/authorization, atomic publication and invalidation on mutation,
and safe fallback to existing full verification. Never install this loopback
diagnostic server as the live Admin endpoint.

## Measurements — limited synthetic A/B, not production

Base repository commit be945627247998984b065050d9f473dd9bd172cd.
Working starting head 9ebd37d2698d30c42736503ce054cdbeb4578c1e.
Synthetic prototype SHA256 931d1b9bc9465db3b333fea2c296a012f9ef0c0bd75265d40f3c77ed8c0bae7f.
Linux 6.18.64 x86_64, CPython 3.13.5, AMD EPYC 9V74, shared local sandbox.
Fresh interpreter and loopback HTTP for each of five alternating A/B pairs;
OS filesystem cache not flushed. Deterministic fixture (no random sporting seed):
120 revisions; 1 MiB shared JSON value + 120 unique 128 KiB JSON values.
Each synthetic baseline walks all 120 parent links, hashes 240 node reads
and 120 logical texts, parses 120 JSON payloads (~135 MiB logical).
Candidate reads/hashes 16,900,096 source bytes plus authenticates and decodes
1,573,193-byte sidecar; no SQLite open or semantic replay on fast read.
Fixture SHA256 2cb338145c7733a6e5f9e126d17b0c415848497cf82db7e5a94670088dd2f456.
No claim of production v2 algorithm equivalence: the synthetic baseline does
not implement its shared-node caches or sporting validators.

| Mode | N | HTTP s median | operation wall s | process wall s | CPU s | peak RSS KiB |
|---|---:|---:|---:|---:|---:|---:|
| Synthetic baseline | 5 | 0.390702 | 0.391302 | 1.093426 | 0.391556 | 110064 |
| Sealed projection | 5 | 0.040826 | 0.041840 | 0.832129 | 0.041394 | 105240 |
| Prepare (full read + 2 scans + seal) | 1 | 0.418537 | 0.470580 | 1.247685 | 0.470617 | 110068 |

HTTP 9.57x faster (-89.55%); CPU 9.46x faster; full interpreter process wall
1.31x faster; peak RSS -4.38%. First prepare + projected operation = 0.51242 s
vs 0.39130 s for one unprepared baseline, so a one-off first read loses.
Prepare plus two projected operation times ~0.55426 s vs ~0.78260 s
for two baseline reads (rough break-even ignoring later source mutations).
Process wall includes interpreter overhead; do not extrapolate to production.

Raw samples (mode, operation wall s, HTTP s, CPU s, process wall s, RSS KiB):
```
prepare 0.470580 0.418537 0.470617 1.247685 110068
A 0.394234 0.393479 0.395449 1.050575 110056
B 0.039930 0.038978 0.041394 0.756074 105236
A 0.380145 0.379419 0.381215 1.187827 110048
B 0.044212 0.043511 0.042870 0.922484 105240
A 0.391302 0.390702 0.391556 1.093426 110064
B 0.052326 0.051558 0.050684 0.865196 105244
A 0.383915 0.383274 0.384604 1.049180 110064
B 0.029502 0.028838 0.026734 0.832129 105240
A 0.403898 0.402871 0.400108 1.137916 110188
B 0.041840 0.040826 0.038476 0.743190 105236
```

All eleven successful responses have exactly 1,179,691 bytes and the same
SHA256 b8198cb62b8a0b5d6d91e18ac586cc27949a282616f48606dfcf034c79c918c2.
Four negative HTTP tests passed: actual old-only node changed in a disposable
SQLite copy rejected by A and B; sidecar byte change rejected by B;
build mismatch rejected by B. All returned 409. Initial negative fixture
construction using SQLite concatenation changed the BLOB type; corrected to
write actual altered bytes and reran all measurements and tests. Both Python
files compile. This tests old-node corruption in a simplified schema, not
production semantic correctness or a restore/fork round-trip.

## Reproduction

Linux/Python >=3.11. Use a fresh private temporary directory (runner writes
fixture.db, key, projection, damaged.db, results.json in CWD; do not run in
a directory containing real data). From repository root:
```sh
repo="$PWD"
tmp="$(mktemp -d)"
chmod 700 "$tmp"
cp "$repo/scripts/experiment_cold_sealed_projection.py" "$tmp/"
cp "$repo/scripts/experiment_cold_sealed_projection_bench.py" "$tmp/run_bench.py"
(cd "$tmp" && python run_bench.py)
```

Production adapter is intentionally **unexecuted** here: local environment
cannot resolve github.com and has no checkout or retained native fixture.
On a complete checkout with installed dependencies and a trusted immutable
native backup, use the same script under `scripts/`, mode baseline/prepare/
projected, `--backend production --build "$(git rev-parse HEAD)"`; supply
the same absolute snapshot, sidecar and private key file (>=32 random bytes)
to each fresh process. Production baseline/prepare uses the existing real
ApiServer on a disposable copy and the same calendar-tour GET as
`measure_cold_tour_read.py`. Compare with independently retained expected
inspection from fixture metadata; repeat and record production CPU/RSS and
all setup/copy costs. Adapter requires clean committed src/tests, Linux resource
module, fixed route run/branch. It is not yet a production integration test.
A snapshot hash mismatch must reject, not silently use the old projection.

## Decision

Keep Draft. Promising only as a **bounded architecture probe** for repeatedly
opening a prevalidated immutable backup. Do not claim a native Tour Inspect
speedup, no-save overhead improvement or production acceptance. The critical
next evidence is real retained W15/W16/W61 fixture A/B, native old/middle
corruption, exact DTO vs expected, fork/restore/restart, WAL/concurrency and
proof lifecycle including prep after each Save. If repeated immutable snapshot
opens are not the real workload, this design may be a net regression.
