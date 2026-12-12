from __future__ import annotations

import json
import socket
import threading
import time
from typing import Self
from urllib import error, parse, request

import uvicorn
import pytest
from sqlalchemy import event, text

from beta_engine.main import create_app


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.bind(("127.0.0.1", 0))
        return int(server_socket.getsockname()[1])


class ApiServer:
    def __init__(self, *, database_url: str) -> None:
        self.port = _free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.app = create_app(database_url=database_url)
        self.server = uvicorn.Server(
            uvicorn.Config(
                app=self.app,
                host="127.0.0.1",
                port=self.port,
                log_level="error",
            )
        )
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self) -> Self:
        self.thread.start()
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                _request("GET", f"{self.base_url}/health")
                return self
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=10)


def _request(
    method: str,
    url: str,
    payload: dict[str, object] | None = None,
) -> tuple[int, dict[str, object]]:
    body = None if payload is None else json.dumps(payload).encode()
    http_request = request.Request(url, data=body, method=method)
    http_request.add_header("content-type", "application/json")
    try:
        # The real full-season HTTP acceptance can legitimately spend more than one
        # minute inside a single synchronous orchestration request on slower CI
        # runners. Keep the transport timeout above that bounded production flow.
        with request.urlopen(http_request, timeout=120) as response:
            raw = response.read().decode()
            return response.status, (json.loads(raw) if raw else {})
    except error.HTTPError as exc:
        raw = exc.read().decode()
        return int(exc.code), (json.loads(raw) if raw else {})


def _create_run(server: ApiServer, *, display_name: str) -> tuple[str, str, str]:
    status_code, run = _request(
        "POST",
        f"{server.base_url}/run-containers",
        {"display_name": display_name},
    )
    assert status_code == 201
    run_id = str(run["run_id"])
    branch_id = str(run["viewer_branch_id"])
    status_code, branch_index = _request(
        "GET",
        f"{server.base_url}/run-branches?{parse.urlencode({'run_id': run_id})}",
    )
    assert status_code == 200
    revision_id = str(branch_index["run_branches"][0]["saved_head_revision_id"])
    return run_id, branch_id, revision_id


