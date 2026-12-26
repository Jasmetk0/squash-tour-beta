"""Bounded value cache for decoding already authenticated original Saved inputs.

This is never a physical-row validation proof. Callers still authenticate owners,
ancestry and actual dependencies before decoding. Each lookup hashes the complete
current payload; a declared Saved hash cannot authorize reuse. Repository-local
retention and defensive copies isolate databases, requests and mutable model data.
"""

import hashlib
import math
from copy import deepcopy
from dataclasses import fields, is_dataclass
from enum import Enum
from itertools import islice
from types import SimpleNamespace
from typing import NamedTuple

from pydantic import BaseModel

from beta_engine.domain.run_revisions import canonical_json

MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_SOURCES = 2
MAX_GLOBAL_TOUR_BYTES = 64 * 1024 * 1024
MAX_LIVE_COMPONENT_BYTES = 64 * 1024 * 1024
_MODEL_SCALAR_TYPES = (type(None), str, int, bool, float, bytes)


class _GlobalTourValue(NamedTuple):
    # A complete-payload adapter, not a second retained checkpoint. Its private
    # references are resolved under the cache lock, then copied outside it.
    checkpoint_key: tuple
    other: tuple
    evidence_key: tuple | None = None


def _value_identity(run_id, branch_id, payload):
    serialized = canonical_json(payload).encode('utf-8')
    return len(serialized), (run_id, branch_id, hashlib.sha256(serialized).digest())


def _global_cache(repository):
    cache = getattr(repository, '_global_tour_projection_cache', None)
    if cache is None:
        cache = repository._global_tour_projection_cache = {}
    return cache


def _trim_global_cache(cache, *, entry_limit=4):
    # Preserve the original two-source whole-DTO reuse contract. Components and
    # adapters still share the same four entries and unchanged byte ceiling.
    adapters = [key for key, entry in cache.items() if isinstance(entry[1], _GlobalTourValue)]
    for key in adapters[:-2]:
        cache.pop(key)
    while len(cache) > entry_limit or sum(entry[0] for entry in cache.values()) > MAX_GLOBAL_TOUR_BYTES:
        oldest = next(iter(cache))
        cache.pop(oldest)
        # An adapter never keeps an evicted checkpoint alive out of budget.
        for key, entry in list(cache.items()):
            if isinstance(entry[1], _GlobalTourValue) and entry[1].checkpoint_key == oldest:
                cache.pop(key)


def _global_component(source):
    content = source.payload.get('content', {})
    if not isinstance(content, dict):
        return None
    cp = content.get('calendar_player_sporting_checkpoint')
    tour = content.get('calendar_tour_authority')
    if (isinstance(cp, dict) and isinstance(cp.get('state'), dict)
        and cp['state'].get('schema_version') == 'calendar_sporting_checkpoint.v13'
        and isinstance(tour, dict) and isinstance(tour.get('state'), dict)
        and tour['state'].get('schema_version') == 'calendar_tour_authority.v5'):
        return cp
    return None


def _checked_checkpoint(value, component, run_id, branch_id):
    if (value.schema_version, value.run_id, value.branch_id, value.fingerprint) != (
        'calendar_sporting_checkpoint.v13', run_id, branch_id, component['fingerprint'],
    ):
        raise ValueError('Prevalidated Saved sporting scope/hash changed')
    return value


def _same_checkpoint(value, retained):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalCompetitionCheckpoint

    # Fingerprints of this exact model depend on its complete field values.
    # Equality to the private, strictly checked value for this complete key
    # preserves that model guard without another full canonical serialization.
    # Unknown types/subclasses retain the ordinary fingerprint check.
    return (type(value) is GlobalCompetitionCheckpoint
        and type(retained) is GlobalCompetitionCheckpoint and _same_model_value(value, retained))


