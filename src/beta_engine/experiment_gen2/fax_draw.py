"""Gen II-L5 only. Build from the signed calendar, applications and T−6 publication."""

from __future__ import annotations

from beta_engine.application.native_canonical_draw_adoption import (
    SavedDrawAdoptionInput,
    require_professional_saved_draw,
    require_ranked_draw_tour_entry,
)
from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarEditionAuthority,
    CalendarTourEdition,
)
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    freeze_knockout_feeder_plan,
)
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthorityBuilder,
    requires_padded_qualification_sections,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.fax_reference_player_draw import (
    FaxReferencePlayerDraw,
    fax_reference_entry_capacity,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    NativeCanonicalRoundSchedule,
    canonical_announcement_week,
    saved_ranked_point_table,
    validate_ranked_publication_week,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthorityBuilder,
)
from beta_engine.experiment_gen2.fax_repair import repair
from beta_engine.experiment_gen2.fax_rows import SLOT

KEY = "experiment_gen2_fax"
PACKAGE = "run_package_state"
SUBS = "tournament_application_submissions"


def position(rt, week):
    return RunWeekPosition(calendar=rt.clock, season_index=0, week=week)


def resolve(rt, event, applications, command_id, snapshot):
    week = position(rt, event.season_week - 6)
    if snapshot is None or snapshot.week.week != week.week or snapshot.week.season_index != 0:
        raise ValueError("FAX needs its actual T-6 opening publication")
    binding = TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=rt.run_id,
        branch_id=rt.branch_id,
        event_id=event.event_id,
        ranking_week=week,
        ranking_snapshot=snapshot,
        adopted_by_command_id=command_id,
    )
    field = TournamentEntryFieldResolver.build_initial(
        authority=binding,
        applications=[s.to_entry_field_application() for s in applications],
        capacity=fax_reference_entry_capacity(event),
    )
    return binding, field


def materialize(rt, event, applications, commands, rows):
    """Repeat each cut from its original inputs. A Q entrant may never displace a Direct."""
    eid = event.event_id
    target = event.season_week
    cut = target - 6
    mains = tuple(s for s in applications if s.event_id == eid and s.entry_window == "main")
    data = {"main": [s.fingerprint for s in mains]}
    if cut not in commands:
        return data
    snapshot = rt.ranking_at(position(rt, cut).ordinal)
    binding, first = resolve(rt, event, mains, commands[cut].command_id, snapshot)
    data.update(binding=binding.model_dump(mode="json"), direct=list(first.direct_main_player_ids))
    qualify, draw_week = target - 5, target - 1
    if qualify not in commands:
        return data
    entrants = tuple(s for s in applications if s.event_id == eid)
    _, field = resolve(rt, event, entrants, commands[cut].command_id, snapshot)
    if first.direct_main_player_ids != field.direct_main_player_ids:
        raise ValueError("Q changed the closed Main cut")
    cmd = commands[qualify]
    choices = cmd.data["fax-qualification"] if cmd.action == "fax-window" else cmd.data
    predecessor = None
    refs = choices.get("withdraw_direct", {}).get(eid)
    if refs is not None:
        predecessor = field
        field, data["repair"] = repair(binding, predecessor, entrants, refs)
    sequence = 2 if predecessor is not None else 1
    wild = field.below_qualification_cut_player_ids[: field.capacity.wild_card_slots]
    if list(wild) != choices["wild_cards"][eid] or len(wild) != event.wild_cards:
        raise ValueError("WC decision differs from the reviewed reserve order")
    when = position(rt, qualify)
    life = rt.lifecycle.get(when.ordinal) or rt.history_at(when.ordinal)[0]
    for pid in wild:
        if not any(p.player_id == pid and p.status == "active" and p.age >= 15 for p in life.players):
            raise ValueError("Ineligible FAX wild card")
        require_professional_for_entry(life, pid, when)
    # #2124 nomination policy. Q chronology and the operator are signed by
    # the native receipt. No synthetic legacy Simulation Slot is claimed.
    wc = TournamentWildCardAuthorityBuilder.build(
        field=field, field_sequence=sequence, command_id="fax-wc-" + eid, original_wild_card_player_ids=wild
    )
    rows.add_field(binding, field, entrants, wc, predecessor=predecessor)
    data.update(field=field.fingerprint, wild_cards=wc.fingerprint, nomination="fax-next-below-cut.v1")
    if draw_week in commands:
        cmd = commands[draw_week]
        inputs = TournamentDrawInputAuthorityBuilder.build(
            authority=binding,
            field=field,
            field_sequence=sequence,
            command_id="fax-input-" + eid,
            draw_seed=cmd.seed,
            main_seed_count=None,
            qualification_seed_count=None,
            schema_version=(
                "tournament_draw_input_authority.v12"
                if requires_padded_qualification_sections(field.capacity)
                else "tournament_draw_input_authority.v3"
            ),
            wild_card_authority=wc,
        )
        draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="fax-draw-" + eid)
        source = FaxReferencePlayerDraw(
            run_package_state_fingerprint=rt.fax.calendar.run_package_state_fingerprint,
            calendar_projection_fingerprint=rt.fax.calendar.fingerprint,
            source_event=event,
            draw_input=inputs,
            draw=draw,
        )
        rows.add_draw(binding, field, wc, inputs, draw)
        data.update(draw_input=inputs.fingerprint, draw=draw.fingerprint, projection=source.fingerprint)
    return data


