"""Browser proof of Player Run copies, date review, explicit Save and real matches.

Called by the source/staging harness against its disposable production HTTP app.
Empty Run and World fixtures use real HTTP setup commands. The same authored57
pair is uploaded as CSV, repaired and published through the Czech source UI,
then applied to both Runs, Saved, played and replayed through browser gestures.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from urllib.parse import quote, urlsplit

from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.infrastructure.db.initial_world_state import get_initial_world
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
from tests.api.test_saved_revision_history_api import _request
from tests.domain.test_player_package_runtime import sources


def _http(server, method, path, body=None, *, status=200):
    actual, value = _request(method, server.base_url + path, body)
    assert actual == status, (method, path, actual, value)
    return value


def _response(page, method, path, action, *, status=200):
    with page.expect_response(
        lambda response: response.request.method == method
        and urlsplit(response.url).path == path
    ) as pending:
        action()
    response = pending.value
    assert response.status == status, (path, response.status, response.text())
    return response.json()


def _context(browser, language="en"):
    context = browser.new_context(
        viewport={"width": 1440, "height": 1100},
        locale="cs-CZ" if language == "cs" else "en-US",
    )
    context.add_init_script(
        "localStorage.setItem('squash-engine-language-v1', " + json.dumps(language) + ")"
    )
    context.tracing.start(screenshots=True, snapshots=True, sources=True)
    return context


def _paths(run, branch):
    selected = "/" + quote(run, safe="") + "/branches/" + quote(branch, safe="")
    return {
        "player": "/admin/runs" + selected + "/player-packages",
        "package": "/admin/runs" + selected + "/packages",
        "draft": "/run-containers" + selected + "/working-draft",
        "roster": "/admin/runs" + selected + "/saved-players",
        "match": "/admin/runs" + selected + "/authoritative-simulation/calendar-standalone-match",
    }


def _world(server, run, branch):
    with server.app.state.runtime.repository._session_factory() as session:
        return get_initial_world(session, run_id=run, branch_id=branch)


def _saved_hash(server, revision):
    with server.app.state.runtime.repository._session_factory() as session:
        raw = session.get(BranchSavedRevisionModel, revision).payload_json
    return hashlib.sha256(raw.encode()).hexdigest()


def _publish_source(browser, server, web, root, document, expect):
    """Publish this exact full57 pair through real CSV upload, repair and consent."""
    from beta_engine.application.player_package_tabular import export_player_table

    entity_ids = [entity.source_entity_id for entity in document.entities]
    bad_id = entity_ids[1]
    exported = export_player_table(document.model_dump(mode="json"), "csv")
    rows = list(csv.reader(io.StringIO(exported.decode("utf-8-sig"), newline="")))
    rows[3][rows[1].index("payload.height_cm")] = "not-a-height"
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator="\r\n").writerows(rows)
    invalid_csv = buffer.getvalue().encode("utf-8")
    input_file = root / "runtime-cs-csv-invalid.csv"
    input_file.write_bytes(invalid_csv)
    context = _context(browser, "cs")
    page = context.new_page()
    page.set_default_timeout(30000)
    crashes, failures = [], []
    page.on("pageerror", lambda error: crashes.append(str(error)))
    page.on("response", lambda response: failures.append(response.url) if response.status >= 500 else None)
    try:
        page.goto(web + "/admin/packages/players")
        expect(page.get_by_role("heading", name="Hráčské balíčky", exact=True)).to_be_visible()
        stage = _response(
            page, "POST", "/admin/player-packages/stages",
            lambda: page.get_by_label("Player file", exact=True).set_input_files(input_file),
            status=201,
        )
        path = "/admin/player-packages/stages/" + stage["stage_id"]
        assert stage["document"]["provenance"] == document.provenance
        for entity_id in entity_ids:
            expect(page.get_by_label("Select " + entity_id, exact=True)).to_be_checked()
        preview_button = page.get_by_role("button", name="Zkontrolovat vybraný obsah", exact=True)
        invalid = _response(page, "POST", path + "/preview", preview_button.click)
        assert invalid["can_publish"] is False
        rejected = next(row for row in invalid["rows"] if row["source_entity_id"] == bad_id)
        assert rejected["status"] == "invalid" and rejected["row_number"] == 4
        assert any("height_cm" in str(issue.get("field")) for issue in rejected["issues"])
        bad_row = page.locator("tr").filter(has=page.get_by_label("Select " + bad_id, exact=True))
        expect(bad_row.get_by_label("Chyby importu")).to_contain_text("řádek 4")
        expect(bad_row.get_by_label("Chyby importu")).to_contain_text("height_cm")
        confirm = page.get_by_role("button", name="Potvrdit zdrojový balíček", exact=True)
        expect(confirm).to_be_disabled()
        assert _http(server, "GET", "/admin/player-packages/" + document.package_id + "/versions") == {"versions": []}
        page.screenshot(path=str(root / "runtime-cs-csv-localized-error.png"), full_page=True)

        bad_row.get_by_text("Opravit pole hráče", exact=True).click()
        height = page.get_by_label(bad_id + " height_cm", exact=True)
        expect(height).to_have_value("not-a-height")
        height.fill("181")
        repaired = _response(page, "POST", path + "/preview", preview_button.click)
        assert repaired["can_publish"], repaired
        assert repaired["selected_entity_ids"] == entity_ids
        assert repaired["source_fingerprint"] == document.source_fingerprint
        consent = page.get_by_label(
            "Potvrzuji uložení přesně vybraných definic do zdrojové verze.", exact=True
        )
        expect(consent).not_to_be_checked()
        expect(confirm).to_be_disabled()
        consent.check()
        expect(confirm).to_be_enabled()
        published = _response(page, "POST", path + "/confirm", confirm.click)
        assert published["created"] is True and published["source_version"] == 1
        assert published["package_id"] == document.package_id
        assert published["source_fingerprint"] == document.source_fingerprint
        assert published["document"] == document.model_dump(mode="json")
        actual = _http(server, "GET", "/admin/player-packages/" + published["package_id"] + "/versions/1")
        assert actual["document"] == published["document"]
        assert actual["source_fingerprint"] == published["source_fingerprint"]
        expect(page.get_by_text("Zdrojová verze uložena. Run se zatím nezměnil.", exact=True)).to_be_visible()
        canonical_file = root / "runtime-synthetic-source.json"
        canonical_file.write_text(
            CanonicalPackageDocument.model_validate(published["document"]).model_dump_json(indent=2),
            encoding="utf-8",
        )
        page.screenshot(path=str(root / "runtime-cs-csv-published-pair.png"), full_page=True)
        assert not crashes and not failures, (crashes, failures)
        return published, {
            "language": "cs", "format": "csv", "publication": "browser_upload_repair_explicit_confirm",
            "stage_id": stage["stage_id"], "input_file": input_file.name,
            "input_sha256": hashlib.sha256(invalid_csv).hexdigest(),
            "canonical_file": canonical_file.name, "source_fingerprint": published["source_fingerprint"],
            "package_id": published["package_id"], "source_version": published["source_version"],
            "source_entity_ids": entity_ids,
            "repair": {"row": 4, "field": "payload.height_cm", "before": "not-a-height", "after": 181},
            "browser_crashes": crashes, "server_errors": failures,
        }
    except Exception:
        page.screenshot(path=str(root / "runtime-cs-csv-source-failure.png"), full_page=True)
        raise
    finally:
        context.tracing.stop(path=str(root / "runtime-cs-csv-source-trace.zip"))
        context.close()


def _source_bindings(world, source):
    """Prove immutable source identity, payload, provenance and all57 in the Run."""
    document = CanonicalPackageDocument.model_validate(source["document"])
    assert document.source_fingerprint == source["source_fingerprint"]
    players = {player.source_entity.source_entity_id: player for player in world.players}
    assert set(players) == {entity.source_entity_id for entity in document.entities}
    bindings = []
    for entity in document.entities:
        player = players[entity.source_entity_id]
        frozen = player.source_entity
        assert frozen.source_package_id == source["package_id"]
        assert frozen.source_package_version == source["source_version"]
        assert frozen.source_package_fingerprint == source["source_fingerprint"]
        assert frozen.source_baseline_fingerprint == frozen.content_fingerprint == entity.fingerprint
        assert frozen.payload == entity.payload and frozen.references == entity.references
        assert frozen.provenance == "package" and player.source_generation == "imported"
        attributes = entity.payload["baseline"]["attributes"]
        assert len(attributes) == 57 and player.definition["baseline"]["attributes"] == attributes
        bindings.append({
            "source_entity_id": entity.source_entity_id, "source_entity_fingerprint": entity.fingerprint,
            "source_package_fingerprint": frozen.source_package_fingerprint,
            "run_local_id": frozen.run_local_id, "player_id": player.player_id,
            "authored_attribute_count": len(attributes), "height_cm": frozen.payload["height_cm"],
        })
    return bindings


def _prepare_run(server, width, world):
    created = _http(server, "POST", "/run-containers", {
        "display_name": "Synthetic Player browser W" + str(width),
        "calendar": {
            "weeks_per_year": width, "season_start_year_week": 1 if width == 52 else 37,
            "start_year": 2000, "season_count": 50,
        },
    }, status=201)
    run, branch = created["run_id"], created["viewer_branch_id"]
    paths = _paths(run, branch)
    raw = world.model_dump(mode="json")
    preview = _http(server, "POST", paths["package"] + "/preview", {"document": raw})
    _http(server, "POST", paths["package"] + "/confirm", {
        "document": raw, "command_id": "copy-synthetic-runtime-world",
        "expected_head_revision_id": preview["saved_head_revision_id"],
        "expected_draft_version": preview["draft_version"],
        "expected_state_fingerprint": preview["current_state_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "selected_entities": [world.package_id + "/" + entity.source_entity_id for entity in world.entities],
        "conflict_resolutions": {},
    })
    draft = _http(server, "GET", paths["draft"])
    saved = _http(server, "POST", paths["draft"] + "/save", {
        "expected_draft_version": draft["draft_version"],
    }, status=201)
    return run, branch, saved["saved_revision"]["revision_id"]


def _preview(page, paths):
    return _response(
        page, "POST", paths["player"] + "/preview",
        lambda: page.get_by_role("button", name="Prepare preview", exact=True).click(),
    )


def _confirm(page, paths, expect):
    button = page.get_by_role("button", name="Confirm into Working", exact=True)
    expect(button).to_be_disabled()
    page.get_by_label(
        "I approve the reviewed selection and its application to Working in this Branch.", exact=True
    ).check()
    expect(button).to_be_enabled()
    return _response(page, "POST", paths["player"] + "/confirm", button.click)


def _save(page, paths, expect):
    button = page.get_by_role("button", name="Save", exact=True)
    expect(button).to_be_disabled()
    page.get_by_label(
        "Save the entire current Working Draft, including all other pending changes.", exact=True
    ).check()
    saved = _response(page, "POST", paths["draft"] + "/save", button.click, status=201)
    expect(page.get_by_text("Matches its Saved base", exact=False)).to_be_visible()
    return saved


def _open_match(page, expect):
    choice = page.get_by_role(
        "button", name=re.compile(r"^(Open a standalone match|Close the match panel)$")
    )
    expect(choice).to_be_enabled()
    opening = page.get_by_role("button", name="Open a standalone match", exact=True)
    if opening.is_visible():
        opening.click()
    return page.get_by_role("region", name="Calendar native standalone match", exact=True)


def _apply_url(web, package_id, run, branch):
    return (web + "/admin/packages/players/" + quote(package_id, safe="")
            + "/versions/1/apply?run=" + quote(run, safe="") + "&branch=" + quote(branch, safe=""))


def run_runtime_browser(browser, server, web, root, expect) -> dict:
    world, player_source = sources(61)
    body = player_source.model_dump(mode="json")
    body["package_id"] = "synthetic-runtime-browser-players"
    body["provenance"]["acceptance_case"] = "authored57-csv-repair-runtime-browser"
    body["entities"][1]["payload"]["height_cm"] = 181
    expected_source = CanonicalPackageDocument.model_validate(body)
    source, source_ui = _publish_source(browser, server, web, root, expected_source, expect)
    player_source = CanonicalPackageDocument.model_validate(source["document"])
    evidence = {
        "source": source, "source_ui": source_ui, "network_mocked": False, "cases": [],
        "setup": {
            "run_creation": "real_http_command",
            "world_application": "real_http_package_preview_confirm_and_save",
            "player_publication": "real_cs_csv_browser_upload_repair_publish",
        },
    }
    for width in (52, 61):
        run, branch, old_head = _prepare_run(server, width, world)
        paths = _paths(run, branch)
        old_hash = _saved_hash(server, old_head)
        context = _context(browser)
        page = context.new_page()
        crashes, failures = [], []
        page.on("pageerror", lambda error: crashes.append(str(error)))
        page.on("response", lambda response: failures.append(response.url) if response.status >= 500 else None)
        try:
            page.goto(_apply_url(web, source["package_id"], run, branch))
            expect(page.get_by_role("heading", name="Apply Player Package to a Run", exact=True)).to_be_visible()
            expect(page.get_by_role("combobox", name="Run", exact=True)).to_have_value(run)
            expect(page.get_by_role("combobox", name="Branch", exact=True)).to_have_value(branch)
            expect(page.get_by_role("button", name="Prepare preview", exact=True)).to_be_enabled()
            reviewed = _preview(page, paths)
            if width == 52:
                assert not reviewed["player_review"]["can_apply"]
                expect(page.get_by_role("button", name="Confirm into Working", exact=True)).to_be_disabled()
                assert _world(server, run, branch) is None
                for entity in player_source.entities:
                    label = player_source.package_id + "/" + entity.source_entity_id
                    selected = "Select " + entity.payload["given_name"] + " " + entity.payload["family_name"] + " · " + label
                    row = page.locator("tr").filter(has=page.get_by_label(selected, exact=True))
                    row.get_by_text("Review date mapping", exact=True).click()
                    row.get_by_label("Use explicitly entered target dates", exact=True).check()
                    page.get_by_label("Birth year · " + label, exact=True).fill("1980")
                    page.get_by_label("Birth week · " + label, exact=True).fill("17")
                    page.get_by_label("Baseline year · " + label, exact=True).fill("2000")
                    page.get_by_label("Baseline week · " + label, exact=True).fill("1")
                reviewed = _preview(page, paths)
            assert reviewed["player_review"]["can_apply"], reviewed
            runtime_review = reviewed["player_review"]["runtime"]
            assert all(row["source_age_years"] == 20 and row["source_age_weeks"] == 1240 for row in runtime_review["players"])
            assert all(row["age_years"] == (19 if width == 52 else 20) for row in runtime_review["players"])
            review_row = page.get_by_role("table", name="Server player preview", exact=True).locator("tbody tr").first
            expect(review_row).to_contain_text("Source: 20 years · 1240 weeks")
            expect(review_row).to_contain_text("Target: " + ("19 years · 1024 weeks" if width == 52 else "20 years · 1240 weeks"))
            expect(review_row).to_contain_text("Explicitly mapped" if width == 52 else "Source dates unchanged")
            assert _world(server, run, branch) is None
            assert _http(server, "GET", paths["roster"])["total"] == 0
            assert _saved_hash(server, old_head) == old_hash
            page.screenshot(path=str(root / f"runtime-w{width}-review.png"), full_page=True)
            applied = _confirm(page, paths, expect)
            assert not applied["already_applied"]
            expect(page.get_by_text("Contains unsaved changes", exact=False)).to_be_visible()
            installed = _world(server, run, branch)
            assert installed.schema_version == "initial_world_state.v3"
            assert installed.fingerprint == reviewed["player_review"]["runtime"]["initial_world_fingerprint"]
            bindings = _source_bindings(installed, source)
            version = next(
                item for item in applied["state"]["package_versions"]
                if item["package_id"] == source["package_id"] and item["source_version"] == source["source_version"]
            )
            assert version["source_fingerprint"] == source["source_fingerprint"]
            assert version["provenance"] == source["document"]["provenance"]
            assert set(version["applied_entity_ids"]) == set(source_ui["source_entity_ids"])
            assert _http(server, "GET", paths["roster"])["total"] == 0
            page.screenshot(path=str(root / f"runtime-w{width}-working.png"), full_page=True)
            _save(page, paths, expect)
            roster = _http(server, "GET", paths["roster"])
            assert roster["total"] == 2
            assert all(player["country_code"] == "BBB" for player in roster["players"])
            assert _saved_hash(server, old_head) == old_hash
            repeat = _preview(page, paths)
            assert repeat["player_review"]["runtime"]["already_materialized"]
            repeated = _confirm(page, paths, expect)
            assert repeated["already_applied"]
            expect(page.get_by_text("Matches its Saved base", exact=False)).to_be_visible()
            assert _world(server, run, branch).fingerprint == installed.fingerprint

            panel = _open_match(page, expect)
            expect(panel.get_by_label("Audit reason", exact=True)).to_be_visible()
            panel.get_by_label("Audit reason", exact=True).fill("Synthetic authored57 browser proof")
            panel.get_by_label("Confirm actual match execution.", exact=True).check()
            played = _response(
                page, "POST", paths["match"] + "/simulate",
                lambda: panel.get_by_role("button", name="Play match", exact=True).click(), status=201,
            )
            match = played["match"]
            assert match["schema_version"] == "calendar_standalone_match.v2"
            canonical = match["canonical_source"]
            assert canonical["source_initial_world_fingerprint"] == installed.fingerprint
            assert {player["player_id"]: player for player in canonical["players"]} == {
                player.player_id: player.model_dump(mode="json") for player in installed.players
            }
            records = {record["player_id"]: record for record in canonical["records"]}
            assert set(records) == {player.player_id for player in installed.players}
            for player in installed.players:
                assert records[player.player_id]["attributes"] == player.source_entity.payload["baseline"]["attributes"]
            assert len(match["result"]["rally_log"]["events"]) > 20
            expect(panel.get_by_text("Unsaved result", exact=False)).to_be_visible()
            replay = _response(
                page, "GET", paths["match"] + "/calendar-opening-exhibition/replay",
                lambda: panel.get_by_role("button", name="Verify exact replay", exact=True).click(),
            )
            assert replay["exact_replay"] and replay["result"] == match["result"]
            if width == 61:
                # The existing match panel also performs a genuine reviewed Save.
                save_review = _response(
                    page, "GET", paths["match"] + "/save/preview",
                    lambda: panel.get_by_role("button", name="Review manual Save", exact=True).click(),
                )
                assert save_review["can_save"] and save_review["calendar_match_fingerprint"] == played["fingerprint"]
                save_button = panel.get_by_role("button", name="Save revision", exact=True)
                expect(save_button).to_be_disabled()
                panel.get_by_label("Confirm new Saved Revision.", exact=True).check()
                saved = _response(page, "POST", paths["match"] + "/save", save_button.click, status=201)
                expect(panel.get_by_text("Match saved to a new immutable revision. Verify the refreshed HEAD.", exact=True)).to_be_visible()
                page.get_by_role("button", name="Reload Saved and Working", exact=True).click()
                expect(page.get_by_text("Matches its Saved base", exact=False)).to_be_visible()
            else:
                # The parent refreshes Working after the nested command and
                # exposes the explicit whole-Draft Save for the same match.
                page.get_by_role("button", name="Reload Saved and Working", exact=True).click()
                expect(page.get_by_text("Contains unsaved changes", exact=False)).to_be_visible()
                saved = _save(page, paths, expect)
            match_head = saved["saved_revision"]["revision_id"]
            panel = _open_match(page, expect)
            expect(panel.get_by_text("Status: Saved", exact=False)).to_be_visible()
            assert _saved_hash(server, old_head) == old_hash
            assert _world(server, run, branch).fingerprint == installed.fingerprint
            current_source = _http(server, "GET", "/admin/player-packages/" + source["package_id"] + "/versions/1")
            assert current_source["source_fingerprint"] == source["source_fingerprint"]
            assert current_source["document"] == source["document"]
            assert not crashes and not failures, (crashes, failures)
            page.screenshot(path=str(root / f"runtime-w{width}-match-saved.png"), full_page=True)
            evidence["cases"].append({
                "width": width, "run_id": run, "branch_id": branch,
                "initial_world_fingerprint": installed.fingerprint,
                "player_ids": [player.player_id for player in installed.players],
                "source_identity_bindings": bindings, "source_to_match_verified": True,
                "source_preserved": True, "explicit_mapping_reviewed": width == 52,
                "old_saved_revision": old_head, "old_saved_payload_hash": old_hash,
                "match_saved_revision": match_head, "match": match,
                "match_fingerprint": played["fingerprint"], "replay_rallies": replay["rally_count"],
                "browser_crashes": crashes, "server_errors": failures,
            })
        except Exception:
            page.screenshot(path=str(root / f"runtime-w{width}-failure.png"), full_page=True)
            raise
        finally:
            context.tracing.stop(path=str(root / f"runtime-w{width}-trace.zip"))
            context.close()
    assert set(evidence["cases"][0]["player_ids"]).isdisjoint(evidence["cases"][1]["player_ids"])
    evidence["run_copies_are_independent"] = True
    return evidence


def verify_runtime_browser_restart(browser, server, web, root, evidence, expect) -> None:
    source = evidence["source"]
    actual = _http(server, "GET", "/admin/player-packages/" + source["package_id"] + "/versions/1")
    assert actual["document"] == source["document"] and actual["source_fingerprint"] == source["source_fingerprint"]
    source_ui = evidence["source_ui"]
    assert hashlib.sha256((root / source_ui["input_file"]).read_bytes()).hexdigest() == source_ui["input_sha256"]
    on_disk = CanonicalPackageDocument.model_validate_json(
        (root / source_ui["canonical_file"]).read_text(encoding="utf-8")
    )
    assert on_disk.source_fingerprint == source_ui["source_fingerprint"] == source["source_fingerprint"]
    for case in evidence["cases"]:
        run, branch, width = case["run_id"], case["branch_id"], case["width"]
        paths = _paths(run, branch)
        installed = _world(server, run, branch)
        assert installed.fingerprint == case["initial_world_fingerprint"]
        assert _source_bindings(installed, actual) == case["source_identity_bindings"]
        assert _saved_hash(server, case["old_saved_revision"]) == case["old_saved_payload_hash"]
        assert server.app.state.runtime.repository.verify_branch_saved_revision_hash(
            revision_id=case["match_saved_revision"]
        )
        context = _context(browser)
        page = context.new_page()
        try:
            page.goto(_apply_url(web, source["package_id"], run, branch))
            expect(page.get_by_text("Matches its Saved base", exact=False)).to_be_visible()
            panel = _open_match(page, expect)
            expect(panel.get_by_text("Status: Saved", exact=False)).to_be_visible()
            replay = _response(
                page, "GET", paths["match"] + "/calendar-opening-exhibition/replay",
                lambda: panel.get_by_role("button", name="Verify exact replay", exact=True).click(),
            )
            assert replay["exact_replay"] and replay["result"] == case["match"]["result"]
            assert replay["fingerprint"] == case["match_fingerprint"]
            expect(panel.get_by_text("Verified replay", exact=False)).to_be_visible()
            page.screenshot(path=str(root / f"runtime-w{width}-restart-replay.png"), full_page=True)
            case["physical_restart_verified"] = True
        except Exception:
            page.screenshot(path=str(root / f"runtime-w{width}-restart-failure.png"), full_page=True)
            raise
        finally:
            context.tracing.stop(path=str(root / f"runtime-w{width}-restart-trace.zip"))
            context.close()