@pytest.mark.pr_critical
def test_saved_revision_history_api_supports_historical_branching(tmp_path) -> None:
    database_url = f"sqlite:///{tmp_path / 'revision-history-api.db'}"
    with ApiServer(database_url=database_url) as server:
        run_id, initial_branch_id, initial_revision_id = _create_run(
            server,
            display_name="API Revision History",
        )
        status_code, fork = _request(
            "POST",
            f"{server.base_url}/run-containers/{run_id}/branches",
            {
                "source_branch_id": initial_branch_id,
                "source_saved_revision_id": initial_revision_id,
            },
        )
        assert status_code == 201
        fork_id = str(fork["branch_id"])
        draft_url = (
            f"{server.base_url}/run-containers/{run_id}/branches/"
            f"{fork_id}/working-draft"
        )
        status_code, staged = _request(
            "PUT",
            f"{draft_url}/viewer-branch",
            {"viewer_branch_id": fork_id, "expected_draft_version": 0},
        )
        assert status_code == 200
        status_code, saved = _request(
            "POST",
            f"{draft_url}/save",
            {"expected_draft_version": staged["draft_version"]},
        )
        assert status_code == 201
        saved_revision_id = str(saved["saved_revision"]["revision_id"])

        history_url = (
            f"{server.base_url}/run-containers/{run_id}/branches/"
            f"{fork_id}/saved-revisions"
        )
        status_code, history = _request("GET", history_url)
        assert status_code == 200
        assert history["run_id"] == run_id
        assert history["branch_id"] == fork_id
        assert history["saved_head_revision_id"] == saved_revision_id
        assert [item["revision_id"] for item in history["saved_revisions"]] == [
            initial_revision_id,
            saved_revision_id,
        ]
        assert [item["is_shared_revision"] for item in history["saved_revisions"]] == [
            True,
            False,
        ]
        assert [item["is_branch_head"] for item in history["saved_revisions"]] == [
            False,
            True,
        ]

        status_code, newest_page = _request(
            "GET",
            history_url + "?limit=1",
        )
        assert status_code == 200
        assert newest_page["total_count"] == 2
        assert newest_page["has_more_older"] is True
        assert newest_page["next_before_sequence"] == 2
        assert [item["revision_id"] for item in newest_page["saved_revisions"]] == [
            saved_revision_id,
        ]

        status_code, older_page = _request(
            "GET",
            history_url + "?limit=1&before_sequence=2",
        )
        assert status_code == 200
        assert older_page["total_count"] == 2
        assert older_page["has_more_older"] is False
        assert older_page["next_before_sequence"] is None
        assert [item["revision_id"] for item in older_page["saved_revisions"]] == [
            initial_revision_id,
        ]

        status_code, comparison = _request(
            "GET",
            history_url
            + "/compare?"
            + parse.urlencode(
                {
                    "from_revision_id": initial_revision_id,
                    "to_revision_id": saved_revision_id,
                }
            ),
        )
        assert status_code == 200
        assert comparison["run_id"] == run_id
        assert comparison["branch_id"] == fork_id
        assert comparison["from_revision"]["revision_id"] == initial_revision_id
        assert comparison["to_revision"]["revision_id"] == saved_revision_id
        assert comparison["branch_changes"] == {
            "branch_id": {"before": initial_branch_id, "after": fork_id},
            "display_name": {"before": "Timeline 1", "after": fork["display_name"]},
            "forked_from_branch_id": {"before": None, "after": initial_branch_id},
            "forked_from_saved_revision_id": {"before": None, "after": initial_revision_id},
        }
        assert "viewer_branch_id" in comparison["run_changes"]
        # Save captures the currently supported empty authority components too.
        assert {item["component_key"] for item in comparison["components"]} == {
            "application_validation_slots", "definitive_wild_card_assignments",
            "player_tour_entry_triggers", "run_entry_decision_slots",
            "tournament_application_submissions",
        }
        assert all(item["status"] == "added" and item["before_fingerprint"] is None
                   and item["after_fingerprint"] for item in comparison["components"])

        status_code, detail = _request(
            "GET",
            f"{history_url}/{initial_revision_id}",
        )
        assert status_code == 200
        assert detail["revision_id"] == initial_revision_id
        assert detail["revision_branch_id"] == initial_branch_id
        assert detail["branch_id"] == fork_id
        assert detail["is_shared_revision"] is True
        assert detail["payload"]["branch"]["branch_id"] == initial_branch_id

        status_code, historical_fork = _request(
            "POST",
            f"{server.base_url}/run-containers/{run_id}/branches",
            {
                "source_branch_id": fork_id,
                "source_saved_revision_id": detail["revision_id"],
            },
        )
        assert status_code == 201
        assert historical_fork["saved_head_revision_id"] == initial_revision_id
        assert historical_fork["forked_from_branch_id"] == fork_id


@pytest.mark.pr_critical
def test_saved_revision_history_api_is_scoped_and_fail_closed(tmp_path) -> None:
    database_url = f"sqlite:///{tmp_path / 'revision-history-api-errors.db'}"
    with ApiServer(database_url=database_url) as server:
        run_id, branch_id, revision_id = _create_run(
            server,
            display_name="Scoped History",
        )
        _, _, other_revision_id = _create_run(
            server,
            display_name="Other Scoped History",
        )
        history_url = (
            f"{server.base_url}/run-containers/{run_id}/branches/"
            f"{branch_id}/saved-revisions"
        )

        status_code, missing = _request(
            "GET",
            f"{history_url}/{other_revision_id}",
        )
        assert status_code == 404
        assert missing["detail"]["code"] == "saved_revision_history_not_found"

        status_code, missing_branch = _request(
            "GET",
            f"{server.base_url}/run-containers/{run_id}/branches/"
            "missing-branch/saved-revisions",
        )
        assert status_code == 404
        assert missing_branch["detail"]["code"] == "saved_revision_history_not_found"

        repository = server.app.state.runtime.repository
        with repository._engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE branch_saved_revisions "
                    "SET change_summary_json = :change_summary_json "
                    "WHERE revision_id = :revision_id"
                ),
                {
                    "change_summary_json": '{"tampered":true}',
                    "revision_id": revision_id,
                },
            )

        status_code, corrupt = _request("GET", history_url)
        assert status_code == 409
        assert corrupt["detail"]["code"] == "saved_revision_history_conflict"


