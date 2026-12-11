"""Real Chromium/HTTP/SQLite acceptance for global Player source authoring.

Start Vite externally with VITE_API_BASE_URL=http://127.0.0.1:8000, then run:
    python scripts/player_package_browser_acceptance.py --root /tmp/player-browser

The script runs the production API on --api-port in two sequential child OS
processes over the same disposable SQLite file. The first exits successfully
before the second starts; PID, source, complete Saved history and browser replay
evidence prove the restart. Each phase has its own browser, API app and log.
Network requests are real. The runtime helper supplies Run application, explicit
Save and replay checks without changes to the shared ApiServer test helper.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import zipfile
from copy import deepcopy
from pathlib import Path
from urllib import parse, request
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

API = "/admin/player-packages"
WEB = "/admin/packages/players"
MAIN_XML = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
LANGUAGE_KEY = "squash-engine-language-v1"
LABELS = {
    "cs": {
        "heading": "Hráčské balíčky",
        "preview": "Zkontrolovat vybraný obsah",
        "confirm": "Potvrdit zdrojový balíček",
        "consent": "Potvrzuji uložení přesně vybraných definic do zdrojové verze.",
        "edit": "Opravit pole hráče",
        "next": "Připravit následující verzi",
        "raw": "Úplný dokument — oprava struktury a metadat",
        "use_raw": "Použít opravený dokument",
        "errors": "Chyby importu",
        "row": "řádek 4",
        "notice": "Zdrojová verze uložena. Run se zatím nezměnil.",
    },
    "en": {
        "heading": "Player Packages",
        "preview": "Preview selected content",
        "confirm": "Confirm source package",
        "consent": "I confirm publishing exactly the selected definitions as a source version.",
        "edit": "Edit player fields",
        "next": "Prepare the next version",
        "raw": "Full document — repair structure and metadata",
        "use_raw": "Use corrected document",
        "errors": "Import errors",
        "row": "row 4",
        "notice": "Source version saved. No Run has changed.",
    },
}


def _response(page, method, path, action, *, status=200):
    """Observe the actual response produced by a browser gesture."""
    with page.expect_response(
        lambda response: response.request.method == method
        and parse.urlsplit(response.url).path == path
    ) as pending:
        action()
    response = pending.value
    assert response.status == status, (method, path, response.status, response.text())
    return response.json()


def _http(server, method, path, payload=None, *, status=200):
    from tests.api.test_saved_revision_history_api import _request

    actual, body = _request(method, server.base_url + path, payload)
    assert actual == status, (method, path, actual, body)
    return body


def _source(server, package_id, version):
    return _http(server, "GET", f"{API}/{package_id}/versions/{version}")


def _version_rows(database, package_id):
    with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as connection:
        return connection.execute(
            "SELECT source_version, fingerprint, document_json "
            "FROM player_package_source_versions WHERE package_id = ? "
            "ORDER BY source_version",
            (package_id,),
        ).fetchall()


def _stage_original(database, stage_id):
    with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as connection:
        return connection.execute(
            "SELECT fingerprint, payload_json FROM player_package_stage_revisions "
            "WHERE stage_id = ? AND revision = 1",
            (stage_id,),
        ).fetchone()


def _api_server(database, port):
    from tests.api.test_saved_revision_history_api import ApiServer

    # ApiServer chooses a free port by default. Pin the real Uvicorn listener
    # before its thread starts so externally started Vite can target this API.
    server = ApiServer(database_url=f"sqlite:///{database}")
    server.port = port
    server.base_url = f"http://127.0.0.1:{port}"
    server.server.config.port = port
    return server


def _wait_web(url):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            with request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.1)
    raise RuntimeError(f"Vite did not become available at {url}")


def _fixture(case):
    path = (
        Path(__file__).resolve().parents[1] / "docs" / "player-package" / "examples"
        / "synthetic-player-package-v1.proposed.json"
    )
    document = json.loads(path.read_text(encoding="utf-8"))
    document["package_id"] = f"synthetic-browser-players-{case}"
    document["provenance"]["acceptance_case"] = case
    # Deliberately retain exact floating numeric representations and a valid,
    # non-default ordered attribute list across edit/export/import.
    document["provenance"]["synthetic_numeric_token"] = 1.0
    document["entities"][0]["payload"]["weight_kg"] = 73.0
    document["entities"][1]["payload"]["weight_kg"] = 74.0
    document["entities"][1]["payload"]["baseline"]["attributes"].reverse()
    return document


def _column_name(index):
    value = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        value = chr(65 + remainder) + value
    return value


def _bad_height_table(document, format):
    """Corrupt one real spreadsheet cell after valid production export."""
    from beta_engine.application.player_package_tabular import (
        PLAYER_TABLE_COLUMNS,
        export_player_table,
    )

    data = export_player_table(document, format)
    field = "payload.height_cm"
    if format == "csv":
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
        rows[3][rows[1].index(field)] = "not-a-height"
        output = io.StringIO(newline="")
        csv.writer(output, lineterminator="\r\n").writerows(rows)
        return output.getvalue().encode("utf-8")
    coordinate = _column_name(PLAYER_TABLE_COLUMNS.index(field) + 1) + "4"
    source = io.BytesIO(data)
    output = io.BytesIO()
    with zipfile.ZipFile(source) as archive, zipfile.ZipFile(output, "w") as rewritten:
        for item in archive.infolist():
            content = archive.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                sheet = ET.fromstring(content)
                cell = sheet.find(f".//{{{MAIN_XML}}}c[@r='{coordinate}']")
                assert cell is not None, coordinate
                cell.clear()
                cell.set("r", coordinate)
                cell.set("t", "inlineStr")
                inline = ET.SubElement(cell, f"{{{MAIN_XML}}}is")
                ET.SubElement(inline, f"{{{MAIN_XML}}}t").text = "not-a-height"
                content = ET.tostring(sheet, encoding="utf-8", xml_declaration=True)
            rewritten.writestr(item, content)
    return output.getvalue()


def _new_context(browser, language):
    context = browser.new_context(
        viewport={"width": 1440, "height": 1100}, accept_downloads=True
    )
    context.add_init_script(
        f"localStorage.setItem({json.dumps(LANGUAGE_KEY)}, {json.dumps(language)})"
    )
    context.tracing.start(screenshots=True, snapshots=True, sources=True)
    return context


def _upload(page, file):
    return _response(
        page, "POST", API + "/stages",
        lambda: page.get_by_label("Player file", exact=True).set_input_files(file),
        status=201,
    )


def _preview(page, stage_id, labels):
    return _response(
        page, "POST", f"{API}/stages/{stage_id}/preview",
        lambda: page.get_by_role("button", name=labels["preview"], exact=True).click(),
    )


def _publish(page, stage_id, labels, expect, *, status=200):
    consent = page.get_by_label(labels["consent"], exact=True)
    confirm = page.get_by_role("button", name=labels["confirm"], exact=True)
    expect(consent).not_to_be_checked()
    expect(confirm).to_be_disabled()
    consent.check()
    expect(confirm).to_be_enabled()
    return _response(
        page, "POST", f"{API}/stages/{stage_id}/confirm", confirm.click, status=status
    )


def _case(browser, server, web, root, database, language, format, expect):
    from beta_engine.application.player_package_tabular import parse_player_table
    from beta_engine.domain.run_packages import CanonicalPackageDocument

    case = language + "-" + format
    labels = LABELS[language]
    original = _fixture(case)
    package_id = original["package_id"]
    good_id, bad_id = [entity["source_entity_id"] for entity in original["entities"]]
    file = root / (case + "-invalid." + format)
    file.write_bytes(_bad_height_table(original, format))
    context = _new_context(browser, language)
    page = context.new_page()
    page.set_default_timeout(30000)
    page_errors, server_errors = [], []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on(
        "response",
        lambda response: server_errors.append((response.url, response.status))
        if response.status >= 500 else None,
    )
    evidence = {"case": case, "package_id": package_id, "format": format}
    try:
        page.goto(web + WEB)
        expect(page.get_by_role("heading", name=labels["heading"], exact=True)).to_be_visible()
        stage = _upload(page, file)
        stage_id = stage["stage_id"]
        evidence["stage_id"] = stage_id
        expect(page.get_by_label("Select " + bad_id, exact=True)).to_be_checked()
        immutable_upload = _stage_original(database, stage_id)
        assert immutable_upload is not None
        before = _version_rows(database, package_id)
        assert before == []

        review = _preview(page, stage_id, labels)
        assert review["can_publish"] is False
        rejected = next(row for row in review["rows"] if row["source_entity_id"] == bad_id)
        assert rejected["status"] == "invalid" and rejected["row_number"] == 4
        assert any("height_cm" in str(issue.get("field")) for issue in rejected["issues"])
        bad_row = page.locator("tr").filter(
            has=page.get_by_label("Select " + bad_id, exact=True)
        )
        expect(bad_row.get_by_label(labels["errors"])).to_contain_text(labels["row"])
        expect(bad_row.get_by_label(labels["errors"])).to_contain_text("height_cm")
        expect(page.get_by_role("button", name=labels["confirm"], exact=True)).to_be_disabled()
        assert _version_rows(database, package_id) == before
        page.screenshot(path=str(root / (case + "-localized-error.png")), full_page=True)

        # A valid independent row can be published, with fresh explicit consent.
        page.get_by_label("Select " + bad_id, exact=True).uncheck()
        review = _preview(page, stage_id, labels)
        assert review["can_publish"] and review["selected_entity_ids"] == [good_id]
        consent = page.get_by_label(labels["consent"], exact=True)
        consent.check()
        page.get_by_label("Select " + bad_id, exact=True).check()
        expect(page.get_by_role("region", name="Player import preview")).not_to_be_visible()
        assert _version_rows(database, package_id) == before
        page.get_by_label("Select " + bad_id, exact=True).uncheck()
        review = _preview(page, stage_id, labels)
        first = _publish(page, stage_id, labels, expect)
        assert first["created"] is True and first["source_version"] == 1
        assert [entity["source_entity_id"] for entity in first["document"]["entities"]] == [good_id]
        expect(page.get_by_text(labels["notice"], exact=True)).to_be_visible()
        preserved_stage = _http(server, "GET", f"{API}/stages/{stage_id}")
        assert len(preserved_stage["document"]["entities"]) == 2
        assert preserved_stage["document"]["entities"][1]["payload"]["height_cm"] == "not-a-height"
        first_sql = _version_rows(database, package_id)[0]
        page.screenshot(path=str(root / (case + "-partial-v1.png")), full_page=True)

        # Repair a raw invalid numeric string through the actual row editor.
        bad_row.get_by_text(labels["edit"], exact=True).click()
        height = page.get_by_label(bad_id + " height_cm", exact=True)
        expect(height).to_have_value("not-a-height")
        height.fill("181")
        page.get_by_label("Select " + good_id, exact=True).uncheck()
        page.get_by_label("Select " + bad_id, exact=True).check()
        collision = _preview(page, stage_id, labels)
        assert collision["can_publish"] is False
        assert any(issue["code"] == "source_version_divergence" for issue in collision["issues"])
        assert _version_rows(database, package_id) == [first_sql]
        page.get_by_role("button", name=labels["next"], exact=True).click()
        next_review = _preview(page, stage_id, labels)
        assert next_review["can_publish"] is True
        assert next_review["source_document"]["source_version"] == 2
        assert next_review["source_document"]["parent_source_fingerprint"] == first["source_fingerprint"]
        second = _publish(page, stage_id, labels, expect)
        assert second["created"] is True and second["source_version"] == 2
        assert [entity["source_entity_id"] for entity in second["document"]["entities"]] == [bad_id]
        assert second["document"]["entities"][0]["payload"]["height_cm"] == 181
        assert _version_rows(database, package_id)[0] == first_sql
        assert _stage_original(database, stage_id) == immutable_upload
        assert _source(server, package_id, 1)["document"] == first["document"]

        # Build the expected hash without passing those floats through JavaScript.
        expected = deepcopy(original)
        expected["source_version"] = 2
        expected["parent_source_fingerprint"] = first["source_fingerprint"]
        expected["entities"] = [expected["entities"][1]]
        expected["entities"][0]["payload"]["height_cm"] = 181
        assert second["source_fingerprint"] == CanonicalPackageDocument.model_validate(expected).source_fingerprint
        stored = _http(server, "GET", f"{API}/stages/{stage_id}")
        assert '"weight_kg":74.0' in stored["document_json"]
        assert '"synthetic_numeric_token":1.0' in stored["document_json"]
        page.screenshot(path=str(root / (case + "-repaired-v2.png")), full_page=True)

        # Download from the production browser link, re-upload, and compare the
        # complete canonical document, ordered arrays, provenance and source hash.
        source_panel = page.get_by_role("region", name="Player source version", exact=True)
        exported = root / (case + "-export-v2." + format)
        with page.expect_download() as downloading:
            source_panel.get_by_role("link", name="Export " + format.upper(), exact=True).click()
        downloading.value.save_as(exported)
        parsed = parse_player_table(exported.read_bytes(), format)
        assert parsed["issues"] == []
        assert CanonicalPackageDocument.model_validate(parsed["document"]).source_fingerprint == second["source_fingerprint"]
        roundtrip = _upload(page, exported)
        roundtrip_id = roundtrip["stage_id"]
        repeated = _preview(page, roundtrip_id, labels)
        assert repeated["publication"] == "unchanged" and repeated["can_publish"]
        assert repeated["source_fingerprint"] == second["source_fingerprint"]

        # A genuine second HTTP client invalidates the reviewed revision.
        page.get_by_label(labels["consent"], exact=True).check()
        changed_stage = _http(
            server, "PUT", f"{API}/stages/{roundtrip_id}",
            {"expected_revision": roundtrip["revision"], "document_json": roundtrip["document_json"]},
        )
        stale = _response(
            page, "POST", f"{API}/stages/{roundtrip_id}/confirm",
            lambda: page.get_by_role("button", name=labels["confirm"], exact=True).click(),
            status=409,
        )
        assert "stale_stage" in json.dumps(stale)
        assert len(_version_rows(database, package_id)) == 2
        expect(page.get_by_role("alert")).to_be_visible()
        page.reload()
        expect(page.get_by_label("Select " + bad_id, exact=True)).to_be_checked()
        repeated = _preview(page, roundtrip_id, labels)
        assert repeated["revision"] == changed_stage["revision"]
        retry = _publish(page, roundtrip_id, labels, expect)
        assert retry["created"] is False
        assert retry["source_fingerprint"] == second["source_fingerprint"]
        assert retry["document"] == second["document"]
        assert len(_version_rows(database, package_id)) == 2

        evidence.update({
            "version_1_fingerprint": first["source_fingerprint"],
            "version_2_fingerprint": second["source_fingerprint"],
            "first_version_sql_unchanged": True,
            "original_upload_revision_unchanged": True,
            "partial_entity_ids": [good_id],
            "repaired_entity_ids": [bad_id],
            "roundtrip_stage_id": roundtrip_id,
            "recovered_stage": stored,
            "expected_sources": [first, second],
            "localized_row": rejected["row_number"],
            "stale_confirmation_status": 409,
            "roundtrip_created": retry["created"],
        })
        assert not page_errors, page_errors
        assert not server_errors, server_errors
        return evidence
    except Exception:
        page.screenshot(path=str(root / (case + "-failure.png")), full_page=True)
        raise
    finally:
        context.tracing.stop(path=str(root / (case + "-trace.zip")))
        context.close()


def _raw_repair_case(browser, server, web, root, expect):
    """Malformed entity structures stay repairable; unapplied raw edits block preview."""
    labels = LABELS["en"]
    context = _new_context(browser, "en")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        candidate = _fixture("raw-repair")
        broken = deepcopy(candidate)
        broken["entities"] = [{}]
        upload = root / "synthetic-invalid-entity.json"
        upload.write_text(json.dumps(broken), encoding="utf-8")
        page.goto(web + WEB)
        stage = _upload(page, upload)
        page.get_by_text(labels["raw"], exact=True).click()
        raw = page.get_by_label("Player staging document", exact=True)
        raw.fill(json.dumps(candidate, ensure_ascii=False))
        page.get_by_role("button", name=labels["use_raw"], exact=True).click()
        review = _preview(page, stage["stage_id"], labels)
        assert review["can_publish"] is True
        expect(page.get_by_role("button", name=labels["confirm"], exact=True)).to_be_disabled()
        # The raw text is intentionally NOT applied. The browser may not preview
        # and publish the older document behind the user's visible edits.
        raw.fill(raw.input_value().replace('"Alex"', '"Unapplied synthetic edit"'))
        expect(page.get_by_role("button", name=labels["preview"], exact=True)).to_be_disabled()
        expect(page.get_by_role("region", name="Player import preview")).not_to_be_visible()
        assert _http(server, "GET", API + "/" + candidate["package_id"] + "/versions") == {"versions": []}
        assert not errors, errors
        page.screenshot(path=str(root / "raw-repair-unapplied.png"), full_page=True)
        return {"stage_id": stage["stage_id"], "published": False, "crashes": errors}
    except Exception:
        page.screenshot(path=str(root / "raw-repair-failure.png"), full_page=True)
        raise
    finally:
        context.tracing.stop(path=str(root / "raw-repair-trace.zip"))
        context.close()


def _verify_restart(browser, server, web, root, cases, expect):
    for case in cases:
        package_id = case["package_id"]
        for expected in case["expected_sources"]:
            actual = _source(server, package_id, expected["source_version"])
            assert actual["document"] == expected["document"]
            assert actual["source_fingerprint"] == expected["source_fingerprint"]
        restored = _http(server, "GET", f"{API}/stages/{case['stage_id']}")
        assert restored == case["recovered_stage"]
        language = case["case"].split("-", 1)[0]
        labels = LABELS[language]
        context = _new_context(browser, language)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            page.goto(web + WEB + "?stage=" + parse.quote(case["stage_id"]))
            expect(page.get_by_role("heading", name=labels["heading"], exact=True)).to_be_visible()
            bad_id = case["repaired_entity_ids"][0]
            row = page.locator("tr").filter(has=page.get_by_label("Select " + bad_id, exact=True))
            row.get_by_text(labels["edit"], exact=True).click()
            expect(page.get_by_label(bad_id + " height_cm", exact=True)).to_have_value("181")
            _response(
                page, "GET", f"{API}/{package_id}/versions/2",
                lambda: page.get_by_role("button", name=package_id + " · v2", exact=True).click(),
            )
            source_panel = page.get_by_role("region", name="Player source version", exact=True)
            expect(source_panel.get_by_role("heading", name=package_id + " · v2", exact=True)).to_be_visible()
            assert not errors, errors
            page.screenshot(path=str(root / (case["case"] + "-restart.png")), full_page=True)
            case["physical_restart_verified"] = True
        finally:
            context.tracing.stop(path=str(root / (case["case"] + "-restart-trace.zip")))
            context.close()



def _write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )


def _new_evidence():
    return {
        "schema_version": "player_package_browser_acceptance.v2",
        "transport": "real Chromium + HTTP + SQLite + sequential OS processes",
        "scope": "Player source staging/publication and Run runtime application",
        "network_mocked": False,
        "cases": [],
        "passed": False,
    }


def _assert_port_closed(port):
    try:
        connection = socket.create_connection(("127.0.0.1", port), timeout=2)
    except ConnectionRefusedError:
        return
    connection.close()
    raise AssertionError(f"API port {port} still has a listener")


def _saved_history_snapshot(database, runtime):
    run_ids = sorted({case["run_id"] for case in runtime["cases"]})
    assert len(run_ids) == 2, run_ids
    connection = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    try:
        cursor = connection.execute(
            "SELECT * FROM branch_saved_revisions WHERE run_id IN (?, ?) "
            "ORDER BY run_id, branch_id, sequence, revision_id",
            run_ids,
        )
        columns = [column[0] for column in cursor.description]
        rows = [list(row) for row in cursor.fetchall()]
    finally:
        connection.close()
    run_column = columns.index("run_id")
    revision_column = columns.index("revision_id")
    assert {row[run_column] for row in rows} == set(run_ids)
    revision_ids = {row[revision_column] for row in rows}
    for case in runtime["cases"]:
        assert case["old_saved_revision"] in revision_ids
        assert case["match_saved_revision"] in revision_ids
    return {"run_ids": run_ids, "columns": columns, "rows": rows}


def _run_browser_phase(args):
    """Run one app, its API thread and browser inside this new OS process."""
    root = args.root
    database = root / "player-packages.sqlite"
    phase = {
        "schema_version": "player_package_browser_process_phase.v1",
        "phase": args.phase,
        "backend_pid": os.getpid(),
        "parent_pid": os.getppid(),
        "database_path": str(database),
        "api_port": args.api_port,
        "started_at_unix": time.time(),
        "api_started": False,
        "api_thread_stopped": False,
        "passed": False,
        "evidence": _new_evidence(),
    }
    server = None
    try:
        from playwright.sync_api import expect, sync_playwright
        from scripts.player_package_runtime_browser import (
            run_runtime_browser,
            verify_runtime_browser_restart,
        )

        if args.phase == "before":
            assert not database.exists(), "BEFORE requires a fresh disposable database"
        else:
            assert database.is_file(), "AFTER requires the existing saved database"
            before = json.loads((root / "phase-before.json").read_text(encoding="utf-8"))
            assert before["phase"] == "before" and before["passed"] is True
            assert before["database_path"] == str(database)
            assert before["api_port"] == args.api_port
            assert before["backend_pid"] != os.getpid()
            phase["evidence"] = before["evidence"]
        evidence = phase["evidence"]
        assert evidence["schema_version"] == "player_package_browser_acceptance.v2"
        expect.set_options(timeout=30000)
        with sync_playwright() as playwright:
            launch = {"headless": True, "args": ["--no-sandbox"]}
            if args.chromium:
                launch["executable_path"] = args.chromium
            browser = playwright.chromium.launch(**launch)
            try:
                with _api_server(database, args.api_port) as server:
                    # A foreign /health response must never count as our API.
                    assert server.server.started and server.thread.is_alive()
                    assert server.server.config.port == args.api_port
                    phase["api_started"] = True
                    _wait_web(args.web_url)
                    if args.phase == "before":
                        for language, format in (("cs", "csv"), ("en", "xlsx")):
                            result = _case(
                                browser, server, args.web_url, root, database,
                                language, format, expect,
                            )
                            evidence["cases"].append(result)
                            print("Player source browser passed: " + result["case"], flush=True)
                        evidence["raw_repair"] = _raw_repair_case(
                            browser, server, args.web_url, root, expect
                        )
                        evidence["runtime"] = run_runtime_browser(
                            browser, server, args.web_url, root, expect
                        )
                    else:
                        _verify_restart(
                            browser, server, args.web_url, root,
                            evidence["cases"], expect,
                        )
                        verify_runtime_browser_restart(
                            browser, server, args.web_url, root,
                            evidence["runtime"], expect,
                        )
                        history = json.loads(
                            (root / "saved-history-before.json").read_text(encoding="utf-8")
                        )
                        assert history["run_ids"] == sorted(
                            {case["run_id"] for case in evidence["runtime"]["cases"]}
                        )
                        revision_column = history["columns"].index("revision_id")
                        verified_ids = []
                        phase["saved_history_verified_revision_ids"] = verified_ids
                        # Raw Saved v2 rows are envelopes. Authenticate every
                        # materialized revision, including intermediate-only nodes.
                        for row in history["rows"]:
                            revision_id = row[revision_column]
                            assert server.app.state.runtime.repository.verify_branch_saved_revision_hash(
                                revision_id=revision_id
                            ), revision_id
                            verified_ids.append(revision_id)
                        verified_ids.sort()
                # The shared helper joins for a bounded interval; check its result.
                assert not server.thread.is_alive(), "API thread did not stop cleanly"
                phase["api_thread_stopped"] = True
            finally:
                browser.close()
        phase["passed"] = True
    except BaseException as error:
        phase["failure"] = repr(error)
        raise
    finally:
        if server is not None:
            phase["api_thread_stopped"] = not server.thread.is_alive()
        phase["finished_at_unix"] = time.time()
        _write_json(root / f"phase-{args.phase}.json", phase)


def _run_process_phase(args, name, process_records):
    """Wait for this actual child to exit before the caller starts another."""
    root = args.root
    script = Path(__file__).resolve()
    log_path = root / f"process-{name}.log"
    record = {
        "phase": name,
        "pid": None,
        "started_at_unix": time.time(),
        "exited_at_unix": None,
        "started_monotonic": time.monotonic(),
        "exited_monotonic": None,
        "exit_code": None,
        "process_exited": False,
        "timed_out": False,
        "stdout_stderr_log": log_path.name,
        "phase_file": f"phase-{name}.json",
    }
    process_records.append(record)
    command = [
        sys.executable, "-u", str(script),
        "--root", str(root), "--web-url", args.web_url,
        "--api-port", str(args.api_port), "--phase", name,
    ]
    if args.chromium:
        command.extend(["--chromium", args.chromium])
    child = None
    try:
        with log_path.open("w", encoding="utf-8") as log:
            child = subprocess.Popen(
                command, cwd=script.parents[1], stdout=log,
                stderr=subprocess.STDOUT,
            )
            record["pid"] = child.pid
            try:
                # Never shrink the existing 15-minute browser job budget.
                record["exit_code"] = child.wait(timeout=15 * 60)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                raise RuntimeError(f"{name} process exceeded 15 minutes; see {log_path}")
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=30)
                record["exit_code"] = child.returncode
                record["process_exited"] = child.poll() is not None
                record["exited_at_unix"] = time.time()
                record["exited_monotonic"] = time.monotonic()
        if record["exit_code"] != 0:
            raise RuntimeError(
                f"{name} process {child.pid} exited {record['exit_code']}; see {log_path}"
            )
        phase = json.loads((root / record["phase_file"]).read_text(encoding="utf-8"))
        assert phase["schema_version"] == "player_package_browser_process_phase.v1"
        assert phase["phase"] == name and phase["passed"] is True
        assert phase["backend_pid"] == child.pid
        assert phase["parent_pid"] == os.getpid()
        assert phase["api_started"] is True and phase["api_thread_stopped"] is True
        assert phase["database_path"] == str(root / "player-packages.sqlite")
        assert phase["api_port"] == args.api_port
        print(
            f"Player browser {name} process {child.pid} completed with exit 0",
            flush=True,
        )
        # Keep the familiar source-case results visible in the CI job log too.
        for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("Player source browser passed:"):
                print(line, flush=True)
        return phase
    except BaseException:
        if log_path.exists():
            print(log_path.read_text(encoding="utf-8", errors="replace")[-12000:],
                  file=sys.stderr, flush=True)
        raise


def _run_acceptance(args):
    root = args.root
    database = root / "player-packages.sqlite"
    evidence = _new_evidence()
    process_proof = {
        "parent_pid": os.getpid(),
        "database_path": str(database),
        "api_port": args.api_port,
        "phases": [],
        "verified": False,
    }
    evidence["process_restart"] = process_proof
    try:
        if database.exists():
            raise ValueError("Use a fresh disposable acceptance directory")
        _assert_port_closed(args.api_port)
        before = _run_process_phase(args, "before", process_proof["phases"])
        evidence.update(before["evidence"])
        first = process_proof["phases"][0]
        assert first["exit_code"] == 0 and first["process_exited"]
        _assert_port_closed(args.api_port)
        process_proof["listener_closed_between_processes"] = True
        snapshot_before = _saved_history_snapshot(database, evidence["runtime"])
        _write_json(root / "saved-history-before.json", snapshot_before)

        # BEFORE has been reaped, its API port is closed and only disk evidence
        # is transferred. AFTER creates a new app and browser in another PID.
        after = _run_process_phase(args, "after", process_proof["phases"])
        second = process_proof["phases"][1]
        assert first["pid"] != second["pid"]
        assert os.getpid() not in (first["pid"], second["pid"])
        assert first["exited_monotonic"] <= second["started_monotonic"]
        assert second["exit_code"] == 0 and second["process_exited"]
        _assert_port_closed(args.api_port)
        evidence.update(after["evidence"])
        snapshot_after = _saved_history_snapshot(database, evidence["runtime"])
        _write_json(root / "saved-history-after.json", snapshot_after)
        assert snapshot_after == snapshot_before, "Saved history changed across process restart"
        revision_column = snapshot_before["columns"].index("revision_id")
        expected_revision_ids = sorted(
            row[revision_column] for row in snapshot_before["rows"]
        )
        assert after["saved_history_verified_revision_ids"] == expected_revision_ids
        history_bytes = json.dumps(
            snapshot_before, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
        process_proof.update({
            "backend_pids": [first["pid"], second["pid"]],
            "first_exit_zero_before_second_started": True,
            "both_api_threads_stopped": True,
            "listener_closed_after_second_process": True,
            "saved_history_unchanged": True,
            "saved_history_revision_count": len(snapshot_before["rows"]),
            "saved_history_materialized_verified": True,
            "saved_history_verified_revision_ids": expected_revision_ids,
            "saved_history_sha256": hashlib.sha256(history_bytes).hexdigest(),
            "saved_history_files": ["saved-history-before.json", "saved-history-after.json"],
            "verified": True,
        })
        evidence["passed"] = True
        source_ui = evidence["runtime"]["source_ui"]
        summary = {
            "schema_version": evidence["schema_version"],
            "process_proof": {
                "parent_pid": process_proof["parent_pid"],
                "backend_pids": process_proof["backend_pids"],
                "phases": [
                    {key: record[key] for key in (
                        "phase", "pid", "exit_code", "process_exited",
                        "started_monotonic", "exited_monotonic",
                    )}
                    for record in process_proof["phases"]
                ],
                "first_exit_zero_before_second_started": True,
                "both_api_threads_stopped": True,
                "listener_closed_between_processes": True,
                "saved_history_revision_count": process_proof["saved_history_revision_count"],
                "saved_history_sha256": process_proof["saved_history_sha256"],
                "saved_history_unchanged": True,
                "saved_history_materialized_verified": True,
                "verified": True,
            },
            "source_ui": {
                key: source_ui[key] for key in (
                    "publication", "language", "format", "stage_id", "input_sha256",
                    "package_id", "source_version", "source_fingerprint", "source_entity_ids",
                )
            },
        }
        print("PLAYER_PACKAGE_PROCESS_PROOF " + json.dumps(summary, sort_keys=True), flush=True)
        print("Player source browser and new OS process restart passed", flush=True)
    except BaseException as error:
        evidence["passed"] = False
        evidence["failure"] = repr(error)
        raise
    finally:
        _write_json(root / "evidence.json", evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--web-url", default=os.environ.get("PLAYER_PACKAGE_WEB_URL", "http://127.0.0.1:5173"))
    parser.add_argument("--api-port", type=int, default=int(os.environ.get("PLAYER_PACKAGE_API_PORT", "8000")))
    parser.add_argument("--chromium", default=os.environ.get("CHROME_BIN"))
    parser.add_argument("--phase", choices=("before", "after"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.root = args.root.resolve()
    args.root.mkdir(parents=True, exist_ok=True)
    if args.phase is not None:
        _run_browser_phase(args)
    else:
        _run_acceptance(args)


if __name__ == "__main__":
    main()
