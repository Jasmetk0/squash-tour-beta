"""Resolve Finals dependencies from the exact authenticated Saved component."""

from beta_engine.domain.finals import (
    WorldTourFinalsEffectiveParticipantState,
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsParticipantSelectionSnapshot,
    WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceSnapshot,
    WorldTourFinalsReplacementAuthority,
)
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    build_fax_finals_bracket_topology,
)
from beta_engine.domain.tournaments.format_authority import TournamentFormatAuthority
from beta_engine.infrastructure.db.models import (
    TournamentDrawInputAuthorityModel,
    TournamentEntryFieldVersionModel,
)
from beta_engine.infrastructure.db.tournament_draw_input_authority import (
    TournamentDrawInputAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_entry_field import TournamentEntryFieldStore


def validate_saved_fax_finals_draw_source(
    component, draw_row, draw_input, *, event, calendar_content_fingerprint
):
    """Reuse the ordinary Finals authority replay without consulting live rows."""
    build_fax_finals_bracket_topology(event)
    plan = event.event_level_overrides["fax_reference_finals"]
    season_index = draw_input.finals_target_season_index

    def season_rows(key):
        return [
            row for row in component.get(key, ())
            if row["target_season_index"] == season_index
        ]

    def one(rows, label, model):
        if len(rows) != 1:
            raise ValueError(f"Saved Finals Draw requires exactly one {label}")
        return model.model_validate_json(rows[0]["payload_json"])

    race = one(
        season_rows("finals_race_configurations"), "Race configuration",
        WorldTourFinalsRaceConfiguration,
    )
    frozen = one(
        season_rows("finals_race_snapshots"), "Race snapshot",
        WorldTourFinalsRaceSnapshot,
    )
    if frozen.fingerprint != draw_input.finals_race_snapshot_fingerprint:
        raise ValueError("Saved Finals Draw differs from its frozen Race")
    participant_config = one(
        season_rows("finals_participant_configurations"), "participant configuration",
        WorldTourFinalsParticipantSelectionConfiguration,
    )
    selection = one(
        season_rows("finals_participant_snapshots"), "participant snapshot",
        WorldTourFinalsParticipantSelectionSnapshot,
    )
    if (
        race.finals_event_id != event.event_id
        or participant_config.finals_event_id != event.event_id
        or selection.finals_event_id != event.event_id
        or race.calendar_content_fingerprint != calendar_content_fingerprint
        or participant_config.calendar_content_fingerprint != calendar_content_fingerprint
        or race.cutoff_week.week != plan.get("cutoff_week")
        or race.best_n != plan.get("race_best_n")
        or list(race.eligible_categories) != plan.get("eligible_categories")
        or list(participant_config.direct_entry_event_ids) != plan.get("direct_entry_event_ids")
        or selection.participant_capacity != event.main_draw_size
    ):
        raise ValueError("Saved Finals Race and field differ from the reviewed Calendar")

    format_authority = one(
        [row for row in component.get("format_authorities", ()) if row["event_id"] == event.event_id],
        "Tournament Format authority", TournamentFormatAuthority,
    )
    states = tuple(
        WorldTourFinalsEffectiveParticipantState.model_validate_json(row["payload_json"])
        for row in sorted(season_rows("finals_effective_states"), key=lambda row: row["sequence"])
        if row["finals_event_id"] == event.event_id
    )
    replacements = {
        row["vacancy_id"]: WorldTourFinalsReplacementAuthority.model_validate_json(row["payload_json"])
        for row in sorted(season_rows("finals_replacement_authorities"), key=lambda row: row["sequence"])
        if row["finals_event_id"] == event.event_id
    }
    if any(value.status != "accepted" for value in replacements.values()):
        raise ValueError("Saved Finals Draw has an unresolved participant replacement")

    effective = None
    if draw_input.source_kind == "finals_effective_participant_state":
        if not states or states[-1].fingerprint != draw_input.finals_effective_participant_state_fingerprint:
            raise ValueError("Saved Finals Draw does not reference the latest effective field")
        effective = states[-1]
        accepted_withdrawals = {item.withdrawn_player_id for item in replacements.values()}
        if set(effective.withdrawn_player_ids) != accepted_withdrawals or (
            accepted_withdrawals
            and not any(
                item.resulting_effective_state_fingerprint == effective.fingerprint
                for item in replacements.values()
            )
        ):
            raise ValueError("Saved Finals field lacks accepted replacement evidence")
    elif states and states[-1].withdrawn_player_ids:
        raise ValueError("Saved initial Finals Draw is stale after replacement")

    fields = TournamentEntryFieldStore.validate_rows(
        [
            TournamentEntryFieldVersionModel(**row)
            for row in component.get("entry_fields", ()) if row["event_id"] == event.event_id
        ],
        finals_selection=selection,
        finals_effective_states=states,
    )
    if not fields:
        raise ValueError("Saved Finals Draw requires its Entry Field history")
    TournamentDrawInputAuthorityStore.validate_row(
        TournamentDrawInputAuthorityModel(**draw_row), field=fields[-1],
        field_sequence=len(fields), finals_selection=selection,
        finals_effective_state=effective, format_authority=format_authority,
    )
    return frozen, participant_config, selection
