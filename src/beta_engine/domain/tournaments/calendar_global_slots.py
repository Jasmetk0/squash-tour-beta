"""One persisted Branch slot, with canonical independent accepted match evidence.

The v13 sporting ledger owns results. Tournament views below are derived from
that ledger, never a second mutable result store. Old executors retain old seeds.
"""

import atexit
from contextlib import closing, contextmanager
from contextvars import ContextVar
import hashlib
import json
import multiprocessing
import os
import sys
import threading
from types import SimpleNamespace
from typing import Literal

from pydantic import Field, ValidationInfo, field_validator, model_validator
from pydantic_core import to_json
from beta_engine.domain.players.fax_sporting_root import FaxSportingRoot, NativeSportingRoot

from beta_engine.core import DeterministicRng
from beta_engine.core.rng import match_rng_source
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches.health import (
    EffectiveMatchHealthSnapshot,
    project_player_health,
)
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchContext, MatchResult
from beta_engine.domain.players.calendar_canonical_match import canonical_participant
from beta_engine.domain.players.calendar_continuation_match import (
    CalendarContinuationMatch,
    continuation_anchor,
    continuation_effects,
)
from beta_engine.domain.tournaments import checkpoint_prefix_memo as prefix_memo
from beta_engine.domain.players.calendar_followup_knockout import (
    ROUNDS,
    ROUNDS_EIGHT,
    CalendarFollowupKnockout,
)
from beta_engine.domain.players.calendar_followup_points import (
    CalendarFollowupEightPointPolicy,
    CalendarFollowupPointPolicy,
    derive_followup_awards,
)
from beta_engine.domain.players.calendar_match_state import CalendarMatchStatePolicy
from beta_engine.domain.players.calendar_native_competition import (
    CalendarNativeCompetitionCheckpoint,
    count_played_continuations,
    native_match_slot,
    native_projection_builder,
    terminal_players,
)
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingCheckpoint,
    CalendarNativeSportingWeek,
)
from beta_engine.domain.players.calendar_sporting_checkpoint import (
    CalendarSportingCheckpoint,
)
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.simulation_slots import (
    CanonicalMatchInputProjectionPolicy,
    CanonicalPlayerMatchProjection,
)
from beta_engine.domain.tournaments.calendar_native_tour import (
    CalendarNativeCompetitionTourState,
    CalendarNativeTourState,
)
from beta_engine.domain.tournaments.calendar_tour import (
    BestNAmendment,
    CalendarEditionAuthority,
    CalendarTourState,
)

from beta_engine.domain.tournaments.calendar_groups import (
    NativeGroupTieDecision, completed_group_result, group_plan, group_decisions,
    group_day_slot, group_knockout_slot,
    TournamentGroupStandingsUnresolvedTie,
)
from beta_engine.domain.matches.formats import EffectiveMatchFormatSnapshot, MatchFormat
from beta_engine.domain.tournaments.calendar_group_withdrawals import (
    NativeGroupWithdrawal, NativeGroupWalkover, group_resolved_matches,
    pending_group_walkovers,
)

from beta_engine.domain.tournaments.native_canonical_knockout import (
    is_canonical_edition, canonical_edition_plan, completed_canonical_result,
)
from beta_engine.domain.tournaments.native_cross_week import (
    due_rounds_cross_week, expected_positions, is_cross_week,
)

from beta_engine.domain.canonical_records import (
    canonical_bytes, dumped_bytes, join_object, model_bytes, model_bytes_and_core, records_array_bytes,
    written_records,
)

_replay_projections = ContextVar("global_slot_private_replay_projections", default=None)
_MATCH_REPLAY_BYTES = 32 * 1024 * 1024
# Optional equal calculation of several matches of one slot. It takes their
# ``(context, seed, anchor, health)`` and returns the results in that order,
# or None to let this module play them. The matches do not depend on each other.
slot_match_source = ContextVar("slot_match_source", default=None)


@contextmanager
def global_replay_projection_scope(*, _reuse_simulated_matches=False, fresh=False):
    """Memoize private frozen values only during one pure verification replay.

    The verifier owns freshly decoded inputs and creates new frozen models for
    every change. Nothing escapes this scope as a validation proof. Physical
    rows, source graphs and later calls still get their ordinary byte checks.
    Callers must neither expose nor mutate these private models during replay.
    ``fresh`` hides the scope of an enclosing command, whose memos would keep
    every value decoded here alive until that command ends.
    """
    from beta_engine.domain.replay_scope import replay_value_scope

    token = None
    if fresh or _replay_projections.get() is None:
        scope = {"fingerprints": {}, "tournaments": {}}
        if _reuse_simulated_matches:
            scope["match_results"] = {}
            scope["match_result_bytes"] = 0
        token = _replay_projections.set(scope)
    try:
        with replay_value_scope(fresh=fresh):
            yield
    finally:
        if token is not None:
            _replay_projections.reset(token)


def _replay_fingerprint(value, *, sporting=False):
    scope = _replay_projections.get()
    key = (id(value), sporting)
    memo = scope["fingerprints"] if scope is not None else {}
    known = memo.get(key)
    if known is not None and known[0] is value:
        return known[1]
    fingerprint = _incremental_checkpoint_fingerprint(value, scope) if scope is not None and not sporting else None
    if fingerprint is None and scope is not None and not sporting:
        fingerprint = _incremental_tour_fingerprint(value, scope)
    if fingerprint is None and scope is not None:
        fingerprint = _incremental_result_fingerprint(value, scope, sporting)
    if fingerprint is None:
        if sporting:
            body = value.model_dump(mode="json")
            body.pop("prepared_awards", None)
            fingerprint = canonical_hash(body)
        else:
            fingerprint = hashlib.sha256(dumped_bytes(value)).hexdigest()
    if scope is not None:
        memo[key] = (value, fingerprint)
        while len(memo) > 256:
            memo.pop(next(iter(memo)))
    return fingerprint


def _resume_from_memo(entry, value, events, hashes):
    """Start an empty chain from the longest remembered value prefix of ``value``.

    Returns ``(events resumed, chain keys or None)``; see checkpoint_prefix_memo.
    """
    keys = prefix_memo.chain_keys(entry['head'], value.events)
    if keys is None:
        return 0, None
    known, state = prefix_memo.longest_known(keys)
    if known:
        events.extend(value.events[:known])
        hashes.extend([None] * (known - 1))  # resumed, not computed: never recorded
        hashes.append(state)
    return known, keys


