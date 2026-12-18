# Phase 11B: Small calendar rollover and kernel cost

No runtime code changed in this follow-up. The isolated v2 weekly RNG also
survived an actual cold Season Transition on a two-week, eight-player synthetic
calendar. Independently replayed its two commands without an anchor from the
signed v2 genesis. The stored transition still identifies v2 and the requested
seed. With CPython 3.11.18, `PYTHONPATH=src:. python -m pytest
tests/api/test_gen2_weekly_rng_v2.py::test_weekly_rng_opt_in_survives_cold_season_transition`
passed in 23.64 s. Not a real FAX season or a performance claim.

On one 1,000-player synthetic kernel fixture from
`test_calendar_sporting_week_kernel_equivalence._population(52, 1000, random.Random(72))`,
zero match counts, seed 231 and ordinary official weekly development policy:
warmed both modes then measured CPU time in ABBA BAAB order. Medians were
99.3 ms (v1) and 86.0 ms (v2); ranges overlapped substantially
(71.7–150.7 ms and 68.8–142.4 ms). Deterministic equality held within each arm.
One small noisy local trial cannot establish a speedup or estimate Admin latency.
