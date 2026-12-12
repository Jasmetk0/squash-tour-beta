"""Pure, indexed inspection of a persisted Player source staging revision.

No database access, selection confirmation, publication or Run mutation here.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from beta_engine.domain.player_packages import inspect_player_entity
from beta_engine.domain.run_packages import PackageEntity


def _issue(code: str, field: str | None, message: str, **location) -> dict:
    return {
        "code": code, "field": field, "message": message,
        "row_number": location.get("row_number"), "sheet": location.get("sheet"),
        "scope": location.get("scope", "row" if location.get("row_number") is not None else "document"),
    }


def _raw_entity_issues(value: Any, **location) -> list[dict]:
    """Reject raw envelope coercions before generic Pydantic parsing."""
    if not isinstance(value, dict):
        return []
    issues = []
    if type(value.get("entity_schema_version", 1)) is not int:
        issues.append(_issue(
            "integer_type", "entity_schema_version",
            "Entity schema version must be an integer, not boolean or text", **location
        ))
    if type(value.get("valid", True)) is not bool:
        issues.append(_issue(
            "bool_type", "valid", "The valid flag must be a boolean", **location
        ))
    references = value.get("references", [])
    if isinstance(references, (list, tuple)):
        for index, reference in enumerate(references):
            if (
                isinstance(reference, dict)
                and type(reference.get("minimum_schema_version", 1)) is not int
            ):
                issues.append(_issue(
                    "integer_type", f"references.{index}.minimum_schema_version",
                    "Reference schema version must be an integer, not boolean or text",
                    **location,
                ))
    return issues


def _pydantic_issues(exc: ValidationError, prefix: str = "", **location) -> list[dict]:
    return [
        _issue(
            "invalid_" + error["type"],
            ".".join(filter(None, (prefix, ".".join(str(p) for p in error["loc"])))),
            error["msg"], **location,
        )
        for error in exc.errors(include_url=False)
    ]


def source_identity(entity: Any) -> str | None:
    if not isinstance(entity, dict):
        return None
    source_id = entity.get("source_entity_id")
    return source_id if isinstance(source_id, str) else None


class _StageRowIndex:
    """Resolve physical coordinates once, without trusting malformed IDs."""

    def __init__(self, state: dict):
        self.revision = state["revision"]
        self.by_source: dict[str, list[dict]] = {}
        self.by_index: dict[int, list[dict]] = {}
        self.entity_rows: list[dict] = []
        self.parser_issues = state.get("issues", [])
        self.by_location: dict[tuple[int | None, str | None], list[dict]] = {}
        for row in state.get("rows", []):
            index = row.get("entity_index")
            if type(index) is int:
                self.by_index.setdefault(index, []).append(row)
            entity = row.get("entity")
            if isinstance(entity, dict):
                self.entity_rows.append(row)
                source_id = source_identity(entity)
                if source_id is not None:
                    self.by_source.setdefault(source_id, []).append(row)
        for issue in self.parser_issues:
            if issue.get("row_number") is not None:
                key = (issue.get("row_number"), issue.get("sheet"))
                self.by_location.setdefault(key, []).append(issue)

    def location(self, source_id: str | None, index: int) -> dict:
        matches = self.by_source.get(source_id, []) if source_id is not None else []
        if len(matches) == 1:
            row = matches[0]
        elif self.revision == 1:
            # The restored canonical entity order need not match physical
            # spreadsheet order. Duplicate IDs use the parser's exact index.
            indexed = self.by_index.get(index, [])
            if len(indexed) == 1:
                row = indexed[0]
            else:
                row = self.entity_rows[index] if index < len(self.entity_rows) else {}
        else:
            # After editing, an absent, malformed or ambiguous identity cannot
            # truthfully claim the position of an original physical row.
            row = {}
        return {"row_number": row.get("row_number"), "sheet": row.get("sheet")}

    def row_issues(self, location: dict) -> list[dict]:
        if self.revision != 1:
            return []
        return deepcopy(self.by_location.get(
            (location["row_number"], location["sheet"]), []
        ))

    def global_issues(self, rows: list[dict], select_all: bool) -> list[dict]:
        covered = {(row["row_number"], row["sheet"]) for row in rows}
        # A malformed physical row with no candidate entity cannot silently
        # disappear when the default "all" selection is used.
        return [
            deepcopy(issue) for issue in self.parser_issues
            if issue.get("scope") == "document" or issue.get("row_number") is None
            or (select_all and (issue.get("row_number"), issue.get("sheet")) not in covered)
        ]


@dataclass(slots=True)
class _EntityReview:
    model: PackageEntity | None
    issues: list[dict]
    missing: list[str]


def _inspect_entity(raw_entity: Any, location: dict) -> _EntityReview:
    issues = _raw_entity_issues(raw_entity, **location)
    missing: list[str] = []
    model = None
    try:
        model = PackageEntity.model_validate(raw_entity)
        inspection = inspect_player_entity(model)
        issues.extend(
            _issue(issue.code, issue.path, issue.message, **location)
            for issue in inspection.issues
        )
        missing = list(inspection.missing_fields)
        if not model.valid:
            issues.append(_issue(
                "invalid_bundle", "valid", "This definition is marked invalid", **location
            ))
    except ValidationError as exc:
        issues.extend(_pydantic_issues(exc, **location))
    except (TypeError, ValueError) as exc:
        issues.append(_issue("invalid_entity", None, str(exc), **location))
    return _EntityReview(model, issues, missing)


@dataclass(slots=True)
class StageRowsReview:
    rows: list[dict]
    selected_models: list[PackageEntity]
    selected_blocked: bool
    global_issues: list[dict]


def review_stage_rows(
    state: dict, entities: list[Any], selected: list[str],
    select_all: bool, allow_drafts: bool,
) -> StageRowsReview:
    ids = [source_identity(entity) for entity in entities]
    counts = Counter(value for value in ids if value is not None)
    selected_set = set(selected)
    locations = _StageRowIndex(state)
    rows: list[dict] = []
    selected_models: list[PackageEntity] = []
    selected_blocked = False
    for index, raw_entity in enumerate(entities):
        source_id = ids[index]
        location = locations.location(source_id, index)
        review = _inspect_entity(raw_entity, location)
        if source_id is not None and counts[source_id] > 1:
            review.issues.append(_issue(
                "duplicate_source_identity", "source_entity_id",
                "Every row with this source identity is in conflict", **location
            ))
        review.issues.extend(locations.row_issues(location))
        status = "invalid" if review.issues else ("draft" if review.missing else "ready")
        # Never use an arbitrary JSON value as a hash key for partial selection.
        # The raw candidate still retains the complete malformed ID for repair.
        is_selected = select_all or (source_id is not None and source_id in selected_set)
        rows.append({
            "entity_index": index, "source_entity_id": source_id,
            **location, "selected": is_selected, "status": status,
            "missing_fields": review.missing, "issues": review.issues,
        })
        if is_selected:
            if review.issues or (review.missing and not allow_drafts) or review.model is None:
                selected_blocked = True
            else:
                selected_models.append(review.model)
    return StageRowsReview(
        rows, selected_models, selected_blocked, locations.global_issues(rows, select_all),
    )
