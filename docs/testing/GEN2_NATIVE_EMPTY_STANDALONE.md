# Stage 8: name-only native Run and authored standalone Squash

This isolated candidate starts at the old proven pilot tree, not the
composition branch. It must not depend on Qualifying, a generated
World/population, a tournament calendar, or the stock Gen I database.
The new mode uses the existing L5 revision/blob/draft/pointer tables and
the shared authored player shape and MatchEngine. Keep the existing
configured-Tour startup and result policies unchanged.

## Entry and proof

Use a fresh destination and exact project Python environment. The internal
`create-empty DATABASE --name NAME` reviews the name without writing; exact
`--confirm PREVIEW_FINGERPRINT` creates the first Saved root. Launch the same
existing internal `serve … --run … --branch …` and use the exact native
standalone route. Do not select parts of the normal Tour API or substitute
a generated placeholder player.

```sh
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_empty_standalone.py
```

The smoke is designed to follow an actual empty run, one unsaved authored
player journal (survives a process exit, Saved remains empty), second player,
explicit Save, restart before the match, real Squash with rally, timeline
and stamina evidence, match Save, another fresh read and anchor-free replay.
Rejected cases include changed opening input, a stale draft proof, a foreign
Run, unconfirmed execution, altered idempotent retry, and playing without
both owned players.

## Stage 9 boundary: ordinary graphical Admin is not wired

Existing `RunCreatePage` calls the stock `POST /run-containers`, whose
repository creates a stock SQL Run. Player-generator panels assume a World
or the stock calendar player preview. Exhibition and replay go through
ordinary stock `/authoritative-simulation/calendar-standalone-match` or
its older manual workspace, neither native L5. The existing opt-in Gen II
web mount only serves an **already selected exact** Run/Branch Tour and
checks the loopback Origin and snapshot token. It is not a native Run
catalogue and does not allocate or own database files.

The next safe interface is a backend-owned native catalogue and a reviewed
two-step Create operation: the browser sends **the name and any explicitly
chosen package**, never a filesystem path. The backend reserves a unique
identity/internal file destination, confirms the exact preview, and
reconciles file creation and catalogue retry before exposing the new Run.
Only then can ordinary Admin choose the proper native action set and bind
Preview/Execute/Save to the exact owning Run/Branch snapshot. Do not point
the existing page at a CLI process or bypass the origin/snapshot checks.
No claim of a normal Admin route or a UI activation change in this slice.

## Stage 10: evidence required before retiring old coverage

Keep `test_empty_run_two_manual_players_can_play_one_saved_standalone_match`
and the stock Saved Viewer/export, Restore, migration and restart contracts
while the corresponding public path still uses stock SQL. A new L5 smoke
does not cover the existing ordinary browser button, roster handling or
Viewer reads. The stock-only clone/table-layout checks are candidates only
after formal retirement of that old path. Preserve the reusable authored
player and match/rally contracts regardless of the persistence owner.

## Observed local result

The real HTTP/SQLite smoke and the two existing configured startup checks
passed: **3 passed /28.10s** on locked CPython 3.11.18. The empty Saved root
contains no players; a dirty one-player draft survives restart without
publishing into Saved. After two explicit authored players are Saved and the
process restarts, actual MatchEngine play produces rally, timeline and
stamina logs. Exactly three commands replay from the original root without
an audit anchor, even after the final Saved restart; SQLite retains only
the existing L5 tables. Numeric `1` is not a Boolean approval, and altering
a used command ID is not a retry.

The smoke also uses the existing `--web` entry with its normal ActiveRead
flag and this generated file, and observes its explicit scoped refusal.
This is intentional, independently verified Stage 9 **HOLD**, rather than
a fake graphical success. A normal configured Tour startup still follows
its original route. No hosted Actions or permissions changed.

Final pinned compatibility suite on the code at
`3891a6dbe367aa096782a1fdd730f2433f8fb544`: **8 passed in 25.97s**,
including real execution, draft recovery, strict confirmation, ordinary
configured startup and ledger negatives. V1 keeps an immutable inert
opening time frame for reproducible player maturity and validation; this
is not a sporting calendar or a call to a mutable current product
default. A changed hypothetical W52 default leaves the original Saved
opening and audit bytes intact. The durable storage is still one L5 ledger.
