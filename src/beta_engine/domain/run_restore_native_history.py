"""Closed older-Viewer recovery profile for an unchanged native sporting graph.

The original and candidate still pass the ordinary physical lineage and cold
archive validators. This separate policy proves that the only removed records
are pure Viewer Saves on the original (non-fork) Branch. No native sporting
command, source epoch, fork authority or result is removed or rewritten.
"""

from __future__ import annotations

from beta_engine.domain.run_branch_archive import FULL_RUN_FORMAT, FULL_RUN_SCOPE, decode, encode, fail
from beta_engine.domain.run_revisions import (
    INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION, RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND, viewer_branch_saved_revision_change_summary,
)

NATIVE_SCHEMA = "native_fork_saved_root.v2"
ROOT_KIND = "branch_fork_materialized"
SAVE_KIND = "native_fork_save"
VIEWER_KIND = VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND
_ORDINARY_KINDS = frozenset({
    "run_package_state", "initial_world", "player_health_state",
    "calendar_standalone_match", "calendar_sporting_checkpoint",
    "calendar_tour_authority", "run_prospect_source", VIEWER_KIND,
})
_SAVE_AUDIT_FIELDS = frozenset({
    "base_saved_revision_id", "draft_id", "saved_draft_version",
    "previous_viewer_branch_id", "viewer_branch_id",
})
_ROOT_REQUEST_FIELDS = frozenset({
    "audit_event_id", "baseline_fingerprint", "display_name", "draft_id",
    "expected_source_head", "expected_viewer_branch_id", "revision_id", "runtime_fingerprint",
})


def require_native(condition, detail):
    if not condition:
        fail("unsupported_restore_profile", detail)


def native_audit_draft(audit, revision):
    """Known native audit adapters; no inferred identity from arbitrary JSON."""
    body = decode(audit.payload_json)
    require_native(type(body) is dict, "Native audit must be an object")
    if audit.event_kind == "native_fork_baseline_installed":
        require_native(revision.kind == ROOT_KIND and revision.payload_schema_version == NATIVE_SCHEMA,
                       "Native baseline audit does not own its materialized root")
        require_native(set(body) == {"request", "request_fingerprint"}
                       and type(body["request"]) is dict and set(body["request"]) == _ROOT_REQUEST_FIELDS,
                       "Unknown native baseline audit request")
        request = body["request"]
        require_native(request["revision_id"] == revision.revision_id
                       and request["audit_event_id"] == audit.audit_event_id,
                       "Native baseline audit identity differs from its original root")
        identity = request["draft_id"]
        require_native(type(identity) is str and 0 < len(identity) <= 128,
                       "Native materialized root has no valid original Draft ID")
        return identity
    require_native(audit.event_kind == SAVE_KIND and revision.kind == SAVE_KIND
                   and revision.payload_schema_version == NATIVE_SCHEMA,
                   "Unknown native Save audit")
    require_native(set(body) == {"input_draft_version", "input_tour_fingerprint", "kind", "runtime_fingerprint"}
                   and type(body["input_draft_version"]) is int and body["input_draft_version"] >= 0,
                   "Unknown native Save audit payload")
    # The native Save records the input Draft version, not a distinct Draft ID.
    return None


def _ordinary_audit(audit, revision):
    require_native(audit.event_kind == "saved_revision_created", "Unknown ordinary Save audit")
    data = decode(audit.payload_json)
    require_native(type(data) is dict and set(data) == _SAVE_AUDIT_FIELDS,
                   "Unknown ordinary Save audit payload")
    require_native(data["base_saved_revision_id"] == revision.parent_revision_id,
                   "Ordinary audit does not reference its actual Saved parent")
    return data


def _scope(archive):
    require_native((archive.envelope.format, archive.envelope.scope) == (FULL_RUN_FORMAT, FULL_RUN_SCOPE),
                   "Native recovery requires a complete Saved Run")
    require_native(not archive.checkpoints and len(archive.branches) == 2,
                   "This native profile requires exactly one original Branch and one materialized fork, no checkpoints")
    original = [row for row in archive.branches if row.forked_from_branch_id is None]
    require_native(len(original) == 1, "Native recovery requires one original Branch")
    root = original[0]
    fork = next(row for row in archive.branches if row.branch_id != root.branch_id)
    require_native(fork.forked_from_branch_id == root.branch_id and fork.forked_from_saved_revision_id is not None,
                   "Native recovery requires one directly materialized fork")
    for branch in archive.branches:
        require_native(branch.status == "active" and decode(branch.metadata_json) == {},
                       "Unsupported Branch metadata or state")
    return root.branch_id, fork.branch_id


