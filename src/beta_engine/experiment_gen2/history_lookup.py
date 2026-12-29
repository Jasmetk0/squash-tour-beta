"""Authenticated lookups in the current L5 prefix. No cross-command model state.

Only the opt-in memo of archive_facts.py outlives a call, and it holds no model.
"""

import contextlib
import json
import os
from contextlib import contextmanager
from itertools import islice, pairwise

from beta_engine.experiment_gen2.archive_facts import archive_facts
from beta_engine.experiment_gen2.l5store import digest_text, packed_digest
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

# Opt-in ``1|verify``: a Replay audit uses the grouped Finals read and the Entry
# evidence of live commands. Both still read and authenticate every row again.
REPLAY_FLAG = "SQUASH_GEN2_REPLAY_READ_REUSE"


# Opt-in ``1|verify``: repeating the Saved Finals decisions while a career is
# loaded decodes only the archived events whose text names a wanted match. See
# docs/testing/GEN2_PAST_FINALS_20261223.md for the checks this gives up.
DIRECT_FLAG = "SQUASH_GEN2_FINALS_DIRECT_EVENTS"


def read(sink, digest):
    text = sink.get_blob(digest)  # persisted blobs are authenticated on inflation
    if digest in sink.pending and digest_text(text) != digest:
        raise G2IntegrityError("Pending history differs from its digest")
    return text


def read_all(sink, digests):
    """``read`` of every digest in order, authenticating persisted texts slightly ahead."""
    digests = tuple(digests)
    if len(digests) < 2 or sink.pending:
        for digest in digests:
            yield read(sink, digest)
        return
    with contextlib.closing(sink.store.iter_utf8_bytes(digests)) as stream:
        for _, raw in stream:
            text = raw.decode()
            del raw  # these texts can exceed 100 MB, keep one form of it
            yield text


def read_unknown(rt, digests, known, facts):
    """``(digest, text)`` in order. A row whose text is known only proves it again, its text is None."""
    digests = tuple((digest, known(digest)) for digest in digests)
    with contextlib.closing(read_all(rt.sink, [digest for digest, skip in digests if not skip])) as texts:
        for digest, skip in digests:
            if skip:
                facts.prove_row(rt.store, digest)
            yield digest, None if skip else next(texts)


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


def _receipt_text(rt, digest, facts, wanted=None):
    if facts is not None and facts.can_skip_receipt_text(digest, wanted):
        facts.prove_row(rt.store, digest)
        return None
    text = read(rt.sink, digest)
    if facts is not None:
        facts.note_receipt_prefix(digest, text)
    return text


def receipt_row(rt, command_id, model):
    """``(row digest, receipt)`` of one archived command, or ``(None, None)``.

    Every row up to the wanted one is authenticated. A canonical receipt begins
    with its command, so a row that names another command is not decoded.
    """
    segment = rt._segment_element("tour.receipts", "cmd:" + command_id)
    member = '{"command_id":'
    wanted = f"{member}{json.dumps(command_id, ensure_ascii=False)},"
    facts = archive_facts(rt)
    for digest in segment["elements"] if segment is not None else ():
        text = _receipt_text(rt, digest, facts, wanted)
        if text is None or (text.startswith(member) and not text.startswith(wanted)):
            continue
        receipt = model.model_validate_json(text)
        if receipt.command_id == command_id:
            return digest, receipt
    return None, None


def reread_receipt(rt, command_id, row_digest):
    """Authenticate the rows ``receipt_row`` would read again, without decoding them."""
    segment = rt._segment_element("tour.receipts", "cmd:" + command_id)
    facts = archive_facts(rt)
    for digest in segment["elements"] if segment is not None else ():
        _receipt_text(rt, digest, facts)
        if digest == row_digest:
            return True
    return False


