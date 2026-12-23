"""One real Tour, including a partial SQLite Save and a clean W2 process."""

import hashlib
import multiprocessing
import time

import pytest

from tests.api.test_calendar_tour_flow import command
from tests.api.test_fax_opening_competition import (
    _prepared_pair,
    _verify_points,
    _verify_prestart,
)
from tests.api.test_pre_alpha_fax_reference_preparation_api import (
    _configured_server,
    _request,
)
from tests.api.test_saved_revision_history_api import _create_run
from tests.support.fax_reference import compute_source_tree_hash, fax_opening_plan

pytestmark = pytest.mark.smoke
EVENTS = fax_opening_plan()["edition_ids"]
# One synchronous request of this 1,000-player classic career grows with its
# history: about 100 s by W4 and more for the first read after a restart. These
# scenarios prove the sport and the Saved data; they set no response time.
REQUEST_TIMEOUT_S = 600


def _http(url, body=None, expected=200):
    start = time.monotonic()
    status, data = _request("GET" if body is None else "POST", url, body, timeout=REQUEST_TIMEOUT_S)
    print(
        url.split("/branches/")[-1],
        status,
        round(time.monotonic() - start, 1),
        flush=True,
    )
    assert status == expected, str(data)[:400]
    return data


def _tour(server, scope):
    return (
        server.base_url
        + "/admin/runs/{run_id}/branches/{branch_id}/calendar-tour".format(**scope)
    )


def _save(url, view):
    return _http(
        url + "/save",
        {
            "expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
        },
        201,
    )["saved_revision"]["revision_id"]


def _review(url, view, action, name, **kwargs):
    cmd = command(view, action, name=name, **kwargs)
    preview = _http(url + "/preview", cmd)
    return {
        "command": cmd,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }


def _execute(url, view, action, name, **kwargs):
    request = _review(url, view, action, name, **kwargs)
    return _http(url + "/execute?include_inspection=true", request, 201)["inspection"]


def _digest(tmp_path):
    with (tmp_path / "pair.db").open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def _restart(tmp_path):
    return _configured_server(
        f"sqlite:///{tmp_path / 'pair.db'}",
        tmp_path / "world-packages",
        tmp_path / "fax-test-points-v1.json",
    )


def _check_opening_owner(revision, scope):
    import json

    from beta_engine.domain.players.calendar_native_ranking_bridge import (
        validate_previous_ranking_owner,
    )
    from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
    from beta_engine.infrastructure.db.player_lifecycle_state import (
        load_saved_lifecycle,
    )

    root = parse_tour_json(
        json.dumps(revision.payload["content"]["calendar_tour_authority"]["state"])
    )
    (life,) = load_saved_lifecycle(revision.payload, **scope)
    (prior,) = root.rankings
    with pytest.raises(ValueError, match="without prior Tour Entry"):
        validate_previous_ranking_owner(prior, life, root)
    validate_previous_ranking_owner(prior, life, root, opening=root)
    altered = prior.model_copy(update={"rows": prior.rows[1:]})
    with pytest.raises(ValueError, match="verified FAX opening"):
        validate_previous_ranking_owner(altered, life, root, opening=root)


