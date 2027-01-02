"""Reviewed calendar authoring through normal managed HTTP and SQLite."""

from tests.support.gen2_managed import call, played_evidence, route, serve_managed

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


def test_three_windows_use_exact_owned_recipes_and_reopen(tmp_path):
    plan = "synthetic-w52-plan-v2-s05-x10-s17"
    root = tmp_path / "managed"
    with serve_managed(root) as (client, _, __):
        for suffix in ("s05-x10", "x05-s08-s17", "s05-x10-s09", "s05-x10-x52", "-".join(["s05"] * 9)):
            key = "synthetic-w52-plan-v2-" + suffix
            call(client, "GET", f"{BASE}/profiles/{key}", 404)
            call(client, "POST", BASE + "/runs/preview", 422,
                 data={"display_name": "Invalid extended plan", "profile_id": key})
        assert call(client, "GET", BASE + "/runs", 200).json() == {"runs": []}
        maximum = "synthetic-w52-plan-v2-s04-x09-s14-x19-s24-x29-s34-x39"
        largest = call(client, "GET", f"{BASE}/profiles/{maximum}", 200).json()
        assert len(largest["campaign"]) == 8
        assert len({edition["edition_id"] for window in largest["campaign"] for edition in window["editions"]}) == 16
        profile = call(client, "GET", f"{BASE}/profiles/{plan}", 200).json()
        assert [[p["main_week"] for p in w["editions"]] for w in profile["campaign"]] == [
            [5, 5], [10, 11], [17, 17],
        ]
        preview = call(client, "POST", BASE + "/runs/preview", 200,
                       data={"display_name": "Six generated editions", "profile_id": plan}).json()
        command = {**preview, "command_id": "long-calendar"}
        altered = {**command, "profile_id": "synthetic-w52-plan-v2-s05-x10-s18"}
        call(client, "POST", BASE + "/runs/confirm", 409, data=altered)
        run = call(client, "POST", BASE + "/runs/confirm", 201, data=command).json()
        initial = call(client, "GET", route(run, "calendar-tour"), 200).json()
    with serve_managed(root) as (client, _, __):
        assert call(client, "GET", f"{BASE}/profiles/{plan}", 200).json() == profile
        assert call(client, "POST", BASE + "/runs/confirm", 201, data=command).json() == run
        assert call(client, "GET", route(run, "calendar-tour"), 200).json() == initial


def test_extended_calendar_plays_every_owned_edition_and_replays(tmp_path):
    from tests.api.test_calendar_tour_flow import command
    from tests.support.gen2_http import run_cli, save_request
    from tests.support.gen2_managed import create

    root = tmp_path / "managed"
    plan = "synthetic-w52-plan-v2-s04-x08-s13"
    with serve_managed(root) as (client, _, __):
        run = create(client, "Six playable synthetic Editions", plan, "six-edition-origin")
        profile = call(client, "GET", f"{BASE}/profiles/{plan}", 200).json()
        url = route(run, "calendar-tour")

        def inspection():
            probe = call(client, "GET", url, 200)
            return probe.json(), probe.headers["X-Gen2-Managed-Snapshot"]

        def step(action, command_id, *, edition_id=None, data=None):
            before, token = inspection()
            request = command(before, action, name=command_id, edition_id=edition_id, data=data)
            preview = call(client, "POST", url + "/preview", 200, data=request, snapshot=token).json()
            call(client, "POST", url + "/execute", 201, snapshot=token, data={
                "command": request, "expected_preview_fingerprint": preview["preview_fingerprint"],
                "explicit_confirmation": True,
            })
            current, token = inspection()
            call(client, "POST", url + "/save", 201, data=save_request(current), snapshot=token)

        weeks = {item["review_week"]: item["editions"] for item in profile["campaign"]}
        all_editions = [edition for pair in weeks.values() for edition in pair]
        for week in range(1, 14):
            pair = weeks.get(week)
            if pair:
                state, _ = inspection()
                active = {row["player_id"] for row in state["players"] if row["status"] == "active"}
                ranked = [row["player_id"] for row in state["state"]["rankings"][-1]["rows"]
                          if row["player_id"] in active]
                assert len(ranked) >= 14
                for index, source in enumerate(pair):
                    step("create-edition", f"adopt-{source['edition_id']}", data={
                        "schema_version": source["adoption_schema"], "edition_id": source["edition_id"],
                        "player_ids": ranked[index * 7:(index + 1) * 7],
                    })
            slots = {n for source in all_editions for n in (
                *((1, 2) if source["qualification_week"] == week else ()),
                *((3, 4) if source["main_week"] == week else ()),
            )}
            for slot in sorted(slots):
                step("next-slot", f"w{week}-slot-{slot}")
            for source in all_editions:
                if source["main_week"] == week:
                    step("confirm-result", f"confirm-{source['edition_id']}", edition_id=source["edition_id"])
            step("transition", f"publish-after-{week}")
        final, _ = inspection()
        assert final["saved"] and final["state"]["week"]["week"] == 14
        points = {}
        evidence = {source["edition_id"]: played_evidence(client, url, final, source["edition_id"])
                    for source in all_editions}
        for source in all_editions:
            authority = evidence[source["edition_id"]]
            assert len(authority["matches"]) == 6 and all(item["rally_count"] for item in authority["matches"])
            winner = next(item["winner_player_id"] for item in authority["matches"] if item["slot"] == 2)
            assert any(winner in (item["player_a_id"], item["player_b_id"])
                       for item in authority["matches"] if item["slot"] == 3)
            for row in authority["results"]:
                player = row["player_id"]
                points[player] = points.get(player, 0) + row["qualification_points"] + row["main_points"]
        assert sum(points.values()) == 1386
        actual = {row["player_id"]: row["points"] for row in final["state"]["rankings"][-1]["rows"]}
        assert {pid: value for pid, value in actual.items() if value} == {
            pid: value for pid, value in points.items() if value
        }
    with serve_managed(root) as (client, _, __):
        cold = call(client, "GET", url, 200).json()
        assert cold["saved_head_revision_id"] == final["saved_head_revision_id"]
        assert cold["state"] == final["state"] and cold["edition_evidence"] == final["edition_evidence"]
        assert cold.get("deferred_history") == final.get("deferred_history")
        assert {eid: played_evidence(client, url, cold, eid) for eid in evidence} == evidence
    (database,) = root.rglob("career.sqlite")
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == final["saved_head_revision_id"]
