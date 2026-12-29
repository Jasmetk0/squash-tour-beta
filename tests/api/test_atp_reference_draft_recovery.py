"""Run-local ATP recovery needs a complete application in this Working Draft."""

from urllib.parse import urlsplit

import pytest

from beta_engine.application.atp_reference_package_adapter import ATPReferencePackageAdapter
from beta_engine.application.atp_reference_draft import _package_diff
from beta_engine.domain.run_packages import RunPackageState
from test_simulation_api import ApiServer, _request

pytestmark = pytest.mark.pr_critical


def _call(method, path, body=None, expected=200):
    status, data = _request(method, path, body)
    assert status == expected, str(data)[:320]
    return data


def _open(server):
    created = _call("POST", server.base_url + "/run-containers", {"display_name": "Draft recovery"}, 201)
    run, branch = created["run_id"], created["viewer_branch_id"]
    packages = f"{server.base_url}/admin/runs/{run}/branches/{branch}/packages"
    branches = f"{server.base_url}/run-containers/{run}/branches"
    draft = f"{branches}/{branch}/working-draft"
    return packages, branches, draft


def _command(view, name):
    return {
        "command_id": name, "expected_head_revision_id": view["saved_head_revision_id"],
        "expected_draft_version": view["draft_version"],
        "expected_state_fingerprint": view["current_state_fingerprint"],
        "expected_preview_fingerprint": view["preview_fingerprint"],
        "conflict_resolutions": {},
    }


def _select_viewer(branches, draft):
    current = _call("GET", draft)
    target = _call("POST", branches, {
        "source_branch_id": current["branch_id"],
        "source_saved_revision_id": current["base_saved_revision_id"],
    }, 201)
    staged = _call("PUT", draft + "/viewer-branch", {
        "viewer_branch_id": target["branch_id"], "expected_draft_version": current["draft_version"],
    })
    assert staged["status"] == "dirty" and staged["proposed_viewer_branch_id"] == target["branch_id"]
    return staged


def _add_unrelated(packages):
    document = {
        "package_type": "Category", "package_id": "unrelated", "source_version": 1,
        "explicit_scope": ["isolated"], "entities": [{
            "source_entity_id": "example", "entity_kind": "fictional",
            "scope": "isolated", "payload": {"name": "Synthetic example"},
        }],
    }
    review = _call("POST", packages + "/preview", {"document": document})
    return _call("POST", packages + "/confirm", {**_command(review, "other"), "document": document})


def test_atp_confirm_must_not_mix_viewer_and_package_changes(tmp_path):
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'mixed.sqlite'}") as server:
        packages, branches, draft = _open(server)
        original = _select_viewer(branches, draft)
        reference = packages + "/source-atp-reference"
        view = _call("POST", reference + "/preview", {})
        _call("POST", reference + "/confirm", _command(view, "must-refuse"), 409)
        assert view["atp_draft_status"] == "other_component"
        assert _call("GET", packages)["state"] is None
        assert _call("GET", draft) == original


def test_recover_complete_setup_only_in_its_own_unsaved_draft(tmp_path):
    uri = f"sqlite:///{tmp_path / 'recover.sqlite'}"
    with ApiServer(database_url=uri) as server:
        packages, branches, draft = _open(server)
        reference = packages + "/source-atp-reference"
        view = _call("POST", reference + "/preview", {})
        assert view["atp_draft_status"] == "clean"
        command = _command(view, "accepted")
        installed = _call("POST", reference + "/confirm", command)
    with ApiServer(database_url=uri) as server:
        reference, draft, branches = [server.base_url + urlsplit(path).path
                                      for path in (reference, draft, branches)]
        reopened = _call("POST", reference + "/preview", {})
        assert reopened["atp_draft_status"] == "setup_pending"
        assert sorted(row["added"] for row in reopened["atp_package_diff"]) == [0, 11, 164]
        assert all(row["versions"] == [1] for row in reopened["atp_package_diff"])
        assert reopened["current_state_fingerprint"] == installed["state_fingerprint"]
        noop = _call("POST", reference + "/confirm", _command(reopened, "same-again"))
        assert noop["already_applied"] and noop["draft_version"] == installed["draft_version"]
        assert _call("POST", reference + "/preview", {}) == reopened
        _call("POST", draft + "/save", {"expected_draft_version": installed["draft_version"]}, 201)
        assert _call("POST", reference + "/preview", {})["atp_draft_status"] == "clean"
        original = _select_viewer(branches, draft)
        pending = _call("POST", reference + "/preview", {})
        assert pending["atp_draft_status"] == "other_component"
        assert pending["current_state_fingerprint"] == installed["state_fingerprint"]
        assert _call("POST", reference + "/confirm", command)["already_applied"]
        assert _call("GET", draft) == original


