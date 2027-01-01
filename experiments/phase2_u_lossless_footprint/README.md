# U · lossless footprint laboratory · #2495

Private generated fixtures only. Integration HOLD. The lab lives on buuk and runs
against an **unmodified, separate I1** tree. Keep the two directories distinct.
No workflow, installed package, production file or career change is required.
Use Linux, Python 3.11 with I1's runtime and dev dependencies, SQLite dbstat
and optionally GCC 14. Do not set engine feature flags. Run in a shell with
the intended Python environment already activated.

```sh
# From lab/phase2-U-lossless-footprint
set -eu
U=$PWD/experiments/phase2_u_lossless_footprint
D=$(mktemp -d)
git fetch --no-tags origin coord/phase2-I-integration lab/phase2-X-storage-physical
git worktree add --detach "$D/i1" 836e2281ea38ac667b2d9be35febacff4c8d0d9d
cd "$D/i1"
export PYTHONPATH="$U:$PWD/src:$PWD"
python -m pytest -o addopts= -q "$U"
for w in 61 52; do python "$U/fixtures.py" "$D" "$w"; done
python "$U/account.py" "$D/w61.sqlite" --players 24 --weeks 4 > "$D/w61.json"
python "$U/account.py" "$D/w52.sqlite" --players 128 --weeks 5 > "$D/w52.json"
g++ -std=c++17 -O3 -fPIC -shared -fvisibility=hidden -Wall -Wextra -Wconversion -Werror -pedantic "$U/restore.cpp" -o "$D/native.so"
U_NATIVE="$D/native.so" python -m pytest -o addopts= -q "$U"
for w in 61 52; do
  U_NATIVE="$D/native.so" python "$U/prove.py" "$D/w$w.sqlite" "$D/final$w" > "$D/proof$w.json"
done
python "$U/bench.py" "$D/w61.sqlite" > "$D/python.json"
U_NATIVE="$D/native.so" python "$U/bench.py" "$D/w61.sqlite" > "$D/native.json"
```

Omit the compiler and U_NATIVE assignments for Python-only reproduction.
Each fixture uses the exact small X builder via git show. X is test input,
never runtime code. Preserve its pinned git object. W52 ends at W5 on the
published branch with two more branches. W61 ends at W4. The week and
initial-player denominators describe that published scenario. Distinct slots
also include other futures. All measurements here are short, synthetic cases.

For [FAX5](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52846958979/artifacts/18282813937)
use `python "$U/fax.py" /path/to/original.zip`. Its checked aggregates remain in
[evidence/fax.json](evidence/fax.json) even if GitHub expires the download.
No rerun needed. See [accounting](ACCOUNT.md), [filters](VARIANTS.md),
[native boundary](NATIVE.md) and [independent tests](ORACLE.md).