@pytest.mark.pr_critical
def test_saved_revision_restore_api_requires_confirmation_and_returns_checkpoint(
    tmp_path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'revision-restore-api.db'}"
    with ApiServer(database_url=database_url) as server:
        run_id, branch_id, initial_revision_id = _create_run(
            server,
            display_name="API Revision Restore",
        )
        status_code, fork = _request(
            "POST",
            f"{server.base_url}/run-containers/{run_id}/branches",
            {
                "source_branch_id": branch_id,
                "source_saved_revision_id": initial_revision_id,
            },
        )
        assert status_code == 201
        fork_id = str(fork["branch_id"])
        draft_url = (
            f"{server.base_url}/run-containers/{run_id}/branches/"
            f"{branch_id}/working-draft"
        )
        status_code, staged = _request(
            "PUT",
            f"{draft_url}/viewer-branch",
            {"viewer_branch_id": fork_id, "expected_draft_version": 0},
        )
        assert status_code == 200
        status_code, saved = _request(
            "POST",
            f"{draft_url}/save",
            {"expected_draft_version": staged["draft_version"]},
        )
        assert status_code == 201
        saved_revision_id = str(saved["saved_revision"]["revision_id"])
        restore_url = (
            f"{server.base_url}/run-containers/{run_id}/branches/{branch_id}/"
            f"saved-revisions/{initial_revision_id}/restore"
        )
        restore_request = {
            "expected_head_saved_revision_id": saved_revision_id,
            "expected_draft_version": saved["working_draft"]["draft_version"],
            "expected_current_viewer_branch_id": fork_id,
            "explicit_confirmation": False,
        }

        status_code, preflight = _request(
            "GET",
            restore_url + "-preflight",
        )
        assert status_code == 200
        assert preflight == {
            "run_id": run_id,
            "branch_id": branch_id,
            "target_saved_revision_id": initial_revision_id,
            "saved_head_revision_id": saved_revision_id,
            "draft_version": saved["working_draft"]["draft_version"],
            "current_viewer_branch_id": fork_id,
            "target_viewer_branch_id": branch_id,
            "can_restore": True,
            "blockers": [],
        }

        status_code, unconfirmed = _request("POST", restore_url, restore_request)
        assert status_code == 409
        assert (
            unconfirmed["detail"]["code"]
            == "saved_revision_restore_conflict"
        )

        restore_request["explicit_confirmation"] = True
        status_code, restored = _request("POST", restore_url, restore_request)
        assert status_code == 201
        assert restored["previous_saved_head_revision_id"] == saved_revision_id
        assert restored["target_saved_revision_id"] == initial_revision_id
        assert restored["previous_viewer_branch_id"] == fork_id
        assert restored["viewer_branch_id"] == branch_id
        assert restored["saved_revision"]["kind"] == "branch_restore"
        assert restored["saved_revision"]["parent_revision_id"] == saved_revision_id
        assert restored["safety_checkpoint"]["kind"] == (
            "pre_restore_saved_revision"
        )
        assert (
            restored["safety_checkpoint"]["saved_revision_id"]
            == saved_revision_id
        )
        assert (
            restored["safety_checkpoint"]["restore_saved_revision_id"]
            == restored["saved_revision"]["revision_id"]
        )
        assert restored["working_draft"]["status"] == "clean"
        assert (
            restored["working_draft"]["base_saved_revision_id"]
            == restored["saved_revision"]["revision_id"]
        )

        recovery_activity_url = (
            f"{server.base_url}/run-containers/{run_id}/branches/{branch_id}/"
            "saved-revision-recovery-activity"
        )
        status_code, recovery_activity = _request("GET", recovery_activity_url)
        assert status_code == 200
        assert recovery_activity["run_id"] == run_id
        assert recovery_activity["branch_id"] == branch_id
        assert (
            recovery_activity["saved_head_revision_id"]
            == restored["saved_revision"]["revision_id"]
        )
        assert len(recovery_activity["safety_checkpoints"]) == 1
        recovery_checkpoint = recovery_activity["safety_checkpoints"][0]
        assert recovery_checkpoint["run_id"] == run_id
        assert recovery_checkpoint["branch_id"] == branch_id
        assert recovery_checkpoint["checkpoint_id"] == (
            restored["safety_checkpoint"]["checkpoint_id"]
        )
        assert recovery_checkpoint["saved_revision_id"] == saved_revision_id
        assert [event["event_kind"] for event in recovery_activity["audit_events"]] == [
            "saved_revision_created",
            "branch_restored",
        ]
        assert recovery_activity["audit_events"][-1]["payload"]["checkpoint_id"] == (
            recovery_checkpoint["checkpoint_id"]
        )

        history_url = (
            f"{server.base_url}/run-containers/{run_id}/branches/"
            f"{branch_id}/saved-revisions"
        )
        status_code, history = _request("GET", history_url)
        assert status_code == 200
        assert [item["revision_id"] for item in history["saved_revisions"]] == [
            initial_revision_id,
            saved_revision_id,
            restored["saved_revision"]["revision_id"],
        ]

        stale_request = dict(restore_request)
        stale_request["explicit_confirmation"] = True
        status_code, stale = _request("POST", restore_url, stale_request)
        assert status_code == 409
        assert (
            stale["detail"]["code"]
            == "saved_revision_restore_version_conflict"
        )


