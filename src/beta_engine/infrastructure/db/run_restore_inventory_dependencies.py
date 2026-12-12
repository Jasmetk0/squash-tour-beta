"""Closed, FK-less ownership edges and conservative legacy diagnostics."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

from beta_engine.infrastructure.db.run_restore_inventory_records import (
    RawTable, SnapshotReader, blocker, canonical_bytes,
)
from beta_engine.infrastructure.db.run_restore_inventory_registry import (
    BRANCH_REFERENCES, CHECKPOINT_REFERENCES, LEGACY_REFERENCES,
    SAVED_REFERENCES, TABLE_SCOPES,
)

from beta_engine.infrastructure.db.run_restore_native_prospects import (
    TABLE as PROSPECT_TABLE, native_prospect_ownership,
)

_REFERENCE_TARGETS = (
    ("run_branches", "branch_id", BRANCH_REFERENCES),
    ("branch_saved_revisions", "revision_id", SAVED_REFERENCES),
    ("branch_checkpoints", "checkpoint_id", CHECKPOINT_REFERENCES),
    ("branch_working_drafts", "draft_id", frozenset({"draft_id"})),
)


@dataclass
class Findings:
    evidence: list = field(default_factory=list)
    issues: list = field(default_factory=list)


@dataclass
class DependencyScan:
    reader: SnapshotReader
    run_id: str
    owned: dict[str, RawTable]
    native_prospects: RawTable | None = field(init=False, default=None)

    def references(self) -> tuple[list, list]:
        found = Findings()
        for table, identity, names in _REFERENCE_TARGETS:
            if table not in self.reader.columns:
                continue
            index = self._owners(table, identity)
            self._family_references(names, index, found)
        return found.evidence, found.issues

    def _owners(self, table: str, identity: str) -> dict:
        rows = self.reader.project(table, (identity, "run_id"))
        return {key: owner for key, owner in rows.rows}

    def _family_references(self, names, index, found: Findings) -> None:
        # Keep each family independently inspectable; do not load unrelated
        # sporting payloads merely to inspect a foreign Branch reference.
        for table, owner in _native_tables(self.reader):
            columns = sorted(set(self.reader.columns[table]) & names)
            if not columns:
                continue
            projected = self.reader.project(table, tuple([owner] + columns))
            evidence, problems = self._reference_rows(projected, index)
            found.evidence.extend(evidence)
            found.issues.extend(problems)

    def _reference_rows(self, table: RawTable, index: dict) -> tuple[list, list]:
        selected, issues = [], []
        for values in table.rows:
            self.reader.check()
            problems = self._row_problems(table, values, index)
            if problems:
                selected.append(values)
                issues.extend(problems)
        if not selected:
            return [], issues
        rows = RawTable(table.name, table.columns, tuple(selected))
        return [rows.evidence("unresolved_reference", self.reader.check)], issues

    def _row_problems(self, table: RawTable, values: tuple, index: dict) -> list:
        owner, *references = values
        issues = []
        for name, value in zip(table.columns[1:], references, strict=True):
            code = _reference_problem(owner, value, index, self.run_id)
            if code is None or _historical_draft(table.name, name, value, index):
                continue
            issues.append(blocker(code, table.name, f"owner={owner!r}; {name}={value!r}"))
        return issues

    def legacy(self) -> tuple[list, list]:
        seeds = self._legacy_seeds()
        graph = self._legacy_graph()
        connected = _connected_ids(graph, seeds, self.reader.check)
        found = Findings()
        self._legacy_reference_issues(found)
        self._legacy_graph_evidence(graph, connected, found)
        self.native_prospects = None
        for table, scope in sorted(TABLE_SCOPES.items()):
            if table != PROSPECT_TABLE and scope in {"legacy", "mixed"} and table in self.reader.columns:
                rows = _selected_ids(self.reader, table, connected)
                _legacy_evidence(rows, scope, found, self.reader.check)
        self._prospect_evidence(connected, found)
        return found.evidence, found.issues

    def _prospect_evidence(self, connected: set, found: Findings) -> None:
        if PROSPECT_TABLE not in self.reader.columns:
            return
        rows = _selected_ids(self.reader, PROSPECT_TABLE, connected)
        if (
            not found.issues and connected == {self.run_id}
            and native_prospect_ownership(self.reader, rows, self.run_id)
        ):
            self.native_prospects = rows
            return
        _legacy_evidence(rows, TABLE_SCOPES[PROSPECT_TABLE], found, self.reader.check)

    def _legacy_seeds(self) -> set[str]:
        seeds = {self.run_id}
        for table in self.owned.values():
            for row in table.dictionaries():
                self.reader.check()
                seeds.update(_legacy_row_ids(row))
        return seeds

    def _legacy_reference_issues(self, found: Findings) -> None:
        for table in self.owned.values():
            for row in table.dictionaries():
                aliases = _legacy_row_ids(row)
                if aliases:
                    found.issues.append(blocker(
                        "legacy_namespace_reference", table.name,
                        "Referenced legacy identities: " + ", ".join(sorted(aliases)),
                    ))

    def _legacy_graph(self) -> RawTable:
        name = "simulation_runs"
        if name in self.reader.columns:
            return self.reader.read(name)
        return RawTable(name, (), ())

    def _legacy_graph_evidence(self, graph, connected, found: Findings) -> None:
        rows = _subset(graph, "run_id", connected)
        _legacy_evidence(rows, "legacy_connected_graph", found, self.reader.check)
        self._connected_mappings(connected, found)

    def _connected_mappings(self, connected: set, found: Findings) -> None:
        name = "legacy_simulation_run_mappings"
        if name not in self.reader.columns:
            return
        mappings = self.reader.read(name)
        rows = _subset(mappings, "simulation_run_id", connected)
        _legacy_evidence(rows, "legacy_mapping", found, self.reader.check)


def _native_tables(reader: SnapshotReader):
    for table, scope in sorted(TABLE_SCOPES.items()):
        if scope in {"run_id", "product_run_id"} and table in reader.columns:
            yield table, scope


def _reference_problem(owner, value, index: dict, target: str) -> str | None:
    if value is None:
        return None
    referenced_owner = index.get(value)
    if owner == target and referenced_owner != target:
        return "foreign_or_missing_reference"
    if owner != target and referenced_owner == target:
        return "incoming_cross_run_reference"
    return None


def _historical_draft(table: str, column: str, value, index: dict) -> bool:
    # A safety checkpoint retains the consumed Draft identity after the current
    # Draft advances/retires. Its absence is not an unowned live relationship.
    if table != "branch_saved_revision_checkpoints" or column != "draft_id":
        return False
    return value not in index


def _legacy_row_ids(row: dict) -> set[str]:
    names = LEGACY_REFERENCES | {"simulation_run_id"}
    return {row[name] for name in names & row.keys() if row[name] is not None}


def _connected_ids(graph: RawTable, seeds: set[str], check) -> set[str]:
    adjacent = defaultdict(set)
    for row in graph.dictionaries():
        check()
        for name in ("parent_run_id", "source_rollover_run_id"):
            parent = row[name]
            if parent is not None:
                adjacent[row["run_id"]].add(parent)
                adjacent[parent].add(row["run_id"])
    found, pending = set(seeds), deque(seeds)
    while pending:
        check()
        for neighbour in adjacent[pending.popleft()] - found:
            found.add(neighbour)
            pending.append(neighbour)
    return found


def _subset(table: RawTable, column: str, identities: set) -> RawTable:
    if column not in table.columns:
        return RawTable(table.name, table.columns, ())
    offset = table.columns.index(column)
    rows = tuple(row for row in table.rows if row[offset] in identities)
    return RawTable(table.name, table.columns, rows)


def _selected_ids(reader: SnapshotReader, table: str, identities: set) -> RawTable:
    selected = []
    for identity in sorted(identities):
        selected.extend(reader.owned(table, "run_id", identity).rows)
    return RawTable(table, reader.columns[table], tuple(selected))


def _legacy_evidence(rows, scope: str, found: Findings, check) -> None:
    if not rows.rows:
        return
    found.evidence.append(rows.evidence(scope, check))
    found.issues.append(blocker(
        "legacy_or_mixed_namespace", rows.name,
        "Physical rows are preserved; selective ownership of this legacy namespace is unsupported",
    ))


def ordered_evidence(values: list, check) -> list:
    unique = {canonical_bytes(value, check): value for value in values}
    return [unique[key] for key in sorted(unique)]
