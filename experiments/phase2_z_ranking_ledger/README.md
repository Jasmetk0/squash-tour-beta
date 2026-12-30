# Phase II Z · exact ranking laboratory

Internal experiment for [#2494](https://github.com/Jasmetk0/squash-tour-beta/issues/2494). Integration HOLD.
Only this directory belongs to Z. No installation, product edits, background service,
private database, historical tennis data, or CI needed. Use disposable storage.

## Reference checkout and first run

Use an existing CPython 3.12 environment with the repository dependencies,
Pydantic 2.12.5 and pytest. On the measured Windows host, run the following in a
fresh Z worktree whose parent has no `i1` or `y` directory. I1 and Y2 commits
must be available locally. Do not mix the Z branch's engine with I1.

```powershell
git archive --format=zip -o ../ref.zip 836e2281ea38ac667b2d9be35febacff4c8d0d9d src tests scripts tools config pyproject.toml
python -m zipfile -e ../ref.zip ../i1
git archive --format=zip -o ../y.zip 43e940ba3d018c02669fb6ff0e34493ad9d63bcd experiments/phase2_y_differential
python -m zipfile -e ../y.zip ../y
$env:PYTHONPATH='../i1/src;../i1;.;../y'
$env:PYTHONHASHSEED='0'
$env:PYTHONUTF8='1'
$env:BETA_ENGINE_MATCH_WORKERS='0'
$env:SQUASH_GEN2_CPP_CANONICAL='off'
python -B -m pytest -p no:cacheprovider -o addopts= -q experiments/phase2_z_ranking_ledger
python -B -m experiments.phase2_z_ranking_ledger check --seeds 80
python -B -m experiments.phase2_z_ranking_ledger.engine ../cup52 stock 52 8
python -B -m experiments.phase2_z_ranking_ledger --out ../candidate.json evaluate ../cup52/case7.json --arm batch
```

The CLI checks four I1 source pins before evaluating the v1 envelope in
[inputs.py](inputs.py). This strict JSON interface is for resolved I1 models.
The separate [fixture stream](cases.py) also exercises malformed Python objects
that cannot round-trip through a public loader. The first failing seed, step and
field or byte offset identify the mismatch. [fixtures.json](fixtures.json) pins
inputs and outcomes. Comparisons use [full typed values and bytes](reference.py).
The [batch and rolling algorithms](ALGORITHMS.md) have no authority over history.

The engine probe loads Y2's Cup, trace and oracle as read-only code. It calls
I1 creation, Preview, Execute, Save and reopen on its own new SQLite file. The
only substitution is at the calculation function before L5 binds its normal
K-22 adapter. Additional scoped wrappers observe calls and capture immediate
outputs. No source tree patch. Timings are instrumented. Keep traces, databases
and case files local. See [engine.py](engine.py) for the complete adapter.

## Z3 to Z5 · serial reproduction

Keep the previous environment and use the explicit [local build](NATIVE.md).
The benchmark harness refuses to count an unavailable native writer. The
extension and its load receipt stay in the ignored `.local` directory. Do
not copy in a binary from another tree. Stock and the Python candidates can
run without Zig. Windows x64 is the measured platform.

```powershell
$z='experiments.phase2_z_ranking_ledger'
$zig=(Get-Command zig.exe).Source
python -B -m "$z.build_native" --zig $zig
python -B -m pytest -p no:cacheprovider -o addopts= -q -rs experiments/phase2_z_ranking_ledger
python -B -m $z check --arms batch heap ledger native --seeds 256
python -B -m $z check --arms batch heap ledger native --seeds 1024
New-Item -ItemType Directory -Path ../runs
foreach ($w in 52,61,4) {
    python -B -m "$z.paired" "../runs/paired$w" --weeks $w --arms batch ledger native
    if ($LASTEXITCODE -ne 0) { throw "incomplete pair" }
}
python -B -m "$z.evidence" ../runs/cup.json ../runs/paired52 ../runs/paired61 ../runs/paired4
python -B -m "$z.engine" ../runs/open stock 61 1040 short
python -B -m "$z.profile" ../runs/profile.json ../runs/paired52/stock/case7.json ../runs/open/case3.json ../runs/paired4/stock/case9.json
python -B -m "$z.bench" ../runs/small.json --input ../runs/paired52/stock/case7.json --calls 80
python -B -m "$z.bench" ../runs/opening.json --input ../runs/open/case3.json --calls 5
python -B -m "$z.bench" ../runs/deep.json --depth 10 --calls 2
python -B -m "$z.bench" ../runs/matrix.json --matrix
```

Use a new folder for each run. Call `engine` with `stock 61 8` or
`stock 4 8` for the other two initial observations in
[evidence/initial.json](evidence/initial.json). The engine module prints one
JSON object on stdout. All child arms use the active interpreter. Set
`PYTHONPATH` as shown above, with Y included for the engine probes. A ranking
input number is a zero-based observation inside one new process. Verify its
hash against the evidence before comparing timings. Both Preview and Execute
can generate a candidate at the same clock.

The serial supervisor checks free physical RAM and commit on Windows, disk
space, and a per-child time budget. It reserves extra capacity before larger
runs. Under pressure it stops the current child, and the matrix records a
stopped cell. The `completed` count must equal the length of `plan` in a
finished timing series. Neither synthetic generation nor these controls
alter the product's timeout or storage settings.

- [profile.py](profile.py) separately collects cProfile call edges,
  tracemalloc peaks, individual phase probes and a pure selection sweep.
- [bench.py](bench.py) measures complete candidate calls in fresh processes.
  The ordering string uses s for stock, b for batch, l for ledger and n for
  native. One process executes one arm. The matrix instead runs one process
  per cell with four sequential correctness checks. Its single samples are
  capacity diagnostics.
- [paired.py](paired.py) reuses the pinned Y2 comparison of full ordered
  frames. The Cup driver is used directly to reach W4 rollover and larger
  populations outside the original Y generator. It uses no Replay command.
- [RESULTS.md](RESULTS.md) records the observed hardware and scope.
  [INTEGRATION.md](INTEGRATION.md) records the decision and rollback boundary.

## Larger paired case and crossover

The second series uses the same fictional four-player tournament with a
1,040-person generated population. The W4 publication has 917 ranked players,
four results and a populated previous snapshot. It uses no historical package.
Run the following sequentially after the earlier setup.

```powershell
python -B -m "$z.paired" ../runs/large61 --weeks 61 --players 1040 --arms native
python -B -m "$z.evidence" ../runs/large61.json ../runs/large61 --arms native
python -B -m "$z.bench" ../runs/published.json --input ../runs/large61/stock/case7.json --calls 4
python -B -m "$z.bench" ../runs/century.json --depth 100 --calls 1 --order sssnnsnssn
python -B -m "$z.sweep" ../runs/sweep.json
```

All artifacts in [evidence](evidence/) are observations on this host.
Reproductions must match deterministic input and snapshot hashes. Elapsed
times, peak bytes, machine-local binary receipts and compiler timestamps can
differ. The strict input version is `z.input.v1`, the evaluated output is
`z.output.v1`. Both retain the nested I1 schemas. Pinned fixture hashes are
never a substitute for comparing the full current return values.
