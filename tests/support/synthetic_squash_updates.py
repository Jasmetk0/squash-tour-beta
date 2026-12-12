"""Synthetic source update and independent evidence from the real Tour checkpoint."""

from dataclasses import replace

from beta_engine.application.run_package_service import RunPackageService
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import load_checkpoint
from tests.api.test_calendar_tour_flow import edition, inspect, tour_url
from tests.api.test_player_generation_calendar_gate import _dump
from tests.support.synthetic_squash_packages import (
    CATEGORY, CLOCK, EDITION, HOST, PLAN, POINTS, RULES, SERIES, season_setup,
)
from tests.support.synthetic_squash_season import (
    BRANCH, PACKAGES, apply_package, get, historical_packages, history_rows,
    package_confirmation, post, prepare_players, saved_packages, start_tour, transition,
)

SPRING = replace(SERIES, key="spring")
EARLY = replace(PLAN, key="sample-spring-01")
LABEL = f"{POINTS.package}/{POINTS.key}"


def _successor(document, **changes):
    return CanonicalPackageDocument.model_validate({
        **document.model_dump(), **changes, "source_version": document.source_version + 1,
        "parent_source_fingerprint": document.source_fingerprint,
    })


def _champion(payload, value):
    return {**payload, "point_table": {**payload["point_table"], "champion": value}}


def second_setup(source):
    children = {d.package_id: d for d in source.children}
    awards = children[POINTS.package]
    original, = awards.entities
    table = original.model_copy(update={"payload": _champion(original.payload, 120)})
    children[POINTS.package] = _successor(awards, entities=(table,))
    series = children[SERIES.package]
    extra = SPRING.document({"name": "Synthetic Spring"}, CATEGORY.reference)
    children[SERIES.package] = _successor(series, entities=series.entities + extra.entities)
    calendar = children[PLAN.package]
    plan = EARLY.document(
        {"clock": CLOCK.to_metadata(), "season_index": 0, "week": 4,
         "announcement_week": 3, "start_slot": 1},
        SPRING.reference, RULES.reference, POINTS.reference, HOST,
    )
    children[PLAN.package] = _successor(calendar, entities=calendar.entities + plan.entities)
    return _successor(source, children=tuple(children.values()))


def award(state):
    result, = (e for e in state.entities if e.source_package_id == POINTS.package)
    return result


def _save(server, version):
    saved = post(server.base_url + BRANCH + "/working-draft/save", {
        "expected_draft_version": version,
    })
    return saved["saved_revision"]["revision_id"]


def _edit(server, head):
    state = saved_packages(server, head)
    entity = award(state)
    draft = get(server.base_url + BRANCH + "/working-draft")
    updated = RunPackageService(server.app.state.runtime.repository).edit_entity(
        run_id="run", branch_id="branch", run_local_id=entity.run_local_id,
        payload=_champion(entity.payload, 110), expected_draft_version=draft["draft_version"],
        expected_state_fingerprint=state.fingerprint,
    )
    edited = _save(server, draft["draft_version"] + 1)
    assert saved_packages(server, edited).fingerprint == updated.fingerprint
    return edited


def _review(server, path, source, choice):
    url = server.base_url + PACKAGES
    candidate = {"document": source.model_dump(mode="json")}
    before = _dump(path)
    preview = post(url + "/preview", candidate, 200)
    assert preview["conflicts"] == [LABEL + ":local_divergence"]
    assert preview["updates"] == [LABEL]
    assert set(preview["additions"]) == {f"{s.package}/{s.key}" for s in (SPRING, EARLY)}
    assert not preview["unresolved"] and not preview["invalid"]
    request = package_confirmation(candidate, preview, "review-second-setup")
    blocked = post(url + "/confirm", request, 409)
    assert "requires keep_run or use_source" in blocked["detail"]
    assert _dump(path) == before
    request["conflict_resolutions"] = {LABEL: choice}
    applied = post(url + "/confirm", request, 200)
    assert not applied["already_applied"]
    updated = _save(server, applied["draft_version"])
    assert saved_packages(server, updated).fingerprint == applied["state_fingerprint"]
    after = _dump(path)
    assert post(url + "/confirm", request, 200) == {**applied, "already_applied": True}
    assert _dump(path) == after
    return updated


def _versions(state, source, choice):
    versions = {(v.package_id, v.source_version): v for v in state.package_versions}
    assert len(versions) == 11  # Seven originals, Setup plus three revised children.
    for doc in (source, *source.children):
        current = versions[doc.package_id, doc.source_version]
        assert current.source_fingerprint == doc.source_fingerprint
        if doc.source_version == 2:
            assert current.parent_source_fingerprint == versions[doc.package_id, 1].source_fingerprint
    assert versions[POINTS.package, 2].conflict_resolutions == {LABEL: choice}
    assert versions[source.package_id, 2].frozen_child_versions == tuple(
        f"{c.package_id}@{c.source_version}:{c.source_fingerprint}" for c in source.children
    )


def upgrade(server, path, choice):
    source = season_setup()
    original = apply_package(server, source)
    edited = _edit(server, original)
    candidate = second_setup(source)
    updated = _review(server, path, candidate, choice)
    state = saved_packages(server, updated)
    _versions(state, candidate, choice)
    past = award(historical_packages(server, original))
    local = award(historical_packages(server, edited))
    selected = award(state)
    assert past.run_local_id == local.run_local_id == selected.run_local_id
    assert past.payload["point_table"]["champion"] == 100
    assert local.payload == _champion(past.payload, 110)
    assert local.source_baseline_fingerprint == past.content_fingerprint
    if choice == "keep_run":
        assert selected == local
    else:
        assert selected.source_package_version == 2
        assert selected.content_fingerprint == selected.source_baseline_fingerprint
        assert selected.payload == _champion(past.payload, 120)
    assert [r["revision_id"] for r in history_rows(server, updated)] == [
        "r0", original, edited, updated,
    ]
    print("SAMPLE_UPDATE", choice, selected.payload, candidate.source_fingerprint, flush=True)
    return updated


