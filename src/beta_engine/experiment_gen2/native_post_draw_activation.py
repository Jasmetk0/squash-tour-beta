"""Read-only Main Freeze activation from an authenticated native Save."""

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.domain.tournaments.draw_process_authority import (
    TournamentDrawProcessAuthorityBuilder,
)
from beta_engine.experiment_gen2.native_post_draw_successor import (
    NativeFreezeActivation,
    NativeRepairAnchor,
)


def signed_main_freeze(runtime, spec, authority, anchor: NativeRepairAnchor):
    """No phase claim until the exact configured physical boundary is Saved.

    This lane deliberately only recognizes a boundary with a real, complete
    same-Edition Qualification slot. A configured gap cannot be synthesized
    from a cursor or a different Edition's activity.
    """
    windows = spec.synthetic_post_draw_windows
    if windows is None:
        return None
    binding = authority.canonical_binding
    if (
        runtime.pending or runtime.pointer_id != runtime.branch_id or runtime.head_id != anchor.saved_revision_id
        or runtime.head_root != anchor.saved_root or runtime.signed.week != authority.edition.week
        or runtime.signed.slot_cursor != anchor.saved_slot_cursor or authority.execution_fingerprint != anchor.edition_authority_fingerprint
        or binding.calendar_projection_fingerprint != spec.fingerprint
        or binding.source_event.calendar_fingerprint != spec.fingerprint
        or binding.draw_input.event_id != spec.edition_id
        or binding.schedule.qualification != spec.qualification_slots or binding.schedule.main != spec.main_slots
    ):
        raise ValueError("Synthetic Draw process must bind the exact signed package, Draw and Saved anchor")
    number = windows.main[-1]
    if runtime.signed.slot_cursor < number:
        return None
    # The source of time is the authenticated, Saved opening of this exact
    # GlobalSlot, witnessed here only after its complete results have been Saved.
    matches = [
        slot for slot in runtime.saved.events if isinstance(slot, GlobalSlot)
        and slot.number == number and slot.week == authority.edition.week
    ]
    if len(matches) != 1:
        return None
    slot = matches[0]
    q_nodes = {node.node_id for bracket in authority.draw.qualification_brackets for node in bracket.nodes}
    due = {row.match_id for row in slot.scheduled if row.edition_id == spec.edition_id}
    accepted = {match.match_id for match in slot.accepted if match.match_id in due}
    if (
        (slot.run_id, slot.branch_id) != (anchor.run_id, anchor.branch_id)
        or slot.remaining or slot.inherited_match_ids or not due or due != accepted or not due <= q_nodes
        or not any(item.execution_fingerprint == authority.execution_fingerprint for item in slot.authorities)
    ):
        return None
    process = TournamentDrawProcessAuthorityBuilder.build(
        draw=authority.draw, command_id=authority.created_command_id,
        qualification_process_window_count=len(windows.qualification), main_process_window_count=len(windows.main),
    )
    return NativeFreezeActivation(
        anchor_fingerprint=anchor.fingerprint,
        process_authority=process, window_ordinal=len(windows.main), global_slot=number,
        signed_activation_fingerprint=canonical_hash({
            "schema_version": "native_signed_main_freeze_witness.v1",
            "saved_root": anchor.saved_root, "process": process.fingerprint, "package_edition": spec.fingerprint,
            "signed_global_slot": slot.fingerprint, "qualification_match_ids": sorted(accepted),
        }),
    )
