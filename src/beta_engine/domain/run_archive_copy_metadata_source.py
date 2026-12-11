"""Closed metadata-only source support for an independent archive copy.

The source snapshot retains original serialized payloads, summaries, audit data
and timestamps. It represents a canonical archive, never the original upload's
byte encoding. Only exact empty Entry projections are supported; nonempty
components and unknown reference-bearing metadata fail closed.
"""

from __future__ import annotations

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_branch_archive import (
    Archive, FULL_RUN_SCOPE, decode, digest, encode, fail, pack,
)
from beta_engine.domain.run_branches import normalize_branch_display_name
from beta_engine.domain.run_containers import normalize_run_display_name
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_ORIGIN_REFERENCE,
    INITIAL_SAVED_REVISION_KIND,
    INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    SAVED_REVISION_AUDIT_EVENT_KIND,
    VIEWER_BRANCH_SELECTION_CHANGE_KIND,
    VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND,
)

RUN_FIELDS = frozenset({
    "run_id", "display_name", "status", "timeline_start_season",
    "timeline_end_season", "viewer_branch_id",
})
BRANCH_FIELDS = frozenset({
    "branch_id", "display_name", "status",
    "forked_from_branch_id", "forked_from_saved_revision_id",
})
SOURCE_FIELDS = frozenset({
    "run", "branches", "revisions", "audits", "checkpoints", "allocator",
    "selected_branch_id", "selected_head_revision_id", "omitted_branch_ids",
    "full_run",
})
AUDIT_FIELDS = frozenset({
    "base_saved_revision_id", "draft_id", "saved_draft_version",
    "previous_viewer_branch_id", "viewer_branch_id",
})
# Production Viewer Save always captures these five Entry projections, even
# before any sporting state exists. Empty arrays contain no Run/Branch refs;
# their fingerprints hash only [], independently of the owner's namespace.
EMPTY_ENTRY_COLLECTIONS = {
    "run_entry_decision_slots": "slots",
    "application_validation_slots": "slots",
    "tournament_application_submissions": "submissions",
    "definitive_wild_card_assignments": "assignments",
    "player_tour_entry_triggers": "triggers",
}
EMPTY_ENTRY_FINGERPRINT = digest(encode([]))
SOURCE_SCHEMAS = {
    INITIAL_SAVED_REVISION_KIND: INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND: RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
}


def require(condition, message, *, code="unsupported_metadata_copy_source"):
    if not condition:
        fail(code, message)


def source_snapshot(archive):
    """Retain every source record, including data outside the Saved hash."""
    return {
        "run": archive.run.model_dump(),
        "branches": [row.model_dump() for row in archive.branches],
        "revisions": [row.model_dump() for row in archive.revisions],
        "audits": [row.model_dump() for row in archive.audits],
        "checkpoints": [row.model_dump() for row in archive.checkpoints],
        "allocator": archive.allocator,
        "selected_branch_id": archive.envelope.selected_branch_id,
        "selected_head_revision_id": archive.envelope.selected_head_revision_id,
        "omitted_branch_ids": list(archive.envelope.omitted_branch_ids),
        "full_run": True,
    }


def _source_revision_preflight(snapshot):
    rows = snapshot["revisions"]
    require(isinstance(rows, list), "Canonical source revisions must be a list",
            code="invalid_copy_origin")
    for row in rows:
        require(isinstance(row, dict), "Canonical source revision must be an object",
                code="invalid_copy_origin")
        kind = row.get("kind")
        require(isinstance(kind, str) and kind in SOURCE_SCHEMAS
                and row.get("payload_schema_version") == SOURCE_SCHEMAS[kind],
                "Nested or unsupported copy source revision is not allowed",
                code="invalid_copy_origin")
        encoded = row.get("change_summary_json")
        require(isinstance(encoded, str), "Canonical source summary must be encoded text",
                code="invalid_copy_origin")
        summary = decode(encoded)
        require(isinstance(summary, dict)
                and not {ARCHIVE_COPY_ORIGIN_REFERENCE, "origin_manifest"} & set(summary),
                "Nested copy origin is not allowed in the source snapshot",
                code="invalid_copy_origin")


def reconstruct_source(snapshot):
    require(
        isinstance(snapshot, dict) and set(snapshot) == SOURCE_FIELDS,
        "Copy origin has an unsupported canonical source snapshot",
        code="invalid_copy_origin",
    )
    require(snapshot["full_run"] is True, "Copy origin must retain a full source")
    _source_revision_preflight(snapshot)
    archive = Archive(pack(**snapshot))
    validate_metadata_copy_source(archive)
    return archive