def _incremental_checkpoint_fingerprint(value, scope):
    """Hash the SAME canonical JSON, reusing only private immutable prefixes.

    No alternate persisted hash, declared fingerprint or physical proof is used.
    Exact event identities bind a reusable prefix; replacement/truncation drops
    its suffix. Outside the private replay scope the ordinary full hash runs.
    """
    if (type(value) is not GlobalCompetitionCheckpoint
        or set(type(value).model_fields) != {'schema_version', 'run_id', 'branch_id', 'competition_root', 'events'}
        or type(value).model_computed_fields
        or type(value).__pydantic_decorators__.model_serializers
        or type(value).__pydantic_decorators__.field_serializers
        or type(value.events) is not tuple or len(value.events) > 4096
        or any(type(x) is not str for x in (value.run_id, value.branch_id, value.schema_version))
        or any(type(event) not in (GlobalSlot, CalendarNativeSportingWeek, CalendarFollowupKnockout) for event in value.events)):
        return None
    def encode(body):
        return json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
    cache = scope.setdefault('checkpoint_prefixes', {})
    key = (id(value.competition_root), value.run_id, value.branch_id, value.schema_version)
    entry = cache.get(key)
    collect = scope.get('collect_checkpoint_value_hashes', False)
    body = None
    if entry is None or entry['root'] is not value.competition_root:
        body = value.model_dump(mode='json', exclude={'events'})
        if set(body) != {'schema_version', 'run_id', 'branch_id', 'competition_root'}:
            return None
        before = [encode(k) + b':' + encode(body[k]) for k in sorted(body) if k < 'events']
        after = [encode(k) + b':' + encode(body[k]) for k in sorted(body) if k > 'events']
        prefix = b'{' + b','.join(before) + (b',' if before else b'') + b'"events":['
        suffix = b']' + (b',' if after else b'') + b','.join(after) + b'}'
        # The entry holds its root object, so no other root can reuse its id.
        entry = {'root': value.competition_root, 'prefix': hashlib.sha256(prefix), 'suffix': suffix,
                 'head': prefix_memo.head_key(prefix),
                 'auxiliary': None, 'auxiliary_suffix': None, 'chains': {}}
        cache[key] = entry
        while len(cache) > 4:
            cache.pop(next(iter(cache)))
    if collect and entry['auxiliary'] is None:
        try:
            if body is None:
                body = value.model_dump(mode='json', exclude={'events'})
            ordered = json.loads(encode(body))
            def core(data):
                return to_json(data, inf_nan_mode='constants')
            before_core = [core(k) + b':' + core(ordered[k]) for k in sorted(ordered) if k < 'events']
            after_core = [core(k) + b':' + core(ordered[k]) for k in sorted(ordered) if k > 'events']
            entry['auxiliary'] = hashlib.sha256(b'{' + b','.join(before_core) + (b',' if before_core else b'') + b'"events":[')
            entry['auxiliary_suffix'] = b']' + (b',' if after_core else b'') + b','.join(after_core) + b'}'
        except (TypeError, ValueError):
            # Older compatible Pydantic installations can retain the full
            # canonical-value path without this optional comparison hash.
            collect = scope['collect_checkpoint_value_hashes'] = False
    # One prefix-hash chain per event history over this root, selected by the
    # identity of its first event (a decoded Saved checkpoint and the replay
    # rebuilt from its root are different histories; neither truncates the
    # other). Every event is still compared by identity below. A chain started
    # before value-hash collection was requested keeps hashing without it; the
    # comparison hash is optional and is recorded only for chains that have it.
    chains = entry['chains']
    first = value.events[0] if value.events else None
    chain = chains.get(id(first))
    if chain is None or chain['first'] is not first:
        chain = {'first': first, 'events': [], 'hashes': [entry['prefix']], 'keys': None,
                 'auxiliary': [entry['auxiliary']] if collect and entry['auxiliary'] is not None else None}
        chains[id(first)] = chain
        while len(chains) > 4:
            chains.pop(next(iter(chains)))
    events, hashes, auxiliary = chain['events'], chain['hashes'], chain['auxiliary']
    shared = 0
    while shared < min(len(events), len(value.events)) and events[shared] is value.events[shared]:
        shared += 1
    if shared and hashes[shared] is None:
        shared = 0  # a skipped prefix state is not available for truncation
    del events[shared:]
    del hashes[shared + 1:]
    if auxiliary is not None:
        del auxiliary[shared + 1:]
    keys = None
    extend_keys = False
    recorded_from = 0
    if shared == 0 and auxiliary is None and not collect:
        shared, keys = _resume_from_memo(entry, value, events, hashes)
    elif shared == 0:
        # A chain that also collects the comparison hash never resumes (that
        # hash needs every event), but the prefix states it computes from the
        # actual bytes are recorded under their value keys like any other, so
        # a later operation on an equal history (the context read after a cold
        # validation) does not encode the whole history again.
        keys = prefix_memo.chain_keys(entry['head'], value.events)
    else:
        # The chain grows by appended events (a replay applies one slot at a
        # time). Its value keys were computed together with the states they
        # describe, at the time each event was encoded; extend them for the
        # new events, from the values as they are now, and record the new
        # states as well (else a later operation on the equal final history
        # re-encodes every event appended during the replay).
        known = chain.get('keys')
        if known is not None and len(known) > shared:
            del known[shared + 1:]
            if len(known) == len(hashes):  # keys[i] describes exactly hashes[i]
                keys, extend_keys, recorded_from = known, True, shared
    for event in value.events[shared:]:
        if extend_keys:
            try:
                keys.append(prefix_memo.event_key(keys[-1], event))
            except ValueError:
                keys, extend_keys = None, False
        # The same canonical bytes (and comparison text), composed from each
        # player record's encoding shared by value within this replay.
        core = None
        if auxiliary is not None:
            try:
                encoded, core = model_bytes_and_core(event)
            except (TypeError, ValueError):
                encoded = None
        if core is None:
            encoded = model_bytes(event)
        state = hashes[-1].copy()
        state.update((b',' if events else b'') + encoded)
        if auxiliary is not None:
            if core is not None:
                state_core = auxiliary[-1].copy()
                state_core.update((b',' if events else b'') + core)
                auxiliary.append(state_core)
            else:
                auxiliary = chain['auxiliary'] = None
                scope['collect_checkpoint_value_hashes'] = False
        events.append(event)
        hashes.append(state)
    result = hashes[-1].copy()
    result.update(entry['suffix'])
    fingerprint = result.hexdigest()
    if keys is not None and len(keys) == len(hashes):
        prefix_memo.remember(keys[recorded_from:], hashes[recorded_from:])
        chain['keys'] = keys
    else:
        chain['keys'] = None
    _remember_appendable_checkpoint(fingerprint, hashes[-1], entry['suffix'], len(value.events))
    if auxiliary is not None and len(auxiliary) == len(hashes):
        equivalent_value = auxiliary[-1].copy()
        equivalent_value.update(entry['auxiliary_suffix'])
        values = scope.setdefault('checkpoint_value_hashes', {})
        values[fingerprint] = equivalent_value.digest()
        while len(values) > 128:
            values.pop(next(iter(values)))
    return fingerprint


# Canonical-JSON hash states of whole v13 checkpoints, addressed by their own
# SHA-256 digest: ``digest -> (state after the last event, suffix, events)``.
# A state is recorded only right after its digest was computed from the actual
# encoded bytes, so it is a pure function of that content (SHA-256 collision
# resistance), like the digest itself. It is never a proof, never decides
# acceptance and never replaces a fingerprint that a caller does not already
# hold; it only lets a successor that APPENDS one event to such a checkpoint
# hash the new event instead of re-encoding the complete history.
_APPENDABLE_CHECKPOINTS = {}
_APPENDABLE_CHECKPOINTS_LOCK = threading.Lock()
MAX_APPENDABLE_CHECKPOINTS = 64


def _canonical_bytes(body):
    return json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def _appendable_checkpoint_shape(value):
    # Exactly the shape whose canonical JSON _incremental_checkpoint_fingerprint
    # composes as {...root fields, "events":[e1,...,en], run_id, schema_version}.
    return (
        type(value) is GlobalCompetitionCheckpoint
        and set(type(value).model_fields) == {'schema_version', 'run_id', 'branch_id', 'competition_root', 'events'}
        and not type(value).model_computed_fields
        and not type(value).__pydantic_decorators__.model_serializers
        and not type(value).__pydantic_decorators__.field_serializers
        and type(value.events) is tuple and len(value.events) <= 4096
        and all(type(x) is str for x in (value.run_id, value.branch_id, value.schema_version))
        and all(type(event) in (GlobalSlot, CalendarNativeSportingWeek, CalendarFollowupKnockout)
                for event in value.events)
    )


def _checkpoint_suffix(value):
    # Fields sorting after "events": run_id and schema_version (both str).
    return (b']' + b',' + _canonical_bytes('run_id') + b':' + _canonical_bytes(value.run_id)
            + b',' + _canonical_bytes('schema_version') + b':' + _canonical_bytes(value.schema_version) + b'}')


def _remember_appendable_checkpoint(fingerprint, state, suffix, event_count):
    with _APPENDABLE_CHECKPOINTS_LOCK:
        _APPENDABLE_CHECKPOINTS.pop(fingerprint, None)
        _APPENDABLE_CHECKPOINTS[fingerprint] = (state.copy(), suffix, event_count)
        while len(_APPENDABLE_CHECKPOINTS) > MAX_APPENDABLE_CHECKPOINTS:
            _APPENDABLE_CHECKPOINTS.pop(next(iter(_APPENDABLE_CHECKPOINTS)))


def _appendable_state(fingerprint, event_count, suffix):
    with _APPENDABLE_CHECKPOINTS_LOCK:
        known = _APPENDABLE_CHECKPOINTS.get(fingerprint)
        if known is None or known[1] != suffix or known[2] != event_count:
            return None
        return known[0].copy()


def appended_checkpoint_fingerprint(previous, successor):
    """``successor.fingerprint`` for ``previous`` plus exactly one new event.

    The result is the SAME canonical hash as the full computation. The prefix
    hash state is reused only when it is recorded under ``previous``'s digest;
    otherwise ``previous`` is encoded once here and the resulting digest must
    equal ``previous.fingerprint`` before anything is reused or recorded. Any
    other shape, root, scope or event relation takes the ordinary full path.
    Inside a private replay scope the result is primed for ``successor``.
    """
    scope = _replay_projections.get()
    if (
        scope is None
        or scope.get('collect_checkpoint_value_hashes', False)
        or not _appendable_checkpoint_shape(previous)
        or not _appendable_checkpoint_shape(successor)
        or successor.competition_root is not previous.competition_root
        or (successor.run_id, successor.branch_id, successor.schema_version)
        != (previous.run_id, previous.branch_id, previous.schema_version)
        or len(successor.events) != len(previous.events) + 1
        or any(a is not b for a, b in zip(previous.events, successor.events))
    ):
        return successor.fingerprint
    expected = previous.fingerprint
    suffix = _checkpoint_suffix(previous)
    state = _appendable_state(expected, len(previous.events), suffix)
    if state is None:
        body = previous.model_dump(mode='json', exclude={'events'})
        if set(body) != {'schema_version', 'run_id', 'branch_id', 'competition_root'}:
            return successor.fingerprint
        before = [_canonical_bytes(k) + b':' + _canonical_bytes(body[k]) for k in sorted(body) if k < 'events']
        state = hashlib.sha256(b'{' + b','.join(before) + (b',' if before else b'') + b'"events":[')
        for index, event in enumerate(previous.events):
            state.update((b',' if index else b'') + model_bytes(event))
        check = state.copy()
        check.update(suffix)
        if check.hexdigest() != expected:
            # Never extend a digest that this content does not actually have.
            return successor.fingerprint
        _remember_appendable_checkpoint(expected, state, suffix, len(previous.events))
    state.update((b',' if previous.events else b'') + model_bytes(successor.events[-1]))
    result = state.copy()
    result.update(suffix)
    fingerprint = result.hexdigest()
    _remember_appendable_checkpoint(fingerprint, state, suffix, len(successor.events))
    _prime_private_fingerprint(successor, fingerprint)
    return fingerprint


_TOUR_ELEMENT_FIELDS = ('receipts', 'rankings', 'transitions')
MAX_TOUR_ELEMENT_ENCODINGS = 65536


def _tour_element_type(field):
    """``X`` for a field annotated exactly ``tuple[X, ...]``; otherwise None."""
    import typing

    annotation = field.annotation
    args = typing.get_args(annotation)
    if typing.get_origin(annotation) is not tuple or len(args) != 2 or args[1] is not Ellipsis:
        return None
    return args[0] if isinstance(args[0], type) else None


