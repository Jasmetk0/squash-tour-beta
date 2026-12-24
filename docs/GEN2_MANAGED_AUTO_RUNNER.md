# Managed Gen II bounded Tour runner

Opt-in local engineering tool, not a new game mode or background task. Start the
ordinary managed Gen II Admin server. Create an approved **synthetic** automatic
Entry Run through Admin and inspect its selected branch's current Saved
revision. The separately versioned two-Edition fixture is available as
`synthetic-w52-entry-portfolio-v1` through the managed Run Preview/Confirm API.
The same owned configuration is an explicit choice in managed Admin. It
runs both signed Editions without requiring manual entrants. The existing
single-Edition profile, its fingerprint and default UI selection are
unchanged. No database path, alternate writer, or new sporting policy is used.

```sh
python tools/gen2_managed_auto_runner.py http://127.0.0.1:8000 RUN_ID BRANCH_ID \
  --expected-head SAVED_REVISION_ID --target-ordinal 7 --max-steps 4 --seed 231 \
  --execute-reviewed
```

- Target ordinals are zero-based in the signed Run calendar. `7` stops on
  arrival at Season 1 Week 8, before doing that week's actions.
- Without `--execute-reviewed`, the tool inspects and reports the next action
  or blocker only. With it, the tool uses the managed CAS and the actual
  Preview, explicit Execute and Save endpoints. It never writes directly.
- The allowlist is package-owned automatic Entry stages, global Next Slot,
  and ordinary Week/Season Transition. The portfolio adapter accepts only the
  versioned server-projected command with exact stage, week and slot IDs; it
  never submits a player list. `--confirm-results` separately opts in to
  attempting ordinary confirmation of played tournament results. Preview must
  still pass. It never invents or approves a draw, supply of entrants, ties,
  health fixes, a rules change, a Restore, or final season closure.
- Each completed command gets its own immutable Saved revision. The JSON
  report lists its command ID and Saved revision. `step_budget` is a clean
  stop, not acceptance. Resume with `--expected-head` and
  `--expected-position` from the last report's `saved_head` and
  `saved_position`, reusing the target and seed. The position binds the
  Run/Branch, revision, signed Tour/checkpoint and calendar position and
  survives a server restart. It does not replace the live API CAS.
- Optionally pass `--checkpoint-dir PATH` (an existing private directory you
  own, for example created with `mkdir -m 700 receipts` on Linux). The runner
  atomically adds a private, immutable JSON receipt for each **verified
  clean** Saved position, including the starting position. It stops before
  another mutation if it cannot persist that receipt. The file contains
  Run/Branch, Saved identity, stable position, ordinal and seed: no raw API
  token, database, player data or authorization. The directory is not a
  backup and must live somewhere durable if it needs to survive a restart.
- For preplanned continuation from a persisted position, use
  `--resume-checkpoint receipts/saved-….json` instead of `--expected-head`
  and `--expected-position`, explicitly supply the same Run, Branch and seed,
  and reauthorize execution/confirmation as needed. Keep using the same
  receipt directory for future clean positions. A receipt is refused if
  the head changed, the Run/Branch/seed differs, a Working Draft exists,
  or live verification cannot reproduce its position. A previously valid
  receipt may be stale after an uncertain transition; inspect Admin before
  trying another write. If the process ended without printing a path, use
  `--resume-persisted --checkpoint-dir receipts`. This looks up only the
  receipt for the exact live clean position; it never chooses a previous
  file by modification time. If that position has no receipt, the tool
  stops with `live_saved_receipt_unavailable` and does not write.
- Ctrl+C requests a cooperative pause; SIGTERM requests a cooperative stop.
  Alternatively, pass `--control-file PATH` and write `pause` or `stop`
  to that file. Missing/empty means run. Neither interrupts an in-flight
  signed command: the tool finishes its own verified Save first, or reports an
  uncertain result requiring inspection. Clear the file before resuming.
  This is not a background service; a process kill cannot produce a report.
- `--stop-at 2026-12-18T08:30:00+01:00` makes the operational cutoff an
  explicit UTC-offset instant. A reached deadline refuses the next Execute
  even if Preview already finished. If this runner already started one
  signed operation, it verifies that operation's ordinary Save or reports
  an uncertain write, then stops at the clean boundary. The clock never
  enters the sporting command or signed replay.
- A dirty Working Draft, unverified native recovery journal, unknown gate,
  denied Preview, stale managed snapshot or transport failure stops the run.
  A rejected recovery journal is refused before writing a receipt or issuing
  Preview, even if the historical Saved projection can still be displayed. On an uncertain Execute/Save, inspect Admin:
  a committed Save may have generated a newer head; an unsaved Execute may have
  left a recovered Working Draft. Review it and explicitly Save in Admin if
  appropriate, then resume from the verified clean head. The tool never
  blindly retries a write or saves an existing draft. For an uncertain write
  the report sets `requires_inspection` and does not provide a resume token.
  Known API refusals produce stable reason codes, never raw exception text.
- A signed insufficient-application draw stops for review instead of silently
  advancing as though a tournament was played.
- Final closure, task leases/background progress, manual empty Run matches
  and licensed historical acceptance are not provided by this CLI. The stock
  native full simulation service still owns its distinct task orchestration.