def _same_model_value(value, retained):
    """Type-exact data equality; Python's True == 1 cannot preserve a hash.

    Inspect every field, without an object-identity shortcut. Unknown value
    types conservatively use the original fingerprint/copy path instead.
    """

    pending = [(value, retained)]
    while pending:
        left, right = pending.pop()
        left_type = type(left)
        if left_type is not type(right):
            return False
        if left_type is float:
            # Exact representation is required for canonical hashes, including
            # signed zero. NaN never establishes reusable value equality.
            if math.isnan(left) or left.hex() != right.hex():
                return False
        elif left_type in _MODEL_SCALAR_TYPES:
            if left != right:
                return False
        elif isinstance(left, BaseModel):
            pending.extend(((left.__dict__, right.__dict__),
                (left.__pydantic_extra__, right.__pydantic_extra__),
                (left.__pydantic_private__, right.__pydantic_private__)))
        elif isinstance(left, dict):
            if (left.keys() != right.keys() or any(type(key) is not str for key in left)
                or any(type(key) is not str for key in right)):
                return False
            pending.extend((item, right[key]) for key, item in left.items())
        elif isinstance(left, (tuple, list)):
            if len(left) != len(right):
                return False
            pending.extend(zip(left, right))
        elif isinstance(left, Enum):
            pending.append((left.value, right.value))
        elif is_dataclass(left) and not isinstance(left, type):
            pending.extend((getattr(left, field.name), getattr(right, field.name)) for field in fields(left))
        else:
            return False
    return True


def _retained_global_other(repository, cache, source, result, *, _take_ownership=False):

    evidence_key = None
    raw = source.payload.get('content', {}).get('calendar_standalone_match')
    if result[0] is not None and raw is not None:
        _, evidence_key = _value_identity(source.run_id, source.branch_id,
            {'calendar_standalone_match': raw})
    with repository._revision_validation_lock:
        candidates = [(entry[1].other[0], entry[2]) for entry in cache.values()
            if isinstance(entry[1], _GlobalTourValue) and evidence_key is not None
            and entry[1].evidence_key == evidence_key]
    for evidence, hints in candidates:
        # Reuse only complete equal decode data for the complete actual
        # component and scope. No source/math permission is retained here.
        if (isinstance(evidence, BaseModel) and type(result[0]) is type(evidence)
            and _same_model_value(result[0], evidence)):
            tour, tour_hints = (result[2], {}) if _take_ownership else _copy_decoded_value(result[2])
            return (evidence, tour), {**hints, **tour_hints}, evidence_key
    other = (result[0], result[2])
    other, hints = (other, {}) if _take_ownership else _copy_decoded_value(other)
    return other, hints, evidence_key


