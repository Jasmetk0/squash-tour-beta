"""Opt-in segmented live storage of the v13 sporting checkpoint (prototype, #1951).

Default behaviour is unchanged: every existing database keeps the monolithic
row in ``calendar_player_sporting_checkpoints`` and every write rewrites it.

With ``BETA_ENGINE_LIVE_CHECKPOINT_STORAGE=segmented`` an exact v13
``GlobalCompetitionCheckpoint`` is stored as

* ordinal 0: the competition root, ordinals 1..n: the events, each the text of
  its own ``model_dump_json()`` in ``calendar_player_sporting_checkpoint_segments``;
* the owning row keeps the canonical ``fingerprint`` column and, in
  ``payload_json``, a small header: owner, the exact head text, segment count,
  total length and a SHA-256 chain over (owner, head, ordinal, segment digest).

Reading always reconstructs the byte-identical monolithic text
``head + root + ',"events":[' + ','.join(events) + ']}'``. Every existing reader
(strict decode, decode caches keyed by the complete actual bytes, Save, the
appended-slot proof, Full Simulation progress) therefore sees exactly the text
it saw before, and every segment is re-hashed and chain-checked on every read
(order, completeness, owner, declared digests). Nothing trusts a stored digest
without re-hashing the stored bytes.

A write appends (or, after a replaced partial slot, rewrites) only the segments
after the longest proven-equal prefix of the CAS-verified previous checkpoint,
then updates the header, in the caller's transaction. Anything else (a changed
root, a stored layout that does not match the verified previous value, another
schema or shape) takes the full path: all segments are rewritten.

Modes (read at every write):

* unset / ``keep``: keep the stored layout of the row (default). A row that is
  already segmented stays segmented and is never silently reverted to an older
  monolithic value; a monolithic row stays monolithic.
* ``segmented``: write eligible v13 checkpoints segmented (a monolithic row is
  converted by its next write).
* ``monolithic``: write the monolithic row and delete the segments (the tested
  way back).

A binary without this module reads the header as the checkpoint and fails
closed (unsupported schema), never with an older state.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass

from sqlalchemy import delete, func, insert, select

from beta_engine.infrastructure.db.models import (
    CalendarPlayerSportingCheckpointModel,
    CalendarPlayerSportingCheckpointSegmentModel,
)

STORAGE_SCHEMA = 'calendar_sporting_checkpoint_storage.v1'
HEADER_PREFIX = '{"storage_schema_version":"' + STORAGE_SCHEMA + '"'
MODE_ENV = 'BETA_ENGINE_LIVE_CHECKPOINT_STORAGE'
CHECKPOINT_SCHEMA = 'calendar_sporting_checkpoint.v13'
SEGMENT_CHANGES_KEY = 'calendar_checkpoint_segment_row_changes'
_MODES = {'': 'keep', 'keep': 'keep', 'segmented': 'segmented', 'monolithic': 'monolithic'}
_HEADER_KEYS = ('storage_schema_version', 'checkpoint_schema_version', 'run_id', 'branch_id',
                'head', 'segment_count', 'char_length', 'chain_sha256')
_EVENTS_OPEN = ',"events":['
_TAIL = ']}'


def _fault_injection_point(name):
    """Seam used only by rollback tests (between segment rows and header)."""


def requested_mode():
    value = os.environ.get(MODE_ENV, '').strip().lower()
    if value not in _MODES:
        raise ValueError(f'Unsupported {MODE_ENV}={value!r}; use segmented, monolithic or keep')
    return _MODES[value]


@dataclass(frozen=True, slots=True)
class SegmentManifest:
    digests: tuple[str, ...]
    lengths: tuple[int, ...]
    chain: str


@dataclass(frozen=True, slots=True)
class LiveCheckpointRow:
    """The actual live row; ``payload_json`` is always the monolithic text."""
    payload_json: str
    fingerprint: str
    manifest: SegmentManifest | None

    def __iter__(self):  # drop-in for the (payload_json, fingerprint) Row
        return iter((self.payload_json, self.fingerprint))

    def __getitem__(self, index):
        return (self.payload_json, self.fingerprint)[index]


def _json_string(value):
    from pydantic_core import to_json
    return to_json(value).decode('utf-8')


def head_text(schema_version, run_id, branch_id):
    # Exactly how model_dump_json() opens a GlobalCompetitionCheckpoint whose
    # fields are (schema_version, run_id, branch_id, competition_root, events).
    return ('{"schema_version":' + _json_string(schema_version) + ',"run_id":' + _json_string(run_id)
            + ',"branch_id":' + _json_string(branch_id) + ',"competition_root":')


def segmentable(state):
    """True only for the exact v13 shape whose parts compose its JSON text."""
    from beta_engine.domain.players.calendar_native_competition import CalendarNativeCompetitionCheckpoint
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingCheckpoint
    from beta_engine.domain.players.calendar_sporting_checkpoint import CalendarSportingCheckpoint
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalCompetitionCheckpoint,
        _appendable_checkpoint_shape,
    )

    return (
        type(state) is GlobalCompetitionCheckpoint
        and _appendable_checkpoint_shape(state)
        and list(type(state).model_fields) == ['schema_version', 'run_id', 'branch_id', 'competition_root', 'events']
        and state.schema_version == CHECKPOINT_SCHEMA
        and type(state.competition_root) in (
            CalendarSportingCheckpoint, CalendarNativeSportingCheckpoint, CalendarNativeCompetitionCheckpoint)
    )


def compose_checkpoint_text(state):
    """``state.model_dump_json()`` composed from its parts, or None.

    For the exact ``segmentable`` shape every union member is an exact type, so
    each part serializes exactly as embedded; this avoids the outer union
    serializer, which dominates a whole-checkpoint dump (12.3 s against 1.5 s
    for the parts of the measured W15 checkpoint, byte-identical output).
    """
    if not segmentable(state):
        return None
    return (head_text(state.schema_version, state.run_id, state.branch_id)
            + state.competition_root.model_dump_json() + _EVENTS_OPEN
            + ','.join(event.model_dump_json() for event in state.events) + _TAIL)


def _chain(run_id, branch_id, head, digests):
    value = hashlib.sha256('\0'.join((STORAGE_SCHEMA, run_id, branch_id, head)).encode('utf-8')).digest()
    for ordinal, digest in enumerate(digests):
        value = hashlib.sha256(value + ordinal.to_bytes(4, 'big') + bytes.fromhex(digest)).digest()
    return value.hex()


def _header(run_id, branch_id, head, manifest):
    return json.dumps({
        'storage_schema_version': STORAGE_SCHEMA, 'checkpoint_schema_version': CHECKPOINT_SCHEMA,
        'run_id': run_id, 'branch_id': branch_id, 'head': head,
        'segment_count': len(manifest.digests), 'char_length': _total_length(manifest.lengths),
        'chain_sha256': manifest.chain,
    }, separators=(',', ':'))


def _total_length(lengths):
    # head is added by the caller-independent check below
    return len(_EVENTS_OPEN) + len(_TAIL) + sum(lengths) + max(len(lengths) - 2, 0)


def is_segmented_payload(payload_json):
    return isinstance(payload_json, str) and payload_json.startswith(HEADER_PREFIX)


def _parse_header(payload_json, run_id, branch_id):
    try:
        header = json.loads(payload_json)
    except ValueError as exc:
        raise ValueError('Segmented live checkpoint header is corrupt') from exc
    if (type(header) is not dict or tuple(header) != _HEADER_KEYS
            or header['storage_schema_version'] != STORAGE_SCHEMA
            or header['checkpoint_schema_version'] != CHECKPOINT_SCHEMA
            or (header['run_id'], header['branch_id']) != (run_id, branch_id)
            or header['head'] != head_text(CHECKPOINT_SCHEMA, run_id, branch_id)
            or type(header['segment_count']) is not int or header['segment_count'] < 1
            or type(header['char_length']) is not int
            or type(header['chain_sha256']) is not str or len(header['chain_sha256']) != 64):
        raise ValueError('Segmented live checkpoint header has a foreign owner or unsupported shape')
    return header


def _segment_model():
    return CalendarPlayerSportingCheckpointSegmentModel


def _has_segments(session, run_id, branch_id):
    model = _segment_model()
    return session.scalar(select(model.ordinal).where(
        model.run_id == run_id, model.branch_id == branch_id).limit(1)) is not None


def reconstruct(session, payload_json, fingerprint, *, run_id, branch_id):
    """The verified monolithic text of an actual live row (monolithic or segmented)."""
    if not is_segmented_payload(payload_json):
        if _has_segments(session, run_id, branch_id):
            raise ValueError('Orphan live checkpoint segments beside a monolithic row')
        return LiveCheckpointRow(payload_json, fingerprint, None)
    header = _parse_header(payload_json, run_id, branch_id)
    model = _segment_model()
    rows = session.execute(
        select(model.ordinal, model.kind, model.char_length, model.sha256, model.payload_json)
        .where(model.run_id == run_id, model.branch_id == branch_id)
        .order_by(model.ordinal)
    ).all()
    if len(rows) != header['segment_count']:
        raise ValueError('Segmented live checkpoint is incomplete or has extra segments')
    digests, lengths, texts = [], [], []
    for expected, (ordinal, kind, length, digest, text) in enumerate(rows):
        actual = hashlib.sha256(text.encode('utf-8')).hexdigest()
        if (ordinal != expected or kind != ('root' if expected == 0 else 'event')
                or length != len(text) or digest != actual):
            raise ValueError('Segmented live checkpoint segment is missing, reordered or corrupt')
        digests.append(actual)
        lengths.append(length)
        texts.append(text)
    head = header['head']
    manifest = SegmentManifest(tuple(digests), tuple(lengths), _chain(run_id, branch_id, head, digests))
    if manifest.chain != header['chain_sha256'] or _total_length(lengths) != header['char_length']:
        raise ValueError('Segmented live checkpoint segments differ from their declared chain')
    raw = head + texts[0] + _EVENTS_OPEN + ','.join(texts[1:]) + _TAIL
    if len(raw) != len(head) + header['char_length']:
        raise ValueError('Segmented live checkpoint length differs from its header')
    return LiveCheckpointRow(raw, fingerprint, manifest)


def read_live_row(session, *, run_id, branch_id):
    """A fresh SELECT of the actual row (never the ORM identity map)."""
    model = CalendarPlayerSportingCheckpointModel
    row = session.execute(
        select(model.payload_json, model.fingerprint)
        .where(model.run_id == run_id, model.branch_id == branch_id)
    ).one_or_none()
    if row is None:
        if _has_segments(session, run_id, branch_id):
            raise ValueError('Orphan live checkpoint segments without their owning row')
        return None
    return reconstruct(session, row[0], row[1], run_id=run_id, branch_id=branch_id)


def _target(state, current_layout):
    mode = requested_mode()
    if mode == 'monolithic' or not segmentable(state):
        return 'monolithic'
    if mode == 'segmented':
        return 'segmented'
    return 'segmented' if current_layout == 'segmented' else 'monolithic'


def _count_segment_changes(session, run_id, branch_id, count):
    if count:
        changes = session.info.setdefault(SEGMENT_CHANGES_KEY, {})
        changes[(run_id, branch_id)] = changes.get((run_id, branch_id), 0) + count


def segment_row_changes(session, run_id, branch_id):
    """Segment rows written or deleted so far by this session (row-change accounting)."""
    return session.info.get(SEGMENT_CHANGES_KEY, {}).get((run_id, branch_id), 0)


def _delete_segments(session, run_id, branch_id, from_ordinal=0):
    model = _segment_model()
    result = session.execute(delete(model).where(
        model.run_id == run_id, model.branch_id == branch_id, model.ordinal >= from_ordinal))
    _count_segment_changes(session, run_id, branch_id, result.rowcount or 0)
    return result.rowcount or 0


def _equal_prefix(previous, successor):
    if not (successor.competition_root is previous.competition_root
            or successor.competition_root == previous.competition_root):
        return None
    count = 0
    for old, new in zip(previous.events, successor.events):
        if not (old is new or old == new):
            break
        count += 1
    return count


def write_live_checkpoint(session, state, *, current=None, previous=None, layout_hint=None):
    """Write ``state`` as the live checkpoint row of its Run/Branch.

    ``current`` is this transaction's verified ``LiveCheckpointRow`` (None for
    a new row) and ``previous`` the CAS-verified value it decodes to. Returns
    statistics only; the caller's transaction owns commit/rollback.
    """
    run_id, branch_id = state.run_id, state.branch_id
    current_layout = (('segmented' if current.manifest is not None else 'monolithic')
                      if current is not None else layout_hint)
    target = _target(state, current_layout)
    model = CalendarPlayerSportingCheckpointModel
    row = session.get(model, (run_id, branch_id))
    stats = {'layout': target, 'previous_layout': current_layout, 'path': None,
             'segments_kept': 0, 'segments_written': 0, 'segments_deleted': 0,
             'chars_written': 0, 'chars_kept': 0}
    if target == 'monolithic':
        if current is not None and current.manifest is not None:
            stats['segments_deleted'] = _delete_segments(session, run_id, branch_id)
        text = state.model_dump_json()
        if row is None:
            session.add(model(run_id=run_id, branch_id=branch_id, fingerprint=state.fingerprint, payload_json=text))
        else:
            row.fingerprint = state.fingerprint
            row.payload_json = text
        session.flush()
        stats.update(path='monolithic', chars_written=len(text))
        return stats

    kept_events = None
    if (current is not None and current.manifest is not None and previous is not None
            and (previous.run_id, previous.branch_id) == (run_id, branch_id)
            and segmentable(previous)
            and len(current.manifest.digests) == 1 + len(previous.events)):
        kept_events = _equal_prefix(previous, state)
    if kept_events is None:
        # Full path: a new row, a converted monolithic row, a changed root or
        # an unproven stored layout. Every segment is written again.
        if current is not None and current.manifest is not None:
            stats['segments_deleted'] = _delete_segments(session, run_id, branch_id)
        elif current is None and _has_segments(session, run_id, branch_id):
            raise ValueError('Orphan live checkpoint segments before a new row')
        keep = 0
        texts = [state.competition_root.model_dump_json()] + [e.model_dump_json() for e in state.events]
        kept_digests, kept_lengths = (), ()
        stats['path'] = 'full'
    else:
        keep = 1 + kept_events
        stats['segments_deleted'] = _delete_segments(session, run_id, branch_id, keep)
        texts = [e.model_dump_json() for e in state.events[kept_events:]]
        kept_digests, kept_lengths = current.manifest.digests[:keep], current.manifest.lengths[:keep]
        stats['path'] = 'append' if kept_events == len(previous.events) else 'suffix'
    digests = [hashlib.sha256(text.encode('utf-8')).hexdigest() for text in texts]
    if texts:
        session.execute(insert(_segment_model()), [
            {'run_id': run_id, 'branch_id': branch_id, 'ordinal': keep + index,
             'kind': 'root' if keep + index == 0 else 'event', 'char_length': len(text),
             'sha256': digest, 'payload_json': text}
            for index, (text, digest) in enumerate(zip(texts, digests))
        ])
        _count_segment_changes(session, run_id, branch_id, len(texts))
    _fault_injection_point('after_checkpoint_segments_write')
    all_digests = (*kept_digests, *digests)
    head = head_text(state.schema_version, run_id, branch_id)
    manifest = SegmentManifest(all_digests, (*kept_lengths, *(len(t) for t in texts)),
                               _chain(run_id, branch_id, head, all_digests))
    header = _header(run_id, branch_id, head, manifest)
    if row is None:
        session.add(model(run_id=run_id, branch_id=branch_id, fingerprint=state.fingerprint, payload_json=header))
    else:
        row.fingerprint = state.fingerprint
        row.payload_json = header
    session.flush()
    stats.update(segments_kept=keep, segments_written=len(texts),
                 chars_written=sum(len(t) for t in texts) + len(header), chars_kept=sum(kept_lengths))
    return stats


def delete_live_checkpoint(session, *, run_id, branch_id):
    """Delete the owning row and every segment; returns the deleted layout."""
    row = session.get(CalendarPlayerSportingCheckpointModel, (run_id, branch_id))
    layout = None
    if row is not None:
        layout = 'segmented' if is_segmented_payload(row.payload_json) else 'monolithic'
        session.delete(row)
    _delete_segments(session, run_id, branch_id)
    session.flush()
    return layout


def convert_live_checkpoint(session, *, run_id, branch_id, to, repository=None):
    """Explicit offline conversion of one verified live row (working copies only)."""
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import _decode_checkpoint_row

    if to not in ('segmented', 'monolithic'):
        raise ValueError('Conversion target must be segmented or monolithic')
    current = read_live_row(session, run_id=run_id, branch_id=branch_id)
    if current is None:
        raise ValueError('No live checkpoint to convert')
    state = _decode_checkpoint_row(current.payload_json, current.fingerprint,
                                   run_id=run_id, branch_id=branch_id, repository=repository)
    previous_env = os.environ.get(MODE_ENV)
    os.environ[MODE_ENV] = to
    try:
        stats = write_live_checkpoint(session, state, current=current, previous=None)
    finally:
        if previous_env is None:
            os.environ.pop(MODE_ENV, None)
        else:
            os.environ[MODE_ENV] = previous_env
    after = read_live_row(session, run_id=run_id, branch_id=branch_id)
    if after.payload_json != current.payload_json or after.fingerprint != current.fingerprint:
        raise ValueError('Converted live checkpoint text differs from the verified original')
    return stats


def segment_count(session):
    model = _segment_model()
    return session.scalar(select(func.count()).select_from(model))
