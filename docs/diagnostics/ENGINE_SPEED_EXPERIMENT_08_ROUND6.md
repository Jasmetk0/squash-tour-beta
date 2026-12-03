# Experiment 08 — round 6: pressure-aware multi-root prefetch (DO NOT MERGE)

Start HEAD 715c1a5ad9d32db650ff88276fb3dddc6ef783c5; common base
be945627247998984b065050d9f473dd9bd172cd. Same actual storage primitives
excerpt as rounds 4–5, SHA256
42dde6d263047b8f870fb5e8a7cea76ad4a62cafcc11cffcddd21823180b441e.
New prototype: prior fixed prefetch + preflight length of UTF-8 body bytes
per chunk, max 4 MiB fetched body bytes per admitted prefetch chunk, conservative
3x byte charge against 75% of the existing snapshot node budget, 4096 unique
pending-child cap, skip prefetch entirely below 8 MiB cache budget. Use existing
BODIES parsed_if_identical/remember in both variants, unlike round 5. All
materializations and actual logical SHA256 checks unchanged. Once any
prefetch limit is hit, stop prefetch for the remainder of the read and use
ordinary per-root materialization; authenticated entries already admitted to
the same read snapshot remain available. No persisted proof, key, Save
preparation, or production changes.

The size query is extra SQL work, counted separately; size is only a scheduling
hint, never authority. Actual body verification is still required. UTF-8
byte cap is for fetched body values, not total Python or SQLite allocation.
3x is a conservative admission estimate for this node format, not a measured
RSS bound. Prefetch holds temporary batch data and the ordinary path can still
allocate according to existing limits. No production guard lifecycle exercised;
read-only explicit transaction, closed generated fixture, no live DB.

## Execution

Linux, CPython 3.13.5. Generated 128-revision shared DAG from round 5,
18,067,456 bytes, SHA256
d1cc9ea54562d353058f9db8b59bd501ce371adeea4d06c086a03e1c4962a682.
Same malformed unreachable rows included in same and foreign Run.
Three alternating fresh process A/B pairs for each of three budgets,
warm OS cache. Fixed window 64 roots, 32 digests per preflight chunk.
First command hit execution time limit in negative controls, no results
claimed from that incomplete run. Added intermediate samples.json and
negative-progress.json checkpoint writes and reran entire matrix in a new
directory. All final results below from completed second run.

| Budget | Mode | HTTP ms | CPU ms | Process s | Peak RSS KiB | Body fetch SQL | Size SQL | Total node SQL | Fetched chars |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 128 MiB | A | 270.293 | 270.566 | .959825 | 143260 | 385 | 0 | 385 | 17867133 |
| 128 MiB | B | 163.138 | 162.395 | .853787 | 141340 | 77 | 14 | 91 | 17867133 |
| 8 MiB | A | 165.506 | 166.194 | .987175 | 143244 | 385 | 0 | 385 | 17867133 |
| 8 MiB | B | 183.667 | 184.316 | .920067 | 143376 | 262 | 6 | 268 | 17867133 |
| 2 MiB | A | 182.868 | 182.947 | .992741 | 143244 | 385 | 0 | 385 | 17867133 |
| 2 MiB | B | 145.684 | 146.982 | .879074 | 143252 | 385 | 0 | 385 | 17867133 |

Medians. Total node SQL = body + size queries, excludes common descriptor
queries. 128 MiB HTTP -39.65%, CPU -39.98%, node SQL -76.36%, RSS -1.34%;
8 MiB HTTP +10.97%, CPU +10.90%, node SQL -30.39%, RSS +0.09%.
2 MiB exactly same body fetch count, bytes and cache charge, no size queries,
no prefetch. Apparent timing difference at 2 MiB is noise, not an optimization.
All six variants materialized all 128 revisions; fetched 421 nodes and
17,867,133 chars in each run, no extra body bytes on this fixture. Size query
internal SQLite page work not included in fetched_chars. Normal B max admitted
chunk 4,064,865 bytes, 8 MiB B max 5,280 bytes. Both stop prefetch once; normal
B also aborts because of conservative cap (not an optimal adaptive splitter).
2 MiB B bypasses from start. Cache charges (A/B identical per budget):
17,974,041 / 8,388,571 / 2,097,096. All remain within existing accounting.
Equal BODIES policy makes RSS more comparable than round 5, not a guarantee.
Shared host noise substantial (128 MiB A HTTP 158–291 ms; three pairs only).

All 18 full diagnostic head-text HTTP bodies match SHA256
f5dbe0775a769c7a22bbaf3d3e77cf3897dc5ba7b94abc58f796f97982b4df4e.
30/30 negative HTTP controls 409 (changed, missing, foreign historical leaf,
bad new logical digest, bad envelope size, each A/B and all three budgets).
Unreachable malformed nodes still ignored. Source SHA unchanged. Script
compiled, exact Git blob of measured runner
7b9ed9f2692edc406fe334541c75c15948391e15,
SHA256 a43326de0b60d444a06b08efd546d52ffad7f2e264963a0b4f9402a7cf338bf9.

Raw samples: budget MiB, mode, HTTP s, CPU s, process s, RSS KiB.
```
128 A .290844 .287900 1.216255 143260
128 B .163138 .160755 .853787 141328
128 B .204618 .202845 .845627 141340
128 A .270293 .270566 .959825 143220
128 A .158081 .157691 .848741 143260
128 B .162815 .162395 .878734 141340
8 A .184933 .183537 .987175 143244
8 B .243853 .244676 .920067 143376
8 B .183667 .184316 .839541 143376
8 A .165506 .166194 .930657 143248
8 A .152647 .153376 .988703 143244
8 B .176055 .176743 .952651 143376
2 A .182868 .182947 1.030933 143264
2 B .145564 .146982 .879074 143252
2 B .164365 .164359 .917833 143252
2 A .160124 .157654 .830909 143244
2 A .245236 .246067 .992741 143244
2 B .145684 .146225 .793351 143244
```

## Reproduce

From repository root, Linux with project test dependencies:
```sh
tmp="$(mktemp -d)"
python scripts/experiment_rope_adaptive.py matrix --output "$tmp/round6"
```
Measured local command in private temp dir with verified round 4 excerpt:
```sh
python -m py_compile experiment_rope_adaptive.py
python experiment_rope_adaptive.py matrix --store saved_v2_excerpt.py --output result6b
```
results.json contains complete samples; samples.json and negative-progress.json
are intermediate checkpoints. Full production module not locally loaded;
checkout still unavailable; not actual Tour Inspect, Encoder, native Save,
or sporting semantic validation.

## Decision and next step

Partial improvement: low-budget bypass removes redundant data/SQL from round 5
and body prefetch is now byte bounded, but 8 MiB retains a measured timing
regression and even normal-budget B aborts early. Do not integrate.
Window size and low-sharing DAG layout matrix not completed this round;
fixed 64-root window only. Next independent step: dynamically split oversized
frontier chunks rather than abort, bypass based on available headroom and
measured work, evaluate 16/32/64-root windows and a low-sharing DAG, require
no CPU/HTTP regression across a reproducible pressure matrix. If cost of
preflight dominates, reject eager size SQL and consider a bounded streaming
fetch approach; no extrapolation to production. Native fixture and real
semantic replay remain required. No runtime, shared CI, or other branches changed.
