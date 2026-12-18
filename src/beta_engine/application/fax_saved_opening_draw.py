"""Derive the reviewed FAX Draw from Saved package inputs without a database."""

import json

from beta_engine.application.fax_opening_draw import (
    DRAWS,
    HistoricalCut,
    draw_from_field,
)
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    EIGHT_MAIN,
    ELEVEN_NOTICE,
    FIRST_LIVE,
    following_plan,
)
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.fax_reference_player_draw import (
    FaxReferencePlayerDraw,
)
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthority,
)


def _original_draw(packages, event_id):
    """The unique untouched Draw entity is the authority for the initial pair."""
    (row,) = [
        e.payload
        for e in packages.entities
        if e.source_package_id == DRAWS
        and e.source_entity_id == "draw-" + event_id
        and e.provenance == "package"
        and e.content_fingerprint == e.source_baseline_fingerprint
    ]
    return row


def saved_opening_draw(packages, calendar, event, *, tour=None):
    plan = opening_plan_for(packages, CALENDAR)
    following = following_plan(packages)
    if following and event.event_id in following["editions"]:
        return _following_draw(
            packages, calendar, event, tour, following["editions"][event.event_id]
        )
    if not plan or event.event_id not in plan["edition_ids"]:
        raise ValueError("Edition is outside the approved opening pair")
    row = _original_draw(packages, event.event_id)
    return FaxReferencePlayerDraw.model_validate_json(
        json.dumps(
            {
                "run_package_state_fingerprint": packages.fingerprint,
                "calendar_projection_fingerprint": calendar.fingerprint,
                "source_event": event.model_dump(mode="json"),
                "draw_input": row["draw_input"],
                "draw": row["draw"],
            }
        )
    )


def _following_fields(packages, eid):
    return [
        e.payload
        for e in packages.entities
        if e.source_package_id == DRAWS
        and e.entity_kind == "fax_following_field.v1"
        and e.source_entity_id == "field-" + eid
        and e.provenance == "package"
        and e.content_fingerprint == e.source_baseline_fingerprint
    ]


def _frozen_draw(fields, eid, binding, week, tour):
    if len(fields) != 1:
        raise ValueError(f"{eid} requires one intact Saved field")
    (row,) = fields
    if (
        binding.timing.draw != week
        or row["draw_week"] != tour["week"]
        or row["event_id"] != eid
    ):
        raise ValueError("Following field differs from its Saved Draw week")
    field = TournamentEntryField.model_validate_json(json.dumps(row["field"]))
    wc = TournamentWildCardAuthority.model_validate_json(json.dumps(row["wild_cards"]))
    return draw_from_field(HistoricalCut(binding), field, wc, row["seed"])


def _require_draw_start(tour, schedule):
    if not tour or (
        tour["week"]["season_index"],
        tour["week"]["week"],
        tour["slot_cursor"],
    ) != (0, schedule["draw"], 0):
        raise ValueError("Following FAX Draw requires the start of its approved week")


def _following_source(packages, eid, fields, binding, week, tour):
    if eid != FIRST_LIVE or following_plan(packages) not in (EIGHT_MAIN, ELEVEN_NOTICE):
        return _frozen_draw(fields, eid, binding, week, tour)

    from beta_engine.application.fax_live_entry_draw import live_draw_at_cutoff

    if fields or not tour.get("receipts"):
        raise ValueError("Live Entry needs its unique W1 source, never a package field")
    return live_draw_at_cutoff(
        tour["receipts"][0], binding=binding, week=week, slot_cursor=tour["slot_cursor"]
    )


def _following_draw(packages, calendar, event, tour, schedule):
    """Build only in the approved Draw week from the immutable opening field."""
    _require_draw_start(tour, schedule)
    eid = event.event_id
    (entity,) = [
        e
        for e in packages.entities
        if e.source_package_id == CALENDAR and e.source_entity_id == eid
    ]
    fields = _following_fields(packages, eid)
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition

    week = RunWeekPosition.model_validate_json(json.dumps(tour["week"]))
    play = entry_position(week.calendar, schedule["play"] - 1)
    binding = confirmed_binding(packages, entity, play)
    inputs, draw = _following_source(packages, eid, fields, binding, week, tour)
    return FaxReferencePlayerDraw(
        run_package_state_fingerprint=packages.fingerprint,
        calendar_projection_fingerprint=calendar.fingerprint,
        source_event=event,
        draw_input=inputs,
        draw=draw,
    )
