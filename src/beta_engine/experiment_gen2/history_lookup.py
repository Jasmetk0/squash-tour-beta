"""Authenticated lookups in the current L5 prefix. No cross-command model state."""

import json

from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def read(sink, digest):
    text = sink.get_blob(digest)  # persisted blobs are authenticated on inflation
    if digest in sink.pending and digest_text(text) != digest:
        raise G2IntegrityError("Pending history differs from its digest")
    return text


def _segments(sink, seq):
    for digest in seq.pages:
        page = json.loads(read(sink, digest))
        if page.get("kind") != "g2.l5.page.v1" or page.get("seq") != seq.name:
            raise G2IntegrityError("Foreign history page")
        if not isinstance(page.get("segments"), list) or not page["segments"]:
            raise G2IntegrityError("Invalid history page")
        yield from page["segments"]
    yield from seq.tail


def _member(sink, seq, digest, key):
    body = json.loads(read(sink, digest))
    seq._check_segment(body)
    start, elements = body.get("start"), body.get("elements")
    if (type(start) is not int or start < 0 or not isinstance(elements, list)
            or not elements or start + len(elements) > seq.base):
        raise G2IntegrityError("Invalid history segment bounds")
    if key in body["keys"]:
        return body
    return None


def locate(rt, name, key):
    """Only authenticated directory membership and the actual key can select a segment."""
    rt.store.assert_same_file()
    seq = rt.closed[name]
    members = tuple(_segments(rt.sink, seq))
    allowed = set(members)
    for digest, _ in rt.store.index_get(*key.split(":", 1)):
        if digest in allowed:
            found = _member(rt.sink, seq, digest, key)
            if found is not None:
                rt.counters.index_hits += 1
                return found
    rt.counters.index_misses += 1
    if not seq.contains(rt.sink, key):
        return None
    rt.counters.scans += 1
    for digest in members:
        found = _member(rt.sink, seq, digest, key)
        if found is not None:
            return found
    raise G2IntegrityError("Closed key has no matching segment")


def owned(rt, record):
    if (record.run_id, record.branch_id) != (rt.run_id, rt.branch_id):
        raise G2IntegrityError("History belongs to another Run or Branch")
    return record


def decode_event(text, select_model):
    """Use canonical member order as a parser hint only, never as schema evidence."""
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    if text.startswith('{"accepted":'):
        model = GlobalSlot
    elif text.startswith('{"advance":'):
        model = CalendarNativeSportingWeek
    else:
        model = select_model(json.loads(text))
    event = model.model_validate_json(text)
    if "schema_version" not in event.model_fields_set:
        raise G2IntegrityError("Closed event lacks an explicit schema version")
    return event
