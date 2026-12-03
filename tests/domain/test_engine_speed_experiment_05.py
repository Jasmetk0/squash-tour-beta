"""Isolated round 5: warm/cold timing separation for real MatchEngine."""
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
def test_experiment_05_real_match_warm_probe(tmp_path, capsys):
    if sys.platform != 'linux':
        pytest.skip('Linux diagnostic; Windows compatibility is not established')
    for name in ('round5_match_probe.py', 'match_ab.py', 'native_adapter.py', 'mt_first_v2.c'):
        shutil.copyfile(DIAG / name, tmp_path / name)
    subprocess.run(['cc', '-O3', '-Wall', '-Wextra', '-Werror', '-fPIC', '-shared',
                    str(tmp_path / 'mt_first_v2.c'), '-o', str(tmp_path / 'mt_first_v2.so')],
                   check=True, timeout=30)
    rows = []
    for i in range(3):
        for mode in MODES[i:] + MODES[:i]:
            result = subprocess.run(
                [sys.executable, str(tmp_path / 'round5_match_probe.py'), '--repo-root', str(ROOT), '--mode', mode],
                cwd=ROOT, env={**os.environ, 'PYTHONHASHSEED': '0'},
                capture_output=True, text=True, timeout=120)
            with capsys.disabled():
                print('EXPERIMENT05_WARM_CHILD', mode, result.stdout, result.stderr, flush=True)
            assert result.returncode == 0, f'{mode} child failed'
            rows.append(json.loads(result.stdout.strip().splitlines()[-1]))
    assert len({r['fingerprint'] for r in rows}) == 1
    assert len({r['single_fingerprint'] for r in rows}) == 1
    assert all(r['matches'] == 3 and r['rally_events'] == 208
               and r['timed_matches'] == 6 and len(r['samples']) == 2 for r in rows)
    assert rows[0]['fingerprint'] == '239046bbd909d50e1dcb238beb7ced48a82c82459f993c16727c4d53a6396a73'
    assert all(len(r['transformed_sites']) == 7 for r in rows if r['mode'] != 'baseline')
    summary = {}
    for mode in MODES:
        group = [r for r in rows if r['mode'] == mode]
        summary[mode] = {
            'warm_wall_s': statistics.median(statistics.mean(s['wall_s'] for s in r['samples']) for r in group),
            'warm_cpu_s': statistics.median(statistics.mean(s['cpu_s'] for s in r['samples']) for r in group),
            **{key: statistics.median(r[key] for r in group)
               for key in ('setup_wall_s', 'setup_cpu_s', 'total_wall_s', 'total_cpu_s', 'peak_rss_kib')}}
    with capsys.disabled():
        print('EXPERIMENT05_WARM_SUMMARY', json.dumps(dict(medians=summary, fingerprint=rows[0]['fingerprint'],
              timed_matches=sum(r['timed_matches'] for r in rows), warmup_matches=sum(r['warmup_matches'] for r in rows))), flush=True)
