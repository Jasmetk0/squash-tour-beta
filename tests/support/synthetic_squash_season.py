"""Real production services, HTTP and SQLite. No result or player-state injection."""

from beta_engine.application.run_container_creation_service import RunContainerCreationService
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api import test_calendar_initial_world_adoption as population
from tests.api import test_calendar_population_sporting_checkpoint as opening
from tests.api.test_calendar_continuation_flow import root, save_continuation
from tests.api.test_calendar_health_edit import save as save_health
from tests.api.test_calendar_initial_health import health_root, preview as health_preview
from tests.api.test_calendar_sporting_week_flow import advance, weekly_command
from tests.api.test_calendar_tour_flow import command, edition, execute, inspect, save_tour, tour_url
from tests.api.test_calendar_tour_turn_pro_v87_flow import V87, _opening_pros
from tests.api.test_saved_revision_history_api import _request
from tests.application.test_run_package_review_acceptance import _ids
from tests.support.synthetic_squash_calendar import calendar_impact, require_compatible
from tests.support.synthetic_squash_packages import (
    CLOCK, EDITION, PLAN, WORLD, edition_request, season_setup,
)

BRANCH = "/run-containers/run/branches/branch"
PACKAGES = "/admin/runs/run/branches/branch/packages"
GENERATION = {
    "world_package_id": WORLD, "seed": 802, "target_pool_size": 4,
    "min_age": 26, "max_age": 30,
    "country_quotas": [{"country_code": code, "count": 2} for code in ("XAA", "XBB")],
}


def get(url):
    status, data = _request("GET", url)
    assert status == 200, data
    return data


def post(url, payload, expected=201):
    status, data = _request("POST", url, payload)
    assert status == expected, data
    return data


def historical_packages(server, head):
    repo = server.app.state.runtime.repository
    revision = repo.get_branch_saved_revision(revision_id=head)
    assert repo.verify_branch_saved_revision_hash(revision_id=head)
    state = load_saved_run_package_state(revision.payload, run_id="run", branch_id="branch")
    assert state
    return state


def saved_packages(server, head):
    state = historical_packages(server, head)
    assert state.fingerprint == get(server.base_url + PACKAGES)["fingerprint"]
    return state


