"""Native sporting-week substep, not the complete Official Week Transition.

Annual attribute exposure is 1/W; recovery and inactivity remain weekly units.
Health healing, lifecycle/intake, rankings and publication are separate unimplemented
transition steps. This bounded exhibition timeline must not unlock those consumers.
"""

from fractions import Fraction
import hashlib
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.attribute_catalog import ATTRIBUTE_TO_GROUP
from beta_engine.domain.players.sporting import PlayerDevelopmentPolicy, _roll
from beta_engine.domain.players.turn_pro import PlayerTurnProDecision
from beta_engine.domain.players.turn_pro_model import TurnProModelPolicy
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash


LogicalWeeklyRng = Literal["logical-week.v2", "sport-rng.v3"]


class CalendarAnnualDevelopmentPolicy(FrozenInput):
    policy_id: Literal["calendar-annual-development.provisional.v1"] = (
        "calendar-annual-development.provisional.v1"
    )
    # Existing provisional 18 bp/week at reference W61, expressed annually.
    annual_change_basis_points: int = Field(default=1098, ge=0, le=10000)
    annual_form_influence_basis_points: int = Field(default=244, ge=0)
    weekly_state_policy: PlayerDevelopmentPolicy = PlayerDevelopmentPolicy()
    provenance: str = "Provisional W-aware adapter; annual attribute exposure only; weekly recovery unchanged; not realism acceptance"


