# Reproducing the storage fixture evidence

These probes target the test code before the documentation commit. Run from
two clean, complete worktrees checked out at the full pins below. They use
CPython on Linux, the same locked Fast CI environment and the repository
root as the working directory. The recorded results use Python 3.11.16,
SQLite 3.53.1 and pytest 9.2.0. An extra pytest plugin may affect fixtures
or markers. A change to the recorded selection should stop reconciliation.

Set `PY` to the absolute path of the locked interpreter, `REPLAY` to the
absolute path of [replay](replay/), and `CONTROL` and `CANDIDATE` to the two
worktree roots. Use an ordinary, private local filesystem for scratch space.
Reserve disk space for real test databases. Use a fresh output name on each
invocation. No probe needs the path to an existing career.

```bash
set -eu
A=ce315241646de4b2fc860a342f7bbdf1a0b31000
B=2a1f0b94faa7dc4ce779065df0e6f31e44596d51
SCRATCH=$(mktemp -d)
export PYTHONPATH=src:. PYTHONHASHSEED=0
export GITHUB_EVENT_NAME=storage_fixture_pair BETA_ENGINE_MATCH_WORKERS=0
cd "$CONTROL"
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/A1" --pin "$A" --mode forward --keep-input
cd "$CANDIDATE"
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/B1" --pin "$B" --mode forward
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/B2" --pin "$B" --mode reverse
cd "$CONTROL"
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/A2" --pin "$A" --mode reverse
cd "$CANDIDATE"
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/B3" --pin "$B" --mode single
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/B4" --pin "$B" --mode optin
```

The caller should start with the repository defaults for global-slot input
overrides and Saved storage. The driver refuses overrides and extra pytest
arguments, explicit plugin overrides, optimization flags, hidden index
entries and sparse checkouts. It verifies the Git tree, lock and exact
helper hashes again before accepting a donor. The `optin` mode selects Saved v2 in that process only.
The other W6 modes use the default Gen I inline storage. A plain `single`
run checks the health contract alone with a new real preparation.

The following groups are disjoint from the 18 original `forward` IDs and
from one another. [selection.json](replay/selection.json) maps the mode names
to zero-based indices into the original node, resolved fixture and marker
triples. These groups exercise the other 71 cases across the directly
affected modules. The `workflow` mode separately reproduces the 33 original
test IDs in paired workflow order. The modes `backup`, `w52` and `buttons`
are targeted subsets.

```bash
cd "$CANDIDATE"
for mode in api_rest memory verified infra canonical v2; do
  "$PY" "$REPLAY/run_contracts.py" "$SCRATCH/group-$mode" --pin "$B" --mode "$mode"
done
"$PY" -m pytest -o addopts= -q tests/api/test_storage_fault_seed.py \
  tests/infrastructure/test_storage_fault_paths.py tests/api/test_global_slot_seed.py
"$PY" tools/run_pr_critical_shard.py --audit \
  --telemetry-dir "$SCRATCH/critical" --github-output "$SCRATCH/partitions"
```

The collection audit computes a plan. Execution of the matrix remains a
separate verification.
The local comparison uses the paired fixture event name to avoid a changed-file
subset. Existing CI selection, retries, time limits and release controls remain
independent. The original 33-case comparison is also available through the
repository's existing `test-suite-storage-fixture.yml` manual dispatch.

## Fault and cost probes

The donor must be the output directory from a verified 18-case `forward` run
with `--keep-input` and 24 observed shared copies. The probe checks the
explicit donor revision, selected triples, statuses, environment, helper
fingerprints and input digest. It copies the donor into a new private file
before opening that file with SQLite. All changes happen in a disposable
directory. Existing output directories are refused. Keep the scratch
directory private for the whole comparison.

```bash
cd "$CONTROL"
"$PY" "$REPLAY/probe_seed.py" "$SCRATCH/WAL-A" --mode wal-control \
  --pin "$A" --donor "$SCRATCH/A1" --donor-pin "$A"
cd "$CANDIDATE"
"$PY" "$REPLAY/probe_seed.py" "$SCRATCH/WAL-B" --mode wal-sealed \
  --pin "$B" --donor "$SCRATCH/A1" --donor-pin "$A"
for leg in A1 B1 B2 A2; do
  case "$leg" in
    A*) cd "$CONTROL"; mode=copies-control; pin=$A ;;
    B*) cd "$CANDIDATE"; mode=copies-sealed; pin=$B ;;
  esac
  "$PY" "$REPLAY/probe_seed.py" "$SCRATCH/copies-$leg" --mode "$mode" \
    --pin "$pin" --donor "$SCRATCH/A1" --donor-pin "$A"
done
```

The WAL probe commits metadata and then an earlier existing Saved revision
as the branch head while keeping the writer open. It checks that the main
file hash remains stable, an earlier private copy remains intact, and the
later copy has the expected behavior for each variant. It also runs the
existing storage-health body through the real API and confirms whether a
fresh capture rejects the superseded head. Success in the control probe
means it reproduced the fault.