def _calendar(snapshot):
    return (
        RunCalendar.from_metadata(snapshot["run_calendar"])
        if "run_calendar" in snapshot else RunCalendar.legacy_fax()
    )


def _current_run(archive, payloads):
    run = archive.run
    require(normalize_run_display_name(run.display_name) == run.display_name,
            "The source Run name must already be normalized")
    metadata = decode(run.metadata_json)
    require(isinstance(metadata, dict) and not set(metadata) - {"run_calendar"},
            "Copy supports only the declared Run calendar metadata")
    calendar = _calendar(metadata)
    require(
        (run.timeline_start_season, run.timeline_end_season)
        == (calendar.start_year, calendar.start_year + calendar.season_count - 1),
        "The source Run timeline disagrees with its calendar",
    )
    witness = payloads[run.activation_revision_id]["run"]
    require(all(witness.get(key) == getattr(run, key) for key in RUN_FIELDS),
            "The source activation does not witness its current Run metadata")
    require(_calendar(witness) == calendar, "The source activation calendar differs")
    return calendar


def _historical_scalars(run, branch):
    for name in (run["display_name"], branch["display_name"]):
        require(isinstance(name, str) and 1 <= len(name) <= 256 and bool(name.strip()),
                "Historical Run and Branch names must be nonblank text")
    require(isinstance(run["status"], str)
            and run["status"] in {"working", "active", "completed", "archived"},
            "Historical Run status is unsupported")
    require(all(type(run[key]) is int for key in ("timeline_start_season", "timeline_end_season")),
            "Historical timeline fields must be integers")


def _payload_metadata(revision, payload, branches, calendar):
    run, branch = payload["run"], payload["branch"]
    require(set(run) in (RUN_FIELDS, RUN_FIELDS | {"run_calendar"}),
            "Copy has no reference schema for these historical Run fields")
    require(set(branch) == BRANCH_FIELDS,
            "Copy requires the explicit historical Branch fields")
    _historical_scalars(run, branch)
    require(run["viewer_branch_id"] in branches, "Historical Viewer is absent")
    require(branch["status"] == "active", "Historical Branch status is unsupported")
    owner = branches[revision.branch_id]
    require(
        (branch["forked_from_branch_id"], branch["forked_from_saved_revision_id"])
        == (owner.forked_from_branch_id, owner.forked_from_saved_revision_id),
        "Historical Branch fork metadata differs from its declared owner",
    )
    historical = _calendar(run)
    require(
        (historical.start_year, historical.weeks_per_year, historical.season_start_year_week)
        == (calendar.start_year, calendar.weeks_per_year, calendar.season_start_year_week)
        and historical.season_count <= calendar.season_count,
        "Historical calendar is incompatible with the current Run",
    )
    require(
        (run["timeline_start_season"], run["timeline_end_season"])
        == (historical.start_year, historical.start_year + historical.season_count - 1),
        "Historical timeline disagrees with its original calendar",
    )


def _initial_summary(revision, summary):
    require(set(summary) in ({"kind"}, {"kind", "summary"}),
            "Copy has no reference schema for this initial summary")
    require(revision.parent_revision_id is None and revision.sequence == 1,
            "Initial metadata revision must be a root")
    if "summary" in summary:
        require(isinstance(summary["summary"], str), "Initial summary must be text")


def _viewer_summary(revision, summary, payloads):
    require(set(summary) == {"kind", "summary", "changes"}
            and isinstance(summary["summary"], str),
            "Copy requires the explicit Viewer summary fields")
    changes = summary["changes"]
    require(isinstance(changes, list) and len(changes) == 1,
            "Copy requires one recorded Viewer change")
    change = changes[0]
    require(isinstance(change, dict)
            and set(change) == {"kind", "previous_viewer_branch_id", "viewer_branch_id"},
            "Copy has no reference schema for this Viewer change")
    require(change["kind"] == VIEWER_BRANCH_SELECTION_CHANGE_KIND,
            "Copy supports only a Viewer selection change")
    parent = payloads.get(revision.parent_revision_id)
    require(parent is not None, "A Viewer revision must have a Saved parent")
    require(change["previous_viewer_branch_id"] == parent["run"]["viewer_branch_id"],
            "Viewer summary does not match its own Saved base")
    require(change["viewer_branch_id"] == payloads[revision.revision_id]["run"]["viewer_branch_id"],
            "Viewer summary does not match its Saved result")


