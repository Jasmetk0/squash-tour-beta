# Gen II internal Tour runs

For a new small configured career use the [direct L5 creation pilot](GEN2_NATIVE_CREATION.md). For an existing supported Tour prepared in standard Admin, use the separate migration path below. Save a native shared-slot checkpoint (v13) and Tour authority (v5) on the Branch you want to use. The original Gen I database remains the starting point for migrations and for Gen I operation.

The default writer is Python. See [the optional local C++17 writer](GEN2_HYBRID.md) for verified builds, installation and rollback.

Set the Run, Branch and Saved head from Admin. The commands below use the repository virtual environment and an editable installation.

~~~sh
python -m beta_engine.experiment_gen2.internal migrate run.sqlite run.gen2.sqlite \
  --run RUN_ID --branch BRANCH_ID --saved-head SAVED_REVISION_ID

python -m beta_engine.experiment_gen2.internal serve run.gen2.sqlite \
  --run RUN_ID --branch BRANCH_ID

python -m beta_engine.experiment_gen2.internal audit run.gen2.sqlite \
  --run RUN_ID --branch BRANCH_ID
~~~

`serve` defaults to Gen II and starts a dedicated loopback process. Its API exposes the selected Branch's Calendar Tour inspection, command Preview, Execute and Save. Supported development workflows can target those endpoints. General Run management, package editing, the complete Admin and Viewer still use the standard process. The initial reference environment is Linux with an available OpenSSL `libcrypto`.

The migration authenticates the selected clean Saved head and materializes a distinct SQLite file. The two stores then have independent histories. To return to Gen I, stop the Gen II process and open the original database. This resumes its own Saved history. Gen II changes stay in their Gen II file.

~~~sh
python -m beta_engine.experiment_gen2.internal serve run.sqlite --engine gen1
~~~

The integration starts with L5/K-27 and an isolated process. The internal check covers a native Run built through the real Admin, exact first-slot comparison, explicit Save, process restart, migration refusal with a dirty draft, and replay from the migration root. Release acceptance for full FAX and ATP seasons is tracked separately.

## Closed Edition evidence in the internal Admin

The Calendar Tour inspection and Execute with `include_inspection=true` also
return completed matches, stage results and point contributions after the
Edition leaves the live window. The `state` object remains the working L5
window. Use `edition_evidence` to look up played editions and `contributions`
for the current status of published points. No extra history is inserted into
Preview, simulation, Save or replay.

On the first inspection of a closed prefix the Admin reads authenticated
competition records by week. It retains only the small display summaries
and point results. The next inspection can reuse them when the directory
is unchanged, and an append loads the new payloads. A restore, process restart
or external SQLite write forces a fresh read. Contribution status is evaluated
against the inspected week and ranking every time. The response itself grows
with the number of played editions. There is no new database format.
