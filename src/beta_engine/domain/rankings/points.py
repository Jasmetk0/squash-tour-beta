"""Pure validation and stage mapping for authored ranking point tables."""

from typing import Any

LEGACY_POINT_STAGE_KEYS = {
    "winner": "champion",
    "semifinalist": "semifinal",
    "quarterfinalist": "quarterfinal",
}

CANONICAL_RANKING_POINT_STAGES = frozenset({
    "champion", "finalist", "semifinal", "quarterfinal",
    "round_of_16", "round_of_32", "round_of_64", "round_of_128",
    "qualification_winner", "qualification_final",
    "qualification_semifinal", "qualification_round",
})


def is_valid_ranking_point(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def normalize_ranking_points_table(values: dict[str, Any]) -> dict[str, int]:
    """Validate authored points and normalize legacy names at an input boundary."""
    normalized: dict[str, int] = {}
    for raw_key, value in values.items():
        key = LEGACY_POINT_STAGE_KEYS.get(str(raw_key), str(raw_key))
        if key not in CANONICAL_RANKING_POINT_STAGES:
            raise ValueError(f"unknown ranking point stage '{raw_key}'")
        if key in normalized:
            raise ValueError(f"ranking point stage '{key}' was authored more than once")
        if not is_valid_ranking_point(value):
            raise ValueError(f"ranking point '{key}' must be an integer greater than or equal to zero")
        normalized[key] = value
    return normalized


def knockout_loss_point_stage(*, draw_type: str, round_number: int, final_round: int) -> str:
    """Canonical loss stage measured against the physical bracket final."""
    distance = final_round - round_number
    if draw_type == "qualification":
        if distance == 0:
            return "qualification_final"
        if distance == 1:
            return "qualification_semifinal"
        return "qualification_round"
    mapping = {
        0: "finalist",
        1: "semifinal",
        2: "quarterfinal",
        3: "round_of_16",
        4: "round_of_32",
        5: "round_of_64",
        6: "round_of_128",
    }
    return mapping.get(distance, "main_draw_participant")


# Persisted opt-in on a Calendar Edition; never inferred from field size.
POINTS_GEOMETRY_OVERRIDE_KEY = "ranking_points_geometry"
CLASSIC_SECTION_POINTS_GEOMETRY_V1 = "classic_equal_qualification_sections.v1"


def classic_section_point_stages(
    *, main_entrants: int, qualification_entrants: int, qualifier_spots: int,
    main_wild_cards: int, main_byes: int,
) -> tuple[str, ...]:
    """Required ranking awards for one classic Main and equal Q feeder sections.

    Only explicitly versioned Edition inputs may select this rule. Count
    physical bracket rounds, including padded Main/Q BYEs, not the aggregate QD.
    The existing loss-stage mapping is authoritative; this function creates no
    award values, feeder identities, seeded draw, or sporting outcome.
    """
    if any(type(n) is not int for n in (
        main_entrants, qualification_entrants, qualifier_spots,
        main_wild_cards, main_byes,
    )):
        raise ValueError("Classic section point geometry requires integer capacities")
    if not 2 <= main_entrants <= 128:
        raise ValueError("Classic section point geometry requires 2..128 Main entrants")
    capacity = 1 << (main_entrants - 1).bit_length()
    if main_byes != capacity - main_entrants:
        raise ValueError("Classic section point geometry requires exact Main BYEs")
    if (
        qualifier_spots < 1 or main_wild_cards < 0
        or qualifier_spots + main_wild_cards > main_entrants
    ):
        raise ValueError("Classic section point geometry requires valid Main Q/WC places")
    if qualification_entrants < 2 or qualification_entrants % qualifier_spots:
        raise ValueError("Classic section point geometry requires equal Q sections")
    entrants_per_section = qualification_entrants // qualifier_spots
    if not 2 <= entrants_per_section <= 128:
        raise ValueError("Classic section point geometry requires 2..128 entrants per Q section")
    main_rounds = (capacity - 1).bit_length()
    qualification_rounds = (entrants_per_section - 1).bit_length()
    return tuple(dict.fromkeys((
        "champion",
        *(knockout_loss_point_stage(
            draw_type="main", round_number=n, final_round=main_rounds,
        ) for n in range(main_rounds, 0, -1)),
        "qualification_winner",
        *(knockout_loss_point_stage(
            draw_type="qualification", round_number=n, final_round=qualification_rounds,
        ) for n in range(qualification_rounds, 0, -1)),
    )))
