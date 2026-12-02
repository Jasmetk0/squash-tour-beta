# Diagnostic only: Tour Save peak-phase A/B (2 December 2026)

Not production code. Preserved at this commit and removed in the next one.
`patch_save_phases.py` inserts `save_phase_probe.mark()` calls into a DISPOSABLE
engine checkout; each mark resets the kernel peak-RSS counter
(`/proc/self/clear_refs` = 5), so the next mark's `VmHWM` is the exact peak
inside that interval. `run_phase_trial.sh` runs the pinned real HTTP/SQLite
`states` harness (c1513a52 + 5419753 edits, normal 120 s timeout) on a
SHA-verified snapshot copy, optionally with `candidate.patch`, and restores the
checkout. `SAVE_PROBE_DETAIL=1` adds glibc mallinfo2/pymalloc counters and
`SAVE_PROBE_CENSUS=<labels>` a large-text owner census (attribution runs only).
See docs/diagnostics/SAVE_PEAK_PHASE_P0_20261202.md.
