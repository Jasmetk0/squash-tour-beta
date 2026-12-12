"""Pure input preparation and explicit JSON field edits for Player sources.

The service retains exclusive ownership of transactions, immutable revisions,
and publication receipts. These helpers never write a database or Run.
"""
from __future__ import annotations

import hashlib
import json
import math
from copy import deepcopy
from typing import Any, Callable

from beta_engine.application.player_package_source_review import _issue


STAGE_SCHEMA = "player_package_stage.v1"
MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_JSON_DEPTH = 64


class PlayerPackageSourceError(ValueError):
    """Stable API-facing error code; transport decides localization/status."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _check_json_depth(value: Any) -> None:
    """Bound untrusted nesting iteratively before recursive validation/copying."""
    pending = [(value, 0)]
    while pending:
        current, depth = pending.pop()
        if depth > MAX_JSON_DEPTH:
            raise PlayerPackageSourceError(
                "json_too_deep", f"JSON nesting exceeds {MAX_JSON_DEPTH} levels"
            )
        if isinstance(current, str):
            # JSON permits escaped lone surrogates, while canonical UTF-8 bytes
            # and SQLite text do not. Keep valid Unicode unchanged.
            try:
                current.encode("utf-8")
            except UnicodeEncodeError as exc:
                raise PlayerPackageSourceError(
                    "invalid_unicode", "JSON text contains an unpaired Unicode surrogate"
                ) from exc
        elif isinstance(current, float) and not math.isfinite(current):
            raise PlayerPackageSourceError("invalid_json", "JSON numbers must be finite")
        elif isinstance(current, dict):
            for key, child in current.items():
                pending.extend(((key, depth + 1), (child, depth + 1)))
        elif isinstance(current, (list, tuple)):
            pending.extend((child, depth + 1) for child in current)


def _json(value: Any) -> str:
    try:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False
        )
    except RecursionError as exc:
        raise PlayerPackageSourceError(
            "json_too_deep", "JSON nesting exceeds the supported depth"
        ) from exc
    except (TypeError, ValueError) as exc:
        raise PlayerPackageSourceError("invalid_json", str(exc)) from exc


def _duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _parse_json(data: bytes) -> dict:
    try:
        value = json.loads(
            data.decode("utf-8-sig"), object_pairs_hook=_duplicate_keys,
            parse_constant=lambda value: (_ for _ in ()).throw(
                ValueError(f"Non-finite JSON value: {value}")
            ),
        )
        if not isinstance(value, dict):
            raise ValueError("A Player Package must be a JSON object")
        _check_json_depth(value)
        return {"document": value, "rows": [], "issues": [], "metadata_present": True}
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        return {
            "document": None, "rows": [],
            "issues": [_issue("invalid_json", None, str(exc))],
            "metadata_present": True,
        }


def _upload_bytes(data: bytes | str | dict, format: str) -> bytes:
    if format not in {"json", "csv", "xlsx"}:
        raise PlayerPackageSourceError("unsupported_format", "Use JSON, CSV or XLSX")
    if isinstance(data, dict):
        if format != "json":
            raise PlayerPackageSourceError("invalid_input", "Object input requires JSON")
        _check_json_depth(data)
        data = _json(data).encode("utf-8")
    elif isinstance(data, str):
        data = data.encode("utf-8")
    if not isinstance(data, bytes):
        raise PlayerPackageSourceError("invalid_input", "Input must be file bytes")
    if len(data) > MAX_INPUT_BYTES:
        raise PlayerPackageSourceError("input_too_large", "Player input exceeds 20 MiB")
    return data


def _parse_upload(data: bytes, format: str) -> dict:
    if format == "json":
        return _parse_json(data)
    from beta_engine.application.player_package_tabular import parse_player_table
    try:
        parsed = parse_player_table(data, format)
        _check_json_depth(parsed)
        return parsed
    except (PlayerPackageSourceError, RecursionError) as exc:
        return {
            "document": None, "rows": [],
            "issues": [_issue(getattr(exc, "code", "json_too_deep"), None, str(exc))],
            "metadata_present": True,
        }


def _author_table_namespace(document: dict, id_factory: Callable[[], str]) -> tuple[dict, list[dict]]:
    # Allocate identities once, in the same canonical order as the candidate.
    package_id = "players-" + id_factory()
    authored = {
        "schema_version": 1, "package_type": "Player",
        "package_id": package_id, "source_version": 1,
        "parent_source_fingerprint": None,
        "provenance": {"origin": "table_authoring"},
        "explicit_scope": ["players"], "children": [],
        "entities": document.get("entities", []),
    }
    assignments = [{"field": "package_id", "value": package_id}]
    for index, entity in enumerate(authored["entities"]):
        if not isinstance(entity, dict) or entity.get("source_entity_id"):
            continue
        source_id = "player-" + id_factory()
        entity["source_entity_id"] = source_id
        assignments.append({"field": f"entities.{index}.source_entity_id", "value": source_id})
    return authored, assignments


def _candidate_at(document: Any, index: Any) -> dict | None:
    if not isinstance(document, dict) or type(index) is not int:
        return None
    entities = document.get("entities", [])
    if not 0 <= index < len(entities):
        return None
    entity = entities[index]
    return entity if isinstance(entity, dict) else None


def _bind_original_rows(parsed: dict, document: dict | None) -> list[dict]:
    rows = deepcopy(parsed.get("rows", []))
    entity_index = 0
    for index, row in enumerate(rows):
        row["staging_row_id"] = f"row-{index + 1}"
        if not isinstance(row.get("entity"), dict):
            continue
        candidate = _candidate_at(document, row.get("entity_index", entity_index))
        if candidate is not None:
            row["entity"]["source_entity_id"] = candidate.get("source_entity_id")
        entity_index += 1
    return rows


def prepare_stage(data: bytes | str | dict, format: str, id_factory: Callable[[], str]) -> dict:
    raw = _upload_bytes(data, format)
    parsed = _parse_upload(raw, format)
    document = deepcopy(parsed.get("document"))
    issues = deepcopy(parsed.get("issues", []))
    assignments = []
    if not parsed.get("metadata_present", True) and isinstance(document, dict):
        document, assignments = _author_table_namespace(document, id_factory)
        issues = [issue for issue in issues if issue.get("code") != "missing_metadata"]
    rows = _bind_original_rows(parsed, document)
    return {
        "schema_version": STAGE_SCHEMA,
        "stage_id": id_factory(), "revision": 1,
        "previous_fingerprint": None, "format": format,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "document": document, "rows": rows, "issues": issues,
        "identity_assignments": assignments,
    }


def validate_edit_batch(edits: list[dict]) -> None:
    if not isinstance(edits, list) or len(edits) > 10000:
        raise PlayerPackageSourceError(
            "invalid_edits", "Use an array of at most 10000 field edits"
        )
    _check_json_depth(edits)
    _json(edits)


def _edit_path(edit: dict) -> list[str | int]:
    if not isinstance(edit, dict) or set(edit) - {"path", "value", "remove"}:
        raise PlayerPackageSourceError("invalid_edits", "Invalid field edit")
    path = edit.get("path")
    if not isinstance(path, list) or not 1 <= len(path) <= MAX_JSON_DEPTH:
        raise PlayerPackageSourceError("invalid_edits", "Invalid field edit")
    if any(type(key) not in (str, int) for key in path):
        raise PlayerPackageSourceError("invalid_edits", "Invalid field edit")
    return path


def _remove_requested(edit: dict) -> bool:
    remove = edit.get("remove", False)
    if type(remove) is not bool:
        raise PlayerPackageSourceError("invalid_edits", "Invalid field edit")
    if remove == ("value" in edit):
        raise PlayerPackageSourceError(
            "invalid_edits", "Supply either a replacement value or remove=true"
        )
    return remove


def _array_index(parent: Any, key: Any) -> bool:
    return isinstance(parent, list) and type(key) is int and 0 <= key < len(parent)


def _object_key(parent: Any, key: Any) -> bool:
    return isinstance(parent, dict) and type(key) is str


def _edit_parent(document: dict, path: list[str | int]) -> Any:
    parent = document
    for key in path[:-1]:
        if _array_index(parent, key):
            parent = parent[key]
        elif _object_key(parent, key) and key in parent:
            parent = parent[key]
        else:
            raise PlayerPackageSourceError(
                "invalid_edit_path", "An intermediate field does not exist"
            )
    return parent


def _apply_edit(document: dict, edit: dict) -> None:
    path = _edit_path(edit)
    remove = _remove_requested(edit)
    parent = _edit_parent(document, path)
    key = path[-1]
    if not (_object_key(parent, key) or _array_index(parent, key)):
        raise PlayerPackageSourceError(
            "invalid_edit_path", "The target field or array index is invalid"
        )
    if remove:
        if isinstance(parent, dict) and key not in parent:
            raise PlayerPackageSourceError(
                "invalid_edit_path", "The removed field does not exist"
            )
        del parent[key]
    else:
        parent[key] = deepcopy(edit["value"])


def apply_field_edits(document: dict, edits: list[dict]) -> None:
    """Apply ordered edits only to a detached candidate; never write history."""
    for edit in edits:
        _apply_edit(document, edit)


def _edited_column(entity: Any, path: list) -> str | None:
    if path[:3] != ["payload", "baseline", "attributes"]:
        return ".".join(path) if all(type(part) is str and "." not in part for part in path) else None
    if len(path) != 5 or type(path[3]) is not int or path[4] != 1:
        return None
    try:
        name = entity["payload"]["baseline"]["attributes"][path[3]][0]
    except (TypeError, KeyError, IndexError):
        return None
    return f"attr.{name}" if isinstance(name, str) else None


def _cell_snapshot(value, path):
    for key in path:
        if not (_array_index(value, key) or (_object_key(value, key) and key in value)):
            return None
        value = value[key]
    return _json(value)


def _repaired_cells(stage, edits, pending):
    paths = {tuple(edit["path"]) for edit in edits if edit["path"][0] == "entities"}
    if any(len(path) < 3 for path in paths):
        raise PlayerPackageSourceError(
            "invalid_edit_path", "Use full JSON repair to restructure a table with errors"
        )
    originals = {row["entity_index"]: row["entity"] for row in stage["rows"] if "entity_index" in row}
    repaired = set()
    for _, index, *path in paths:
        entity = stage["document"]["entities"][index]
        column = _edited_column(entity, path)
        if (index, column) not in pending or index not in originals:
            continue
        if _cell_snapshot(originals[index], path) != _cell_snapshot(entity, path):
            repaired.add((index, column))
    return repaired


def pending_table_issues(stage: dict, edits: list[dict]) -> list[dict]:
    """Only explicit cell repairs supersede their parser diagnostics.

    Structural conflicts (including data outside the header) have no single
    JSON field to repair. They require the existing full-document review.
    Physical positions use the parser's restored entity order, not file order.
    """
    if not stage["issues"]:
        return []
    positions = {
        (row["sheet"], row["row_number"]): row["entity_index"]
        for row in stage["rows"] if "entity_index" in row
    }
    cell_codes = {"invalid_cell", "formula_not_allowed", "unsupported_cell_type", "date_cell_not_supported"}
    pending = {
        (positions.get((issue.get("sheet"), issue.get("row_number"))), issue.get("field"))
        for issue in stage["issues"] if issue["code"] in cell_codes
    }
    repaired = _repaired_cells(stage, edits, pending)
    remaining = []
    for issue in stage["issues"]:
        # Duplicate IDs are checked again against the entire edited document.
        if issue["code"] == "duplicate_source_identity":
            continue
        index = positions.get((issue.get("sheet"), issue.get("row_number")))
        key = (index, issue.get("field"))
        if issue["code"] in cell_codes and key in repaired:
            continue
        remaining.append(issue)
    return remaining