def test_fax_native_opening(tmp_path, monkeypatch):
    with _prepared_pair(tmp_path) as (
        server,
        scope,
        history,
        health,
        stage,
        tables,
        source,
    ):
        url = _tour(server, scope)
        assert not _http(url)["tour_fingerprint"]
        head = health["saved_revision_id"]
        staged = stage("native", head)
        root = _save(url, staged)
        _, foreign, _ = _create_run(server, display_name="Independent Branch")
        before = _digest(tmp_path)
        _http(
            url.replace(scope["branch_id"], foreign).removesuffix("/calendar-tour")
            + "/packages/fax-opening/native",
            {"expected_revision_id": head, "explicit_confirmation": True},
            409,
        )
        stage("native", head, 409)
        stage("play", root, 409)
        assert _digest(tmp_path) == before
        view = _http(url)
        assert view["saved"] and view["saved_head_revision_id"] == root
        repo = server.app.state.runtime.repository
        revision = repo.get_branch_saved_revision(revision_id=root)
        _verify_prestart(revision, scope, history)
        _check_opening_owner(revision, scope)
        for i, eid in enumerate(EVENTS):
            plans = _http(
                url.removesuffix("/calendar-tour")
                + "/packages/fax-opening/adoptions?expected_revision_id="
                + view["saved_head_revision_id"]
            )
            assert [p["event_id"] for p in plans] == EVENTS[i:]
            if i == 0:
                before = _digest(tmp_path)
                invalid = dict(
                    plans[0],
                    schedule={"qualification": [1, 2], "main": [5, 6, 7, 8, 9]},
                )
                assert "reviewed common" in str(
                    _http(
                        url + "/preview",
                        command(view, "adopt-saved-draw", data=invalid),
                        409,
                    )
                )
                assert _digest(tmp_path) == before
            view = _execute(
                url, view, "adopt-saved-draw", "adopt-" + eid, data=plans[0]
            )
            _save(url, view)
            view = _http(url)
            if i == 0:
                assert "saved_draw_required:" + EVENTS[1] in view["transition_blockers"]
                _http(url + "/preview", command(view, "next-slot"), 409)
        view = _execute(url, view, "next-slot", "slot-1")
        first = view["state"]["receipts"][-1]["result"]["match_ids"]
        assert len(first) == 16 and {m.split(":")[0] for m in first} == set(EVENTS)
        partial = _save(url, view)
    with _restart(tmp_path) as server:
        url = _tour(server, scope)
        view = _http(url)
        assert view["saved_head_revision_id"] == partial
        assert view["state"]["receipts"][-1]["result"]["match_ids"] == first
        for n in range(2, 9):
            assert view["next_slot"]["number"] == n
            view = _execute(url, view, "next-slot", f"slot-{n}")
        _save(url, view)
        for eid in EVENTS:
            view = _execute(
                url, _http(url), "confirm-result", "confirm-" + eid, edition_id=eid
            )
            _save(url, view)
        view = _http(url)
        assert not view["transition_blockers"]
        before_transition = view["saved_head_revision_id"]
        request = _review(url, view, "transition", "transition-1")
        before = _digest(tmp_path)

        def fail(name):
            if name == "after_health_write":
                raise ValueError("Rollback after W2 health")

        with monkeypatch.context() as patch:
            patch.setattr(
                "beta_engine.application.calendar_tour_service._fault_injection_point",
                fail,
            )
            assert "Rollback after W2 health" in str(
                _http(url + "/execute", request, 409)
            )
        assert _digest(tmp_path) == before
        result = _http(url + "/execute", request, 201)
        assert _http(url + "/execute", request, 201) == result
        view = _http(url)
        assert not view["saved"] and view["state"]["week"]["week"] == 2
        final = _save(url, view)
    process = multiprocessing.get_context("spawn").Process(
        target=_resume,
        args=(tmp_path, scope, tables, final, view["tour_fingerprint"], before_transition),
    )
    process.start()
    process.join()
    assert process.exitcode == 0
    assert compute_source_tree_hash(source.root) == source.source_tree_hash


def _resume(tmp_path, scope, tables, final, fingerprint, before_transition):
    from pathlib import Path
    from tempfile import TemporaryDirectory

    # A disposable backup avoids a second population setup and prevents
    # diagnostic-sized duplicate SQLite files entering acceptance artifacts.
    with TemporaryDirectory(dir=tmp_path, prefix="native-restore-") as directory:
        restore_copy = Path(directory) / "copy.db"
        with _restart(tmp_path) as server:
            url = _tour(server, scope)
            view = _http(url)
            assert (
                view["saved"]
                and view["saved_head_revision_id"] == final
                and view["tour_fingerprint"] == fingerprint
            )
            _verify_native(server, scope, view, tables)
            _review_history(tmp_path, url, final)
            # Capture before the original test starts its full-simulation task.
            _copy_native_restore_fixture(tmp_path / "pair.db", restore_copy)
            _continue(url, view)
        _verify_native_only_restore(restore_copy, scope, before_transition, final)


