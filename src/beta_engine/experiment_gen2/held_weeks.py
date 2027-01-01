"""Weeks which stay in the stored open window although no unclosed Edition needs them.

Closing rule v1 never splits an Edition, so overlapping cross-week Editions keep
up to eleven finished weeks open. A career holds them all as models, and every
load decodes them again: in the middle of a season they are three quarters of it.

With ``SQUASH_GEN2_HELD_WEEKS=1`` (experimental, off) a runtime treats them like
archived history: their digests and match keys stay, their models do not. What is
stored does not change by a byte. The window of a revision, its closed directory,
the resumable checkpoint hash and every later closing are those of rule v1.

* A load still reads every stored text, checks it against its digest and
  continues the checkpoint fingerprint over it. The held texts are not decoded
  strictly. As for an archived week, that happens when they are read.
  Whether a text is written canonically, and the content of a week's roster,
  are then checked only by a load without the switch and by a Replay.
* ``rt.closed["cp.events"]`` covers archived and held events, with segments that
  exist only in memory. ``stored`` is the directory as Saved, and the only one
  that a manifest, a proof of stored bytes or an advance reader may use.
* Before a Fork or a Restore is stored, and before a held week is closed for good,
  ``verify`` decodes it strictly. Otherwise a position that an ordinary load refuses
  could be copied, or played on until no load looks at the week again.
* A Replay never holds weeks.
"""

import json
import os
import re
from contextlib import nullcontext
from typing import NamedTuple

from beta_engine.experiment_gen2 import closing_rule
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_HELD_WEEKS"
_COMMAND = b'"command_id":"'
_BRANCH = re.compile(rb'\{"advance":\{"branch_id":"([^"\\]*)"')
_TARGET = b'"target_week":'
_WEEK = {"health_fingerprint", "health_history_fingerprint", "lifecycle_fingerprint", "schema_version"}
_AUTHORITIES = b'"authorities":['
_EVENTS = "cp.events"
_verified = {}  # digests of texts strictly decoded or written by this process; what they name cannot change
_VERIFIED_LIMIT = 4096


class Row(NamedTuple):
    """What the closing rule needs to know of one event."""

    starts: int | None  # the week that begins with this event
    week: int | None  # the week of a slot
    editions: tuple
    keys: tuple
    played: int
    # Compared at a load, so that holding a week drops none of these checks.
    owner: tuple  # what the text says of its Run and Branch
    begins: int | None  # the first week of a cross-week Edition of a slot
    rng: str | None  # of a week


def wanted(rt):
    """Only in a career opened for play or for a page, and in the readers of its older revisions.

    Whoever opens a career to verify it, as an import does, gets the complete strict load. Never in a
    Replay, nor in the throwaway runtime that prepares the first revision of a career.
    """
    return (os.environ.get(FLAG) == "1" and rt.may_hold_weeks and not rt._replay and rt.stored_head
            and not closing_rule.is_tight(rt.summary))


def _begins(schedules):
    return min((week.ordinal for week in schedules), default=None)


def row_of(event):
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.domain.tournaments.native_cross_week import is_cross_week

    slot = isinstance(event, GlobalSlot)
    starts = event.advance.target_week.ordinal if isinstance(event, CalendarNativeSportingWeek) else None
    matches = event.accepted if slot else getattr(event, "accepted", ()) or getattr(event, "matches", ()) or ()
    keys = []
    for match in matches:
        if getattr(match, "command_id", None):
            keys.append("cmd:" + match.command_id)
        if getattr(match, "match_id", None):
            keys.append("match:" + match.match_id)
    if getattr(event, "command_id", None):
        keys.append("cmd:" + event.command_id)
    played = 0 if starts is not None else len(event.accepted if slot else event.matches)
    editions = tuple(a.edition.edition_id for a in event.authorities) if slot else ()
    if starts is not None:
        return Row(starts, None, (), tuple(keys), 0, (event.advance.branch_id,), None, event.advance.weekly_rng)
    begins = _begins(a.canonical_binding.schedule.qualification[0].week
                     for a in event.authorities if is_cross_week(a)) if slot else None
    return Row(None, event.week.ordinal if slot else None, editions, tuple(keys), played,
               (event.run_id, event.branch_id), begins, None)


