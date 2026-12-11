"""Player source and Package-copy contracts against real HTTP and SQLite.

Package-copy tests deliberately do not claim runtime Player materialization.
The authored-player runtime and browser acceptance are separate gates.
"""

from __future__ import annotations

import base64
import json
from copy import deepcopy
from pathlib import Path
from urllib import parse, request

import pytest
from sqlalchemy import text

from beta_engine.application.player_package_tabular import export_player_table
from tests.api.test_saved_revision_history_api import ApiServer, _create_run, _request


def document():
    path = (
        Path(__file__).resolve().parents[2] / "docs" / "player-package" / "examples"
        / "synthetic-player-package-v1.proposed.json"
    )
    value = json.loads(path.read_text(encoding="utf-8"))
    value["provenance"]["contract_status"] = "synthetic_api_fixture"
    return value


def root(server):
    return server.base_url + "/admin/player-packages"


def upload(server, data, format="json"):
    if isinstance(data, dict):
        data = json.dumps(data, ensure_ascii=False).encode("utf-8")
    status, staged = _request("POST", root(server) + "/stages", {
        "format": format, "content_base64": base64.b64encode(data).decode("ascii"),
    })
    assert status == 201, staged
    return staged


def preview(server, stage_id, selected=None, allow_drafts=False):
    status, result = _request("POST", root(server) + f"/stages/{stage_id}/preview", {
        "selected_entity_ids": selected, "allow_drafts": allow_drafts,
    })
    assert status == 200, result
    return result


def confirm_request(review, command_id):
    return {
        "selected_entity_ids": review["selected_entity_ids"],
        "allow_drafts": review["allow_drafts"],
        "expected_revision": review["revision"],
        "expected_preview_fingerprint": review["preview_fingerprint"],
        "command_id": command_id, "explicit_confirmation": True,
    }


def publish(server, staged, command_id="publish-source", selected=None):
    review = preview(server, staged["stage_id"], selected)
    status, result = _request(
        "POST", root(server) + f"/stages/{staged['stage_id']}/confirm",
        confirm_request(review, command_id),
    )
    assert status == 200, result
    return result


def get_source(server, package_id, version):
    status, result = _request(
        "GET", root(server) + f"/{parse.quote(package_id, safe='')}/versions/{version}"
    )
    assert status == 200, result
    return result


def download(server, package_id, version, format):
    url = (
        root(server) + f"/{parse.quote(package_id, safe='')}/versions/{version}/export"
        + "?" + parse.urlencode({"format": format})
    )
    with request.urlopen(url, timeout=120) as response:
        assert response.status == 200
        assert "attachment" in response.headers["Content-Disposition"]
        return response.read()


