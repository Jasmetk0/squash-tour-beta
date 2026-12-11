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
import posixpath
import re
import zipfile
from typing import Any, Literal, TypedDict
from xml.etree import ElementTree as ET

from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES


TABLE_MARKER = "squash.player-package.table.v1"
SHEET_NAME = "Players"
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
MAX_XML_BYTES = 32 * 1024 * 1024
MAX_PARTS = 128
MAX_ROWS = 10_000
MAX_COLUMNS = 256
MAX_CELLS = 1_200_000
MAX_CELL_CHARACTERS = 32_767
MAX_XML_NODES = 1_000_000
MAX_JSON_DEPTH = 32

_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
_DOC_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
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


class PlayerTableIssue(TypedDict):
    row_number: int | None
    sheet: str | None
    field: str | None
    code: str
    message: str
    scope: Literal["document", "row"]


class PlayerTableParseResult(TypedDict):
    document: dict[str, Any] | None
    rows: list[dict[str, Any]]
    issues: list[PlayerTableIssue]
    metadata_present: bool


class _FormatError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _issue(
    code: str, message: str, *, row: int | None = None,
    sheet: str | None = None, field: str | None = None,
    scope: Literal["document", "row"] = "document",
) -> PlayerTableIssue:
    return {
        "row_number": row, "sheet": sheet, "field": field,
        "code": code, "message": message, "scope": scope,
    }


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


def _encode_cell(value: Any, kind: str) -> str:
    if value is _MISSING:
        return ""
    if value is None:
        return _NULL
    if kind == "text":
        if not isinstance(value, str):
            raise ValueError("Expected text")
        # Prefixing all suspicious text is reversible; no formula is exported.
        suspicious = (
            not value or value.startswith(("\\", "'"))
            or value.lstrip().startswith(("=", "+", "-", "@"))
            or value[:1] in "\t\r\n"
            or bool(re.match(r"\s*[0-9]", value))
            or value.lower() in ("true", "false")
        )
        return _TEXT + value if suspicious else value
    if kind == "integer":
        if type(value) is not int:
            raise ValueError("Expected an integer")
        return str(value)
    if kind == "number":
        if type(value) not in (int, float) or (isinstance(value, float) and not math.isfinite(value)):
            raise ValueError("Expected a finite number")
        return _json(value)
    if kind == "boolean":
        if type(value) is not bool:
            raise ValueError("Expected true or false")
        return "true" if value else "false"
    if kind == "object":
        if not isinstance(value, dict):
            raise ValueError("Expected an object or null")
        return "{}"
    return _json(value)


def _decode_cell(text: str, kind: str) -> Any:
    if text == "":
        return _MISSING
    if text == _NULL:
        return None
    if kind == "text":
        return text[len(_TEXT):] if text.startswith(_TEXT) else text
    if kind == "integer":
        if not re.fullmatch(r"[+-]?[0-9]+", text.strip()):
            raise ValueError("Expected an integer")
        return int(text)
    if kind == "number":
        value = _load_json(text)
        if type(value) not in (int, float) or (isinstance(value, float) and not math.isfinite(value)):
            raise ValueError("Expected a finite number")
        return value
    if kind == "boolean":
        if text.lower() not in ("true", "false"):
            raise ValueError("Expected true or false")
        return text.lower() == "true"
    value = _load_json(text)
    if kind == "object" and value not in ({}, None):
        raise ValueError("An object marker may contain only {}; edit its field columns")
    if kind == "attribute_order":
        if value is not None and (not isinstance(value, list) or any(not isinstance(name, str) for name in value)):
            raise ValueError("Attribute order must be a JSON array of names or null")
    return value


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