def _metadata_content(content):
    require(isinstance(content, dict), "Copy content must be an object")
    for key, component in content.items():
        field = EMPTY_ENTRY_COLLECTIONS.get(key)
        require(field is not None, "Copy does not remap sporting or native components")
        expected = {"fingerprint": EMPTY_ENTRY_FINGERPRINT, field: []}
        require(encode(component) == encode(expected),
                "Copy supports only exact authenticated empty Entry projections")


def _saved_source(revision, payloads, branches, calendar):
    require(
        SOURCE_SCHEMAS.get(revision.kind) == revision.payload_schema_version,
        "Copy supports only initial and Viewer-selection source revision schemas",
    )
    payload = payloads[revision.revision_id]
    _metadata_content(payload["content"])
    _payload_metadata(revision, payload, branches, calendar)
    summary = decode(revision.change_summary_json)
    require(summary.get("kind") == revision.kind, "Source summary kind is inconsistent")
    if revision.kind == INITIAL_SAVED_REVISION_KIND:
        _initial_summary(revision, summary)
    else:
        _viewer_summary(revision, summary, payloads)


def _lineage_ids(branch, revisions):
    result, current = [], branch.saved_head_revision_id
    while current is not None:
        result.append(current)
        current = revisions[current].parent_revision_id
    return result


def _branch_source(branch, branches, revisions, lineages):
    require(normalize_branch_display_name(branch.display_name) == branch.display_name,
            "The source Branch name must already be normalized")
    require(decode(branch.metadata_json) == {},
            "Copy has no reference schema for nonempty Branch metadata")
    lineage = lineages[branch.branch_id]
    head = revisions[lineage[0]]
    payload = decode(head.payload_json)
    if head.branch_id == branch.branch_id:
        require(all(payload["branch"][key] == getattr(branch, key)
                    for key in BRANCH_FIELDS),
                "Branch activation differs from its owned Saved HEAD")
    else:
        require(payload["content"] == {},
                "Copy source cannot activate a shared nonempty HEAD")
    shared = next((rid for rid in lineage if revisions[rid].branch_id != branch.branch_id), None)
    if shared is None:
        require(branch.forked_from_branch_id is None
                and branch.forked_from_saved_revision_id is None,
                "Copy does not support a materialized fork root")
        return
    require(branch.forked_from_branch_id in branches
            and branch.forked_from_saved_revision_id == shared,
            "Shared ancestry differs from the declared fork origin")
    require(shared in lineages[branch.forked_from_branch_id],
            "Shared ancestor is outside its source Branch history")


def _audit_source(audit, revisions, payloads, branches):
    revision = revisions[audit.saved_revision_id]
    require(audit.event_kind == SAVED_REVISION_AUDIT_EVENT_KIND
            and revision.kind == VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND,
            "Copy supports only original Viewer Save audits")
    payload = decode(audit.payload_json)
    require(set(payload) == AUDIT_FIELDS, "Copy requires the explicit Viewer audit fields")
    require(payload["base_saved_revision_id"] == revision.parent_revision_id,
            "Viewer audit does not reference its actual Saved parent")
    require(payload["viewer_branch_id"] == payloads[revision.revision_id]["run"]["viewer_branch_id"],
            "Viewer audit result differs from the Saved Viewer")
    # This is the global Run's previous Viewer, not the parent's Saved Viewer.
    require(payload["previous_viewer_branch_id"] in branches,
            "Viewer audit refers to an absent previous current Viewer")
    require(type(payload["saved_draft_version"]) is int
            and 0 <= payload["saved_draft_version"] <= 2**63 - 1,
            "Viewer audit has an invalid historical Draft version")


def validate_metadata_copy_source(archive):
    """Validate the complete typed source; no opaque reference is discarded."""
    require(archive.envelope.scope == FULL_RUN_SCOPE,
            "Metadata copy requires a full Saved Run source")
    require(not archive.checkpoints, "Metadata copy does not yet support restore checkpoints")
    branches = {row.branch_id: row for row in archive.branches}
    revisions = {row.revision_id: row for row in archive.revisions}
    payloads = {rid: decode(row.payload_json) for rid, row in revisions.items()}
    calendar = _current_run(archive, payloads)
    for revision in archive.revisions:
        _saved_source(revision, payloads, branches, calendar)
    lineages = {bid: _lineage_ids(branch, revisions) for bid, branch in branches.items()}
    for branch in archive.branches:
        _branch_source(branch, branches, revisions, lineages)
    for audit in archive.audits:
        _audit_source(audit, revisions, payloads, branches)