def _week(value):
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition

    return RunWeekPosition.model_validate_json(json.dumps(value))


def _commands(raw, end):
    """The command of every accepted match. ``find`` is several times faster here than a pattern."""
    found, at = [], raw.find(_COMMAND, 0, end)
    while at >= 0:
        start = at + len(_COMMAND)
        stop = raw.find(b'"', start, end)
        value = raw[start:stop]
        if stop < 0 or b"\\" in value:
            return ()  # an escaped name, the decoded slot tells it
        found.append(value)
        at = raw.find(_COMMAND, stop, end)
    return found


def _row_of_slot_text(raw):
    """``row_of`` a canonical slot without its matches, or None where only the decoded slot can tell."""
    from beta_engine.domain.tournaments.configured_qmain import CROSS_BINDING_SCHEMA

    cut = raw.rfind(_AUTHORITIES)
    if cut < 0 or not raw.startswith(b'{"accepted":['):
        return None
    try:
        rest = json.loads(b"{" + raw[cut:])
        week = _week(rest["week"])
        bindings = [a.get("canonical_binding") or {} for a in rest["authorities"]]
        begins = _begins(_week(b["schedule"]["qualification"][0]["week"]) for b in bindings
                         if b.get("schema_version") == CROSS_BINDING_SCHEMA)
        owner = rest["run_id"], rest["branch_id"]
        editions = tuple(a["edition"]["edition_id"] for a in rest["authorities"])
        ids = sorted(item["match_id"] for item in rest["scheduled"])
    except (ValueError, KeyError, TypeError, IndexError):
        return None
    commands = _commands(raw, cut)
    if rest.get("walkovers") or rest.get("inherited_match_ids") or len(commands) != len(ids):
        return None
    keys = tuple(key for mid, command in zip(ids, commands, strict=True)
                 for key in ("cmd:" + command.decode(), "match:" + mid))
    return Row(None, week.ordinal, editions, keys, len(ids), owner, begins, None)


def _row_of_week_text(raw):
    """``row_of`` a canonical week without its players, or None where only the decoded week can tell."""
    branch = _BRANCH.match(raw)
    cut = -1 if branch is None else raw.rfind(_TARGET)
    if cut < 0:
        return None
    text = "{" + raw[cut:].decode()
    try:
        advance, end = json.JSONDecoder().raw_decode(text)
        event = json.loads("{" + text[end:].removeprefix(","))
        if event.keys() != _WEEK or event["schema_version"] != "calendar_native_sporting_week.v1":
            return None
        return Row(_week(advance["target_week"]).ordinal, None, (), (), 0,
                   (branch[1].decode(),), None, advance.get("weekly_rng"))
    except (ValueError, KeyError, TypeError):
        return None


def first_kept(rows, first_week, *, tight):
    """Where the window begins after a closing at which ``first_week`` is the first week still needed."""
    first_of = {}
    for row in rows:
        for eid in row.editions:
            first_of[eid] = min(row.week, first_of.get(eid, row.week))
    while True:
        start = None
        for index, row in enumerate(rows):
            if row.starts == first_week:
                start = index
        if not start:
            return None
        pulled = min([first_week, *(first_of[eid] for row in rows[start:] for eid in row.editions)])
        if pulled == first_week or tight:
            return start
        first_week = pulled


class _Overlay:
    """Takes the directory of the held weeks. Nothing of it is ever stored."""

    def __init__(self, sink):
        self.texts = sink.overlay

    def put_blob(self, text, digest=None):
        digest = digest or digest_text(text)
        self.texts[digest] = text
        return digest


