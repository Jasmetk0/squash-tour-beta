# Phase 11B: Opt-in logical weekly development RNG

Scope: native player attribute development only. No default, match RNG,
turn-pro RNG, controller or CI changes. The Internal creation flag
`--experimental-weekly-rng logical-week.v2` requires a fresh Preview and
confirmation; no upgrade of existing Runs. No marker means exact v1.

The marker is included in the reviewed native creation command and
authenticated World, checked against the root and carried in the weekly
sporting advance. Restore and Fork reuse the authenticated source. V2 hashes
the logical clock (start year, week count, offset, season index, week),
development policy and caller seed, then the stable player ID and attribute.
Checkpoint hashes, receipt/command IDs, branch pointers and the expandable
season horizon do not enter the roll. They remain verified for history.
This does not assert invariance across distinct Run genesis or other RNGs.

## Reproduce

From the exact candidate `9c0a0f1d1e9888d6d220846c0904f6369f513785`, Linux CPython 3.11.18,
project dependencies and `PYTHONPATH=src:.`:

- `python -m pytest tests/api/test_gen2_weekly_rng_v2.py tests/domain/test_calendar_sporting_week_kernel_equivalence.py tests/api/test_gen2_native_creation.py -x`
  passed 11 checks in 104.25 s (adjacent birth-intake change checked below).
  The eight-player synthetic cup actually played both semifinals and final.
  Original, restored and forked weekly sporting records matched across
  all players and 57 attributes despite distinct signed checkpoints.
  Fresh anchor-free audits: original 10, Restore 14, Fork 10 steps.
- `python -m pytest tests/api/test_gen2_weekly_rng_v2.py::test_weekly_rng_opt_in_is_review_bound_and_unknown_version_is_rejected tests/domain/test_calendar_sporting_week_kernel_equivalence.py tests/domain/test_calendar_native_sporting_checkpoint.py tests/domain/test_calendar_native_sporting_intake.py`
  passed 42 checks in 39.21 s. Shared tests overlap; do not sum.
  Foreign/stale continuations and unknown RNG or mismatched genesis review
  are rejected; changed seed separates v2, changed Saved hash does not.
- Against exact prior `7615b038`, default creation returned byte-identical
  Preview and confirmed JSON and byte-identical SQLite
  SHA-256 `5a114ea670cc9024d23709b9d5cb77bfeb833573667875574965bceea9d4dcc6`.
  The candidate independently replayed two native weekly transitions
  authored and Saved by the old binary tree, without an anchor, to its
  original exact head. Existing v1 kernel oracle tests passed.

This is not a speed comparison; times are test execution. Review this
candidate separately, then repeat the exact-head proof on the selected
integration tree before considering any product decision about default v2.