def _decoded_global_source(repository, source, component, decode, *, _identity=None,
                           retain_miss=True, _take_ownership=False):
    """Retain the full DTO contract through one shared checkpoint value.

    Both keys bind complete actual content and Run/Branch. The adapter is useful
    only while its checkpoint is resident; a miss uses the original decoder.
    The unchanged byte budget charges the checkpoint once and the remainder of
    the COMPLETE payload once. This is input-byte accounting, not a heap limit.
    """
    size, key = _identity or _value_identity(source.run_id, source.branch_id, source.payload)
    if size > MAX_GLOBAL_TOUR_BYTES:
        return decode(source)
    with repository._revision_validation_lock:
        cache = _global_cache(repository)
        entry = cache.get(key)
        if entry is not None and isinstance(entry[1], _GlobalTourValue):
            adapter = entry[1]
            checkpoint = cache.get(adapter.checkpoint_key)
            if checkpoint is not None:
                cache[adapter.checkpoint_key] = cache.pop(adapter.checkpoint_key)
                cache[key] = cache.pop(key)
                # Take private references while locked, then copy outside it.
                value = (adapter.other[0], checkpoint[1], adapter.other[1])
                hints = {**checkpoint[2], **entry[2]}
            else:
                value = None
        else:
            value = None
    if value is not None:
        return None if _take_ownership else _copy_decoded_value(value, hints)[0]

    result = decode(source)
    if not retain_miss:
        return result
    if not isinstance(result, tuple) or len(result) != 3:
        return result
    cp_size, cp_key = _value_identity(source.run_id, source.branch_id,
        {'calendar_player_sporting_checkpoint': component})
    if cp_size > MAX_GLOBAL_TOUR_BYTES:
        return result
    # Reuse the one private retained component, without copying it back out just
    # to prime another entry. Ordinary readers receive their own private models.
    with repository._revision_validation_lock:
        known = cache.get(cp_key)
    checkpoint = result[1]
    if known is None or not _same_checkpoint(checkpoint, known[1]):
        _checked_checkpoint(checkpoint, component, source.run_id, source.branch_id)
    cp_entry = known
    if cp_entry is None:
        retained, hints = (checkpoint, {}) if _take_ownership else _copy_decoded_value(checkpoint)
        cp_entry = (cp_size, retained, hints)
    other, hints, evidence_key = _retained_global_other(
        repository, cache, source, result, _take_ownership=_take_ownership,
    )
    with repository._revision_validation_lock:
        # Concurrent equivalent readers may have installed the same value.
        # Whichever copy wins has identical complete content; no HEAD pointer
        # or source authority is retained, so commit ordering is irrelevant.
        cache[cp_key] = cache.pop(cp_key, cp_entry)
        cache.pop(key, None)
        cache[key] = (max(0, size - cp_size), _GlobalTourValue(cp_key, other, evidence_key), hints)
        _trim_global_cache(cache)
    return result


def _plain_model(value):
    cls = type(value)
    return (
        cls.__deepcopy__ is BaseModel.__deepcopy__
        and cls.__copy__ is BaseModel.__copy__
        and value.__pydantic_extra__ is None
        and getattr(value, "__pydantic_private__", None) is None
        and type(value.__dict__) is dict
        and all(type(key) is str for key in value.__dict__)
    )


def _private_copy(value, memo):
    """Copy ordinary decoded models and tuples without dispatching scalar fields.

    Only used on the already authenticated DTO graph. Unknown objects and custom
    copy hooks retain their normal deepcopy semantics and the same alias memo.
    """
    if type(value) in _MODEL_SCALAR_TYPES:
        return value
    key = id(value)
    if key in memo:
        return memo[key]
    if type(value) is tuple:
        items = tuple(_private_copy(item, memo) for item in value)
        return memo.setdefault(key, items)
    if isinstance(value, BaseModel) and _plain_model(value) and id(value.__dict__) not in memo:
        cloned = value.__copy__()
        memo[key] = cloned
        memo[id(value.__dict__)] = cloned.__dict__
        for name, child in value.__dict__.items():
            if type(child) not in _MODEL_SCALAR_TYPES:
                cloned.__dict__[name] = _private_copy(child, memo)
        return cloned
    return deepcopy(value, memo)


def _copy_decoded_value(value, attribute_hints=None):
    from beta_engine.domain.players.sporting import _SPORTING_ATTRIBUTE_COPY_MEMO_KEY

    memo = {_SPORTING_ATTRIBUTE_COPY_MEMO_KEY: dict(attribute_hints or {})}
    result = _private_copy(value, memo)
    return result, memo[_SPORTING_ATTRIBUTE_COPY_MEMO_KEY]


def known_live_value_fingerprint(repository, *, run_id, branch_id, kind, raw, _raw_digest=None):
    """Decode result for these complete actual bytes, never source authority."""
    if repository is None:
        return None
    key = (run_id, branch_id, kind, _raw_digest if _raw_digest is not None
           else hashlib.sha256(raw.encode('utf-8')).digest())
    with repository._revision_validation_lock:
        return getattr(repository, '_live_value_fingerprints', {}).get(key)


