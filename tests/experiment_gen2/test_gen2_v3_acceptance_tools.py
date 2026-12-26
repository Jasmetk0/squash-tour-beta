"""Small fail-closed checks for acceptance tooling. No season simulation."""

from unittest.mock import patch

import pytest

from tools.rng_v3.accept_fax import _complete
from tools.rng_v3.career_trial import _validate_request


def _finals():
    return dict(confirmed=True, participant_count=8, champion_player_id="winner", played_match_ids=list(range(15)),
                group_match_count=12, knockout_match_count=3)


def test_season_gate_rejects_partials():
    finals = _finals()
    counts = (75, 75, 5250)
    end = (1, 61)
    _complete(end, counts, finals, "ranking")
    _complete((2, 1), counts, finals, "ranking", rollover=True)
    with pytest.raises(ValueError):
        _complete(end, counts, finals, "ranking", rollover=True)
    for args in (
        ((2, 1), counts, finals, "ranking"),
        (end, counts, dict(finals, participant_count=7), "ranking"),
        ((0, 3), counts, finals, "ranking"),
        (end, counts, finals, None),
        (end, (75, 74, 5250), finals, "ranking"),
        (end, (75, 75, 0), finals, "ranking"),
        (end, counts, None, "ranking"),
        (end, counts, dict(finals, confirmed=False), "ranking"),
        (end, counts, dict(finals, champion_player_id=None), "ranking"),
        (end, counts, dict(finals, played_match_ids=list(range(14))), "ranking"),
        (end, counts, dict(finals, played_match_ids=[1] * 15), "ranking"),
        (end, counts, dict(finals, group_match_count=13), "ranking"),
    ):
        with pytest.raises(ValueError):
            _complete(*args)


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
