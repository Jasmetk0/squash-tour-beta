"""Read the exact live reference from the same authenticated Saved head as the notice."""
from beta_engine.application.automatic_entry_plan import plan_historical_entry_slot
from beta_engine.application.prestart_draw import _saved_history
from beta_engine.domain.tournaments.calendar_tour import effective_policy, ranking_week
from beta_engine.domain.tournaments.opening_template_package import (
    verify_saved_opening_entry, verify_saved_opening_reviews,
)
from beta_engine.infrastructure.db.calendar_tour import saved_tour


def saved_opening_publication(repository, source, *, run_id, branch_id, event_id):
    """Internal package verification. Return no publication before the cut."""
    head, scope, packages, lifecycle = _saved_history(repository, run_id, branch_id)
    binding, play = verify_saved_opening_entry(
        source, state=packages, lifecycle=lifecycle, event_id=event_id,
    )
    reference = binding.timing.resolve(play)["ranking_publication_week"]
    tour = saved_tour(head.saved_revision.payload, **scope)
    if tour is None or tour.week.calendar != reference.calendar:
        raise ValueError("OPENING_SAVED_TOUR_REQUIRED")
    if tour.week.ordinal < reference.ordinal:
        return None
    snapshot = _verified_snapshot(tour, reference, (run_id, branch_id))
    source.entry_ranking.require_publication(reference, snapshot.policy)
    return snapshot


def _verified_snapshot(tour, reference, owner):
    matches = [row for row in tour.rankings if row.week == ranking_week(reference)]
    if len(matches) != 1:
        raise ValueError("OPENING_EXACT_PUBLICATION_REQUIRED")
    snapshot, = matches
    if (snapshot.run_id, snapshot.branch_id) != owner:
        raise ValueError("OPENING_FOREIGN_PUBLICATION")
    if snapshot.policy != effective_policy(tour, reference).ranking:
        raise ValueError("OPENING_TOUR_POLICY_MISMATCH")
    return snapshot


def saved_opening_entry_slot(repository, source, *, run_id, branch_id, week, decision_slot_ordinal):
    """Read-only reconstruction of one whole slot. No ranking or new Tour entry."""
    _, scope, packages, lifecycle = _saved_history(repository, run_id, branch_id)
    reviewed = verify_saved_opening_reviews(source, state=packages, lifecycle=lifecycle)
    resolved = plan_historical_entry_slot(
        packages, lifecycle, **scope, week=week, decision_slot_ordinal=decision_slot_ordinal,
        clock=lifecycle.week.calendar,
    )
    if not any(d.event_id in reviewed for d in resolved.slot.decisions):
        raise ValueError("OPENING_UNRELATED_SLOT")
    return resolved
