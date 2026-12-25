"""Explicit adoption of one immutable source Draw into the existing native ledger."""

import json

from pydantic import Field

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    CalendarTourEdition,
)
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.tournaments.prestart_entry import canonical_announcement_week
from beta_engine.domain.tournaments.configured_qmain import CONFIGURED_BINDINGS, saved_result_validity
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    NativeCanonicalRoundSchedule,
    saved_ranked_point_table,
    validate_ranked_publication_week,
)


class SavedDrawAdoptionInput(FrozenInput):
    season: str = Field(min_length=1)
    event_id: str = Field(min_length=3)
    source_plan_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    schedule: NativeCanonicalRoundSchedule


def require_professional_saved_draw(authority, state, lifecycle):
    """Master v87: every Saved Draw participant must already have turned pro.

    Turn Pro is what allows a player to play the Run association's tournaments,
    Ranked or not. The adoption is the native Tour's consumption of the Saved
    applications and wild cards, so each participant must be a professional in
    the current lifecycle at the adoption week, which precedes announcement and
    play. The Saved Draw, seeding or a wild card never makes anyone a pro.
    """
    from beta_engine.domain.players.turn_pro import is_professional_at

    _require_current_lifecycle(state, lifecycle)
    if not lifecycle.policy.requires_turn_pro:
        raise ValueError("Professional Saved Draw check requires the v87 lifecycle policy")
    not_pro = sorted(
        pid for pid in _saved_draw_entrants(authority)
        if not is_professional_at(lifecycle, pid, state.week)
    )
    if not_pro:
        shown = ", ".join(not_pro[:5]) + (", ..." if len(not_pro) > 5 else "")
        raise ValueError(
            f"Master v87: {len(not_pro)} Saved Draw participant(s) have not turned pro "
            f"({shown}); only professionals may enter association tournaments"
        )


def _saved_draw_entrants(authority):
    source = authority.canonical_binding.draw_input
    return {
        *source.direct_main_player_ids,
        *source.wild_card_player_ids,
        *source.qualification_player_ids,
    }


def _require_current_lifecycle(state, lifecycle):
    if lifecycle is None or (
        lifecycle.run_id,
        lifecycle.branch_id,
        lifecycle.week.ordinal,
        lifecycle.fingerprint,
    ) != (
        state.run_id, state.branch_id, state.week.ordinal, state.lifecycle_fingerprint,
    ):
        raise ValueError("Saved Draw requires the current owned Tour lifecycle")


def require_ranked_draw_tour_entry(authority, state, lifecycle):
    """The adopted Draw is sporting evidence, not native first-Entry authority."""
    if lifecycle is None or (
        lifecycle.run_id,
        lifecycle.branch_id,
        lifecycle.week.ordinal,
        lifecycle.fingerprint,
    ) != (
        state.run_id, state.branch_id, state.week.ordinal, state.lifecycle_fingerprint,
    ):
        raise ValueError("Ranked Saved Draw requires the current owned Tour lifecycle")
    source = authority.canonical_binding.draw_input
    entrants = {
        *source.direct_main_player_ids,
        *source.wild_card_player_ids,
        *source.qualification_player_ids,
    }
    entered = {
        p.player_id
        for p in lifecycle.players
        if getattr(p, "tour_entry_week", None) is not None
    }
    if missing := entrants - entered:
        raise ValueError(
            f"Ranked Saved Draw requires prior native Tour Entry for {len(missing)} "
            "participant(s); the Saved Draw cannot establish first Entry"
        )


def _announced_finals(state, cp, plan, notice, week):
    """Only take up a Saved Main-only field one full week after its signed public event."""
    from beta_engine.application.fax_finals_receipt import receipt
    from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID
    from beta_engine.domain.run_packages import canonical_hash

    source = plan.source
    if (source.schema_version != "fax_reference_player_draw.v2" or source.source_event.event_id != FINALS_ID
            or getattr(getattr(cp, "competition_root", None), "schema_version", None) != "fax_sporting_root.v1"
            or cp.competition_root.package_fingerprint != source.run_package_state_fingerprint
            or not state.opening_finals_race or state.slot_cursor or cp.week != week or state.week != week
            or (week.season_index, week.week) != (0, 61) or notice.ordinal + 1 != week.ordinal):
        return False
    records = [t for t in state.transitions if t.target_week == notice]
    if len(records) != 1:
        return False
    try:
        row = receipt(state)
    except ValueError:
        return False
    if row is None:
        return False
    transition = records[0]
    public = transition.public_event
    event = source.source_event
    entry = row.result["entry"]
    return (
        public.get("kind") == "week_transition_completed"
        and public.get("announced_edition_ids", []).count(FINALS_ID) == 1
        and public.get("fax_finals_announcement") == dict(
            event_id=FINALS_ID, name=event.event_name, category=event.category,
            week=notice.model_dump(mode="json"), play_week=week.model_dump(mode="json"),
            host_country=event.host_country,
        )
        and entry.get("publication") == canonical_hash(transition.model_dump(mode="json"))
        and entry.get("selection") == source.draw_input.finals_participant_selection_fingerprint
        and entry.get("race") == source.draw_input.finals_race_snapshot_fingerprint
    )


