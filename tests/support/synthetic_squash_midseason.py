"""An explicitly scoped update after publication. Only disposable synthetic sources."""

from dataclasses import replace

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_calendar_tour_flow import command, edition, execute, inspect, save_tour, tour_url
from tests.api.test_player_generation_calendar_gate import _dump
from tests.support.synthetic_squash_packages import (
    CATEGORY, CLOCK, EDITION, HOST, PLAN, POINTS, RULES, SERIES, edition_request, season_setup,
)
from tests.support.synthetic_squash_season import (
    BRANCH, PACKAGES, get, historical_packages, history_rows, package_confirmation, post,
    saved_packages, transition,
)
from tests.support.synthetic_squash_updates import (
    EARLY, LABEL, _champion, _save, _successor, award, second_setup,
)

SUMMER = replace(SERIES, key="summer")
NEW_PLAN = replace(PLAN, key="sample-summer-01")
NEW_SERIES_ID = f"{SUMMER.package}/{SUMMER.key}"
NEW_PLAN_ID = f"{NEW_PLAN.package}/{NEW_PLAN.key}"


def partial_setup():
    """Only the points table and two new records. Omission must not delete v2 plans."""
    previous = second_setup(season_setup())
    children = {d.package_id: d for d in previous.children}
    table, = children[POINTS.package].entities
    updated = table.model_copy(update={"payload": _champion(table.payload, 130)})
    series = SUMMER.document({"name": "Synthetic Summer"}, CATEGORY.reference)
    plan = NEW_PLAN.document(
        {"clock": CLOCK.to_metadata(), "season_index": 0, "week": 7,
         "announcement_week": 6, "start_slot": 1},
        SUMMER.reference, RULES.reference, POINTS.reference, HOST,
    )
    return _successor(previous, children=(
        _successor(children[POINTS.package], entities=(updated,)),
        _successor(children[SERIES.package], entities=series.entities),
        _successor(children[PLAN.package], entities=plan.entities),
    ))


def review(server, source, name):
    candidate = {"document": source.model_dump(mode="json")}
    preview = post(server.base_url + PACKAGES + "/preview", candidate, 200)
    assert not preview["conflicts"] and not preview["invalid"] and not preview["unresolved"]
    return preview, package_confirmation(candidate, preview, name)


def confirm_and_save(server, request):
    applied = post(server.base_url + PACKAGES + "/confirm", request, 200)
    assert not applied["already_applied"]
    index = get(server.base_url + BRANCH + "/saved-revisions")
    assert index["saved_head_revision_id"] == request["expected_head_revision_id"]
    head = _save(server, applied["draft_version"])
    state = saved_packages(server, head)
    assert state.fingerprint == applied["state_fingerprint"]
    return head, state


def check_versions(original, current, source):
    def versions(state):
        return {(v.package_id, v.source_version): v for v in state.package_versions}

    prior = versions(original)
    now = versions(current)
    assert {k: now[k] for k in prior} == prior
    assert len(now) == len(prior) + 4
    for doc in (source, *source.children):
        version = now[doc.package_id, 3]
        assert version.parent_source_fingerprint == prior[doc.package_id, 2].source_fingerprint
        assert version.source_fingerprint == doc.source_fingerprint
    assert now[source.package_id, 3].frozen_child_versions == tuple(
        f"{c.package_id}@3:{c.source_fingerprint}" for c in source.children
    )
    assert set(now[source.package_id, 3].applied_entity_ids) == {LABEL, NEW_SERIES_ID, NEW_PLAN_ID}


def check_entities(original, current):
    previous = {e.run_local_id: e for e in original.entities}
    now = {e.run_local_id: e for e in current.entities}
    old = award(original)
    assert old.payload["point_table"]["champion"] == 120
    assert award(current).run_local_id == old.run_local_id
    assert award(current).payload == _champion(old.payload, 130)
    assert len(now) == len(previous) + 2
    for key, entity in previous.items():
        if key != old.run_local_id:
            assert now[key] == entity


def _tour_evidence(view):
    assert view["saved"] and view["sporting_saved"]
    return {
        "tour": view["tour_fingerprint"], "sport": view["checkpoint_fingerprint"],
        "state": canonical_hash(view["state"]), "evidence": canonical_hash(view["edition_evidence"]),
    }