@pytest.mark.pr_critical
def test_saved_revision_recovery_activity_api_is_scoped_and_fail_closed(
    tmp_path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'recovery-activity-api-errors.db'}"
    with ApiServer(database_url=database_url) as server:
        run_id, branch_id, _ = _create_run(
            server,
            display_name="Scoped Recovery Activity",
        )
        activity_url = (
            f"{server.base_url}/run-containers/{run_id}/branches/{branch_id}/"
            "saved-revision-recovery-activity"
        )

        status_code, activity = _request("GET", activity_url)
        assert status_code == 200
        assert activity["safety_checkpoints"] == []
        assert activity["audit_events"] == []

        status_code, missing = _request(
            "GET",
            f"{server.base_url}/run-containers/{run_id}/branches/missing-branch/"
            "saved-revision-recovery-activity",
        )
        assert status_code == 404
        assert missing["detail"]["code"] == (
            "saved_revision_recovery_activity_not_found"
        )

        repository = server.app.state.runtime.repository
        with repository._engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE branch_saved_revisions "
                    "SET change_summary_json = :change_summary_json "
                    "WHERE revision_id = :revision_id"
                ),
                {
                    "change_summary_json": '{"tampered":true}',
                    "revision_id": activity["saved_head_revision_id"],
                },
            )

        status_code, corrupt = _request("GET", activity_url)
        assert status_code == 409
        assert corrupt["detail"]["code"] == (
            "saved_revision_recovery_activity_conflict"
        )


def test_saved_revision_restore_api_rejects_uncaptured_ranking(tmp_path) -> None:
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'restore-ranking-api.db'}") as server:
        run_id, branch_id, initial_id = _create_run(server, display_name="Ranking restore guard")
        root = f"{server.base_url}/run-containers/{run_id}"
        status, fork = _request("POST", f"{root}/branches", {
            "source_branch_id": branch_id, "source_saved_revision_id": initial_id,
        })
        assert status == 201
        draft_url = f"{root}/branches/{branch_id}/working-draft"
        status, staged = _request("PUT", f"{draft_url}/viewer-branch", {
            "viewer_branch_id": fork["branch_id"], "expected_draft_version": 0,
        })
        assert status == 200
        status, saved = _request("POST", f"{draft_url}/save", {
            "expected_draft_version": staged["draft_version"],
        })
        assert status == 201
        with server.app.state.runtime.repository._engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO official_ranking_candidates "
                "(run_id, branch_id, week_ordinal, fingerprint, payload_json) "
                "VALUES (:run_id, :branch_id, 0, :fingerprint, :payload)"
            ), dict(run_id=run_id, branch_id=branch_id, fingerprint="0" * 64, payload="broken"))
        history_url = f"{root}/branches/{branch_id}/saved-revisions"
        status, preflight = _request(
            "GET",
            f"{history_url}/{initial_id}/restore-preflight",
        )
        assert status == 200
        assert preflight["can_restore"] is False
        assert any(
            blocker["code"] == "uncaptured_live_state"
            and "ranking preparation state" in blocker["message"]
            for blocker in preflight["blockers"]
        )

        before = _request("GET", history_url)
        draft_before = _request("GET", draft_url)
        status, result = _request("POST", f"{history_url}/{initial_id}/restore", {
            "expected_head_saved_revision_id": saved["saved_revision"]["revision_id"],
            "expected_draft_version": saved["working_draft"]["draft_version"],
            "expected_current_viewer_branch_id": fork["branch_id"],
            "explicit_confirmation": True,
        })
        assert status == 409
        assert result["detail"]["code"] == "saved_revision_restore_unsupported"
        assert "ranking preparation" in result["detail"]["message"]
        assert _request("GET", history_url) == before
        assert _request("GET", draft_url) == draft_before


