"""Saved Draw values and prestart checks do not require the stock writer."""

import subprocess
import sys
from types import SimpleNamespace

import pytest

from beta_engine.domain.tournaments.fax_opening_schedule import opening_schedule

pytestmark = pytest.mark.pr_critical


def _source(bracket_size):
    return SimpleNamespace(
        draw=SimpleNamespace(
            qualification_brackets=(SimpleNamespace(bracket_size=bracket_size),)
        )
    )


@pytest.mark.parametrize(("bracket_size", "slots"), [(4, (1, 2)), (8, (1, 2, 3))])
def test_opening_schedule_has_exact_old_slots_and_serialization(bracket_size, slots):
    from beta_engine.application.fax_opening_play import opening_schedule as old

    assert old is opening_schedule
    assert opening_schedule(_source(bracket_size)).model_dump(mode="json") == {
        "schema_version": "native_canonical_round_schedule.v1",
        "qualification": list(slots),
        "main": [4, 5, 6, 7, 8],
    }


def test_opening_schedule_never_overlaps_qualification_and_main():
    with pytest.raises(ValueError, match="strictly chronological"):
        opening_schedule(_source(16))


def test_signed_draw_validators_do_not_open_the_legacy_services():
    snippet = """
import sys
from types import SimpleNamespace as NS

class NoWriter:
    def find_spec(self, name, *args):
        if (
            name.split('.')[0] == 'sqlalchemy'
            or name.startswith('beta_engine.infrastructure.db.')
            or name in {
                'beta_engine.application.fax_opening_play',
                'beta_engine.application.saved_fax_knockout_feeders',
            }
        ):
            raise AssertionError('unexpected legacy service import: ' + name)
sys.meta_path.insert(0, NoWriter())
from beta_engine.application.native_canonical_draw_adoption import adopt_saved_draw
from beta_engine.application.prestart_draw import verify_saved_participation
try:
    verify_saved_participation({}, None, NS(run_id='r', branch_id='b'))
except ValueError as exc:
    assert str(exc) == 'Missing Saved historical Entry sources'
else:
    raise AssertionError('must not proceed with unsigned/missing package sources')
state = NS(run_id='r', branch_id='b', schema_version='calendar_tour_authority.v4')
command = NS(edition_id=None, expected_saved_head='owned', data={
    'season': '2000/01', 'event_id': 'WT-001', 'source_plan_fingerprint': 'a'*64,
    'schedule': {'qualification': [1, 2], 'main': [4, 5, 6, 7, 8]},
})
foreign = NS(source=NS(draw=NS(run_id='foreign', branch_id='b', event_id='WT-001'),
                       source_event=NS(season='2000/01')),
             source_saved_revision_id='owned', fingerprint='a'*64)
try:
    adopt_saved_draw(None, (None,)*7, state, command, replay_plan=foreign)
except ValueError as exc:
    assert str(exc) == 'Saved Draw adoption differs from its authenticated source'
else:
    raise AssertionError('must not accept a replay Draw for a foreign Run')
"""
    result = subprocess.run(
        [sys.executable, "-c", snippet], check=False, capture_output=True,
        text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
