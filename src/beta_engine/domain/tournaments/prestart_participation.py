"""Actual historical actions with the public knowledge available at the time."""

from typing import Literal

from pydantic import Field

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

    def _require_announcement(self, binding):
        notice = binding.announcement
        if (
            (self.run_id, self.branch_id, self.event_id)
            != (notice.run_id, notice.branch_id, notice.event_id)
            or self.announcement_fingerprint != notice.fingerprint
            or self.effective.ordinal < notice.effective.ordinal + 1
            or self.effective.ordinal > binding.timing.draw.ordinal
        ):
            raise ValueError(
                "Historical participation lacks matching announcement, identity or policy"
            )

    def _require_ownership(self, lifecycle, professional):
        if (
            self.policy_fingerprint
            != canonical_hash(lifecycle.policy.model_dump(mode="json"))
            or professional is None
            or self.generation_fingerprint != professional.generation_fingerprint
        ):
            raise ValueError(
                "Historical participation lacks matching announcement, identity or policy"
            )

    def verify(self, *, binding, play, lifecycle, professional):
        self._require_announcement(binding)
        self._require_ownership(lifecycle, professional)
        public = binding.public_at(self.effective, play=play)
        ranking = public["ranking"]
        if self.known_publication_fingerprint != (
            canonical_hash(ranking) if ranking is not None else None
        ):
            raise ValueError("Historical action used a future or different ranking")
        require_professional_for_entry(
            lifecycle, self.player_id, self.effective, historical=professional
        )
        if self.action != "definitive_wc" and self.action != public["window"]:
            raise OutsideEntryWindow("Historical application outside its Entry window")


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
    for ids, kind in (
        (draw.direct_main_player_ids, "main"),
        (draw.qualification_player_ids, "qualification"),
        (draw.wild_card_player_ids, "definitive_wc"),
    ):
        for pid in ids:
            action = _required_action(actions, draw.event_id, pid, kind)
            action.verify(
                binding=binding,
                play=play,
                lifecycle=lifecycle,
                professional=pros.get(pid),
            )
