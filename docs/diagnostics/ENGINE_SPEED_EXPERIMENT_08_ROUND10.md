# Experiment 08 — round 10: actual retained Saved v2 fixture acquired

DO NOT MERGE. Start HEAD 2ef6eb3452f32e887823b09f7ea5c0486fd9c207,
common base be945627247998984b065050d9f473dd9bd172cd.

## Remove the fixture blocker

GitHub artifact download successfully materializes ZIP files in the local
environment. Run 46076041064, artifact 15245414522
(giant-nov27-snapshots-x64-2-seq-46076041064, 149394100 compressed bytes),
downloaded SHA256
00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60.
Contains actual after-W09/W12/W15 SQLite files and manifest.jsonl, plus
partial backup sidecars (not needed; do not extract them).

| Snapshot | Players | Revisions | DB bytes | Manifest SHA256 |
|---|---:|---:|---:|---|
| after-W09 | 1020 | 53 | 287657984 | 917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977 |
| after-W12 | 1020 | 76 | 424906752 | 08442ef033da0df1571c80a35f32f145460fea03cfddcfa74f851d17c4dde9ee |
| after-W15 | 1040 | 95 | 532959232 | 3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304 |

W09 extracted and verified against manifest SHA and size. W12/W15 archive
entries and manifest inspected, not yet extracted/individually hashed.
No full expected_inspection DTO is present in this archive. Complete
checkout is still blocked by DNS and the connector exposes individual
source files, not a local repository archive/command execution facility.
Local Python dependencies are present; cgroup memory cap 4 GiB.
Full native Tour cold read may exceed that cap, so do not claim readiness
to run W15 full HTTP locally. A connected checkout and sufficient RAM
remain required.

Also inspected actual prior W15 instrumented run 46910173936 artifact
15624074753, ZIP SHA256
1de69dfc5afa00007a25304856dda3ff70c78ba094c07377124b34d0c6cee5d3.
No DB, only measurement files. A1-result.json baseline common base
be945627247998984b065050d9f473dd9bd172cd, src_dirty=true due instrumentation,
input W15 manifest SHA matches above. First-after-restart HTTP 200:
144.742 s wall, 143.911 s CPU, peak RSS 5401.9 MiB, 9,800,153 response bytes.
This is PRIOR measured production-path evidence, not this experiment's A/B.
Do not compare its timing directly with the isolated storage pass below.

## Respect existing negative evidence

PR #1967 (head 6dd8032faccbeaafe0cabf4b9dffba562459d6f0) explicitly investigated
canonical prewarm handoff. Prior W15 189 canonical verifications / 17.809 s
CPU; guarded W09 A 60.944 s / 3.208 GiB, bounded B stopped at 5.520 GiB after
nine full-parent evictions, no HTTP result. Unbounded B also stopped.
Technical lead decision 2026-12-01: no further experiments on those
rejected hypotheses pending coordination with #1875. Therefore do NOT
implement detached full canonical layout retention or repeat that proposed
handoff. Round 9 probe is diagnostic only; not a new layout-proof candidate.
Batch prefetch from rounds 5–8 also remains rejected.

## Actual retained-data storage measurement, executed locally

New script experiment_retained_rope_read.py; no production edits. It
requires matching manifest, standalone immutable backup with no sidecars,
single branch, contiguous reachable history matching revision count and
head; verifies actual node bodies and size via production materialize
primitives, hashes exact materialized text on every row, compares aggregate
ordered digest list on both passes. Deliberately repeats full text hashing
in both passes to quantify its cost, NOT claiming engine necessarily
performs this redundant work (existing exact_text_digest memo).
Same verified excerpt of saved_v2_store.py as rounds 4–9, SHA256
42dde6d263047b8f870fb5e8a7cea76ad4a62cafcc11cffcddd21823180b441e.
Explicit read-only immutable connection, same actual bounded SnapshotCache
and _RunView for both passes. No persistent trust. First schema inspection
opened SQLite read-only without immutable and created zero-byte WAL and
SHM files in that disposable extraction; runner correctly refused that
path. Re-extracted W09 alone into new private directory and measured on
that verified standalone file. No writes to original archive or database.
CPython 3.13.5 Linux; one controlled sample, no OS cache flush.

W09: 53 actual Saved revisions; 8,520 actual node rows, 60,146,027
node-body characters fetched in first pass; 3,025,708,461 logical
characters per pass, HEAD 122,529,003 characters. This is native
Saved v2 history, not generated DAG.

| Metric | First pass | Second pass, same snapshot |
|---|---:|---:|
| Wall seconds | 4.105003 | 4.022101 |
| CPU seconds | 4.100588 | 4.017842 |
| Materialize seconds | 1.240192 | 1.010212 |
| Exact logical SHA seconds | 2.809374 | 2.954908 |
| Node fetch calls | 494 | 0 |
| Fetched nodes | 8520 | 0 |
| Fetched chars | 60146027 | 0 |
| Cache charge | 85815681 | 85815681 |
| Peak RSS KiB (cumulative) | 488480 | 488604 |

Both ordered list digests equal
5fbff572594de3facc1dd1eff5803220c02ef220e75d0277596bdfb03c5a0965.
Manifest SHA before and after identical. Cache charge below budget.
Compilation passed. Runner Git blob f1f575e0dd6196643353b7f2c9e8b57376a2613f;
SHA256 6b5bc8eabbb2db72991c50d48843c4d1e6100879b760fbf102401280449257db.

Unlike round 9 generated example, same-snapshot repeat on this large
history still costs about 4 s with full hash. Existing node cache already
eliminates all second-pass fetch calls. The ~3 s logical SHA is deliberately
forced by this diagnostic; not proven redundant in actual production.
No A/B optimization or HTTP comparison, no content-hash envelope
verification, canonical proof, sporting replay, SQLAlchemy hooks/guards
or negative tests added. Aggregate digest equality is not full DTO or
semantic equivalence. First-pass timings exclude fixture hashing and import.
No production speedup claimed.

## Reproduce / next step

Retrieve artifact 15245414522 from run 46076041064. With authorized
GitHub CLI and checkout of this Draft, Linux/Python >=3.11:
```sh
tmp="$(mktemp -d)"
gh api repos/Jasmetk0/squash-tour-beta/actions/artifacts/15245414522/zip > "$tmp/input.zip"
unzip -j "$tmp/input.zip" after-W09.sqlite manifest.jsonl -d "$tmp"
python scripts/experiment_retained_rope_read.py "$tmp/after-W09.sqlite" "$tmp/manifest.jsonl" "$tmp/W09-result.json"
```
Locally measured command: python experiment_retained_rope_read.py
verified/after-W09.sqlite manifest.jsonl W09-result.json
--store ../round8/saved_v2_excerpt.py.
Keep real DB and ZIP private; publish measurement JSON only.

Next: actual checkout on sufficiently provisioned runner. Use known
immutable snapshot and generate baseline expected DTO from common base
on disposable copy, confirm repeated plain read equality, then use
round 2 native projection matrix or round 9 diagnostic only if it answers
a distinct question not rejected in #1967. For future storage work, inspect
existing digest memo use before assuming redundant work in real app. Do
not re-run same synthetic or canonical layout handoff experiments.
No modification to any other branch, PR, workflow or production runtime.
