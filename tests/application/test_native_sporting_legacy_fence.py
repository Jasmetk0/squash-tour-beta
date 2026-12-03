"""Isolated legacy ownership fence; Saved-calendar resolver/SQL boundary mocked.

This does not create a native InitialWorld on the reserved legacy reference clock.
The mocked Session mirrors the two lookups the fence performs today: identity
``get`` for the Branch and its Saved head, then one ``scalar`` checkpoint query.
"""
from types import SimpleNamespace

import pytest
from beta_engine.application import run_calendar_read_authority as authority
from beta_engine.domain.calendar.run_calendar import RunCalendar

pytestmark = pytest.mark.pr_critical


def _fence_session(*, saved_head_schema, native_owner, gets, scalars):
    from beta_engine.infrastructure.db.models import (
        BranchSavedRevisionModel,
        RunBranchModel,
    )

    head_id = None if saved_head_schema is None else 'saved-head'
    rows = {
        (RunBranchModel, 'branch'): SimpleNamespace(
            id='branch', run_id='run', saved_head_revision_id=head_id
        ),
    }
    if head_id is not None:
        rows[(BranchSavedRevisionModel, head_id)] = SimpleNamespace(
            id=head_id, payload_schema_version=saved_head_schema
        )

    class Session:
        def get(self, model, key):
            gets.append((model.__name__, key))
            return rows.get((model, key))

        def scalar(self, query):
            scalars.append(str(query))
            return 'run' if native_owner else None

    return Session()


@pytest.mark.parametrize(
    'saved_head_schema', [None, 'branch_checkpoint_payload_v1'],
    ids=['no-saved-head', 'legacy-saved-head'],
)
@pytest.mark.parametrize('native_owner', [False, True])
def test_reference_calendar_equality_cannot_grant_legacy_ownership(
    monkeypatch, native_owner, saved_head_schema
):
    clock = RunCalendar.fax_default()
    gets, scalars = [], []
    def resolve(session, *, run_id, branch_id):
        assert (run_id, branch_id) == ('run', 'branch')
        return clock
    monkeypatch.setattr(authority, 'resolve_saved_run_calendar', resolve)
    session = _fence_session(
        saved_head_schema=saved_head_schema, native_owner=native_owner,
        gets=gets, scalars=scalars,
    )
    if native_owner:
        with pytest.raises(ValueError, match='native population sporting checkpoint'):
            authority.require_supported_legacy_sporting_calendar(session, run_id='run', branch_id='branch', operation='Legacy writer')
    else:
        assert authority.require_supported_legacy_sporting_calendar(session, run_id='run', branch_id='branch', operation='Legacy writer') == clock
    expected_gets = [('RunBranchModel', 'branch')]
    if saved_head_schema is not None:
        expected_gets.append(('BranchSavedRevisionModel', 'saved-head'))
    assert gets == expected_gets
    assert len(scalars) == 1 and 'calendar_player_sporting_checkpoints' in scalars[0]


@pytest.mark.parametrize(
    'saved_head_schema', ['native_fork_saved_root.v1', 'native_fork_saved_root.v2'],
)
def test_reference_calendar_equality_cannot_grant_native_fork_root_to_legacy_writer(
    monkeypatch, saved_head_schema
):
    clock = RunCalendar.fax_default()
    gets, scalars = [], []
    monkeypatch.setattr(
        authority, 'resolve_saved_run_calendar',
        lambda session, *, run_id, branch_id: clock,
    )
    session = _fence_session(
        saved_head_schema=saved_head_schema, native_owner=False,
        gets=gets, scalars=scalars,
    )
    with pytest.raises(ValueError, match='independent native Branch aggregate'):
        authority.require_supported_legacy_sporting_calendar(session, run_id='run', branch_id='branch', operation='Legacy writer')
    assert gets == [('RunBranchModel', 'branch'), ('BranchSavedRevisionModel', 'saved-head')]
    # Rejected before any checkpoint lookup could be mistaken for permission.
    assert scalars == []
