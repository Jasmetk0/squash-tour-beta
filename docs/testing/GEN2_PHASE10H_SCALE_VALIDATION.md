# Gen II Phase 10H: continuous Linux validation

## Scope and reproducibility

- Product runtime: `3bc66af296b79bb0141fef7606f760d7317a70dc`, tree `ea20aefe8e017f9a7f01bd1fcf1c23b893bc9cae`. Only test/benchmark tooling was overlaid.
- Pure synthetic native Run, 1,000 generated players, six admitted Edition configurations in three Q/Main windows, 52 weeks; no private FAX, external data, or on-disk Gen I state.
- Preview, Execute, Save and Inspect used real HTTP against the internal Gen II server, with the original 120-second HTTP deadline. Exactly one server played from creation through the S2 W1 publication; the planned cold restart and independent audit happened only after this play completed.
- The previous Phase 10G 1,000-player measurement resumed after SIGKILL; this is a distinct, genuinely uninterrupted **play** trial. Neither trial licenses a claim about a true FAX calendar, Windows, ordinary browser latency, ATP or production scale.
- The observer executes the named benchmark locally, samples aggregate tree RSS by Linux PPid, records SQLite, WAL, SHM, cgroup diagnostics when exposed, captures exact process exit and reports cumulative CPU and block operations. RSS is sampled, not an absolute peak, and may double-count shared pages. A real allocated child plus SIGTERM smoke proved descendant observation and exit propagation. `/proc/self/cgroup` reported a namespace but observable cgroup mounts/counters were absent, so there is no OOM diagnosis.

## Continuous play

| Milestone | Elapsed from launch | Matches |
|---|---:|---:|
| Confirmed native creation | 11.696 s | 0 |
| First cohort (Q W4) | 38.264 s | 12 |
| Second cohort (Q W20) | 114.035 s | 24 |
| Third cohort (Q W51, W52 Main) | 242.080 s | 36 |
| S2 W1 Saved publication | 248.723 s | 36 |
| Independent server restart, exact cold/warm projection and full Saved History | 267.331 s | 36 |

Final Saved database: 81,907,712 bytes; SHA-256 `eb0364d096fa9469188fa55ffd4f96318110c9eac0f1d8042bda128e8f409a44`. 36 matches, 1,799 rallies, 71 signed/verified Saved revisions, no live draft. Database contents are not published.

Reproduction from this evidence branch, using project-locked Linux Python and `PYTHONPATH=src:.` (all paths must be fresh):

```bash
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.observe_campaign \
  --progress year-progress.jsonl --trace year-resources.jsonl --log year.log -- \
  python -m tools.gen2_controlled_bench.native_year \
  --players 1000 --progress year-progress.jsonl
```

Do not pass `--segmented` for the continuous case. Do not retry a failed resource run and report it as the original case. The separate read-only checkpoint verifier takes the generated file and progress log. It does not repair or resume the Run.

## Replay and instrumentation boundary

Anchor-free replay verified all 82 persisted commands and 70 successors at
382.554 s from launch, 115.223 s after the cold continuity check. It matched
the exact same native root and signed S2 W1 head. No simulation was retried
or resumed in this trial. A preflight attempt failed without creating a Run
because the previous benchmark fixture expected an optional population
argument; only the test adapter was ported before the single real attempt.

The original play wrapper then exited 1 immediately after the successful
independent replay: its separate full-detail test helper was called with an
unsupported `timeout=` keyword. This is a harness failure, not an engine,
transport or integrity failure. The detailed operation/RSS aggregate the wrapper
emits only at successful termination is therefore **not available for this play**.
Do not infer play peak RAM or per-tree CPU from the separate read-only tail.
The compatibility correction in this evidence branch keeps the original
120-second full-detail helper deadline, and flushes available play diagnostics
before any post-play audit. No second 1,000-player play was performed.

The separate post-run verification returned exit 0. It verified all four Saved
checkpoint IDs against their signed roots, independently loaded the same
projection and all 36 full persisted match records, saw 42 official point
contributions and 900 ranking rows, and hashed the same SQLite bytes after
the read-only subprocess. See
[`gen2-phase10h-continuous-native-year-1000-20261217.json`](evidence/gen2-phase10h-continuous-native-year-1000-20261217.json).