def _iter_keyed(rt, ids, model, *, seq_name, active, identity, prefix, label, record_name, facts=None):
    """One authenticated traversal, with strict key/element correspondence.

    Exhaust before accepting results; the final guard checks the Saved position.
    Only intersecting segments need model decoding. Never retain a cross-call cache
    here; ``facts`` can only spare decoding a known text that was not asked for.
    """
    if isinstance(ids, (str, bytes)):
        raise ValueError(f"{label} batch requires distinct {label} IDs")
    ids = tuple(ids)
    if any(type(eid) is not str or not eid for eid in ids) or len(set(ids)) != len(ids):
        raise ValueError(f"{label} batch requires distinct {label} IDs")
    if not ids:
        return
    wanted, seen = set(ids), set()

    def unwanted(element):
        eid = facts.command_id(model, element)
        return eid is not None and eid not in wanted

    check_history_head(rt)
    for record in active:
        eid = identity(record)
        if eid in wanted:
            if eid in seen:
                raise G2IntegrityError(f"Duplicate active {label} {record_name}")
            seen.add(eid)
            yield record
    if seen != wanted:
        seq = rt.closed[seq_name]
        expected_start, directory_keys = 0, set()
        wanted_keys = {prefix + eid for eid in wanted}
        for digest in _segments(rt.sink, seq):
            body = json.loads(read(rt.sink, digest))
            seq._check_segment(body)
            start, elements, keys = body.get("start"), body.get("elements"), body.get("keys")
            if (type(start) is not int or start != expected_start
                    or not isinstance(elements, list) or not elements
                    or not isinstance(keys, list) or len(keys) != len(elements)
                    or any(type(key) is not str or not key.startswith(prefix) or len(key) <= len(prefix) for key in keys)
                    or keys != sorted(set(keys)) or directory_keys.intersection(keys)
                    or start + len(elements) > seq.base):
                raise G2IntegrityError(f"Invalid closed {label} directory")
            expected_start += len(elements)
            directory_keys.update(keys)
            if not wanted_keys.intersection(keys):
                continue
            actual = set()
            texts = (zip(elements, read_all(rt.sink, elements), strict=True) if facts is None
                     else read_unknown(rt, elements, unwanted, facts))
            for element, text in texts:
                record = None
                eid = facts.command_id(model, element) if text is None else None
                if text is not None:
                    record = model.model_validate_json(text)
                    eid = identity(record)
                    if facts is not None:
                        facts.learn_receipt(model, element, record)
                key = prefix + eid
                if key not in keys or key in actual:
                    raise G2IntegrityError(f"Closed {label} key differs from its {record_name}")
                actual.add(key)
                if eid in wanted:
                    if eid in seen:
                        raise G2IntegrityError(f"Duplicate historical {label} {record_name}")
                    seen.add(eid)
                    yield record
            if actual != set(keys):
                raise G2IntegrityError(f"Closed {label} keys do not cover the {'authorities' if label == 'Edition' else 'receipts'}")
        if expected_start != seq.base:
            raise G2IntegrityError(f"Closed {label} segments do not add up to their base")
    check_history_head(rt)


def iter_editions(rt, edition_ids, model):
    """Stream exact Edition authorities from the authenticated window/archive."""
    return _iter_keyed(
        rt, edition_ids, model, seq_name="tour.editions", active=rt.state.editions,
        identity=lambda row: row.edition.edition_id, prefix="ed:", label="Edition", record_name="authority",
    )


def iter_receipts(rt, command_ids, model):
    """Stream exact receipts, not an index hint or persistent receipt cache."""
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    rt.store.assert_same_file()
    db = rt.store.db
    before = (db.total_changes, db.execute("PRAGMA data_version").fetchone())
    yield from _iter_keyed(
        rt, command_ids, model, seq_name="tour.receipts", active=rt.signed.receipts,
        identity=lambda row: row.command_id, prefix="cmd:", label="receipt", record_name="row",
        facts=archive_facts(rt),
    )
    rt.store.assert_same_file()
    if before != (db.total_changes, db.execute("PRAGMA data_version").fetchone()):
        raise G2ConflictError("Saved history changed during receipt batch")



