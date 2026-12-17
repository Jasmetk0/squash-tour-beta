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
  stop, not acceptance. Reuse the reported head, target and seed for the next
  invocation, including after server restart.
- A dirty Working Draft, unknown gate, denied Preview, stale managed snapshot or
  transport failure stops the run. On an uncertain Execute/Save, inspect Admin:
  a committed Save may have generated a newer head; an unsaved Execute may have
  left a recovered Working Draft. Review it and explicitly Save in Admin if
  appropriate, then resume from the verified clean head. The tool never
  blindly retries a write or saves an existing draft.
- A signed insufficient-application draw stops for review instead of silently
  advancing as though a tournament was played.
- Final closure, task leases/background progress, manual empty Run matches
  and licensed historical acceptance are not provided by this CLI. The stock
  native full simulation service still owns its distinct task orchestration.