def package_confirmation(source, preview, command_id):
    return {
        **source, "command_id": command_id,
        "expected_draft_version": preview["draft_version"],
        "expected_head_revision_id": preview["saved_head_revision_id"],
        "expected_state_fingerprint": preview["current_state_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
    }


def apply_package(server, document, *, unresolved=(), calendar=CLOCK):
    repo = server.app.state.runtime.repository
    RunContainerCreationService(repo, _ids("run", "branch", "r0", "draft")).create_empty_run(
        display_name="Synthetic professional singles", calendar=calendar,
    )
    url = server.base_url + PACKAGES
    source = {"document": document.model_dump(mode="json")}
    preview = post(url + "/preview", source, 200)
    assert not (preview["invalid"] or preview["conflicts"])
    assert tuple(preview["unresolved"]) == unresolved
    assert len(preview["additions"]) == sum(len(d.entities) for d in document.leaf_documents())
    assert get(url)["state"] is None
    require_compatible(calendar_impact(server, document, preview["additions"]))
    request = package_confirmation(source, preview, "sample-import")
    post(url + "/confirm", {**request, "expected_preview_fingerprint": "0" * 64}, 409)
    assert get(url)["state"] is None
    applied = post(url + "/confirm", request, 200)
    assert get(server.base_url + BRANCH + "/saved-revisions")["saved_head_revision_id"] == "r0"
    saved = post(server.base_url + BRANCH + "/working-draft/save", {
        "expected_draft_version": applied["draft_version"],
    })
    head = saved["saved_revision"]["revision_id"]
    state = saved_packages(server, head)
    assert state.fingerprint == applied["state_fingerprint"]
    assert {v.package_id: v.source_fingerprint for v in state.package_versions} == {
        d.package_id: d.source_fingerprint for d in (document, *document.children)
    }
    again = post(url + "/preview", source, 200)
    assert tuple(again["unresolved"]) == unresolved
    assert sorted(again["unchanged"]) == sorted(preview["additions"])
    print("SAMPLE_IMPORT", document.source_fingerprint, state.fingerprint, flush=True)
    return head


def prepare_players(server, head, *, generation=GENERATION):
    size = generation["target_pool_size"]
    request = population.request(
        server, expected_saved_head=head, generation=generation, lifecycle_policy=V87,
    )
    review = population.review(server, request)
    assert review["player_count_after"] == review["opening_professional_count"] == size
    sources = review["pool_preview"]["country_rating_sources"]
    assert {c["country_code"] for c in sources} == {"XAA", "XBB"}
    assert all(any(y["kind"] == "interpolated" and y["source_years"] == [1955, 2020]
                   for y in c["years"]) for c in sources)
    code, adopted = population.confirm(server, request, review)
    assert code == 201 and adopted["fingerprint"] == review["initial_world_fingerprint"], adopted
    saved = post(population.root(server) + "/save", {
        "expected_draft_version": request["expected_draft_version"],
        "expected_initial_world_fingerprint": adopted["fingerprint"],
    })
    pros, everyone = _opening_pros(server.app.state.runtime.repository)
    assert pros == everyone and len(pros) == size
    health = {
        "command_id": "sample-health", "audit_label": "Admin",
        "audit_reason": "Start with a fresh synthetic health baseline",
        "expected_saved_head": saved["saved_revision"]["revision_id"],
        "expected_draft_version": saved["working_draft"]["draft_version"],
        "expected_population_fingerprint": adopted["fingerprint"],
    }
    post(health_root(server) + "/calendar-initial", health_preview(server, health))
    return save_health(server)["saved_revision"]["revision_id"]


def start_tour(server, head, *, plans=(PLAN,)):
    # The existing native Tour begins at Week 2. Week 1 is an actual opening
    # exhibition, outside the Series and its ranked Edition totals.
    knockout, _ = opening.play(server, head)
    opening.save(server, knockout)
    view = inspect(server)
    assert view["sporting_saved"] and not view["can_initialize"]
    blocked = post(tour_url(server) + "/preview", command(view, "initialize"), 409)
    assert "Week 2+" in blocked["detail"]["message"], blocked
    print("SAMPLE_WEEK1", blocked["detail"]["message"], flush=True)
    prepared, _ = advance(server, weekly_command(get(root(server))))
    save_continuation(server, prepared)
    ready = inspect(server)
    assert ready["can_initialize"]
    execute(server, command(ready, "initialize"))
    save_tour(server)
    current = inspect(server)
    assert current["state"]["week"]["week"] == 2 and not current["state"]["editions"]
    state = saved_packages(server, current["saved_head_revision_id"])
    for plan in plans:
        data = edition_request(state, current["run_calendar"], plan_key=plan)
        name = "sample-plan" if plan == PLAN else plan.key + ":create"
        execute(server, command(current, "create-edition", name=name, data=data))
        save_tour(server)
        current = inspect(server)
    return current


def transition(server, view, season, week):
    # Use the API's authenticated post-write projection and explicit Save.
    url = tour_url(server)
    action = "season-transition" if week == 1 else "transition"
    cmd = command(view, action, name=f"open-{season}-{week}")
    preview = post(url + "/preview", cmd, 200)
    result = post(url + "/execute?include_inspection=true", {
        "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    working = result["inspection"]
    assert not working["saved"] and working["saved_head_revision_id"] == view["saved_head_revision_id"]
    receipt = post(url + "/save", {
        "expected_draft_version": working["draft_version"],
        "expected_calendar_tour_fingerprint": working["tour_fingerprint"],
    })
    after = inspect(server)
    assert after["saved"] and after["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
    position = after["state"]["week"]
    assert (position["season_index"], position["week"]) == (season, week)
    assert after["tour_fingerprint"] == working["tour_fingerprint"]
    return after


def play_season(server):
    package_head = apply_package(server, season_setup())
    view = start_tour(server, prepare_players(server, package_head))
    for week in range(3, 53):
        view = transition(server, view, 0, week)
        announced = view["state"]["transitions"][-1]["public_event"].get("announced_edition_ids", [])
        assert (EDITION in announced) == (week == 51)
        if week % 10 == 0 or week >= 51:
            print("SAMPLE_SAVED_WEEK", week, flush=True)
    assert not view["saved_completed_seasons"]
    edition(server, EDITION, size=4)
    completed = inspect(server)
    assert completed["state"]["editions"][0]["result_confirmed"]
    assert _request("GET", tour_url(server) + "/seasons/0")[0] == 409
    return evidence(server)


def _history_pages(server, head, limit):
    url = server.base_url + BRANCH + f"/saved-revisions?limit={limit}"
    page = get(url)
    count = page["total_count"]
    rows = []
    while True:
        assert page["saved_head_revision_id"] == head and page["total_count"] == count
        batch = page["saved_revisions"]
        assert batch and len(rows) + len(batch) <= count
        rows[:0] = batch
        if not page["has_more_older"]:
            break
        page = get(url + f"&before_sequence={page['next_before_sequence']}")
    assert len(rows) == count
    return rows


def history_rows(server, head, *, limit=50):
    rows = _history_pages(server, head, limit)
    ids = [row["revision_id"] for row in rows]
    assert len(set(ids)) == len(rows)
    assert ids[-1] == head
    assert [row["revision_id"] for row in rows if row["is_branch_head"]] == [head]
    assert [row["parent_revision_id"] for row in rows] == [None, *ids[:-1]]
    # The prior head loses its head flag on Save. Compare the immutable data.
    return [{k: v for k, v in row.items() if k != "is_branch_head"} for row in rows]


def evidence(server):
    view = inspect(server)
    assert view["saved"] and view["run_calendar"] == CLOCK.to_metadata()
    head = view["saved_head_revision_id"]
    packages = saved_packages(server, head)
    event = view["edition_evidence"][EDITION]
    assert len(event["matches"]) == 3 and all(m["rally_count"] > 0 for m in event["matches"])
    assert sorted(r["main_points"] for r in event["results"]) == [30, 30, 60, 100]
    history = history_rows(server, head)
    return {
        "head": head, "package": packages.fingerprint, "tour": view["tour_fingerprint"],
        "matches_and_awards": canonical_hash(event), "history": canonical_hash(history),
        "revisions": len(history), "parent_history": canonical_hash(history[:-1]),
        "viewer": canonical_hash(get(server.base_url + "/viewer/runs/run/calendar-tour")),
    }


def close_season(server, before):
    assert evidence(server) == before
    view = transition(server, inspect(server), 1, 1)
    assert view["saved_completed_seasons"] == [0]
    assert len(view["state"]["transitions"]) == 51
    rows = view["state"]["rankings"][-1]["rows"]
    assert sorted(r["points"] for r in rows) == [30, 30, 60, 100]
    for row in rows:
        result, = row["counted_results"]
        assert result["edition_id"] == EDITION
        assert result["first_publication_week"] == {"season_index": 1, "week": 1}
    after = closed_evidence(server)
    assert after["package"] == before["package"]
    assert after["matches_and_awards"] == before["matches_and_awards"]
    assert after["revisions"] == before["revisions"] + 1
    assert after["parent_history"] == before["history"]
    return after


def closed_evidence(server):
    archive = get(tour_url(server) + "/seasons/0")
    selected = archive["selected"]
    assert selected["completed_edition_count"] == 1
    assert selected["editions"][0]["edition_id"] == EDITION
    assert sum(c["awarded_points"] for c in selected["countries"]) == 220
    result = evidence(server)
    assert archive["saved_head_revision_id"] == result["head"]
    return {**result, "archive": canonical_hash(selected)}