def _copy_native_restore_fixture(source, destination):
    import sqlite3
    from contextlib import closing

    uri = source.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as original:
        with closing(sqlite3.connect(destination)) as copy:
            original.backup(copy)


def _verify_native_only_restore(path, scope, target_head, current_head):
    """Actual Restore across a lifecycle transition, without a standalone match.

    Uses one SQLite backup of the existing reference acceptance, not another
    population setup or season simulation. Both historic owners must remain
    immutable, and the newly owned Save must survive an independent reopen.
    """
    from beta_engine.api.deps import _new_product_entity_id, build_runtime
    from beta_engine.application.calendar_tour_service import CalendarTourService
    from beta_engine.application.run_saved_revision_restore_service import (
        RunSavedRevisionRestoreService,
    )
    from beta_engine.domain.run_packages import canonical_hash

    keys = (
        "calendar_tour_authority",
        "calendar_player_sporting_checkpoint",
        "player_lifecycle",
        "player_health_state",
    )
    database_url = "sqlite:///" + path.as_posix()

    def owned_hashes(repository, head):
        revision = repository.get_branch_saved_revision(revision_id=head)
        assert revision is not None
        assert revision.run_id == scope["run_id"]
        assert revision.branch_id == scope["branch_id"]
        content = revision.payload["content"]
        assert "calendar_standalone_match" not in content
        assert set(keys) <= set(content)
        assert repository.verify_branch_saved_revision_hash(revision_id=head)
        return revision.content_hash, {key: canonical_hash(content[key]) for key in keys}

    runtime = build_runtime(database_url=database_url)
    try:
        repository = runtime.repository
        historical = owned_hashes(repository, target_head)
        current = owned_hashes(repository, current_head)
        # Prevent a same-week fixture from accidentally weakening this regression.
        assert historical[1]["player_lifecycle"] != current[1]["player_lifecycle"]
        service = RunSavedRevisionRestoreService(repository, _new_product_entity_id)
        preview = service.preview_current_branch_restore(
            **scope, target_saved_revision_id=target_head,
        )
        assert preview.can_restore, preview.blockers
        assert preview.saved_head_revision_id == current_head
        result = service.restore_current_branch(
            **scope,
            target_saved_revision_id=target_head,
            expected_head_saved_revision_id=preview.saved_head_revision_id,
            expected_draft_version=preview.draft_version,
            expected_current_viewer_branch_id=preview.current_viewer_branch_id,
            explicit_confirmation=True,
        )
        assert result.previous_saved_head_revision_id == current_head
        assert result.target_saved_revision_id == target_head
        assert result.safety_checkpoint.saved_revision_id == current_head
        restored = result.saved_revision
        assert restored.kind == "branch_restore"
        assert restored.parent_revision_id == current_head
        restored_head = restored.revision_id
        assert restored_head not in {current_head, target_head}
        assert owned_hashes(repository, restored_head)[1] == historical[1]
    finally:
        runtime.repository._engine.dispose()

    reopened = build_runtime(database_url=database_url)
    try:
        repository = reopened.repository
        state = repository.get_branch_revision_state(branch_id=scope["branch_id"])
        assert state.saved_revision.revision_id == restored_head
        assert state.working_draft.status == "clean"
        view = CalendarTourService(repository).inspect(**scope)
        assert view["saved"] and view["sporting_saved"]
        assert view["saved_head_revision_id"] == restored_head
        assert view["state"]["week"]["week"] == 1
        assert owned_hashes(repository, restored_head)[1] == historical[1]
        assert owned_hashes(repository, target_head) == historical
        assert owned_hashes(repository, current_head) == current
    finally:
        reopened.repository._engine.dispose()


def _checked_matches(checkpoint):
    from collections import Counter

    slots = checkpoint["events"][:-1]
    assert [s["number"] for s in slots] == list(range(1, 9))
    matches = {}
    played = Counter()
    for slot in slots:
        for m in slot["accepted"]:
            mid = m["match_id"]
            result = m["result"]
            assert mid not in matches and mid == result["match_id"]
            assert result["rally_log"]["events"] and result["sets"]
            matches[mid] = result
            played.update((result["player_a_id"], result["player_b_id"]))
    assert len(matches) == 86
    week = checkpoint["events"][-1]
    advance = week["advance"]
    assert Counter(dict(advance["played_counts"])) == played
    return matches


