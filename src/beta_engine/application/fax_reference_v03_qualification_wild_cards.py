"""Reviewed FAX v0.3 initial Qualification admission and draw input adapter."""
from __future__ import annotations

from typing import Any

from beta_engine.application.fax_reference_v03_entry_plan import FAX_V03_DESIGN_FINGERPRINT
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority, TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField, TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.qualification_wild_card_authority import QualificationWildCardAuthority
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthority


def build_fax_v03_qualification_draw_input(
    *, design: dict[str, Any], ranking: TournamentRankingSnapshotAuthority,
    field: TournamentEntryField, field_sequence: int,
    main_wild_cards: TournamentWildCardAuthority,
    qualification_wild_cards: QualificationWildCardAuthority,
    command_id: str, draw_seed: int,
) -> TournamentDrawInputAuthority:
    """Bind the reviewed edition's exact admission capacities to shared Draw Input.

    Caller owns clock/eligibility and Saved adoption; no source is activated.
    """
    if canonical_hash(design) != FAX_V03_DESIGN_FINGERPRINT:
        raise ValueError("Unreviewed FAX v0.3 design fingerprint")
    row = next((r for r in design["editions"] if f"FAX-V03-{r['id']}" == field.event_id), None)
    if row is None:
        raise ValueError("Unknown ordinary FAX v0.3 edition")
    expected = TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=row["main_draw_size"],
        qualification_draw_size=row["qualification_draw_size"],
        qualifier_spots=row["qualifier_spots"],
        wild_card_slots=row["main_wild_cards"],
    )
    if (
        field.capacity != expected
        or expected.direct_main_slots != row["main_direct_slots"]
        or expected.bye_slots != row["main_byes"]
        or qualification_wild_cards.slot_count != row["qualification_wild_cards"]
        or len(qualification_wild_cards.direct_qualification_player_ids) != row["qualification_direct_slots"]
    ):
        raise ValueError("FAX v0.3 admission capacities differ from reviewed edition")
    return TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=field, field_sequence=field_sequence, command_id=command_id,
        draw_seed=draw_seed, main_seed_count=None, qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v13",
        wild_card_authority=main_wild_cards, qualification_wild_card_authority=qualification_wild_cards,
    )
