"""Private, incomplete planning input; never a scheduled sporting authority."""

from typing import Literal

from pydantic import Field, field_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import TECHNICAL_ID_PATTERN
from beta_engine.domain.tournaments.configured_qmain import (
    ConfiguredQMainGeometry,
    PaddedConfiguredQMainGeometry,
    configured_ranked_publication_week,
)
from beta_engine.domain.tournaments.models import (
    PRIZE_MONEY_STAGE_ORDER,
    _validate_prize_money_configuration,
)

DRAFT_ID = r"^synthetic-[a-z0-9][a-z0-9-]{0,62}$"
Operation = Literal["schedule", "announce", "entries", "draw", "simulate"]
OPERATIONS: tuple[Operation, ...] = ("schedule", "announce", "entries", "draw", "simulate")
ACTIVE_OPERATIONS: tuple[Operation, ...] = ("schedule", "entries", "draw", "simulate")
Classification = Literal["invalid", "required_parameter", "unresolved_dependency", "optional_unknown"]


class EditionDraft(FrozenInput):
    """Bounded same-week configured Q/Main editor, with no inherited package defaults."""

    edition_id: str = Field(pattern=DRAFT_ID)
    name: str = Field(min_length=1, max_length=160)
    ranking_status: Literal["ranked", "unranked"] = "ranked"
    week: RunWeekPosition | None = None
    announcement_week: RunWeekPosition | None = None
    geometry: ConfiguredQMainGeometry | PaddedConfiguredQMainGeometry | None = None
    seed: int | None = Field(default=None, ge=0, le=2**63 - 1)
    qualification_slots: tuple[int, ...] | None = Field(default=None, max_length=4)
    main_slots: tuple[int, ...] | None = Field(default=None, max_length=4)
    point_table: dict[str, int | None] = Field(default_factory=dict, max_length=12)
    prize_money_currency: str | None = Field(default=None, max_length=3)
    prize_money_table: dict[str, int | None] = Field(default_factory=dict, max_length=16)
    source_package_id: str | None = Field(default=None, pattern=TECHNICAL_ID_PATTERN)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Provide the Edition Draft display name")
        return value


class EditionFinding(FrozenInput):
    code: str
    field: str
    classification: Classification
    severity: Literal["critical", "information"]
    blocks: tuple[Operation, ...]
    reason: str
    repair: str


