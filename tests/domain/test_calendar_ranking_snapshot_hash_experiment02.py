"""Bounded snapshot hashing preserves the canonical serializer and loader."""
import pytest
from beta_engine.domain.rankings.calendar_official import (
    CalendarOfficialRankingSnapshot, _hash, calculate_calendar_official_ranking,
    load_calendar_official_ranking_candidate,
)
from beta_engine.domain.replay_scope import replay_value_scope
from test_calendar_ranking_zeros_experiment02 import inputs, zero

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize('count', [0, 1, 127, 128, 129, 257])
def test_exact_snapshot_hash(count):
    kw = inputs()
    snap = calculate_calendar_official_ranking(**kw, disciplinary_zeros=(zero('ž😀'),))
    rows = []
    for i in range(count):
        source = snap.rows[0 if i % 2 == 0 else 1]
        pid = f'{source.player_id}-{i}-ž😀\n"\\'
        rows.append(source.model_copy(update={
            'player_id': pid,
            'counted_results': tuple(r.model_copy(update={'player_id': pid, 'source_fingerprint': 'x\x00\t😀'}) for r in source.counted_results),
            'disciplinary_zeros': tuple(z.model_copy(update={'player_id': pid, 'zero_id': f'{z.zero_id}-{i}'}) for z in source.disciplinary_zeros),
        }))
    rows.sort(key=lambda r: -r.points)
    rows = tuple(r.model_copy(update={'rank': i+1}) for i, r in enumerate(rows))
    snap = CalendarOfficialRankingSnapshot.model_validate_json(snap.model_copy(update={'rows': rows}).model_dump_json())
    expected = _hash(snap.model_dump(mode='json'))
    assert snap.fingerprint == expected
    with replay_value_scope():
        assert snap.fingerprint == expected
        assert snap.fingerprint == expected
    assert load_calendar_official_ranking_candidate(snap.model_dump_json(), expected_fingerprint=expected,
        run_id=snap.run_id, branch_id=snap.branch_id, week=snap.week, run_calendar=kw['run_calendar']) == snap
    with pytest.raises(ValueError, match='fingerprint mismatch'):
        load_calendar_official_ranking_candidate(snap.model_dump_json(), expected_fingerprint='f'*64,
            run_id=snap.run_id, branch_id=snap.branch_id, week=snap.week, run_calendar=kw['run_calendar'])


def test_subclass_and_unchecked_list_fall_back():
    class Extended(CalendarOfficialRankingSnapshot):
        extra_label: str = 'ž'
    snap = calculate_calendar_official_ranking(**inputs())
    ext = Extended.model_validate_json(snap.model_dump_json())
    assert ext.fingerprint == _hash(ext.model_dump(mode='json'))
    unchecked = snap.model_copy(update={'rows': list(snap.rows)})
    assert unchecked.fingerprint == _hash(unchecked.model_dump(mode='json'))