class HeldWeeks:
    def __init__(self, rt):
        window = rt.windows[_EVENTS]
        self.stored = rt.closed[_EVENTS]
        self.base, self.acc = window.base, window.acc  # of the stored window
        self.hash = rt.cp_hash.base  # the state after the last closed event
        self.rows, self.digests, self.states = [], [], []
        self.places = {}  # key: its segment, which no stored index names
        rt.closed[_EVENTS] = self.stored.copy()
        rt.held = self

    @property
    def played(self):
        return sum(row.played for row in self.rows)

    def hold(self, rt, rows, digests, states, *, decoded=False):
        """The next events of the window become held ones, ``decoded`` if it has their strict models."""
        from beta_engine.experiment_gen2.runtime_l5 import acc_fold

        window, closed, overlay = rt.windows[_EVENTS], rt.closed[_EVENTS], _Overlay(rt.sink)
        begin = [index for index, row in enumerate(rows) if row.starts is not None or not index]
        for start, end in zip(begin, [*begin[1:], len(rows)], strict=True):  # one segment for each week
            keys = [key for row in rows[start:end] for key in row.keys]
            self.places.update(dict.fromkeys(keys, closed.append(overlay, digests[start:end], keys, start=closed.base)))
        if decoded:
            _accept(digests)
        window.base += len(digests)
        window.acc = acc_fold(window.acc, digests)
        rt.cp_hash.base, rt.cp_hash.closed, rt.cp_hash.chain = states[-1], rt.cp_hash.closed + len(digests), []
        self.rows += rows
        self.digests += digests
        self.states += states

    def close(self, rt, count):
        """The first ``count`` held events are closed in the stored history, exactly as rule v1 closes them."""
        from beta_engine.experiment_gen2.runtime_l5 import acc_fold

        if count > len(self.rows):
            raise G2IntegrityError("cp.events: closing an event that is still needed")
        digests, rows = self.digests[:count], self.rows[:count]
        verify(rt, count)
        keys = [key for row in rows for key in row.keys]
        segment = self.stored.append(rt.sink, digests, keys, start=self.base)
        rt.summary.setdefault("_index", []).extend(
            (*key.split(":", 1), segment, index) for index, key in enumerate(keys))
        rt.summary["closed_played"] = rt.summary.get("closed_played", 0) + sum(row.played for row in rows)
        self.acc, self.base = acc_fold(self.acc, digests), self.base + count
        self.hash = self.states[count - 1]
        for part in (self.rows, self.digests, self.states):
            del part[:count]

    def location(self, window):
        """The physical fields of the stored window."""
        return {"base": self.base, "closed_acc": self.acc, "closed_root": self.stored.root,
                "window": [*self.digests, *window]}

    def hash_json(self, checkpoint_hash):
        return type(checkpoint_hash)(self.hash, self.base, None).to_json()


def stored_events(rt):
    """The directory of closed events as it is Saved."""
    held = getattr(rt, "held", None)
    return rt.closed[_EVENTS] if held is None else held.stored


def played(rt):
    """Matches of this career which its open window does not hold."""
    held = getattr(rt, "held", None)
    return rt.summary.get("closed_played", 0) + (0 if held is None else held.played)


def places(rt, name, key):
    """Segments that may hold ``key``, as hints beside those of the stored index."""
    held = getattr(rt, "held", None) if name == _EVENTS else None
    return [] if held is None or key not in held.places else [held.places[key]]


def finished(editions, week):
    """How many of the first Editions a closing at ``week`` takes out of the window."""
    count = 0
    while count < len(editions) and editions[count].result_confirmed and editions[count].edition.week.ordinal < week:
        count += 1
    return count


def first_needed(editions, week):
    """The first week of any of these Editions, which are not closed yet, at most ``week``."""
    from beta_engine.domain.tournaments.native_cross_week import is_cross_week

    return min([week, *(
        a.canonical_binding.schedule.qualification[0].week.ordinal if is_cross_week(a) else a.edition.week.ordinal
        for a in editions)])