def _incremental_tour_fingerprint(value, scope):
    """The SAME canonical hash of a growing Tour, reusing element encodings.

    A replay creates one new Tour per step; each shares all earlier receipts,
    rankings and transitions as the very same immutable element objects. The
    canonical JSON of the whole model is the sorted-key object of its fields,
    and each of these three fields is the array of its elements' own
    ``model_dump(mode="json")`` encodings (exact declared element type, so the
    nested serializer is the element's own). Only those per-element encodings
    are reused, keyed by object identity within this private replay scope.
    Everything else is dumped and encoded freshly; outside the scope, or for
    any unexpected type or serializer, the ordinary full hash runs.
    """
    model = type(value)
    if (model is not GlobalTourState
        or model.model_computed_fields
        or model.__pydantic_decorators__.model_serializers
        or model.__pydantic_decorators__.field_serializers):
        return None
    element_types = {}
    for name in _TOUR_ELEMENT_FIELDS:
        field = model.model_fields.get(name)
        if field is None or field.exclude is not None or field.exclude_if is not None:
            return None
        element_type = _tour_element_type(field)
        items = getattr(value, name)
        if element_type is None or type(items) is not tuple or any(type(item) is not element_type for item in items):
            return None
        element_types[name] = element_type

    def encode(body):
        return json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()

    body = value.model_dump(mode='json', exclude=set(_TOUR_ELEMENT_FIELDS))
    if any(name in body for name in _TOUR_ELEMENT_FIELDS) or not set(body) <= set(model.model_fields):
        return None
    memo = scope.setdefault('tour_element_json', {})
    members = {key: encode(item) for key, item in body.items()}
    for name in _TOUR_ELEMENT_FIELDS:
        parts = []
        for item in getattr(value, name):
            known = memo.get(id(item))
            if known is None or known[0] is not item:
                known = (item, encode(item.model_dump(mode='json')))
                memo[id(item)] = known
            parts.append(known[1])
        members[name] = b'[' + b','.join(parts) + b']'
    while len(memo) > MAX_TOUR_ELEMENT_ENCODINGS:
        memo.pop(next(iter(memo)))
    text = b'{' + b','.join(encode(key) + b':' + members[key] for key in sorted(members)) + b'}'
    return hashlib.sha256(text).hexdigest()


MAX_RESULT_MATCH_ENCODINGS = 4096


def _incremental_result_fingerprint(value, scope, sporting):
    """The SAME canonical hash of a tournament result, reusing match encodings.

    The completed-tournament readers rebuild equal ``GlobalTournamentResult``
    models for the same Edition several times in one replay; each shares the
    very same immutable match objects. The canonical JSON is the sorted-key
    object of the model's own ``model_dump(mode="json")`` (its historical-shape
    serializer runs as usual), whose ``matches`` member is the array of each
    match's own ``model_dump(mode="json")`` (exact declared element type).
    Only those per-match encodings are reused, keyed by object identity within
    this private replay scope; everything else is dumped and encoded freshly.
    Any other type, field serializer or element type takes the full hash.
    """
    model = type(value)
    if (model is not GlobalTournamentResult
        or model.model_computed_fields
        or model.__pydantic_decorators__.field_serializers):
        return None
    field = model.model_fields.get('matches')
    if field is None or field.exclude is not None or field.exclude_if is not None:
        return None
    element_type = _tour_element_type(field)
    matches = value.matches
    if element_type is None or type(matches) is not tuple or any(type(item) is not element_type for item in matches):
        return None

    encode = canonical_bytes

    body = value.model_dump(mode='json', exclude={'matches'})
    if sporting:
        body.pop('prepared_awards', None)
    if 'matches' in body or not set(body) <= set(model.model_fields):
        return None
    memo = scope.setdefault('result_match_json', {})
    parts = []
    for item in matches:
        known = memo.get(id(item))
        if known is None or known[0] is not item:
            known = (item, encode(item.model_dump(mode='json')))
            memo[id(item)] = known
        parts.append(known[1])
    while len(memo) > MAX_RESULT_MATCH_ENCODINGS:
        memo.pop(next(iter(memo)))
    members = {key: encode(item) for key, item in body.items()}
    members['matches'] = b'[' + b','.join(parts) + b']'
    text = b'{' + b','.join(encode(key) + b':' + members[key] for key in sorted(members)) + b'}'
    return hashlib.sha256(text).hexdigest()


def _prime_private_fingerprint(value, fingerprint):
    """Reuse an actual canonical value hash only in a private frozen scope.

    Callers must have computed it from strictly decoded actual content (or its
    authenticated identical-byte DTO). This is never a physical/source proof.
    Outside the private scope ordinary properties always compute fresh hashes.
    """
    scope = _replay_projections.get()
    if scope is not None:
        memo = scope['fingerprints']
        memo[(id(value), False)] = (value, fingerprint)
        while len(memo) > 256:
            memo.pop(next(iter(memo)))


def is_slot_edition(authority):
    return authority.edition.schema_version in {"calendar_tournament_edition.v2", "calendar_tournament_edition.v3", "calendar_tournament_edition.v4"}


def is_group_edition(authority):
    return authority.edition.schema_version == "calendar_tournament_edition.v3"


def edition_plan(authority, matches, slots=()):
    if is_canonical_edition(authority):
        return canonical_edition_plan(authority, matches)
    if is_group_edition(authority):
        return group_plan(authority, {**matches, **group_resolved_matches(slots)}, group_decisions(slots, authority.edition.edition_id))
    ids = tuple(s.player_id for s in authority.draw.main.slots) if authority.draw else ()
    prior = tuple(matches.get(f"{authority.edition.edition_id}:{suffix}") for suffix in bracket(authority))
    return tuple((f"{authority.edition.edition_id}:{suffix}", native_match_slot(authority, i),
                  participants(ids, prior, i) if ids else (), 5)
                 for i, suffix in enumerate(bracket(authority)))


def _slot_feeders(authority):
    """Reuse the verified plan for node and seed lookups within one private replay."""
    from beta_engine.domain.replay_scope import identity_values

    binding, draw = authority.canonical_binding, authority.draw
    return identity_values(
        "global_slot_feeders", (binding, draw), lambda: binding.plan(draw)
    )


def _group_knockout_match_position(authority, index):
    """The same canonical round/offset used by the group's knockout match IDs."""
    offset = index - len(authority.draw.schedule.matches)
    config = authority.edition.group_configuration.groups
    count = config.group_count * config.advancing_per_group
    if offset < 0 or offset >= count - 1:
        raise ValueError("Group slot match index is outside its configured bracket")
    round_number = 1
    while offset >= count // (2 ** round_number):
        offset -= count // (2 ** round_number)
        round_number += 1
    return round_number, offset


def _group_slot_for_index(authority, index):
    schedule = authority.draw.schedule
    if index < len(schedule.matches):
        return group_day_slot(authority.edition, schedule.matches[index].match_day_ordinal)
    round_number, _ = _group_knockout_match_position(authority, index)
    return group_knockout_slot(authority.edition, schedule.match_day_count, round_number)


def slot_match_id(authority, index):
    if is_canonical_edition(authority):
        return _slot_feeders(authority).topology.plans[index].match_id
    if is_group_edition(authority):
        if authority.draw is None:
            return authority.edition.edition_id + ":group:pending-draw"
        schedule = authority.draw.schedule
        if index < len(schedule.matches):
            return schedule.matches[index].match_id
        round_number, offset = _group_knockout_match_position(authority, index)
        suffix = f"first:M{offset + 1}" if round_number == 1 else f"R{round_number}:M{offset + 1}"
        return f"{authority.edition.edition_id}:hybrid:knockout:{suffix}"
    return f"{authority.edition.edition_id}:{bracket(authority)[index]}"


def due_slot_match_ids(due):
    """Resolve the current inspected slot's IDs with one feeder plan per Edition.

    The caller supplies the concrete tuple returned by next_schedule. Reuse
    only inside this synchronous, read-only projection, by exact authority
    identity (not an Edition ID or a claimed fingerprint). There is no
    cross-call cache and the ordinary plan verifier still runs for every
    distinct authority. Preserve the order and duplicates of the due rows.
    """
    plans = {}
    result = []
    for authority, index, _ in due:
        if not is_canonical_edition(authority):
            result.append(slot_match_id(authority, index))
            continue
        key = id(authority)
        if key not in plans:
            plans[key] = (authority, _slot_feeders(authority).topology.plans)
        result.append(plans[key][1][index].match_id)
    return tuple(result)


def match_seed(authority, match_id):
    if is_canonical_edition(authority):
        return _slot_feeders(authority).match_seed(match_id)
    return int(
        canonical_hash(
            {
                "schema_version": "global_match_seed.v1",
                "root": authority.edition.simulation_seed,
                "edition": authority.edition.edition_id,
                "week": authority.edition.week.ordinal,
                "match": match_id,
            }
        )[:15],
        16,
    )


def bracket(authority):
    return ROUNDS_EIGHT if authority.edition.main_entrant_count == 8 else ROUNDS


class FrozenSlotMatch(FrozenInput):
    edition_id: str
    index: int = Field(ge=0, le=6)
    match_id: str
    seed: int
    projections: tuple[CanonicalPlayerMatchProjection, CanonicalPlayerMatchProjection]
    health: EffectiveMatchHealthSnapshot
    source_saved_head: str
    sequence: int = Field(ge=1)


class FrozenGroupSlotMatch(FrozenSlotMatch):
    schema_version: Literal["frozen_group_slot_match.v1"] = "frozen_group_slot_match.v1"
    index: int = Field(ge=0, le=8255)
    effective_match_format: EffectiveMatchFormatSnapshot