def remember_live_value_fingerprint(repository, *, run_id, branch_id, kind, raw, fingerprint, _raw_digest=None):
    if repository is None:
        return
    key = (run_id, branch_id, kind, _raw_digest if _raw_digest is not None
           else hashlib.sha256(raw.encode('utf-8')).digest())
    with repository._revision_validation_lock:
        cache = getattr(repository, '_live_value_fingerprints', None)
        if cache is None:
            cache = repository._live_value_fingerprints = {}
        cache.pop(key, None)
        cache[key] = fingerprint
        while len(cache) > 32:
            cache.pop(next(iter(cache)))


def decoded_original_source(repository, source, decode):
    return _decoded_value(repository, source, decode,
        cache_name='_native_source_projection_cache', byte_limit=MAX_SOURCE_BYTES,
        entry_limit=MAX_SOURCES)


def decoded_global_tour_source(repository, source, decode, *, _retain_miss=True):
    """Larger bounded DTO decoding for an already authenticated native Tour."""
    component = _global_component(source) if repository is not None else None
    if component is not None:
        with repository._revision_validation_lock:
            has_adapter = any(isinstance(entry[1], _GlobalTourValue)
                and key[:2] == (source.run_id, source.branch_id)
                for key, entry in getattr(repository, '_global_tour_projection_cache', {}).items())
        if not _retain_miss and not has_adapter:
            result = decode(source)
        else:
            result = _decoded_global_source(repository, source, component, decode,
                retain_miss=_retain_miss)
    else:
        result = _decoded_value(repository, source, decode,
            cache_name='_global_tour_projection_cache', byte_limit=MAX_GLOBAL_TOUR_BYTES,
            entry_limit=2)
    if isinstance(result, tuple) and len(result) == 3:
        from beta_engine.domain.tournaments.calendar_global_slots import _prime_private_fingerprint

        for value, key, schema in (
            (result[1], 'calendar_player_sporting_checkpoint', 'calendar_sporting_checkpoint.v13'),
            (result[2], 'calendar_tour_authority', 'calendar_tour_authority.v5'),
        ):
            if getattr(value, 'schema_version', None) == schema:
                # decode checked this actual component's value/hash after the
                # complete physical Saved gate; cache hits bind its full bytes.
                _prime_private_fingerprint(value, source.payload['content'][key]['fingerprint'])
    return result


def _committed_text_exceeds(text, limit):
    """True only if ``text`` (ASCII canonical JSON) is longer than ``limit`` bytes."""
    return type(text) is str and text.isascii() and len(text) > limit


def _committed_checkpoint_text_length(source, text):
    """Exact ``len(canonical_json(component))`` derived from the payload text.

    ``text`` is ``canonical_json(source.payload)``. Replacing only the sporting
    checkpoint value by ``null`` changes only that one span of the sorted
    canonical encoding, so the component length is the difference. This
    encodes every OTHER component once instead of the multi-hundred-MB
    checkpoint once more. Used only to decide that NOTHING fits the cache.
    """
    content = source.payload['content']
    other = {**source.payload, 'content': {**content, 'calendar_player_sporting_checkpoint': None}}
    return len(text) - len(canonical_json(other)) + len('null')


def remember_committed_global_sources(repository, source, captured, *, _take_ownership=False,
                                      _payload_text=None):
    """Called ONLY after successful Save transaction exit and append proof.

    An oversize full payload still hands off a fitting checkpoint. No complete
    DTO is promised in that case, matching the original oversize fallback.
    Only the Save coordinator may transfer private captured models that it
    has never exposed and will not use again. Cache reads still copy them.

    ``_payload_text`` may only be the Save's own ``canonical_json`` of exactly
    ``source.payload``: the text it hashed, inserted and compared with the
    flushed row before commit. It never becomes a cache key or a proof. It only
    lets an oversize payload (and an oversize checkpoint) skip re-encoding the
    complete value merely to learn that nothing can be retained. Skipping a
    retention is always safe: every later reader misses and strictly decodes.
    """
    component = _global_component(source)
    if component is None:
        decoded_global_tour_source(repository, source, lambda _source: captured)
        return
    # The whole-payload path now also installs the component. Avoid a second
    # handoff which would return another isolated copy of that same checkpoint.
    if _committed_text_exceeds(_payload_text, MAX_GLOBAL_TOUR_BYTES):
        identity = None  # canonical_json(source.payload) is this oversize text
    else:
        identity = _value_identity(source.run_id, source.branch_id, source.payload)
    if identity is not None and identity[0] <= MAX_GLOBAL_TOUR_BYTES:
        _decoded_global_source(repository, source, component, lambda _source: captured,
            _identity=identity, _take_ownership=_take_ownership)
    elif (identity is None and _committed_checkpoint_text_length(source, _payload_text)
            + len('{"calendar_player_sporting_checkpoint":}') > MAX_GLOBAL_TOUR_BYTES):
        # decoded_global_checkpoint_component would encode this whole component
        # only to find it oversize, strictly re-check and return the captured
        # value WITHOUT retaining anything; its caller discards that value.
        return
    else:
        decoded_global_checkpoint_component(repository, component,
            run_id=source.run_id, branch_id=source.branch_id,
            decode=lambda _component: captured[1])


