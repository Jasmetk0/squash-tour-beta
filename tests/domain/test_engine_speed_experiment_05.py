"""Isolated round 6: balanced warm real-match comparison, Python only."""
from __future__ import annotations

import itertools
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
DIAG = ROOT / 'docs/diagnostics/engine_speed_05'
MODES = ('baseline', 'direct', 'scratch')
GOLDEN = 'ad84a849b87cb0647d3f3e305e4f1d7100f243bfc9e349058bd1b9ee506faeda'


@pytest.mark.pr_critical
def test_experiment_05_balanced_python_probe(capsys):
    if sys.platform != 'linux':
        pytest.skip('Linux diagnostic; portability not established')
    blocks = []
    # All six permutations; every mode occupies every order position twice.
    for block, order in enumerate(itertools.permutations(MODES)):
        group = {}
        for mode in order:
            result = subprocess.run(
                [sys.executable, str(DIAG / 'round6_match_probe.py'), '--repo-root', str(ROOT), '--mode', mode],
                cwd=ROOT, env={**os.environ, 'PYTHONHASHSEED': '0', 'PYTHONDONTWRITEBYTECODE': '1'},
                capture_output=True, text=True, timeout=120)
            with capsys.disabled():
                print('EXPERIMENT05_BALANCED_CHILD', block, mode, result.stdout, result.stderr, flush=True)
            assert result.returncode == 0, f'{mode} child failed'
            row = json.loads(result.stdout.strip().splitlines()[-1])
            assert row['mode'] == mode
            assert row['fingerprint'] == GOLDEN
            assert row['matches'] == row['timed_matches'] == row['warmup_matches'] == 6
            assert len(row['samples']) == 1 and row['rally_events'] > 0
            assert len(row['transformed_sites']) == (0 if mode == 'baseline' else 7)
            group[mode] = row
        blocks.append(group)
    assert len({r['rally_events'] for group in blocks for r in group.values()}) == 1
    medians = {}
    for mode in MODES:
        group = [block[mode] for block in blocks]
        medians[mode] = {
            'warm_wall_s': statistics.median(r['samples'][0]['wall_s'] for r in group),
            'warm_cpu_s': statistics.median(r['samples'][0]['cpu_s'] for r in group),
            **{key: statistics.median(r[key] for r in group)
               for key in ('setup_wall_s', 'setup_cpu_s', 'total_wall_s', 'total_cpu_s', 'peak_rss_kib')}}
    comparisons = {}
    for reference in ('baseline', 'direct'):
        ratios = [g['scratch']['samples'][0]['wall_s'] / g[reference]['samples'][0]['wall_s'] for g in blocks]
        comparisons[reference] = dict(ratios=ratios, median_ratio=statistics.median(ratios),
                                      wins=sum(r < 1 for r in ratios))
    # Screening criterion, not a timing-dependent CI assertion.
    promising = all(x['median_ratio'] <= .97 and x['wins'] >= 5 for x in comparisons.values())
    with capsys.disabled():
        print('EXPERIMENT05_BALANCED_SUMMARY', json.dumps(dict(
            medians=medians, comparisons=comparisons, screening_pass=promising,
            fingerprint=GOLDEN, rally_events=blocks[0]['baseline']['rally_events'],
            timed_matches=108, warmup_matches=108)), flush=True)
