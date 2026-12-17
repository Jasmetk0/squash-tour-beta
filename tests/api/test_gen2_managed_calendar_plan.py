"""Reviewed calendar authoring through normal managed HTTP and SQLite."""

from tests.support.gen2_managed import call, route, serve_managed

BASE = "/admin/gen2"
PLAN = "synthetic-w52-plan-v1-s05-x10"


def test_invalid_calendar_and_changed_confirmation_cannot_create_managed_run(tmp_path):
    with serve_managed(tmp_path / "managed") as (client, _, __):
        for suffix in ("x04-s07", "s05-s05", "s55-x12", "s06-x52", "p05-x10", "x10-s05"):
            profile_id = "synthetic-w52-plan-v1-" + suffix
            call(client, "GET", f"{BASE}/profiles/{profile_id}", 404)
            call(client, "POST", BASE + "/runs/preview", 422,
                 data={"display_name": "Invalid generated plan", "profile_id": profile_id})
        review = call(client, "POST", BASE + "/runs/preview", 200,
                      data={"display_name": "Generated calendar", "profile_id": PLAN}).json()
        changed = {**review, "profile_id": "synthetic-w52-plan-v1-s06-x10", "command_id": "changed-calendar"}
        call(client, "POST", BASE + "/runs/confirm", 409, data=changed)
        assert call(client, "GET", BASE + "/runs", 200).json() == {"runs": []}
        assert call(client, "GET", BASE + "/runs/pending", 200).json() == {"pending": []}
        assert not list((tmp_path / "managed").rglob("career.sqlite"))


def test_exact_reviewed_calendar_survives_managed_restart(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root) as (client, _, __):
        preview = call(client, "POST", BASE + "/runs/preview", 200,
                       data={"display_name": "Generated calendar", "profile_id": PLAN}).json()
        command = {**preview, "command_id": "exact-calendar"}
        run = call(client, "POST", BASE + "/runs/confirm", 201, data=command).json()
        calendar = call(client, "GET", f"{BASE}/profiles/{PLAN}", 200).json()
        assert [(w["review_week"], w["template"]) for w in calendar["campaign"]] == [
            (3, "same-week-standard.v1"), (8, "shared-qualification.v1"),
        ]
        assert [[p["main_week"] for p in w["editions"]] for w in calendar["campaign"]] == [[5, 5], [10, 11]]
        initial = call(client, "GET", route(run, "calendar-tour"), 200).json()
    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", BASE + "/runs", 200).json() == {"runs": [run]}
        assert call(client, "GET", f"{BASE}/profiles/{PLAN}", 200).json() == calendar
        assert call(client, "POST", BASE + "/runs/confirm", 201, data=command).json() == run
        reopened = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert reopened["saved_head_revision_id"] == initial["saved_head_revision_id"]
        assert reopened["state"] == initial["state"]
