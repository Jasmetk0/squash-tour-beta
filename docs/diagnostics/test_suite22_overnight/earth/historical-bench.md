# Original observation wrapper

This is a historical source record for the ordinary-ID timing in
[baseline.json](baseline.json). The fenced block below preserves the exact
UTF-8 bytes of the original scratch script, including its final line feed.
Its SHA-256 is
`f659aa26c5d2bfaccb45798a8dfafd62c493587cabdb5995b3e436db0fa71562`.

For reproduction copy it to a new, private directory as `bench.py`. The
wrapper writes next to itself. Leave the pinned checkout unmodified. Run
from the control checkout with the environment described in the
[measurement protocol](README.md). Choose a fresh private directory for the
temporary pytest data.

```bash
export TMPDIR="$OUT/tmp"
taskset -c 0 "$PYTHON" "$OUT/bench.py" baseline -q -s -vv --durations=0 \
  tests/application/test_earth_world_package_run_integration.py::test_fifa_earth_small_run_can_fork_and_continue_independently \
  >"$OUT/baseline.log" 2>&1
```

The original wrapper produces system counters and the pytest exit status.
Middleware observations were extracted from the log and SQL statistics
were read separately from the synthetic database. The archived report
omits transient pathnames. The aligned comparison uses the other
instrumentation in this directory.

```python
from pathlib import Path
import os, sys, json, resource, time, subprocess, hashlib, platform, sqlite3
name = Path(__file__).with_name(sys.argv[1])
output = name.with_suffix('.json')
if output.exists(): raise ValueError(f"{name} already measured")
def read_git(*args): return subprocess.check_output(['git', *args],text=True).strip()
def io():
    return {k:int(v) for k,v in (line.split(':') for line in Path('/proc/self/io').read_text().splitlines())}
def get_file_hash(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
info = dict(sha=read_git('rev-parse','HEAD'),diff=read_git('status','--porcelain'),python=sys.version,sqlite=sqlite3.sqlite_version,platform=platform.platform(),cpu_model=next(row.split(':')[1].strip() for row in Path('/proc/cpuinfo').read_text().splitlines() if row.startswith('model name')),affinity=sorted(os.sched_getaffinity(0)),runner_sha256=get_file_hash(__file__), lock_sha256=get_file_hash('.github/requirements/fast-ci-linux.lock.txt'),argv=sys.argv[2:])
sys.path.insert(0,str(Path.cwd()))
initial_io=io()
t0=time.perf_counter()
c0=time.process_time()
try:
    import pytest
    rc=pytest.main(info['argv'])
    info['pytest_exit']=int(rc)
finally:
    info.update(wall_seconds=time.perf_counter()-t0,cpu_seconds=time.process_time()-c0)
    info.update(rss_max_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,proc_io={k:v-initial_io[k] for k,v in io().items()})
    output.write_text(json.dumps(info,indent=2)+'\n')
sys.exit(rc)
```
