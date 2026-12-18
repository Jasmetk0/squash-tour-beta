"""Ephemeral legacy K-23 validation inputs for an already audited FAX W1 frame."""

from beta_engine.domain.players.fax_sporting_root import FaxSportingRoot
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def verified_w1_validation_summary(summary, state, checkpoint, windows, revision_id):
    """Derive, never attest, missing legacy inputs from the decoded exact opening.

    The caller must independently verify its owned physical stage-nine frame
    first. No on-disk summary, migration fact or activation mode is produced.
    """
    facts = summary["facts"]
    signed_frame = facts.get("fax_opening_frame")
    health_parent = (
        signed_frame.get("health_parent") if isinstance(signed_frame, dict) else None
    )
    cp_root = checkpoint.competition_root
    tour_root = state.competition_root_tour
    if (
        not isinstance(health_parent, list)
        or len(health_parent) != 2
        or not isinstance(cp_root, FaxSportingRoot)
        or health_parent[0] != cp_root.source_saved_head
        or state.competition_root_saved_head != revision_id
        or state.week != checkpoint.week
        or state.week != tour_root.week
        or state.week.ordinal != 0
        or (state.run_id, state.branch_id) != (tour_root.run_id, tour_root.branch_id)
        or (state.run_id, state.branch_id) != (cp_root.run_id, cp_root.branch_id)
        or checkpoint.events
        or state.slot_cursor
        or state.editions
        or state.receipts
        or state.transitions
        or len(state.rankings) != 1
        or state.policies != tour_root.policies
        or any(window.base for window in windows.values())
    ):
        raise G2IntegrityError(
            "Decoded FAX W1 lacks its exact initial root and windows"
        )

    for name in ("rankings", "receipts", "transitions"):
        current = getattr(state, name)
        if current != getattr(tour_root, name) or current != tuple(
            windows[f"tour.{name}"].objs
        ):
            raise G2IntegrityError(f"Decoded FAX W1 changed its {name} root prefix")
    ranking = state.rankings[0].week
    initial_ordinal = state.week.calendar.ordinal(ranking.season_index, ranking.week)
    if initial_ordinal != state.week.ordinal:
        raise G2IntegrityError("Decoded FAX W1 ranking has a foreign initial date")
    derived = {
        "initial_ranking_ordinal": initial_ordinal,
        "root_prefix_verified": True,
    }
    if any(
        key in facts and (type(facts[key]) is not type(value) or facts[key] != value)
        for key, value in derived.items()
    ):
        raise G2IntegrityError(
            "Stored FAX W1 facts contradict the verified initial prefix"
        )
    return {**summary, "facts": {**facts, **derived}}
