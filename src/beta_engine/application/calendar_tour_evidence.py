"""Read-only projection shared by the live Tour and authenticated closed editions."""

from beta_engine.domain.rankings.calendar_terminal_result import (
    CalendarTerminalRankingResult,
    result_activation_ordinal,
)
from beta_engine.domain.tournaments.calendar_tour import edition_results
from beta_engine.domain.tournaments.inspection_inputs import terminal_awards
from beta_engine.domain.tournaments.native_cross_week import is_cross_week


def _match_slot(authority, event, index, slots):
    if authority.edition.schema_version in {"calendar_tournament_edition.v3", "calendar_tournament_edition.v4"}:
        match_id = event.matches[index].match_id
        return next((slot.number for slot in slots
                     if any(match.match_id == match_id for match in getattr(slot, "accepted", ()))), None)
    if event.schema_version in {
        "calendar_followup_knockout.v6", "calendar_followup_knockout.v7", "calendar_followup_knockout.v8",
    }:
        from beta_engine.domain.players.calendar_native_competition import native_match_slot

        return native_match_slot(authority, index)
    return authority.edition.start_slot + 3 + index


def _group_tie_decisions(edition_id, slots):
    """The explicit Admin orders of complete group ties, kept readable after the Edition closes."""
    return [record.decision.model_dump(mode="json")
            for slot in slots for record in getattr(slot, "group_tie_decisions", ())
            if record.edition_id == edition_id]


def project_edition(authority, event, slots):
    """Check the played fingerprint and the original draw before exposing either projection."""
    results = edition_results(authority, event)
    # edition_results has just compared this fingerprint with the played event.
    awards = (terminal_awards(event, authority.tournament_fingerprint) if event.schema_version == "native_canonical_tournament_result.v2"
              else event.prepared_awards)
    decisions = _group_tie_decisions(authority.edition.edition_id, slots)
    return {
        **({"group_tie_decisions": decisions} if decisions else {}),
        "results": [
            {**result.model_dump(mode="json"), "stage": award.reached_stage}
            for result, award in zip(results, awards, strict=True)
        ],
        "matches": [
            {
                "match_id": match.match_id,
                "slot": _match_slot(authority, event, index, slots),
                **({"week": match.week.model_dump(mode="json")} if is_cross_week(authority) else {}),
                "player_a_id": match.result.player_a_id,
                "player_b_id": match.result.player_b_id,
                "winner_player_id": match.result.winner_player_id,
                "rally_count": len(match.result.rally_log.events),
            }
            for index, match in enumerate(event.matches)
        ],
    }, results


def _unconfirmed(authority):
    """The confirmation is the only part of an authority that its projection does not depend on."""
    return authority.model_copy(update={"result_confirmed": False})


class LiveEvidence:
    """``project_edition`` of the played Editions that are still in the live Tour.

    An overview follows every step, and until its week closes a finished
    Edition is the same in each of them: the projection hashes all its matches
    again, 170 MB of JSON for a large draw. One owner keeps the last result per
    Edition. It is used only for an equal authority and event, whose frozen
    matches are normally the very same objects, and for the same slots, to
    which later ones may have been added.

    ``released`` is told the last authority and projection of each Edition that
    an overview no longer shows, normally because its week has closed.

    ``prepare`` projects what a step would finish before it is confirmed. The
    next overview takes it over under the same conditions, or forgets it. That
    one also compares the complete event with its played fingerprint again.
    """

    def __init__(self, released=None):
        self._released = released
        self._known = {}
        self._seen = {}
        self._prepared = {}

    def prepare(self, state, checkpoint):
        """``state`` and ``checkpoint`` are calculated, but nobody has confirmed them yet."""
        slots = tuple(checkpoint.history_global_slots if hasattr(checkpoint, "history_global_slots")
                      else checkpoint.events)
        played = {row.edition.edition_id: row for row in state.editions
                  if row.tournament_fingerprint and row.edition.edition_id not in self._known}
        for event in checkpoint.tournaments_for(set(played)) if played else ():
            authority = played.get(event.tournament_id)
            if authority is not None:
                self._prepared[event.tournament_id] = (
                    authority, event, slots, project_edition(authority, event, slots))

    def forget(self):
        """Another step is reviewed instead."""
        self._prepared = {}

    def project(self, authority, event, slots):
        eid, slots = authority.edition.edition_id, tuple(slots)
        known = self._known.get(eid)
        if known is None and (prepared := self._prepared.get(eid)) is not None:
            # The first overview reads every match of a finished Edition, also when it was projected before.
            known = prepared if event.fingerprint == authority.tournament_fingerprint else None
        if not (known is not None and len(known[2]) <= len(slots) and all(a is b for a, b in zip(known[2], slots))
                and _unconfirmed(known[0]) == _unconfirmed(authority) and known[1] == event):
            known = authority, event, slots, project_edition(authority, event, slots)
        self._seen[eid] = authority, *known[1:]
        return known[3]

    def finish(self):
        """End one overview. Editions it did not show are released."""
        if self._released is not None:
            for eid in self._known.keys() - self._seen.keys():
                authority, _, _, projection = self._known[eid]
                self._released(authority, projection)
        self._known, self._seen, self._prepared = self._seen, {}, {}


def counted_sources(state):
    return {r.source_fingerprint for row in state.rankings[-1].rows for r in row.counted_results}


def _status(result, week, counted):
    age = week.ordinal - result_activation_ordinal(result, week.calendar)
    if age < 0:
        return "closing_only" if isinstance(result, CalendarTerminalRankingResult) else "awaiting_activation"
    if age >= result.validity_weeks:
        return "expired"
    return "counted" if result.source_fingerprint in counted else "excluded_best_n"


def append_contributions(contributions, results, week, counted):
    for result in results:
        contributions.setdefault(result.player_id, []).append(
            {**result.model_dump(mode="json"), "status": _status(result, week, counted)}
        )
