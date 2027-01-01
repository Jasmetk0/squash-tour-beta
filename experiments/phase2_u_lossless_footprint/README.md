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

## Follow-up and evidence

[Results](RESULTS.md) · [format](FORMAT.md) · [decision](INTEGRATION.md) ·
[offline HTML](evidence/report.html) · [native writer](ENCODE.md).
Download the HTML before opening it. No network service is needed. The
report is generated from the aggregate JSON in this directory.

Continue in the same shell after the first recipe. These are separate
experiments. Run timing series serially on an idle host. Inspect outputs
and exit codes before replacing any checked evidence. All generated
SQLite files, native binaries and transient traces stay outside Git.

```sh
U_NATIVE="$D/native.so" python "$U/query.py" "$D/w52.sqlite" "$D/final52" "$D/proof52.json" > "$D/query.json"
python "$U/window_probe.py" "$D/w61.sqlite" "$D/w52.sqlite" > "$D/windows.json"
python "$U/profile_slot.py" "$D/w61.sqlite" > "$D/profile.json"
for w in 61 52; do
  python "$U/anatomy.py" "$D/w$w.sqlite" > "$D/anatomy$w.json"
  python "$U/sharing.py" "$D/w$w.sqlite" > "$D/sharing$w.json"
done
U_NATIVE="$D/native.so" python "$U/scale.py" "$D/w61.sqlite" > "$D/scale.json"
g++ -std=c++17 -O3 -fPIC -shared -fvisibility=hidden -Wall -Wextra -Wconversion -Werror -pedantic "$U/separate.cpp" -o "$D/separate.so"
export U_NATIVE="$D/native.so" U_ENCODER="$D/separate.so"
for w in 61 52; do
  python "$U/advanced.py" "$D/w$w.sqlite" "$D/wide$w" > "$D/wide$w.json"
done
python "$U/bench.py" "$D/w61.sqlite" wide > "$D/fast.json"
python "$U/query.py" "$D/w52.sqlite" "$D/wide52" "$D/wide52.json" > "$D/fastquery.json"
for w in 61 52; do
  python "$U/hybrid.py" "$D/w$w.sqlite" "$D/hybrid$w" > "$D/hybrid$w.json"
  python "$U/pages.py" "$D/final$w/"*.ulab "$D/wide$w/"*.ulab "$D/hybrid$w/"*.ulab > "$D/pages$w.json"
done
python "$U/bench.py" "$D/w61.sqlite" hybrid > "$D/hybrid.json"
python "$U/encoder_pair.py" "$D/w52.sqlite" > "$D/encoder.json"
python -m pytest -o addopts= -q "$U"
unset U_NATIVE U_ENCODER
for w in 61 52; do
  python "$U/links.py" "$D/wide$w/wide.ulab" "$D/hybrid$w/hybrid.ulab" "$D/wide$w.json" "$D/hybrid$w.json" > "$D/links$w.json"
done
python "$U/report.py" > "$D/report.html"
cmp "$D/report.html" "$U/evidence/report.html"
# Optional UI check when Playwright and Chromium are already available
node "$U/check_report.cjs"
```

Recreate an offline report from the new series with the following command.
Copy the verified FAX aggregate first. The proof and page reports must come
from the same fixtures, SQLite, zlib, and corresponding capsule runs.

```sh
cp "$U/evidence/fax.json" "$D/fax.json"
python -c 'from pathlib import Path; import report,sys; print(report.render(Path(sys.argv[1])),end="")' "$D" > "$D/new.html"
```

The stock Portable selection was run separately on I1. These tests require
local loopback from the isolated cloud test processes.

```sh
python -m pytest -vv -rA \
 tests/experiment_gen2/test_gen2_portable_full_archive.py::test_full_archive_roundtrip_multi_branch_matches_and_continuation_parity \
 tests/experiment_gen2/test_gen2_portable_custom_and_compact.py::test_custom_export_transitive_dependencies_excludes_sibling_and_future_parent_work \
 tests/experiment_gen2/test_gen2_portable_custom_and_compact.py::test_compact_snapshot_of_primary_and_fork_drops_history_and_continues_with_exact_parity
```
