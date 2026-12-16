"""Data-only OOXML transport for Player tables.

ZIP/XML input and decoded cells are separate trust boundaries. This module
never executes spreadsheet content, extracts files or resolves network links.
"""
from __future__ import annotations

import io
import posixpath
import re
import zipfile
from dataclasses import dataclass
from xml.etree import ElementTree as ET

from beta_engine.application.player_package_table_types import (
    PlayerTableIssue,
    TableFormatError as _FormatError,
    table_issue as _issue,
)


SHEET_NAME = "Players"
_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
_DOC_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


@dataclass(frozen=True, slots=True)
class XlsxLimits:
    max_xml_bytes: int
    max_expanded_bytes: int
    max_parts: int
    max_rows: int
    max_columns: int
    max_cells: int
    max_cell_characters: int
    max_xml_nodes: int
    max_decoded_cell_bytes: int


def _xml(archive: zipfile.ZipFile, name: str, limits: XlsxLimits) -> ET.Element:
    try:
        info = archive.getinfo(name)
    except KeyError as exc:
        raise _FormatError("invalid_xlsx", f"Required XLSX part is missing: {name}") from exc
    if info.file_size > limits.max_xml_bytes:
        raise _FormatError("xlsx_limit", "An XML part exceeds the expanded size limit")
    with archive.open(info) as handle:
        raw = handle.read(limits.max_xml_bytes + 1)
    if len(raw) > limits.max_xml_bytes:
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
                if count > limits.max_xml_nodes or depth > 64:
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


def _date_styles(archive: zipfile.ZipFile, limits: XlsxLimits) -> set[int]:
    if "xl/styles.xml" not in archive.namelist():
        return set()
    root = _xml(archive, "xl/styles.xml", limits)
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


def _validate_relationships(archive: zipfile.ZipFile, name: str, limits: XlsxLimits) -> None:
    for rel in _xml(archive, name, limits):
        target = rel.attrib.get("Target", "")
        if rel.attrib.get("TargetMode", "").lower() == "external" or "://" in target or target.startswith("//"):
            raise _FormatError("external_relationship", "External XLSX relationships are not supported")


def _validate_part(entry: zipfile.ZipInfo) -> None:
    name = entry.filename
    parts = name.rstrip("/").split("/")
    if (
        entry.orig_filename != name or name.startswith("/") or "\\" in name
        or any(part in ("", ".", "..") for part in parts)
    ):
        raise _FormatError("unsafe_zip_path", "Unsafe XLSX ZIP part path")
    if entry.flag_bits & 1 or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise _FormatError("unsupported_zip", "Encrypted or unsupported ZIP compression")
    if re.search(r"(vba|macros?|activex|embeddings|externallinks|connections)", name, re.IGNORECASE):
        raise _FormatError("active_content", "Macros, embedded objects and external data are not supported")


def _validate_archive(archive: zipfile.ZipFile, limits: XlsxLimits) -> None:
    entries = archive.infolist()
    names = [entry.filename for entry in entries]
    if len(entries) > limits.max_parts or len(names) != len(set(names)):
        raise _FormatError("xlsx_limit", "Too many or duplicate XLSX ZIP parts")
    if sum(entry.file_size for entry in entries) > limits.max_expanded_bytes:
        raise _FormatError("xlsx_limit", "The workbook exceeds the expanded size limit")
    for entry in entries:
        _validate_part(entry)
        if entry.filename.endswith(".rels"):
            _validate_relationships(archive, entry.filename, limits)
    content_types = _xml(archive, "[Content_Types].xml", limits)
    if any(re.search(r"macro|vba|activex|oleobject", node.attrib.get("ContentType", ""), re.IGNORECASE)
           for node in content_types):
        raise _FormatError("active_content", "Active workbook content is not supported")


def _worksheet_location(archive: zipfile.ZipFile, limits: XlsxLimits) -> tuple[str, str]:
    workbook = _xml(archive, "xl/workbook.xml", limits)
    if workbook.tag != f"{{{_MAIN}}}workbook":
        raise _FormatError("unsupported_xlsx", "Unsupported spreadsheet XML namespace")
    sheets = workbook.findall(f"{{{_MAIN}}}sheets/{{{_MAIN}}}sheet")
    if len(sheets) != 1 or sheets[0].attrib.get("state", "visible") != "visible":
        raise _FormatError("unsupported_sheets", "Use one visible data worksheet; other sheets are not silently ignored")
    sheet = sheets[0].attrib.get("name", SHEET_NAME)
    sheet_id = sheets[0].attrib.get(f"{{{_DOC_REL}}}id")
    relationships = _xml(archive, "xl/_rels/workbook.xml.rels", limits)
    matching = [rel for rel in relationships if rel.attrib.get("Id") == sheet_id]
    if len(matching) != 1 or not matching[0].attrib.get("Type", "").endswith("/worksheet"):
        raise _FormatError("invalid_xlsx", "The worksheet relationship is missing or ambiguous")
    target = matching[0].attrib.get("Target", "")
    path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
    if not path.startswith("xl/") or ".." in path.split("/"):
        raise _FormatError("unsafe_zip_path", "Unsafe worksheet relationship")
    return sheet, path


