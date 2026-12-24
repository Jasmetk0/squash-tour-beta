import subprocess
import sys

from beta_engine.domain.players.saved_calendar_match_evidence import (
    CalendarOpeningKnockout,
    _parse_calendar_match,
)


def test_pure_match_evidence_and_scored_validation_do_not_import_legacy_orm():
    code = """
import sys
from beta_engine.domain.players.saved_calendar_match_evidence import _parse_calendar_match
try:
    _parse_calendar_match('{"schema_version":"calendar_scored_opening_knockout.v1"}')
except ValueError as exc:
    assert "CalendarScoredOpeningKnockout" in str(exc)
else:
    raise AssertionError("Partial scored evidence must not validate")
assert "beta_engine.infrastructure.db.calendar_standalone_match_state" not in sys.modules
assert "beta_engine.infrastructure.db.calendar_knockout_awards_state" not in sys.modules
assert "sqlalchemy" not in sys.modules
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)


def test_legacy_match_type_and_strict_decoder_are_reexports():
    from beta_engine.infrastructure.db import calendar_standalone_match_state as legacy

    assert legacy.CalendarOpeningKnockout is CalendarOpeningKnockout
    assert legacy._parse_calendar_match is _parse_calendar_match
