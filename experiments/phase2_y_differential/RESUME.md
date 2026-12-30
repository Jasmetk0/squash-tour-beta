# Reproduce Phase II Y

Review-only branch `lab/phase2-Y-differential-engine`. Integration and any
external release remain on hold. The laboratory has no production dependencies
in the reverse direction. Discard these experiments simply by returning to
the unmodified base in a separate workspace. Do not copy a temporary store
into a live installation.

Use a separate Y checkout of this branch with the local history of both
#2478 and #2487. The manifest's `builds` maps each environment fingerprint to
the exact lab commit. For byte-for-byte evidence use that commit and its
recorded engine pins. Later code adds explicit input arguments, so lengths
and fingerprints can differ from earlier traces while the Saved root remains
unchanged. No GitHub workflow is needed.

## Focused checks

Run in a project development environment from the Y root. On Windows, use
an ordinary local terminal with access to private temporary directories.
Use a fresh private pytest path if setting `--basetemp`. Pytest clears a
pre-existing base directory.

```powershell
$env:PYTHONPATH="src;."
$env:PYTHONDONTWRITEBYTECODE="1"
$env:SQUASH_GEN2_NATIVE="0"
$env:BETA_ENGINE_MATCH_WORKERS="0"
python -B -m pytest -p no:cacheprovider -o addopts= -q --tb=short experiments/phase2_y_differential/tests
python -B -m ruff check --no-cache experiments/phase2_y_differential
python -B -m ruff format --check --no-cache experiments/phase2_y_differential
git diff --check ecdf78ffa25f32352c27218dd91f1fd3f3369db0 HEAD
git diff --name-status ecdf78ffa25f32352c27218dd91f1fd3f3369db0 HEAD
git diff --exit-code ecdf78ffa25f32352c27218dd91f1fd3f3369db0 HEAD -- . ':(exclude)experiments/phase2_y_differential/**'
```

Use a colon between the two PYTHONPATH entries on POSIX. The controller
uses Git archives and its own explicit import roots. Run the following
commands individually. Some are expected to return a nonzero exit code.

```sh
python -B -m experiments.phase2_y_differential quick --pairs 2 --name aa
python -B -m experiments.phase2_y_differential medium --b fast --pairs 2 --diff-bench --name profile
python -B -m experiments.phase2_y_differential replay --b fast --name replay
python -B -m experiments.phase2_y_differential medium --generate 7 --b-ref a67574fa6f28b89820ff3126b68d9f07d05cae7f --name cross
python -B -m experiments.phase2_y_differential experiments/phase2_y_differential/corpus/prefix.json --pairs 2 --name short_clean
python -B -m experiments.phase2_y_differential experiments/phase2_y_differential/corpus/prefix.json --fault reread --pairs 2 --name short_bad
python -B -m experiments.phase2_y_differential replay --fault reread --pairs 2 --name replay_bad
```

Expected differential failures and diagnostic controls follow.

```sh
python -B -m experiments.phase2_y_differential long --fault rng --shrink 24 --name reduce
python -B -m experiments.phase2_y_differential experiments/phase2_y_differential/corpus/minimized.json --fault rng --name witness_final
python -B -m experiments.phase2_y_differential medium --fault command --name command_final
python -B -m experiments.phase2_y_differential quick --fault incomplete --name incomplete
python -B -m experiments.phase2_y_differential quick --fault crash --name crash
python -B -m experiments.phase2_y_differential quick --fault timeout --timeout 12 --name timeout
python -B -m experiments.phase2_y_differential medium --disk-mib 1 --name disk
```

The timeout test assumes the control can finish within 12 seconds on the
host. A slow control will stop the pair first. The disk test relies on the
medium trace crossing 1 MiB. No real career is needed for either test.

To create a smaller report from a fresh workspace, supply each local run
label once. The exporter requires exactly one context per label. Keep
different revisions in different checkouts or use separate labels.

```sh
python -B -m experiments.phase2_y_differential.evidence aa profile replay cross reduce short_clean short_bad replay_bad
```

For the full set of experiment invocations read the `argv` arrays in
[manifest.json](manifest.json). Prefix each array with
`python -B -m experiments.phase2_y_differential`. The two hardening runs
`cut_final` and `disk_final` use the same commands with new local labels.
A complete run of the Y tests uses the CLI twice on fresh real pairs,
plus one cached comparison and an independent fresh control capture.
The original suite can separately verify the slot representation and
profile settings on the same pins.

```sh
python -B -m pytest -p no:cacheprovider -o addopts= -q tests/experiment_gen2/test_gen2_slot_bytes.py tests/experiment_gen2/test_performance_profile.py::test_the_profile_is_exactly_the_reviewed_set tests/experiment_gen2/test_performance_profile.py::test_every_switch_of_the_source_is_listed tests/experiment_gen2/test_performance_profile.py::test_the_runtime_and_its_helper_processes_receive_the_profile
```

## Next useful integration decision

A future opt-in local developer check could run the small case and the
known-bad reduced observation before a proposed optimization, then compare
a compatible candidate on the first affected operation. Keep all existing
test selection and release checks. No CI configuration was changed or
requested. The next expansion worth coordinating would be a short,
approved case with a known **real** regression and a clean counterpart.
Record its exact sporting contract and whether a small witness misses the
first divergence. C/I still own the separate long Replay failures. This
tool neither diagnoses them nor authorizes new full-volume runs.

Only synthetic internal developer evidence was used. No new historical
source, software dependency or asset was introduced. Private raw logs and
databases must stay local. The project-wide release review and explicit
owner approval remain separate.
