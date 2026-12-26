"""Verify an imported v87 decision at its own week, independently of opening status."""

from typing import Literal

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.season_weeks import age_at_calendar_position
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from beta_engine.domain.players.turn_pro import (
    PlayerTurnProDecision,
    TurnProDecisionEvidence,
)
from beta_engine.domain.players.turn_pro_model import (
    TurnProModelPolicy,
    verify_turn_pro_decision_evidence,
)
from beta_engine.domain.prestart_history import (
    Digest,
    HistoricalRecord,
    historical_records,
)

TURN_PRO = "prestart_turn_pro.v1"


class HistoricalDecision(PlayerTurnProDecision):
    schema_version: Literal["prestart_player_turn_pro.v1"] = (
        "prestart_player_turn_pro.v1"
    )
    effective_week: PrestartWeek
    evidence: TurnProDecisionEvidence


class PrestartTurnPro(HistoricalRecord):
    schema_version: Literal["prestart_turn_pro.v1"]
    decision: HistoricalDecision
    generation_fingerprint: Digest
    lifecycle_policy: PlayerLifecyclePolicy
    model: TurnProModelPolicy
    seed: int

    def _require_owner(self, lifecycle, player):
        error = "Missing or incompatible player-specific Turn Pro history"
        if not lifecycle.policy.requires_turn_pro or self.lifecycle_policy != lifecycle.policy:
            raise ValueError(error)
        if (self.run_id, self.branch_id) != (lifecycle.run_id, lifecycle.branch_id):
            raise ValueError(error)
        if self.decision.sport_rng != getattr(lifecycle, "sport_rng", None):
            raise ValueError(error)
        self._require_player_source(player)

    def _require_player_source(self, player):
        error = "Missing or incompatible player-specific Turn Pro history"
        d = self.decision
        if (d.run_id, d.branch_id, d.player_id) != (self.run_id, self.branch_id, player.player_id):
            raise ValueError(error)
        if player.source_generation_fingerprint != self.generation_fingerprint:
            raise ValueError(error)
        if self.source_fingerprint != d.fingerprint:
            raise ValueError(error)

    def _require_effective_week(self, lifecycle, player, at):
        error = "Missing or incompatible player-specific Turn Pro history"
        if self.effective != self.decision.effective_week:
            raise ValueError(error)
        if self.effective.calendar != at.calendar or lifecycle.week.calendar != at.calendar:
            raise ValueError(error)
        start = getattr(player, "tour_entry_week", None)
        if start is None or start.ordinal != 0:
            raise ValueError(error)
        if self.effective.ordinal > at.ordinal:
            raise ValueError(error)

    def verify_at(self, lifecycle, player, at: PrestartWeek):
        self._require_owner(lifecycle, player)
        self._require_effective_week(lifecycle, player, at)
        d = self.decision
        age = age_at_calendar_position(
            birth_year=player.birth_year,
            birth_year_week=player.birth_year_week,
            calendar_year=self.effective.calendar_year,
            year_week=self.effective.year_week,
            weeks_per_calendar_year=at.calendar.weeks_per_year,
        )
        if (
            d.evidence.age != age
            or age >= self.lifecycle_policy.automatic_retirement_age
        ):
            raise ValueError("Turn Pro evidence differs from historical age")
        verify_turn_pro_decision_evidence(d, policy=self.model, seed=self.seed)


def historical_professionals(packages):
    by_player = {}
    for record in historical_records(packages, TURN_PRO, PrestartTurnPro):
        pid = record.decision.player_id
        if pid in by_player:
            raise ValueError("Duplicate historical Turn Pro for one player")
        by_player[pid] = record
    return by_player
