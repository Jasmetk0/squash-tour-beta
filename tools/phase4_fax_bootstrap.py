"""Private HTTP/SQLite rehearsal of a new v5 history with the #2084 test plan.

Run each stage in its own Python interpreter against the same disposable folder.
The stages below never simulate the season or supply a tournament result.
"""

import argparse
import json
from pathlib import Path

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_opening_history import (
    CALENDAR, ELEVEN_NOTICE, HISTORY, following_plan, regular_entry_sources,
)
from beta_engine.application.fax_reference_entry_schedule import plan_regular_entries
from beta_engine.application.pre_alpha_fax_reference_finals import (
    FINALS_ID, FINALS_KEY, FINALS_NATIVE_BLOCKER, FaxReferenceFinalsPlan,
)
from beta_engine.application.pre_alpha_fax_reference_opening import (
    OPENING_BLOCKER, guard_current_week_bootstrap, opening_plan_for,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT
from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api.fax_reference_points import configure_fax_test_points
from tests.api.test_pre_alpha_fax_reference_preparation_api import _configured_server
from tests.api.test_saved_revision_history_api import _request
from tests.support.fax_reference import (
    FAX_REFERENCE_V1_SOURCE_TREE_HASH, compute_source_tree_hash, copy_reference_source, fax_opening_plan,
)

SUPPORT = Path(__file__).resolve().parents[1] / "tests/support"
PLAN = json.loads((SUPPORT / "fax_reference_finals_v1.json").read_text())
ORIGINAL = "5e1a3a1d5d875c0875f83fafb01f024be3c88bdc3034128c29490f6fac2e1c94"
PROPOSED = "8e34ba0142a04cae97f702fab5d3da8dd0ffa1cbd092094bba153672678fbb51"


def log(root, stage, receipt):
    print("FAX_BOOTSTRAP_" + stage.upper(), json.dumps(receipt), flush=True)
    with (root / f"{stage}.json").open("x") as file:
        json.dump(receipt, file, indent=2)


def server(root):
    db = root / "fresh.db"
    return _configured_server(f"sqlite:///{db}", root / "world-packages", root / "fax-test-points-v1.json")


def preview(base, request):
    code, body = _request("POST", base + "/preview", request)
    assert code == 200 and body["ready_to_materialize"], str(body)[:600]
    assert body["world_tour_edition_count"] == 80
    return body


def create(root):
    root.mkdir(mode=0o700)
    source = copy_reference_source(
        repository_root=Path.cwd(), destination=root / "world-packages/official_fax_world",
    )
    with server(root) as api:
        tables = configure_fax_test_points(api, root)
        (root / "points.json").write_text(json.dumps(tables))
        base = api.base_url + "/run-containers/pre-alpha/fax-reference"
        request = {
            "display_name": "Separate v5 Finals test", "world_package_id": source.world_id,
            "seed": 200001, "target_pool_size": 1000, "opening_mode": "native_v87.v1",
            "opening_plan": fax_opening_plan(),
        }
        original = preview(base, request)
        planned = preview(base, dict(request, finals_plan=PLAN))
        assert "finals_plan" not in original["request"]
        assert planned["request"]["finals_plan"] == PLAN
        assert original["world_source_fingerprint"] == planned["world_source_fingerprint"]
        assert original["calendar_source_fingerprint"] == ORIGINAL
        assert planned["calendar_source_fingerprint"] == PROPOSED
        assert planned == preview(base, dict(request, finals_plan=PLAN))
        reviewed = canonical_hash(planned)
        for replacement in [request, dict(request, finals_plan=dict(PLAN, race_best_n=12))]:
            status, rejection = _request("POST", base + "/materialize", {
                "request": replacement, "expected_preview_fingerprint": reviewed,
            })
            assert status == 409 and "changed since review" in rejection["detail"]["message"]
        assert api.app.state.runtime.repository.list_run_containers() == []
        code, result = _request("POST", base + "/materialize", {
            "request": planned["request"], "expected_preview_fingerprint": reviewed,
        })
        assert code == 201 and result["player_count"] == 1000, str(result)[:600]
        assert result["calendar_source_fingerprint"] == PROPOSED
        assert result["schema_version"] == "fax_opening_population.v1"
        assert not result["ready_for_long_acceptance"]
        log(root, "population", {**result, "preview": reviewed, "rejected_stale_inputs": 2})


def inspect_calendar(packages, clock):
    calendar, = [v for v in packages.package_versions if v.package_id == CALENDAR]
    assert calendar.source_fingerprint == PROPOSED
    assert calendar.provenance[FINALS_KEY] == PLAN
    assert opening_plan_for(packages, CALENDAR) == fax_opening_plan()
    view = CalendarPackageRunAdapter.project_calendar(packages, package_id=CALENDAR)
    events = view.calendar.events
    expected = json.loads((SUPPORT / "fax_reference_finals_editions_v1.json").read_text())
    assert len(events) == len({e.event_id for e in events}) == 80
    assert all(e.points_table_complete and e.is_world_tour for e in events)
    actual = [{"edition_id": e.event_id, "week": e.end_season_week}
              for e in sorted(events, key=lambda e: (e.end_season_week, e.event_id))]
    assert expected == {"weeks_per_season": clock.weeks_per_year,
                        "seasons": [{"season_label": view.season, "editions": actual}]}
    plan = FaxReferenceFinalsPlan.model_validate(PLAN)
    plan.validate_calendar(events)
    # After pre-start Save the calendar carries timing bindings. Follow the
    # native v5 reader and verify original Edition fingerprints before planning.
    if following_plan(packages) == ELEVEN_NOTICE:
        entities, plans = regular_entry_sources(packages, clock)
        assert len(entities) == 75
    else:
        plans = plan_regular_entries(events, clock)
    assert len(plans) == 75
    try:
        guard_current_week_bootstrap(packages, CALENDAR, view, RankingWeek(season_index=0, week=61))
    except ValueError as exc:
        assert "FAX_FINALS_RACE_REQUIRED" in str(exc)
    else:
        raise AssertionError("Regular Entry cannot substitute for Race selection")
    return canonical_hash(actual)


def read_saved(repo, scope, head):
    branch = repo.get_branch_revision_state(branch_id=scope["branch_id"])
    assert branch.saved_head_revision_id == head and branch.working_draft.status == "clean"
    assert repo.verify_branch_saved_revision_hash(revision_id=head)
    payload = branch.saved_revision.payload
    packages = load_saved_run_package_state(payload, **scope)
    world = load_saved_initial_world(payload, **scope)
    assert len(world.players) == 1000 and world.lifecycle_policy.requires_turn_pro
    assert world.initial_turn_pro.history_branch_id == scope["branch_id"]
    clock = RunCalendar.from_metadata(payload["run"]["run_calendar"])
    return packages, world, inspect_calendar(packages, clock)


def check_no_field(url):
    for topic in ["finals-race", "finals-participants"]:
        resource = f"{url}/{topic}/0"
        assert _request("POST", resource + "/snapshot")[0] == 409
        code, current = _request("GET", resource)
        assert code == 200 and current["configuration"] is None and current["snapshot"] is None


def inspect(root, *, with_history=False):
    first = json.loads((root / "population.json").read_text())
    scope = {k: first[k] for k in ("run_id", "branch_id")}
    revision = first["saved_revision_id"]
    if with_history:
        revision = json.loads((root / "history.json").read_text())["saved_revision_id"]
        assert revision != first["saved_revision_id"]
    with server(root) as api:
        repo = api.app.state.runtime.repository
        url = api.base_url + "/admin/runs/{run_id}/branches/{branch_id}".format(**scope)
        packages, world, schedule = read_saved(repo, scope, revision)
        assert world.fingerprint == first["initial_world_fingerprint"]
        notices = [e.payload["event_id"] for e in packages.entities
                   if e.source_package_id == HISTORY and e.entity_kind == ANNOUNCEMENT]
        if with_history:
            assert following_plan(packages) == ELEVEN_NOTICE
            assert sorted(notices) == [f"FAX-ACCEPT-WT-{n:03d}" for n in range(1, 12)]
        else:
            assert following_plan(packages) is None and not notices
        assert FINALS_ID not in notices
        check_no_field(url)
        status, profile = _request("GET", url + "/authoritative-simulation/pre-alpha/fax-acceptance-profile")
        assert status == 200 and not profile["ready_for_long_acceptance"], str(profile)[:500]
        issues = [i["code"] for i in profile["issues"]]
        assert {OPENING_BLOCKER, FINALS_NATIVE_BLOCKER, "FAX_FINALS_PLANNED"} <= set(issues), issues
        assert repo.get_branch_revision_state(branch_id=scope["branch_id"]).saved_head_revision_id == revision
        assert repo.verify_branch_saved_revision_hash(revision_id=revision)
        log(root, "reopened_history" if with_history else "reopened", {
            "verified_saved": revision, "players": len(world.players), "packages": packages.fingerprint,
            "schedule": schedule, "events": 80, "regular_schedules": 75, "notices": len(notices),
            "planned_finals_week": 61, "finals_announced": False, "race_frozen": False,
            "field_confirmed": False, "issues": issues, "ready_for_long_acceptance": False,
        })


def prepare_history(root):
    first = json.loads((root / "reopened.json").read_text())
    created = json.loads((root / "population.json").read_text())
    with server(root) as api:
        url = api.base_url + "/admin/runs/{run_id}/branches/{branch_id}".format(**created)
        status, result = _request("POST", url + "/packages/fax-opening/history-eleven-notice", {
            "expected_revision_id": first["verified_saved"], "explicit_confirmation": True,
        })
        assert status == 200, str(result)[:500]
        assert result["saved_revision_id"] != first["verified_saved"]
        assert not any(key.startswith(FINALS_ID) for key in result["applications"])
        log(root, "history", {
            "saved_revision_id": result["saved_revision_id"], "ranked": result["ranked"],
            "applications": result["applications"],
            "application_count": sum(result["applications"].values()), "receipt": canonical_hash(result),
        })


if __name__ == "__main__":
    stages = {"create": create, "restart": inspect, "history": prepare_history,
              "check": lambda root: inspect(root, with_history=True)}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=stages)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    work = args.root.resolve()
    stages[args.stage](work)
    assert compute_source_tree_hash(work / "world-packages/official_fax_world") == FAX_REFERENCE_V1_SOURCE_TREE_HASH
