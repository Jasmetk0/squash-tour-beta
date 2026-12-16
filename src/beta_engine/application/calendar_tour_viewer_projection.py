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
