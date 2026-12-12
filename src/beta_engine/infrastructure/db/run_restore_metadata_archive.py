"""Reconstruct the complete supported Saved graph from a raw Run projection."""

from __future__ import annotations

from dataclasses import dataclass

from beta_engine.domain.run_archive_copy_metadata_source import validate_metadata_copy_source
from beta_engine.domain.run_branch_archive import (
    Archive, AuditSpec, BranchSpec, RevisionSpec, RunSpec, decode, digest, encode, pack,
)
from beta_engine.infrastructure.db import saved_v2_store as saved_store
from beta_engine.infrastructure.db.run_restore_inventory_records import RawTable
from beta_engine.infrastructure.db.run_restore_projection import require_metadata


def _records(rows: RawTable) -> list[dict]:
    return list(rows.dictionaries())


@dataclass
class _LogicalPayloads:
    run_id: str
    tables: dict[str, RawTable]
    check: object

    def __post_init__(self):
        formats = _records(self.tables["run_saved_storage_formats"])
        self.v2 = bool(formats)
        if formats:
            require_metadata(formats == [{"run_id": self.run_id, "storage_format": saved_store.FORMAT}],
                             "run_saved_storage_formats", "Unknown Saved storage format")
        self.nodes = {}
        for row in self.tables["saved_revision_nodes"].dictionaries():
            self.check()
            body = row["body"]
            require_metadata(type(body) is str, "saved_revision_nodes", "Saved node body must be text")
            require_metadata(digest(body.encode("utf-8")) == row["digest"],
                             "saved_revision_nodes", "Saved node body hash is invalid")
            saved_store.parse_node(body)
            self.nodes[row["digest"]] = body
        require_metadata(self.v2 or not self.nodes, "saved_revision_nodes", "v1 Run cannot own v2 nodes")

    def fetch(self, run_id, digests):
        self.check()
        require_metadata(run_id == self.run_id, "saved_revision_nodes", "Foreign Saved node read")
        return {key: self.nodes[key] for key in digests if key in self.nodes}

    def read(self, stored):
        self.check()
        require_metadata(type(stored) is str, "branch_saved_revisions", "Saved payload must be text")
        envelope = stored.startswith(saved_store.ENVELOPE_PREFIX)
        require_metadata(envelope == self.v2, "branch_saved_revisions", "Saved format differs from its Run")
        if not self.v2:
            return stored
        root, chars = saved_store.parse_envelope(stored, run_id=self.run_id)
        return saved_store.materialize(self.fetch, run_id=self.run_id, root=root, expected_chars=chars)


def _revisions(tables: dict, run_id: str, check) -> list[dict]:
    payloads = _LogicalPayloads(run_id, tables, check)
    result = []
    for row in tables["branch_saved_revisions"].dictionaries():
        check()
        row["payload_json"] = payloads.read(row["payload_json"])
        result.append(RevisionSpec.model_validate(row).model_dump())
    return sorted(result, key=lambda row: (row["sequence"], row["revision_id"]))


def _branches(tables: dict, selected: str) -> list[dict]:
    result = []
    for row in tables["run_branches"].dictionaries():
        values = {key: row[key] for key in BranchSpec.model_fields if key != "role"}
        values["role"] = "selected" if row["branch_id"] == selected else "included"
        result.append(BranchSpec.model_validate(values).model_dump())
    return sorted(result, key=lambda row: row["branch_id"])


def _activation(run: dict, branches: list, revisions: list) -> str:
    fields = ("run_id", "display_name", "status", "timeline_start_season", "timeline_end_season")
    expected = {key: run[key] for key in fields}
    expected["viewer_branch_id"] = run["official_branch_id"]
    calendar = decode(run["metadata_json"]).get("run_calendar")
    by_id = {row["revision_id"]: row for row in revisions}
    for branch in branches:
        row = by_id[branch["saved_head_revision_id"]]
        snapshot = decode(row["payload_json"])["run"]
        projection = {key: snapshot.get(key) for key in expected}
        if encode(projection) == encode(expected) and snapshot.get("run_calendar") == calendar:
            return row["revision_id"]
    require_metadata(False, "runs", "Current Run activation lacks an original Saved witness")
    raise AssertionError("unreachable")


def _run_spec(run: dict, activation: str) -> dict:
    values = {key: run[key] for key in RunSpec.model_fields
              if key not in {"viewer_branch_id", "activation_revision_id"}}
    return RunSpec(**values, viewer_branch_id=run["official_branch_id"],
                   activation_revision_id=activation).model_dump()


def _allocator(tables: dict) -> int:
    rows = _records(tables["run_package_identity_allocators"])
    return rows[0]["next_run_local_id"] if rows else 1


def archive_from_projection(raw_tables: tuple[RawTable, ...], check) -> bytes:
    """No clean-Draft export shortcut: all raw Saved rows enter the closed DAG."""
    tables = {table.name: table for table in raw_tables}
    run = next(tables["runs"].dictionaries())
    branches = _branches(tables, run["official_branch_id"])
    revisions = _revisions(tables, run["run_id"], check)
    activation = _activation(run, branches, revisions)
    audits = [AuditSpec.model_validate(row).model_dump()
              for row in tables["branch_revision_audit_events"].dictionaries()]
    selected = next(row for row in branches if row["branch_id"] == run["official_branch_id"])
    raw = pack(
        run=_run_spec(run, activation), branches=branches, revisions=revisions,
        audits=sorted(audits, key=lambda row: row["audit_event_id"]), checkpoints=[],
        allocator=_allocator(tables), selected_branch_id=selected["branch_id"],
        selected_head_revision_id=selected["saved_head_revision_id"],
        omitted_branch_ids=[], full_run=True,
    )
    return raw


def metadata_archive(raw_tables: tuple[RawTable, ...], check) -> bytes:
    raw = archive_from_projection(raw_tables, check)
    validate_metadata_copy_source(Archive(raw))
    check()
    return raw
