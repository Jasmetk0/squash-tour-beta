"""Short diagnostic on the isolated DO NOT MERGE experiment branch only."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
DIAG = ROOT / 'docs/diagnostics/engine_speed_05'
MODES = ('baseline', 'scratch', 'native-v2')


@pytest.mark.pr_critical
def test_experiment_05_real_match_probe(tmp_path, capsys):
    if sys.platform != 'linux':
        pytest.skip('Linux diagnostic; Windows compatibility is not established')
    # Build only in a disposable directory; never write into tracked sources.
    for name in ('round4_match_probe.py', 'match_ab.py', 'native_adapter.py', 'mt_first_v2.c'):
        shutil.copyfile(DIAG / name, tmp_path / name)
    subprocess.run(['cc', '-O3', '-Wall', '-Wextra', '-Werror', '-fPIC', '-shared',
                    str(tmp_path / 'mt_first_v2.c'), '-o', str(tmp_path / 'mt_first_v2.so')],
                   check=True, timeout=30)

    def run(mode):
        cmd = [sys.executable, str(tmp_path / 'round4_match_probe.py'), '--repo-root', str(ROOT), '--mode', mode]
        result = subprocess.run(cmd, cwd=ROOT, env={**os.environ, 'PYTHONHASHSEED': '0'},
                                capture_output=True, text=True, timeout=120)
        with capsys.disabled():
            print('EXPERIMENT05_CHILD', mode, result.stdout, result.stderr, flush=True)
        assert result.returncode == 0, f'{mode} child failed'
        return json.loads(result.stdout.strip().splitlines()[-1])

    rows = []
    for i in range(3):
        for mode in MODES[i:] + MODES[:i]:
            rows.append(run(mode))
    profile = run('profile')
    all_rows = rows + [profile]
    assert all(r['matches'] == 3 and r['rally_events'] > 0 for r in all_rows)
    assert len({r['rally_events'] for r in all_rows}) == 1
    assert len({r['fingerprint'] for r in all_rows}) == 1
    assert len({r['single_fingerprint'] for r in all_rows}) == 1
    # A match fingerprint agreement is necessary, not a latency threshold.
    counts = {r['transformed_draws'] for r in rows if r['mode'] != 'baseline'}
    assert len(counts) == 1 and next(iter(counts)) > 0
    summary = {mode: {key: statistics.median(r[key] for r in rows if r['mode'] == mode)
                      for key in ('work_wall_s', 'work_cpu_s', 'total_wall_s', 'total_cpu_s', 'peak_rss_kib')}
               for mode in MODES}
    with capsys.disabled():
        print('EXPERIMENT05_SUMMARY', json.dumps(dict(medians=summary, fingerprint=rows[0]['fingerprint'],
              rally_events=rows[0]['rally_events'], transformed_draws=next(iter(counts)))), flush=True)
