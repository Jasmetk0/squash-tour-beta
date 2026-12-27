"""Consume cross-week Q/Main records from the existing frozen GlobalSlot ledger."""

import json

from beta_engine.domain.replay_scope import identity_values
from beta_engine.domain.tournaments.configured_qmain import CROSS_BINDING_SCHEMA
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRoundPosition, plan_knockout_run_matches


def is_cross_week(authority):
    return getattr(authority.canonical_binding, "schema_version", None) == CROSS_BINDING_SCHEMA


def expected_positions(binding, draw):
    """Reuse the reviewed canonical node IDs and explicit round positions."""
    return identity_values(
        "native_cross_week_positions", (binding, draw), lambda: {
            row["match_id"]: KnockoutRoundPosition.model_validate_json(json.dumps(row["position"]))
            for row in plan_knockout_run_matches(draw=draw, schedule=binding.schedule)["matches"]
        },
    )


def accepted_positions(authority, slots, *, current=None):
    """Read actual week/slot evidence; never infer Q from a current pointer or match order."""
    expected = expected_positions(authority.canonical_binding, authority.draw)
    return _accepted_positions(authority, slots, expected, current=current)


def _compatible_slot_authority(selected, authority, scheduled_ids):
    if selected is None:
        return False
    if selected.execution_fingerprint == authority.execution_fingerprint:
        return True
    cur_binding = authority.canonical_binding
    sel_binding = selected.canonical_binding
    if cur_binding is None or sel_binding is None or not cur_binding.post_draw_revision_fingerprints:
        return False
    cur_revs = cur_binding.post_draw_revision_fingerprints
    sel_revs = sel_binding.post_draw_revision_fingerprints
    if len(sel_revs) >= len(cur_revs) or cur_revs[: len(sel_revs)] != sel_revs:
        return False
    if (
        sel_binding.main_repair is not None
        or sel_binding.saved_revision_id != cur_binding.saved_revision_id
        or sel_binding.saved_content_hash != cur_binding.saved_content_hash
        or selected.draw is None
        or authority.draw is None
        or selected.draw.qualification_brackets != authority.draw.qualification_brackets
    ):
        return False
    q_nodes = {
        node.node_id
        for bracket in authority.draw.qualification_brackets
        for node in bracket.nodes
    }
    return scheduled_ids <= q_nodes


def _authority_at_slot(authority, slot):
    binding = authority.canonical_binding
    repair = binding.main_repair
    if repair is None or slot.week.ordinal >= binding.schedule.main[0].week.ordinal:
        return authority
    # Q records must still match the exact pre-withdrawal authority.
    return authority.model_copy(update={
        "canonical_binding": binding.model_copy(update={"main_repair": None}),
        "draw": repair.original(authority.draw), "draw_command_id": repair.previous_command,
    })


def _accepted_positions(authority, slots, expected, *, current):
    # The exact expected map was derived by the same caller in this operation.
    # This never accepts a caller-supplied map at the public validation boundary.
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    eid = authority.edition.edition_id
    positions, records = {}, []
    for slot in slots:
        if not isinstance(slot, GlobalSlot):
            continue
        scheduled = {match.match_id for match in slot.scheduled if match.edition_id == eid}
        if not scheduled:
            continue
        selected = next((a for a in slot.authorities if a.edition.edition_id == eid), None)
        if not _compatible_slot_authority(selected, _authority_at_slot(authority, slot), scheduled):
            raise ValueError("Cross-week slot has a foreign frozen Edition authority")
        if any(match.match_id in scheduled for match in slot.walkovers) or set(slot.inherited_match_ids) & scheduled:
            raise ValueError("Cross-week Qualification requires its real owned accepted matches")
        if current is not None and slot.week.ordinal > current.ordinal:
            raise ValueError("Cross-week ledger cannot consume future slot evidence")
        for mid in scheduled:
            if mid not in expected or (slot.week, slot.number) != (expected[mid].week, expected[mid].slot):
                raise ValueError("Cross-week ledger differs from its frozen round position")
        for record in slot.accepted:
            if record.match_id not in scheduled:
                continue
            if record.match_id in positions or record.week != slot.week:
                raise ValueError("Cross-week ledger repeats or misdates an accepted match")
            positions[record.match_id] = expected[record.match_id]
            records.append(record)
    return positions, tuple(records)


def due_rounds_cross_week(authority, slots, *, current):
    """Only eligible matches in the consuming week, indexed into the shared draw plan."""
    from beta_engine.domain.tournaments.native_canonical_knockout import native_progress

    expected = expected_positions(authority.canonical_binding, authority.draw)
    accepted, records = _accepted_positions(authority, slots, expected, current=current)
    if any(pos.week.ordinal < current.ordinal and mid not in accepted for mid, pos in expected.items()):
        raise ValueError("Cross-week Main requires the completed earlier Qualification")
    plan = authority.canonical_binding.plan(authority.draw)
    ready = {entry.match_id: entry.player_ids for entry in native_progress(plan, records).ready_matches}
    missing = tuple(
        (index, expected[p.match_id].slot, ready.get(p.match_id))
        for index, p in enumerate(plan.topology.plans)
        if expected[p.match_id].week == current and p.match_id not in accepted
    )
    if not missing:
        return ()
    slot = min(number for _, number, _ in missing)
    due = tuple(item for item in missing if item[1] == slot)
    if any(not players for _, _, players in due):
        raise ValueError("Cross-week slot requires its verified Qualification and earlier-round winners")
    return due


def due_qualification_complete(authority, slots, *, current):
    """Can the Run leave its Qualification week without losing required play?"""
    from beta_engine.domain.tournaments.native_canonical_knockout import native_progress

    expected = expected_positions(authority.canonical_binding, authority.draw)
    accepted, records = _accepted_positions(authority, slots, expected, current=current)
    # This proves the stored result belongs to the reviewed seed and feeder
    # lineage; counting scheduled IDs alone is insufficient to leave Q week.
    native_progress(authority.canonical_binding.plan(authority.draw), records)
    return all(pos.week.ordinal > current.ordinal or mid in accepted for mid, pos in expected.items())
