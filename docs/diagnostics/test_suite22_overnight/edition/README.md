# Playing new editions following a Saved v2 to L5 migration

This is a diagnostic for synthetic data. It adds no pytest node, gate, scheduling policy or production change. It extends the question studied in #2221 at `72c4602a4be85dae75602747ee0a2aecc2955d00`. That paired test plays draws created **before** migration. Here the two Admin paths create the new editions using their own subsequent Saved identities.

The [recorded results](RESULTS.md) include two controlled Restore experiments. The live checks report discrepancies. The offline verifier passes only when the archive preserves them.

## Protocol

1. Use the #2221 W6 three-season Saved v2 and L5/K-27 pair through the first rollover. Verify the persisted first season in a fresh interpreter. Cold reads must reproduce both views under the original draft counter rule.
2. Run the unmodified two-edition `plan_second_season` via both real HTTP servers. Preserve each source HEAD, the seven Saves, ranking data, the six-week validity period and both point tables. Keep the known S2W2 `saved_completed_seasons` difference observable.
3. Attempt a separate migration from a SQLite backup of the actual drawn stock S2W4. This gives a control with the **same** creation and first-play sources as stock. A rejected migration is recorded separately. It cannot support a parity claim.
4. Through the existing Preview, Execute, Save and Inspect operations, play two slots, confirm both results and perform the S2W5 Week Transition. Reopen, replay L5 from its migration revision without an anchor, then check stored records and full checkpoint fingerprints in another interpreter.
5. Compare complete hashes alongside narrower fields. Compare the rally facts separately from their hash chain. Compute W6 development rolls independently from each real S2W4 checkpoint and compare them with the persisted players. Local HEADs and Tour fingerprints stay intact. No normalization of the checkpoint is allowed.

## Reproduce

Run from a clean checkout with the same source outside `docs` as the pin above, an empty scratch directory, Linux CPython 3.11.16, the locked Fast CI dependencies, OpenSSL libcrypto and loopback access. Use the default engine environment except for the worker setting below. No existing career is required. Write all outputs outside the checkout.

```sh
D=docs/diagnostics/test_suite22_overnight/edition
work=$(mktemp -d)
export TMPDIR="$work" PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0 PYTHONDONTWRITEBYTECODE=1
python "$D/edition_probe.py" "$work/capture"
python "$D/edition_controls.py" "$work/capture" > "$work/controls.json"
python "$D/edition_history.py" "$work/capture" "$work/report.json"
```

The default probe prepares a new pair via `gen2_season_pair.prepare_pair` and `play_to_boundary`. Its optional `--reference` argument accepts only the exact five archived S2W1 inputs pinned in the probe. It reads those inputs as files, rejects pending WAL and rollback content, checks the sidecar manifests before and after, and gives SQLite only private copies. Generated revision IDs can change on every run, including subsequent Saves when using archived S2W1 inputs. Compare facts **within** each run.

A complete probe exits zero. The controls alter only in-memory copies of real client responses. The history check exits one with an `EDITION_PARITY` record and a report when it finds a difference or lacks the remigration control. A nonzero exit without that record is an incomplete experiment and requires separate investigation. Store raw traces and disposable databases outside version control.

## Additional checks

After the paired run above, the diagnostics in this directory can be run against the private captures. Keep the assertion settings and environment. Check the report marker first, because an exception also produces a nonzero exit.

```sh
python "$D/edition_receipts.py" "$work/capture" "$work/report.json" > "$work/receipts.json"
python "$D/edition_fields.py" "$work/capture" "$work/report.json" > "$work/fields.json"
python "$D/edition_restore.py" "$work/capture" "$work/restores"
```

* The receipt audit compares Save responses with all twelve new Saved v2 envelopes, twelve L5 headers and five remigrated L5 headers. It checks kind, sequence, parent, content digest, branch, run and checkpoint. It compares logical command payloads separately from the three preconditions verified against each real readback. It checks the previous public rank as tie breaker for these awards.
* The field audit reads the full signed checkpoint again in read-only mode. It compares the two slots, subsequent transition and latest publication leaf by leaf, including arrays in order. Any difference in JSON structure or value kind fails the check. The inputs to the development calculation include the pre-transition values, per-player residual threshold and directions in sorted attribute order.
* The Restore diagnostic uses the same `L5Runtime.restore` interface as `tests/api/test_gen2_season_parity.py`. It tests three isolated copies of the completed S2W5 control. It first rejects a nonexistent ancestor. It then restores the authentic S2W4 migration revision using the IDs `restored-s2w4-a`, `restored-s2w4-b`, `restored-s2w4-a` in separate stores. The service creates all later Save IDs normally. Each initial HTTP view must equal the original drawn view with only the reported HEAD changed. Each trial repeats all five operations, cold reopen, history inspection, mutation checks and a new replay from migration. A complete Restore run emits `EDITION_RESTORE`. Its exit is one when it detects a development difference.
* A second intervention can isolate the creation source after the first one reproduces a development difference. Run `python "$D/edition_creation.py" "$work/capture" "$work/creation"` on the same original capture. This time start from copies of the L5 ledger, restore the saved first creation under `creation-a`, `creation-b`, `creation-a`, and replay the ten remaining planning commands with locally authenticated expectations. Save an actual first slot, restore its drawn parent under the same `restored-common-play` ID in each store, then repeat the full play sequence. The complete pre-schedule inputs of the first slot must differ in precisely one creation source. The report marker is `EDITION_CREATION`. Only the two caller-specified Restore IDs are supplied explicitly. Normal Saves keep their own generated IDs.

The archived scripts can also be pointed at a clean checkout of the pinned #2221 source if the evidence is read from a later documentation branch. In that case use an absolute `D` for the scripts and run the measurement commands from the pinned checkout. The immutable archived S2W1 inputs are identified by digest. The default fresh run rebuilds them using new identities.