def _check_sporting_sources(scope, view, rev, checkpoint):
    from beta_engine.infrastructure.db.player_health_state import load_saved_health
    from beta_engine.infrastructure.db.player_lifecycle_state import (
        load_saved_lifecycle,
    )

    state = view["state"]
    week = checkpoint["events"][-1]
    advance = week["advance"]
    prior, life = load_saved_lifecycle(rev.payload, **scope)
    initial, health = load_saved_health(rev.payload, **scope)
    (transition,) = state["transitions"]
    assert advance["source_lifecycle_fingerprint"] == prior.fingerprint
    assert (
        checkpoint["competition_root"]["source_health_fingerprint"]
        == initial.fingerprint
    )
    assert (
        week["lifecycle_fingerprint"]
        == state["lifecycle_fingerprint"]
        == life.fingerprint
    )
    assert (
        week["health_fingerprint"]
        == transition["health_fingerprint"]
        == health.fingerprint
    )
    assert life.week == health.week and life.week.week == 2
    players = {p["player_id"]: p for p in advance["target_players"]}
    assert len(view["players"]) == len(players) == len(life.players) == 1000
    for p in view["players"]:
        sport = players[p["player_id"]]
        assert (p["form"], p["sharpness"], p["fatigue"]) == (
            sport["current_form"],
            sport["match_sharpness"],
            sport["long_term_fatigue"],
        )
    return transition


def _checked_edition(eid, state, evidence, matches, counted):
    (event,) = [
        r["result"]["completed_editions"][eid]
        for r in state["receipts"]
        if eid in r["result"].get("completed_editions", {})
    ]
    for m in evidence["matches"]:
        actual = matches[m["match_id"]]
        assert m["rally_count"] == len(actual["rally_log"]["events"])
        assert all(
            m[key] == actual[key]
            for key in ("player_a_id", "player_b_id", "winner_player_id")
        )
    for row in evidence["results"]:
        assert counted[row["player_id"]] == {
            k: v for k, v in row.items() if k != "stage"
        }
    assert set(event["match_ids"]) == {m["match_id"] for m in evidence["matches"]}
    awards = event["prepared_awards"]
    return {
            "event_id": eid,
            "stages": awards,
            "awards": len(awards),
            "matches": len(event["match_ids"]),
            "winner": event["winner_player_id"],
            "result_fingerprint": event["fingerprint"],
    }


def _verified_results(view, matches, tables):
    state = view["state"]
    editions = []
    one, two = state["rankings"]
    counted = {
        row["player_id"]: row["counted_results"][0]
        for row in two["rows"]
        if row["counted_results"]
    }
    assert view["contributions"] == {
        pid: [dict(row, status="counted")] for pid, row in counted.items()
    }
    for eid in EVENTS:
        evidence = view["edition_evidence"][eid]
        editions.append(_checked_edition(eid, state, evidence, matches, counted))
    _verify_points(
        {
            "week_one": one,
            "official": two,
            "opening_finals_race": state["opening_finals_race"],
            "editions": editions,
        },
        tables,
        matches,
    )
    return one, two


def _verify_publications(server, scope, rankings, opening_event):
    for ordinal, ranking in enumerate(rankings):
        public = _http(
            server.base_url
            + f"/viewer/runs/{scope['run_id']}/calendar-tour?week_ordinal={ordinal}"
        )
        assert (
            public["official_ranking"] == ranking
            and len(public["public_events"]) == ordinal + int(opening_event is not None)
        )
        if opening_event is not None:
            assert public["public_events"][0] == opening_event
        assert [e["edition_id"] for e in public["editions"] if e["completed"]] == EVENTS