def edition_findings(draft: EditionDraft, *, current_week: RunWeekPosition) -> tuple[EditionFinding, ...]:
    """Derive original findings; acknowledgement cannot erase or satisfy any of them.

    Findings are scoped to this Edition only. A complete Draft cannot grant
    sporting authority; a separate command must bind an exact reviewed Package.
    """
    findings: list[EditionFinding] = []

    def add(code, field, classification, blocks, reason, repair):
        findings.append(EditionFinding(
            code=code, field=field, classification=classification, blocks=blocks,
            severity="critical" if blocks else "information", reason=reason, repair=repair,
        ))

    for field in ("week", "announcement_week", "geometry", "seed", "qualification_slots", "main_slots"):
        value = getattr(draft, field)
        if value is None:
            blocks = {
                "seed": ("draw", "simulate"),
                "qualification_slots": ACTIVE_OPERATIONS,
                "main_slots": ACTIVE_OPERATIONS,
            }.get(field, OPERATIONS)
            reason = {
                "week": "The proposed playing week establishes the calendar position and ranking publication.",
                "announcement_week": "The first public week needs a full lead week before play.",
                "geometry": "The format defines the participant limits, round count and reachable ranking stages.",
                "seed": "An explicit seed is needed to reproduce the draw and simulation.",
                "qualification_slots": "Qualification needs a slot for each reachable round.",
                "main_slots": "Main needs a slot for each reachable round after qualification.",
            }[field]
            add("missing-" + field, field, "required_parameter", blocks, reason,
                "Set the field in this Edition Draft before the affected operation is reviewed.")
        if field in ("week", "announcement_week") and value is not None and value.calendar != current_week.calendar:
            add("foreign-run-clock-" + field, field, "invalid", OPERATIONS,
                "The proposed date belongs to a different calendar.",
                "Use the authoritative Run calendar and season/week coordinates.")

    week, announcement = draft.week, draft.announcement_week
    if (
        week is not None and announcement is not None and week.calendar == announcement.calendar == current_week.calendar
        and (announcement.ordinal <= current_week.ordinal or announcement.season_index != week.season_index
             or not 1 < announcement.week < week.week)
    ):
        add("invalid-announcement-order", "announcement_week", "invalid", OPERATIONS,
            "The supported same-week Q/Main proposal needs a future announcement in its play season before play.",
            "Move the first announcement and play to valid future Run weeks.")
    if week is not None and week.calendar == current_week.calendar and draft.ranking_status == "ranked":
        try:
            configured_ranked_publication_week(week)
        except ValueError as exc:
            add("invalid-ranking-publication", "week", "invalid", OPERATIONS,
                str(exc), "Choose a supported play week with a following ranking publication week.")

    for field, stage in (("qualification_slots", "qualification"), ("main_slots", "main")):
        slots = getattr(draft, field)
        if slots is None:
            continue
        required_rounds = getattr(draft.geometry, stage + "_rounds") if draft.geometry else None
        if (
            not slots or slots[0] <= 0
            or any(a >= b for a, b in zip(slots, slots[1:]))
            or (required_rounds is not None and len(slots) != required_rounds)
        ):
            add("invalid-" + field, field, "invalid", ACTIVE_OPERATIONS,
                "This stage must place every round in strictly increasing positive slots.",
                "Correct the slot order and use the exact round count for this geometry.")
    if draft.qualification_slots and draft.main_slots and max(draft.qualification_slots) >= min(draft.main_slots):
        add("invalid-round-slots", "main_slots", "invalid", ACTIVE_OPERATIONS,
            "The Qualification and Main slot ranges overlap or appear out of order.",
            "Put every Main round after the last Qualification round.")

    points, shape = draft.point_table, draft.geometry
    if draft.ranking_status == "unranked":
        if points:
            add("unranked-points", "point_table", "invalid", OPERATIONS,
                "An Unranked Edition cannot award ranking points.", "Remove its ranking point inputs.")
    else:
        required = (*shape.main_points_stages, *shape.qualification_points_stages) if shape else ()
        for stage in required:
            if stage not in points or points[stage] is None:
                add("missing-points-" + stage, "point_table." + stage, "required_parameter", OPERATIONS,
                    f"A Ranked Edition needs explicit points for {stage}.",
                    "Enter the approved value for this stage; zero is distinct from unknown.")
        for stage, amount in sorted(points.items()):
            if (shape is not None and stage not in required) or (amount is not None and amount < 0):
                add("invalid-points-" + stage, "point_table." + stage, "invalid", OPERATIONS,
                    "Points must be non-negative and apply to reachable stages in the chosen geometry.",
                    "Correct the named stage or remove it if the geometry does not reach it.")
        if shape is not None:
            pairs = (*zip(shape.main_points_stages, shape.main_points_stages[1:]),
                     (shape.qualification_points_stages[0], shape.qualification_points_stages[1]))
            if any(points.get(a) is not None and points.get(b) is not None and points[a] < points[b] for a, b in pairs):
                add("invalid-point-order", "point_table", "invalid", OPERATIONS,
                    "The review cannot reproduce the sealed Q/Main ranking order.",
                    "Correct the descending Main awards and Qualification winner/final awards.")

    try:
        _validate_prize_money_configuration(table=draft.prize_money_table, currency=draft.prize_money_currency)
    except ValueError as exc:
        field = "prize_money_currency" if "prize_money_currency" in str(exc) else "prize_money_table"
        add("invalid-prize-money", field, "invalid", ("schedule", "announce"),
            str(exc), "Correct or clear the optional money inputs; never substitute an unknown payout with zero.")
    if (
        shape is None
        or any(draft.prize_money_table.get(stage) is None for stage in (
            *shape.main_points_stages, *shape.qualification_points_stages,
        ) if stage in PRIZE_MONEY_STAGE_ORDER)
    ):
        add("optional-prize-money-unknown", "prize_money_table", "optional_unknown", (),
            "Unspecified prize-money payouts remain Unknown; they do not block sport.",
            "Leave unknown payouts blank or supply their separately reviewed values.")

    add("unadmitted-draft", "source_package_id", "unresolved_dependency", OPERATIONS,
        "An internal Draft is not an admitted immutable source, even if all planning fields are filled.",
        "Use the separate reviewed Package workflow when available; this Draft cannot schedule or publish itself.")
    return tuple(findings)