def _table_result(
    records: list[tuple[int, list[str]]], sheet: str,
    issues: list[PlayerTableIssue],
) -> PlayerTableParseResult:
    result: PlayerTableParseResult = {
        "document": None, "rows": [], "issues": issues, "metadata_present": False,
    }
    # Empty physical rows carry no entity, but retain their positions in rows.
    while records and not any(records[0][1]):
        records = records[1:]
    if not records:
        issues.append(_issue("empty_table", "The table has no header", sheet=sheet))
        return result

    metadata: dict[str, Any] = {}
    manifest_row, first = records[0]
    if first and first[0] == TABLE_MARKER:
        result["metadata_present"] = True
        try:
            if len(first) < 2 or any(first[2:]):
                raise ValueError("The manifest must have exactly two non-empty cells")
            metadata = _load_json(first[1])
            if not isinstance(metadata, dict) or set(metadata) - _MANIFEST_KEYS:
                raise ValueError("The manifest contains unsupported fields or a duplicate entities payload")
            if metadata.get("package_type") != "Player" or metadata.get("children") not in (None, []):
                raise ValueError("The table must describe a leaf Player Package")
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
    # XLSX can include trailing empty styled cells; they do not name a column.
    while header and header[-1] == "":
        header = header[:-1]
    if not header or len(header) > MAX_COLUMNS:
        issues.append(_issue("invalid_header", "The field header is empty or too wide", row=header_row, sheet=sheet))
        return result
    invalid_header = False
    seen_headers: set[str] = set()
    for field in header:
        if field in seen_headers or field not in FIELD_TYPES:
            invalid_header = True
            issues.append(_issue(
                "duplicate_column" if field in seen_headers else "unsupported_column",
                "Columns must be unique supported Player table fields",
                row=header_row, sheet=sheet, field=field,
            ))
        seen_headers.add(field)
    if invalid_header:
        result["rows"] = [
            {"row_number": n, "sheet": sheet, "cells": list(values), "entity": None}
            for n, values in records[1:]
        ]
        return result

    entities: list[dict[str, Any]] = []
    orders: list[Any] = []
    player_rows: list[dict[str, Any]] = []
    identities: dict[str, list[int]] = {}
    for row_number, values in records[1:]:
        if not any(values):
            result["rows"].append({"row_number": row_number, "sheet": sheet, "cells": {}, "entity": None})
            continue
        if any(values[len(header):]):
            issues.append(_issue(
                "extra_cells", "The row has data outside the declared columns",
                row=row_number, sheet=sheet, field=None, scope="row",
            ))
        cells = {field: values[index] if index < len(values) else "" for index, field in enumerate(header)}
        entity = _parse_entity(cells, row=row_number, sheet=sheet, issues=issues)
        try:
            entity_order = _decode_cell(cells.get("entity_order", ""), "integer")
        except (ValueError, TypeError, RecursionError):
            entity_order = cells.get("entity_order", "")
        orders.append(entity_order)
        row_record = {
            "row_number": row_number, "sheet": sheet, "cells": cells,
            "extra_cells": values[len(header):], "entity": entity,
            "entity_index": len(entities),
        }
        result["rows"].append(row_record)
        player_rows.append(row_record)
        entities.append(entity)
        source_id = entity.get("source_entity_id")
        if isinstance(source_id, str) and source_id:
            identities.setdefault(source_id, []).append(row_number)
    for source_id, rows in identities.items():
        if len(rows) > 1:
            for row in rows:
                issues.append(_issue(
                    "duplicate_source_identity",
                    f"Source identity {source_id!r} occurs on rows {', '.join(map(str, rows))}; resolve the whole group",
                    row=row, sheet=sheet, field="source_entity_id", scope="row",
                ))
    if any(order is not _MISSING for order in orders):
        by_order: dict[int, list[int]] = {}
        for index, order in enumerate(orders):
            row_number = player_rows[index]["row_number"]
            if type(order) is not int or order < 0:
                issues.append(_issue(
                    "missing_entity_order" if order is _MISSING else "invalid_entity_order",
                    "Entity order must be a non-negative integer for every player row, or omitted for every row",
                    row=row_number, sheet=sheet, field="entity_order", scope="row",
                ))
            else:
                by_order.setdefault(order, []).append(row_number)
        for order, rows in by_order.items():
            if len(rows) > 1:
                for row_number in rows:
                    issues.append(_issue(
                        "duplicate_entity_order",
                        f"Entity order {order} occurs on rows {', '.join(map(str, rows))}; resolve the whole group",
                        row=row_number, sheet=sheet, field="entity_order", scope="row",
                    ))
        permutation = sorted(range(len(entities)), key=lambda index: (
            (0, orders[index], index) if type(orders[index]) is int and orders[index] >= 0
            else (1, index, index)
        ))
        entities = [entities[index] for index in permutation]
        for entity_index, original_index in enumerate(permutation):
            player_rows[original_index]["entity_index"] = entity_index
    result["document"] = {**metadata, "entities": entities}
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