def _require_source_schedule(clock, state, cp, source, data):
    """Retain the historical Race cutoff and the reviewed opening pair schedule."""
    if source.schema_version == "fax_reference_player_draw.v2":
        from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_KEY, FaxReferenceFinalsPlan

        plan_data = FaxReferenceFinalsPlan.model_validate(source.source_event.event_level_overrides.get(FINALS_KEY))
        cutoff = clock.ordinal(source.draw_input.finals_target_season_index, plan_data.cutoff_week)
        if cp.week.ordinal < cutoff:
            raise ValueError("Native Finals adoption cannot precede the Race cutoff publication")
    if getattr(state, "opening_finals_race", None) is None or state.week.ordinal != 0:
        return
    from beta_engine.domain.tournaments.fax_opening_schedule import opening_schedule

    if data.schedule != opening_schedule(source):
        raise ValueError("Opening pair requires the reviewed common Q/Main slots")


def adopt_saved_draw(repository, ctx, state, command, *, replay_plan=None):
    clock, _revision, _world, _health, cp, _saved, evidence = ctx
    if state.schema_version == "native_fork_tour.v1":
        raise ValueError(
            "Canonical Draw adoption requires a Branch-owned root; inherited native remapping is unsupported"
        )
    if command.edition_id is not None or set(command.data) != {
        "season",
        "event_id",
        "source_plan_fingerprint",
        "schedule",
    }:
        raise ValueError(
            "Saved Draw adoption requires only its exact source identity and explicit round schedule"
        )
    data = SavedDrawAdoptionInput.model_validate_json(json.dumps(command.data))
    if replay_plan is None:
        from beta_engine.application.saved_fax_knockout_feeders import (
            SavedFaxKnockoutFeederService,
        )

        plan = SavedFaxKnockoutFeederService(repository).prepare(
            run_id=state.run_id,
            branch_id=state.branch_id,
            season=data.season,
            event_id=data.event_id,
            expected_saved_revision_id=command.expected_saved_head,
        )
    else:
        plan = replay_plan
    source = plan.source
    if (
        source.draw.run_id,
        source.draw.branch_id,
        source.draw.event_id,
        str(source.source_event.season),
        plan.source_saved_revision_id,
        plan.fingerprint,
    ) != (
        state.run_id,
        state.branch_id,
        data.event_id,
        data.season,
        command.expected_saved_head,
        data.source_plan_fingerprint,
    ):
        raise ValueError("Saved Draw adoption differs from its authenticated source")
    _require_source_schedule(clock, state, cp, source, data)
    binding = NativeCanonicalDrawBinding.from_plan(
        plan,
        data.schedule,
    )
    event = source.source_event
    week = RunWeekPosition(
        calendar=clock,
        season_index=int(str(event.season).split("/")[0]) - clock.start_year,
        week=event.season_week,
    )
    notice = canonical_announcement_week(binding)
    live = binding.live_qualification
    if live is not None and (
        replay_plan is None or state.opening_finals_race is None
        or getattr(getattr(cp, "competition_root", None), "schema_version", None) != "fax_sporting_root.v1"
        or state.slot_cursor or live.draw != cp.week or live.play != week
    ):
        raise ValueError("A live FAX Draw needs the authenticated Entry and exact signed Draw week")
    if (
        clock != plan.calendar
        or week.ordinal < cp.week.ordinal
        or (
            live is None and not isinstance(notice, PrestartWeek) and notice.ordinal <= cp.week.ordinal
            and not (replay_plan is not None and _announced_finals(state, cp, plan, notice, week))
        )
        or (
            week.ordinal == cp.week.ordinal
            and binding.schedule.first_slot <= state.slot_cursor
        )
    ):
        raise ValueError(
            "Canonical Draw requires the exact Run clock and a future announcement before play"
        )
    if any(
        a.edition.edition_id == event.event_id for a in state.editions
    ) or event.event_id in {t.tournament_id for t in cp.tournaments}:
        raise ValueError("Canonical Edition already exists in sporting history")
    # Opening exhibition evidence is separate from checkpoint.tournaments.
    if evidence is not None and event.event_id == getattr(evidence, "knockout", evidence).match_id:
        raise ValueError(
            "Existing exhibition cannot be promoted to a Canonical Edition"
        )
    participants = {
        *source.draw_input.direct_main_player_ids,
        *source.draw_input.wild_card_player_ids,
        *source.draw_input.qualification_player_ids,
    }
    if not participants <= {p.player_id for p in cp.players}:
        raise ValueError(
            "Canonical Draw contains participants absent from the owned sporting checkpoint"
        )
    return edition_from_saved_plan(plan, binding, week, notice, command.command_id)


def edition_from_saved_plan(plan, binding, week, notice, command_id):
    """Build the same checked native Edition for Tour and W1 opening adoption."""
    source = plan.source
    event = source.source_event
    clock = plan.calendar
    ranked = event.ranking_status == "ranked"
    configured = binding.schema_version in CONFIGURED_BINDINGS
    if ranked:
        validate_ranked_publication_week(week, configured=configured)
    edition = CalendarTourEdition(
        schema_version="calendar_tournament_edition.v4",
        edition_id=event.event_id,
        name=event.event_name,
        week=week,
        announcement_week=notice,
        start_slot=binding.start_slot,
        main_entrant_count=event.main_draw_size,
        ranked=ranked,
        point_table=saved_ranked_point_table(
            event, synthetic=binding.schema_version == "native_canonical_draw_binding.v2", configured=configured,
        ) if ranked else {},
        validity_weeks=saved_result_validity(binding),
        simulation_seed=source.draw_input.draw_seed,
    )
    return CalendarEditionAuthority(
        edition=edition,
        canonical_binding=binding,
        created_command_id=command_id,
        created_saved_head=plan.source_saved_revision_id,
        played_saved_head=plan.source_saved_revision_id,
        draw=source.draw,
        draw_seed=source.draw_input.draw_seed,
        draw_command_id=source.draw.generated_by_command_id,
    )
