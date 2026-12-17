"""Common read-only Viewer publication from independently authenticated Saved inputs."""

from types import SimpleNamespace

from beta_engine.domain.tournaments.opening_main import opening_publication
from beta_engine.domain.tournaments.prestart_entry import has_prestart_notice


def native_fork_publication_state(runtime, sources):
    state = SimpleNamespace(
        **{k: getattr(runtime.tour, k) for k in type(runtime.tour).model_fields}
    )
    history = (*getattr(sources, "history_tours", ()), sources.tour)
    state.fingerprint = runtime.tour.fingerprint
    state.inherited_final_closure = getattr(sources, "final_closure", None)
    state.receipts = (
        tuple(r for t in history for r in t.receipts) + runtime.tour.receipts
    )
    state.rankings = (
        tuple(r for t in history for r in t.rankings) + runtime.tour.rankings
    )
    # Turn Pro evidence recorded before the fork lives on the source Tour(s).
    if getattr(state, "pre_tour_turn_pro", None) is None:
        state.pre_tour_turn_pro = next(
            (t.pre_tour_turn_pro for t in history if getattr(t, "pre_tour_turn_pro", None)),
            None,
        )
    return state


def viewer_calendar_tour(state, *, run_id, saved_revision_id, week_ordinal=None):
    ordinal = state.week.ordinal if week_ordinal is None else week_ordinal
    if ordinal > state.week.ordinal:
        raise ValueError("Future native week is unavailable")
    rankings = tuple(
        r
        for r in state.rankings
        if state.week.calendar.ordinal(r.week.season_index, r.week.week) <= ordinal
    )
    if not rankings:
        raise ValueError(
            "No generated native ranking exists at this historical week"
        )
    opening = opening_publication(state)
    return {
        "schema_version": "viewer_calendar_tour.v1",
        "run_id": run_id,
        "branch_id": state.branch_id,
        "saved_revision_id": saved_revision_id,
        "week_ordinal": ordinal,
        "official_ranking": rankings[-1].model_dump(mode="json"),
        "editions": [
            {
                "edition_id": a.edition.edition_id,
                "name": a.edition.name,
                "week": a.edition.week.model_dump(mode="json"),
                "point_table": a.edition.point_table,
                "completed": bool(
                    a.result_confirmed and a.edition.week.ordinal <= ordinal
                ),
            }
            for a in state.editions
            if a.edition.announcement_week.ordinal <= ordinal
            and (
                has_prestart_notice(a)
                or any(
                    a.edition.edition_id
                    in t.public_event.get("announced_edition_ids", [])
                    for t in state.transitions
                    if t.target_week.ordinal <= ordinal
                )
            )
        ],
        "public_events": ([opening] if opening else []) + [
            t.public_event
            for t in state.transitions
            if t.target_week.ordinal <= ordinal
        ],
    }


def native_fork_career_world(runtime, sources, prospects):
    """Build public career identities from authenticated Saved inputs only."""
    from beta_engine.application.native_career_identity import career_world

    world = SimpleNamespace(
        run_id=runtime.run_id,
        branch_id=runtime.branch_id,
        players=sources.world.players,
        initial_turn_pro=getattr(sources.world, "initial_turn_pro", None),
        fingerprint=getattr(sources.world, "fingerprint", None),
    )
    return career_world(world, runtime.tour, runtime.lifecycle, prospects)


def viewer_signed_records(state, world, *, saved_revision_id,
                          as_of_season_index=None, from_season_index=0,
                          country_code=None, leaderboard_limit=20):
    from beta_engine.application.calendar_tour_signed_records import signed_tour_records

    return {
        **signed_tour_records(
            state, world, as_of_season_index=as_of_season_index,
            from_season_index=from_season_index, country_code=country_code,
            leaderboard_limit=leaderboard_limit,
        ),
        "schema_version": "calendar_tour_signed_records_response.v1",
        "saved_head_revision_id": saved_revision_id,
    }


def viewer_season_summary(state, world, *, saved_revision_id, payload,
                          season_index, compare_to=None):
    from beta_engine.application.calendar_tour_season_summary import (
        compare_completed_seasons, saved_final_closure,
    )

    return {
        "schema_version": "calendar_tour_season_comparison.v1",
        "run_id": state.run_id,
        "branch_id": state.branch_id,
        "saved_head_revision_id": saved_revision_id,
        **compare_completed_seasons(
            state, world, season_index, compare_to,
            closure=saved_final_closure(
                payload, state.branch_id, getattr(state, "inherited_final_closure", None)
            ),
        ),
    }