def _xml(archive: zipfile.ZipFile, name: str) -> ET.Element:
    try:
        info = archive.getinfo(name)
    except KeyError as exc:
        raise _FormatError("invalid_xlsx", f"Required XLSX part is missing: {name}") from exc
    if info.file_size > MAX_XML_BYTES:
        raise _FormatError("xlsx_limit", "An XML part exceeds the expanded size limit")
    with archive.open(info) as handle:
        raw = handle.read(MAX_XML_BYTES + 1)
    if len(raw) > MAX_XML_BYTES:
        raise _FormatError("xlsx_limit", "An XML part exceeds the expanded size limit")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise _FormatError("unsupported_xml_encoding", "XLSX XML parts must use UTF-8") from exc
    if "\x00" in text or re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", text, re.IGNORECASE):
        raise _FormatError("unsafe_xml", "DTD and entity declarations are not supported")
    declaration = re.match(r"\s*<\?xml[^?]*encoding\s*=\s*['\"]([^'\"]+)", text, re.IGNORECASE)
    if declaration and declaration.group(1).lower().replace("-", "") != "utf8":
        raise _FormatError("unsupported_xml_encoding", "XLSX XML parts must use UTF-8")
    try:
        parser = ET.iterparse(io.StringIO(text), events=("start", "end"))
        count = depth = 0
        for event, _node in parser:
            if event == "start":
                count += 1
                depth += 1
                if count > MAX_XML_NODES or depth > 64:
                    raise _FormatError("xlsx_limit", "An XML part exceeds the node or nesting limit")
            else:
                depth -= 1
        return parser.root
    except _FormatError:
        raise
    except (ET.ParseError, ValueError) as exc:
        raise _FormatError("invalid_xml", f"Malformed XLSX XML part: {name}") from exc


def _sheet_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    if node.find(f".//{{{_MAIN}}}rPh") is not None:
        raise _FormatError("unsupported_rich_text", "Phonetic rich-text annotations are not supported")
    text = "".join(item.text or "" for item in node.iter(f"{{{_MAIN}}}t"))
    text = re.sub(r"_x([0-9A-Fa-f]{4})_", lambda match: chr(int(match.group(1), 16)), text)
    # Spreadsheet escapes may encode a UTF-16 surrogate pair.
    try:
        return text.encode("utf-16-le", errors="surrogatepass").decode("utf-16-le")
    except UnicodeDecodeError as exc:
        raise _FormatError("invalid_text", "Unpaired Unicode surrogate in XLSX text") from exc


def _column_number(label: str) -> int:
    result = 0
    for char in label:
        result = result * 26 + ord(char) - ord("A") + 1
    return result