class FrozenCanonicalSlotMatch(FrozenSlotMatch):
    schema_version: Literal["frozen_canonical_knockout_match.v1"] = "frozen_canonical_knockout_match.v1"
    index: int = Field(ge=0, le=16383)


class ClosedSlotRoster:
    """Share equal, strictly decoded records only inside a private closed week."""

    def __init__(self):
        self._previous = ()

    def share(self, players):
        previous = self._previous
        if previous and len(previous) == len(players):
            players = tuple(
                old if (
                    type(old) is type(new) is PlayerSportingRecord
                    and old.model_fields_set == new.model_fields_set
                    and old.__dict__ == new.__dict__
                ) else new
                for old, new in zip(previous, players)
            )
        # Keep at most one roster. No search by ID, no changes to slot order.
        self._previous = players
        return players


class KnownSlotRoster:
    """Strictly decoded records of a slot whose JSON holds only the ones at ``new``."""

    def __init__(self, players, new):
        self.players, self.new = players, new

    def complete(self, decoded):
        if len(decoded) != len(self.new):
            raise ValueError("Slot JSON holds other records than its known roster needs")
        players = list(self.players)
        for index, player in zip(self.new, decoded, strict=True):
            players[index] = player
        return tuple(players)


class GlobalSlot(FrozenInput):
    schema_version: Literal["calendar_global_slot.v1", "calendar_global_slot.v2", "calendar_global_slot.v3", "calendar_global_slot.v4"] = "calendar_global_slot.v1"
    run_id: str
    branch_id: str
    week: RunWeekPosition
    number: int = Field(ge=1)
    source_checkpoint_fingerprint: str
    source_health_fingerprint: str
    players: tuple[PlayerSportingRecord, ...]
    authorities: tuple[CalendarEditionAuthority, ...]
    scheduled: tuple[FrozenSlotMatch | FrozenGroupSlotMatch | FrozenCanonicalSlotMatch, ...]
    accepted: tuple[CalendarContinuationMatch, ...] = ()
    group_tie_decisions: tuple[NativeGroupTieDecision, ...] = Field(default=(), exclude_if=lambda value: not value)
    group_withdrawals: tuple[NativeGroupWithdrawal, ...] = Field(default=(), exclude_if=lambda value: not value)
    walkovers: tuple[NativeGroupWalkover, ...] = Field(default=(), exclude_if=lambda value: not value)
    # Keep the original empty-field omission in the native serializer. A wrap
    # serializer materializes every player's full attributes and rally log an
    # extra time whenever an enclosing checkpoint is serialized.
    inherited_match_ids: tuple[str, ...] = Field(
        default=(), exclude_if=lambda value: not value,
    )

    @field_validator("players", mode="after")
    @classmethod
    def _closed_roster(cls, players, info: ValidationInfo):
        # Only the closed reader opts in. JSON validation of every nested
        # attribute has already completed. All fields are frozen scalar or
        # tuple values. The enclosing snapshot and match checks still run.
        if info.mode == "json" and type(info.context) is ClosedSlotRoster:
            return info.context.share(players)
        # Only ``_validated_slot``: every check of the complete slot follows.
        if info.mode == "json" and type(info.context) is KnownSlotRoster:
            return info.context.complete(players)
        return players

    @property
    def snapshot_fingerprint(self):
        scope = _replay_projections.get()
        memo = scope["fingerprints"] if scope is not None else {}
        key = (id(self), "slot_snapshot")
        known = memo.get(key)
        if known is not None and known[0] is self:
            return known[1]
        body = {
            "schema_version": "calendar_slot_snapshot.v2" if self.schema_version == "calendar_global_slot.v4" else "calendar_slot_snapshot.v1",
            "run_id": self.run_id,
            "branch_id": self.branch_id,
            "week": self.week.model_dump(mode="json"),
            "number": self.number,
            "source_checkpoint": self.source_checkpoint_fingerprint,
            "health": self.source_health_fingerprint,
            "authorities": [a.execution_fingerprint for a in self.authorities],
        }
        # The same canonical hash; the roster array is composed from each
        # record's encoding shared by value within the replay scope.
        written = _roster_texts(self.players)
        players = records_array_bytes(self.players) if written is None else b"[" + b",".join(written) + b"]"
        if players is None:
            body["players"] = [p.model_dump(mode="json") for p in self.players]
            result = canonical_hash(body)
        else:
            members = {key: canonical_bytes(item) for key, item in body.items()}
            members["players"] = players
            result = hashlib.sha256(join_object(members)).hexdigest()
        if scope is not None:
            memo[key] = (self, result)
            while len(memo) > 256:
                memo.pop(next(iter(memo)))
        return result

    @property
    def conflicts(self):
        seen = {}
        for item in self.scheduled:
            for player in item.projections:
                seen.setdefault(player.player_id, []).append(item.match_id)
        return {
            pid: tuple(sorted(mids))
            for pid, mids in sorted(seen.items())
            if len(mids) > 1
        }

    @property
    def remaining(self):
        done = {m.match_id for m in (*self.accepted, *self.walkovers)} | set(self.inherited_match_ids)
        return tuple(m for m in self.scheduled if m.match_id not in done)

    @property
    def fingerprint(self):
        return _replay_fingerprint(self)

    @model_validator(mode="after")
    def canonical_evidence(self):
        if self.schema_version != "calendar_global_slot.v4" and (
            any(isinstance(m, FrozenCanonicalSlotMatch) for m in self.scheduled)
            or any(is_canonical_edition(a) for a in self.authorities)
        ):
            raise ValueError("Historical Global Slot cannot acquire canonical v4 match inputs")
        # A slot can contain many matches from the same Draw. Reconstruct
        # its exact feeder plan once per authority in this validation only.
        plans = {}
        cross_positions = {}
        for item in self.scheduled:
            authority = next((a for a in self.authorities if a.edition.edition_id == item.edition_id), None)
            canonical = authority is not None and is_canonical_edition(authority)
            if authority is not None and authority.edition.group_slot_schedule is not None:
                if (
                    not isinstance(item, FrozenGroupSlotMatch)
                    or authority.draw is None
                    or self.week.ordinal != authority.edition.week.ordinal
                    or self.number != _group_slot_for_index(authority, item.index)
                    or item.match_id != slot_match_id(authority, item.index)
                    or item.seed != match_seed(authority, item.match_id)
                ):
                    raise ValueError("Explicit group frozen match differs from its scheduled slot")
            if canonical != isinstance(item, FrozenCanonicalSlotMatch):
                raise ValueError("Canonical Edition requires its explicitly versioned frozen match type")
            if canonical:
                if item.edition_id not in plans:
                    plans[item.edition_id] = _slot_feeders(authority)
                plan = plans[item.edition_id]
                if (
                    item.index >= len(plan.topology.plans)
                    or plan.topology.plans[item.index].match_id != item.match_id
                    or item.seed != plan.match_seed(item.match_id)
                    or item.source_saved_head != authority.canonical_binding.saved_revision_id
                ):
                    raise ValueError("Canonical frozen match differs from its exact source node/seed/Saved head")
                if is_cross_week(authority):
                    if item.edition_id not in cross_positions:
                        cross_positions[item.edition_id] = expected_positions(authority.canonical_binding, authority.draw)
                    position = cross_positions[item.edition_id].get(item.match_id)
                    if position is None or (position.week, position.slot) != (self.week, self.number):
                        raise ValueError("Cross-week frozen match differs from its exact scheduled round")
        if self.schema_version not in {'calendar_global_slot.v3', 'calendar_global_slot.v4'} and (self.group_withdrawals or self.walkovers):
            raise ValueError('Historical slot cannot acquire withdrawal or walkover evidence')
        if self.schema_version == "calendar_global_slot.v1" and (self.group_tie_decisions or any(isinstance(m, FrozenGroupSlotMatch) for m in self.scheduled) or any(is_group_edition(a) for a in self.authorities)):
            raise ValueError("Historical slot cannot acquire group authority")
        if any(r.edition_id not in {a.edition.edition_id for a in self.authorities} for r in self.group_tie_decisions):
            raise ValueError('Global slot tie decision has a foreign Edition source')
        if len({r.command_id for r in self.group_tie_decisions}) != len(self.group_tie_decisions):
            raise ValueError('Global slot contains duplicate tie decision commands')
        ids = tuple(m.match_id for m in self.scheduled)
        done = tuple(sorted(m.match_id for m in (*self.accepted, *self.walkovers)))
        if len(done) != len(set(done)):
            raise ValueError('A slot match cannot be both played and a walkover')
        if (tuple(m.match_id for m in self.accepted) != tuple(sorted({m.match_id for m in self.accepted}))
            or tuple(m.match_id for m in self.walkovers) != tuple(sorted({m.match_id for m in self.walkovers}))):
            raise ValueError('Slot played and walkover evidence must be canonical')
        if set(self.inherited_match_ids) & set(done) or not set(
            self.inherited_match_ids
        ) <= set(ids):
            raise ValueError("Global slot has invalid inherited match references")
        if (
            not ids
            or ids != tuple(sorted(set(ids)))
            or done != tuple(sorted(set(done)))
            or not set(done) <= set(ids)
        ):
            raise ValueError("Global slot has noncanonical or foreign match evidence")
        snapshot = self.snapshot_fingerprint if self.accepted else None
        if any(
            (m.run_id, m.branch_id, m.week, m.source_checkpoint_fingerprint)
            != (self.run_id, self.branch_id, self.week, snapshot)
            for m in self.accepted
        ):
            raise ValueError("Accepted match differs from frozen global slot owner")
        for record in self.group_withdrawals:
            if (record.run_id, record.branch_id, record.week, record.slot_number) != (
                self.run_id, self.branch_id, self.week, self.number
            ) or record.edition_id not in {a.edition.edition_id for a in self.authorities}:
                raise ValueError('Group withdrawal differs from its slot owner')
        if len({r.command_id for r in self.group_withdrawals}) != len(self.group_withdrawals):
            raise ValueError('Duplicate group withdrawal command')
        for record in self.walkovers:
            item = next(s for s in self.scheduled if s.match_id == record.match_id)
            if (record.run_id, record.branch_id, record.week, record.slot_number,
                record.edition_id, record.source_checkpoint_fingerprint) != (
                self.run_id, self.branch_id, self.week, self.number,
                item.edition_id, self.snapshot_fingerprint
            ) or {record.result.winner_player_id, record.result.loser_player_id} != {
                p.player_id for p in item.projections
            } or not isinstance(item, FrozenGroupSlotMatch):
                raise ValueError('Walkover differs from its frozen group match')
        return self