def owned(rt, record):
    if (record.run_id, record.branch_id) != (rt.run_id, rt.branch_id):
        raise G2IntegrityError("History belongs to another Run or Branch")
    return record


def _hinted_event_model(text):
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
        CalendarNativeSportingWeek,
    )
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    binary = isinstance(text, bytes)
    if text.startswith(b'{"accepted":' if binary else '{"accepted":'):
        return GlobalSlot
    if text.startswith(b'{"advance":' if binary else '{"advance":'):
        return CalendarNativeSportingWeek
    return None


def decode_event(text, select_model):
    """Use canonical member order as a parser hint only, never as schema evidence."""
    model = _hinted_event_model(text) or select_model(json.loads(text))
    event = model.model_validate_json(text)
    if "schema_version" not in event.model_fields_set:
        raise G2IntegrityError("Closed event lacks an explicit schema version")
    return event


def decode_checkpoint_event(text, select_model):
    """Avoid a redundant full parse of a known canonical checkpoint event.

    Keep the old dispatcher and strict validation for any uncertain shape,
    missing version or validation error. Owner/lineage checks remain with
    the checkpoint reader, which authenticates the event before reaching us.
    """
    from pydantic import ValidationError

    # The store already proved the UTF-8. Only the canonical prefix is
    # needed to choose a parser. Keep the historical str dispatcher for
    # every miss, including the original error messages on invalid JSON.
    model = _hinted_event_model(text)
    if model is not None:
        try:
            event = model.model_validate_json(text)
        except ValidationError:
            pass
        else:
            if ("schema_version" in event.model_fields_set
                    and select_model({"schema_version": event.schema_version}) is model):
                return event
    if isinstance(text, bytes):
        text = text.decode()
    return select_model(json.loads(text)).model_validate_json(text)


def _position(rt):
    rt.store.assert_same_file()
    db = rt.store.db
    return (db, db.total_changes, db.execute("PRAGMA data_version").fetchone()[0],
            rt.run_id, rt.pointer_id, rt.branch_id, rt.head_id, rt.head_root,
            rt.draft_version, rt.closed["cp.events"].root, db.in_transaction,
            bool(rt.pending), bool(rt.sink.pending))


@contextmanager
def _own_memos():
    """End the memos of a decode inside a command together with that decode.

    The memos of the enclosing step would keep every value validated here, so
    a command that reads many archived events held all of them until its end.
    """
    from beta_engine.domain.replay_scope import active_memo
    from beta_engine.domain.tournaments.calendar_global_slots import (
        global_replay_projection_scope,
    )

    if active_memo() is None:
        yield
        return
    with global_replay_projection_scope(fresh=True):
        yield


def _accepted(rt, text, select_model):
    with _own_memos():
        event = decode_event(text, select_model)
    owned(rt, getattr(event, "advance", event))
    return getattr(event, "accepted", ()) or ()


def _events(rt, match_id, select_model, known_absent, *, accepted=None):
    segment = rt._segment_element("cp.events", "match:" + match_id)
    if segment is None:
        raise KeyError(match_id)
    absent = []
    for digest in segment["elements"]:
        # A previous negative never skips the authenticated row lookup.
        if digest in known_absent:
            read(rt.sink, digest)
        else:
            matches = (_accepted(rt, read(rt.sink, digest), select_model)
                       if accepted is None else accepted(digest))
            for match in matches:
                if match.match_id == match_id:
                    return owned(rt, match), frozenset(absent)
        if len(absent) < 64:
            absent.append(digest)
    raise KeyError(match_id)


@contextmanager
def ancestor_receipts(rt):
    """Let one explicit receipt batch also read a runtime loaded at an older Saved head.

    A single ``history_receipt`` may always read such a runtime. Its batch
    compares the Branch HEAD with the one it was loaded under, so any later
    change still stops it. An ordinary runtime keeps its ordinary check, and
    match readers stay closed to a detached ancestor.
    """
    anchor = getattr(rt, "_ancestor_anchor", None)
    if anchor is None or rt._historical_decode_anchor is not None:
        yield
        return
    rt._historical_decode_anchor = anchor
    try:
        yield
    finally:
        rt._historical_decode_anchor = None