def _date_styles(archive: zipfile.ZipFile) -> set[int]:
    if "xl/styles.xml" not in archive.namelist():
        return set()
    root = _xml(archive, "xl/styles.xml")
    formats: dict[int, str] = {}
    for item in root.findall(f"{{{_MAIN}}}numFmts/{{{_MAIN}}}numFmt"):
        formats[int(item.attrib["numFmtId"])] = item.attrib.get("formatCode", "")
    result: set[int] = set()
    for index, item in enumerate(root.findall(f"{{{_MAIN}}}cellXfs/{{{_MAIN}}}xf")):
        format_id = int(item.attrib.get("numFmtId", "0"))
        code = re.sub(r'"[^"]*"|\\.|_(.)|\*(.)', "", formats.get(format_id, ""))
        code = re.sub(r"\[(?![hms]+\])[^\]]*\]", "", code, flags=re.IGNORECASE)
        date_like = bool(re.search(r"[ymdhis]", code, re.IGNORECASE))
        if format_id in {*range(14, 23), *range(27, 37), 45, 46, 47, *range(50, 59)} or date_like:
            result.add(index)
    return result


def _read_xlsx(data: bytes, issues: list[PlayerTableIssue]) -> tuple[str, list[tuple[int, list[str]]]]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(entries) > MAX_PARTS or len(names) != len(set(names)):
            raise _FormatError("xlsx_limit", "Too many or duplicate XLSX ZIP parts")
        if sum(entry.file_size for entry in entries) > MAX_EXPANDED_BYTES:
            raise _FormatError("xlsx_limit", "The workbook exceeds the expanded size limit")
        for entry in entries:
            name = entry.filename
            parts = name.rstrip("/").split("/")
            if name.startswith("/") or "\\" in name or any(part in ("", ".", "..") for part in parts):
                raise _FormatError("unsafe_zip_path", "Unsafe XLSX ZIP part path")
            if entry.flag_bits & 1 or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise _FormatError("unsupported_zip", "Encrypted or unsupported ZIP compression")
            if re.search(r"(vba|macros?|activex|embeddings|externallinks|connections)", name, re.IGNORECASE):
                raise _FormatError("active_content", "Macros, embedded objects and external data are not supported")
            if name.endswith(".rels"):
                rels = _xml(archive, name)
                for rel in rels:
                    if rel.attrib.get("TargetMode", "").lower() == "external":
                        raise _FormatError("external_relationship", "External XLSX relationships are not supported")
                    target = rel.attrib.get("Target", "")
                    if "://" in target or target.startswith("//"):
                        raise _FormatError("external_relationship", "External XLSX relationships are not supported")
        content_types = _xml(archive, "[Content_Types].xml")
        if any(re.search(r"macro|vba|activex|oleobject", node.attrib.get("ContentType", ""), re.IGNORECASE) for node in content_types):
            raise _FormatError("active_content", "Active workbook content is not supported")
        workbook = _xml(archive, "xl/workbook.xml")
        if workbook.tag != f"{{{_MAIN}}}workbook":
            raise _FormatError("unsupported_xlsx", "Unsupported spreadsheet XML namespace")
        sheets = workbook.findall(f"{{{_MAIN}}}sheets/{{{_MAIN}}}sheet")
        if len(sheets) != 1 or sheets[0].attrib.get("state", "visible") != "visible":
            raise _FormatError("unsupported_sheets", "Use one visible data worksheet; other sheets are not silently ignored")
        sheet = sheets[0].attrib.get("name", SHEET_NAME)
        sheet_id = sheets[0].attrib.get(f"{{{_DOC_REL}}}id")
        relationships = _xml(archive, "xl/_rels/workbook.xml.rels")
        matching = [rel for rel in relationships if rel.attrib.get("Id") == sheet_id]
        if len(matching) != 1 or not matching[0].attrib.get("Type", "").endswith("/worksheet"):
            raise _FormatError("invalid_xlsx", "The worksheet relationship is missing or ambiguous")
        target = matching[0].attrib.get("Target", "")
        path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
        if not path.startswith("xl/") or ".." in path.split("/"):
            raise _FormatError("unsafe_zip_path", "Unsafe worksheet relationship")
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            shared_root = _xml(archive, "xl/sharedStrings.xml")
            for item in shared_root.findall(f"{{{_MAIN}}}si"):
                text = _sheet_text(item)
                if len(text) > MAX_CELL_CHARACTERS or len(shared) >= MAX_CELLS:
                    raise _FormatError("cell_limit", "Shared strings exceed the table limits")
                shared.append(text)
        date_styles = _date_styles(archive)
        worksheet = _xml(archive, path)
        if worksheet.tag != f"{{{_MAIN}}}worksheet":
            raise _FormatError("invalid_xlsx", "Invalid worksheet root")
        if worksheet.find(f"{{{_MAIN}}}mergeCells") is not None:
            raise _FormatError("merged_cells", "Merged cells are not supported in a Player table")
        records: list[tuple[int, list[str]]] = []
        previous_row = 0
        total_cells = 0
        for row in worksheet.findall(f"{{{_MAIN}}}sheetData/{{{_MAIN}}}row"):
            row_number = int(row.attrib.get("r", str(previous_row + 1)))
            if row_number <= previous_row or row_number > MAX_ROWS + 2:
                raise _FormatError("row_position", "Worksheet rows must be unique, increasing and within the limit")
            previous_row = row_number
            cells: dict[int, str] = {}
            for cell in row.findall(f"{{{_MAIN}}}c"):
                total_cells += 1
                if total_cells > MAX_CELLS:
                    raise _FormatError("xlsx_limit", "The workbook exceeds the cell limit")
                match = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)", cell.attrib.get("r", ""))
                if not match or int(match.group(2)) != row_number:
                    raise _FormatError("cell_position", "Missing or inconsistent cell coordinates")
                col = _column_number(match.group(1))
                if col > MAX_COLUMNS or col in cells:
                    raise _FormatError("cell_position", "Duplicate cell or column outside the supported table")
                value_node = cell.find(f"{{{_MAIN}}}v")
                raw = "" if value_node is None else value_node.text or ""
                formula = cell.find(f"{{{_MAIN}}}f")
                cell_type = cell.attrib.get("t", "n")
                if formula is not None:
                    text = "=" + (formula.text or "")
                    issues.append(_issue(
                        "formula_not_allowed", "Formulas are never evaluated; replace the formula with a literal value",
                        row=row_number, sheet=sheet, field=match.group(1), scope="row",
                    ))
                elif cell_type == "s":
                    if not re.fullmatch(r"[0-9]{1,9}", raw) or int(raw) >= len(shared):
                        raise _FormatError("shared_string_index", "Invalid shared string index")
                    text = shared[int(raw)]
                elif cell_type == "inlineStr":
                    text = _sheet_text(cell.find(f"{{{_MAIN}}}is"))
                elif cell_type == "b":
                    if raw not in ("0", "1"):
                        raise _FormatError("invalid_boolean", "Invalid XLSX boolean value")
                    text = "true" if raw == "1" else "false"
                elif cell_type in ("n", "str"):
                    text = raw
                    if cell_type == "n" and raw and int(cell.attrib.get("s", "0")) in date_styles:
                        issues.append(_issue(
                            "date_cell_not_supported", "Use explicit calendar year and week numbers; Excel date serials are not converted",
                            row=row_number, sheet=sheet, field=match.group(1), scope="row",
                        ))
                else:
                    text = raw
                    issues.append(_issue(
                        "unsupported_cell_type", "Use literal text, numbers or booleans; dates and error cells need repair",
                        row=row_number, sheet=sheet, field=match.group(1), scope="row",
                    ))
                if len(text) > MAX_CELL_CHARACTERS:
                    raise _FormatError("cell_limit", "A worksheet cell exceeds the text limit")
                cells[col] = text
            records.append((row_number, [cells.get(col, "") for col in range(1, max(cells, default=0) + 1)]))
        return sheet, records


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
            sheet, records = _read_xlsx(data, issues)
        else:
            raise _FormatError("unsupported_format", "Only CSV and XLSX are supported")
        # Translate worksheet coordinates to actual field names and correctly
        # classify formula/header errors before partial row selection is possible.
        while records and not any(records[0][1]):
            records = records[1:]
        header_index = 1 if records and records[0][1] and records[0][1][0] == TABLE_MARKER else 0
        if records:
            header_number, headers = records[min(header_index, len(records) - 1)]
            for issue in issues:
                if issue["row_number"] is not None and issue["row_number"] <= header_number:
                    issue["scope"] = "document"
                field = issue["field"]
                if field and re.fullmatch(r"[A-Z]{1,3}", field):
                    index = _column_number(field) - 1
                    if index < len(headers):
                        issue["field"] = headers[index]
        return _table_result(records, sheet, issues)
    except _FormatError as exc:
        issues.append(_issue(exc.code, str(exc)))
    except (zipfile.BadZipFile, UnicodeError, OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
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
    if any(len(cell) > MAX_CELL_CHARACTERS for row in records for cell in row):
        raise ValueError("A table cell exceeds the text limit")
    return records


def _column_label(index: int) -> str:
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _escape_sheet_text(value: str) -> str:
    # Preserve text which merely looks like a SpreadsheetML escape sequence.
    value = re.sub(r"(?=_x[0-9A-Fa-f]{4}_)", "_x005F", value)
    return "".join(f"_x{ord(char):04X}_" if ord(char) < 32 and char not in "\t\r\n" else char for char in value)


def _write_xlsx(records: list[list[str]]) -> bytes:
    worksheet = ET.Element("worksheet", xmlns=_MAIN)
    sheet_data = ET.SubElement(worksheet, "sheetData")
    for row_number, values in enumerate(records, start=1):
        row = ET.SubElement(sheet_data, "row", r=str(row_number))
        for index, value in enumerate(values, start=1):
            if value == "":
                continue
            cell = ET.SubElement(row, "c", r=f"{_column_label(index)}{row_number}", t="inlineStr")
            inline = ET.SubElement(cell, "is")
            text = ET.SubElement(inline, "t", {"{http://www.w3.org/XML/1998/namespace}space": "preserve"})
            text.text = _escape_sheet_text(value)
    sheet_xml = ET.tostring(worksheet, encoding="utf-8", xml_declaration=True).replace(b"\r", b"&#13;")
    if len(sheet_xml) > MAX_XML_BYTES:
        raise ValueError("The exported worksheet exceeds the expanded XML limit")
    parts = {
        "[Content_Types].xml": (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '</Types>'
        ).encode(),
        "_rels/.rels": (
            f'<Relationships xmlns="{_REL}"><Relationship Id="rId1" Type="{_DOC_REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>'
        ).encode(),
        "xl/workbook.xml": (
            f'<workbook xmlns="{_MAIN}" xmlns:r="{_DOC_REL}"><sheets><sheet name="{SHEET_NAME}" sheetId="1" r:id="rId1"/></sheets></workbook>'
        ).encode(),
        "xl/_rels/workbook.xml.rels": (
            f'<Relationships xmlns="{_REL}"><Relationship Id="rId1" Type="{_DOC_REL}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
        ).encode(),
        "xl/worksheets/sheet1.xml": sheet_xml,
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
    return output.getvalue()


def export_player_table(document: Any, format: Literal["csv", "xlsx"]) -> bytes:
    """Export a complete canonical leaf definition, never a live Run snapshot."""
    records = _export_records(document)
    if format == "csv":
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\r\n")
        writer.writerows(records)
        data = output.getvalue().encode("utf-8")
    elif format == "xlsx":
        data = _write_xlsx(records)
    else:
        raise ValueError("Only CSV and XLSX are supported")
    if len(data) > MAX_INPUT_BYTES:
        raise ValueError("The exported table exceeds the input size limit")
    return data
