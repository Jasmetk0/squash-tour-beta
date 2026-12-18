# Phase 11B: Recovery of a v2 Working Draft after interrupted Save

Test-only follow-up: no runtime changes. The test stopped an actual synthetic
native process at the pre-commit Save failpoint after v2 Week Transition Execute.
The persisted revision/draft rows stayed exactly as before the attempted Save.
A fresh process recovered the verified Working Draft with the same Tour and
checkpoint fingerprints; it Saved the exact recovered state. An independent
anchor-free replay matched the final head and the recorded v2 mode.

Linux, CPython 3.11.18: `PYTHONPATH=src:. python -m pytest
tests/api/test_gen2_weekly_rng_v2.py` — 4 passed in 125.63 s (real local HTTP,
pinned genesis, Restore/Fork, negative flags, rollover and interruption).
No claim about real FAX, production activation or default policy.
