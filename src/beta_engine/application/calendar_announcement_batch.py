"""Read-only common announcement proof against authenticated native Tour history.

Callers must obtain the Tour state through the existing Saved-revision
authentication path. This module does not authenticate a raw payload, create
World Events, publish a planned calendar, or permit Entry operations.
"""
from __future__ import annotations

from dataclasses import dataclass

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.domain.tournaments.calendar_tour import CalendarTourState


@dataclass(frozen=True, slots=True)
class CalendarAnnouncementBatch:
    announcement: RunWeekPosition
    edition_ids: tuple[str, ...]

    def __post_init__(self):
        if (
            not self.edition_ids
            or any(type(eid) is not str or not eid for eid in self.edition_ids)
            or len(set(self.edition_ids)) != len(self.edition_ids)
        ):
            raise ValueError("Common announcement requires distinct Edition identities")
        if self.announcement.ordinal <= 0:
            raise ValueError("Common announcement must be reached by a Week Transition")

    def _matches_public_week(self, week) -> bool:
        # Python equality alone accepts True and 1.0 where a week is 1.
        expected = self.announcement.model_dump(mode="json")
        return week == expected and canonical_bytes(week) == canonical_bytes(expected)

    def public_ids(
        self, state: CalendarTourState, *, as_of: RunWeekPosition
    ) -> tuple[str, ...]:
        """Only actual one-time complete publication makes this batch public.

        Unrelated Editions (e.g. another Tour) may publish in the same event.
        A partial, early, late or duplicated batch is never a successful proof.
        No historical projection can observe a future Saved transition.
        """
        clock = self.announcement.calendar
        if state.week.calendar != clock or as_of.calendar != clock:
            raise ValueError("Common announcement requires the exact Run calendar")
        if as_of.ordinal > state.week.ordinal:
            raise ValueError("Future Saved publication is unavailable")
        expected = set(self.edition_ids)
        witnesses = []
        for transition in state.transitions:
            public = transition.public_event
            ids = public.get("announced_edition_ids", [])
            if not isinstance(ids, list) or any(type(eid) is not str for eid in ids):
                raise ValueError("Malformed native public announcement")
            related = [eid for eid in ids if eid in expected]
            if not related:
                continue
            if (
                transition.target_week != self.announcement
                or transition.completed_week.calendar != clock
                or transition.completed_week.ordinal + 1 != self.announcement.ordinal
                or len(related) != len(expected)
                or set(related) != expected
            ):
                raise ValueError("Partial, duplicate or wrong-week common announcement")
            kind = (
                "season_transition_completed"
                if transition.completed_week.season_index != self.announcement.season_index
                else "week_transition_completed"
            )
            if (
                public.get("kind") != kind
                or not self._matches_public_week(public.get("week"))
                or public.get("source_command_id") != transition.command_id
                or public.get("ranking_fingerprint") != transition.ranking_fingerprint
                or transition.target_week.ordinal > state.week.ordinal
            ):
                raise ValueError("Common announcement differs from native transition")
            rankings = [
                ranking for ranking in state.rankings
                if (ranking.week.season_index, ranking.week.week)
                == (self.announcement.season_index, self.announcement.week)
            ]
            if len(rankings) != 1 or rankings[0].fingerprint != transition.ranking_fingerprint:
                raise ValueError("Common announcement lacks its exact Official ranking")
            witnesses.append(transition)
        if len(witnesses) > 1:
            raise ValueError("Duplicate common announcement transitions")
        if as_of.ordinal < self.announcement.ordinal:
            return ()
        if not witnesses:
            raise ValueError("Common announcement lacks actual Saved public evidence")
        return self.edition_ids
