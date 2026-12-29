"""Real managed process exercise of exact historical Fork and independent branches."""

from tests.support.gen2_http import run_cli, save_request
from tests.support.gen2_managed import call, create, route, serve_managed

SNAPSHOT = "X-Gen2-Managed-Snapshot"


def _advance(client, url, key, *, save=True):
    view = call(client, "GET", url, 200)
    state = view.json()
    cmd = {"action": "transition", "command_id": key,
           "expected_saved_head": state["saved_head_revision_id"],
           "expected_checkpoint_fingerprint": state["checkpoint_fingerprint"],
           "expected_tour_fingerprint": state["tour_fingerprint"],
           "operator_label": "Admin", "audit_reason": "Verify independent managed timeline"}
    proof = call(client, "POST", url + "/preview", 200, data=cmd, snapshot=view.headers[SNAPSHOT]).json()
    executed = call(client, "POST", url + "/execute", 201, snapshot=view.headers[SNAPSHOT], data={
        "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    if save:
        draft = call(client, "GET", url, 200)
        assert draft.headers[SNAPSHOT] == executed.headers[SNAPSHOT]
        call(client, "POST", url + "/save", 201, data=save_request(draft.json()), snapshot=draft.headers[SNAPSHOT])
    return call(client, "GET", url, 200)


def _week(response):
    return response.json()["state"]["week"]["week"]


def _save_then_restore_nested(client, branch, initial):
    url = route(branch, "calendar-tour")
    start = call(client, "GET", url, 200)
    assert _week(start) == 1 and start.json()["saved"] and start.json()["draft_version"] == 0
    first = _advance(client, url, "grandchild-w2")
    prior = first.json()["saved_head_revision_id"]
    assert _week(first) == 2 and prior not in (initial, branch["revision_id"])
    owned = call(client, "GET", f"{url}/saved-revisions/{prior}", 200).json()
    assert owned["revision_branch_id"] == branch["branch_id"] and not owned["is_shared_revision"]

    path = f"{url}/saved-revisions/{initial}"
    review = call(client, "GET", path + "/restore-preflight", 200).json()["review"]
    result = call(client, "POST", path + "/restore", 201, snapshot=first.headers[SNAPSHOT],
                  data={**review, "explicit_confirmation": True}).json()
    saved = result["saved_revision"]
    assert saved["branch_id"] == branch["branch_id"]
    assert saved["parent_revision_id"] == result["recovery_authority"]["revision_id"] == prior
    assert saved["parent_root"] == result["recovery_authority"]["root"] == review["expected_head_root"]
    assert result["working_draft"]["base_saved_revision_id"] == saved["revision_id"]
    return saved["revision_id"]


def test_managed_historical_fork_exact_retry_and_independent_saved_play(tmp_path):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, _, __):
        origin = create(client, "Správa dvou větví", "synthetic-w52-w4-v1", "create-tour")
        url = route(origin, "calendar-tour")
        original = call(client, "GET", url, 200)
        initial = original.json()["saved_head_revision_id"]
        old_position = original.headers[SNAPSHOT]
        _advance(client, url, "parent-w2", save=False)
        draft = call(client, "GET", url, 200)
        intended = {"command_id": "fork-reviewed", "display_name": "Záložní vývoj",
                    "target_revision_id": initial}
        call(client, "POST", url + "/fork/preview", 409, data=intended, snapshot=draft.headers[SNAPSHOT])
        call(client, "POST", url + "/save", 201, data=save_request(draft.json()),
             snapshot=draft.headers[SNAPSHOT])
        parent = call(client, "GET", url, 200)
        assert parent.json()["saved"] and _week(parent) == 2
        call(client, "POST", url + "/fork/preview", 409, data=intended, snapshot=old_position)
        call(client, "POST", url + "/fork/preview", 409,
             data={**intended, "target_revision_id": "unrelated"}, snapshot=parent.headers[SNAPSHOT])

        proof = call(client, "POST", url + "/fork/preview", 200,
                     data=intended, snapshot=parent.headers[SNAPSHOT]).json()
        assert _week(call(client, "GET", url, 200)) == 2
        assert proof["target_saved_revision"]["week"]["week"] == 1
        opened = f"/admin/gen2/runs/{origin['run_id']}/branches"
        assert len(call(client, "GET", opened, 200).json()["branches"]) == 1
        request = {"command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
                   "explicit_confirmation": True}
        call(client, "POST", url + "/fork/execute", 409, snapshot=parent.headers[SNAPSHOT],
             data={**request, "explicit_confirmation": False})
        child = call(client, "POST", url + "/fork/execute", 201, data=request,
                     snapshot=parent.headers[SNAPSHOT]).json()
        assert child["branch_id"] != origin["branch_id"] and child["branch_id"] == proof["new_branch_id"]
        assert call(client, "POST", url + "/fork/execute", 201, data=request,
                    snapshot=old_position).json() == child
        call(client, "POST", url + "/fork/execute", 409, snapshot=old_position,
             data={**request, "command": {**intended, "display_name": "Changed"}})
        mapping = call(client, "GET", opened, 200).json()
        assert [branch["display_name"] for branch in mapping["branches"]] == ["Timeline 1", "Záložní vývoj"]
        assert mapping["branches"][1]["parent_branch_id"] == origin["branch_id"]
        assert mapping["branches"][1]["from_revision_id"] == initial
        assert call(client, "GET", url, 200).json() == parent.json()
        child_url = route(child, "calendar-tour")
        assert _week(call(client, "GET", child_url, 200)) == 1
        child_two = _advance(client, child_url, "child-w2")
        assert _week(child_two) == 2 and child_two.json()["saved_head_revision_id"] != parent.json()["saved_head_revision_id"]
        parent_three = _advance(client, url, "parent-w3")
        cold_child = call(client, "GET", child_url, 200)
        assert _week(parent_three) == 3 and _week(cold_child) == 2
        assert cold_child.json() == {**child_two.json(), "draft_version": 0}
        # Switching the single managed runtime resets only its local counter.
        # An action must use the freshly opened position, not the hot token.
        child_two = cold_child

        duplicate = {**intended, "command_id": "grandchild-review", "display_name": " Záložní vývoj "}
        proof = call(client, "POST", child_url + "/fork/preview", 200, data=duplicate,
                     snapshot=child_two.headers[SNAPSHOT]).json()
        call(client, "POST", child_url + "/fork/execute", 409, snapshot=child_two.headers[SNAPSHOT], data={
            "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        proof = call(client, "POST", child_url + "/fork/preview", 200,
                     data={**duplicate, "display_name": "Vnuk"}, snapshot=child_two.headers[SNAPSHOT]).json()
        grandchild = call(client, "POST", child_url + "/fork/execute", 201, snapshot=child_two.headers[SNAPSHOT], data={
            "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
            "explicit_confirmation": True,
        }).json()
        current_directory = call(client, "GET", opened, 200).json()
        grandchild_record = next(item for item in current_directory["branches"] if item["branch_id"] == grandchild["branch_id"])
        assert grandchild_record["parent_branch_id"] == child["branch_id"]
        assert grandchild_record["from_revision_id"] == initial
        restored_id = _save_then_restore_nested(client, grandchild, initial)

    with serve_managed(root) as (client, _, __):
        assert _week(call(client, "GET", child_url, 200)) == 2
        assert _week(call(client, "GET", url, 200)) == 3
        assert call(client, "POST", url + "/fork/execute", 201,
                    data=request, snapshot=old_position).json() == child
        assert len(call(client, "GET", opened, 200).json()["branches"]) == 3
        cold = call(client, "GET", route(grandchild, "calendar-tour"), 200)
        assert _week(cold) == 1 and cold.json()["saved_head_revision_id"] == restored_id
        assert cold.json()["checkpoint_fingerprint"] == original.json()["checkpoint_fingerprint"]
    (database,) = root.rglob("career.sqlite")
    for item, head in [(origin, parent_three), (child, child_two), (grandchild, cold)]:
        audit = run_cli("audit", database, "--run", item["run_id"], "--branch", item["branch_id"])
        assert audit["anchor"] == "not-used" and audit["head"] == head.json()["saved_head_revision_id"]
