"""Duplicate input validation must retain error precedence and canonical ranking."""
import pytest
from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.domain.test_calendar_official_ranking import calc, p, r, w


def test_duplicate_result_error_precedes_unknown_player():
    clock = RunCalendar.fax_default()
    unknown = r("unknown", "event", w(0, 2), w(0, 3))
    with pytest.raises(ValueError, match="One resolved result per Edition/player required"):
        calc(clock, w(0, 4), players=(p("a"),), results=(unknown, unknown))
    with pytest.raises(ValueError, match="Unknown ranking result player"):
        calc(clock, w(0, 4), players=(p("a"),), results=(unknown,))


def test_unique_result_order_retains_candidate_identity():
    clock = RunCalendar.fax_default()
    facts = tuple(r("a", f"e{i}", w(0, 2), w(0, 3), pts=i) for i in range(128))
    one = calc(clock, w(0, 4), results=facts)
    two = calc(clock, w(0, 4), results=facts[::-1])
    assert one.model_dump_json() == two.model_dump_json()
    assert one.fingerprint == two.fingerprint
    assert one.rows[0].points == 253