def _preview_transition(server, view):
    cmd = command(view, "transition", name="transition-before-package-save")
    preview = post(tour_url(server) + "/preview", cmd, 200)
    return {
        "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }


def change_at_publication(server, path):
    view = inspect(server)
    assert view["state"]["week"]["week"] == 5
    old_head = view["saved_head_revision_id"]
    original = saved_packages(server, old_head)
    history = history_rows(server, old_head)
    stale = _preview_transition(server, view)
    source = partial_setup()
    before = _dump(path)
    preview, request = review(server, source, "midseason-update")
    assert preview["updates"] == [LABEL]
    assert set(preview["additions"]) == {NEW_SERIES_ID, NEW_PLAN_ID}
    assert {f"{PLAN.package}/{p.key}" for p in (EARLY, PLAN)} <= set(preview["not_included"])
    assert _dump(path) == before
    head, current = confirm_and_save(server, request)
    assert history_rows(server, head)[:-1] == history
    assert historical_packages(server, old_head).fingerprint == original.fingerprint
    check_versions(original, current, source)
    check_entities(original, current)
    after = inspect(server)
    assert after["saved_head_revision_id"] == head
    assert _tour_evidence(after) == _tour_evidence(view)
    saved = _dump(path)
    error = post(tour_url(server) + "/execute", stale, 409)
    assert "Source HEAD or sporting/Tour input changed" in error["detail"]["message"], error
    assert _dump(path) == saved
    print("SAMPLE_W5_UPDATE", source.source_fingerprint, head, current.fingerprint, flush=True)
    return head, _tour_evidence(after)


def authorities(view):
    entries = view["state"]["editions"]
    result = {entry["edition"]["edition_id"]: entry for entry in entries}
    assert len(result) == len(entries)
    return result


def _reject_recreation(server, view, state, plan):
    data = edition_request(state, view["run_calendar"], plan_key=plan)
    assert data["point_table"]["champion"] == 130
    assert authorities(view)[plan.key]["edition"]["point_table"]["champion"] == 120
    cmd = command(view, "create-edition", name=plan.key + ":recreate", data=data)
    blocked = post(tour_url(server) + "/preview", cmd, 409)
    message = blocked["detail"]["message"]
    expected = ("announce at a future Week Transition" if plan == EARLY
                else "Edition identity already exists")
    assert expected in message, blocked
    print("SAMPLE_PROTECTED", plan.key, message, flush=True)


def register_new_plan(server, path, saved):
    head, expected = saved
    view = inspect(server)
    assert view["saved_head_revision_id"] == head
    assert _tour_evidence(view) == expected
    assert set(authorities(view)) == {EARLY.key, EDITION}
    state = saved_packages(server, head)
    before = _dump(path)
    for plan in (EARLY, PLAN):
        _reject_recreation(server, view, state, plan)
    assert _dump(path) == before
    data = edition_request(state, view["run_calendar"], plan_key=NEW_PLAN)
    assert data["point_table"]["champion"] == 130
    execute(server, command(view, "create-edition", name="summer-create", data=data))
    save_tour(server)
    registered = inspect(server)
    actual = authorities(registered)
    assert actual[NEW_PLAN.key]["created_saved_head"] == head
    for key, entry in authorities(view).items():
        assert actual[key] == entry
    return registered


def play_new_plan(server, registered):
    announced = transition(server, registered, 0, 6)
    event = announced["state"]["transitions"][-1]["public_event"]
    assert event["announced_edition_ids"] == [NEW_PLAN.key]
    transition(server, announced, 0, 7)
    edition(server, NEW_PLAN.key, size=4)
    completed = inspect(server)
    assert sum(r["points"] for r in completed["state"]["rankings"][-1]["rows"]) == 240
    published = transition(server, completed, 0, 8)
    assert published["state"]["rankings"][:-3] == registered["state"]["rankings"]
    return published


def _check_results(view, key, champion):
    event = view["edition_evidence"][key]
    assert len(event["matches"]) == 3 and all(m["rally_count"] > 0 for m in event["matches"])
    assert sorted(r["main_points"] for r in event["results"]) == [30, 30, 60, champion]
    return {r["player_id"]: r for r in event["results"]}


def _check_publication(row, results):
    counted = row["counted_results"]
    assert len(counted) == 2
    assert {r["edition_id"]: r["first_publication_week"] for r in counted} == {
        EARLY.key: {"season_index": 0, "week": 5}, NEW_PLAN.key: {"season_index": 0, "week": 8},
    }
    for result in counted:
        earned = results[result["edition_id"]][row["player_id"]]
        assert result["source_fingerprint"] == earned["source_fingerprint"]
        assert result["main_points"] == earned["main_points"]
    assert row["points"] == sum(r["main_points"] for r in counted)


def published_evidence(server, view, spring):
    assert view["state"]["week"]["week"] == 8
    assert canonical_hash(view["edition_evidence"][EARLY.key]) == spring["evidence"]
    assert set(view["edition_evidence"]) == {EARLY.key, NEW_PLAN.key}
    results = {EARLY.key: _check_results(view, EARLY.key, 120),
               NEW_PLAN.key: _check_results(view, NEW_PLAN.key, 130)}
    rows = view["state"]["rankings"][-1]["rows"]
    assert len(rows) == 4 and sum(r["points"] for r in rows) == 490
    for row in rows:
        _check_publication(row, results)
    assert authorities(view)[EDITION]["edition"]["point_table"]["champion"] == 120
    head = view["saved_head_revision_id"]
    return {
        **_tour_evidence(view), "head": head, "history": canonical_hash(history_rows(server, head)),
        "package": saved_packages(server, head).fingerprint,
    }