def _verify_native(server, scope, view, tables, *, opening_event=None):
    state = view["state"]
    repo = server.app.state.runtime.repository
    rev = repo.get_branch_saved_revision(revision_id=view["saved_head_revision_id"])
    content = rev.payload["content"]
    assert content["calendar_tour_authority"]["state"] == state
    checkpoint = content["calendar_player_sporting_checkpoint"]["state"]
    assert "calendar_standalone_match" not in content
    matches = _checked_matches(checkpoint)
    transition = _check_sporting_sources(scope, view, rev, checkpoint)
    rankings = _verified_results(view, matches, tables)
    print("Saved W2", rev.revision_id, transition["ranking_fingerprint"], flush=True)
    _verify_publications(server, scope, rankings, opening_event)


def _review_history(tmp_path, url, head):
    path = (
        url.removesuffix("/calendar-tour")
        + "/packages/fax-opening/prestart-review?expected_revision_id="
    )
    before = _digest(tmp_path)
    assert "exact clean Saved head" in _http(path + "stale", expected=409)["detail"]
    report = _http(path + head)
    assert report["saved_revision_id"] == head
    assert report == _http(path + head)
    assert _digest(tmp_path) == before
    assert len(report["editions"]) == 2
    for row, number, minimum in zip(report["editions"], (3, 4), (34, 50), strict=True):
        assert row["event_id"] == f"FAX-ACCEPT-WT-{number:03}"
        assert (row["play_week"], row["play_year_week"]) == (number - 1, number + 35)
        assert not row["covered_by_opening_plan"]
        assert row["required_publication"] is row["publication_fingerprint"] is None
        assert row["applicants"] == row["wc_nominations"] == 0
        assert row["minimum_non_wc_applicants"] == minimum and row["wc_slots"] == 2
        assert row["evidence_issues"] == [
            "announcement_missing",
            "applications_missing",
            "entry_timing_missing",
            "ranking_publication_unresolved",
            "wc_nominations_missing",
        ]
    print("Saved prestart review", report, flush=True)


def _continue(url, view):
    branch = url.removesuffix("/calendar-tour")
    timing = (
        branch
        + "/packages/calendar/calendar-2000-2001/editions/FAX-ACCEPT-WT-003/entry-timing"
    )
    assert _http(timing)["blockers"][0]["code"] == "entry_timing_missing"
    rejected = _http(
        timing + "/preview", {"timing": {"main_open": view["state"]["week"]}}, 409
    )
    assert "Entry windows must finish before Edition play" in rejected["detail"]
    blocker = "saved_draw_required:FAX-ACCEPT-WT-003"
    assert blocker in view["transition_blockers"]
    base = branch + "/authoritative-simulation/full-simulation"
    preview = _http(
        base + "/native/preview",
        {
            "schema_version": "authoritative_full_simulation_command.v2",
            "command_id": "continue-from-opening",
            "seed": 231,
            "operator_label": "Admin",
            "audit_reason": "Resume W2 on the same Saved FAX Tour",
            "target_week": {"season_index": 0, "week": 3},
        },
    )
    assert preview["start_week"] == {"season_index": 0, "week": 2}
    assert blocker in preview["initial_transition_blockers"]
    request = {
        **preview["request"],
        "execution_calendar": preview["execution_calendar"],
        "expected_start_week": preview["start_week"],
        "expected_position_fingerprint": preview["expected_position_fingerprint"],
        "expected_revision_id": preview["expected_revision_id"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
    }
    body = {"request_id": "resume-w2", "command": request}
    ack = _http(base + "/tasks", body, 202)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        status, data = _request("GET", base + "/tasks/" + ack["task_id"])
        assert status == 200
        task = data["tasks"][0]
        if (
            task["state"] in {"awaiting_operator", "failed", "target_reached"}
            and task["lease_expires_at_unix"] is None
        ):
            break
        time.sleep(0.5)
    print("W2", task["state"], task["checkpoint"], blocker, flush=True)
    assert (
        task["state"] == "awaiting_operator"
        and task["checkpoint"] == "native_transition_review_required"
    ), str(task)[:700]
    assert _http(url)["tour_fingerprint"] == view["tour_fingerprint"]