def test_saved_revision_restore_api_restores_captured_ranking_to_empty(tmp_path) -> None:
    from beta_engine.application.ranking_bootstrap_command import RankingBootstrapCommand
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.infrastructure.db.ranking_week_command import RankingWeekCommandRunner
    from beta_engine.infrastructure.db.ranking_revision_state import capture_ranking_revision_state

    with ApiServer(database_url=f"sqlite:///{tmp_path / 'restore-captured-ranking-api.db'}") as server:
        run_id, branch_id, initial_id = _create_run(server, display_name="Captured ranking recovery")
        root = f"{server.base_url}/run-containers/{run_id}"
        status, fork = _request("POST", f"{root}/branches", {
            "source_branch_id": branch_id, "source_saved_revision_id": initial_id,
        })
        assert status == 201
        repo = server.app.state.runtime.repository
        RankingWeekCommandRunner(repo._session_factory).execute(RankingBootstrapCommand(
            command_id="bootstrap", run_id=run_id, branch_id=branch_id,
            policy=OfficialRankingPolicy(policy_id="policy"), players=(), discipline="none",
        ))
        draft_url = f"{root}/branches/{branch_id}/working-draft"
        status, staged = _request("PUT", f"{draft_url}/viewer-branch", {
            "viewer_branch_id": fork["branch_id"], "expected_draft_version": 0,
        })
        assert status == 200
        status, saved = _request("POST", f"{draft_url}/save", {"expected_draft_version": staged["draft_version"]})
        assert status == 201
        status, restored = _request("POST", f"{root}/branches/{branch_id}/saved-revisions/{initial_id}/restore", {
            "expected_head_saved_revision_id": saved["saved_revision"]["revision_id"],
            "expected_draft_version": saved["working_draft"]["draft_version"],
            "expected_current_viewer_branch_id": fork["branch_id"], "explicit_confirmation": True,
        })
        assert status == 201
        assert restored["viewer_branch_id"] == branch_id
        assert restored["safety_checkpoint"]["saved_revision_id"] == saved["saved_revision"]["revision_id"]
        with repo._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            ranking = capture_ranking_revision_state(session, run_id=run_id, branch_id=branch_id)
            assert ranking.entries == () and ranking.sources == ()


def test_independent_ranking_save_api(tmp_path) -> None:
    from beta_engine.application.ranking_bootstrap_command import RankingBootstrapCommand
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.infrastructure.db.ranking_week_command import RankingWeekCommandRunner
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'independent-ranking-api.db'}") as server:
        run_id, branch_id, initial_id = _create_run(server, display_name='Independent ranking Save')
        repo = server.app.state.runtime.repository
        RankingWeekCommandRunner(repo._session_factory).execute(RankingBootstrapCommand(
            command_id='bootstrap', run_id=run_id, branch_id=branch_id,
            policy=OfficialRankingPolicy(policy_id='policy'), players=(), discipline='none',
        ))
        root = f'{server.base_url}/admin/runs/{run_id}/branches/{branch_id}/ranking-candidates'
        status, preview = _request('GET', f'{root}/save/preview')
        assert status == 200 and preview['can_save']
        body = dict(expected_draft_version=preview['draft_version'], expected_ranking_fingerprint=preview['ranking_fingerprint'])
        status, result = _request('POST', f'{root}/save', body)
        assert status == 201
        assert result['saved_revision']['kind'] == 'ranking_preparation'
        assert result['saved_revision']['parent_revision_id'] == initial_id
        assert repo.get_run_container(run_id=run_id).viewer_branch_id == branch_id
        assert _request('POST', f'{root}/save', body)[0] == 409
        assert _request('GET', f'{root}/save/preview')[1]['can_save'] is False


