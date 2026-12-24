# Reference FAX season with 76 Editions in the web Admin and on Windows, 24 December 2026

Draft PR #2407, branch `claude/project-thread-yzu1tj`. Task: point 4 of the brief
"Generation II Integration & Stabilization". Status: HOLD, Radim decides the merge.

## What stopped the season before

| Obstacle | Where | Change |
| --- | --- | --- |
| The web refused an entry portfolio with more than 24 Editions | `web/src/api/gen2Managed.ts`, `gen2ManagedTour.ts` | Limit removed. Every Edition is still checked for ownership and shape |
| The server offered no FAX career to create | `managed_profiles.py` | New profile `fax-reference-v03-season-v1`: 1,040 players, 61 weeks, 76 Editions including Finals |
| The page did not offer the two Finals steps | `gen2ManagedTour.ts` | Finals admission and Finals draw are offered |
| In the Finals week the page offered a slot before the field and the Draw existed; the server refused it | `ManagedTourCareer.tsx` | The slot waits for both steps |
| The season design existed only among the tests | `fax_reference_season_v03.json` beside the module | Byte copy, a test compares it with the original |
| The portable Windows application had no Gen II mode | `tools/desktop` | `--gen2` and `Spustit_Squash_Engine_Gen2.bat`, own data folder |
| The packaged Windows application could not create any Gen II career | `l5hash.py` | OpenSSL library is found in the package. Found only by running the real package |

No sporting rule, RNG contract, saved format or default switch changed. Existing
career profiles keep their identity.

## Season as the Admin shows it

- The first season (S1) is preparation without tournaments. S2 has the 76 Editions.
- The page follows the Edition whose step is next. Any other Edition can be picked.
- The career has two seasons, so nothing can be played after S2 W61.

## Whole season through the page

Every command was reviewed, executed and saved with the buttons of the real page in
Chromium. The server is the managed Admin on Linux x64, Python 3.12, 4 vCPU, 16 GB.
Several of these runs shared the machine, so the times are orientation, not a benchmark.

| Run | Tree | Switches | Result | Time in commands and saves | Peak memory of the server |
| --- | --- | --- | --- | --- | --- |
| 1 | joint tree 75ef098a with 375f0014 | on, list below | 76 of 76 confirmed, S2 W61 | 957 steps, 59 min | 4,099 MiB |
| 2 | e3246677 (#2407 alone) | all off | 76 of 76 confirmed, S2 W61 | 1,031 steps, 117 min | 9,293 MiB |
| 3 | joint tree 60202385 | proposed profile, list below | 76 of 76 confirmed, S2 W61 | 1,256 steps, 57 min | 3,659 MiB, four helpers of about 62 MiB each |

Switches of run 1: `COMPLETED_RESULT_REUSE`, `CPP_WEEK_COMPOSITION`,
`ENTRY_EVIDENCE_REUSE`, `PREPARED_APPLICATION_REUSE`, `SHARED_FIELD_SETS`,
`TERMINAL_DIGEST_REUSE`, `WEEK_TEXT_REUSE`, `COMPACT_HISTORY`, `NATIVE_MATCH_RNG`,
`STEP_GC_PAUSE`, `ARCHIVE_FACTS`, `HISTORY_ON_DEMAND`, `SAVED_READER`. The proposed
profile adds `MATCH_WORKERS`, `THREADED_DEFLATE`, `CONTENT_GUARD`, `DRAW_PLAN_REUSE`,
`FINALS_AHEAD` and `VERIFIED_HEADS=process`.

All three runs have the same Run identity. Their complete Admin overviews were compared
after the season: all 5,258 matches, all 5,326 Edition results, all ranking
contributions and the final ranking of 964 players are equal. Only the fingerprints of
the source records differ, because each click creates its own command and revision ID.

Run 3 needed no intervention from the creation of the career to S2 W61. The Finals
admission took 16 s there, 104 s in run 1 and 228 s in run 2.

Run 2 exceeds the project limit of 8 GiB for one career; both runs with the switches on
stay well below it. Playing the season on the joint tree with all switches off was not
measured.

Two interruptions belong to the record:

- Runs 1 and 2 used a page from before the Finals week fix. Run 1 stopped at S2 W55 with the refused slot, continued after a Save and
  finished.
- The server of run 2 was ended by the operating system at S2 W40 because the
  whole machine was out of memory (three FAX jobs at once). After a restart the
  career opened at the last position and the season went on.

## Opening a career late in the season

First page after a cold start of the server, measured in the browser:

| Career | Tree | Switches | Seconds | Peak memory |
| --- | --- | --- | --- | --- |
| Finished season (S2 W61) | joint tree 60202385 | on, list of run 1 | 98 | 1,315 MiB |
| Finished season (S2 W61) | joint tree 60202385 | proposed profile | 101 | 1,325 MiB |
| Finished season (S2 W61) | joint tree 60202385 | all off | 425 and 407 (runs 1 and 3) | 1,322 and 1,343 MiB |
| Season in progress (S2 W40, Working Draft) | e3246677 | all off | 535 | 8,339 MiB |

The memory is that of the server process. The machine was shared, and
except for the third row each value was measured once.

Without `HISTORY_ON_DEMAND` the first page reads the complete match history of the
season. This is the largest remaining obstacle to playing the FAX career with the
default switches.

## After the season

- Runs 1 and 3: detail of finished Editions from the start, the middle and the end of the
  season (0.4 to 8.5 s), the Viewer entries and players. No read was refused.
- A separate career: S2 W54 was reached by direct runtime commands, then the last week,
  Finals and the end of the season were played through the page (joint tree 75ef098a with
  375f0014, switches of run 1). There the page also made a Fork from an older Saved
  revision (175 s) and a Restore of it (54 s), both on the shared machine, and the Fork
  opened at the same position.

## Windows

`tools/desktop/acceptance_gen2.py` runs the packaged application itself.

- Short check (each change of the desktop files): creates the 76-Edition career, plays to
  the first confirmed result at S2 W3, ends the process by force, recovers the Working
  Draft, saves, restarts, and opens the Viewer. Passed on df70b55e, run 51576530700:
  165 commands and Saves in 205 s, reopening 17 s, database 108 MiB.
- Complete season: two runs on 2d08d198 were still in progress when this was written, 51584076208
  with all switches off and 51584079478 with the history on demand. No result is claimed.

Found by running the real package: the missing OpenSSL path above, and an older
intermittent error. The local web server of the application kept a queue of five waiting
connections; Windows refuses the next one, and a page that loads a dozen files at once
sometimes failed. The queue is now 128 (`tools/desktop/launcher.py`).

## Known limits

- **Finals group tie.** A complete tie in a Finals group needs the operator action
  `resolve-group-tie`. The Gen II runtime rejects it and the managed page does not
  offer it, so such a career would stop in Finals. It is rare and was not met here.
  It is an engine gap, not repaired in this task.
- **Number of clicks.** Each step is reviewed, executed and saved. A whole season
  needs several hundred steps. A control that plays one week would be the natural
  next improvement.
- Gen II careers are not part of the ZIP backup of the Windows application. The
  application refuses the backup in Gen II mode and says so.
- `attest.validator_manifest()` finds no Python sources in the packaged application.
  This matters only with an attestation key, which the application does not use.

## How to repeat

```
python -m beta_engine.experiment_gen2.internal serve-managed ROOT --port 8000
python -m tools.desktop.acceptance_gen2 --help
```

The Windows workflow `windows-preview.yml` runs the packaged check on each change of
its paths. Its manual input `gen2_full_season` plays the complete season.
