"""Real managed process, owned SQLite profiles and scoped command positions."""

import pytest

from tests.support.gen2_http import save_request
from tests.support.gen2_managed import call, create, route, serve_managed

SNAPSHOT = "X-Gen2-Managed-Snapshot"


@pytest.mark.smoke
def test_managed_catalogue_opens_exact_profiles_and_survives_restart(tmp_path):
    root = tmp_path / "owned"
    expected_profiles = {
        "manual-v1", "synthetic-w52-w4-v1", "synthetic-w52-two-round-q-v1",
        "synthetic-w52-padded-qmain-v1", "synthetic-w52-reviewed-campaign-v1",
        "synthetic-w52-auto-entry-v1", "synthetic-w52-entry-portfolio-v1",
        "fax-reference-v03-season-v1",
    }
    with serve_managed(root) as (client, _, __):
        assert {p["id"] for p in call(client, "GET", "/admin/gen2/capabilities", 200).json()["profiles"]} == expected_profiles
        initial = {"display_name": "Managed Empty", "profile_id": "manual-v1"}
        assert client.post("/admin/gen2/runs/preview", json_data=initial).status_code == 403
        assert call(client, "GET", "/admin/gen2/runs", 200).json() == {"runs": []}
        assert call(client, "GET", "/admin/gen2/runs/pending", 200).json() == {"pending": []}
        reviewed = call(client, "POST", "/admin/gen2/runs/preview", 200, data=initial).json()
        assert call(client, "GET", "/admin/gen2/runs", 200).json() == {"runs": []}
        # An outdated review does not reserve the edited name.
        call(client, "POST", "/admin/gen2/runs/confirm", 409,
             data={**reviewed, "display_name": "Changed", "command_id": "try-empty"})
        empty = create(client, "Managed Empty", "manual-v1", "try-empty")
        assert call(client, "GET", "/admin/gen2/runs", 200).json() == {"runs": [empty]}
        assert set(empty) == {"display_name", "run_id", "branch_id", "profile_id"}
        empty_route = route(empty, "standalone-match")
        empty_view = call(client, "GET", empty_route, 200).json()
        assert empty_view["saved"] == empty_view["draft"] == {"players": [], "match": None}
        call(client, "GET", route({**empty, "branch_id": "not-open"}, "standalone-match"), 404)
        call(client, "GET", route(empty, "calendar-tour"), 404)
        configured = create(client, "Managed Tour", "synthetic-w52-w4-v1", "try-tour")
        tour_route = route(configured, "calendar-tour")
        tour_response = call(client, "GET", tour_route, 200)
        tour_view = tour_response.json()
        assert len(tour_view["players"]) == 16 and tour_view["run_calendar"]["weeks_per_year"] == 52
        call(client, "POST", tour_route + "/save", 409, data=save_request(tour_view))
        token = tour_response.headers[SNAPSHOT]
        command = {"command_id": "managed-opening-transition", "action": "transition",
                   "expected_saved_head": tour_view["saved_head_revision_id"],
                   "expected_checkpoint_fingerprint": tour_view["checkpoint_fingerprint"],
                   "expected_tour_fingerprint": tour_view["tour_fingerprint"],
                   "operator_label": "Admin", "audit_reason": "Verify managed execution receipt"}
        pending = call(client, "POST", tour_route + "/preview", 200, data=command, snapshot=token).json()
        payload = {"command": pending["command"], "expected_preview_fingerprint": pending["preview_fingerprint"],
                   "explicit_confirmation": True}
        executed = call(client, "POST", tour_route + "/execute", 201, data=payload, snapshot=token)
        assert executed.headers[SNAPSHOT] != token
        assert call(client, "POST", tour_route + "/execute", 201, data=payload, snapshot=token).json() == executed.json()
        call(client, "POST", tour_route + "/execute", 409,
             data={**payload, "expected_preview_fingerprint": "0" * 64}, snapshot=token)
        current_view = call(client, "GET", tour_route, 200)
        assert current_view.json()["draft_version"] == tour_view["draft_version"] + 1
        call(client, "POST", tour_route + "/save", 201,
             data=save_request(current_view.json()), snapshot=current_view.headers[SNAPSHOT])
        tour_response = call(client, "GET", tour_route, 200)
        tour_view = tour_response.json()
        history = call(client, "GET", tour_route + "/saved-revisions", 200).json()
        assert history["saved_head_revision_id"] == tour_view["saved_head_revision_id"]
        # Switching profiles cannot reinterpret the other database or discard its journal.
        assert call(client, "GET", empty_route, 200).json() == empty_view
        fresh_tour = call(client, "GET", tour_route, 200)
        assert fresh_tour.json() == {**tour_view, "draft_version": 0}
        call(client, "GET", route(configured, "standalone-match"), 404)
        assert client.get("/run-containers").status_code == 404

    with serve_managed(root) as (client, _, __):
        assert {row["run_id"] for row in call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]} == {
            empty["run_id"], configured["run_id"],
        }
        assert call(client, "GET", empty_route, 200).json() == empty_view
        assert call(client, "GET", tour_route, 200).json() == {**tour_view, "draft_version": 0}