def check_history_head(rt):
    """Guard reads during a private ancestor decode, never authorize writes."""
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    anchor = getattr(rt, "_historical_decode_anchor", None)
    if anchor is None:
        rt._check_head()
        return
    pointer_head, version = anchor
    rt.store.assert_same_file()
    if (tuple(rt.store.branch_head(rt.run_id, rt.pointer_id)) != pointer_head
            or rt.store.db.execute("PRAGMA data_version").fetchone() != version):
        raise G2ConflictError("Saved history changed during ancestor verification")


def closed_match(rt, match_id, select_model):
    """Reuse only prior negative membership checks in the same clean Saved view.

    Reopen, Restore, journal replay, unsaved edits and active transactions have
    no access to the prior proof. Keep at most two queries and 64 digests each.
    Nothing from the caller or a stored locator can supply this evidence.
    """
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    prior, rt._absent_matches = rt._absent_matches, ()
    if rt._replay:
        return _events(rt, match_id, select_model, ())[0]
    reuse = not (rt.pending or rt.sink.pending or rt.store.db.in_transaction
                 or getattr(rt, "_historical_decode_anchor", None) is not None)
    before = _position(rt)
    check_history_head(rt)
    current = dict(prior[1]) if reuse and prior and prior[0] == before else {}
    match, absent = _events(rt, match_id, select_model, current.pop(match_id, ()))
    check_history_head(rt)
    if before != _position(rt):
        raise G2ConflictError("Saved history changed during match lookup")
    if reuse:
        current[match_id] = absent
        rt._absent_matches = (before, tuple(current.items())[-2:])
    return match


def window_match(rt, match_id):
    for event in rt.cp.events:
        for match in getattr(event, "accepted", ()) or ():
            if match.match_id == match_id:
                return owned(rt, match)
    return None