class GlobalTournamentResult(CalendarFollowupKnockout):
    schema_version: Literal["calendar_followup_knockout.v7"] = (
        "calendar_followup_knockout.v7"
    )

    @property
    def fingerprint(self):
        return _replay_fingerprint(self)

    @property
    def sporting_fingerprint(self):
        return _replay_fingerprint(self, sporting=True)

    @model_validator(mode="after")
    def validate_bracket(self):
        # Actual input/results are independently rebuilt from the slot ledger.
        # This view still enforces complete feeder topology and configured points.
        suffixes = ROUNDS_EIGHT if len(self.entrant_ids) == 8 else ROUNDS
        if (
            len(self.matches) != len(suffixes)
            or len(set(self.entrant_ids)) != len(self.entrant_ids)
            or not self.edition_authority_fingerprint
            or self.scope != "configured_tour_knockout"
        ):
            raise ValueError("Incomplete or unbound global tournament")
        for i, (m, suffix) in enumerate(zip(self.matches, suffixes, strict=True)):
            if (m.run_id, m.week.ordinal, m.match_id) != (
                self.run_id,
                self.week.ordinal,
                f"{self.tournament_id}:{suffix}",
            ) or (
                self.schema_version.endswith(".v7") and m.branch_id != self.branch_id
            ):
                raise ValueError("Global tournament contains a foreign match")
            expected = participants(self.entrant_ids, self.matches[:i], i)
            if (m.result.player_a_id, m.result.player_b_id) != expected:
                raise ValueError(
                    "Global tournament did not consume actual feeder winners"
                )
        if (
            self.prepared_policy is None
            or self.prepared_awards != derive_followup_awards(self)
        ):
            raise ValueError(
                "Global tournament points differ from complete actual results"
            )
        return self


class ForkGlobalTournamentResult(GlobalTournamentResult):
    schema_version: Literal["calendar_followup_knockout.v8"] = (
        "calendar_followup_knockout.v8"
    )


class GlobalCompetitionCheckpoint(CalendarNativeCompetitionCheckpoint):
    schema_version: Literal["calendar_sporting_checkpoint.v13"] = (
        "calendar_sporting_checkpoint.v13"
    )
    competition_root: (
        FaxSportingRoot
        | NativeSportingRoot
        | CalendarSportingCheckpoint
        | CalendarNativeSportingCheckpoint
        | CalendarNativeCompetitionCheckpoint
    )
    events: tuple[
        GlobalSlot | CalendarNativeSportingWeek | CalendarFollowupKnockout, ...
    ] = ()

    @property
    def fingerprint(self):
        return _replay_fingerprint(self)

    @property
    def source_checkpoint(self):
        return getattr(
            self.competition_root, "source_checkpoint", self.competition_root
        )

    @property
    def players(self):
        # A pure function of this frozen checkpoint; inside a replay scope the
        # same tuple is returned for the same object (see replay_scope).
        from beta_engine.domain.replay_scope import identity_value

        return identity_value(self, "terminal_players", self._terminal_players)

    def _terminal_players(self):
        # A weekly advance carries the entire successor roster. Earlier match
        # effects are already represented in that snapshot. This is only a
        # projection; chronological event and fingerprint validation is unchanged.
        for index in range(len(self.events) - 1, -1, -1):
            event = self.events[index]
            if isinstance(event, CalendarNativeSportingWeek):
                players = event.advance.target_players
                suffix = self.events[index + 1 :]
                break
        else:
            players = self.competition_root.players
            suffix = self.events
        return terminal_players(
            players,
            (
                match
                for event in suffix
                for match in (
                    event.accepted if isinstance(event, GlobalSlot) else event.matches
                )
            ),
        )

    @property
    def tournaments(self):
        from beta_engine.domain.replay_scope import identity_value

        return identity_value(self, "tournaments", self._tournaments)

    def _tournaments(self):
        return (
            self.competition_root.tournaments
            + tuple(e for e in self.events if isinstance(e, CalendarFollowupKnockout))
            + self._window_tournaments()
        )

    def _window_tournaments(self):
        split = split_editions(self.events)
        if not split:
            return completed_tournaments(self.events)
        # Closed Editions whose first slots are archived, see experiment_gen2.closing_rule.
        whole = {a.edition.edition_id for e in self.events if isinstance(e, GlobalSlot) for a in e.authorities} - split
        return completed_tournaments(self.events, edition_ids=whole)

    def tournaments_for(self, edition_ids):
        selected = frozenset(edition_ids)
        if not selected:
            return ()
        return (
            tuple(
                e
                for e in self.competition_root.tournaments
                if e.tournament_id in selected
            )
            + tuple(
                e
                for e in self.events
                if isinstance(e, CalendarFollowupKnockout)
                and e.tournament_id in selected
            )
            + completed_tournaments(self.events, edition_ids=selected)
        )

    @property
    def played_continuations(self):
        return self.competition_root.played_continuations + tuple(
            m
            for e in self.events
            if not isinstance(e, CalendarNativeSportingWeek)
            for m in (e.accepted if isinstance(e, GlobalSlot) else e.matches)
        )

    @property
    def played_continuation_count(self):
        return self._window_played_continuation_count()

    def _window_played_continuation_count(self):
        return count_played_continuations(self.competition_root, materialized=True) + sum(
            len(event.accepted) if isinstance(event, GlobalSlot) else len(event.matches)
            for event in self.events
            if not isinstance(event, CalendarNativeSportingWeek)
        )

    @property
    def week_events(self):
        # The public match-count reader needs each accepted match exactly once.
        return (
            self.competition_root.week_events
            + tuple(
                m for e in self.events if isinstance(e, GlobalSlot) for m in e.accepted
            )
            + tuple(e for e in self.events if isinstance(e, CalendarFollowupKnockout))
        )


def _check_amendments(tour):
    if tour.policies != tour.competition_root_tour.policies:
        raise ValueError("RANKING_AMENDMENT_ROOT_CHANGED")
    dates = {p.effective_week.ordinal for p in tour.policies}
    previous = -1
    for event in tour.ranking_amendments:
        date = event.effective_week
        if (date.calendar != tour.week.calendar or event.decided_week.calendar != tour.week.calendar
                or event.decided_week.ordinal > tour.week.ordinal or date.ordinal != event.decided_week.ordinal + 1
                or date.ordinal <= previous or date.ordinal in dates):
            raise ValueError("RANKING_AMENDMENT_OUT_OF_ORDER")
        previous = date.ordinal


class GlobalTourState(CalendarNativeCompetitionTourState):
    ranking_amendments: tuple[BestNAmendment, ...] = Field(default=(), exclude_if=lambda items: not items)

    @model_validator(mode="after")
    def check_amendments(self):
        if self.ranking_amendments:
            _check_amendments(self)
        return self

    schema_version: Literal["calendar_tour_authority.v5"] = "calendar_tour_authority.v5"
    competition_root_tour: (
        CalendarTourState | CalendarNativeTourState | CalendarNativeCompetitionTourState
    )

    @property
    def fingerprint(self):
        return _replay_fingerprint(self)


def upgrade(state, checkpoint, head):
    if isinstance(state, GlobalTourState):
        return state, checkpoint
    values = {k: getattr(state, k) for k in CalendarTourState.model_fields}
    tour = GlobalTourState.model_construct(
        **{
            **values,
            "schema_version": "calendar_tour_authority.v5",
            "competition_root_tour": state,
            "competition_root_saved_head": head,
        }
    )
    cp = GlobalCompetitionCheckpoint(
        run_id=checkpoint.run_id,
        branch_id=checkpoint.branch_id,
        competition_root=checkpoint,
    )
    return tour.model_copy(update={"checkpoint_fingerprint": cp.fingerprint}), cp


def participants(ids, matches, index):
    first = len(ids) // 2
    if index < first:
        return tuple(ids[index * 2 : index * 2 + 2])
    offset = (
        (index - first) * 2
        if len(ids) == 8 and index < 6
        else 4
        if len(ids) == 8
        else 0
    )
    feeders = (offset, offset + 1)
    if any(i >= len(matches) or matches[i] is None for i in feeders):
        return ()
    return tuple(matches[i].result.winner_player_id for i in feeders)