def _decoded_checkpoint_exceeds_budget(component, limit):
    """Prove only an admission lower bound for an already decoded JSON v13 body.

    Count disjoint pieces of the actual player records, never extrapolate from
    a sample or a declared hash. JSON string encoding needs at least len(s)+2
    characters (escapes/UTF-8 can only increase the byte count); a key also
    needs its colon. Every JSON value needs at least one character; a list
    needs brackets, separators and one character per item. For attribute pairs
    ["name", value], replace that item's one-character lower bound with its
    own bracket/string/separator/value minimum. Ignore all other data.
    A strict excess is sufficient; an inconclusive scan uses the original
    serialization/cache path. No serialized data, proof or model is retained.

    Fixed scan caps only limit the optimization, never parsing or validation.
    This is called ONLY for actual JSON-decoded private Saved payloads; the
    normal strict decoder and actual fingerprint/scope check still run.
    """
    if type(component) is not dict:
        return False
    state = component.get('state')
    if type(state) is not dict or state.get('schema_version') != 'calendar_sporting_checkpoint.v13':
        return False
    events = state.get('events')
    if type(events) is not list:
        return False
    # Cap the amount of additional Python work even for an inconclusive
    # checkpoint. Every counted occurrence is a distinct serialized path.
    remaining_rows = 48_000
    total = 0
    for event in islice(events, 128):
        if type(event) is not dict:
            continue
        advance = event.get('advance')
        groups = [event.get('players')]
        if type(advance) is dict:
            groups.extend(advance.get(key) for key in (
                'completed_players', 'developed_players', 'recovered_players', 'target_players',
            ))
        for group in groups:
            if type(group) is not list:
                continue
            for record in islice(group, remaining_rows):
                remaining_rows -= 1
                if type(record) is dict:
                    for key, value in islice(record.items(), 32):
                        if type(key) is not str:
                            continue
                        total += len(key) + 3
                        if type(value) is str:
                            total += len(value) + 2
                        elif type(value) is list:
                            total += max(2, 1 + 2 * len(value))
                            if key == 'attributes':
                                for pair in islice(value, 64):
                                    if type(pair) is list and len(pair) == 2 and type(pair[0]) is str:
                                        total += len(pair[0]) + 5
                        else:
                            total += 1
                    if total > limit:
                        return True
            if remaining_rows == 0:
                return False
    return False


# Bounded per-repository memory of checkpoint cache-ADMISSION verdicts only.
MAX_ADMISSION_VERDICTS = 32


def _admission_verdict(repository, key):
    """Earlier verdict for exactly ``key``: True (exceeds), False (fits) or None."""
    with repository._revision_validation_lock:
        verdicts = getattr(repository, '_checkpoint_admission_verdicts', None)
        if not verdicts or key not in verdicts:
            return None
        verdicts[key] = verdicts.pop(key)  # least recently used order
        return verdicts[key]