def match_batch(rt, match_ids, select_model, *, saved_revision=None, named_only=False):
    """Strict ordered batch for a single Saved position, not a persistent cache.

    ``named_only`` is for a page that only shows the matches (saved_reader.py):
    the events before them in their segment are authenticated, but not decoded.
    A match that no text names is looked up by the complete decoding.

    Directory membership, event bytes/digests and the selected match owner
    are still authenticated per lookup. Only strict decoding of identical
    already authenticated event contents is reused within this one batch.
    """
    try:
        ids = () if isinstance(match_ids, (str, bytes)) else tuple(islice(match_ids, 65))
    except TypeError as exc:
        raise ValueError("Match batch requires 1–64 distinct match IDs") from exc
    if (not 1 <= len(ids) <= 64 or any(type(mid) is not str or not mid for mid in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("Match batch requires 1–64 distinct match IDs")
    if rt._replay or rt.pending or rt.sink.pending or rt.store.db.in_transaction:
        if saved_revision is not None:
            raise ValueError("A historical batch requires a clean Saved probe")
        return tuple(rt.match_detail(mid) for mid in ids)

    from beta_engine.experiment_gen2.ledger import G2ConflictError

    def check_position():
        if saved_revision is None:
            rt._check_head()
            return
        # The caller binds this exact immutable revision to a requester-visible
        # lineage. Here verify the probe owns that exact revision and authenticate
        # its stored header, independent of the live branch HEAD.
        if (rt.head_id, rt.head_root) != saved_revision:
            raise G2ConflictError("Saved history probe does not match the requested revision")
        header = rt.store.read_header(rt.run_id, *saved_revision)
        if header["branch_id"] != rt.pointer_id or header.get("sporting_branch_id", header["branch_id"]) != rt.branch_id:
            raise G2IntegrityError("Saved history probe is outside its stored owner")

    before = _position(rt)
    check_position()
    requested, memo, packed = set(ids), {}, {}
    packed_limit, packed_bytes = 2 * 1024 * 1024, 0
    owner = (rt.run_id, rt.pointer_id, rt.branch_id)

    def accepted(digest):
        nonlocal packed_bytes
        if rt.sink.pending or (rt.run_id, rt.pointer_id, rt.branch_id) != owner:
            return _accepted(rt, read(rt.sink, digest), select_model)
        # Exact packed bytes prove the same authenticated and strictly parsed
        # payload. Always fetch again; a missing row or different encoding
        # never takes the shortcut. Parser and owner are fixed by this call.
        body = rt.store._read_blob_body(digest)
        prior = packed.get(digest)
        if prior is not None and digest in memo and type(body) is bytes and body == prior:
            rt.counters.blob_exact_reuses += 1
            return memo[digest]
        text = rt.store._inflate(digest, body)
        if digest not in memo:
            # Preserve the old bounded decoded cache after full inflation and
            # digest verification, including when packed budget is exhausted.
            matches = tuple(m for m in _accepted(rt, text, select_model) if m.match_id in requested)
            if len(memo) >= 256:
                drop = next(iter(memo))
                memo.pop(drop)
                prior_body = packed.pop(drop, None)
                if prior_body is not None:
                    packed_bytes -= len(prior_body)
            memo[digest] = matches
        if (prior is None and type(body) is bytes and len(packed) < 32
                and packed_bytes + len(body) <= packed_limit):
            packed[digest] = body
            packed_bytes += len(body)
        return memo[digest]

    named = _named_matches(rt, ids, select_model) if named_only else {}

    def one(mid):
        match = window_match(rt, mid) or named.get(mid)
        return match if match is not None else _events(rt, mid, select_model, (), accepted=accepted)[0]

    result = tuple(one(mid) for mid in ids)
    check_position()
    if before != _position(rt):
        raise G2ConflictError("Saved history changed during match batch lookup")
    return result


def _named_matches(rt, ids, select_model):
    """Closed matches found in one pass per segment, decoding only the events that name them."""
    groups, found = {}, {}
    for mid in ids:
        segment = rt._segment_element("cp.events", "match:" + mid) if window_match(rt, mid) is None else None
        if segment is not None:
            groups.setdefault((segment["start"], tuple(segment["elements"])), set()).add(mid)
    with contextlib.closing(_named_texts(rt, groups)) as readings:
        for remaining, texts in readings:
            for _, text, _ in texts:
                text = without_other_matches(text, match_fields(remaining))
                with paused_cyclic_gc():
                    for record in _accepted(rt, text, select_model):
                        if record.match_id in remaining:
                            found[record.match_id] = owned(rt, record)
                            remaining.remove(record.match_id)
                if not remaining:
                    break
    return found


def match_fields(match_ids):
    """The canonical field of each match ID.

    The bare ID is not selective: every slot of a tournament lists its whole draw.
    """
    return tuple(f'"match_id":{json.dumps(mid, ensure_ascii=False)}' for mid in match_ids)


def _names(text, match_ids):
    """Whether a canonical text has a field with one of the match IDs."""
    return any(field in text for field in match_fields(match_ids))


_ACCEPTED, _MATCH_START, _ACCEPTED_END = '{"accepted":[', '{"audit_reason":', '],"authorities":['
_LARGE_SLOT_MIN = 32 * 1024 * 1024


def _slot_parts(text):
    """Partition only a canonical accepted array. Each cut must itself validate as JSON."""
    if not text.startswith(_ACCEPTED + _MATCH_START):
        return None
    end = text.find(_ACCEPTED_END)
    if (end < 0 or text.find(_ACCEPTED_END, end + 1) >= 0
            or text.find('"accepted"', end) >= 0 or text.find("\\u", end) >= 0):
        return None
    # Keep every character except the commas between the parts. An apparent
    # boundary within a record cannot produce two arrays of complete models.
    start = len(_ACCEPTED)
    cuts = [start]
    for i in range(1, 4):
        pos = text.find("}," + _MATCH_START, start + i * (end - start) // 4, end)
        if pos < 0:
            break
        if pos + 2 > cuts[-1]:
            cuts.append(pos + 2)
    if len(cuts) < 2:
        return None
    cuts.append(end + 1)
    return cuts, end


def _large_slot(text, select_model):
    """Bound the JSON parser's temporary storage without dropping a single result."""
    from pydantic import TypeAdapter

    from beta_engine.domain.players.calendar_continuation_match import (
        CalendarContinuationMatch,
        _result_observer,
    )
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    field = GlobalSlot.model_fields["accepted"]
    if (select_model is not _event_model or _result_observer.get() is not None
            or field.annotation != tuple[CalendarContinuationMatch, ...] or field.metadata):
        return None
    parts = _slot_parts(text)
    if parts is None:
        return None
    cuts, end = parts
    try:
        with _own_memos():
            slot = decode_event(_ACCEPTED + text[end:], select_model)
            if type(slot) is not GlobalSlot or slot.accepted:
                return None
            # A single nested array retains the two original container levels
            # and forbids injected object members or additional arrays.
            decoder = TypeAdapter(tuple[tuple[CalendarContinuationMatch, ...]])
            played = []
            for start, stop in pairwise(cuts):
                matches, = decoder.validate_json("[[" + text[start:stop - 1] + "]]", strict=True)
                played.extend(matches)
            return slot.model_copy(update={"accepted": tuple(played)}).canonical_evidence()
    except ValueError:
        # On uncertainty the caller uses the original decoder and error location.
        return None


def _grouped_accepted(rt, text, select_model, facts, whole, direct):
    if (whole and facts is not None and not facts.verify and direct not in ("1", "verify")
            and type(text) is str and len(text) >= _LARGE_SLOT_MIN
            and rt.store.load_readers is None):
        slot = _large_slot(text, select_model)
        if slot is not None:
            return owned(rt, slot).accepted
    return _accepted(rt, text, select_model)


def split_slot(text, fields):
    """``(before, matches, after)`` of a slot text, with only the matches that have one of ``fields``.

    Canonical members are sorted, and a quote inside a string is escaped, so
    these separators can only be members. None for a text of any other shape.
    """
    start, end = len(_ACCEPTED), text.find(_ACCEPTED_END)
    if (not text.startswith(_ACCEPTED + _MATCH_START) or end < 0
            or text.find(_ACCEPTED_END, end + 1) >= 0):
        return None
    kept = []
    while fields and start < end:
        stop = text.find("}," + _MATCH_START, start, end)
        stop = end if stop < 0 else stop + 1
        if any(text.find(field, start, stop) >= 0 for field in fields):
            kept.append(text[start:stop])
        start = stop + 1
    return _ACCEPTED, kept, text[end:]


def without_other_matches(text, fields):
    """A slot text, already authenticated, whose ``accepted`` keeps only the matches with one of ``fields``.

    For pages that show history, and never for Replay, a decision or anything
    that is saved. A shared slot holds the matches of all Editions played in
    it, almost all of its size. A frozen slot is equally valid while some of its
    matches are not played yet, and its snapshot fingerprint covers no played
    match. The strict model therefore still checks everything that is left. A
    text of any other shape is returned whole. A match that were left out by
    mistake is missing for the reader, which then has to find it in the
    complete text or refuse.
    """
    parts = split_slot(text, fields)
    return text if parts is None else parts[0] + ",".join(parts[1]) + parts[2]


def _named_texts(rt, groups):
    """The same rows as in the complete pass prove their digest, only named ones are decoded."""
    for (_, elements), remaining in groups.items():
        with contextlib.closing(read_all(rt.sink, elements)) as texts:
            yield remaining, ((digest, text, True) for digest, text in zip(elements, texts) if _names(text, remaining))


def _validated_event(rt, digest, wanted):
    """An event that was completely validated before, without its other matches: ``(text, whole)``."""
    text = read(rt.sink, digest)
    parts = split_slot(text, match_fields(wanted))
    if parts is None or len(parts[1]) != len(wanted):
        return text, True
    return parts[0] + ",".join(parts[1]) + parts[2], False


def _fact_texts(rt, elements, remaining, select_model, facts, *, named_only):
    """``(digest, text, whole)`` of the events to decode, in history order.

    An event without a wanted match that is known to be valid only proves its
    row. ``whole`` is False where other, already validated matches are left out.
    """
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    def validate(digest):
        body = rt.store._read_blob_body(digest)
        with paused_cyclic_gc():
            accepted = _accepted(rt, rt.store._inflate(digest, body), select_model)
            return tuple(record.match_id for record in accepted), packed_digest(body)

    readers = rt.store.load_readers if select_model is _event_model else None
    wanted = frozenset(remaining)
    unknown = () if readers is not None else tuple(dict.fromkeys(
        digest for digest in elements if facts.wanted_in_event(rt, select_model, digest, wanted) is None))
    queued = set(unknown)
    with contextlib.closing(read_all(rt.sink, unknown)) as ahead:
        texts = zip(unknown, ahead)

        def text_of(digest):
            while digest in queued:
                other, text = next(texts)
                queued.remove(other)
                if other == digest:
                    return text
            return read(rt.sink, digest)

        for digest in elements:
            here = facts.wanted_in_event(rt, select_model, digest, remaining)
            if here is None and readers is not None and (answer := readers.answer(digest, validate)) is not None:
                match_ids, packed = answer
                facts.learn_event(rt, select_model, digest, match_ids)
                facts.learn_packed(digest, packed)
                here = facts.wanted_in_event(rt, select_model, digest, remaining)
            if here is None:
                yield digest, text_of(digest), True
            elif not here:
                facts.prove_row(rt.store, digest)
            elif named_only:
                yield digest, *_validated_event(rt, digest, here)
            else:
                yield digest, read(rt.sink, digest), True


def _group_texts(rt, groups, select_model, facts, *, named_only=False):
    """The texts to decode per group, without events that were already strictly validated.

    That is by a child process now, or by this process before (see archive_facts.py).
    """
    from beta_engine.experiment_gen2.archive_workers import absent_events

    parts = [(elements, remaining) for (_, elements), remaining in groups.items()]
    asked = parts
    if facts is not None:
        asked = []
        for elements, remaining in parts:
            unproven = facts.unproven_events(rt, select_model, elements, remaining)
            asked.append((tuple(d if d in unproven else None for d in elements), remaining))

    def skip(digest, remaining):
        return facts is not None and facts.event_without(rt, select_model, digest, remaining)

    absent = absent_events(rt, asked, select_model)
    if absent is None:
        for elements, remaining in parts:
            if facts is not None:
                with contextlib.closing(_fact_texts(rt, elements, remaining, select_model, facts,
                                                    named_only=named_only)) as texts:
                    yield remaining, texts
                continue
            with contextlib.closing(read_all(rt.sink, elements)) as texts:
                yield remaining, ((digest, text, True) for digest, text in zip(elements, texts))
        return

    def unproven_texts(group, elements, remaining):
        for index, digest in enumerate(elements):
            if skip(digest, remaining):
                facts.prove_row(rt.store, digest)  # the row must still be there with exactly these bytes
                continue
            match_ids = None if asked[group][0][index] is None else absent(group, index)
            if match_ids is None:
                yield digest, read(rt.sink, digest), True
            elif facts is not None:
                facts.learn_event(rt, select_model, digest, match_ids)

    with absent:
        for group, (elements, remaining) in enumerate(parts):
            yield remaining, unproven_texts(group, elements, remaining)


def grouped_matches(rt, match_ids, select_model, *, named_only=False):
    """One clean, private Finals read: authenticate each selected segment once.

    Unlike the public match batch's per-lookup byte checks, this is a single
    guarded operation over a fixed Saved position. Every locator is still
    checked against the authenticated directory and each read event is strictly
    decoded and owner-checked. No cached evidence survives this call, except the
    opt-in facts about events without a wanted match (see archive_facts.py).

    ``named_only`` callers repeat an already Saved decision. For them, and never
    in a Replay, SQUASH_GEN2_FINALS_DIRECT_EVENTS=1 authenticates but does not
    decode an event that names no wanted match. Its invalid content or foreign
    owner below a correct digest then stays unnoticed here. A wanted match that
    is not found this way is looked up again by the ordinary pass. ``verify``
    makes only the ordinary pass and checks that its event names each match.
    """
    from beta_engine.experiment_gen2.finals_ahead import learn_answers
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    ids = () if isinstance(match_ids, (str, bytes)) else tuple(islice(match_ids, 65))
    if (not 1 <= len(ids) <= 64 or any(type(mid) is not str or not mid for mid in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("Grouped match read requires 1–64 distinct match IDs")
    mode = os.environ.get(REPLAY_FLAG) if rt._replay else None
    if (rt._replay and mode not in {"1", "verify"} or rt.pending or rt.sink.pending
            or rt.store.db.in_transaction):
        # Keep the existing individual semantics in replay and Working Drafts.
        return tuple(rt.match_detail(mid) for mid in ids)

    before = _position(rt)
    check_history_head(rt)
    missing, found = set(ids), {}
    # Window order and first-match semantics are identical to window_match.
    for event in rt.cp.events:
        for record in getattr(event, "accepted", ()) or ():
            if record.match_id in missing:
                found[record.match_id] = owned(rt, record)
                missing.remove(record.match_id)
        if not missing:
            break

    groups = {}
    for mid in ids:
        if mid not in missing:
            continue
        segment = rt._segment_element("cp.events", "match:" + mid)
        if segment is None:
            raise KeyError(mid)
        # Exact authenticated element sequence; the locator never supplies
        # model data. Different directory members with equal starts but
        # different bytes cannot be silently merged.
        key = (segment["start"], tuple(segment["elements"]))
        groups.setdefault(key, set()).add(mid)

    facts = archive_facts(rt)
    learn_answers(rt, facts, select_model, [digest for _, elements in groups for digest in elements])
    direct = os.environ.get(DIRECT_FLAG) if named_only and not rt._replay else None

    def collect(remaining, texts):
        for digest, text, whole in texts:
            # One synchronous event at a time. Release the temporary graph
            # before resuming automatic cyclic collection.
            with paused_cyclic_gc():
                accepted = _grouped_accepted(rt, text, select_model, facts, whole, direct)
                if facts is not None and whole:
                    facts.learn_event(rt, select_model, digest, (record.match_id for record in accepted))
                for record in accepted:
                    if record.match_id in remaining:
                        if direct == "verify" and not _names(text, (record.match_id,)):
                            raise G2IntegrityError("Closed event does not name its own match")
                        found[record.match_id] = owned(rt, record)
                        remaining.remove(record.match_id)
                del accepted
            if not remaining:
                break

    if direct == "1":
        with contextlib.closing(_named_texts(rt, groups)) as readings:
            for remaining, texts in readings:
                collect(remaining, texts)
        groups = {key: remaining for key, remaining in groups.items() if remaining}
    with contextlib.closing(_group_texts(rt, groups, select_model, facts,
                                         named_only=named_only)) as readings:
        for remaining, texts in readings:
            collect(remaining, texts)
            if remaining:
                raise KeyError(next(mid for mid in ids if mid in remaining))
    check_history_head(rt)
    if before != _position(rt):
        raise G2ConflictError("Saved history changed during grouped match lookup")
    result = tuple(found[mid] for mid in ids)
    if mode == "verify" and any(rt.match_detail(mid) != match for mid, match in zip(ids, result, strict=True)):
        raise G2IntegrityError("Grouped match read differs from the individual reads")
    return result
