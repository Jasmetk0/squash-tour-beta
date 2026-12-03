"""Exact empty profile copy retains JSON behavior for noncanonical cases."""
import warnings

import pytest

from beta_engine.domain.players.health import PlayerHealthProfile
from beta_engine.domain.players.calendar_health import CalendarHealthProfile
from beta_engine.domain.players.calendar_native_health_transition import _copy_health_profile


@pytest.mark.parametrize("cls", [PlayerHealthProfile, CalendarHealthProfile])
@pytest.mark.parametrize("pid", ["ascii", "č", "🎾", 'quote"'])
def test_empty_profile_copy(cls, pid):
    original = cls(player_id=pid)
    expected = CalendarHealthProfile.model_validate_json(original.model_dump_json())
    actual = _copy_health_profile(original)
    assert actual is not original
    assert actual == expected
    assert actual.model_fields_set == expected.model_fields_set
    assert actual.model_dump_json() == expected.model_dump_json()


@pytest.mark.parametrize("update", [
    {"records": []}, {"player_id": ""}, {"player_id": 42},
    {"player_id": "x"*161}, {"player_id": "\ud800"}, {"records": None},
    {"permanent_consequences": []}, {"unknown": 1},
])
def test_bypassed_profiles_keep_legacy_behavior(update):
    p = CalendarHealthProfile(player_id="a").model_copy(update=update)
    def outcome(fn):
        try:
            x = fn(p)
            return ("ok", x.model_dump_json(), x.model_fields_set)
        except Exception as e:
            return (type(e).__name__, str(e))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert outcome(_copy_health_profile) == outcome(
            lambda p: CalendarHealthProfile.model_validate_json(p.model_dump_json()))
