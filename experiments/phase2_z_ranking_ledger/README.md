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
