# Native creation and first ranked tournament in Gen II

**Draft for independent review.** This internal CLI creates a new, configured career at Season 0 Week 1. It starts with a World snapshot and a population, with no matches, prior results, adopted draws or migration predecessor. The first release's separate name-only empty Run and ordinary Admin creation screen remain outside this slice.

## Local review

Use a fresh destination in an existing private directory on a filesystem that supports hard links. Use the project Python environment from the repository root, with the package installed or `src` on PYTHONPATH. No source database is required. Review a small custom World-based Tour with the following command.

~~~sh
python -m beta_engine.experiment_gen2.internal create small.sqlite --name "Native Eight" --world official_fax_world --players 8 --seed 802 --year 2030
~~~

Review the returned name, calendar, command, package and population fingerprints. Repeat the same command with `--confirm PREVIEW_FINGERPRINT` using the exact returned value. Preview alone writes no database. Changing the inputs requires a new review. Save the returned run_id and branch_id for the commands below.

~~~sh
python -m beta_engine.experiment_gen2.internal serve small.sqlite --run RUN_ID --branch BRANCH_ID
python -m beta_engine.experiment_gen2.internal audit small.sqlite --run RUN_ID --branch BRANCH_ID
~~~

Stop the loopback server before running the standalone audit. Audit replays every committed command from the first L5 revision without using an anchor. The [Admin Restore contract](GEN2_ADMIN_RESTORE.md) applies to the selected pointer. A Restore appends a child. Review the previous parent for recovery. Keep existing databases unchanged and use a separate path to repeat a creation.

The CLI defaults to W52, offset 1, start year 2000 and two seasons. Use `--weeks`, `--offset`, `--year` and `--seasons` to supply the calendar. A small population drawn from the fictional World is a custom fixture. It grants no reference FAX acceptance, reviewed FAX draws or exemptions from the reference population minimum.

## First ranked tournament

The optional `--edition-package PATH` takes one complete canonical Category Package.
The [fictional Native Cup fixture](../tests/fixtures/gen2_native_cup_package.json)
contains one `calendar_tournament_edition.v2` entity in `native_tour_edition`
scope. Use the same clock as its payload. The adapter checks the Edition identity,
calendar, future announcement and supported ranked Main capacity. The shared
sporting command validates the Edition and staging.

~~~sh
python -m beta_engine.experiment_gen2.internal create cup.sqlite --name "Native Eight" --world official_fax_world --players 8 --seed 802 --year 2030 --edition-package tests/fixtures/gen2_native_cup_package.json
~~~

Confirm with the returned fingerprint. The opening revision freezes the World
and Edition Package together under independent Run-local entity IDs. Preview
identifies the package and Edition fingerprints. The package uses the existing
snapshot shape and provenance, and can be moved or edited at its source after
creation. The on-disk Run snapshot is the authority.

For the loopback Admin API, use
`/admin/runs/RUN_ID/branches/BRANCH_ID/calendar-tour`.
Build each command from the current Saved-head, checkpoint and Tour fingerprints.
POST it to `/preview`, then send the same `command` to `/execute` with
`expected_preview_fingerprint` set to the returned `preview_fingerprint` and
`explicit_confirmation` set to true.
Use `/save` with the current draft version and Tour fingerprint when indicated.

1. In W1, use `create-edition` with the JSON entity's `payload` as `data`, then Save.
   The command requires the exact frozen configuration for the imported Edition ID.
2. Execute and Save Week Transition twice. The tournament is announced in W2
   and opens for operations in W3.
3. Submit the four eligible players, approve the field, generate the draw and Save.
   Execute `next-slot` for the semifinals and again for the final. Save the matches.
4. Confirm the result and Save. Execute and Save the W4 transition to publish the
   Official ranking. The winner receives 100 points, the finalist 60 and each
   semifinalist 30. The remaining eligible players stay on zero.
5. Restart the Admin process and inspect the same ranking and match evidence.
   Review the draw revision through Restore preflight before switching to it.
   The independent CLI audit replays the ten committed commands from the original
   native root and verifies both Restore edges in the alternative lineage.

The local HTTP test below performs the sequence, including the ledger fork and
recovery to the played ranking on the alternative pointer. The fork uses the
original sporting owner and a separate Saved pointer. The source branch retains
its played history.

## Storage and dependencies

- The engine derives the Run, Timeline 1 and initial Saved IDs from the normalized name, explicit calendar, generation and policy request, World document fingerprint and optional Edition Package source. Repeating the exact inputs at another path reproduces the same logical Run. Same-input files are isolated copies of the same logical Run. A career catalog and independent duplicate/retry semantics remain open. Cross-version regeneration and file-level SQLite identity are separate questions.
- A full self-contained World is copied through the registry adapter and shared entity mapping. Pool generation uses the detached snapshot. Population, v87 Turn Pro, fresh Health, sporting records and the initial Best 15 policy use existing constructors. The W1 unplayed sporting root has no exhibition and no FAX opening publication. The World, provenance and calendar travel with the Run.
- The initial Saved revision is `g2_l5_creation`, sequence 1, with null parent ID and parent root, no steps, one Viewer Branch and an empty draft journal. The review binds the full opening state. The runtime verifies its separate L5 manifest fingerprint. Saved history identifies `native_root_revision_id`. Migration roots keep their existing API fields and format.
- Creation writes L5 to a temporary file, reopens and validates the root, checks SQLite and publishes without replacement. An existing database or sidecar blocks the operation. Use a private destination directory under the caller’s control. Main-file publication is atomic, and the sidecar check is separate. No Gen I Run database, stock Saved chain, L2 store, conversion or numbering offset is created. The L5 runtime inherits command logic from L2Runtime. Its transient in-memory SQL projection uses seven shared scope, prospect, ranking and Entry tables. It does not initialize the stock schema or own Saved history.
- Follow-up work includes a direct empty Run, catalog-wide uniqueness, package application after creation, reviewed draw sources, and ordinary Admin/Viewer integration. This pilot supports one complete World and an optional complete one-Edition Category Package at creation. General package composition, Qualification and the FAX Saved Draw path remain follow-ups. No Gen I deletion, public distribution, schema conversion or workflow change is proposed.

Native decode checks the selected revision against the complete authenticated
header chain. A live open pins the expected HEAD. A historical decode must
resolve to an ancestor of the selected pointer. The walk is linear in header
count per decode, including when Restore and replay decode historical states.
The small timing probes in the candidate PR include a fixed sporting window at
different lineage depths. Endurance performance remains open.

## Checks

~~~sh
python -m pytest -q -o addopts= tests/api/test_gen2_native_creation.py
~~~

The W52 case uses CLI preview and creation, real loopback processes, the ordinary Week Transition Preview and Execute including retry, explicit Save, restart, Restore, a second restart and independent replay. The W61 case verifies same-input creation and transition parity, changed seed, ownership, no stock bootstrap, conflicting files and adversarially rehashed roots. See #2259 for the original creation results and limitations.

~~~sh
python -m pytest -q -o addopts= tests/api/test_gen2_native_sporting.py
~~~

Phase 10B verifies the exact reviewed package, acceptance and rejection of
applications, the Saved draw boundary, three rally-by-rally matches, result
confirmation and Official points. The test reopens SQLite through fresh
processes, restores on the fork, replays both lineages from creation on a
separate SQLite copy and checks that altered ancestor bytes fail verification.
This is a custom Main-only tournament and loopback Admin acceptance. The
reference FAX and ATP seasons, ordinary Admin/Viewer creation and external
release remain separate. Keep package-backed career files if reverting the
implementation. The Phase 10 reader only opens the earlier World-only roots.
