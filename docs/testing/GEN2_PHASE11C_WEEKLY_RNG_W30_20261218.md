# Phase 11C: logical weekly RNG through a generated W30 season

Opt-in only; exact runtime still `9c0a0f1d1e9888d6d220846c0904f6369f513785`
as carried by Phase 11B. Existing v1 and the default are unchanged. Tested local
CPython 3.11.18, no hosted CI.

```sh
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_weekly_rng_lineage.py tests/domain/test_gen2_logical_week_population.py
PYTHONPATH=src:. python -m tests.api.gen2_weekly_rng_w30_acceptance NEW_DIRECTORY
```

- Focused cases: 4 passed in 69.885 seconds operator wall. Standard scoped Gen II
  HTTP with signed generation, Save, fresh process, two real Season Transitions,
  nested forks, Restore to an authenticated ancestor and continued progression.
  Independently replayed 9, 6 and 13 commands from the parentless root.
  Exact 57-attribute sporting records and lifecycle matched between reviewed
  continuation pairs; distinct Saved roots and earlier alternatives retained.
  Wrong-branch and stale Restore reviews failed. Clean journal and SQLite checks.
- Standalone W30: 24 generated players, 3 actual matches, 197 rallies, reached
  S2W5. S1 results remained readable after exact W4 point expiry in S2.
  Reported 41 and 47 command replays from the parentless root, without anchors,
  after Restore and continuation. Compared all 57 attributes of all players and
  lifecycle on signed cold records. 50.02 seconds wall; largest reported child
  RSS 223,804 KiB; closed SQLite 2,883,584 bytes. Not a speedup or a benchmark of
  normal FAX/ATP. Testing database remains local and is not published.
- Three population checks exercised genuine birth-projection and subsequent weekly
  development for a shared core in a roster growing by 1 versus 3 players (W52,
  W61, W80). This is only a domain proof; no live prospect intake/write claim.
- The W30 same-seed tests must remain separate from any default switch and the
  archived v1 compatibility proof in Phase 11B. These are generated test Runs.
