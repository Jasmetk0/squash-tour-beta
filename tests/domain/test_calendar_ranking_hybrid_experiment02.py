"""The experimental size switch must preserve the exact hash at its boundary."""
import pytest
from beta_engine.domain.rankings import calendar_official as ranking
from test_calendar_ranking_zeros_experiment02 import inputs

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize('count,full_calls', [(2047, 1), (2048, 0), (2049, 0)])
def test_size_switch_hash_parity(monkeypatch, count, full_calls):
    snap = ranking.calculate_calendar_official_ranking(**inputs())
    rows = tuple(ranking.CalendarRankingRow(rank=i+1, player_id=f'p{i}-ž', points=0,
                                            counted_results=()) for i in range(count))
    snap = ranking.CalendarOfficialRankingSnapshot.model_validate_json(
        snap.model_copy(update={'rows': rows}).model_dump_json())
    original = ranking._hash
    expected = original(snap.model_dump(mode='json'))
    calls = []
    def counted(data):
        calls.append(True)
        return original(data)
    monkeypatch.setattr(ranking, '_hash', counted)
    assert snap.fingerprint == expected
    assert len(calls) == full_calls