def test_partial_generic_apply_can_be_completed_but_cannot_claim_atp_recovery(tmp_path):
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'partial.sqlite'}") as server:
        packages, _, draft = _open(server)
        _add_unrelated(packages)
        reference = packages + "/source-atp-reference"
        doc = ATPReferencePackageAdapter().build_document()
        document = doc.model_dump(mode="json")
        review = _call("POST", packages + "/preview", {"document": document})
        child = doc.children[0]
        selected = [f"{child.package_id}/{child.entities[0].source_entity_id}"]
        partial = _call("POST", packages + "/confirm", {
            **_command(review, "partial"), "document": document, "selected_entities": selected,
        })
        assert len(partial["state"]["entities"]) == 2
        view = _call("POST", reference + "/preview", {})
        assert view["atp_draft_status"] == "package_changes"
        full = _call("POST", reference + "/confirm", _command(view, "complete"))
        assert len(full["state"]["entities"]) == 176
        status = _call("POST", reference + "/preview", {})
        assert status["atp_draft_status"] == "setup_pending"
        diff = {row["package_id"]: row for row in status["atp_package_diff"]}
        assert len(diff) == 4 and sum(row["added"] for row in diff.values()) == 176
        assert diff["unrelated"] == {"package_id": "unrelated", "added": 1, "updated": 0, "removed": 0,
                                     "versions": [1]}
        saved = _call("POST", draft + "/save", {"expected_draft_version": full["draft_version"]}, 201)
        assert saved["saved_revision"]["change_summary"]["run_package_fingerprint"] == full["state_fingerprint"]


def test_saved_atp_plus_unrelated_package_and_a_noop_is_not_an_atp_recovery(tmp_path):
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'other.sqlite'}") as server:
        packages, _, draft = _open(server)
        reference = packages + "/source-atp-reference"
        review = _call("POST", reference + "/preview", {})
        installed = _call("POST", reference + "/confirm", _command(review, "save-this"))
        _call("POST", draft + "/save", {"expected_draft_version": installed["draft_version"]}, 201)
        untouched = _call("POST", reference + "/preview", {})
        _add_unrelated(packages)
        original = _call("GET", draft)
        _call("POST", reference + "/confirm", _command(untouched, "stale"), 409)
        pending = _call("POST", reference + "/preview", {})
        assert pending["atp_draft_status"] == "package_changes"
        repeat = _call("POST", reference + "/confirm", _command(pending, "unrelated-noop"))
        assert repeat["already_applied"] and repeat["draft_version"] == original["draft_version"]
        assert _call("POST", reference + "/preview", {}) == pending
        assert _call("GET", draft) == original


def test_review_against_parent_detects_a_reverted_update_and_an_inherited_source(tmp_path):
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'diff.sqlite'}") as server:
        packages, _, _ = _open(server)
        state = RunPackageState.model_validate(_add_unrelated(packages)["state"])
    entity, = state.entities
    fork = state.model_copy(update={"branch_id": "synthetic-fork"})
    assert _package_diff(state, fork) == []
    after_edit = entity.model_copy(update={"payload": {"name": "Changed"}})
    edited = state.model_copy(update={"entities": (after_edit,)})
    assert _package_diff(state, edited) == [
        {"package_id": "unrelated", "added": 0, "updated": 1, "removed": 0, "versions": []},
    ]
    assert _package_diff(state, edited.model_copy(update={"entities": (entity,)})) == []
    assert _package_diff(state, None) == [
        {"package_id": "unrelated", "added": 0, "updated": 0, "removed": 1, "versions": [1]},
    ]