In the copy replay, `totals` sums acquisition, 24 real copies with VACUUM
and teardown in each process. Witness reads, external hashing, private
directory cleanup and source preparation are outside this sum. The broader
`wall_s` includes the probe's own checks. It still excludes production
setup. Only the complete pytest runs include producing a new W6 Run,
the additional HTTP Inspect in the sealed variant and process restarts.
These are diagnostic comparisons of a test fixture. Do not transfer a
passing verdict to another checkout.

## Literal paths and outcomes

Run the controls on the ordinary path and with a literal `#` in the private
pytest directory. The final invocation is an intentional failing baseline.
Run it separately when a nonzero exit would interrupt other work.

```bash
cd "$CONTROL"
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/plain-A" --pin "$A" --mode buttons
cd "$CANDIDATE"
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/plain-B" --pin "$B" --mode buttons
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/literal-B" --pin "$B" --mode buttons --literal
cd "$CONTROL"
"$PY" "$REPLAY/run_contracts.py" "$SCRATCH/literal-A" --pin "$A" --mode buttons --literal
```

Each launch writes its own selection, phase events and result when complete.
A nonzero pytest exit remains nonzero. The observer checks the order, all
three phases, absence of xfails and exact fixture dependencies. It permits
a call-phase skip only for one of the four named bounded-tmpfs cases with
the matching mount failure. Those skips stay visible. A missing result,
an incomplete phase or a mismatch is insufficient evidence.

`wall_s` in the pytest receipts measures the call to pytest including the
observer. CPU and block counts use the difference in Linux resource usage
for the process and reaped children. Peak RSS is a process high-water mark
in KiB. Child peak RSS reports only the largest child peak.
Do not sum fixture setup with pytest phases that already include it.
The local machine ran other work concurrently. Preserve and disclose CPU
affinity and process priority when repeating timings.

The setup observer times the fixture hook after prerequisite resolution.
The observations retain Linux `ru_inblock` and `ru_oublock` counters.
These are kernel resource-usage counters and do not measure the hardware
disk or bytes read by SQLite. Summed local CPU or wall seconds give no
hosted runner bill. The recorded fresh runs use Linux CPU 3 at ordinary
priority. The four same-image copy probes use CPU 4 at nice 10. Change
affinity to suit the available host and compare like with like.

[The execution register](runs.json) labels the earlier observer runs
as pilots. The 36 component cases belong to that set. The numbered
literal-path repetitions ending in `3`, both orders of the 18-case
comparison and all seven disjoint candidate cohorts use the final
four replay file hashes. The comparator verifies source, case identities,
fixture and marker names, phase outcomes and helper bytes before reusing
the donor image. The operator remains responsible for a trusted local
interpreter, installed package contents, environment and private checkout.
Changing the code, lock, interpreter or inputs requires new evidence.

## Optional later path-only evaluation

The unactivated path experiment is a different checkout from B. For that
evaluation only, set `PATH_EXPERIMENT` to its own clean, complete worktree
and `C` to the exact revision under review. Use the frozen observer files
and the same environment. The following selection covers the 61 original
IDs in the seven directly calling modules without passing a verdict from
B. The extra component controls must run there as well.

```bash
cd "$PATH_EXPERIMENT"
for mode in forward api_rest memory verified; do
  "$PY" "$REPLAY/run_contracts.py" "$SCRATCH/path-$mode" --pin "$C" --mode "$mode"
done
"$PY" -m pytest -o addopts= -q tests/infrastructure/test_storage_fault_copy.py \
  tests/infrastructure/test_storage_fault_paths.py tests/api/test_storage_fault_seed.py
```

The historical experiment was `ed3a848ab34eb67b75cd1698b12b87c5e7cb152f`.
Its recorded evidence covers only the smaller scope in
[experiment.json](experiment.json). A changed node triple requires new
review. Any protected-volume skip remains a gap in proving the ENOSPC path.

## Real mixed session

The mixed observer runs the storage-health case and an authenticated W52
sporting component Save case in a single new process. It records both
session images, checks that the W52 adapter returns its own input and
checks ID provider restoration. After the measured pytest interval it
passes the real W52 snapshot to the W6 copy boundary in a disposable
directory. It expects a calendar mismatch. The fresh W6 copy must succeed.
Only the two body executions contribute to the test count.

```bash
cd "$CANDIDATE"
"$PY" "$REPLAY/mixed_session.py" "$SCRATCH/mixed" --pin "$B" --mode mixed
```

The sum of image sizes is the count of retained database bytes. RSS
also includes Python, SQLite, application and test allocations. A module's
peak can differ from an entire shard's peak. The W52 setup inside the
adapter is nested, so its time must never be added to that adapter time.
