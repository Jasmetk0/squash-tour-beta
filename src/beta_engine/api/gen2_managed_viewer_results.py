"""Public scores of actual accepted matches in one completed native Edition."""

import re
from contextlib import closing
from typing import NamedTuple

from beta_engine.api.gen2_managed_history import _played
from beta_engine.api.gen2_managed_viewer import (
    _names,
    _page,
    _parse_options,
    _saved_view,
    viewer_publication,
)
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2 import closed_seasons, history_lookup, saved_reader, sealed_matches
from beta_engine.experiment_gen2.archive_facts import archive_facts
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _event_model

_MAX_SCORES = 8


def parse_edition_score_options(params):
    options = _parse_options(params, entries=True)
    if options["edition_id"] is None or options.get("limit", _MAX_SCORES) > _MAX_SCORES:
        raise ValueError("A published Viewer Edition and bounded score page are required")
    return options


def _public_games(result, a, b):
    # No fabricated zero, even for an inconsistent old envelope or a
    # nonstandard termination whose score cannot establish two players.
    scores = result.sets_won
    if a == b or set(scores) != {a, b} or any(type(value) is not int or value < 0 for value in scores.values()):
        raise G2IntegrityError("Confirmed match lacks two exact public game totals")
    return scores[a], scores[b]


class _Owner(NamedTuple):
    run_id: str
    branch_id: str


class _Played(NamedTuple):
    """All that a score row and its checks need of one match in a strictly decoded slot."""

    owners: tuple
    week: object
    number: int
    match_week: object
    players: tuple  # A, B and the winner
    sets_won: dict
    retired: bool
    frozen: frozenset | None  # the players of its frozen row in this Edition


def _played_matches(event, edition_id, wanted):
    """The matches of one decoded slot whose ID is ``wanted``."""
    if not isinstance(event, GlobalSlot):
        return
    for match in event.accepted:
        mid, result = match.match_id, match.result
        if wanted(mid):
            frozen = next((row for row in event.scheduled if row.match_id == mid and row.edition_id == edition_id), None)
            yield mid, _Played(
                (_Owner(event.run_id, event.branch_id), _Owner(match.run_id, match.branch_id)),
                event.week, event.number, match.week,
                (result.player_a_id, result.player_b_id, result.winner_player_id), result.sets_won,
                result.termination_reason == "RETIREMENT",
                None if frozen is None else frozenset(p.player_id for p in frozen.projections))


_REST = re.compile(r'(?:[^"\\]|\\.)*"')


class _EditionSlots:
    """The archived slots of one Edition, unpacked and decoded once for all pages of its scores.

    A page shows eight matches and an Edition has up to 239. Every page searched,
    unpacked and decoded the same large slots again, and the first one decoded
    what the evidence of the Edition had just decoded. What a text names and
    which matches it holds depends only on its content, so both are kept under
    its digest. Every page still reads each row of the segment and proves it.
    """

    def __init__(self, edition_id):
        self.edition_id = edition_id
        self.start = history_lookup.match_fields((edition_id,))[0][:-1] + ":"
        self.names, self.played = {}, {}  # digest -> match fields that the text names, -> its matches

    def covers(self, expected):
        """Match IDs begin with their Edition. Any other ID is searched in every text."""
        return all(field.startswith(self.start) for field in history_lookup.match_fields(expected))

    def learn(self, digest, event):
        found = list(_played_matches(event, self.edition_id, lambda mid: mid.startswith(self.edition_id + ":")))
        played = dict(found)
        if len(played) != len(found):
            raise G2IntegrityError("Conflicting Saved Viewer match slot")
        if self.played.setdefault(digest, played) != played:
            raise G2IntegrityError("Archived slot holds other matches than before")
        return played

    def _in(self, text):
        names, found = [], text.find(self.start)
        while found >= 0:
            rest = _REST.match(text, found + len(self.start))
            if rest is None:
                break
            names.append(text[found:rest.end()])
            found = text.find(self.start, rest.end())
        return tuple(dict.fromkeys(names))

    def read(self, probe, digests, expected):
        """The kept matches of every text that names one of ``expected``, in order."""
        facts, fields = archive_facts(probe), frozenset(history_lookup.match_fields(expected))
        digests = tuple(digests)

        def known(digest):
            return not facts.verify and (
                digest in self.played or digest in self.names and fields.isdisjoint(self.names[digest]))

        with closing(history_lookup.read_all(probe.sink, digests) if facts is None else
                     history_lookup.read_unknown(probe, digests, known, facts)) as texts:
            for digest, text in zip(digests, texts) if facts is None else texts:
                if text is not None:
                    names = self._in(text)
                    if self.names.setdefault(digest, names) != names:
                        raise G2IntegrityError("Archived slot names other matches than before")
                    if fields.isdisjoint(names):
                        continue
                    self.learn(digest, history_lookup.decode_event(
                        history_lookup.without_other_matches(text, names), _event_model))
                if digest in self.played:
                    yield self.played[digest]


