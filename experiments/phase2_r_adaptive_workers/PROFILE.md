# R1 · Dispatch and resource traces

Reproduction on 55d13616a476a65cc7959cab6435dd7729bf66cf, after preparing the R0 archives.

```powershell
python -B -m $lab "$p/py" "$p/p1" --cases small --seeds 802 803 --modes stock serial cap2 cap3 --pairs 1 --profile
python -B -m $lab "$p/z" "$p/z1" --cases small --seeds 802 803 --modes stock serial cap2 cap3 --pairs 1 --profile
python -B -m "$lab.analysis" "$p/p1/rows.jsonl" "$p/z1/rows.jsonl"
```

Six increasing real BO5 computation batches per leg. These are **synthetic batches**, not real Tour slots. Every width uses a prefix of one bank. Distinct indices 0–31 vs 128–159 give separate contexts and RNG inputs for training and held-out cost estimates. The first bank produced 3,884 rallies per leg, the second 3,630. The complete result/log/RNG signatures agree in all eight legs of each bank across both backends. Of 1,008 repeated calculations, 444 were accepted from children. The throughput estimates include variability in machine load. This matrix is a single fixed-order component calibration pass per bank. Use balanced runs for comparisons.

| Backend and bank | Stock admitted | Accepted / 63 | Stock operations ms | Serial operations ms | Stock cold ms | Serial cold ms |
|---|---:|---:|---:|---:|---:|---:|
| Python 802 |2|57|12408|11921|18839|18285|
| Python 803 |4|57|7803|12533|12953|17075|
| Zig 802 |3|51|7181|10903|17970|17120|
| Zig 803 |0|0|12917|12611|21946|21981|

A cold win does not follow from a shorter operation. In particular Zig 802 reversed sign. For Python 802, warm stock at width 8 still took 1750 vs serial 1441 ms, at 16 it took 3222 vs 2834, and at 32 it took 4992 vs 6253. Startup was paid earlier. This is one observed crossing, not a universal threshold. One helper cannot share steady-state computation with the parent in this stock dispatch model. Only Preview overlap and parent finalization could hide some work. Stock converts a single slot of available capacity to zero. Retain that decision.

The earlier d9fea17d65 pilot used offset modulo 113. Reproduce `pilot-pause` with `"$p/z" "$p/r1b" --cases pause --seeds 802 905 --modes stock serial --pairs 2 --profile` and `pilot-burst` with `"$p/z" "$p/r1pilot" --cases burst --pairs 1 --profile`. The two pause banks overlap. Do not fit on these. The first stock run of 32/16/2/32/4 accepted 72 results out of 76 completed child packs, discarding four stale speculative results. A different run admitted no helpers. The 1.1 s pause counts in whole-process wall time.

## Failure ledger

* d9fea17d65 Python ladder (1 through 128, seed 802, stock first) was terminated at the leg ceiling of 60 s without a completed row. Windows also gave Job CPU 31.25 ms below parent CPU at forced termination, rejected as incomplete accounting. Zero survivors. Split sizes, keep the same ceiling.
* The first full Git comparison refused Windows CRLF archive text. The revised check tests Git identity before or after CRLF conversion and still checks raw SHA-256.
* fcd0ee921 used the Windows venv launcher PID to look up worker timestamps. Those PIDs can differ. The first Python stock row failed with KeyError, discarded. The corrected trace binds by launch ordinal and retains observed child greeting, parent observation, dispatch-to-compute (including transfer, receiver and queue), child fingerprint, inclusive packing and decoded count separately.
* Host load rose above nine other busy logical cores in several Zig legs. Four Zig legs with requested workers had no admission. The calibrated timings are unsuitable as general hardware constants. No changing limits or authorizing helpers on unknown capacity.