@pytest.mark.pr_critical
@pytest.mark.parametrize("format", ["csv", "xlsx"])
def test_tabular_row_repair_partial_publication_exact_retry_and_restart(tmp_path, format):
    database_url = f"sqlite:///{tmp_path / (format + '-player-source.db')}"
    valid = document()
    malformed = deepcopy(valid)
    malformed["entities"][1]["payload"]["height_cm"] = -1
    # The codec validates its representation, not sporting ranges. The actual
    # server semantic validator must find this invalid authored value.
    uploaded_bytes = export_player_table(malformed, format)
    with ApiServer(database_url=database_url) as server:
        staged = upload(server, uploaded_bytes, format)
        stage_url = root(server) + f"/stages/{staged['stage_id']}"
        assert _request("GET", root(server))[1] == {"packages": []}
        review = preview(server, staged["stage_id"])
        assert review["can_publish"] is False
        bad = next(row for row in review["rows"] if row["source_entity_id"] == valid["entities"][1]["source_entity_id"])
        assert bad["status"] == "invalid"
        assert isinstance(bad["row_number"], int) and bad["row_number"] > 0
        assert bad["sheet"]
        assert any(issue["field"] == "height_cm" and issue["code"] for issue in bad["issues"])

        first_id = valid["entities"][0]["source_entity_id"]
        accepted = preview(server, staged["stage_id"], [first_id])
        assert accepted["can_publish"]
        first_request = confirm_request(accepted, "first-valid-row")
        assert _request("POST", stage_url + "/confirm", {
            **first_request, "explicit_confirmation": False,
        })[0] == 422
        assert _request("GET", root(server))[1] == {"packages": []}
        status, published = _request("POST", stage_url + "/confirm", first_request)
        assert status == 200, published
        assert len(published["document"]["entities"]) == 1
        assert published["document"]["entities"][0]["source_entity_id"] == first_id
        assert _request("POST", stage_url + "/confirm", first_request) == (200, published)
        remaining = _request("GET", stage_url)[1]
        assert len(remaining["document"]["entities"]) == 2
        assert remaining["document"]["entities"][1]["payload"]["height_cm"] == -1

        # Repair the exact persisted staging candidate, not another uploaded file.
        repaired = deepcopy(remaining["document"])
        repaired["entities"][1]["payload"]["height_cm"] = 73
        repaired["source_version"] = 2
        repaired["parent_source_fingerprint"] = published["source_fingerprint"]
        status, revision = _request("PUT", stage_url, {
            "expected_revision": 1, "document": repaired,
        })
        assert status == 200 and revision["revision"] == 2, revision
        assert _request("POST", stage_url + "/confirm", {
            **first_request, "command_id": "stale-source-review",
        })[0] == 409
        repaired_review = preview(server, staged["stage_id"])
        assert repaired_review["can_publish"]
        assert all(row["status"] == "ready" for row in repaired_review["rows"])
        final_request = confirm_request(repaired_review, "publish-repaired")
        status, final = _request("POST", stage_url + "/confirm", final_request)
        assert status == 200, final
        assert len(final["document"]["entities"]) == 2
        # A retry returns historical evidence even after another source version.
        assert _request("POST", stage_url + "/confirm", first_request) == (200, published)

        exported = download(server, final["package_id"], 2, format)
        roundtrip = upload(server, exported, format)
        roundtrip_review = preview(server, roundtrip["stage_id"])
        assert roundtrip_review["publication"] == "unchanged"
        assert roundtrip_review["source_fingerprint"] == final["source_fingerprint"]
        repeated = publish(server, roundtrip, "roundtrip-no-op")
        assert repeated["created"] is False
        assert repeated["document"] == final["document"]
        versions_url = root(server) + f"/{final['package_id']}/versions"
        assert [row["source_version"] for row in _request("GET", versions_url)[1]["versions"]] == [1, 2]
        saved_stage_id = staged["stage_id"]

    # A new application and new connections physically reopen the SQLite file.
    with ApiServer(database_url=database_url) as reopened:
        current = get_source(reopened, final["package_id"], 2)
        assert current["document"] == final["document"]
        assert current["source_fingerprint"] == final["source_fingerprint"]
        assert get_source(reopened, published["package_id"], 1)["document"] == published["document"]
        reopened_stage = _request("GET", root(reopened) + f"/stages/{saved_stage_id}")[1]
        assert reopened_stage["revision"] == 2
        assert reopened_stage["document"] == repaired


@pytest.mark.pr_critical
def test_same_version_collision_and_changed_selection_reject_without_writes(tmp_path):
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'player-source-collision.db'}") as server:
        original = document()
        staged = upload(server, original)
        review = preview(server, staged["stage_id"])
        request_body = confirm_request(review, "initial")
        assert _request("POST", root(server) + f"/stages/{staged['stage_id']}/confirm", {
            **request_body, "selected_entity_ids": [original["entities"][0]["source_entity_id"]],
        })[0] == 409
        assert _request("GET", root(server))[1] == {"packages": []}
        published = publish(server, staged, "initial")
        divergent = deepcopy(original)
        divergent["entities"][0]["payload"]["nickname"] = "Same version, changed data"
        imported = upload(server, divergent)
        collision = preview(server, imported["stage_id"])
        assert collision["can_publish"] is False
        assert any(issue["code"] == "source_version_divergence" for issue in collision["issues"])
        status, rejected = _request(
            "POST", root(server) + f"/stages/{imported['stage_id']}/confirm",
            confirm_request(collision, "collision"),
        )
        assert status == 409, rejected
        assert get_source(server, original["package_id"], 1)["document"] == published["document"]
        assert len(_request("GET", root(server))[1]["packages"]) == 1


def package_root(server, run_id, branch_id):
    return (
        server.base_url + f"/admin/runs/{parse.quote(run_id, safe='')}"
        f"/branches/{parse.quote(branch_id, safe='')}/packages"
    )


def apply_package(server, run_id, branch_id, source, command):
    target = package_root(server, run_id, branch_id)
    status, review = _request("POST", target + "/preview", {"document": source})
    assert status == 200, review
    status, copied = _request("POST", target + "/confirm", {
        "document": source, "command_id": command,
        "expected_head_revision_id": review["saved_head_revision_id"],
        "expected_draft_version": review["draft_version"],
        "expected_state_fingerprint": review["current_state_fingerprint"],
        "expected_preview_fingerprint": review["preview_fingerprint"],
        "conflict_resolutions": {},
    })
    assert status == 200, copied
    return copied


def save_packages(server, run_id, branch_id, version):
    url = (
        server.base_url + f"/run-containers/{run_id}/branches/{branch_id}"
        "/working-draft/save"
    )
    status, saved = _request("POST", url, {"expected_draft_version": version})
    assert status == 201, saved
    assert saved["working_draft"]["status"] == "clean"
    return saved