def validate_native_history(archive, *, check=lambda: None):
    original, fork = _scope(archive)
    by_id = {row.revision_id: row for row in archive.revisions}
    roots = []
    for row in archive.revisions:
        check()
        if row.branch_id == original:
            schema = (INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION if row.kind == "initial_run_creation"
                      else RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION)
            require_native((row.kind == "initial_run_creation" or row.kind in _ORDINARY_KINDS)
                           and row.payload_schema_version == schema, "Unsupported original native history revision")
        else:
            require_native(row.branch_id == fork and row.payload_schema_version == NATIVE_SCHEMA
                           and row.kind in {ROOT_KIND, SAVE_KIND}, "Unsupported native fork history revision")
            if row.kind == ROOT_KIND:
                roots.append(row)
    require_native(len(roots) == 1, "The original native materialized root must be retained")
    seen = set()
    for audit in archive.audits:
        check()
        revision = by_id[audit.saved_revision_id]
        require_native(revision.revision_id not in seen and audit.branch_id == revision.branch_id,
                       "Native history needs exactly one correctly owned audit per noninitial Save")
        seen.add(revision.revision_id)
        identity = (native_audit_draft(audit, revision) if revision.branch_id == fork
                    else _ordinary_audit(audit, revision)["draft_id"])
        if identity is not None:
            require_native(type(identity) is str and 0 < len(identity) <= 128,
                           "Invalid historical native Draft identity")
    require_native(seen == {r.revision_id for r in archive.revisions if r.kind != "initial_run_creation"},
                   "Native history has missing or unexpected audit records")
    require_native(by_id[next(b.saved_head_revision_id for b in archive.branches if b.branch_id == fork)].branch_id == fork,
                   "Native fork must own its Saved HEAD")
    return original


def _without_viewer(payload):
    value = decode(payload)
    value["run"].pop("viewer_branch_id")
    return value


def _pure_viewer(row, parent, audit):
    require_native(row.kind == VIEWER_KIND and row.branch_id == parent.branch_id
                   and row.payload_schema_version == RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                   "Only an ordinary later Viewer Save may be removed")
    require_native(encode(_without_viewer(row.payload_json)) == encode(_without_viewer(parent.payload_json)),
                   "Viewer recovery would change original sporting content or other metadata")
    before, after = decode(parent.payload_json)["run"], decode(row.payload_json)["run"]
    viewer = after["viewer_branch_id"]
    require_native(before["viewer_branch_id"] != viewer
                   and encode(decode(row.change_summary_json)) == encode(viewer_branch_saved_revision_change_summary(
                       previous_viewer_branch_id=before["viewer_branch_id"], viewer_branch_id=viewer,
                   )), "Viewer change summary is not the original pure selection")
    require_native(_ordinary_audit(audit, row)["viewer_branch_id"] == viewer,
                   "Viewer audit and result disagree")


def _records(rows, identity):
    return {getattr(row, identity): row.model_dump() for row in rows}


def _require_subset(older, newer, label, check):
    for key, value in older.items():
        check()
        require_native(key in newer and encode(value) == encode(newer[key]),
                       "Older archive differs in original " + label)


def require_native_viewer_prefix(older, newer, *, check=lambda: None):
    """Return precisely the removable Viewer suffix; all sporting rows are fixed."""
    original = validate_native_history(older, check=check)
    require_native(validate_native_history(newer, check=check) == original,
                   "Original native Branch identity changed")
    excluded = {"viewer_branch_id", "activation_revision_id"}
    require_native(encode(older.run.model_dump(exclude=excluded)) == encode(newer.run.model_dump(exclude=excluded)),
                   "Native Run metadata or calendar changed")
    branch_fields = {"role", "saved_head_revision_id"}
    old_branches = {row.branch_id: row for row in older.branches}
    new_branches = {row.branch_id: row for row in newer.branches}
    require_native(set(old_branches) == set(new_branches), "Native Branch roster changed")
    for key, row in old_branches.items():
        check()
        other = new_branches[key]
        require_native(encode(row.model_dump(exclude=branch_fields)) == encode(other.model_dump(exclude=branch_fields)),
                       "Native Branch provenance or metadata changed")
        if key != original:
            require_native(row.saved_head_revision_id == other.saved_head_revision_id,
                           "The native fork sporting HEAD must stay unchanged")
    old_revisions = _records(older.revisions, "revision_id")
    new_revisions = _records(newer.revisions, "revision_id")
    _require_subset(old_revisions, new_revisions, "Saved revisions", check)
    old_audits = _records(older.audits, "audit_event_id")
    new_audits = _records(newer.audits, "audit_event_id")
    _require_subset(old_audits, new_audits, "audits", check)
    by_id = {row.revision_id: row for row in newer.revisions}
    audits = {row.saved_revision_id: row for row in newer.audits}
    head = old_branches[original].saved_head_revision_id
    suffix = []
    extra = set(new_revisions) - set(old_revisions)
    for row in sorted((by_id[key] for key in extra), key=lambda row: row.sequence):
        check()
        require_native(row.branch_id == original and row.parent_revision_id == head,
                       "Native recovery supports only a contiguous original-Branch Viewer suffix")
        _pure_viewer(row, by_id[head], audits[row.revision_id])
        suffix.append(row.revision_id)
        head = row.revision_id
    require_native(head == new_branches[original].saved_head_revision_id,
                   "The original Branch HEAD differs outside its Viewer suffix")
    require_native(set(new_audits) - set(old_audits) == {audits[key].audit_event_id for key in suffix},
                   "An additional audit is not paired to the reviewed Viewer suffix")
    require_native(older.allocator == newer.allocator, "This native profile requires the same allocator floor")
    return tuple(suffix)