def _match_proof(match):
    score = match.result.model_dump(mode="json", exclude={"rally_log", "timeline_log", "stamina_log"})
    rallies = [r.model_dump(mode="json", exclude={"event_hash", "previous_event_hash"})
               for r in match.result.rally_log.events]
    assert rallies
    assert match.result.rally_log.events[0].previous_event_hash == match.log_anchor_hash
    return {
        "seed": match.seed, "input": canonical_hash(match.input_context.model_dump(mode="json")),
        "score": score, "rallies": canonical_hash(rallies), "count": len(rallies),
    }


def _spring_event(server):
    repo = server.app.state.runtime.repository
    with repo._session_factory() as session:
        checkpoint = load_checkpoint(session, run_id="run", branch_id="branch")
    event, = (e for e in checkpoint.tournaments if e.tournament_id == EARLY.key)
    return event


def _match_summaries(event, evidence):
    matches = [_match_proof(m) for m in event.matches]
    assert len(matches) == len(evidence["matches"]) == 3
    assert [m["count"] for m in matches] == [m["rally_count"] for m in evidence["matches"]]
    return matches


def early_proof(server, view):
    event = _spring_event(server)
    evidence = view["edition_evidence"][EARLY.key]
    matches = _match_summaries(event, evidence)
    awards = [{k: v for k, v in r.items() if k != "source_fingerprint"}
              for r in evidence["results"]]
    proof = {
        "sport": {"played": matches, "summary": evidence["matches"], "awards": awards},
        "setup": saved_packages(server, view["saved_head_revision_id"]).fingerprint,
        "source": event.source_saved_head, "event": event.fingerprint,
        "anchors": [m.log_anchor_hash for m in event.matches],
        "evidence": canonical_hash(evidence),
        "sources": [r["source_fingerprint"] for r in evidence["results"]],
    }
    print("SAMPLE_W4", proof["source"], proof["evidence"], canonical_hash(proof["sport"]),
          sum(m["count"] for m in matches), flush=True)
    return proof


def play_spring(server, path):
    return play_imported_spring(server, upgrade(server, path, "use_source"))


def play_imported_spring(server, updated):
    view = start_tour(server, prepare_players(server, updated), plans=(EARLY, PLAN))
    return play_registered_spring(server, view)


def play_registered_spring(server, view):
    view = transition(server, view, 0, 3)
    assert view["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == [EARLY.key]
    view = transition(server, view, 0, 4)
    edition(server, EARLY.key, size=4)
    completed = inspect(server)
    proof = early_proof(server, completed)
    published = transition(server, completed, 0, 5)
    rows = published["state"]["rankings"][-1]["rows"]
    assert sorted(row["points"] for row in rows) == [30, 30, 60, 120]
    for row in rows:
        result, = row["counted_results"]
        assert result["edition_id"] == EARLY.key
        assert result["first_publication_week"] == {"season_index": 0, "week": 5}
    return proof


def finish_calendar(server, proof):
    view = inspect(server)
    assert saved_packages(server, view["saved_head_revision_id"]).fingerprint == proof["setup"]
    assert canonical_hash(view["edition_evidence"][EARLY.key]) == proof["evidence"]
    for week in range(6, 53):
        view = transition(server, view, 0, week)
        announced = view["state"]["transitions"][-1]["public_event"].get("announced_edition_ids", [])
        assert announced == ([EDITION] if week == 51 else [])
        if week % 10 == 0:
            print("SAMPLE_V2_WEEK", week, flush=True)
    edition(server, EDITION, size=4)
    completed = inspect(server)
    assert not completed["saved_completed_seasons"]
    assert sum(r["points"] for r in completed["state"]["rankings"][-1]["rows"]) == 240
    proof = canonical_hash(completed["edition_evidence"])
    print("SAMPLE_W52_TWO_SAVED", proof, flush=True)
    return proof


def _rankings(view):
    rows = view["state"]["rankings"][-1]["rows"]
    assert len(rows) == 4 and sum(row["points"] for row in rows) == 480
    for row in rows:
        results = row["counted_results"]
        assert len(results) == 2
        assert {r["edition_id"]: r["first_publication_week"] for r in results} == {
            EARLY.key: {"season_index": 0, "week": 5}, EDITION: {"season_index": 1, "week": 1},
        }
        assert row["points"] == sum(r["main_points"] for r in results)


def archive_proof(server, view, evidence):
    assert view["saved"] and view["saved_completed_seasons"] == [0]
    assert canonical_hash(view["edition_evidence"]) == evidence
    for key in (EARLY.key, EDITION):
        event = view["edition_evidence"][key]
        assert len(event["matches"]) == 3 and all(m["rally_count"] for m in event["matches"])
        assert sorted(r["main_points"] for r in event["results"]) == [30, 30, 60, 120]
    _rankings(view)
    head = view["saved_head_revision_id"]
    archive = get(tour_url(server) + "/seasons/0")
    assert archive["saved_head_revision_id"] == head
    season = archive["selected"]
    assert season["completed_edition_count"] == 2
    assert {e["edition_id"] for e in season["editions"]} == {EARLY.key, EDITION}
    assert sum(c["awarded_points"] for c in season["countries"]) == 480
    history = history_rows(server, head)
    return {
        "head": head, "package": saved_packages(server, head).fingerprint,
        "tour": view["tour_fingerprint"], "evidence": evidence, "history": canonical_hash(history),
        "archive": canonical_hash(season), "revisions": len(history),
    }
