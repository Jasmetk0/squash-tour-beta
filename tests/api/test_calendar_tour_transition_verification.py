"""Real HTTP/SQLite verification of the rows installed by Week/Season Execute."""

import json
import sqlite3
from contextlib import closing

import pytest

from beta_engine.application import calendar_tour_service as tour_service
from beta_engine.application import calendar_tour_transition_verification as verification
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db import player_health_state
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


@pytest.fixture(scope='module')
def saved_transition_sources(tmp_path_factory):
    root = tmp_path_factory.mktemp('tour-transition-verification')
    database = root / 'build.db'
    paths = {name: root / f'{name}.db' for name in ('legacy', 'transition', 'season-transition')}
    with ApiServer(database_url=f'sqlite:///{database}') as server:
        setup(server, RunCalendar(3, 1, 2030, 2))
        copy_database(database, paths['legacy'])
        view = inspect(server)
        week = view['state']['week']
        execute(server, command(view, 'create-edition', data={
            'schema_version': 'calendar_tournament_edition.v2',
            'edition_id': 'next-season',
            'name': 'Next season',
            'week': {**week, 'season_index': 1, 'week': 3},
            'announcement_week': {**week, 'season_index': 1, 'week': 2},
            'start_slot': 1,
            'simulation_seed': 891,
            'main_entrant_count': 4,
            'ranked': True,
            'validity_weeks': 3,
            'point_table': {'champion': 100, 'finalist': 60, 'semifinal': 30},
        }))
        save_tour(server)
        copy_database(database, paths['transition'])
        execute(server, command(inspect(server), 'transition', name='open-last-week'))
        save_tour(server)
        copy_database(database, paths['season-transition'])
    return paths


def _review(server, action):
    cmd = command(inspect(server), action, name='reviewed-' + action)
    status, preview = _request('POST', tour_url(server) + '/preview', cmd)
    assert status == 200, preview
    return {'command': cmd, 'expected_preview_fingerprint': preview['preview_fingerprint'],
            'explicit_confirmation': True}


def _physical_state(database):
    with closing(sqlite3.connect(database)) as db:
        assert db.execute('PRAGMA quick_check').fetchall() == [('ok',)]
        return tuple(db.execute(f'SELECT * FROM {table} ORDER BY rowid').fetchall() for table in (
            'calendar_player_sporting_checkpoints', 'calendar_tour_authorities',
            'player_health_week_states', 'player_lifecycle_week_states', 'run_branches',
            'branch_working_drafts', 'branch_saved_revisions', 'branch_revision_audit_events',
        ))


@pytest.mark.parametrize(('action', 'target', 'include_inspection'), [
    ('transition', (0, 3), True), ('season-transition', (1, 1), False),
])
def test_native_transition_verifies_exact_append_and_survives_restart(
    tmp_path, saved_transition_sources, monkeypatch, action, target, include_inspection,
):
    database = tmp_path / 'exact.db'
    copy_database(saved_transition_sources[action], database)
    appended = []
    parse = verification._parse_append

    def checked_parse(raw, previous, event):
        decoded = parse(raw, previous, event)
        assert decoded.competition_root is previous.competition_root
        assert decoded.events[-1] == event
        appended.append(event)
        return decoded

    monkeypatch.setattr(verification, '_parse_append', checked_parse)
    url_suffix = '/execute?include_inspection=true' if include_inspection else '/execute'
    with ApiServer(database_url=f'sqlite:///{database}') as server:
        request = _review(server, action)
        status, response = _request('POST', tour_url(server) + url_suffix, request)
        assert status == 201, response
        assert len(appended) == 1
        draft = inspect(server)
        if include_inspection:
            assert response['inspection'] == draft
        week = draft['state']['week']
        assert (week['season_index'], week['week']) == target
        installed = _physical_state(database)
        assert _request('POST', tour_url(server) + url_suffix, request) == (201, response)
        assert _physical_state(database) == installed
        save_tour(server)
        saved = inspect(server)
        physical = _physical_state(database)
        assert len(physical[-2]) == len(installed[-2]) + 1
        assert len(physical[-1]) == len(installed[-1]) + 1
    with ApiServer(database_url=f'sqlite:///{database}') as server:
        assert inspect(server) == saved
        assert _physical_state(database) == physical
        result = response['result'] if include_inspection else response
        assert _request('POST', tour_url(server) + '/execute', request) == (201, result)
        execute(server, command(saved, 'season-transition' if target == (0, 3) else 'transition',
                                name='continue-after-restart'))


@pytest.mark.parametrize('fault', ['different-checkpoint', 'missing-health'])
def test_native_transition_rejects_actual_writer_fault_and_rolls_back(
    tmp_path, saved_transition_sources, monkeypatch, fault,
):
    database = tmp_path / 'writer-fault.db'
    copy_database(saved_transition_sources['transition'], database)
    parsed = []
    original_parse = verification.parse_checkpoint_json

    def full_parse(raw):
        parsed.append(json.loads(raw)['events'][-1]['lifecycle_fingerprint'])
        return original_parse(raw)

    original_replace = tour_service.replace_checkpoint

    def different_checkpoint(session, *, successor, **kwargs):
        event = successor.events[-1].model_copy(update={'lifecycle_fingerprint': '0' * 64})
        changed = successor.model_copy(update={'events': (*successor.events[:-1], event)})
        return original_replace(session, successor=changed, **kwargs)

    with ApiServer(database_url=f'sqlite:///{database}') as server:
        before = _physical_state(database)
        request = _review(server, 'transition')
        url = tour_url(server) + '/execute'
        with monkeypatch.context() as patch:
            if fault == 'different-checkpoint':
                patch.setattr(tour_service, 'replace_checkpoint', different_checkpoint)
                patch.setattr(verification, 'parse_checkpoint_json', full_parse)
            else:
                patch.setattr(player_health_state, 'put_health', lambda session, state: state)
            status, response = _request('POST', url, request)
            assert status == 409, response
        if fault == 'different-checkpoint':
            assert parsed == ['0' * 64]
        assert _physical_state(database) == before
        assert _request('POST', url, request)[0] == 201


def test_legacy_transition_keeps_complete_reader(tmp_path, saved_transition_sources, monkeypatch):
    database = tmp_path / 'legacy.db'
    copy_database(saved_transition_sources['legacy'], database)

    def unexpected(*args):
        pytest.fail('A legacy transition reached the v13 append verifier')

    monkeypatch.setattr(verification, 'read_installed_checkpoint', unexpected)
    with ApiServer(database_url=f'sqlite:///{database}') as server:
        assert inspect(server)['state']['schema_version'] != 'calendar_tour_authority.v5'
        execute(server, command(inspect(server), 'transition'))
        save_tour(server)
        saved = inspect(server)
    with ApiServer(database_url=f'sqlite:///{database}') as server:
        assert inspect(server) == saved