def load(rt, digests, first_week, decode):
    """Hold the first weeks of a stored window. Returns how many of its events are held.

    Stops at the event that begins ``first_week``. If there is none, nothing is
    held. Neither if a held event has another owner or weekly RNG, or an Edition
    that began before the window: the ordinary load then finds what it always found.
    """
    rows, states, state = [], [], rt.cp_hash.base
    with_separator = rt.cp_hash.closed
    for raw_digest, raw in rt.store.iter_utf8_bytes(digests):
        row = _row_of_week_text(raw) or _row_of_slot_text(raw) or row_of(decode(raw))
        if row.starts == first_week:
            break
        state = state.copy().update(b"," if with_separator or rows else b"").update(raw)
        rows.append(row)
        states.append(state)
    else:
        return 0
    if rows and _agrees(rt, rows, row.rng):
        HeldWeeks(rt).hold(rt, rows, list(digests[:len(rows)]), states)
        return len(rows)
    return 0


def _agrees(rt, rows, rng):
    """``rng`` is that of the first week in the window, which is compared with the creation of the career."""
    owner = rt.run_id, rt.branch_id
    first = rows[0].starts
    return (all(row.owner == (owner if row.starts is None else owner[1:]) for row in rows)
            and all(row.rng == rng for row in rows if row.starts is not None)
            and (first is None or all(row.begins is None or row.begins >= first for row in rows)))


def splits_stored_window(rt, events):
    """Whether rule v1 would refuse the stored window for an Edition of its decoded ``events``."""
    held = getattr(rt, "held", None)
    first = held.rows[0].starts if held is not None and held.rows else None
    return first is not None and any(begins is not None and begins < first
                                     for begins in (row_of(event).begins for event in events))


def _accept(digests):
    _verified.update(dict.fromkeys(digests))
    while len(_verified) > _VERIFIED_LIMIT:
        del _verified[next(iter(_verified))]


def _arithmetic(rt):
    """Of this career, as at its load: the strict models calculate some values again."""
    from beta_engine.domain.players.sport_rng_v3 import world_stream
    from beta_engine.experiment_gen2.match_rng import active_match_rng

    stream = world_stream(getattr(rt, "world", None))
    return nullcontext() if stream is None else active_match_rng(stream=stream)


def verify_closing(rt, checkpoint, state):
    """Before a step is journaled: what it would close. Refused later, it would leave a draft nobody can drop."""
    held = getattr(rt, "held", None)
    if held is not None and checkpoint.week.ordinal != rt.cp.week.ordinal:
        week, rows = checkpoint.week.ordinal, [*held.rows, *map(row_of, checkpoint.events)]
        closed = first_kept(rows, first_needed(state.editions[finished(state.editions, week):], week), tight=False)
        if closed:
            verify(rt, closed)


def verify(rt, count=None):
    """Decode the held events, or the first ``count``, with the strict models and compare their canonical texts.

    The load has read these texts and compared them with their digests. They are read again,
    here or in a child (held_readers.py), and no model stays. A text is decoded once in a process.
    """
    from beta_engine.experiment_gen2.held_readers import canonical_row, held_readers

    held = getattr(rt, "held", None)
    if held is None:
        return
    rows = dict(zip(held.digests[:count], held.rows[:count], strict=True))
    waiting = [digest for digest in rows if digest not in _verified]
    if not waiting:
        return

    def check(digest):
        [raw] = [raw for _, raw in rt.store.iter_utf8_bytes([digest])]
        return tuple(canonical_row(raw, rt._native_writer)), digest.encode(), None

    with _arithmetic(rt), held_readers(rt, waiting) as answer:
        for digest in waiting:
            try:
                row, _, _ = answer(digest, check) or check(digest)
            except ValueError as error:
                raise G2IntegrityError(f"A held week is invalid: {error}") from error
            if Row(*row) != rows[digest]:
                raise G2IntegrityError("A held week is not what the load has read")
            _accept([digest])
