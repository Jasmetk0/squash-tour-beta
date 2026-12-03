# Experiment 08 — round 7: split chunks and sharing sensitivity (DO NOT MERGE)

Start HEAD 6cafd053405b931d4abbb9313d88ab8354bc4111, common baseline
be945627247998984b065050d9f473dd9bd172cd. Same locally verified source
excerpt as rounds 4–6 (SHA256
42dde6d263047b8f870fb5e8a7cea76ad4a62cafcc11cffcddd21823180b441e).
A uses original per-root storage materialization. B uses the round 6 size
preflight, 4 MiB body cap, estimated threefold charge, 75% cache headroom,
4096 frontier cap, identical BODIES policy. Instead of aborting an oversized
32-digest chunk, split into the largest fitting prefix and recompute
headroom after admission, using already queried sizes. If no single next
body fits, stop prefetch and use existing materialization. Bypass entirely
below 16 MiB budget (a conservative policy choice, not proven optimal).
All logical SHA256 checks and materializations remain unchanged. No
persisted proof, no key, no Save preparation. Only a read-only transaction.

## Execution

Both matrices completed in separate local invocations. 128 generated
revisions per layout: shared DAG from round 4 (no additional unreachable
corrupt nodes in this round); low-sharing DAG has eight unique 16 KiB
leaf values and a root per revision, no shared nodes. 3 budgets (128/32/8
MiB), 4 windows (0 baseline, 16, 32, 64), two fresh processes per cell,
forward and reverse order, warm OS cache. 48 successful read processes,
16 negative controls. Small sample and shared host: descriptive results
only, no significance claim. The 8 MiB variant executes no prefetch;
differences there measure noise, not optimization. No checkout or real
sporting fixture; real node_body/materialize/parse/cache functions in excerpt,
not real Tour DTO, Encoder, native Save or guarded connection lifecycle.

| Layout | Budget MiB | Window | HTTP ms | CPU ms | Process s | RSS KiB | Node SQL incl size | Splits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| shared | 128 | 0 | 217.74 | 218.34 | 1.036 | 143306 | 385 | 0 |
| shared | 128 | 16 | 158.04 | 157.34 | .808 | 139408 | 50 | 0 |
| shared | 128 | 32 | 227.41 | 225.11 | .894 | 139466 | 33 | 3 |
| shared | 128 | 64 | 178.24 | 178.85 | .841 | 139540 | 32 | 2 |
| shared | 32 | 0 | 171.84 | 172.71 | .893 | 143248 | 385 | 0 |
| shared | 32 | 16 | 152.09 | 151.48 | .796 | 139402 | 50 | 0 |
| shared | 32 | 32 | 189.05 | 187.83 | .895 | 139468 | 33 | 3 |
| shared | 32 | 64 | 159.53 | 159.04 | .868 | 139532 | 32 | 2 |
| shared | 8 | 0 | 155.47 | 156.34 | .820 | 143246 | 385 | 0 |
| shared | 8 | 16 | 175.98 | 171.40 | .885 | 143252 | 385 | 0 |
| shared | 8 | 32 | 166.05 | 166.88 | .839 | 143254 | 385 | 0 |
| shared | 8 | 64 | 173.00 | 173.65 | .876 | 143250 | 385 | 0 |
| low | 128 | 0 | 80.64 | 81.34 | .847 | 136596 | 256 | 0 |
| low | 128 | 16 | 76.48 | 76.91 | .761 | 135570 | 80 | 0 |
| low | 128 | 32 | 76.75 | 75.93 | .765 | 135758 | 72 | 0 |
| low | 128 | 64 | 109.91 | 110.15 | .884 | 135826 | 72 | 0 |
| low | 32 | 0 | 128.40 | 128.41 | .902 | 136528 | 256 | 0 |
| low | 32 | 16 | 80.08 | 80.83 | .771 | 135568 | 80 | 0 |
| low | 32 | 32 | 95.03 | 95.25 | .788 | 135700 | 72 | 0 |
| low | 32 | 64 | 117.54 | 115.56 | .807 | 135824 | 72 | 0 |
| low | 8 | 0 | 83.11 | 83.82 | .788 | 136472 | 256 | 0 |
| low | 8 | 16 | 75.68 | 76.14 | .777 | 136470 | 256 | 0 |
| low | 8 | 32 | 72.69 | 72.90 | .799 | 136466 | 256 | 0 |
| low | 8 | 64 | 74.82 | 73.79 | .789 | 136478 | 256 | 0 |

All 128 logical revisions materialized in every read. No prefetch stops
in either layout at 128/32 MiB; shared windows 32/64 split oversized
chunks. Body chars identical across all variants within each layout:
17,867,133 shared and 16,888,080 low. No extra size SQL at 8 MiB.
Cache charge same in each cell at equal layout/budget; shared 17,974,041
or 8,388,571; low 16,965,904 or 8,388,607. Maximum admitted batch
body bytes 4,064,865 shared and 525,440 low (cap not absolute RSS).
24 exact HTTP response SHA matches per layout:
shared f5dbe0775a769c7a22bbaf3d3e77cf3897dc5ba7b94abc58f796f97982b4df4e,
low 03df78b0b8a7d8c1fe268e1374ee1ee51547021804aa2d5e062516dda54c7f94.
16/16 negative HTTP 409: changed/missing old leaf, A/64, budgets 128/8
and both layouts. Not a complete new security suite; round 6 additional
cases not repeated. Both source SHA unchanged:
shared c0ea6908ff9d9721a0f9326ed36944cfc931f6d67e5823786a411ce1b5e081e0,
low 06d8064bf5a1ca695720b7c82e7f973fc07cd7ba923fb25342e04f1a09120367.

## Reproduce

Linux, Python >=3.11, project dependencies. In checkout root:
```sh
tmp="$(mktemp -d)"
python scripts/experiment_rope_split.py matrix --layout shared --output "$tmp/shared"
python scripts/experiment_rope_split.py matrix --layout low --output "$tmp/low"
```
Local measured commands, from private round7 directory:
```sh
python -m py_compile experiment_rope_split.py
python experiment_rope_split.py matrix --store saved_v2_excerpt.py --layout shared --output shared
python experiment_rope_split.py matrix --store saved_v2_excerpt.py --layout low --output low
```
Both results.json files contain raw samples, samples.json checkpoints.
Runner blob 957e4a6e7f72831409ef8f6ffa155002be1504e2, SHA256
aa6c623c01a1be1de09e300422c944a9acdb47d8a21922cc0c2de95c267047ba.

## Decision

Window 16 has the lowest HTTP median in all four active layout/budget
cells (shared -27.4%/-11.5%, low -5.2%/-37.6%). Window 32 or 64
can regress despite fewer SQL calls; low/128/64 +36.3% HTTP. This is
exploratory tuning, not robust evidence of an optimal window. Higher
bypass threshold eliminates actual prefetch work at 8 MiB, but timing
noise remains. Do not select production implementation based on two
repeats and these fixtures. No pressure-induced abort observed in the
active cells; a budget near 16 MiB on a larger fixture still needs coverage.
Next: a narrow confirmation of window 16 versus baseline with 7+ randomized
paired repeats and an actually pressure-bound fixture/budget, measuring
size-query time separately. If no robust benefit or pressure regression
persists, stop batch tuning. Native fixture and production semantic replay
remain required; no runtime, shared CI, or other branches modified.
