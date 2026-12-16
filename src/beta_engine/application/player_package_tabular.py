"""Lossless data-only CSV/XLSX adapters for Player Package staging.

This module neither validates sporting readiness nor publishes a Package.  A
parse result is an editable candidate; issues must be resolved or excluded by
the authoritative staging service before confirmation.

Table v1 has a manifest row (root document without entities), a field header,
then one entity per row.  Explicit entity_order preserves source ordering after
spreadsheet sorts; physical row positions remain available for errors.
Scalar cells are authoritative.  JSON is restricted
to declared metadata/reference fields.  Object columns contain only {} / null;
the attributes column contains names/order, with values in attr.<name> columns.
No hidden copy of a player can override an edited scalar.

Blank cell = omitted field; \\N = JSON null; \\s = empty text.  A text starting
with an escape or a spreadsheet formula trigger is prefixed with \\s.  These
rules also preserve literal "\\N", zero, false and whitespace.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import zipfile
import zlib
from dataclasses import dataclass
from typing import Any, Literal, TypedDict

from beta_engine.application.player_package_table_types import (
    PlayerTableIssue,
    TableFormatError as _FormatError,
    table_issue as _issue,
)
from beta_engine.application.player_package_xlsx import (
    SHEET_NAME,
    XlsxLimits,
    _column_number,
    read_xlsx,
    write_xlsx,
)
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES


TABLE_MARKER = "squash.player-package.table.v1"
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
MAX_DECODED_CELL_BYTES = MAX_EXPANDED_BYTES
MAX_XML_BYTES = 32 * 1024 * 1024
MAX_PARTS = 128
MAX_ROWS = 10_000
MAX_COLUMNS = 256
MAX_CELLS = 1_200_000
MAX_CELL_CHARACTERS = 32_767
MAX_XML_NODES = 1_000_000
MAX_JSON_DEPTH = 32

_MISSING = object()
_NULL = "\\N"
_TEXT = "\\s"

# Order is a stable authoring contract, independent of input row order.
FIELD_TYPES: dict[str, str] = {
    "entity_order": "integer",
    "source_entity_id": "text",
    "entity_kind": "text",
    "entity_schema_version": "integer",
    "scope": "text",
    "valid": "boolean",
    "references": "json",
    "payload": "object",
    "payload.time_basis": "object",
    "payload.time_basis.schema_version": "text",
    "payload.time_basis.weeks_per_year": "integer",
    "payload.time_basis.season_start_year_week": "integer",
    "payload.given_name": "text",
    "payload.family_name": "text",
    "payload.nickname": "text",
    "payload.birth_year": "integer",
    "payload.birth_year_week": "integer",
    "payload.origin_country_ref": "json",
    "payload.sporting_representation": "object",
    "payload.sporting_representation.kind": "text",
    "payload.sporting_representation.country_ref": "json",
    "payload.sporting_representation.reason_code": "text",
    "payload.handedness": "text",
    "payload.height_cm": "number",
    "payload.weight_kg": "number",
    "payload.play_style": "text",
    "payload.archetype": "text",
    "payload.baseline": "object",
    "payload.baseline.as_of": "object",
    "payload.baseline.as_of.year": "integer",
    "payload.baseline.as_of.year_week": "integer",
    "payload.baseline.attributes": "attribute_order",
    **{f"attr.{name}": "integer" for name in CANONICAL_PLAYER_ATTRIBUTES},
    "payload.baseline.potential_label": "text",
    "payload.baseline.potential_ovr": "integer",
    "payload.baseline.development_timing": "text",
    "payload.baseline.current_form": "integer",
    "payload.baseline.long_term_form_norm": "integer",
    "payload.baseline.match_sharpness": "integer",
    "payload.baseline.long_term_fatigue": "integer",
    "payload.baseline.lifecycle_status": "text",
    "payload.baseline.behaviour_traits": "object",
    "payload.baseline.behaviour_traits.professionalism": "number",
    "payload.baseline.behaviour_traits.ambition": "number",
    "payload.baseline.behaviour_traits.travel_tolerance": "number",
    "payload.baseline.behaviour_traits.schedule_aggression": "number",
    "payload.baseline.behaviour_traits.injury_proneness": "number",
    "payload.baseline.behaviour_traits.resilience": "number",
    "payload.baseline.health_initialization": "text",
    "payload.definition_provenance": "json",
}
PLAYER_TABLE_COLUMNS = tuple(FIELD_TYPES)
_MANIFEST_KEYS = {
    "schema_version", "package_type", "package_id", "source_version",
    "provenance", "explicit_scope", "children", "parent_source_fingerprint",
}


class PlayerTableParseResult(TypedDict):
    document: dict[str, Any] | None
    rows: list[dict[str, Any]]
    issues: list[PlayerTableIssue]
    metadata_present: bool


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"Duplicate JSON key: {key}")
        value[key] = item
    return value


def _json_depth(value: Any, depth: int = 0) -> None:
    if depth > MAX_JSON_DEPTH:
        raise ValueError("JSON nesting exceeds the table limit")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("JSON numbers must be finite")
    if isinstance(value, dict):
        for item in value.values():
            _json_depth(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _json_depth(item, depth + 1)


def _load_json(text: str) -> Any:
    def reject_constant(value: str) -> Any:
        raise ValueError(f"Non-finite JSON value: {value}")

    result = json.loads(text, object_pairs_hook=_json_object, parse_constant=reject_constant)
    _json_depth(result)
    return result


def _encode_text(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("Expected text")
    # Keep the existing reversible formula/literal protection.
    suspicious = (
        not value or value.startswith(("\\", "'"))
        or value.lstrip().startswith(("=", "+", "-", "@"))
        or value[:1] in "\t\r\n"
        or bool(re.match(r"\s*[0-9]", value))
        or value.lower() in ("true", "false")
    )
    return _TEXT + value if suspicious else value


def _encode_integer(value: Any) -> str:
    if type(value) is not int:
        raise ValueError("Expected an integer")
    return str(value)


def _require_number(value: Any) -> Any:
    if type(value) not in (int, float):
        raise ValueError("Expected a finite number")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Expected a finite number")
    return value


def _encode_number(value: Any) -> str:
    return _json(_require_number(value))


def _encode_boolean(value: Any) -> str:
    if type(value) is not bool:
        raise ValueError("Expected true or false")
    return "true" if value else "false"


def _encode_object(value: Any) -> str:
    if not isinstance(value, dict):
        raise ValueError("Expected an object or null")
    return "{}"


_CELL_ENCODERS = {
    "text": _encode_text, "integer": _encode_integer,
    "number": _encode_number, "boolean": _encode_boolean,
    "object": _encode_object,
}


def _encode_cell(value: Any, kind: str) -> str:
    if value is _MISSING:
        return ""
    if value is None:
        return _NULL
    return _CELL_ENCODERS.get(kind, _json)(value)


def _decode_text(text: str) -> str:
    return text[len(_TEXT):] if text.startswith(_TEXT) else text


def _decode_integer(text: str) -> int:
    if not re.fullmatch(r"[+-]?[0-9]+", text.strip()):
        raise ValueError("Expected an integer")
    return int(text)


def _decode_number(text: str) -> Any:
    return _require_number(_load_json(text))


def _decode_boolean(text: str) -> bool:
    value = text.lower()
    if value not in ("true", "false"):
        raise ValueError("Expected true or false")
    return value == "true"


def _decode_object(text: str) -> Any:
    value = _load_json(text)
    if value not in ({}, None):
        raise ValueError("An object marker may contain only {}; edit its field columns")
    return value


def _decode_attribute_order(text: str) -> Any:
    value = _load_json(text)
    if value is None:
        return value
    if not isinstance(value, list) or any(not isinstance(name, str) for name in value):
        raise ValueError("Attribute order must be a JSON array of names or null")
    return value


_CELL_DECODERS = {
    "text": _decode_text, "integer": _decode_integer,
    "number": _decode_number, "boolean": _decode_boolean,
    "object": _decode_object, "attribute_order": _decode_attribute_order,
}


def _decode_cell(text: str, kind: str) -> Any:
    if text == "":
        return _MISSING
    if text == _NULL:
        return None
    return _CELL_DECODERS.get(kind, _load_json)(text)


def _put(
    entity: dict[str, Any], path: str, value: Any, *,
    row: int, sheet: str, issues: list[PlayerTableIssue],
) -> bool:
    target = entity
    parts = path.split(".")
    for part in parts[:-1]:
        if part not in target:
            target[part] = {}
        if not isinstance(target[part], dict):
            issues.append(_issue(
                "container_conflict", "A field has a null or non-object parent; repair the parent first",
                row=row, sheet=sheet, field=path, scope="row",
            ))
            return False
        target = target[part]
    target[parts[-1]] = value
    return True


def _parse_entity(
    cells: dict[str, str], *, row: int, sheet: str,
    issues: list[PlayerTableIssue],
) -> dict[str, Any]:
    entity: dict[str, Any] = {}
    attrs: dict[str, Any] = {}
    order: Any = _MISSING
    # Parent markers always precede their children, even in a reordered header.
    for field in PLAYER_TABLE_COLUMNS:
        raw = cells.get(field, "")
        try:
            value = _decode_cell(raw, FIELD_TYPES[field])
        except (ValueError, TypeError, RecursionError) as exc:
            value = raw  # Retain repairable input; never turn a bad number into zero.
            issues.append(_issue(
                "invalid_cell", str(exc), row=row, sheet=sheet,
                field=field, scope="row",
            ))
        if value is _MISSING:
            continue
        if field == "entity_order":
            continue  # Table structure, never a portable entity field.
        if field.startswith("attr."):
            attrs[field[5:]] = value
        elif field == "payload.baseline.attributes":
            order = value
        else:
            _put(entity, field, value, row=row, sheet=sheet, issues=issues)

    path = "payload.baseline.attributes"
    if order is _MISSING and attrs:
        order = list(attrs)  # Ordered by the single canonical catalogue above.
    if order is not _MISSING:
        if order is None:
            value = None
            if attrs:
                issues.append(_issue(
                    "attribute_order_conflict", "Null attributes cannot also have attribute values",
                    row=row, sheet=sheet, field=path, scope="row",
                ))
        elif isinstance(order, list) and all(isinstance(name, str) for name in order):
            value = []
            seen: set[str] = set()
            for name in order:
                if name in seen or name not in CANONICAL_PLAYER_ATTRIBUTES:
                    issues.append(_issue(
                        "invalid_attribute_order", "Attribute names must be supported and unique",
                        row=row, sheet=sheet, field=path, scope="row",
                    ))
                seen.add(name)
                value.append([name, attrs.get(name)])
            for name, item in attrs.items():
                if name not in seen:
                    value.append([name, item])
                    issues.append(_issue(
                        "attribute_order_conflict", "An attribute value is absent from the declared order",
                        row=row, sheet=sheet, field=f"attr.{name}", scope="row",
                    ))
        else:
            value = order
        _put(entity, path, value, row=row, sheet=sheet, issues=issues)
    return entity


def _duplicate_row_summary(rows: list[int]) -> str:
    sample = ", ".join(map(str, rows[:20]))
    return sample if len(rows) <= 20 else f"{sample}, ... (+{len(rows) - 20} more)"


def _check_table_cells(records: list[tuple[int, list[str]]], header_index: int) -> None:
    if header_index >= len(records):
        return
    header_width = len(records[header_index][1])
    logical_cells = sum(
        max(len(values), header_width) if index > header_index and any(values) else len(values)
        for index, (_, values) in enumerate(records)
    )
    if logical_cells > MAX_CELLS:
        raise _FormatError("table_limit", "The table exceeds the logical cell limit")


def _nonempty_records(records: list[tuple[int, list[str]]]) -> list[tuple[int, list[str]]]:
    first = next((index for index, (_, values) in enumerate(records) if any(values)), len(records))
    return records[first:]


def _manifest(first: list[str]) -> dict[str, Any]:
    if len(first) < 2 or any(first[2:]):
        raise ValueError("The manifest must have exactly two non-empty cells")
    metadata = _load_json(first[1])
    if not isinstance(metadata, dict) or set(metadata) - _MANIFEST_KEYS:
        raise ValueError("The manifest contains unsupported fields or a duplicate entities payload")
    if metadata.get("package_type") != "Player" or metadata.get("children") not in (None, []):
        raise ValueError("The table must describe a leaf Player Package")
    return metadata


def _validated_header(header: list[str], row: int, sheet: str, issues: list[PlayerTableIssue]) -> list[str] | None:
    seen: set[str] = set()
    invalid = False
    for field in header:
        if field in seen or field not in FIELD_TYPES:
            invalid = True
            issues.append(_issue(
                "duplicate_column" if field in seen else "unsupported_column",
                "Columns must be unique supported Player table fields",
                row=row, sheet=sheet, field=field,
            ))
        seen.add(field)
    return None if invalid else header


def _entity_order(cells: dict[str, str]) -> Any:
    raw = cells.get("entity_order", "")
    try:
        return _decode_cell(raw, "integer")
    except (ValueError, TypeError, RecursionError):
        return raw


def _duplicate_id_issues(identities: dict[str, list[int]], sheet: str, issues: list[PlayerTableIssue]) -> None:
    for source_id, rows in identities.items():
        if len(rows) < 2:
            continue
        shown_id = source_id if len(source_id) <= 128 else source_id[:128] + "..."
        message = f"Source identity {shown_id!r} occurs on rows {_duplicate_row_summary(rows)}; resolve the whole group"
        issues.extend(
            _issue("duplicate_source_identity", message,
                   row=row, sheet=sheet, field="source_entity_id", scope="row")
            for row in rows
        )


def _valid_order(value: Any) -> bool:
    return type(value) is int and value >= 0


def _entity_order_issues(orders: list[Any], rows: list[dict], sheet: str,
                         issues: list[PlayerTableIssue]) -> None:
    by_order: dict[int, list[int]] = {}
    for order, row in zip(orders, rows, strict=True):
        row_number = row["row_number"]
        if _valid_order(order):
            by_order.setdefault(order, []).append(row_number)
            continue
        issues.append(_issue(
            "missing_entity_order" if order is _MISSING else "invalid_entity_order",
            "Entity order must be a non-negative integer for every player row, or omitted for every row",
            row=row_number, sheet=sheet, field="entity_order", scope="row",
        ))
    for order, numbers in by_order.items():
        if len(numbers) < 2:
            continue
        message = f"Entity order {order} occurs on rows {_duplicate_row_summary(numbers)}; resolve the whole group"
        issues.extend(
            _issue("duplicate_entity_order", message,
                   row=row, sheet=sheet, field="entity_order", scope="row")
            for row in numbers
        )


@dataclass(slots=True)
class _ParsedRows:
    physical: list[dict[str, Any]]
    players: list[dict[str, Any]]
    orders: list[Any]
    identities: dict[str, list[int]]

    def entities(self, sheet: str, issues: list[PlayerTableIssue]) -> list[dict]:
        _duplicate_id_issues(self.identities, sheet, issues)
        if not any(order is not _MISSING for order in self.orders):
            return [row["entity"] for row in self.players]
        _entity_order_issues(self.orders, self.players, sheet, issues)
        permutation = sorted(range(len(self.players)), key=self._sort_key)
        for entity_index, original_index in enumerate(permutation):
            self.players[original_index]["entity_index"] = entity_index
        return [self.players[index]["entity"] for index in permutation]

    def _sort_key(self, index: int) -> tuple:
        order = self.orders[index]
        return (0, order, index) if _valid_order(order) else (1, index, index)


def _parse_rows(records: list[tuple[int, list[str]]], header: list[str], sheet: str,
                issues: list[PlayerTableIssue]) -> _ParsedRows:
    result = _ParsedRows([], [], [], {})
    for row_number, values in records:
        if not any(values):
            result.physical.append({"row_number": row_number, "sheet": sheet, "cells": {}, "entity": None})
            continue
        extra = values[len(header):]
        if any(extra):
            issues.append(_issue(
                "extra_cells", "The row has data outside the declared columns",
                row=row_number, sheet=sheet, field=None, scope="row",
            ))
        cells = {field: values[index] if index < len(values) else "" for index, field in enumerate(header)}
        entity = _parse_entity(cells, row=row_number, sheet=sheet, issues=issues)
        record = {
            "row_number": row_number, "sheet": sheet, "cells": cells,
            "extra_cells": extra, "entity": entity,
            "entity_index": len(result.players),
        }
        result.physical.append(record)
        result.players.append(record)
        result.orders.append(_entity_order(cells))
        source_id = entity.get("source_entity_id")
        if isinstance(source_id, str) and source_id:
            result.identities.setdefault(source_id, []).append(row_number)
    return result


def _table_result(
    records: list[tuple[int, list[str]]], sheet: str,
    issues: list[PlayerTableIssue],
) -> PlayerTableParseResult:
    result: PlayerTableParseResult = {
        "document": None, "rows": [], "issues": issues, "metadata_present": False,
    }
    records = _nonempty_records(records)
    if not records:
        issues.append(_issue("empty_table", "The table has no header", sheet=sheet))
        return result

    metadata: dict[str, Any] = {}
    manifest_row, first = records[0]
    if first and first[0] == TABLE_MARKER:
        result["metadata_present"] = True
        try:
            metadata = _manifest(first)
        except (ValueError, TypeError, RecursionError) as exc:
            issues.append(_issue("invalid_manifest", str(exc), row=manifest_row, sheet=sheet, field="manifest"))
            return result
        records = records[1:]
    else:
        issues.append(_issue(
            "missing_metadata",
            "Choose or create a source namespace and freeze source identities before publishing this external table",
            row=manifest_row, sheet=sheet, field="manifest",
        ))

    if not records:
        issues.append(_issue("missing_header", "The field header is missing", sheet=sheet))
        return result
    header_row, header = records[0]
    while header and header[-1] == "":
        header = header[:-1]
    if not header or len(header) > MAX_COLUMNS:
        issues.append(_issue("invalid_header", "The field header is empty or too wide", row=header_row, sheet=sheet))
        return result
    if _validated_header(header, header_row, sheet, issues) is None:
        result["rows"] = [
            {"row_number": n, "sheet": sheet, "cells": list(values), "entity": None}
            for n, values in records[1:]
        ]
        return result
    parsed = _parse_rows(records[1:], header, sheet, issues)
    result["rows"] = parsed.physical
    result["document"] = {**metadata, "entities": parsed.entities(sheet, issues)}
    return result


def _read_csv(data: bytes) -> list[tuple[int, list[str]]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise _FormatError("invalid_encoding", "CSV must be UTF-8") from exc
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    records: list[tuple[int, list[str]]] = []
    try:
        while True:
            row_number = reader.line_num + 1
            try:
                row = next(reader)
            except StopIteration:
                break
            if len(records) >= MAX_ROWS + 2 or len(row) > MAX_COLUMNS:
                raise _FormatError("table_limit", "The table exceeds the row or column limit")
            if any(len(cell) > MAX_CELL_CHARACTERS for cell in row):
                raise _FormatError("cell_limit", f"A cell at row {row_number} exceeds the text limit")
            records.append((row_number, row))
    except csv.Error as exc:
        raise _FormatError("invalid_csv", f"CSV cannot be parsed near physical line {reader.line_num}: {exc}") from exc
    return records


def _xlsx_limits() -> XlsxLimits:
    return XlsxLimits(
        max_xml_bytes=MAX_XML_BYTES, max_expanded_bytes=MAX_EXPANDED_BYTES,
        max_parts=MAX_PARTS, max_rows=MAX_ROWS, max_columns=MAX_COLUMNS,
        max_cells=MAX_CELLS, max_cell_characters=MAX_CELL_CHARACTERS,
        max_xml_nodes=MAX_XML_NODES, max_decoded_cell_bytes=MAX_DECODED_CELL_BYTES,
    )


def _localize_table_issues(records: list[tuple[int, list[str]]], issues: list[PlayerTableIssue]) -> None:
    header_index = 1 if records and records[0][1] and records[0][1][0] == TABLE_MARKER else 0
    _check_table_cells(records, header_index)
    if not records:
        return
    header_number, headers = records[min(header_index, len(records) - 1)]
    for issue in issues:
        if issue["row_number"] is not None and issue["row_number"] <= header_number:
            issue["scope"] = "document"
        field = issue["field"]
        if not field or not re.fullmatch(r"[A-Z]{1,3}", field):
            continue
        index = _column_number(field) - 1
        if index < len(headers):
            issue["field"] = headers[index]


def parse_player_table(data: bytes, format: Literal["csv", "xlsx"]) -> PlayerTableParseResult:
    """Parse without writing state. An issue-free result is not sporting approval."""
    issues: list[PlayerTableIssue] = []
    empty: PlayerTableParseResult = {
        "document": None, "rows": [], "issues": issues, "metadata_present": False,
    }
    if not isinstance(data, bytes):
        issues.append(_issue("invalid_input", "The upload must be bytes"))
        return empty
    if len(data) > MAX_INPUT_BYTES:
        issues.append(_issue("upload_limit", "The upload exceeds the input size limit"))
        return empty
    try:
        if format == "csv":
            sheet, records = "CSV", _read_csv(data)
        elif format == "xlsx":
            sheet, records = read_xlsx(data, issues, _xlsx_limits())
        else:
            raise _FormatError("unsupported_format", "Only CSV and XLSX are supported")
        # Translate worksheet coordinates to actual field names and correctly
        # classify formula/header errors before partial row selection is possible.
        records = _nonempty_records(records)
        _localize_table_issues(records, issues)
        return _table_result(records, sheet, issues)
    except _FormatError as exc:
        issues.append(_issue(exc.code, str(exc)))
    except (zipfile.BadZipFile, zlib.error, UnicodeError, OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        issues.append(_issue("invalid_xlsx" if format == "xlsx" else "invalid_table", f"The upload cannot be read: {exc}"))
    return empty


def _flatten_entity(entity: dict[str, Any]) -> dict[str, Any]:
    flat: dict[str, Any] = {}

    def walk(value: Any, path: str) -> None:
        kind = FIELD_TYPES.get(path)
        if kind is None:
            raise ValueError(f"Unsupported Player table field: {path}")
        if kind == "attribute_order":
            if value is None:
                flat[path] = None
                return
            if not isinstance(value, (list, tuple)):
                raise ValueError("Attributes must be an array of name/value pairs")
            order: list[str] = []
            for item in value:
                if not isinstance(item, (list, tuple)) or len(item) != 2:
                    raise ValueError("Attributes must be name/value pairs")
                name, score = item
                if not isinstance(name, str) or name not in CANONICAL_PLAYER_ATTRIBUTES or name in order:
                    raise ValueError("Attribute names must be supported and unique")
                order.append(name)
                flat[f"attr.{name}"] = score
            flat[path] = order
        elif kind == "object" and isinstance(value, dict):
            flat[path] = {}
            for key, child in value.items():
                walk(child, f"{path}.{key}")
        else:
            flat[path] = value

    if not isinstance(entity, dict):
        raise ValueError("Player entities must be objects")
    for key, value in entity.items():
        if key == "entity_order":
            raise ValueError("entity_order is table metadata, not a Package entity field")
        walk(value, key)
    return flat


def _export_records(document: Any) -> list[list[str]]:
    if hasattr(document, "model_dump"):
        document = document.model_dump(mode="json")
    if not isinstance(document, dict):
        raise ValueError("A canonical Player document is required")
    if set(document) - (_MANIFEST_KEYS | {"entities"}):
        raise ValueError("Unsupported root fields in Player document")
    if document.get("package_type") != "Player" or document.get("children") not in (None, [], ()):
        raise ValueError("Only leaf Player documents can be exported as a player table")
    entities = document.get("entities")
    if not isinstance(entities, (list, tuple)) or len(entities) > MAX_ROWS:
        raise ValueError("The Player entity list is missing or exceeds the table limit")
    metadata = {key: value for key, value in document.items() if key != "entities"}
    records = [[TABLE_MARKER, _json(metadata)], list(PLAYER_TABLE_COLUMNS)]
    for entity_order, entity in enumerate(entities):
        values = _flatten_entity(entity)
        values["entity_order"] = entity_order
        row: list[str] = []
        for field in PLAYER_TABLE_COLUMNS:
            try:
                row.append(_encode_cell(values.get(field, _MISSING), FIELD_TYPES[field]))
            except (ValueError, TypeError) as exc:
                raise ValueError(f"{field}: {exc}") from exc
        records.append(row)
    _check_table_cells(list(enumerate(records, start=1)), 1)
    if any(len(cell) > MAX_CELL_CHARACTERS for row in records for cell in row):
        raise ValueError("A table cell exceeds the text limit")
    if sum(len(cell.encode("utf-8")) for row in records for cell in row) > MAX_DECODED_CELL_BYTES:
        raise ValueError("The table exceeds the decoded cell text size limit")
    return records


def export_player_table(document: Any, format: Literal["csv", "xlsx"]) -> bytes:
    """Export a complete canonical leaf definition, never a live Run snapshot."""
    records = _export_records(document)
    if format == "csv":
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\r\n")
        writer.writerows(records)
        data = output.getvalue().encode("utf-8")
    elif format == "xlsx":
        data = write_xlsx(records, MAX_XML_BYTES)
    else:
        raise ValueError("Only CSV and XLSX are supported")
    if len(data) > MAX_INPUT_BYTES:
        raise ValueError("The exported table exceeds the input size limit")
    return data