def _remember_admission_verdict(repository, key, exceeds):
    with repository._revision_validation_lock:
        verdicts = getattr(repository, '_checkpoint_admission_verdicts', None)
        if verdicts is None:
            verdicts = {}
            repository._checkpoint_admission_verdicts = verdicts
        verdicts.pop(key, None)
        verdicts[key] = bool(exceeds)
        while len(verdicts) > MAX_ADMISSION_VERDICTS:
            verdicts.pop(next(iter(verdicts)))


def _known_admission_excess(repository, component, verdict_key):
    """True/False when already known for these exact bytes or proven now; else None.

    Only for span-less authenticated Saved reads (a proven span gives the exact
    size without encoding; its verdict is still recorded by the caller).
    """
    if verdict_key is not None:
        remembered = _admission_verdict(repository, verdict_key)
        if remembered is not None:
            return remembered
    if not _decoded_checkpoint_exceeds_budget(component, MAX_GLOBAL_TOUR_BYTES):
        return None
    if verdict_key is not None:
        _remember_admission_verdict(repository, verdict_key, True)
    return True


def decoded_global_checkpoint_component(repository, component, *, run_id, branch_id, decode,
                                       _component_text=None, _decoded_saved_json=False,
                                       _exact_input=None):
    """Strict v13 decode data bound to the complete actual component.

    Tour-only Saves need not decode an unchanged 1,000-player checkpoint again.
    This shares the existing 64 MiB budget and defensive copies. The caller's
    full physical Saved, ownership, dependency and math gates stay mandatory.
    ``_component_text`` may only be the proven canonical span of exactly
    ``component`` (canonical_json(component)); it replaces re-encoding it.
    ``_decoded_saved_json`` is internal to the authenticated Saved JSON reader;
    it permits only a conservative cache-admission lower bound, never a proof.
    ``_exact_input`` may only be the complete physical validation signature of
    the Saved HEAD row this ``component`` was decoded from (bound by the caller
    to that payload object's identity). It keys a remembered admission VERDICT
    (exceeds / fits the cache byte limit) observed by an earlier exact encoding
    or lower-bound proof of the same bytes. The verdict only selects between
    the strict uncached decode and the ordinary exact cache path; both return
    the same strictly checked value, and a cache hit still hashes the actual
    complete envelope. No model, text, proof or size beyond that bit is kept.
    """
    def checked(source):
        value = decode(source.payload['calendar_player_sporting_checkpoint'])
        return _checked_checkpoint(value, component, run_id, branch_id)

    source = SimpleNamespace(run_id=run_id, branch_id=branch_id,
        payload={'calendar_player_sporting_checkpoint': component})
    serialized = (('{"calendar_player_sporting_checkpoint":' + _component_text + '}')
        if type(_component_text) is str else None)
    opted_in = repository is not None and _decoded_saved_json
    verdict_key = ((run_id, branch_id, MAX_GLOBAL_TOUR_BYTES, _exact_input)
        if opted_in and type(_exact_input) is tuple else None)
    exceeds = (_known_admission_excess(repository, component, verdict_key)
        if opted_in and serialized is None else None)
    if exceeds:
        # No possible retained entry can fit. Match the ordinary oversize
        # branch of _decoded_value: strict decode/check; no lookup or retention.
        value = checked(source)
    else:
        observed = [] if verdict_key is not None and exceeds is None else None
        value = _decoded_value(repository, source, checked,
            cache_name='_global_tour_projection_cache', byte_limit=MAX_GLOBAL_TOUR_BYTES,
            entry_limit=4, _serialized=serialized, _observed_size=observed)
        if observed:
            # The exact canonical envelope size of THIS read's actual component.
            _remember_admission_verdict(repository, verdict_key, observed[0] > MAX_GLOBAL_TOUR_BYTES)
    # checked() bound the strict decode to this entire component. Every hit
    # rehashes that full envelope and returns a defensive private copy.
    from beta_engine.domain.tournaments.calendar_global_slots import _prime_private_fingerprint
    _prime_private_fingerprint(value, component['fingerprint'])
    return value


