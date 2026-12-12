from __future__ import annotations

import copy
import csv
import io
import json
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

import pytest

from beta_engine.application import player_package_tabular as tabular


MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
DOC_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


@pytest.fixture
def document() -> dict:
    path = (
        Path(__file__).resolve().parents[2]
        / "docs/player-package/examples/synthetic-player-package-v1.proposed.json"
    )
    result = json.loads(path.read_text(encoding="utf-8"))
    # Keep tests entirely synthetic and independent of built-in FAX/ATP sources.
    result["provenance"] = {
        "synthetic": True,
        "roundtrip": {"null": None, "zero": 0, "false": False, "empty": ""},
        "unicode": "Žluťoučký 🏸",
    }
    return result


def csv_rows(data: bytes) -> list[list[str]]:
    return list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))


def csv_bytes(rows: list[list[str]]) -> bytes:
    output = io.StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerows(rows)
    return output.getvalue().encode("utf-8")


def zip_parts(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def as_zip(parts: dict[str, bytes]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, value in parts.items():
            archive.writestr(name, value)
    return output.getvalue()


def label(index: int) -> str:
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def mutate_sheet(data: bytes, callback) -> bytes:
    parts = zip_parts(data)
    root = ET.fromstring(parts["xl/worksheets/sheet1.xml"])
    callback(root)
    parts["xl/worksheets/sheet1.xml"] = ET.tostring(root, encoding="utf-8")
    return as_zip(parts)


@pytest.mark.parametrize("format", ["csv", "xlsx"])
def test_full_document_roundtrip_is_lossless_and_does_not_mutate_source(document, format):
    document["entities"].reverse()
    first = document["entities"][0]["payload"]
    first["baseline"]["attributes"].reverse()
    first["nickname"] = ""
    first["weight_kg"] = 73.0
    first["baseline"]["behaviour_traits"]["professionalism"] = 0
    first["definition_provenance"]["receipt"] = {
        "source": "synthetic-only", "rows": [4, 9], "unknown": None,
    }
    document["entities"][0]["valid"] = False
    before = copy.deepcopy(document)

    encoded = tabular.export_player_table(document, format)
    result = tabular.parse_player_table(encoded, format)

    assert result["issues"] == []
    assert result["metadata_present"] is True
    assert result["document"] == before
    # Unlike dict equality, this also distinguishes 73 from 73.0.
    assert json.dumps(result["document"], sort_keys=True) == json.dumps(before, sort_keys=True)
    assert document == before
    assert len(result["rows"]) == 2
    assert result["rows"][0]["entity_index"] == 0
    assert result["rows"][0]["row_number"] == 3
    assert tabular.export_player_table(result["document"], format) == encoded


@pytest.mark.parametrize("format", ["csv", "xlsx"])
def test_empty_package_and_incomplete_draft_structures_are_preserved(document, format):
    for payload in ({}, {"nickname": None}, {"nickname": ""}, {"baseline": {}},
                    {"baseline": {"attributes": None}},
                    {"baseline": {"attributes": []}},
                    {"baseline": {"attributes": [["Touch", 0], ["Forehand", None]]}}):
        candidate = copy.deepcopy(document)
        candidate["entities"] = [{
            "source_entity_id": "draft",
            "entity_kind": "player.definition.v1",
            "entity_schema_version": 1,
            "scope": "players",
            "payload": payload,
            "references": [],
            "valid": False,
        }]
        result = tabular.parse_player_table(tabular.export_player_table(candidate, format), format)
        assert result["issues"] == []
        assert result["document"] == candidate
    document["entities"] = []
    result = tabular.parse_player_table(tabular.export_player_table(document, format), format)
    assert result["issues"] == []
    assert result["document"] == document
    assert result["rows"] == []


@pytest.mark.parametrize("format", ["csv", "xlsx"])
def test_text_escaping_preserves_null_empty_unicode_formula_text_and_xml_escapes(document, format):
    values = [
        None, "", "0", "\\N", "\\s", "=1+2", "+2", "-2", "@SUM(A1)",
        "\t=1+2", "  =1+2", "Žluťoučký 🏸", "line 1\r\nline 2",
        "_x0041_", "_x005F_x0041_", "A\x01B",
    ]
    for value in values:
        document["entities"][0]["payload"]["nickname"] = value
        result = tabular.parse_player_table(tabular.export_player_table(document, format), format)
        assert result["issues"] == []
        assert result["document"]["entities"][0]["payload"]["nickname"] == value

    document["entities"][0]["payload"]["given_name"] = "=1+2"
    encoded = tabular.export_player_table(document, "csv")
    rows = csv_rows(encoded)
    value = rows[2][rows[1].index("payload.given_name")]
    assert not value.startswith(("=", "+", "-", "@"))
    assert value == "\\s=1+2"



@pytest.mark.parametrize(
    ("field", "value", "expected_cell"),
    [
        ("given_name", "=1+2", "\\s=1+2"),
        ("family_name", "+2", "\\s+2"),
        ("nickname", "-2", "\\s-2"),
        ("nickname", "@SUM(A1)", "\\s@SUM(A1)"),
        ("nickname", "\t=1+2", "\\s\t=1+2"),
        ("nickname", "  =1+2", "\\s  =1+2"),
        ("nickname", "\r=1+2", "\\s\r=1+2"),
        ("given_name", "Valid\r=1+2", "Valid\r=1+2"),
    ],
)
def test_csv_text_remains_one_literal_cell_including_bare_carriage_return(
    document, field, value, expected_cell
):
    document["entities"][0]["payload"][field] = value
    before = copy.deepcopy(document)

    encoded = tabular.export_player_table(document, "csv")
    rows = csv_rows(encoded)
    # A bare CR must not introduce a record whose first cell is an expression.
    assert len(rows) == len(before["entities"]) + 2
    cell = rows[2][rows[1].index("payload." + field)]
    assert cell == expected_cell
    assert not cell.lstrip().startswith(("=", "+", "-", "@"))
    assert not cell.startswith(("\t", "\r", "\n"))
    if "\r" in value:
        # No comma, quote or LF in these values can accidentally mask the CR gap.
        assert '"' + expected_cell + '"' in encoded.decode("utf-8")

    restored = tabular.parse_player_table(encoded, "csv")
    assert restored["issues"] == []
    assert restored["document"] == before
    assert tabular.export_player_table(restored["document"], "csv") == encoded


def test_editing_one_attribute_cell_is_authoritative_without_a_hidden_payload(document):
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    assert "payload_json" not in rows[1]
    position = rows[1].index("attr.Forehand")
    rows[2][position] = "155"

    result = tabular.parse_player_table(csv_bytes(rows), "csv")

    expected = copy.deepcopy(document)
    expected["entities"][0]["payload"]["baseline"]["attributes"][0][1] = 155
    assert result["issues"] == []
    assert result["document"] == expected
    assert json.loads(rows[2][rows[1].index("payload.baseline.attributes")]) == [
        item[0] for item in document["entities"][0]["payload"]["baseline"]["attributes"]
    ]


def test_bad_numeric_cell_remains_repairable_and_does_not_remove_other_rows(document):
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    rows[2][rows[1].index("payload.height_cm")] = "not-a-number"
    result = tabular.parse_player_table(csv_bytes(rows), "csv")

    assert result["document"]["entities"][0]["payload"]["height_cm"] == "not-a-number"
    assert result["document"]["entities"][1] == document["entities"][1]
    assert result["rows"][0]["cells"]["payload.height_cm"] == "not-a-number"
    assert any(issue["row_number"] == 3 and issue["field"] == "payload.height_cm"
               and issue["scope"] == "row" and issue["code"] == "invalid_cell"
               for issue in result["issues"])


def test_duplicate_identity_marks_every_member_of_the_group(document):
    document["entities"][1]["source_entity_id"] = document["entities"][0]["source_entity_id"]
    result = tabular.parse_player_table(tabular.export_player_table(document, "csv"), "csv")
    duplicate = [issue for issue in result["issues"] if issue["code"] == "duplicate_source_identity"]
    assert {issue["row_number"] for issue in duplicate} == {3, 4}
    assert all(issue["scope"] == "row" for issue in duplicate)
    assert len(result["document"]["entities"]) == 2


def test_csv_utf8_bom_and_multiline_errors_have_physical_row_locations(document):
    document["entities"][0]["payload"]["nickname"] = "one\ntwo\nthree"
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    rows[3][rows[1].index("payload.birth_year")] = "unknown"
    result = tabular.parse_player_table(b"\xef\xbb\xbf" + csv_bytes(rows), "csv")

    issue = next(issue for issue in result["issues"] if issue["field"] == "payload.birth_year")
    assert issue["row_number"] == 6
    assert result["document"]["entities"][0]["payload"]["nickname"] == "one\ntwo\nthree"


@pytest.mark.parametrize("kind", ["duplicate", "unsupported"])
def test_ambiguous_headers_block_document_and_preserve_raw_rows(document, kind):
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    rows[1].append(rows[1][0] if kind == "duplicate" else "unexpected.profile")
    rows[2].append("must not disappear")
    result = tabular.parse_player_table(csv_bytes(rows), "csv")

    assert result["document"] is None
    assert any(issue["scope"] == "document" and issue["code"] == f"{kind}_column"
               for issue in result["issues"])
    assert "must not disappear" in result["rows"][0]["cells"]


def test_extra_row_cells_are_preserved_with_local_error(document):
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    rows[2].append("unexpected value")
    result = tabular.parse_player_table(csv_bytes(rows), "csv")
    assert result["rows"][0]["extra_cells"] == ["unexpected value"]
    assert any(issue["row_number"] == 3 and issue["scope"] == "row"
               and issue["code"] == "extra_cells" for issue in result["issues"])


def test_missing_metadata_is_distinct_from_corrupt_manifest_and_does_not_guess_ids(document):
    data = csv_bytes([["payload.given_name", "payload.family_name"], ["Alex", "Synthetic"]])
    result = tabular.parse_player_table(data, "csv")
    assert result["metadata_present"] is False
    assert result["document"] == {"entities": [{
        "payload": {"given_name": "Alex", "family_name": "Synthetic"},
    }]}
    assert result["issues"][0]["code"] == "missing_metadata"

    rows = csv_rows(tabular.export_player_table(document, "csv"))
    rows[0][1] = '{"package_type":"Player","package_id":"first","package_id":"second"}'
    result = tabular.parse_player_table(csv_bytes(rows), "csv")
    assert result["metadata_present"] is True
    assert result["document"] is None
    assert any(issue["code"] == "invalid_manifest" and issue["scope"] == "document"
               for issue in result["issues"])


def test_attribute_order_conflicts_are_explicit_and_never_lose_entered_values(document):
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    rows[2][rows[1].index("payload.baseline.attributes")] = '["Touch"]'
    result = tabular.parse_player_table(csv_bytes(rows), "csv")

    assert any(issue["code"] == "attribute_order_conflict" for issue in result["issues"])
    attributes = result["document"]["entities"][0]["payload"]["baseline"]["attributes"]
    assert len(attributes) == 57
    assert attributes[0][0] == "Touch"
    assert dict(attributes)["Forehand"] == 100
    assert result["rows"][0]["cells"]["attr.Forehand"] == "100"


def test_spreadsheet_shared_strings_and_real_numeric_cells_are_supported(document):
    parts = zip_parts(tabular.export_player_table(document, "xlsx"))
    root = ET.fromstring(parts["xl/worksheets/sheet1.xml"])
    strings: list[str] = []
    numeric_column = label(tabular.PLAYER_TABLE_COLUMNS.index("payload.birth_year") + 1)
    for cell in root.iter(f"{{{MAIN}}}c"):
        inline = cell.find(f"{{{MAIN}}}is")
        value = "".join(node.text or "" for node in inline.iter(f"{{{MAIN}}}t"))
        cell.remove(inline)
        if cell.attrib["r"] == f"{numeric_column}3":
            cell.attrib["t"] = "n"
            ET.SubElement(cell, f"{{{MAIN}}}v").text = value
        else:
            cell.attrib["t"] = "s"
            ET.SubElement(cell, f"{{{MAIN}}}v").text = str(len(strings))
            strings.append(value)
    shared = ET.Element(f"{{{MAIN}}}sst")
    for value in strings:
        item = ET.SubElement(shared, f"{{{MAIN}}}si")
        ET.SubElement(item, f"{{{MAIN}}}t").text = value
    parts["xl/sharedStrings.xml"] = ET.tostring(shared, encoding="utf-8")
    parts["xl/worksheets/sheet1.xml"] = ET.tostring(root, encoding="utf-8")

    result = tabular.parse_player_table(as_zip(parts), "xlsx")

    assert result["issues"] == []
    assert result["document"] == document


def test_xlsx_formula_is_not_replaced_with_its_cached_result(document):
    column = label(tabular.PLAYER_TABLE_COLUMNS.index("payload.height_cm") + 1)

    def formula(root):
        cell = root.find(f".//{{{MAIN}}}c[@r='{column}3']")
        cell.clear()
        cell.set("r", f"{column}3")
        ET.SubElement(cell, f"{{{MAIN}}}f").text = "200-20"
        ET.SubElement(cell, f"{{{MAIN}}}v").text = "180"

    data = mutate_sheet(tabular.export_player_table(document, "xlsx"), formula)
    result = tabular.parse_player_table(data, "xlsx")

    assert result["document"]["entities"][0]["payload"]["height_cm"] == "=200-20"
    assert result["document"]["entities"][1] == document["entities"][1]
    assert any(issue["code"] == "formula_not_allowed" and issue["field"] == "payload.height_cm"
               and issue["row_number"] == 3 and issue["scope"] == "row"
               for issue in result["issues"])


def test_excel_date_serial_is_not_interpreted_as_a_birth_year(document):
    parts = zip_parts(tabular.export_player_table(document, "xlsx"))
    root = ET.fromstring(parts["xl/worksheets/sheet1.xml"])
    column = label(tabular.PLAYER_TABLE_COLUMNS.index("payload.birth_year") + 1)
    cell = root.find(f".//{{{MAIN}}}c[@r='{column}3']")
    cell.clear()
    cell.attrib.update({"r": f"{column}3", "t": "n", "s": "1"})
    ET.SubElement(cell, f"{{{MAIN}}}v").text = "29234"
    parts["xl/worksheets/sheet1.xml"] = ET.tostring(root, encoding="utf-8")
    parts["xl/styles.xml"] = (
        f'<styleSheet xmlns="{MAIN}"><cellXfs count="2">'
        '<xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>'
    ).encode()

    result = tabular.parse_player_table(as_zip(parts), "xlsx")

    assert any(issue["code"] == "date_cell_not_supported" and issue["field"] == "payload.birth_year"
               and issue["row_number"] == 3 and issue["scope"] == "row"
               for issue in result["issues"])


@pytest.mark.parametrize("attack,expected", [
    ("external", "external_relationship"),
    ("macro", "active_content"),
    ("dtd", "unsafe_xml"),
    ("traversal", "unsafe_zip_path"),
    ("extra_sheet", "unsupported_sheets"),
    ("merged", "merged_cells"),
])
def test_unsafe_or_ambiguous_workbook_is_rejected_before_publication(document, attack, expected):
    parts = zip_parts(tabular.export_player_table(document, "xlsx"))
    if attack == "external":
        parts["xl/worksheets/_rels/sheet1.xml.rels"] = (
            f'<Relationships xmlns="{REL}"><Relationship Id="bad" Type="{DOC_REL}/hyperlink" '
            'Target="https://example.invalid/" TargetMode="External"/></Relationships>'
        ).encode()
    elif attack == "macro":
        parts["xl/vbaProject.bin"] = b"not executed"
    elif attack == "dtd":
        parts["xl/worksheets/sheet1.xml"] = (
            '<!DOCTYPE worksheet [<!ENTITY x "boom">]>'
            f'<worksheet xmlns="{MAIN}"><sheetData>&x;</sheetData></worksheet>'
        ).encode()
    elif attack == "traversal":
        parts["../outside.xml"] = b"<outside/>"
    elif attack == "extra_sheet":
        root = ET.fromstring(parts["xl/workbook.xml"])
        sheets = root.find(f"{{{MAIN}}}sheets")
        ET.SubElement(sheets, f"{{{MAIN}}}sheet", {"name": "Hidden", "sheetId": "2", "state": "hidden"})
        parts["xl/workbook.xml"] = ET.tostring(root, encoding="utf-8")
    else:
        root = ET.fromstring(parts["xl/worksheets/sheet1.xml"])
        ET.SubElement(root, f"{{{MAIN}}}mergeCells")
        parts["xl/worksheets/sheet1.xml"] = ET.tostring(root, encoding="utf-8")
    result = tabular.parse_player_table(as_zip(parts), "xlsx")
    assert result["document"] is None
    assert any(issue["code"] == expected and issue["scope"] == "document" for issue in result["issues"])


def test_limits_are_checked_before_decompressing_and_on_both_upload_formats(document, monkeypatch):
    xlsx = tabular.export_player_table(document, "xlsx")
    monkeypatch.setattr(tabular, "MAX_EXPANDED_BYTES", 1)
    result = tabular.parse_player_table(xlsx, "xlsx")
    assert result["document"] is None
    assert result["issues"][-1]["code"] == "xlsx_limit"
    monkeypatch.setattr(tabular, "MAX_INPUT_BYTES", 3)
    for format in ("csv", "xlsx"):
        result = tabular.parse_player_table(b"four", format)
        assert result["document"] is None
        assert result["issues"][-1]["code"] == "upload_limit"


def test_non_finite_json_and_unknown_payload_fields_are_not_silently_exported(document):
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    rows[0][1] = '{"package_type":"Player","provenance":{"bad":1e9999}}'
    result = tabular.parse_player_table(csv_bytes(rows), "csv")
    assert result["document"] is None
    assert result["issues"][-1]["code"] == "invalid_manifest"

    document["entities"][0]["payload"]["unapproved_mechanic"] = 12
    with pytest.raises(ValueError, match="Unsupported Player table field"):
        tabular.export_player_table(document, "csv")


def test_types_are_checked_without_inventing_sporting_range_authority(document):
    document["entities"][0]["payload"]["height_cm"] = -1
    document["entities"][0]["payload"]["baseline"]["attributes"][0][1] = 201
    result = tabular.parse_player_table(tabular.export_player_table(document, "csv"), "csv")
    # Domain validator owns range/readiness; parser retains explicit authored values.
    assert result["issues"] == []
    assert result["document"] == document

    document["entities"][0]["payload"]["baseline"]["attributes"][0][1] = True
    with pytest.raises(ValueError, match="attr.Forehand"):
        tabular.export_player_table(document, "xlsx")


def test_document_level_formula_cannot_be_bypassed_by_row_selection(document):
    def formula(root):
        cell = root.find(f".//{{{MAIN}}}c[@r='A2']")
        cell.clear()
        cell.set("r", "A2")
        ET.SubElement(cell, f"{{{MAIN}}}f").text = '"source_entity_id"'
        ET.SubElement(cell, f"{{{MAIN}}}v").text = "source_entity_id"

    result = tabular.parse_player_table(
        mutate_sheet(tabular.export_player_table(document, "xlsx"), formula), "xlsx",
    )
    assert result["document"] is None
    assert any(issue["code"] == "formula_not_allowed" and issue["scope"] == "document"
               for issue in result["issues"])


@pytest.mark.parametrize("format", ["csv", "xlsx"])
def test_sorting_spreadsheet_rows_preserves_source_entity_order_and_field_locations(document, format):
    data = tabular.export_player_table(document, format)
    if format == "csv":
        rows = csv_rows(data)
        rows[2:] = reversed(rows[2:])
        data = csv_bytes(rows)
    else:
        def reverse_rows(root):
            sheet_data = root.find(f"{{{MAIN}}}sheetData")
            rows = list(sheet_data)
            for row in rows:
                sheet_data.remove(row)
            for row in rows[:2]:
                sheet_data.append(row)
            for number, row in enumerate(reversed(rows[2:]), start=3):
                row.set("r", str(number))
                for cell in row:
                    column = "".join(char for char in cell.attrib["r"] if char.isalpha())
                    cell.set("r", f"{column}{number}")
                sheet_data.append(row)
        data = mutate_sheet(data, reverse_rows)

    result = tabular.parse_player_table(data, format)

    assert result["issues"] == []
    assert result["document"] == document
    assert result["rows"][0]["entity"]["source_entity_id"] == document["entities"][1]["source_entity_id"]
    assert result["rows"][0]["entity_index"] == 1
    assert result["rows"][0]["row_number"] == 3
    assert result["rows"][1]["entity_index"] == 0


@pytest.mark.parametrize("order,code,affected", [
    ("", "missing_entity_order", {3}),
    ("-1", "invalid_entity_order", {3}),
    ("\\N", "invalid_entity_order", {3}),
    ("1", "duplicate_entity_order", {3, 4}),
])
def test_entity_order_errors_are_localized_without_first_row_wins(document, order, code, affected):
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    rows[2][rows[1].index("entity_order")] = order
    result = tabular.parse_player_table(csv_bytes(rows), "csv")
    found = [issue for issue in result["issues"] if issue["code"] == code]
    assert {issue["row_number"] for issue in found} == affected
    assert all(issue["scope"] == "row" and issue["field"] == "entity_order" for issue in found)
    assert len(result["document"]["entities"]) == 2


def test_xlsx_shared_strings_are_charged_for_each_use_in_utf8_bytes(document, monkeypatch):
    # The compressed archive and sharedStrings part are small, while every
    # occurrence is expanded into a separate literal when staging is persisted.
    parts = zip_parts(tabular.export_player_table(document, "xlsx"))
    header = "payload.nickname"
    value = "ž" * 32
    shared = ET.Element(f"{{{MAIN}}}sst")
    item = ET.SubElement(shared, f"{{{MAIN}}}si")
    ET.SubElement(item, f"{{{MAIN}}}t").text = value
    parts["xl/sharedStrings.xml"] = ET.tostring(shared, encoding="utf-8")
    root = ET.Element(f"{{{MAIN}}}worksheet")
    sheet = ET.SubElement(root, f"{{{MAIN}}}sheetData")
    first = ET.SubElement(sheet, f"{{{MAIN}}}row", r="1")
    cell = ET.SubElement(first, f"{{{MAIN}}}c", r="A1", t="inlineStr")
    inline = ET.SubElement(cell, f"{{{MAIN}}}is")
    ET.SubElement(inline, f"{{{MAIN}}}t").text = header
    for number in (2, 3):
        row = ET.SubElement(sheet, f"{{{MAIN}}}row", r=str(number))
        cell = ET.SubElement(row, f"{{{MAIN}}}c", r=f"A{number}", t="s")
        ET.SubElement(cell, f"{{{MAIN}}}v").text = "0"
    parts["xl/worksheets/sheet1.xml"] = ET.tostring(root, encoding="utf-8")
    data = as_zip(parts)
    boundary = len(header.encode("utf-8")) + 2 * len(value.encode("utf-8"))

    monkeypatch.setattr(tabular, "MAX_DECODED_CELL_BYTES", boundary)
    accepted = tabular.parse_player_table(data, "xlsx")
    assert [entity["payload"]["nickname"] for entity in accepted["document"]["entities"]] == [value, value]
    assert [issue["code"] for issue in accepted["issues"]] == ["missing_metadata"]

    monkeypatch.setattr(tabular, "MAX_DECODED_CELL_BYTES", boundary - 1)
    rejected = tabular.parse_player_table(data, "xlsx")
    assert rejected["document"] is None
    assert rejected["rows"] == []
    assert rejected["issues"][-1]["code"] == "xlsx_limit"
    assert rejected["issues"][-1]["scope"] == "document"


@pytest.mark.parametrize("format", ["csv", "xlsx"])
def test_sparse_rows_are_charged_for_the_logical_header_width(format, monkeypatch):
    from beta_engine.application.player_package_xlsx import write_xlsx

    rows = [["payload.given_name", "payload.family_name", "payload.nickname"], ["Alex"], ["Bea"]]
    data = csv_bytes(rows) if format == "csv" else write_xlsx(rows, tabular.MAX_XML_BYTES)
    monkeypatch.setattr(tabular, "MAX_CELLS", 9)
    accepted = tabular.parse_player_table(data, format)
    assert len(accepted["document"]["entities"]) == 2

    monkeypatch.setattr(tabular, "MAX_CELLS", 8)
    rejected = tabular.parse_player_table(data, format)
    assert rejected["document"] is None
    assert rejected["rows"] == []
    assert rejected["issues"][-1]["code"] == "table_limit"
    assert rejected["issues"][-1]["scope"] == "document"


def test_corrupt_deflate_stream_becomes_a_document_issue(document):
    import struct
    import zlib

    data = bytearray(as_zip(zip_parts(tabular.export_player_table(document, "xlsx"))))
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        offset = archive.getinfo("xl/workbook.xml").header_offset
    name_length, extra_length = struct.unpack_from("<HH", data, offset + 26)
    # Invalid reserved DEFLATE block type; leaves the central directory intact.
    data[offset + 30 + name_length + extra_length] = 0x07
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        with pytest.raises(zlib.error):
            archive.read("xl/workbook.xml")

    rejected = tabular.parse_player_table(bytes(data), "xlsx")
    assert rejected["document"] is None
    assert rejected["issues"][-1]["code"] == "invalid_xlsx"
    assert rejected["issues"][-1]["scope"] == "document"


def test_large_duplicate_group_has_bounded_messages_for_every_physical_row(document):
    rows = csv_rows(tabular.export_player_table(document, "csv"))
    repeated = rows[2].copy()
    repeated[rows[1].index("source_entity_id")] = "x" * 512
    data = csv_bytes(rows[:2] + [repeated] * 50)
    result = tabular.parse_player_table(data, "csv")

    for code in ("duplicate_source_identity", "duplicate_entity_order"):
        issues = [issue for issue in result["issues"] if issue["code"] == code]
        assert {issue["row_number"] for issue in issues} == set(range(3, 53))
        assert all(issue["scope"] == "row" for issue in issues)
        assert all(len(issue["message"]) < 512 and "(+30 more)" in issue["message"] for issue in issues)
    assert len(result["document"]["entities"]) == 50
    assert result["rows"][-1]["entity"]["source_entity_id"] == "x" * 512


def test_export_respects_the_same_logical_cell_limit(document, monkeypatch):
    monkeypatch.setattr(tabular, "MAX_CELLS", 10)
    for format in ("csv", "xlsx"):
        with pytest.raises(ValueError, match="logical cell limit"):
            tabular.export_player_table(document, format)


@pytest.mark.parametrize("format", ["csv", "xlsx"])
def test_mixed_row_diagnostics_and_blank_positions_preserve_canonical_order(document, format):
    from beta_engine.application.player_package_xlsx import write_xlsx

    rows = csv_rows(tabular.export_player_table(document, "csv"))
    first, second = rows[2:]
    order_column = rows[1].index("entity_order")
    id_column = rows[1].index("source_entity_id")
    bad = first.copy()
    bad[order_column] = "not-an-order"
    second[id_column] = first[id_column]
    # Leading blanks, a blank inside data, two duplicated IDs, one malformed
    # order, and a distinct physical/canonical ordering in the same fixture.
    records = [[], rows[0], rows[1], second, [], bad, first]
    data = csv_bytes(records) if format == "csv" else write_xlsx(records, tabular.MAX_XML_BYTES)

    parsed = tabular.parse_player_table(data, format)

    assert parsed["metadata_present"] is True
    assert [row["row_number"] for row in parsed["rows"]] == [4, 5, 6, 7]
    assert parsed["rows"][1]["entity"] is None
    assert [row["entity_index"] for row in parsed["rows"] if row["entity"] is not None] == [1, 2, 0]
    assert [issue["row_number"] for issue in parsed["issues"] if issue["code"] == "duplicate_source_identity"] == [4, 6, 7]
    assert [issue["row_number"] for issue in parsed["issues"] if issue["code"] == "invalid_entity_order"] == [6]
    assert all(issue["scope"] == "row" for issue in parsed["issues"])
    assert parsed["document"]["entities"] == [
        parsed["rows"][3]["entity"], parsed["rows"][0]["entity"], parsed["rows"][2]["entity"],
    ]
