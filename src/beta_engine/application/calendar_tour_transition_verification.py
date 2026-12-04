"""Bind a native Week/Season append to the actual SQLite rows before commit."""

from dataclasses import dataclass

from beta_engine.application.calendar_tour_appended_slot_verification import _total_changes
from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalCompetitionCheckpoint,
    GlobalTourState,
    _appendable_checkpoint_shape,
)
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
    _decode_checkpoint_row,
    _read_checkpoint_columns,
    parse_checkpoint_json,
)
from beta_engine.infrastructure.db.player_health_state import PLAYER_HEALTH_COMPONENT_KEY
from beta_engine.infrastructure.db.player_lifecycle_state import PLAYER_LIFECYCLE_COMPONENT_KEY


@dataclass(frozen=True, slots=True)
class _TransitionWrite:
    transaction: object
    changes: int
    revision: object
    previous: GlobalCompetitionCheckpoint
    event: CalendarNativeSportingWeek
    lifecycle: dict
    health_prefix_length: int
    health: tuple[dict, ...]


def begin_transition(session, prepared):
    """Use only the original Execute's authenticated predecessor and plan."""
    preview, ctx, state, _authority, candidate = prepared
    previous = ctx[4]
    impact = preview['impact']
    if (
        type(state) is not GlobalTourState
        or not impact.get('native_transition')
        or not _appendable_checkpoint_shape(previous)
        or not _appendable_checkpoint_shape(candidate)
        or list(GlobalCompetitionCheckpoint.model_fields)[-1] != 'events'
        or candidate.competition_root is not previous.competition_root
        or len(candidate.events) != len(previous.events) + 1
        or any(actual is not old for actual, old in zip(candidate.events, previous.events))
        or type(candidate.events[-1]) is not CalendarNativeSportingWeek
    ):
        return None
    changes = _total_changes(session)
    if changes is None:
        return None
    return _TransitionWrite(
        session.get_transaction(), changes, ctx[1], previous, candidate.events[-1],
        impact['lifecycle'], impact['source_health_state_count'], impact['health_states'],
    )


def _parse_append(raw, previous, event):
    # The exact authenticated checkpoint serialization ends in the events
    # array. Retain its root and events only when every byte of that prefix
    # occurs in the actual row, followed by the exact prepared single event.
    serialized = previous.model_dump_json()
    separator = ',' if previous.events else ''
    prefix = serialized[:-2] + separator
    event_json = event.model_dump_json()
    if (
        not serialized.endswith(']}')
        or len(raw) != len(prefix) + len(event_json) + 2
        or not raw.startswith(prefix)
        or not raw.endswith(event_json + ']}')
    ):
        return parse_checkpoint_json(raw)
    appended = CalendarNativeSportingWeek.model_validate_json(event_json)
    return GlobalCompetitionCheckpoint.model_validate({
        'schema_version': previous.schema_version,
        'run_id': previous.run_id,
        'branch_id': previous.branch_id,
        'competition_root': previous.competition_root,
        'events': (*previous.events, appended),
    })


def read_installed_checkpoint(session, repository, run_id, branch_id, transition):
    row = _read_checkpoint_columns(session, run_id=run_id, branch_id=branch_id)
    if row is None:
        return None
    return _decode_checkpoint_row(
        *row, run_id=run_id, branch_id=branch_id, repository=repository,
        parse=lambda raw: _parse_append(raw, transition.previous, transition.event),
    )


def verify_installed_transition(service, session, run_id, branch_id, successor, transition, *,
                                _fingerprints, _save_values, _saved_sources):
    session.flush()
    # The writer replaces Sporting and Tour, appends one Lifecycle row, and
    # appends the prepared Health suffix (which can include backfilled weeks).
    # SQLite counts trigger writes too. Once the actual owned targets match,
    # this leaves no writes to the Saved lineage, Draft, or other participants.
    exact_scope = (
        session.get_transaction() is transition.transaction
        and _total_changes(session) == transition.changes + 3 + len(transition.health)
    )
    session.expire_all()
    values = {} if _save_values is None else _save_values
    post = service._context(
        session, run_id, branch_id, _fingerprints=_fingerprints, _save_values=values,
        _saved_sources=_saved_sources, _transition=transition if exact_scope else None,
    )
    context, state, _signed = post
    revision = context[1]
    previous = transition.revision
    content = values.get('payload', {}).get('content', {})
    health = content.get(PLAYER_HEALTH_COMPONENT_KEY, {}).get('states', ())
    lifecycle = content.get(PLAYER_LIFECYCLE_COMPONENT_KEY, {}).get('states', ())
    if (
        not exact_scope
        or revision.saved_head_revision_id != previous.saved_head_revision_id
        or revision.saved_revision.content_hash != previous.saved_revision.content_hash
        or revision.working_draft != previous.working_draft
        or state is None
        or state.model_dump(mode='json') != successor.model_dump(mode='json')
        or not lifecycle or lifecycle[-1] != transition.lifecycle
        or tuple(health[transition.health_prefix_length:]) != transition.health
    ):
        raise ValueError('Native transition wrote different coupled SQLite state than prepared')
    return post
