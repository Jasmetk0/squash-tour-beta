# Gen II slot cost profile (2026-12-20)

The full generated 1,040-player S1 baseline was 3,746.56 s, of which slot commands consumed 1,604.06 s (42.81%). Entry 616.17 s, transitions 585.99 s, confirmations 449.86 s, Draw 296.16 s. Optimise absolute recurring seconds first. A 20% slot improvement would hypothetically save 320.81 s of S1, not 20% of the entire season.

Existing aggregate command/phase timers do not partition slot cost into MatchEngine, model/effect construction, preparation, canonical bytes and fingerprints, journal, compression/database writes and manifest work. This diagnostic-only tool uses exclusive nested wall and parent-process CPU timings with exact sum reconciliation. It uses a single worker, a new disposable generated career, and reports Saved root and counts. Timings include instrumentation overhead; the outer slot inspection, other actions and cold-open/Restore are excluded. Compare only same configuration/commands. Use a short real 1,040-player W61 reference window first, then target the measured largest subphase; no default worker, rule, Saved schema or runtime changes.

Run: `G2_L5=1 G2_INCR=1 G2_SHARE=1 G2_K27=1 G2_SERIAL_RESULT_BYTES=1 SQUASH_GEN2_CPP_CANONICAL=on SQUASH_GEN2_SLOT_WORKERS=1 PYTHONPATH=src:. python -m tools.profile_gen2_slot_breakdown --players 1040 --target-ordinal 70`.