def _read_shared_strings(archive: zipfile.ZipFile, limits: XlsxLimits) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    shared: list[str] = []
    root = _xml(archive, "xl/sharedStrings.xml", limits)
    for item in root.findall(f"{{{_MAIN}}}si"):
        text = _sheet_text(item)
        if len(text) > limits.max_cell_characters or len(shared) >= limits.max_cells:
            raise _FormatError("cell_limit", "Shared strings exceed the table limits")
        shared.append(text)
    return shared


@dataclass(slots=True)
class _CellReader:
    sheet: str
    shared: list[str]
    date_styles: set[int]
    issues: list[PlayerTableIssue]
    limits: XlsxLimits
    total_cells: int = 0
    decoded_bytes: int = 0

    def _row_issue(self, code: str, message: str, row: int, column: str) -> None:
        self.issues.append(_issue(code, message, row=row, sheet=self.sheet, field=column, scope="row"))

    def _literal(self, cell: ET.Element, row: int, column: str) -> str:
        value_node = cell.find(f"{{{_MAIN}}}v")
        raw = "" if value_node is None else value_node.text or ""
        formula = cell.find(f"{{{_MAIN}}}f")
        if formula is not None:
            self._row_issue(
                "formula_not_allowed", "Formulas are never evaluated; replace the formula with a literal value",
                row, column,
            )
            return "=" + (formula.text or "")
        cell_type = cell.attrib.get("t", "n")
        if cell_type == "s":
            if not re.fullmatch(r"[0-9]{1,9}", raw) or int(raw) >= len(self.shared):
                raise _FormatError("shared_string_index", "Invalid shared string index")
            return self.shared[int(raw)]
        if cell_type == "inlineStr":
            return _sheet_text(cell.find(f"{{{_MAIN}}}is"))
        if cell_type == "b":
            if raw not in ("0", "1"):
                raise _FormatError("invalid_boolean", "Invalid XLSX boolean value")
            return "true" if raw == "1" else "false"
        if cell_type == "n" and raw and int(cell.attrib.get("s", "0")) in self.date_styles:
            self._row_issue(
                "date_cell_not_supported", "Use explicit calendar year and week numbers; Excel date serials are not converted",
                row, column,
            )
        elif cell_type not in ("n", "str"):
            self._row_issue(
                "unsupported_cell_type", "Use literal text, numbers or booleans; dates and error cells need repair",
                row, column,
            )
        return raw

    def _charge(self, value: str) -> None:
        if len(value) > self.limits.max_cell_characters:
            raise _FormatError("cell_limit", "A worksheet cell exceeds the text limit")
        # Count each use, not only each sharedStrings entry. Later staging
        # JSON expands references into literal values, including repeated text.
        self.decoded_bytes += len(value.encode("utf-8"))
        if self.decoded_bytes > self.limits.max_decoded_cell_bytes:
            raise _FormatError("xlsx_limit", "The workbook exceeds the decoded cell text size limit")

    def read_row(self, row: ET.Element, row_number: int) -> list[str]:
        cells: dict[int, str] = {}
        for cell in row.findall(f"{{{_MAIN}}}c"):
            self.total_cells += 1
            if self.total_cells > self.limits.max_cells:
                raise _FormatError("xlsx_limit", "The workbook exceeds the cell limit")
            match = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)", cell.attrib.get("r", ""))
            if not match or int(match.group(2)) != row_number:
                raise _FormatError("cell_position", "Missing or inconsistent cell coordinates")
            column = match.group(1)
            col = _column_number(column)
            if col > self.limits.max_columns or col in cells:
                raise _FormatError("cell_position", "Duplicate cell or column outside the supported table")
            value = self._literal(cell, row_number, column)
            self._charge(value)
            cells[col] = value
        return [cells.get(col, "") for col in range(1, max(cells, default=0) + 1)]


def _read_records(worksheet: ET.Element, reader: _CellReader) -> list[tuple[int, list[str]]]:
    if worksheet.tag != f"{{{_MAIN}}}worksheet":
        raise _FormatError("invalid_xlsx", "Invalid worksheet root")
    if worksheet.find(f"{{{_MAIN}}}mergeCells") is not None:
        raise _FormatError("merged_cells", "Merged cells are not supported in a Player table")
    records: list[tuple[int, list[str]]] = []
    previous_row = 0
    for row in worksheet.findall(f"{{{_MAIN}}}sheetData/{{{_MAIN}}}row"):
        row_number = int(row.attrib.get("r", str(previous_row + 1)))
        if row_number <= previous_row or row_number > reader.limits.max_rows + 2:
            raise _FormatError("row_position", "Worksheet rows must be unique, increasing and within the limit")
        previous_row = row_number
        records.append((row_number, reader.read_row(row, row_number)))
    return records


def read_xlsx(
    data: bytes, issues: list[PlayerTableIssue], limits: XlsxLimits,
) -> tuple[str, list[tuple[int, list[str]]]]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        _validate_archive(archive, limits)
        sheet, path = _worksheet_location(archive, limits)
        reader = _CellReader(sheet, _read_shared_strings(archive, limits), _date_styles(archive, limits), issues, limits)
        return sheet, _read_records(_xml(archive, path, limits), reader)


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


def write_xlsx(records: list[list[str]], max_xml_bytes: int) -> bytes:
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
    if len(sheet_xml) > max_xml_bytes:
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