class CalendarSportingWeekAdvance(FrozenInput):
    schema_version: Literal["calendar_sporting_week_advance.v1", "calendar_sporting_week_advance.v2", "calendar_sporting_week_advance.v3", "calendar_sporting_week_advance.v4"] = (
        "calendar_sporting_week_advance.v1"
    )
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    command_id: str = Field(min_length=1, max_length=128)
    source_saved_head: str = Field(min_length=1)
    source_checkpoint_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    completed_week: RunWeekPosition
    target_week: RunWeekPosition
    seed: int
    operator_label: str = Field(min_length=1, max_length=160)
    audit_reason: str = Field(min_length=1, max_length=1000)
    request_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy: CalendarAnnualDevelopmentPolicy = CalendarAnnualDevelopmentPolicy()
    played_counts: tuple[tuple[str, int], ...]
    developed_players_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    recovered_players_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope: Literal["sporting_only_exhibition_timeline", "configured_tour_week_transition", "configured_tour_season_transition"] = (
        "sporting_only_exhibition_timeline"
    )

    turn_pro_model: TurnProModelPolicy | None = Field(default=None, exclude_if=lambda v: v is None)
    turn_pro_decisions: tuple[PlayerTurnProDecision, ...] = Field(default=(), exclude_if=lambda v: not v)

    source_lifecycle_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$", exclude_if=lambda v: v is None)
    target_lifecycle_fingerprint: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$", exclude_if=lambda v: v is None)
    retired_player_ids: tuple[str, ...] = Field(default=(), exclude_if=lambda v: not v)
    retired_without_turn_pro_player_ids: tuple[str, ...] = Field(default=(), exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def validate_advance(self):
        if (
            self.completed_week.calendar != self.target_week.calendar
            or self.target_week.ordinal != self.completed_week.ordinal + 1
        ):
            raise ValueError("Sporting advance must own consecutive Run-calendar weeks")
        season_crossing = (
            self.completed_week.week == self.completed_week.calendar.weeks_per_year
            and self.target_week.week == 1
            and self.target_week.season_index == self.completed_week.season_index + 1
        )
        if self.schema_version == "calendar_sporting_week_advance.v3":
            if not season_crossing or self.scope != "configured_tour_season_transition":
                raise ValueError("Native Season Transition v3 requires exactly W -> next Season Week 1")
        elif self.target_week.season_index != self.completed_week.season_index:
            raise ValueError("Historical sporting week versions cannot cross a season boundary")
        if self.schema_version.endswith(".v1") and (self.policy != CalendarAnnualDevelopmentPolicy()
                or self.scope != "sporting_only_exhibition_timeline"):
            raise ValueError("Unknown native annual development calibration")
        if self.schema_version.endswith(".v4"):
            if (self.scope != "sporting_only_exhibition_timeline" or self.turn_pro_model is None
                    or not self.turn_pro_model.uses_self_perception
                    or self.policy != CalendarAnnualDevelopmentPolicy()
                    or self.source_lifecycle_fingerprint is None or self.target_lifecycle_fingerprint is None):
                raise ValueError("Exhibition v4 requires its recorded Turn Pro model")
        elif (self.turn_pro_model is not None or self.turn_pro_decisions or self.source_lifecycle_fingerprint is not None
              or self.target_lifecycle_fingerprint is not None or self.retired_player_ids or self.retired_without_turn_pro_player_ids):
            raise ValueError("Historical sporting weeks cannot acquire new Turn Pro evidence")
        if self.schema_version.endswith(".v2") and self.scope != "configured_tour_week_transition":
            raise ValueError("Native v2 development belongs to an Official Week Transition")
        if tuple(p for p, _ in self.played_counts) != tuple(
            sorted({p for p, _ in self.played_counts})
        ) or any(type(n) is not int or n < 0 for _, n in self.played_counts):
            raise ValueError(
                "Sporting advance requires sorted unique nonnegative played counts"
            )
        command = {
            "command_id": self.command_id,
            "expected_saved_head": self.source_saved_head,
            "expected_checkpoint_fingerprint": self.source_checkpoint_fingerprint,
            "seed": self.seed,
            "operator_label": self.operator_label,
            "audit_reason": self.audit_reason,
        }
        if self.request_fingerprint != canonical_hash(
            {"run_id": self.run_id, "branch_id": self.branch_id, "command": command}
        ):
            raise ValueError("Sporting advance command fingerprint mismatch")
        return self

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def records_fingerprint(players):
    # Inside a replay scope the same hash is composed from each exact record's
    # canonical encoding shared by value (see domain.canonical_records).
    from beta_engine.domain.canonical_records import records_hash

    composed = records_hash(players)
    if composed is not None:
        return composed
    return canonical_hash([p.model_dump(mode="json") for p in players])


def age_in_run_years(profile, week):
    position = week.calendar_position
    width = week.calendar.weeks_per_year
    return Fraction(
        (position.calendar_year - profile.birth_year) * width
        + position.year_week
        - profile.birth_year_week,
        width,
    )


def played_counts(checkpoint, knockout):
    counts = {p.player_id: 0 for p in checkpoint.players}
    from beta_engine.domain.players.fax_sporting_root import FaxSportingRoot, NativeSportingRoot

    if checkpoint.week.ordinal == 0 and not isinstance(
        getattr(checkpoint, "competition_root", None), (FaxSportingRoot, NativeSportingRoot)
    ):
        for match in knockout.matches:
            for pid in (match.result.player_a_id, match.result.player_b_id):
                counts[pid] += 1
    for match in checkpoint.played_continuations:
        if match.week.ordinal == checkpoint.week.ordinal:
            for pid in (match.result.player_a_id, match.result.player_b_id):
                counts[pid] += 1
    return tuple(sorted(counts.items()))


# Physical/Move attributes use the physical decline age (KeyError for an
# unknown name, exactly as the per-attribute catalog lookup it replaces).
_USES_PHYSICAL_DECLINE = {
    name: group in {"Physical", "Move"} for name, group in ATTRIBUTE_TO_GROUP.items()
}
_ATTR_NAME_BYTES = {name: name.encode() for name in ATTRIBUTE_TO_GROUP}
_DEFAULT_ROLL = _roll


def develop_and_recover(checkpoint, world, *, completed_week, seed, policy, counts, official=False, weekly_rng: LogicalWeeklyRng | None = None):
    """Two pure stages consuming only end-of-completed-week facts.

    Per player, the age comparisons and the rate split are evaluated once, not
    once per attribute. Each roll is a stateless hash of its own identity, so
    a roll whose value cannot change the attribute (no direction, or no
    fractional remainder) is not computed; every other roll is the same hash.
    """
    if completed_week.ordinal != checkpoint.week.ordinal:
        raise ValueError("Development cannot use a future or skipped week")
    profiles = {p.player_id: p for p in world.players}
    if set(profiles) != {p.player_id for p in checkpoint.players} or tuple(
        p for p, _ in counts
    ) != tuple(p.player_id for p in checkpoint.players):
        raise ValueError("Sporting development population/counts mismatch")
    old = policy.weekly_state_policy
    width = completed_week.calendar.weeks_per_year
    if weekly_rng is None:
        source = checkpoint.fingerprint
    elif weekly_rng in ("logical-week.v2", "sport-rng.v3"):
        clock = completed_week.calendar
        source = canonical_hash([
            weekly_rng, clock.start_year, clock.weeks_per_year,
            clock.season_start_year_week, completed_week.season_index,
            completed_week.week, policy.model_dump(mode="json"), seed,
            *([world.sport_rng.seed] if weekly_rng == "sport-rng.v3" else []),
        ])
    else:
        raise ValueError("Unknown weekly development RNG version")
    developed, recovered = [], []
    count_by_id = dict(counts)
    modulus = 10000 * width
    use_fast_roll = _roll is _DEFAULT_ROLL
    blake2b = hashlib.blake2b
    from_bytes = int.from_bytes
    uses_phys = _USES_PHYSICAL_DECLINE
    attr_bytes = _ATTR_NAME_BYTES
    policy_prefix = f"{policy.policy_id}|{source}|{seed}|" if weekly_rng is None else None
    for player in checkpoint.players:
        age = age_in_run_years(profiles[player.player_id], completed_week)
        if official and age >= world.lifecycle_policy.automatic_retirement_age:
            developed.append(player)
            recovered.append(player)
            continue
        age -= old.timing_shift(player.development_timing)
        # A yearly rate divided by W, without float rounding or a universal 61-week clock.
        threshold = max(
            0,
            policy.annual_change_basis_points
            + (player.current_form - player.long_term_form_norm)
            * policy.annual_form_influence_basis_points,
        )
        whole, remainder = divmod(threshold, modulus)
        grows = age <= old.growth_end_age and player.ovr < player.potential_ovr
        dir_phys = 1 if grows else (-1 if age >= old.physical_decline_age else 0)
        dir_other = 1 if grows else (-1 if age >= old.other_decline_age else 0)
        if dir_phys or dir_other:
            prefix_str = None
            base_h = None
            if remainder:
                prefix_str = (
                    f"{policy_prefix}{player.player_id}"
                    if policy_prefix is not None
                    else canonical_hash([source, player.player_id])
                )
                if use_fast_roll:
                    base_h = blake2b(f"{prefix_str}|".encode(), digest_size=8)
            attrs = []
            changed = False
            for name, value in player.attributes:
                direction = dir_phys if uses_phys[name] else dir_other
                if direction and remainder:
                    if base_h is not None:
                        h = base_h.copy()
                        h.update(attr_bytes[name])
                        roll_val = from_bytes(h.digest(), "big") % modulus
                    else:
                        roll_val = _roll(prefix_str, name, modulus=modulus)
                    step = whole + (1 if roll_val < remainder else 0)
                else:
                    step = whole
                new_val = value + direction * step
                if new_val > 200:
                    new_val = 200
                elif new_val < 0:
                    new_val = 0
                if new_val != value:
                    changed = True
                attrs.append((name, new_val))
            developed_player = player.model_copy(update={"attributes": tuple(attrs)}) if changed else player
        else:
            developed_player = player
        developed.append(developed_player)
        difference = player.long_term_form_norm - player.current_form
        regression = (abs(difference) // old.form_regression_divisor) * (
            1 if difference > 0 else -1
        )
        if not regression and difference:
            regression = 1 if difference > 0 else -1
        new_form = player.current_form + regression
        new_sharp = max(
            0,
            player.match_sharpness
            - (old.inactive_sharpness_decay if count_by_id[player.player_id] == 0 else 0),
        )
        new_fatigue = max(0, player.long_term_fatigue - old.fatigue_recovery)
        if (
            new_form == developed_player.current_form
            and new_sharp == developed_player.match_sharpness
            and new_fatigue == developed_player.long_term_fatigue
        ):
            recovered.append(developed_player)
        else:
            recovered.append(
                developed_player.model_copy(
                    update={
                        "current_form": new_form,
                        "match_sharpness": new_sharp,
                        "long_term_fatigue": new_fatigue,
                    }
                )
            )
    return tuple(developed), tuple(recovered)


def append_sporting_week(checkpoint, world, knockout, event):
    from beta_engine.domain.players.calendar_sporting_checkpoint import (
        CalendarSportingCheckpoint,
    )

    previous = (
        checkpoint.week.calendar
        if checkpoint.week_events or not checkpoint.continuations
        else checkpoint.continuations[-1].week.calendar
    )
    clock = event.completed_week.calendar
    if (
        (event.run_id, event.branch_id) != (checkpoint.run_id, checkpoint.branch_id)
        or event.source_checkpoint_fingerprint != checkpoint.fingerprint
        or event.completed_week.ordinal != checkpoint.week.ordinal
        or (
            previous.weeks_per_year,
            previous.season_start_year_week,
            previous.start_year,
        )
        != (clock.weeks_per_year, clock.season_start_year_week, clock.start_year)
        or previous.season_count > clock.season_count
        or event.command_id
        in {
            knockout.command_id,
            *(e.command_id for e in checkpoint.played_continuations),
            *(e.command_id for e in checkpoint.weekly_advances),
            *(e.command_id for e in checkpoint.tournaments),
            *(e.command_id for e in checkpoint.closures),
        }
        or event.played_counts != played_counts(checkpoint, knockout)
    ):
        raise ValueError(
            "Sporting week predecessor, history, identity, calendar or played counts mismatch"
        )
    if event.schema_version == "calendar_sporting_week_advance.v4":
        from beta_engine.domain.players.calendar_exhibition_turn_pro import exhibition_turn_pro_impact
        if not world.lifecycle_policy.requires_turn_pro or world.initial_turn_pro.schema_version != "initial_turn_pro.v2":
            raise ValueError("Exhibition v4 requires the recorded own-perception opening policy")
        expected = exhibition_turn_pro_impact(
            world, checkpoint, model=event.turn_pro_model, seed=event.seed, target=event.target_week,
        )
        if any(getattr(event, key) != value for key, value in expected.items()):
            raise ValueError("Exhibition Turn Pro decisions differ from completed-week replay")
    developed, recovered = develop_and_recover(
        checkpoint,
        world,
        completed_week=event.completed_week,
        seed=event.seed,
        policy=event.policy,
        counts=event.played_counts,
        official=event.schema_version in {'calendar_sporting_week_advance.v2', 'calendar_sporting_week_advance.v3'},
    )
    if (records_fingerprint(developed), records_fingerprint(recovered)) != (
        event.developed_players_fingerprint,
        event.recovered_players_fingerprint,
    ):
        raise ValueError("Sporting week does not rebuild from actual terminal players")
    return CalendarSportingCheckpoint.model_validate_json(
        checkpoint.model_copy(
            update={
                "schema_version": (
                    "calendar_sporting_checkpoint.v10"
                    if (event.schema_version == "calendar_sporting_week_advance.v3"
                        or checkpoint.schema_version == "calendar_sporting_checkpoint.v10")
                    else "calendar_sporting_checkpoint.v9"
                    if checkpoint.schema_version == "calendar_sporting_checkpoint.v9"
                    else
                    "calendar_sporting_checkpoint.v8"
                    if checkpoint.schema_version == "calendar_sporting_checkpoint.v8"
                    else "calendar_sporting_checkpoint.v7"
                    if checkpoint.schema_version == "calendar_sporting_checkpoint.v7"
                    else "calendar_sporting_checkpoint.v6"
                    if checkpoint.schema_version == "calendar_sporting_checkpoint.v6"
                    else "calendar_sporting_checkpoint.v5"
                    if checkpoint.schema_version == "calendar_sporting_checkpoint.v5"
                    else "calendar_sporting_checkpoint.v4"
                    if checkpoint.schema_version == "calendar_sporting_checkpoint.v4"
                    else "calendar_sporting_checkpoint.v3"
                ),
                "phase": "sporting_week_active",
                "week": event.target_week,
                "players": recovered,
                "annual_development_applied": True,
                "week_events": checkpoint.week_events + (event,),
            }
        ).model_dump_json()
    )