def decoded_live_calendar_component(repository, *, run_id, branch_id, kind, raw, parse, _with_fingerprint=False):
    """Bounded value decoding only; callers still verify every live authority.

    Hash the complete actual SQLite JSON, not its declared fingerprint. Reusing
    strict parsing does not authenticate a Working state, sporting results or
    sources; the ordinary current-row and full live replay gates still run.
    Defensive copies keep mutable nested model data isolated across requests.
    """
    if repository is None:
        value = parse(raw)
        return (value, value.fingerprint) if _with_fingerprint else value
    actual = raw.encode('utf-8')
    size = len(actual)
    if size > MAX_LIVE_COMPONENT_BYTES:
        value = parse(raw)
        return (value, value.fingerprint) if _with_fingerprint else value
    key = (run_id, branch_id, kind, hashlib.sha256(actual).digest())
    with repository._revision_validation_lock:
        cache = getattr(repository, '_live_calendar_value_cache', None)
        if cache is None:
            cache = repository._live_calendar_value_cache = {}
        known = cache.pop(key, None)
        if known is not None:
            cache[key] = known
            # Pin while this reader copies the retained model outside the lock:
            # ``take_live_calendar_component`` never transfers a pinned value.
            _pin_live(repository, key, +1)
    if known is not None:
        try:
            value, _ = _copy_decoded_value(known[1], known[3] if len(known) > 3 else None)
        finally:
            with repository._revision_validation_lock:
                _pin_live(repository, key, -1)
        fingerprint = known[2] if len(known) > 2 else None
        if _with_fingerprint:
            fingerprint = fingerprint or value.fingerprint
            from beta_engine.domain.tournaments.calendar_global_slots import _prime_private_fingerprint
            _prime_private_fingerprint(value, fingerprint)
            return value, fingerprint
        return value
    value = parse(raw)
    fingerprint = value.fingerprint if _with_fingerprint else None
    remember_live_calendar_component(repository, run_id=run_id, branch_id=branch_id,
        kind=kind, raw=raw, value=value, fingerprint=fingerprint, _identity=(size, key))
    return (value, fingerprint) if _with_fingerprint else value


def remember_live_calendar_component(repository, *, run_id, branch_id, kind, raw, value, fingerprint,
                                     _identity=None):
    """Retain a private copy of the strict decode value of exactly ``raw``.

    ``value`` must equal what ``parse(raw)`` returns: the ordinary miss path
    above, or a caller that verified these complete bytes against such a value.
    ``_identity`` is only the miss path's own (size, key) of these bytes.
    """
    if repository is None:
        return
    if _identity is None:
        actual = raw.encode('utf-8')
        _identity = len(actual), (run_id, branch_id, kind, hashlib.sha256(actual).digest())
    size, key = _identity
    if size > MAX_LIVE_COMPONENT_BYTES:
        return
    if fingerprint is not None:
        remember_live_value_fingerprint(repository, run_id=run_id, branch_id=branch_id,
            kind=kind, raw=raw, fingerprint=fingerprint)
    retained, attribute_hints = _copy_decoded_value(value)
    with repository._revision_validation_lock:
        cache = getattr(repository, '_live_calendar_value_cache', None)
        if cache is None:
            cache = repository._live_calendar_value_cache = {}
        cache.pop(key, None)
        cache[key] = (size, retained, fingerprint, attribute_hints)
        while len(cache) > 4 or sum(item[0] for item in cache.values()) > MAX_LIVE_COMPONENT_BYTES:
            cache.pop(next(iter(cache)))


