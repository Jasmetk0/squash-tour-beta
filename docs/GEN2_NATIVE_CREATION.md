# Phase 10 · Native creation of a custom Gen II Tour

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

## Storage and dependencies

- The engine derives the Run, Timeline 1 and initial Saved IDs from the normalized name, explicit calendar, generation and policy request, and World document fingerprint. Repeating the exact inputs at another path reproduces the same logical Run. Tests compare logical roots and sporting outputs on one Python environment. Cross-version regeneration and file-level SQLite identity are separate questions.
- A full self-contained World is copied through the registry adapter and shared entity mapping. Pool generation uses the detached snapshot. Population, v87 Turn Pro, fresh Health, sporting records and the initial Best 15 policy use existing constructors. The W1 unplayed sporting root has no exhibition and no FAX opening publication. The World, provenance and calendar travel with the Run.
- The initial Saved revision is `g2_l5_creation`, sequence 1, with null parent ID and parent root, no steps, one Viewer Branch and an empty draft journal. The review binds the full opening state. The runtime verifies its separate L5 manifest fingerprint. Saved history identifies `native_root_revision_id`. Migration roots keep their existing API fields and format.
- Creation writes L5 to a temporary file, reopens and validates the root, checks SQLite and publishes without replacement. An existing database or sidecar blocks the operation. No Gen I Run database, stock Saved chain, L2 store, conversion or numbering offset is created. The L5 runtime inherits command logic from L2Runtime. Its transient in-memory SQL projection uses seven shared scope, prospect, ranking and Entry tables. It does not initialize the stock schema or own Saved history.
- Follow-up work includes a direct empty Run, catalog-wide uniqueness, package application after creation, reviewed draw sources, and ordinary Admin/Viewer integration. This pilot supports one complete World at creation. It deliberately refuses unsupported references, composite setups and FAX Saved Draw adoption. No Gen I deletion, public distribution, schema conversion or workflow change is proposed.

## Checks

~~~sh
python -m pytest -q -o addopts= tests/api/test_gen2_native_creation.py
~~~

The W52 case uses CLI preview and creation, real loopback processes, the ordinary Week Transition Preview and Execute including retry, explicit Save, restart, Restore, a second restart and independent replay. The W61 case verifies same-input creation and transition parity, changed seed, ownership, no stock bootstrap, conflicting files and adversarially rehashed roots. No real tournament or season simulation is required. See the candidate PR for exact results and limitations.