def _slots_by_edition(slots, edition_ids):
    """Index complete frozen slots, without changing ledger order or ownership."""
    if not edition_ids:
        return {}
    if len(edition_ids) == 1:
        eid = next(iter(edition_ids))
        relevant = tuple(
            slot for slot in slots
            if isinstance(slot, GlobalSlot)
            and any(match.edition_id == eid for match in slot.scheduled)
        )
        return {eid: relevant} if relevant else {}
    indexed = {}
    for slot in slots:
        if not isinstance(slot, GlobalSlot):
            continue
        # An Edition may own several scheduled matches in one shared slot.
        # Keep each occurrence of that slot once, even if the ledger repeats
        # it (the downstream validators must still reject repeated evidence).
        present = {match.edition_id for match in slot.scheduled}
        for eid in present & edition_ids:
            indexed.setdefault(eid, []).append(slot)
    return {eid: tuple(relevant) for eid, relevant in indexed.items()}


def _canonical_slot_result(authority, relevant, owner):
    """Later Editions do not change this Edition's frozen slot ledger."""
    from beta_engine.domain.replay_scope import identity_values

    # Keep every selected slot, in order, even a repeated one. A new match
    # or reassignment must pass the canonical feeder validator again.
    return identity_values(
        "canonical_slot_result", (authority, *relevant),
        lambda: completed_canonical_result(authority, relevant, owner=owner),
        key=(owner,),
    )


def split_editions(events, authorities=None):
    """Cross-week Editions, of the slots or given, whose schedule begins before the first week of ``events``."""
    from beta_engine.domain.tournaments.native_cross_week import is_cross_week

    if not events or not isinstance(events[0], CalendarNativeSportingWeek):
        return frozenset()
    start = events[0].advance.target_week.ordinal
    if authorities is None:
        authorities = (a for e in events if isinstance(e, GlobalSlot) for a in e.authorities)
    return frozenset(
        a.edition.edition_id for a in authorities
        if is_cross_week(a) and a.canonical_binding.schedule.qualification[0].week.ordinal < start
    )


def completed_tournaments(events, *, owner=None, edition_ids=None):
    """Derive terminal projections without rewriting shared frozen slots.

    A history reader may select Edition authorities, not strip other matches
    from a slot: all accepted records share its original snapshot fingerprint.
    """
    slots = tuple(e for e in events if isinstance(e, GlobalSlot))
    selected = None if edition_ids is None else frozenset(edition_ids)
    scope = _replay_projections.get()
    key = (tuple(id(slot) for slot in slots), owner, selected)
    if scope is not None and key in scope["tournaments"]:
        return scope["tournaments"][key][1]
    authorities = {a.edition.edition_id: a for e in slots for a in e.authorities}
    matches = {m.match_id: m for e in slots for m in e.accepted}
    canonical_ids = {
        eid for eid, a in authorities.items()
        if (selected is None or eid in selected) and is_canonical_edition(a)
    }
    by_edition = _slots_by_edition(slots, canonical_ids)
    result = []
    for eid, a in sorted(authorities.items()):
        if selected is not None and eid not in selected:
            continue
        if is_canonical_edition(a):
            event = _canonical_slot_result(a, by_edition.get(eid, ()), owner)
            if event is not None:
                result.append(event)
            continue
        if is_group_edition(a):
            event = completed_group_result(a, slots, owner=owner)
            if event is not None:
                result.append(event)
            continue
        ordered = tuple(matches.get(f"{eid}:{suffix}") for suffix in bracket(a))
        if any(m is None for m in ordered):
            continue
        first = next(e for e in slots if any(s.edition_id == eid for s in e.scheduled))
        # One completed knockout is a pure function of exactly these immutable
        # inputs. Every successor checkpoint of a replay has a new slot tuple,
        # so the whole-ledger memo above missed on each slot and re-derived and
        # re-validated every earlier tournament (quadratic in the history).
        # Reuse within this projection scope only, keyed by the identities of
        # the same objects, which the entry keeps alive.
        edition_memo = scope.setdefault("completed_knockouts", {}) if scope is not None else None
        edition_key = (eid, id(a), tuple(id(m) for m in ordered), id(first), owner)
        known = edition_memo.get(edition_key) if edition_memo is not None else None
        if known is not None:
            result.append(known[1])
            continue
        source = next(
            s.source_saved_head for s in first.scheduled if s.edition_id == eid
        )
        policy = (
            CalendarFollowupEightPointPolicy
            if len(ordered) == 7
            else CalendarFollowupPointPolicy
        )(
            category_label=eid,
            validity_weeks=a.edition.validity_weeks,
            **a.edition.point_table,
        )
        model = (
            ForkGlobalTournamentResult if owner is not None else GlobalTournamentResult
        )
        event = model.model_construct(
            run_id=first.run_id,
            branch_id=owner or first.branch_id,
            tournament_id=eid,
            command_id="global-tournament:" + a.execution_fingerprint,
            source_saved_head=source,
            source_checkpoint_fingerprint=first.source_checkpoint_fingerprint,
            week=first.week,
            seed=a.edition.simulation_seed,
            entrant_ids=tuple(s.player_id for s in a.draw.main.slots),
            operator_label="Global Simulation Slots",
            audit_reason="Actual matches from the shared frozen slot ledger",
            request_fingerprint=a.execution_fingerprint,
            matches=ordered,
            prepared_policy=policy,
            prepared_awards=(),
            edition_authority_fingerprint=a.execution_fingerprint,
            scope="configured_tour_knockout",
        )
        event = event.model_copy(
            update={"prepared_awards": derive_followup_awards(event)}
        )
        # These matches were already decoded/validated as part of the slot
        # ledger. Validate the derived bracket and its typed fields without a
        # JSON round trip that reparses every rally in every historical week.
        # The slot command verifier still independently replays MatchEngine.
        validated = model.model_validate({
            key: getattr(event, key) for key in model.model_fields
        })
        if edition_memo is not None:
            edition_memo[edition_key] = ((a, ordered, first), validated)
            while len(edition_memo) > 4096:
                edition_memo.pop(next(iter(edition_memo)))
        result.append(validated)
    result = tuple(result)
    if scope is not None:
        # Keep slot references so Python cannot recycle their identities while
        # this private value projection is retained. Changed slots are new models.
        scope["tournaments"][key] = (slots, result)
        while len(scope["tournaments"]) > 16:
            scope["tournaments"].pop(next(iter(scope["tournaments"])))
    return result


def next_schedule(state, checkpoint):
    """Schedule only; never execute MatchEngine during inspection or preview."""
    slots = tuple(
        e
        for e in getattr(checkpoint, "global_slots", getattr(checkpoint, "events", ()))
        if isinstance(e, GlobalSlot)
    )
    opened = next((s for s in slots if s.remaining), None)
    if opened is not None:
        if opened.week.ordinal != state.week.ordinal:
            raise ValueError("Unresolved global slot belongs to an earlier week")
        return (
            opened.number,
            tuple(
                (
                    next(
                        a
                        for a in opened.authorities
                        if a.edition.edition_id == s.edition_id
                    ),
                    s.index,
                    tuple(p.player_id for p in s.projections),
                )
                for s in opened.remaining
            ),
            opened,
        )
    history = getattr(checkpoint, "history_global_slots", slots)
    accepted = group_resolved_matches(tuple(s for s in history if isinstance(s, GlobalSlot)))
    eligible = tuple(a for a in state.editions if is_slot_edition(a) and not a.tournament_fingerprint)
    cross_ids = {a.edition.edition_id for a in eligible if is_cross_week(a)}
    by_edition = _slots_by_edition(history, cross_ids)
    due = []
    for a in eligible:
        if is_cross_week(a):
            relevant = by_edition.get(a.edition.edition_id, ())
            due.extend((slot, a, index, ids) for index, slot, ids in
                       due_rounds_cross_week(a, relevant, current=state.week))
            continue
        if a.edition.week.ordinal != state.week.ordinal:
            continue
        if not a.draw:
            number = (group_day_slot(a.edition, 1) if is_group_edition(a)
                      else a.edition.start_slot + 3)
            due.append((number, a, 0, ()))
            continue
        try:
            plan = edition_plan(a, accepted, history)
        except TournamentGroupStandingsUnresolvedTie:
            # Reserve the dependent playoff slot: never advance past it and
            # then resume from a later sporting snapshot after Admin resolves it.
            if a.edition.group_configuration.format_kind == "groups_knockout":
                schedule = a.draw.schedule
                due.append((group_knockout_slot(a.edition, schedule.match_day_count, 1),
                            a, len(schedule.matches), ()))
            continue
        missing = [(i, item) for i, item in enumerate(plan) if item[0] not in accepted]
        if not missing:
            continue
        number = min(item[1] for _, item in missing)
        for index, (_, n, ids, _) in missing:
            if n == number:
                due.append((number, a, index, ids))
    if not due:
        return None, (), None
    number = min(d[0] for d in due)
    return number, tuple((a, i, ids) for n, a, i, ids in due if n == number), None


def freeze_slot(state, checkpoint, *, world, lifecycle, health, source, head):
    # Replay and apply may need the same freshly verified frozen inputs in
    # succession. Keep only the last slot and never reuse it across scopes.
    scope = _replay_projections.get()
    inputs = (state, checkpoint, world, lifecycle, health, source)
    last = scope.get("last_frozen_slot") if scope is not None else None
    if last is not None and last[0] == head and all(a is b for a, b in zip(last[1], inputs, strict=True)):
        return last[2]
    result = _freeze_slot(state, checkpoint, world=world, lifecycle=lifecycle,
                          health=health, source=source, head=head)
    if scope is not None:
        scope["last_frozen_slot"] = (head, inputs, result)
    return result