def _decoded_value(repository, source, decode, *, cache_name, byte_limit, entry_limit, _serialized=None,
                   _observed_size=None):
    if repository is None:
        return decode(source)
    if _serialized is not None and _serialized.isascii() and len(_serialized) > byte_limit:
        # Exactly canonical_json(source.payload) (ASCII: one byte per character),
        # too large for the cache either way: no key is needed.
        if _observed_size is not None:
            _observed_size.append(len(_serialized))
        return decode(source)
    serialized = (_serialized if _serialized is not None else canonical_json(source.payload)).encode("utf-8")
    size = len(serialized)
    if _observed_size is not None:
        _observed_size.append(size)
    if size > byte_limit:
        return decode(source)
    key = (source.run_id, source.branch_id, hashlib.sha256(serialized).digest())
    with repository._revision_validation_lock:
        cache = getattr(repository, cache_name, None)
        if cache is None:
            cache = {}
            setattr(repository, cache_name, cache)
        entry = cache.pop(key, None)
        if entry is not None:
            cache[key] = entry
    if entry is not None:
        return _copy_decoded_value(entry[1], entry[2] if len(entry) > 2 else None)[0]
    result = decode(source)
    retained, attribute_hints = _copy_decoded_value(result)
    with repository._revision_validation_lock:
        cache[key] = (size, retained, attribute_hints)
        if cache_name == '_global_tour_projection_cache':
            _trim_global_cache(cache, entry_limit=entry_limit)
        else:
            while len(cache) > entry_limit or sum(item[0] for item in cache.values()) > byte_limit:
                cache.pop(next(iter(cache)))
    return result


def _pin_live(repository, key, delta):
    """Count readers copying a retained live value (repository lock held)."""
    pins = getattr(repository, '_live_calendar_value_pins', None)
    if pins is None:
        pins = repository._live_calendar_value_pins = {}
    count = pins.get(key, 0) + delta
    if count > 0:
        pins[key] = count
    else:
        pins.pop(key, None)


def live_component_digest(raw):
    """``(size, sha256 digest)`` of the complete actual SQLite JSON."""
    actual = raw.encode('utf-8')
    return len(actual), hashlib.sha256(actual).digest()


def take_live_calendar_component(repository, *, run_id, branch_id, kind, size, digest):
    """Transfer the retained private decode of exactly these bytes, or ``None``.

    For the manual Save coordinator only, inside its writer transaction, after
    it hashed the complete actual row (``live_component_digest``). Exclusive
    by construction, all decided under the repository lock:

    * the value was retained as a private deep copy (``decoded_live_calendar_
      component`` miss or ``remember_live_calendar_component``) and every
      reader only ever received copies of it;
    * a value some reader is still copying (pinned) is never transferred;
    * a value that is also referenced by another cache (``shared``, i.e. one a
      committed Save returned) is never transferred;
    * the entry leaves the cache, so no later reader can reach it.

    Otherwise the caller takes the original copying decode. Returns
    ``(key, entry)``.
    """
    if repository is None or size > MAX_LIVE_COMPONENT_BYTES:
        return None
    key = (run_id, branch_id, kind, digest)
    with repository._revision_validation_lock:
        cache = getattr(repository, '_live_calendar_value_cache', None)
        known = cache.get(key) if cache else None
        if (known is None or len(known) < 4 or known[2] is None
                or (len(known) > 4 and known[4])
                or getattr(repository, '_live_calendar_value_pins', {}).get(key)):
            return None
        cache.pop(key)
    return key, known


def reinstall_live_calendar_component(repository, key, entry):
    """Retain a taken value again, ONLY after its Save committed unchanged bytes.

    The same model is then also owned by the global decode cache. Both caches
    only ever return defensive copies, so neither exposes it, and the entry is
    marked ``shared``: it is never transferred again. A value decoded meanwhile
    by another reader is kept instead.
    """
    if repository is None:
        return
    with repository._revision_validation_lock:
        cache = getattr(repository, '_live_calendar_value_cache', None)
        if cache is None:
            cache = repository._live_calendar_value_cache = {}
        if key not in cache:
            cache[key] = (*entry[:4], True)
        while len(cache) > 4 or sum(item[0] for item in cache.values()) > MAX_LIVE_COMPONENT_BYTES:
            cache.pop(next(iter(cache)))
