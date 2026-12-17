# Strict batch proof for full Gen II historical match detail

`L5Runtime.match_details()` is an internal opt-in method; ordinary `match_detail()` and public/default callers keep the same behavior. For up to 64 distinct IDs, `history_lookup.match_batch()` binds to one clean Saved position, confirms the exact same authenticated directory membership and blob digest per lookup, and only shares strict decoding of those already authenticated bytes inside that one call. It does not change RNG, persistence, HTML/JSON endpoints, history or caller checks. A dirty/in-flight/replay position falls back to existing individual lookups. The batch cannot emit partial data if any match fails, and does not retain models or proof beyond the call. Targeted coverage exercises missing/invalid input, cross-Run/branch, local/external/staged tampering, foreign indices, concurrency, mutation by a prior caller and regular single lookups (45 focused tests).

## Measured exact-output result

On one generated W52 64-player career with all 36 match records and 70 signed successors, the exact four fresh-process ABBA measurement was individual, batch, batch, individual (`c6aadec5b75e5da3e7f0e49830ddc300d7bb1a43`). A subsequent regression-only input hardening stops materializing at the 65th ID and rejects invalid iterables. Each leg starts in the same underlying Saved state, resolves original signed rally/time/stamina records in the same request order, checks both full JSON and per-match fingerprints, and proves no database file changed.

| Local Linux ABBA median | Individual lookups | Opt-in batch | Delta |
| --- | ---: | ---: | ---: |
| 36 lookups, wall | 29.568 s | 4.535 s | −84.7% |
| 36 lookups, process CPU | 28.987 s | 4.500 s | −84.5% |
| Whole fresh process including opening and proof | 40.816 s | 15.882 s | −61.1% |
| Process RSS HWM | 483.36 MiB | 486.36 MiB | +3.00 MiB |

Both approaches retained 36 indexed proofs, 183 authenticated reads, 230,914,399 decoded bytes (repeated verification is deliberately preserved), identical full JSON SHA `b0529fa12cf1b32007c9e71ce9330f427714e7c5e1dc75bf1f7e2bf0ef0d0b56`, and zero writes. Linux physical read bytes differed even between the two identical individual arms, so no disk-speed or cache claim follows. Compare “lookup only” with “whole fresh-process” separately; the candidate does not eliminate legitimate semantic opening or independently replaying the Run. Don't extrapolate this speedup to a single match, larger lists, or stock Calendar/Admin. No API consumes this opt-in by default.

[Raw machine-readable measurements](evidence/gen2-native-match-batch-abba-64-20261217.json) and the [benchmark harness](../../tools/gen2_controlled_bench/native_year_batch.py) contain all four measurements, per-leg exact digest, ledger and `/proc/PID/io` deltas, and fixture shape. Source, both fixture files, and their companion scratch process are synthetic and disposable.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_year_batch --players 64
python -m pytest -q tests/experiment_gen2/test_match_membership.py tests/experiment_gen2/test_history_lookup.py
```