def _edition_slots(probe, edition_id):
    """Only the open Admin keeps them between two pages, under its position in the file."""
    if not saved_reader.enabled() or sealed_matches.mode() == "1":
        return None
    if not probe.store.writable:
        return _EditionSlots(edition_id)
    return saved_reader.shown(probe, ("match-slots", edition_id), lambda: _EditionSlots(edition_id))


def _actual_slots(probe, edition_id, expected, slots=None):
    """Use only the owning GlobalSlot's recorded position and accepted matches."""
    accepted = {}

    def accept(mid, played):
        for owner in played.owners:
            history_lookup.owned(probe, owner)
        if played.match_week != played.week or mid in accepted:
            raise G2IntegrityError("Conflicting Saved Viewer match slot")
        summary = expected[mid]
        a, b, winner = played.players
        if ((a, b, winner) != (summary["player_a_id"], summary["player_b_id"], summary["winner_player_id"])
                or winner not in (a, b) or {a, b} != played.frozen):
            raise G2IntegrityError("Played slot does not reproduce the confirmed Edition match")
        games_a, games_b = _public_games(played, a, b)
        accepted[mid] = {
            "season_index": played.week.season_index, "week": played.week.week, "slot": played.number,
            "player_a_id": a, "player_b_id": b, "winner_player_id": winner,
            "games_a": games_a, "games_b": games_b,
            "retired": played.retired,
        }

    def add(event):
        for mid, played in _played_matches(event, edition_id, expected.__contains__):
            accept(mid, played)

    for event in probe.cp.events:
        add(event)
    seen = set()
    for mid in expected:
        if mid in accepted:
            continue
        segment = probe._segment_element("cp.events", "match:" + mid)
        if segment is None:
            raise G2IntegrityError("Missing authenticated slot for a confirmed match")
        digests = [digest for digest in segment["elements"] if digest not in seen]
        seen.update(digests)
        if slots is not None and slots.covers(expected):
            with closing(slots.read(probe, digests, expected)) as texts:
                for matches in texts:
                    for found in expected.keys() & matches.keys():
                        accept(found, matches[found])
            continue
        sealed = saved_reader.enabled() and sealed_matches.mode() == "1"
        if sealed:
            digests = [digest for digest in digests if sealed_matches.may_concern(digest, (edition_id,))]
        with closing(history_lookup.read_all(probe.sink, digests)) as texts:
            for text in texts:
                # Every event read is authenticated. The kept reader decodes only those that name a shown match.
                if saved_reader.enabled():
                    if not history_lookup._names(text, expected):
                        continue
                    fields = history_lookup.match_fields(expected)
                    if sealed:
                        add(sealed_matches.load_slot(
                            text, fields, None, lambda part, _: history_lookup.decode_event(part, _event_model)))
                        if len(accepted) == len(expected):
                            break
                        continue
                    text = history_lookup.without_other_matches(text, fields)
                add(history_lookup.decode_event(text, _event_model))

    if set(expected) != set(accepted):
        raise G2IntegrityError("Confirmed Edition has no verified played slot")
    return accepted


def viewer_edition_scores(opened, *, edition_id, revision_id=None, offset=0, limit=_MAX_SCORES):
    def project(probe):
        _, publication = viewer_publication(probe, edition_id)
        started = publication is not None and publication["draw_outcome"] == "drawn"
        authority = probe.history_edition(edition_id) if started else None
        confirmed = authority is not None and authority.result_confirmed
        # Both checks matter: an internal Edition is not public merely because
        # it has evidence, and a public draw is not a completed result.
        slots = _edition_slots(probe, edition_id) if confirmed else None
        with closed_seasons.watched_slots(slots.learn if slots is not None else None):
            matches = _played(probe, edition_id)["matches"] if confirmed else []
        part, page = _page(len(matches), offset, limit)
        displayed = matches[part]
        indexed = {match["match_id"]: match for match in displayed}
        if len(indexed) != len(displayed):
            raise G2IntegrityError("Duplicate Saved Viewer match identity")
        played = _actual_slots(probe, edition_id, indexed, slots) if indexed else {}
        names = _names(probe) if indexed else {}
        rows = [{**played[mid], "player_a_name": names.get(played[mid]["player_a_id"]),
                 "player_b_name": names.get(played[mid]["player_b_id"])} for mid in indexed]
        return {
            "schema_version": "gen2_managed_viewer_edition_scores.v1",
            "run_id": probe.run_id,
            "viewer_branch_id": probe.pointer_id,
            "revision_id": probe.head_id,
            "edition_id": edition_id,
            "confirmed": confirmed,
            **page,
            "rows": rows,
        }

    return _saved_view(opened, revision_id, project)