def _freeze_slot(state, checkpoint, *, world, lifecycle, health, source, head):
    number, due, opened = next_schedule(state, checkpoint)
    if number is None:
        raise ValueError("No unresolved global match slot in the current week")
    if opened is not None:
        return opened
    history = getattr(checkpoint, "history_global_slots", getattr(checkpoint, "events", ()))
    for authority, _, player_ids in due:
        if is_group_edition(authority) and authority.draw and not player_ids:
            matches = {m.match_id: m for s in history if isinstance(s, GlobalSlot)
                       for m in s.accepted}
            edition_plan(authority, matches, history)
    ids = [
        a.edition.edition_id
        for a in state.editions
        if a.edition.week.ordinal == state.week.ordinal
        and not a.result_confirmed
        and not is_slot_edition(a)
        and a.edition.start_slot + 3 <= number
    ]
    if ids:
        raise ValueError(
            "Earlier legacy Edition requires its preserved executor: " + ", ".join(ids)
        )
    if any(not a.draw for a, _, _ in due):
        raise ValueError(
            "Slot requires reviewed Saved draws: "
            + ", ".join(a.edition.edition_id for a, _, _ in due if not a.draw)
        )
    authorities = tuple(
        sorted(
            {a.edition.edition_id: a for a, _, _ in due}.values(),
            key=lambda a: a.edition.edition_id,
        )
    )
    players = checkpoint.players
    initial = GlobalSlot.model_construct(
        schema_version="calendar_global_slot.v4" if any(is_canonical_edition(a) for a in authorities) else "calendar_global_slot.v2" if any(is_group_edition(a) for a in authorities) else "calendar_global_slot.v1",
        run_id=state.run_id,
        branch_id=state.branch_id,
        week=lifecycle.week,
        number=number,
        source_checkpoint_fingerprint=checkpoint.fingerprint,
        source_health_fingerprint=health.fingerprint,
        players=players,
        authorities=authorities,
        scheduled=(),
        accepted=(),
    )
    baseline = SimpleNamespace(players=players, fingerprint=initial.snapshot_fingerprint)
    project = native_projection_builder(baseline, world, lifecycle, source)
    profiles = {p.player_id: p for p in health.players}
    scheduled = []
    for a, i, pids in due:
        mid = slot_match_id(a, i)
        medical = EffectiveMatchHealthSnapshot(
            player_profiles=tuple(project_player_health(profiles[pid]) for pid in pids)
        )
        scheduled.append(
            (FrozenCanonicalSlotMatch if is_canonical_edition(a) else FrozenGroupSlotMatch if is_group_edition(a) else FrozenSlotMatch)(
                **({"effective_match_format": (a.draw.schedule.matches[i].effective_match_format
                    if i < len(a.draw.schedule.matches) else EffectiveMatchFormatSnapshot.create(
                        format=MatchFormat(best_of=a.edition.group_configuration.knockout_best_of, games_to=11, win_by=2),
                        source_scope="phase_override", source_key=a.edition.fingerprint + ":knockout",
                    ))} if is_group_edition(a) else {}),
                edition_id=a.edition.edition_id,
                index=i,
                match_id=mid,
                seed=match_seed(a, mid),
                projections=project(pids),
                health=medical,
                source_saved_head=a.played_saved_head or head,
                sequence=1,
            )
        )
    # Only the length matters; do not reconstruct all accepted Match evidence
    # once per scheduled match. Preserve the same inherited history count.
    sequence_base = count_played_continuations(checkpoint)
    scheduled = tuple(
        s.model_copy(update={"sequence": sequence_base + i + 1})
        for i, s in enumerate(sorted(scheduled, key=lambda s: s.match_id))
    )
    return _validated_slot(initial.model_copy(update={"scheduled": scheduled}))


def _roster_texts(players):
    """``written_records``, read once in one step for this exact tuple: a slot is frozen, checked and played there."""
    from beta_engine.domain.replay_scope import identity_values

    return identity_values("slot_roster_texts", (players,), lambda: written_records(players))


def _validated_slot(value):
    """The strict JSON decoding of ``value``, which decodes only the records that are new.

    Neighbouring slots freeze nearly the same 1,040 records: a slot changes
    those of its own participants. The active ``DrawPlans`` of the runtime hold
    the decoded records of the last slot. One of them stands for a record with
    equal canonical text, after its own current text was read again. The rest is
    decoded, and the complete slot validated, every time.
    """
    from beta_engine.domain.tournaments.inspection_inputs import active_draw_plans

    memo = active_draw_plans()
    texts = _roster_texts(value.players) if memo is not None else None
    if texts is None:
        return _validated_slot_json(value.model_dump_json())
    known = memo.roster(len(texts), written_records)
    if known is None:
        slot = _validated_slot_json(value.model_dump_json())
    else:
        new = tuple(i for i, text in enumerate(texts) if text != known[0][i])
        body = value.model_copy(update={"players": tuple(value.players[i] for i in new)})
        try:
            slot = GlobalSlot.model_validate_json(body.model_dump_json(), context=KnownSlotRoster(known[1], new))
        except ValueError:  # the complete slot gives the ordinary error with its real position
            return _validated_slot_json(value.model_dump_json())
        if memo.verify and slot != GlobalSlot.model_validate_json(value.model_dump_json()):
            raise ValueError("Remembered slot records differ from their complete decoding")
    if _roster_texts(slot.players) != texts:
        raise ValueError("Decoded slot records differ from their frozen source")
    memo.remember_roster(texts, slot.players)
    return slot


MAX_VALIDATED_SLOT_TEXTS = 8


def _validated_slot_json(text):
    """``GlobalSlot.model_validate_json(text)``, shared by exact text in one replay.

    Strict JSON validation is a pure function of the text: the same characters
    always yield an equal frozen slot or the same error. Separate private
    inputs can still produce identical text (for example during an independent
    prefix replay). Only successful results are kept, keyed by the SHA-256 of
    the complete text, in the private replay scope.
    """
    scope = _replay_projections.get()
    if scope is None:
        return GlobalSlot.model_validate_json(text)
    memo = scope.setdefault("validated_slot_texts", {})
    key = hashlib.sha256(text.encode() if isinstance(text, str) else text).digest()
    known = memo.get(key)
    if known is not None:
        return known
    slot = GlobalSlot.model_validate_json(text)
    memo[key] = slot
    while len(memo) > MAX_VALIDATED_SLOT_TEXTS:
        memo.pop(next(iter(memo)))
    return slot


def _prepare_match_inputs(slot, item):
    snapshot = slot.snapshot_fingerprint
    ctx = MatchContext(
        match_id=item.match_id,
        player_a=canonical_participant(item.projections[0]),
        player_b=canonical_participant(item.projections[1]),
        best_of=item.effective_match_format.format.best_of if isinstance(item, FrozenGroupSlotMatch) else 5,
        games_to=11,
        win_by=2,
    )
    nested = {
        "command_id": "global-match:"
        + canonical_hash({"slot": snapshot, "match": item.match_id}),
        "match_id": item.match_id,
        "expected_saved_head": item.source_saved_head,
        "expected_checkpoint_fingerprint": snapshot,
        "player_a_id": item.projections[0].player_id,
        "player_b_id": item.projections[1].player_id,
        "seed": item.seed,
        "operator_label": "Global Simulation Slots",
        "audit_reason": "Actual match from the shared frozen slot snapshot",
    }
    inputs = {
        "schema_version": "calendar_continuation_match.v3" if isinstance(item, FrozenGroupSlotMatch) else "calendar_continuation_match.v2",
        "run_id": slot.run_id,
        "branch_id": slot.branch_id,
        "week": slot.week,
        "sequence": item.sequence,
        "command_id": nested["command_id"],
        "match_id": item.match_id,
        "source_saved_head": item.source_saved_head,
        "source_checkpoint_fingerprint": snapshot,
        "seed": item.seed,
        "operator_label": nested["operator_label"],
        "audit_reason": nested["audit_reason"],
        "request_fingerprint": canonical_hash(
            {"run_id": slot.run_id, "branch_id": slot.branch_id, "command": nested}
        ),
        "input_context": ctx,
        "canonical_projections": item.projections,
        "projection_policy": CanonicalMatchInputProjectionPolicy(),
        "state_policy": CalendarMatchStatePolicy(),
        "source_health_fingerprint": slot.source_health_fingerprint,
        "effective_health": item.health,
    }
    anchor = continuation_anchor(SimpleNamespace(**inputs))
    return ctx, inputs, anchor


def _slot_effect_roster(players):
    """Index the original ordered roster once, only for one bulk slot."""
    indexed = {}
    for position, player in enumerate(players):
        indexed.setdefault(player.player_id, []).append((position, player))
    return players, indexed


def _effect_players(players, roster, ids):
    if roster is None or roster[0] is not players:
        # Never use an index belonging to another frozen slot.
        return players
    # Match the full-scan predicate exactly, including order, missing
    # participants and duplicates in malformed input. Never substitute the
    # frozen projection's form/sharpness/fatigue for the actual roster.
    selected = [
        item for pid in dict.fromkeys(ids) for item in roster[1].get(pid, ())
    ]
    return tuple(player for _, player in sorted(selected, key=lambda item: item[0]))


def _finalize_slot_match(slot, ctx, inputs, anchor, result, *, _observe_match=None, _effect_roster=None):
    snapshots = [] if _observe_match is not None else None
    ids = (ctx.player_a.player.player_id, ctx.player_b.player.player_id)
    players = _effect_players(slot.players, _effect_roster, ids)
    _, effects = continuation_effects(
        SimpleNamespace(players=players), ctx, result, inputs["state_policy"],
        _observe_result=snapshots.append if snapshots is not None else None,
    )
    match = CalendarContinuationMatch(
        **inputs, result=result, effects=effects, log_anchor_hash=anchor
    )
    if snapshots is not None and len(snapshots) == 1:
        _observe_match(match, snapshots[0])
    return match