@pytest.mark.pr_critical
def test_saved_history_copy_discovery_is_snapshot_bound_and_once_per_read(tmp_path) -> None:
    from beta_engine.domain.run_revisions import ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
    from beta_engine.infrastructure.db import BranchRevisionStateConflictError
    from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
    from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope

    with ApiServer(database_url=f"sqlite:///{tmp_path / 'history-copy-discovery.db'}") as server:
        run_id, branch_id, initial_id = _create_run(server, display_name="History discovery")
        root = f"{server.base_url}/run-containers/{run_id}/branches"
        status, fork = _request("POST", root, {
            "source_branch_id": branch_id, "source_saved_revision_id": initial_id,
        })
        assert status == 201
        draft_url = f"{root}/{branch_id}/working-draft"
        draft_version = 0
        revision_ids = [initial_id]
        for viewer in (fork["branch_id"], branch_id, fork["branch_id"]):
            status, staged = _request("PUT", f"{draft_url}/viewer-branch", {
                "viewer_branch_id": viewer, "expected_draft_version": draft_version,
            })
            assert status == 200
            status, saved = _request("POST", f"{draft_url}/save", {
                "expected_draft_version": staged["draft_version"],
            })
            assert status == 201
            draft_version = saved["working_draft"]["draft_version"]
            revision_ids.append(saved["saved_revision"]["revision_id"])

        repository = server.app.state.runtime.repository
        discoveries = []

        def observe_discovery(connection, cursor, statement, parameters, context, executemany):
            values = parameters.values() if isinstance(parameters, dict) else parameters
            if (
                statement.lstrip().upper().startswith("SELECT")
                and "branch_saved_revisions.payload_schema_version" in statement
                and ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION in values
            ):
                discoveries.append(statement)

        event.listen(repository._engine, "before_cursor_execute", observe_discovery)
        try:
            status, history = _request("GET", f"{root}/{branch_id}/saved-revisions")
            assert status == 200
            assert [row["revision_id"] for row in history["saved_revisions"]] == revision_ids
            assert len(discoveries) == 1

            discoveries.clear()
            assert len(repository.list_branch_saved_revisions(branch_id=branch_id)) == 4
            assert len(discoveries) == 1

            discoveries.clear()
            with repository._session_factory() as session, native_read_proof_scope():
                session.execute(text("BEGIN IMMEDIATE"))
                session.execute(text("SAVEPOINT copy_origin_probe"))
                initial = session.get(BranchSavedRevisionModel, initial_id)
                for _ in range(2):
                    repository._validated_saved_revision_in_session(session=session, model=initial)
                assert len(discoveries) == 1

                # Change another row while this ordinary row and its hash proof
                # stay warm. A cached absence must not hide a new broken origin.
                session.execute(text(
                    "UPDATE branch_saved_revisions SET payload_schema_version = :schema "
                    "WHERE revision_id = :revision_id"
                ), {
                    "schema": ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                    "revision_id": revision_ids[-1],
                })
                with pytest.raises(BranchRevisionStateConflictError):
                    repository._validated_saved_revision_in_session(session=session, model=initial)
                assert len(discoveries) == 2

                # SQLite total_changes does not change on ROLLBACK TO. The
                # existing snapshot generation guard must discard presence too.
                session.execute(text("ROLLBACK TO copy_origin_probe"))
                repository._validated_saved_revision_in_session(session=session, model=initial)
                assert len(discoveries) == 3
        finally:
            event.remove(repository._engine, "before_cursor_execute", observe_discovery)