def saved_plan(rt, eid, rid, root):
    """Read actual L5 revision bytes, including during replay with a historical HEAD."""
    draw_week = rt.fax.events[eid].season_week - 1
    receipt = rt.receipt_ids.get(f"fax-w{draw_week}")
    header = rt.store.read_header(rt.run_id, rid, root)
    if (header["branch_id"], header["sporting_branch_id"]) != (rt.branch_id, rt.branch_id):
        raise ValueError("FAX source has another owning Branch")
    if (
        len(header["steps"]) != 1
        or not receipt
        or rt.store.get_json(header["steps"][0]) != receipt.request
        or (rid, root) not in rt.ancestors()
    ):
        raise ValueError("FAX source must be the exact draw Save")
    content = {name: rt.store.get_json(header["components"][name]) for name in (KEY, PACKAGE, SUBS, SLOT)}
    if (
        content[PACKAGE] != rt.payload["content"][PACKAGE]
        or content[KEY]["events"][eid] != rt.payload["content"][KEY]["events"][eid]
    ):
        raise ValueError("FAX source changed after the draw Save")
    source = read_saved_fax_draw(
        {"content": content},
        run_id=rt.run_id,
        branch_id=rt.branch_id,
        season=str(rt.fax.events[eid].season),
        event_id=eid,
    )
    if source.fingerprint != content[KEY]["events"][eid]["projection"]:
        raise ValueError("Saved FAX projection does not bind this draw")
    from beta_engine.infrastructure.db.tournament_application_submissions import (
        load_saved_application_submissions,
    )

    subs = load_saved_application_submissions({"content": content}, run_id=rt.run_id, branch_id=rt.branch_id)
    if tuple(s for s in subs if s.event_id == eid) != tuple(
        s for s in rt.fax.submissions if s.event_id == eid
    ):
        raise ValueError("FAX draw does not own its Saved applications")
    return freeze_knockout_feeder_plan(
        source=source, source_saved_revision_id=rid, source_saved_content_hash=root, calendar=rt.clock
    )


def _text(data):
    import json

    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def adoption_input(rt, eid):
    week = rt.cp.week.week
    if (
        "fax-draw" not in rt.fax.operations(week)
        or rt.cp.week != position(rt, week)
        or eid not in rt.fax.ids(week + 1)
        or f"fax-w{week}" not in rt.receipt_ids
        or any(request["command"]["action"] != "adopt-saved-draw" for request, _ in rt.pending)
    ):
        raise ValueError(f"Adoption requires the committed W{week} draw revision")
    plan = saved_plan(rt, eid, rt.head_id, rt.head_root)
    event = plan.source.source_event
    schedule = NativeCanonicalRoundSchedule(
        qualification=(2, 3) if event.qualification_draw_size == 16 else (1, 2, 3), main=(4, 5, 6, 7, 8)
    )
    return plan, SavedDrawAdoptionInput(
        season=str(event.season), event_id=eid, source_plan_fingerprint=plan.fingerprint, schedule=schedule
    )


def adopt(rt, command):
    """Consume the T-8 notice already authenticated by the Tour."""
    data = SavedDrawAdoptionInput.model_validate_json(_text(command.data))
    eid = data.event_id
    plan, expected = adoption_input(rt, eid)
    source = plan.source
    if (
        command.command_id != "fax-adopt-" + eid
        or command.expected_saved_head != plan.source_saved_revision_id
        or _text(command.data) != _text(expected.model_dump(mode="json"))
        or (source.draw.run_id, source.draw.branch_id, source.draw.event_id) != (rt.run_id, rt.branch_id, eid)
        or source.source_event != rt.fax.events[eid]
        or plan.calendar != rt.clock
    ):
        raise ValueError("Saved Draw adoption differs from its authenticated source or schedule")
    if (
        rt.history_edition(eid)
        or any(t.tournament_id == eid for t in rt.cp.tournaments)
        or eid == getattr(rt.evidence, "knockout", rt.evidence).match_id
    ):
        raise ValueError("Canonical Edition identity already in use")
    binding = NativeCanonicalDrawBinding.from_plan(plan, data.schedule)
    event = source.source_event
    week = position(rt, event.season_week)
    announcement = canonical_announcement_week(binding)
    if week.ordinal != rt.cp.week.ordinal + 1 or announcement != position(rt, event.season_week - 8):
        raise ValueError("FAX edition requires its original announcement and T-1 draw")
    validate_ranked_publication_week(week)
    edition = CalendarTourEdition(
        schema_version="calendar_tournament_edition.v4",
        edition_id=eid,
        name=event.event_name,
        week=week,
        announcement_week=announcement,
        start_slot=data.schedule.qualification[0],
        main_entrant_count=event.main_draw_size,
        ranked=True,
        point_table=saved_ranked_point_table(event),
        validity_weeks=rt.clock.weeks_per_year,
        simulation_seed=source.draw_input.draw_seed,
    )
    authority = CalendarEditionAuthority(
        edition=edition,
        canonical_binding=binding,
        created_command_id=command.command_id,
        created_saved_head=plan.source_saved_revision_id,
        played_saved_head=plan.source_saved_revision_id,
        draw=source.draw,
        draw_seed=source.draw_input.draw_seed,
        draw_command_id=source.draw.generated_by_command_id,
    )
    life = rt.lifecycle[rt.cp.week.ordinal]
    participants = {
        *source.draw_input.direct_main_player_ids,
        *source.draw_input.wild_card_player_ids,
        *source.draw_input.qualification_player_ids,
    }
    if not participants <= {p.player_id for p in rt.cp.players} & {
        p.player_id for p in life.players if p.status == "active"
    }:
        raise ValueError("Draw participant absent from the active checkpoint")
    if life.policy.requires_turn_pro:
        require_professional_saved_draw(authority, rt.state, life)
    else:
        require_ranked_draw_tour_entry(authority, rt.state, life)
    return authority