def _simulate_worker_task(task):
    ctx_json, seed, anchor, health_json = task
    ctx = MatchContext.model_validate_json(ctx_json)
    health = EffectiveMatchHealthSnapshot.model_validate_json(health_json)
    result = MatchEngine(DeterministicRng(seed)).simulate(
        ctx, log_anchor_hash=anchor, effective_match_health=health,
    )
    return result.model_dump_json()


_SLOT_POOL_LOCK = threading.Lock()
_SLOT_POOL = None
_SLOT_POOL_SIZE = 0


def _close_slot_pool():
    global _SLOT_POOL, _SLOT_POOL_SIZE
    with _SLOT_POOL_LOCK:
        if _SLOT_POOL is not None:
            _SLOT_POOL.terminate()
            _SLOT_POOL.join()
            _SLOT_POOL = None
            _SLOT_POOL_SIZE = 0


atexit.register(_close_slot_pool)


def _get_slot_pool(workers: int):
    global _SLOT_POOL, _SLOT_POOL_SIZE
    with _SLOT_POOL_LOCK:
        if _SLOT_POOL is not None and _SLOT_POOL_SIZE == workers:
            return _SLOT_POOL
        if _SLOT_POOL is not None:
            _SLOT_POOL.terminate()
            _SLOT_POOL.join()
        _SLOT_POOL = multiprocessing.get_context("fork").Pool(processes=workers)
        _SLOT_POOL_SIZE = workers
        return _SLOT_POOL


def _slot_worker_count() -> int:
    raw = os.environ.get("SQUASH_GEN2_SLOT_WORKERS", "1")
    try:
        n = int(raw)
    except ValueError:
        return 1
    return n if (n > 1 and sys.platform == "linux") else 1


def _calculate_slot_matches_parallel(slot, playable, workers: int):
    prepared = [_prepare_match_inputs(slot, item) for item in playable]
    tasks = [
        (ctx.model_dump_json(), item.seed, anchor, item.health.model_dump_json())
        for item, (ctx, _inputs, anchor) in zip(playable, prepared, strict=True)
    ]
    pool = _get_slot_pool(min(workers, len(playable)))
    result_jsons = pool.map(_simulate_worker_task, tasks)
    roster = _slot_effect_roster(slot.players)
    return tuple(
        _finalize_slot_match(
            slot, ctx, inputs, anchor, MatchResult.model_validate_json(res_json),
            _effect_roster=roster,
        )
        for (ctx, inputs, anchor), res_json in zip(prepared, result_jsons, strict=True)
    )


def _already_played(slot, playable):
    """Nobody waits for the source of a single match, but it may hold the result already."""
    finished = getattr(slot_match_source.get(), "finished", None)
    return bool(playable) and finished is not None and finished(slot, playable)


def _sourced_matches(slot, playable, roster):
    """The matches played by the active source, or None to play them here."""
    source, scope = slot_match_source.get(), _replay_projections.get()
    if source is None or (scope is not None and scope.get("match_results") is not None):
        return None
    results = source(slot, playable, _prepare_match_inputs)
    if results is None:
        return None
    played = [None] * len(playable)
    with closing(results):
        for index, (ctx, inputs, anchor), result in results:
            played[index] = _finalize_slot_match(slot, ctx, inputs, anchor, result, _effect_roster=roster)
    return tuple(played)


def calculate_match(slot, item, *, _observe_match=None, _effect_roster=None):
    ctx, inputs, anchor = _prepare_match_inputs(slot, item)
    result = _simulate_slot_match(ctx, seed=item.seed, anchor=anchor, health=item.health)
    return _finalize_slot_match(
        slot, ctx, inputs, anchor, result, _observe_match=_observe_match,
        _effect_roster=_effect_roster,
    )


def _simulate_slot_match(context, *, seed, anchor, health):
    scope = _replay_projections.get()
    cache = scope.get("match_results") if scope is not None else None
    if cache is None:
        return MatchEngine(DeterministicRng(seed)).simulate(
            context, log_anchor_hash=anchor, effective_match_health=health,
        )
    # Memoize expected engine output, never the match supplied by Saved storage.
    # Exact inputs bind the replay; fresh decoding keeps nested logs isolated.
    key = (seed, anchor, context.model_dump_json().encode(), health.model_dump_json().encode(),
           getattr(match_rng_source.get(), "sport_rng", None))
    previous = cache.pop(key, None)
    if previous is not None:
        cache[key] = previous
        return MatchResult.model_validate_json(previous[1])
    result = MatchEngine(DeterministicRng(seed)).simulate(
        context, log_anchor_hash=anchor, effective_match_health=health,
    )
    encoded = result.model_dump_json().encode()
    size = 128 + len(anchor) + len(key[2]) + len(key[3]) + len(encoded)
    if size <= _MATCH_REPLAY_BYTES:
        while scope["match_result_bytes"] + size > _MATCH_REPLAY_BYTES:
            removed_size, _ = cache.pop(next(iter(cache)))
            scope["match_result_bytes"] -= removed_size
        cache[key] = (size, encoded)
        scope["match_result_bytes"] += size
    return result


def accept_slot(checkpoint, slot, *, match_id=None, _observe_match=None):
    selected = tuple(
        s for s in slot.remaining if match_id is None or s.match_id == match_id
    )
    if not selected:
        raise ValueError("Selected match is not unresolved in the nearest global slot")
    selected_ids = {m.match_id for m in selected}
    walkovers = pending_group_walkovers(checkpoint, slot)
    for item in selected:
        if item.match_id in walkovers:
            continue
        if any(p.numeric_calibration_required for p in item.health.player_profiles):
            raise ValueError(
                f"Global slot {slot.number}, {item.match_id}: unresolved numeric Health effects"
            )
    for pid, ids in playing_slot_conflicts(checkpoint, slot).items():
        if selected_ids.intersection(ids):
            raise ValueError(
                f"Global slot {slot.number}: player {pid} collides in {', '.join(ids)}"
            )
    playable = tuple(s for s in selected if s.match_id not in walkovers)
    # The legacy fork pool does not transmit a career RNG. V3 uses the
    # contract-aware Gen II worker source below, or the current process.
    source = match_rng_source.get()
    workers = 0 if getattr(source, "sport_rng", None) else _slot_worker_count()
    if (
        workers > 1
        and _observe_match is None
        and _replay_projections.get() is None
        and len(playable) >= 4
    ):
        played = _calculate_slot_matches_parallel(slot, playable, workers)
    elif len(playable) < 2 and not _already_played(slot, playable):
        # Keep the ordinary full roster scan for isolated matches.
        played = tuple(calculate_match(slot, item) for item in playable)
    else:
        roster = _slot_effect_roster(slot.players)
        observer = None if slot.accepted else _observe_match
        played = _sourced_matches(slot, playable, roster) if observer is None else None
        if played is None:
            played = tuple(
                calculate_match(slot, item, _observe_match=observer, _effect_roster=roster)
                for item in playable
            )
    accepted = tuple(sorted((*slot.accepted, *played), key=lambda m: m.match_id))
    nonplayed = tuple(sorted((*slot.walkovers, *(walkovers[s.match_id] for s in selected
        if s.match_id in walkovers)), key=lambda m: m.match_id))
    successor = slot.model_copy(update={"accepted": accepted, 'walkovers': nonplayed,
        **({'schema_version': 'calendar_global_slot.v3'} if nonplayed and slot.schema_version != 'calendar_global_slot.v4' else {})})
    if getattr(checkpoint, "schema_version", None) == "native_fork_competition.v1":
        return checkpoint.with_global_slot(successor), successor
    events = checkpoint.events
    if (
        events
        and isinstance(events[-1], GlobalSlot)
        and events[-1].week == slot.week
        and events[-1].number == slot.number
    ):
        events = events[:-1]
    return checkpoint.model_copy(update={"events": (*events, successor)}), successor


def playing_slot_conflicts(checkpoint, slot):
    history = getattr(checkpoint, 'history_global_slots', getattr(checkpoint, 'events', ()))
    resolved = group_resolved_matches(tuple(s for s in history if isinstance(s, GlobalSlot)))
    nonplayed = set(pending_group_walkovers(checkpoint, slot)) | {m.match_id for m in slot.walkovers}
    nonplayed.update(mid for mid in slot.inherited_match_ids if isinstance(resolved.get(mid), NativeGroupWalkover))
    seen = {}
    for item in slot.scheduled:
        if item.match_id not in nonplayed:
            for player in item.projections:
                seen.setdefault(player.player_id, []).append(item.match_id)
    return {pid: tuple(sorted(ids)) for pid, ids in sorted(seen.items()) if len(ids) > 1}


def inherit_open_slot(slot, *, branch_id):
    """New fork snapshot references accepted source matches without re-owning them."""
    value = slot.model_copy(
        update={
            "branch_id": branch_id,
            "accepted": (),
            'walkovers': (),
            'group_withdrawals': (),
            "inherited_match_ids": tuple(
                sorted(
                    set(slot.inherited_match_ids) | {m.match_id for m in (*slot.accepted, *slot.walkovers)}
                )
            ),
        }
    )
    value = value.model_copy(
        update={
            "scheduled": tuple(
                s.model_copy(
                    update={
                        "projections": tuple(
                            p.model_copy(
                                update={
                                    "source_sporting_fingerprint": value.snapshot_fingerprint
                                }
                            )
                            for p in s.projections
                        )
                    }
                )
                for s in value.scheduled
            )
        }
    )
    return GlobalSlot.model_validate_json(value.model_dump_json())
