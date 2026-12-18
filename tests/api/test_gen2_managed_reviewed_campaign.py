"""Managed reviewed campaign identity and scoped admission controls over real HTTP."""

from tests.support.gen2_http import save_request
from tests.support.gen2_managed import call, create, route, serve_managed


def test_managed_campaign_requires_exact_review_week_and_disjoint_bookings(tmp_path):
    with serve_managed(tmp_path / "managed") as (client, _, __):
        options = call(client, "GET", "/admin/gen2/capabilities", 200).json()["profiles"]
        campaign = next(item for item in options if item["id"] == "synthetic-w52-reviewed-campaign-v1")
        first, second = campaign["campaign"]
        assert [window["template"] for window in (first, second)] == ["same-week-standard.v1", "shared-qualification.v1"]
        assert [item["main_week"] for item in second["editions"]] == [8, 9]
        run = create(client, "Isolated generated campaign", campaign["id"], "generated-campaign-creation")
        url = route(run, "calendar-tour")

        def command(action, command_id, data, status=200):
            current = call(client, "GET", url, 200)
            state = current.json()
            snapshot = current.headers["X-Gen2-Managed-Snapshot"]
            request = {
                "action": action, "command_id": command_id, "data": data, "seed": 231,
                "operator_label": "Admin", "audit_reason": "Verify this selected campaign operation",
                "expected_saved_head": state["saved_head_revision_id"],
                "expected_checkpoint_fingerprint": state["checkpoint_fingerprint"],
                "expected_tour_fingerprint": state["tour_fingerprint"], "edition_id": None,
            }
            preview = call(client, "POST", url + "/preview", status, data=request, snapshot=snapshot)
            if status != 200:
                unchanged = call(client, "GET", url, 200)
                assert unchanged.headers["X-Gen2-Managed-Snapshot"] == snapshot
                return preview.json()
            value = preview.json()
            call(client, "POST", url + "/execute", 201, snapshot=snapshot, data={
                "command": value["command"], "expected_preview_fingerprint": value["preview_fingerprint"],
                "explicit_confirmation": True,
            })
            current = call(client, "GET", url, 200)
            call(client, "POST", url + "/save", 201, data=save_request(current.json()),
                 snapshot=current.headers["X-Gen2-Managed-Snapshot"])
            return call(client, "GET", url, 200).json()

        def field(state):
            active = {player["player_id"] for player in state["players"] if player["status"] == "active"}
            return [row["player_id"] for row in state["state"]["rankings"][-1]["rows"] if row["player_id"] in active]

        def entry(source, players):
            return {"schema_version": source["adoption_schema"], "edition_id": source["edition_id"], "player_ids": players}

        a, b = first["editions"]
        birth = call(client, "GET", url, 200).json()
        early = command("create-edition", "early-review",
                        entry(a, [player["player_id"] for player in birth["players"][:7]]), status=409)
        assert "exact shared Saved week" in early["detail"]["message"]
        review = command("transition", "week-2", {})
        assert review["transition_blockers"] == [f"configured_pair_saved_approval_required:{a['edition_id']},{b['edition_id']}"]
        players = field(review)
        assert len(players) >= 14
        one = command("create-edition", "edition-a", entry(a, players[:7]))
        assert one["transition_blockers"] == [f"configured_pair_saved_approval_required:{b['edition_id']}"]
        collision = command("create-edition", "double-booked", entry(b, players[:7]), status=409)
        assert "cannot double-book" in collision["detail"]["message"]
        both = command("create-edition", "edition-b", entry(b, players[7:14]))
        assert both["transition_blockers"] == []
