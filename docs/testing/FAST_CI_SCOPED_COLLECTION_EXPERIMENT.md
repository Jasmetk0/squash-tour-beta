# Fast CI scoped pytest collection experiment

**Evidence only.** No active workflow or planner change, hosted run, or production
acceptance. This tests whether two actual planned shards can collect from their
assigned module files instead of rediscovering the whole backend test tree.

## Observed on the exact candidate

- Checkout: `f20953f7fae1a2d8aca6fa45407810b637a096f5`.
- Linux, repository Fast CI lock, CPython 3.11.18, pull-request selection,
  current weighted module plan for 13 shards, including its resolved shared
  fixture consumers. All subprocesses were fresh, low priority, and sharing
  an active machine; these are exploratory observations, not paired benchmarks.
- A single unpartitioned `--collect-only` retained all **5,159** frozen witness
  IDs. The 13 planned rosters covered all **5,279** selected IDs without overlap.
- Shard 0 is the long native tournament closure module; shard 8 has the most
  files in this plan. Both targeted collections exactly matched the ordered IDs,
  the resolved fixture-name sequences, and marker-name membership of their
  projection from the full collection.

| Collection | Selected cases | Selected files | Collection wall | Pytest wall | Peak RSS |
|---|---:|---:|---:|---:|---:|
| Unpartitioned | 5,279 | 581 | 56.704300 s | 58.506536 s | 357,680 KiB |
| Shard 0 only | 2 | 1 | 7.791331 s | 9.023761 s | 211,736 KiB |
| Shard 8 only | 425 | 52 | 15.562408 s | 16.691138 s | 262,812 KiB |

Ordered-signature SHA-256 (JSON encoding in the script): full
`62a6b8424535ba5d52a49587d3bb74427a9652ecff17bb152735df0cee5974a0`,
shard 0 `1ca07e52105d3d197384298d54334a04a327e0ebb9c8ea8aa4b7f4a0beadd8e0`,
shard 8 `8a30d8c5636779c7cf575ba004543d296153791c6de8eb98b82443853f0d19dc`.

The other eleven narrowed collections were not run. No test cases were executed,
and no claim is made about hosted speed, peak memory during execution, fixture
values or side effects, actual outcomes, nor phase/skip parity. Module imports,
conftest registration and plugin behavior can differ under a smaller discovery
root even when these case signatures match. Do not copy these times forward to a
later checkout or treat historical runner-minute totals as savings.

## If prototyping execution later

1. Keep one full planner and witness check. Publish an immutable versioned plan
   from its audited selection, bound to the exact run, attempt, merge SHA,
   head/base, lock, settings, and accepted runner identity. Record each shard's
   exact ordered nodes as well as modules and prove disjoint coverage. Do not
   recalculate allocation from the subset.
2. Run only the explicitly assigned tracked module files (no symlinks or
   inferred dependencies), in their first appearance order in the full
   selection. Check the exact ordered roster inside the actual execution's
   pytest collection hook **before** starting cases; don't add another
   collect-only process per shard. Missing, stale, malformed or mismatched
   identity/selection is not a successful receipt.
3. Preserve the existing checks for execution phases, skip reasons, settings,
   witness, whole modules, aggregate counts and outcome publication. In a
   partial retry, strictly bind retained successful jobs to the same immutable
   plan and checkout; a later changed plan cannot borrow old shard receipts.
4. Before proposing the workflow change, independently compare execution on
   representative modules of a broad and heavy shard and then seek approval
   for a small exact-checkout hosted comparison. Count artifact transfer and
   collection separately. No automatic matrix or new required protection.

## Reproduce the local observation

From the repository root at the pinned checkout, use an already installed
locked Python 3.11.18 environment and copy the following script to a fresh
private scratch directory outside the checkout. The script reuses the real
planner functions. It writes one approximately 1 MiB `roster.json` beside
itself and doesn't run or modify the test tree. The lock and Git checkout
must be independently validated before interpreting a reproduction; this
timing probe is **not** the production CI attestor.

```bash
PY=/path/to/locked-venv/bin/python
PROBE=/path/to/scratch/collect.py
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1 GITHUB_EVENT_NAME=pull_request
for part in full 0 8; do
  nice -n 10 "$PY" -B "$PROBE" "$part" > "/path/to/scratch/$part.log" 2>&1 || exit
  grep '^COLLECTION_PROBE' "/path/to/scratch/$part.log"
done
```

```python
from __future__ import annotations
from collections import Counter
import hashlib, json, os, resource, sys, time
from pathlib import Path
import pytest

root = Path.cwd()
sys.path.insert(0, str(root))
from tools.run_pr_critical_shard import assign_modules, shared_consumers

source = Path(__file__).parent
sample = sys.argv[1]
plan = json.loads((source / "roster.json").read_text()) if sample != "full" else None
base = ["-m", "pr_critical", "-o", "addopts=", "--collect-only", "-qq",
        "-p", "no:cacheprovider", "--maxfail=1"]

class Observe:
    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection(self):
        started = time.perf_counter()
        try:
            return (yield)
        finally:
            self.collection = time.perf_counter() - started

    @pytest.hookimpl(trylast=True)
    def pytest_collection_finish(self, session):
        self.items = [[item.nodeid, list(item.fixturenames), sorted({mark.name for mark in item.iter_markers()})]
                      for item in session.items]
        self.modules = list(dict.fromkeys(item[0].split("::",1)[0] for item in self.items))
        if plan is None:
            weights = json.loads((root / "tools/fast_ci_observed_module_seconds.json").read_text())
            measured = {mod:(cases, seconds) for mod,(cases,seconds) in weights["measurements"].items()}
            allocated = assign_modules(Counter(i[0].split("::",1)[0] for i in self.items), 13,
                                       measured=measured, consumers=shared_consumers(session.items))
            self.plan = [dict(modules=[m for m in self.modules if m in group],
                              items=[i for i in self.items if i[0].split("::",1)[0] in group])
                         for group in allocated]
            union = [item[0] for part in self.plan for item in part["items"]]
            assert len(union) == len(set(union)) == len(self.items)
            assert set(union) == {i[0] for i in self.items}
            full_items = {i[0] for i in self.items}
            witness = json.loads((root / "tools/fast_ci_critical_witness.json").read_text())
            if not isinstance(witness, list):
                witness = witness["node_ids"]
            assert set(witness) <= full_items
            (source / "roster.json").write_text(json.dumps(self.plan))

observer = Observe()
if plan is not None:
    modules = plan[int(sample)]["modules"]
    assert modules and len(modules) == len(set(modules))
    assert all(m.startswith("tests/") and m.endswith(".py") and (root/m).is_file()
               and not (root/m).is_symlink() for m in modules)
else:
    modules = []
start = time.perf_counter()
answer = pytest.main([*base, *modules], plugins=[observer])
assert answer == pytest.ExitCode.OK, answer
match = plan is None or observer.items == plan[int(sample)]["items"]
report = {
    "sample":sample, "cases":len(observer.items), "files":len(observer.modules),
    "collection_seconds":round(observer.collection,6), "pytest_wall_seconds":round(time.perf_counter() - start,6),
    "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    "ordered_structure_sha256":hashlib.sha256(json.dumps(observer.items).encode()).hexdigest(),
    "exact_order_ids_fixtures_markers":match,
}
print("COLLECTION_PROBE",json.dumps(report,sort_keys=True))
assert match
```
