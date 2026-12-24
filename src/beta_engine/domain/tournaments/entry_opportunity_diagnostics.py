"""Read-only evidence of an ordinary tournament's initial Entry opportunity.

A frozen field establishes who crossed the ranking cut after upstream eligibility
and commitment filters. The initial Draw Input establishes who actually received
a place, including both WC lanes. Neither establishes that a match was played,
nor why a player absent from the field did not enter.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.rankings.official import FrozenInput, OfficialRankingSnapshot
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.domain.tournaments.entry_field import TournamentEntryField


RankingCut = Literal["direct_main", "qualification", "below_qualification_cut", "outside_field"]
InitialDrawPlace = Literal["direct_main", "main_wc", "qualification", "qualification_wc", "not_selected"]


class EntryOpportunityRow(FrozenInput):
    player_id: str = Field(min_length=1)
    rank: int | None = Field(ge=1)
    points: int | None = Field(ge=0)
    ranking_cut: RankingCut
    initial_draw_place: InitialDrawPlace


class InitialEntryOpportunityReport(FrozenInput):
    """Diagnostic projection only, never a new sporting authority or policy."""

    schema_version: Literal["initial_entry_opportunity_report.v1"] = "initial_entry_opportunity_report.v1"
    run_id: str
    branch_id: str
    event_id: str
    ranking_snapshot_fingerprint: str
    entry_field_fingerprint: str
    initial_draw_input_fingerprint: str
    rows: tuple[EntryOpportunityRow, ...]


def initial_entry_opportunity_report(
    *,
    ranking: OfficialRankingSnapshot | CalendarOfficialRankingSnapshot,
    field: TournamentEntryField,
    draw_input: TournamentDrawInputAuthority,
) -> InitialEntryOpportunityReport:
    """Project exact already-resolved inputs; authenticate their linkage.

    The caller must supply owned, authenticated history, not recompute the
    field with the current player's eligibility or a later ranking. This pure
    helper verifies that the field, ranking and initial draw are linked; it
    does not itself authenticate a Saved Revision or any signed receipt.

    All ranked players and all identities evidenced in the field/draw are
    included. An unclassified player absent from both is not evidenced.
    `outside_field` never means ineligible, declined or failed to apply.
    `not_selected` never proves that no later replacement or match occurred.
    """
    if (
        field.mode != "initial"
        or field.source_kind != "ranking_applications"
        or draw_input.source_kind != "ranking_snapshot"
        or draw_input.field_sequence != 1
        or draw_input.post_draw_wild_card_repair_fingerprints
        or draw_input.replacement_source_authority_fingerprints
        or draw_input.lucky_loser_player_ids
        or draw_input.lucky_loser_placeholder_ids
        or draw_input.late_bye_count
        or draw_input.released_wild_card_slot_ordinals
        or draw_input.released_qualifier_placeholder_ids
        or draw_input.main_seed_vacancy_numbers
        or draw_input.qualification_seed_vacancy_numbers
        or field.withdrawn_player_ids
        or draw_input.withdrawn_player_ids
    ):
        raise ValueError("Entry opportunity requires the ordinary initial field and draw")
    if (
        (ranking.run_id, ranking.branch_id) != (field.run_id, field.branch_id)
        or (draw_input.run_id, draw_input.branch_id, draw_input.event_id)
        != (field.run_id, field.branch_id, field.event_id)
        or field.ranking_snapshot_fingerprint != ranking.fingerprint
        or draw_input.ranking_snapshot_fingerprint != field.ranking_snapshot_fingerprint
        or draw_input.tournament_ranking_authority_fingerprint
        != field.tournament_ranking_authority_fingerprint
        or draw_input.entry_field_fingerprint != field.fingerprint
        or draw_input.capacity != field.capacity
        or draw_input.direct_main_player_ids != field.direct_main_player_ids
    ):
        raise ValueError("Entry opportunity sources do not describe the same frozen field")

    ranking_by_player = {row.player_id: row for row in ranking.rows}
    cuts: dict[str, RankingCut] = {pid: "direct_main" for pid in field.direct_main_player_ids}
    cuts.update({pid: "qualification" for pid in field.qualification_player_ids})
    cuts.update({pid: "below_qualification_cut" for pid in field.below_qualification_cut_player_ids})
    places: dict[str, InitialDrawPlace] = {
        pid: "direct_main" for pid in draw_input.direct_main_player_ids
    }
    places.update({pid: "main_wc" for pid in draw_input.wild_card_player_ids})
    places.update({pid: "qualification" for pid in draw_input.qualification_player_ids})
    places.update({pid: "qualification_wc" for pid in draw_input.qualification_wild_card_player_ids})

    return InitialEntryOpportunityReport(
        run_id=field.run_id,
        branch_id=field.branch_id,
        event_id=field.event_id,
        ranking_snapshot_fingerprint=ranking.fingerprint,
        entry_field_fingerprint=field.fingerprint,
        initial_draw_input_fingerprint=draw_input.fingerprint,
        rows=tuple(
            EntryOpportunityRow(
                player_id=pid,
                rank=ranking_by_player[pid].rank if pid in ranking_by_player else None,
                points=ranking_by_player[pid].points if pid in ranking_by_player else None,
                ranking_cut=cuts.get(pid, "outside_field"),
                initial_draw_place=places.get(pid, "not_selected"),
            )
            for pid in sorted(ranking_by_player.keys() | cuts.keys() | places.keys())
        ),
    )
