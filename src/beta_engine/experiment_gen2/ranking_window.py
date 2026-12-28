"""Small UI projection of normal Admin inspection. No cross-window history shortcuts."""
from beta_engine.experiment_gen2.active_read import _active, _reply, _snapshot, _version
from beta_engine.experiment_gen2.native_ranking_amendment import _source


def require_ranking_action(command):
    if command.action == "policy" and command.data.get("schema_version") == "native_best_n_change.v1":
        return
    if command.action in {"transition", "season-transition"}:
        if command.edition_id is None and not command.data:
            return
    raise ValueError("The ranking panel supports only a reviewed Best N change or publication")


def open_window(rt):
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommit

    _source(rt)
    for request, _ in rt.pending:
        require_ranking_action(CalendarTourCommit.model_validate(request).command)
    return _version(rt)


def ranking_window(rt, version, inspect):
    token = _snapshot(rt, version)
    view = inspect(rt)
    data = _active(view)
    data.update(history_mode="serial", closed_edition_count=rt.closed["tour.editions"].base)
    if view.get("pending_auto_entry"):
        data["transition_blockers"] = [*data["transition_blockers"], "pending_entry"]
        data["season_transition_blockers"] = [*data["season_transition_blockers"], "pending_entry"]
    if (best_n := _next_best_n(rt, view)) is not None:
        data["current_best_n"] = best_n
    return _reply(rt, version, token, "active_window_only", data)


def _next_best_n(rt, view):
    """Offer the change only at a clean versioned publication boundary."""
    origin = rt.summary.get("facts", {}).get("native_creation", {})
    if not view["saved"] or not origin.get("ranking_review", {}).get("official_changes"):
        return None
    target = rt.state.week.ordinal + 1
    if view.get("pending_auto_entry") or any(p.effective_week.ordinal == target
                                             for p in (*rt.state.policies, *rt.state.ranking_amendments)):
        return None
    from beta_engine.domain.tournaments.calendar_tour import effective_policy

    return effective_policy(rt.state, rt.state.week).ranking.best_n
