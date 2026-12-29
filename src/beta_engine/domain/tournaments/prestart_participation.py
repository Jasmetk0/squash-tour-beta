"""Actual historical actions with the public knowledge available at the time."""

from dataclasses import dataclass, field
from typing import Literal

from pydantic import Field

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.prestart_history import (
    Digest,
    HistoricalRecord,
    historical_records,
)
from beta_engine.domain.run_packages import canonical_hash

PARTICIPATION = "prestart_participation.v1"


class OutsideEntryWindow(ValueError):
    """Authenticated decision outside its target window."""


class PrestartParticipation(HistoricalRecord):
    schema_version: Literal["prestart_participation.v1"]
    player_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    action: Literal["main", "qualification", "definitive_wc"]
    decision_slot_ordinal: int = Field(ge=1)
    announcement_fingerprint: Digest
    known_publication_fingerprint: Digest | None
    policy_fingerprint: Digest
    generation_fingerprint: Digest

    def verify(self, *, binding, play, lifecycle, professional):
        HistoricalEntryReview(binding, play, lifecycle).verify(self, professional)


@dataclass(frozen=True)
class _PublicEntry:
    window: str
    ranking: str | None


@dataclass(frozen=True)
class HistoricalEntryReview:
    """One verified Edition, lifecycle and command. Never share across reads.

    Only the window and visible ranking digest are shared at a given week.
    Every decision authenticates its own Turn Pro, original date, target,
    generation and public knowledge.
    """

    binding: object
    play: RunWeekPosition
    lifecycle: object
    _public: dict[int, _PublicEntry] = field(default_factory=dict, init=False, compare=False)

    def __post_init__(self):
        notice = self.binding.announcement
        if (notice.run_id, notice.branch_id) != (self.lifecycle.run_id, self.lifecycle.branch_id):
            raise ValueError("Historical announcement belongs to another Run or Branch")
        if not (notice.effective.calendar == self.play.calendar == self.lifecycle.week.calendar):
            raise ValueError("Historical participation requires the same Run calendar")

    def _require_announcement(self, action):
        notice = self.binding.announcement
        error = "Historical participation lacks matching announcement, identity or policy"
        if (action.run_id, action.branch_id, action.event_id) != (
            notice.run_id, notice.branch_id, notice.event_id
        ):
            raise ValueError(error)
        if action.announcement_fingerprint != notice.fingerprint:
            raise ValueError(error)
        if not notice.effective.ordinal < action.effective.ordinal <= self.binding.timing.draw.ordinal:
            raise ValueError(error)

    def _require_ownership(self, action, professional):
        error = "Historical participation lacks matching announcement, identity or policy"
        if action.policy_fingerprint != canonical_hash(self.lifecycle.policy.model_dump(mode="json")):
            raise ValueError(error)
        if professional is None or action.generation_fingerprint != professional.generation_fingerprint:
            raise ValueError(error)

    def _visible(self, at: PrestartWeek) -> _PublicEntry:
        if at.calendar != self.play.calendar:
            raise ValueError("Foreign public Entry clock")
        if at.ordinal not in self._public:
            visible = self.binding.public_at(at, play=self.play)
            if visible is None:
                raise ValueError("Historical action precedes its announcement")
            rows = visible["ranking"]
            digest = canonical_hash(rows) if rows is not None else None
            self._public[at.ordinal] = _PublicEntry(visible["window"], digest)
        return self._public[at.ordinal]

    def verify(self, action: PrestartParticipation, professional):
        self._require_announcement(action)
        self._require_ownership(action, professional)
        public = self._visible(action.effective)
        if action.known_publication_fingerprint != public.ranking:
            raise ValueError("Historical action used a future or different ranking")
        require_professional_for_entry(
            self.lifecycle, action.player_id, action.effective, historical=professional
        )
        if action.action != "definitive_wc" and action.action != public.window:
            raise OutsideEntryWindow("Historical application outside its Entry window")


def require_distinct_slot_actions(actions):
    error = "Missing or duplicate historical Entry decisions"
    if not actions:
        raise ValueError(error)
    if len({(a.event_id, a.player_id) for a in actions}) != len(actions):
        raise ValueError(error)
    if len({a.source_fingerprint for a in actions}) != len(actions):
        raise ValueError(error)


def participation_index(packages):
    actions = {}
    for record in historical_records(packages, PARTICIPATION, PrestartParticipation):
        key = (record.event_id, record.player_id, record.action)
        if key in actions:
            raise ValueError("Duplicate historical participation")
        actions[key] = record
    return actions


def _required_action(actions, event_id, pid, kind):
    # Master §15.1: Main covers the whole tournament. Falling below
    # the cut cannot move the eligibility check to a later Q entry.
    action = actions.get((event_id, pid, kind))
    if kind == "qualification":
        action = actions.get((event_id, pid, "main"), action)
    if action is None:
        raise ValueError(f"Missing historical {kind} for {pid}")
    return action


def require_prestart_draw(packages, lifecycle, binding, play, draw):
    pros = historical_professionals(packages)
    actions = participation_index(packages)
    review = HistoricalEntryReview(binding, play, lifecycle)
    for ids, kind in (
        (draw.direct_main_player_ids, "main"),
        (draw.qualification_player_ids, "qualification"),
        (draw.wild_card_player_ids, "definitive_wc"),
    ):
        for pid in ids:
            action = _required_action(actions, draw.event_id, pid, kind)
            review.verify(action, pros.get(pid))