def saved_rows(server):
    with server.app.state.runtime.repository._engine.connect() as connection:
        rows = connection.execute(text("SELECT * FROM branch_saved_revisions")).mappings()
        return {row["revision_id"]: dict(row) for row in rows}


@pytest.mark.pr_critical
def test_two_run_package_copies_save_restart_and_immutable_saved_history(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'player-package-two-runs.db'}"
    with ApiServer(database_url=database_url) as server:
        original = document()
        published = publish(server, upload(server, original))
        run_a, branch_a, _ = _create_run(server, display_name="Player Package A")
        run_b, branch_b, _ = _create_run(server, display_name="Player Package B")
        initial_history = saved_rows(server)
        copy_a = apply_package(server, run_a, branch_a, published["document"], "copy-a")
        copy_b = apply_package(server, run_b, branch_b, published["document"], "copy-b")
        assert copy_a["state"]["run_id"] == run_a
        assert copy_b["state"]["run_id"] == run_b
        assert [entity["payload"] for entity in copy_a["state"]["entities"]] == [
            entity["payload"] for entity in copy_b["state"]["entities"]
        ]
        # Generic copies preserve unresolved country identities; no playable
        # runtime player is claimed by this package-only scenario.
        assert all(entity["references"] for entity in copy_a["state"]["entities"])
        assert saved_rows(server) == initial_history
        save_packages(server, run_a, branch_a, copy_a["draft_version"])
        save_packages(server, run_b, branch_b, copy_b["draft_version"])
        frozen_history = saved_rows(server)
        frozen_b = _request("GET", package_root(server, run_b, branch_b))[1]
        original_source = get_source(server, original["package_id"], 1)

        advanced = deepcopy(original)
        advanced["source_version"] = 2
        advanced["parent_source_fingerprint"] = published["source_fingerprint"]
        advanced["entities"][0]["payload"]["nickname"] = "New definition for A"
        source2 = publish(server, upload(server, advanced), "publish-source-two")
        assert _request("GET", package_root(server, run_b, branch_b))[1] == frozen_b
        changed_a = apply_package(server, run_a, branch_a, source2["document"], "update-copy-a")
        assert _request("GET", package_root(server, run_b, branch_b))[1] == frozen_b
        assert get_source(server, original["package_id"], 1) == original_source
        assert saved_rows(server) == frozen_history
        save_packages(server, run_a, branch_a, changed_a["draft_version"])
        after = saved_rows(server)
        assert all(after[revision_id] == row for revision_id, row in frozen_history.items())
        final_a = _request("GET", package_root(server, run_a, branch_a))[1]

    with ApiServer(database_url=database_url) as reopened:
        assert _request("GET", package_root(reopened, run_a, branch_a))[1] == final_a
        assert _request("GET", package_root(reopened, run_b, branch_b))[1] == frozen_b
        after_restart = saved_rows(reopened)
        assert all(after_restart[revision_id] == row for revision_id, row in frozen_history.items())
        assert get_source(reopened, original["package_id"], 1) == original_source


@pytest.mark.pr_critical
@pytest.mark.parametrize("inside_setup", [False, True])
def test_generic_json_and_setup_cannot_bypass_player_semantic_validation(tmp_path, inside_setup):
    with ApiServer(database_url=f"sqlite:///{tmp_path / ('bypass-' + str(inside_setup) + '.db')}") as server:
        run_id, branch_id, _ = _create_run(server, display_name="Player validation bypass")
        invalid = document()
        invalid["entities"][0]["payload"]["baseline"]["attributes"][0][1] = 201
        invalid["entities"][0]["valid"] = True
        source = invalid
        if inside_setup:
            source = {
                "schema_version": 1, "package_type": "Setup",
                "package_id": "synthetic-player-setup", "source_version": 1,
                "provenance": {"synthetic": True}, "explicit_scope": ["players"],
                "entities": [], "children": [invalid], "parent_source_fingerprint": None,
            }
        target = package_root(server, run_id, branch_id)
        before = saved_rows(server)
        status, review = _request("POST", target + "/preview", {"document": source})
        assert status == 200, review
        assert invalid["package_id"] + "/" + invalid["entities"][0]["source_entity_id"] in review["invalid"]
        status, rejected = _request("POST", target + "/confirm", {
            "document": source, "command_id": "reject-invalid-player",
            "expected_head_revision_id": review["saved_head_revision_id"],
            "expected_draft_version": review["draft_version"],
            "expected_state_fingerprint": review["current_state_fingerprint"],
            "expected_preview_fingerprint": review["preview_fingerprint"],
            "conflict_resolutions": {},
        })
        assert status == 409, rejected
        assert _request("GET", target)[1]["state"] is None
        assert saved_rows(server) == before
