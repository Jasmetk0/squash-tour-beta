"""Check input digest compatibility and unchanged candidate lineage."""
import hashlib
import json

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings import calendar_official as co
from beta_engine.domain.rankings.input_fingerprint import ranking_input_fingerprint
from beta_engine.domain.rankings.official import OfficialRankingPolicy


def old_hash(*, players, results, verified_zeros, run_calendar):
    return hashlib.sha256(json.dumps({
        **({"disciplinary_zeros": [z.model_dump(mode="json") for z in sorted(verified_zeros, key=lambda x: x.zero_id)]} if verified_zeros else {}),
        "players": [p.model_dump(mode="json") for p in sorted(players, key=lambda x: x.player_id)],
        "results": [r.model_dump(mode="json") for r in sorted(results, key=lambda x: (x.edition_id, x.player_id))],
        "run_calendar": run_calendar,
    }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@pytest.mark.parametrize("n", [0, 1, 127, 128, 129, 255, 256, 257])
@pytest.mark.parametrize("with_zero", [False, True])
def test_digest_and_candidate_lineage(monkeypatch, n, with_zero):
    clock = RunCalendar.earth_default()
    def w(week):
        return co.CalendarRankingWeek(season_index=0, week=week)
    pid = 'hráč 😀"'
    players = (co.CalendarRankingPlayer(player_id=pid, tie_break_token="t", tour_entry_week=w(1)),)
    results = tuple(co.CalendarRankingResult(
        edition_id=f"e{i}", player_id=pid, source_fingerprint=f"source{i}",
        completed_week=w(1), first_publication_week=w(2),
        main_points=i, ranked=i%3!=0, validity_weeks=None if i%2 else 52,
    ) for i in reversed(range(n)))
    zeros = (co.CalendarDisciplinaryZero(
        zero_id="z", run_id="r", branch_id="b", player_id=pid,
        source_fingerprint="src", effective_week=w(2), duration_weeks=3,
    ),) if with_zero else ()
    inputs = dict(players=players, results=results, verified_zeros=zeros, run_calendar=clock.to_metadata())
    assert ranking_input_fingerprint(**inputs) == old_hash(**inputs)
    kwargs = dict(run_id="r", branch_id="b", run_calendar=clock,
                  policy=OfficialRankingPolicy(policy_id="best", best_n=15),
                  players=players, results=results, disciplinary_zeros=zeros)
    a = co.calculate_calendar_official_ranking(week=w(3), **kwargs)
    a_next = co.calculate_calendar_official_ranking(week=w(4), previous=a, **kwargs)
    monkeypatch.setattr(co, "ranking_input_fingerprint", old_hash)
    b = co.calculate_calendar_official_ranking(week=w(3), **kwargs)
    b_next = co.calculate_calendar_official_ranking(week=w(4), previous=b, **kwargs)
    assert a.model_dump_json() == b.model_dump_json()
    assert a_next.model_dump_json() == b_next.model_dump_json()
    assert a.fingerprint == b.fingerprint
    assert a_next.fingerprint == b_next.fingerprint
    assert co.load_calendar_official_ranking_candidate(
        a_next.model_dump_json(), expected_fingerprint=b_next.fingerprint,
        run_id="r", branch_id="b", week=w(4), run_calendar=clock,
    ) == b_next


def test_empty_arrays():
    inputs = dict(players=(), results=(), verified_zeros=(), run_calendar=RunCalendar.earth_default().to_metadata())
    assert ranking_input_fingerprint(**inputs) == old_hash(**inputs)
