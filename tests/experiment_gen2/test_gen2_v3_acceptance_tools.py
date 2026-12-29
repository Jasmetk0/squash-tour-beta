"""Small fail-closed checks for acceptance tooling. No season simulation."""

from unittest.mock import patch

import pytest

from tools.rng_v3.accept_fax import _check_publication, _check_results
from tools.rng_v3.career_trial import _validate_request, measured


def _finals():
    return dict(confirmed=True, participant_count=8, champion_player_id="winner", played_match_ids=list(range(15)),
                group_match_count=12, knockout_match_count=3)


def test_publication_requires_the_requested_week_and_ranking():
    closing, opening = (1, 61), (2, 1)
    _check_publication(closing, "ranking", closing)
    _check_publication(opening, "ranking", opening)
    for week, ranking, expected in (
        (closing, "ranking", opening),
        (opening, "ranking", closing),
        ((0, 3), "ranking", closing),
        (closing, None, closing),
        (opening, None, opening),
    ):
        with pytest.raises(ValueError):
            _check_publication(week, ranking, expected)


def test_season_gate_rejects_partial_results():
    finals = _finals()
    counts = (75, 75, 5250)
    _check_results(counts, finals)
    for args in (
        (counts, dict(finals, participant_count=7)),
        ((75, 74, 5250), finals),
        ((75, 75, 0), finals),
        (counts, None),
        (counts, dict(finals, confirmed=False)),
        (counts, dict(finals, champion_player_id=None)),
        (counts, dict(finals, played_match_ids=list(range(14)))),
        (counts, dict(finals, played_match_ids=[1] * 15)),
        (counts, dict(finals, group_match_count=13)),
    ):
        with pytest.raises(ValueError):
            _check_results(*args)


def test_trial_records_interrupted_phase_and_propagates_error():
    report = {}
    with patch("tools.rng_v3.career_trial.peak_rss_kib", return_value=123):
        with pytest.raises(RuntimeError, match="interrupted"):
            with measured(report, "play"):
                raise RuntimeError("interrupted")
    count, wall, cpu, peak = report["play"]
    assert (count, peak) == (1, 123)
    assert wall >= 0 and cpu >= 0


def test_trial_has_fixed_child_arguments(tmp_path):
    import json
    from tools.rng_v3.career_trial import sample

    command = []
    owners = ["--help", "branch with spaces"]

    def capture(argv, *, input, env):
        command.append(tuple(argv))
        request = json.loads(input)
        stage, width, season, _, recorded = _validate_request(request)
        assert width == 52 and season is False
        assert recorded == ([] if stage == "create" else owners)
        return json.dumps(dict(owners=owners, native_rng=False, native_math=False, worker_matches=0))

    with patch("tools.rng_v3.career_trial.subprocess.check_output", capture):
        sample(52, False, False, False)
    assert len(command) == 3 and len(set(command)) == 1
    assert command[0][1:] == ("-m", "tools.rng_v3.career_trial", "--child")
    with pytest.raises(ValueError):
        _validate_request(dict(stage="--help", path=tmp_path, width=52, season=False, owners=[]))
