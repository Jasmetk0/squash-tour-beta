"""One reviewed rewind to the original W3 publication, preserving its old future."""

from beta_engine.experiment_gen2.fax_four_w3_publication import PUBLICATION_SEQUENCE
from beta_engine.experiment_gen2.l5store import (
    FAX_FOUR_W3_COMPLETION_SAVE, FAX_FOUR_W3_PUBLICATION_SAVE, FAX_FOUR_W3_RESTORE_SAVE,
    FAX_SETUP_SCHEMA,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError


def restore_header(current, target, revision_id):
    """The target state is copied exactly, but the physical parent never rewinds."""
    current_id, current_root, before = current
    target_id, target_root, origin = target
    ownership = ("run_id", "branch_id", "sporting_branch_id")
    if (
        not isinstance(revision_id, str) or not revision_id.strip()
        or len(revision_id) > 160 or revision_id in (current_id, target_id)
    ):
        raise G2ConflictError("W3 Restore needs a distinct revision ID")
    if (
        before["kind"] != FAX_FOUR_W3_COMPLETION_SAVE
        or not 34 <= before["sequence"] <= 42
        or origin["kind"] != FAX_FOUR_W3_PUBLICATION_SAVE
        or origin["sequence"] != PUBLICATION_SEQUENCE
        or tuple(before[k] for k in ownership) != tuple(origin[k] for k in ownership)
        or origin["branch_id"] != origin["sporting_branch_id"]
        or any(h["payload_schema_version"] != FAX_SETUP_SCHEMA or "fork" in h
               for h in (before, origin))
    ):
        raise G2IntegrityError("W3 Restore needs the owned original publication and a played W3 successor")
    return {
        **origin,
        "revision_id": revision_id,
        "sequence": before["sequence"] + 1,
        "parent_revision_id": current_id,
        "parent_root": current_root,
        "kind": FAX_FOUR_W3_RESTORE_SAVE,
        "steps": [],
        "change_summary": {
            "kind": FAX_FOUR_W3_RESTORE_SAVE,
            "previous_head_revision_id": current_id,
            "target_saved_revision_id": target_id,
            "target_root": target_root,
        },
    }


def restore_target(runtime, target_id):
    """Used by shared Admin preflight and writer; the exact scope is identical."""
    if getattr(runtime, "_w3_restore_sequence", None) is not None:
        raise G2ConflictError("The reviewed W3 publication may be restored only once")
    if not getattr(runtime, "_fax_validation_facts", {}).get("root_prefix_verified"):
        raise G2IntegrityError("W3 Restore lacks its verified W1 origin validation facts")
    target = runtime._frozen_four_w3_completion.source_head
    if runtime.header["kind"] != FAX_FOUR_W3_COMPLETION_SAVE or target_id != target[0]:
        raise G2ConflictError("W3 Restore is limited to the exact original publication after a Saved W3 step")
    return target


def apply_verified_restore(runtime, rid, root, header, target, abandoned_commands):
    """Only call after independent replay, header equality and history proof."""
    if getattr(runtime, "_w3_restore_sequence", None) is not None:
        raise G2IntegrityError("Duplicate reviewed W3 Restore")
    if target[:2] != runtime._frozen_four_w3_completion.source_head:
        raise G2IntegrityError("W3 Restore target differs from the frozen publication")
    # K-23's origin facts were derived only from the independently replayed,
    # zero-game W1 frame. W3's windows cannot re-derive them. Both the
    # abandoned and restored W3 sports positions share that authenticated root.
    if not getattr(runtime, "_fax_validation_facts", {}).get("root_prefix_verified"):
        raise G2IntegrityError("W3 Restore lacks its verified W1 origin validation facts")
    runtime._decode(rid, root, header, expected_head=(rid, root))
    runtime._w3_restore_sequence = header["sequence"]
    runtime._w3_abandoned_commands = frozenset(abandoned_commands)
    runtime._bind_draw_proof()


def abandoned_w3_commands(store, chain):
    return [
        store.get_json(header["steps"][0])["command"]["command_id"]
        for _, _, header in chain if header["kind"] == FAX_FOUR_W3_COMPLETION_SAVE
    ]


def restore(runtime, target_id, revision_id, *, expected_data_version=None):
    target = restore_target(runtime, target_id)
    runtime._check_head()
    db = runtime.store.db
    version = db.execute("PRAGMA data_version").fetchone()
    if expected_data_version is not None and version != (expected_data_version,):
        raise G2ConflictError("W3 Saved history changed since Restore review")
    store = runtime.store
    chain = store.authenticated_lineage(
        runtime.run_id, runtime.branch_id, expected_head=(runtime.head_id, runtime.head_root),
    )
    selected = next((row for row in chain if row[:2] == target), None)
    if selected is None or target not in runtime._fax_review_heads:
        raise G2IntegrityError("W3 Restore target is not an independently replayed ancestor")
    header = restore_header(chain[0], selected, revision_id)
    abandoned = abandoned_w3_commands(store, chain)
    with runtime._clean_branch_write(checked_version=version):
        root = store.put_revision(header)
        store.move_branch(
            runtime.run_id, runtime.branch_id, revision_id, root, expected=chain[0][:2],
        )
        store.read_header(runtime.run_id, revision_id, root)
    with runtime._adopting(durable=True):
        apply_verified_restore(runtime, revision_id, root, header, selected, abandoned)
    return {"revision_id": revision_id, "root": root, "sequence": header["sequence"]}
