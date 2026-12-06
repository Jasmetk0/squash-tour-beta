"""[EXPERIMENT · DO NOT MERGE · PR #1991] Opt-in frozen match-history models (arm F).

Census of a real 57-revision HTTP/SQLite Run (scripts/experiment_immutability_census.py):
of 119 475 ledger segments only 3 142 are provably immutable today. Nearly all
others are blocked by match-history models whose fields are already tuples,
scalars and enums, but which lack ``frozen=True`` (rally, stamina, gameplan and
timeline records). They are written once by the MatchEngine and then only read.

With ``BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY=1`` this module marks exactly
these classes frozen at package import, before any instance exists, so pydantic
rejects attribute assignment on them (``ValidationError: frozen_instance``). A
production path that still mutated such a record would fail loudly in the gate
instead of silently sharing mutable state. Sporting logic, serialization,
canonical bytes and fingerprints are unchanged: ``frozen`` only removes the
mutators. Without the flag nothing is changed (base A behaviour).

This is the runtime stand-in for the proposed source change ``ConfigDict(frozen=True)``
on these models; ``immutable_history`` still proves every shared segment from
its actual object graph.
"""

from __future__ import annotations

import importlib
import os

ENVIRONMENT_VARIABLE = "BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY"

# module -> classes; every listed class had no list/dict/set field value in the census.
FROZEN_HISTORY_MODELS: dict[str, tuple[str, ...]] = {
    "beta_engine.domain.matches.stamina": (
        "StaminaBarState", "PlayerStaminaState", "PlayerStaminaDelta", "PlayerStaminaWorkload",
        "StaminaTransition", "MatchStaminaLog",
    ),
    "beta_engine.domain.matches.rallies": (
        "RallyScoreSnapshot", "RallyScoreMutation", "PostRallyStateSnapshot", "PlayerRallyStaminaImpact",
        "RallyEffortChange", "PlayerControlSegmentWorkload", "RallyControlSegment",
        "PlayerRallyControlWorkload", "RallyControlTrace", "PlayerRallyEffort", "RallyEffortContext",
        "RallyStaminaOutcomeContext", "RallyEvent", "MatchRallyLog",
    ),
    "beta_engine.domain.matches.gameplans": (
        "PlayerGameplanRallyEffect", "PlayerRallyGameplanDecision", "RallyGameplanContext",
    ),
    "beta_engine.domain.matches.timeline": (
        "MatchTimelineEventBase", "RallyTimelineEvent", "BetweenRallyIntervalEvent", "GameBreakEvent",
        "ObjectiveDelayEvent", "MatchTimelineLog",
    ),
}

APPLIED: list[str] = []

# Arm Y only (BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY=1): the remaining non-frozen
# models found inside whole checkpoint events (census of the 57-revision HEAD).
# Their list/dict fields are additionally replaced by FrozenList/FrozenDict when
# a decoded history value is interned (frozen_containers.freeze_model).
DEEP_FROZEN_HISTORY_MODELS: dict[str, tuple[str, ...]] = {
    "beta_engine.domain.matches.models": (
        "MatchParticipantContext", "RetirementRule", "MatchContext", "SetResult", "MatchResult",
    ),
    "beta_engine.domain.players.models": ("HiddenCareerTraits", "Player"),
}


def enabled() -> bool:
    return os.environ.get(ENVIRONMENT_VARIABLE, "") == "1"


def apply() -> list[str]:
    """Mark the listed models frozen (idempotent). Returns the qualified names."""
    if APPLIED:
        return APPLIED
    models = dict(FROZEN_HISTORY_MODELS)
    if os.environ.get("BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY", "") == "1":
        models.update(DEEP_FROZEN_HISTORY_MODELS)
    for module_name, class_names in models.items():
        module = importlib.import_module(module_name)
        for name in class_names:
            cls = getattr(module, name)
            # model_config is per class (a copy of the parent's); subclasses are listed explicitly.
            cls.model_config["frozen"] = True
            # Drop memoized setattr handlers so no earlier assignment path bypasses the check.
            cls.__pydantic_setattr_handlers__ = {}
            APPLIED.append(f"{module_name}.{name}")
    return APPLIED
