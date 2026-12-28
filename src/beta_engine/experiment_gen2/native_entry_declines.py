"""Explicit synthetic player choices for live Entry. No automatic venue selection."""
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash


class MainCloseDeclines(FrozenInput):
    """An edition-local decision at its last Main slot, with no Q re-entry."""

    schema_version: Literal["synthetic_main_close_declines.v1"]
    player_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_players(self):
        if self.player_ids != tuple(sorted(set(self.player_ids))):
            raise ValueError("MAIN_DECLINES_CANONICAL_PLAYERS")
        if any(not pid or pid.strip() != pid for pid in self.player_ids):
            raise ValueError("MAIN_DECLINES_CANONICAL_PLAYERS")
        return self


def declares_entry_choices(document):
    """Also check a source that declares choices but lost them during compilation."""
    selection = document.provenance.get("synthetic_ordinary_input")
    editions = selection.get("editions") if isinstance(selection, dict) else None
    if not isinstance(editions, (list, tuple)):
        return False
    for row in editions:
        profile = row.get("profile") if isinstance(row, dict) else None
        if isinstance(profile, dict) and any(
            profile.get(key) is not None for key in ("main_close_declines", "joint_entry", "qualification_fill_policy")
        ):
            return True
    return False


def validate_decline_roster(editions, world):
    named = set()
    for spec in editions:
        if plan := getattr(spec, "main_close_declines", None):
            named.update(plan.player_ids)
    if named and not named.issubset(p.player_id for p in world.players):
        raise ValueError("MAIN_DECLINES_UNKNOWN_PLAYER")


def _due(active, position):
    for spec, _ in active:
        plan = getattr(spec, "main_close_declines", None)
        if plan is None:
            continue
        close = (spec.dates()["main_close"].ordinal, spec.decision_slots_per_week)
        if position >= close:
            yield spec.edition_id, close, frozenset(plan.player_ids)


def apply_declines(active, frozen, choices):
    """Keep the complete eligible menu and normal resolver, including its locks.

    At later slots only suppress a new application. In particular a lock that
    prevented withdrawal at Main close must not turn into a late withdrawal.
    """
    due = {eid: (close, ids) for eid, close, ids in _due(active, frozen.position)}
    if not due:
        return choices
    retained = {a.key for a in frozen.applications if a.status != "withdrawn"}

    return tuple(_apply_choice(choice, due, frozen.position, retained) for choice in choices)


def _apply_choice(choice, due, position, retained):
    plan = due.get(choice.edition_id)
    if plan is None:
        return choice
    close, declined = plan
    if choice.player_id not in declined:
        return choice
    if position > close and choice.key in retained:
        return choice
    evidence = canonical_hash(["synthetic_main_close_declines.v1", choice.key,
                               close, position, choice.evidence])
    return choice.model_copy(update={"interested": False, "evidence": evidence})
