from __future__ import annotations

import copy
import json
import threading
import time
from pathlib import Path
from urllib import error, parse, request
from uuid import uuid4

import pytest
import uvicorn

from beta_engine.main import create_app


CREATE_ONLY_CONFIRMATION = "I understand this will create a new season calendar."
CREATE_ONLY_COMMAND_PATH = "/admin/seasons/builder/apply-create-only-command"


def write_templates(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "templates": [
                    {
                        "template_id": "wt_a",
                        "tour_level": "WORLD_TOUR",
                        "category": "PLATINUM",
                        "event_name": "World A",
                        "region": "EUROPE",
                        "host_country": "ENG",
                        "main_draw_size": 32,
                        "qualification_draw_size": 16,
                        "seeds_count": 8,
                        "qualifier_spots": 4,
                        "wild_cards": 2,
                        "byes": 0,
                        "lucky_loser_rules": {
                            "enabled": True,
                            "max_spots": 2,
                            "replacement_window": "pre_main_draw_round_1",
                        },
                        "point_distribution_ref": "world",
                        "prize_money": 100000,
                        "prestige": 9,
                        "event_duration_days": 6,
                        "qualification_duration_days": 2,
                        "duration_in_season_weeks": 1,
                        "active": True,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


def call(method: str, url: str, payload: dict | None = None) -> tuple[int, dict]:
    req = request.Request(
        url,
        data=None if payload is None else json.dumps(payload).encode(),
        method=method,
    )
    req.add_header("content-type", "application/json")
    try:
        with request.urlopen(req, timeout=60) as response:
            raw = response.read().decode()
            return response.status, json.loads(raw) if raw else {}
    except error.HTTPError as exc:
        body = json.loads(exc.read().decode())
        if isinstance(body.get("detail"), dict):
            return exc.code, body["detail"]
        return exc.code, body


def free_port() -> int:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class Server:
    def __init__(self, tmp_path: Path, *, audit_log_path: Path | None = None) -> None:
        self.port = free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.registry_path = tmp_path / "season_calendars.json"
        self.audit_log_path = audit_log_path or tmp_path / "season_builder_apply_create_only_audit.jsonl"
        template_path = tmp_path / "templates.json"
        write_templates(template_path)
        app = create_app(
            database_url=f"sqlite:///{tmp_path / f'api-{uuid4().hex}.db'}",
            tournament_templates_config_path=str(template_path),
            season_calendar_registry_path=str(self.registry_path),
            season_category_points_registry_path=str(tmp_path / "season_category_points.json"),
            season_builder_apply_audit_log_path=str(self.audit_log_path),
        )
        self.server = uvicorn.Server(
            uvicorn.Config(app=app, host="127.0.0.1", port=self.port, log_level="error")
        )
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                call("GET", f"{self.base_url}/health")
                return self
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def __exit__(self, exc_type, exc, tb) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=10)
        if self.thread.is_alive():
            raise RuntimeError("server did not shut down")


def build_valid_payload(server: Server, season: str = "2035/2036") -> dict:
    preflight_payload = {
        "target_season_label": season,
        "source_type": "season_template",
        "source_template_id": "default_msa_template_preview",
    }
    preflight_status, preflight = call(
        "POST", f"{server.base_url}/admin/seasons/builder/preflight", preflight_payload
    )
    assert preflight_status == 200
    dry_run_status, dry_run = call(
        "POST",
        f"{server.base_url}/admin/seasons/builder/dry-run-build",
        {
            "target_season_label": season,
            "source_type": "season_template",
            "source_template_id": "default_msa_template_preview",
            "preflight_fingerprint": preflight["preflight_fingerprint"],
            "reviewed_diff_id": preflight["reviewed_diff_id"],
            "requested_by": "qa",
            "audit_reason": "phase24b negative apply coverage",
            "explicit_confirmation": CREATE_ONLY_CONFIRMATION,
            "mutation_scope": "create_only",
        },
    )
    assert dry_run_status == 200
    dry_run_preview = dry_run["dry_run_result_preview"]
    assert dry_run_preview["candidate_events"]
    future_apply_reference_contract = dry_run_preview["future_apply_reference_contract"]
    assert future_apply_reference_contract["available"] is True
    assert future_apply_reference_contract["candidate_identity_set_referenceable"] is True
    return {
        "target_season_label": season,
        "source_type": "season_template",
        "source_template_id": "default_msa_template_preview",
        "overwrite_policy": None,
        "preflight_fingerprint": preflight["preflight_fingerprint"],
        "reviewed_diff_id": preflight["reviewed_diff_id"],
        "dry_run_result_fingerprint": dry_run_preview["dry_run_result_fingerprint"],
        "dry_run_result_id": dry_run_preview["dry_run_result_id"],
        "requested_candidate_identity_reference_id": future_apply_reference_contract["candidate_identity_reference_id"],
        "requested_candidate_identity_fingerprint": future_apply_reference_contract["candidate_identity_fingerprint"],
        "requested_candidate_identity_reference_type": future_apply_reference_contract["candidate_identity_reference_type"],
        "requested_by": "qa",
        "audit_reason": "phase24b negative apply coverage",
        "explicit_confirmation": CREATE_ONLY_CONFIRMATION,
        "mutation_scope": "create_only",
    }


def calendar_url(server: Server, season: str) -> str:
    return f"{server.base_url}/admin/seasons/{parse.quote(season, safe='')}/calendar"


def validation_url(server: Server, season: str) -> str:
    return f"{server.base_url}/admin/seasons/{parse.quote(season, safe='')}/calendar/validation"


def read_persisted_calendar(server: Server, season: str) -> dict | None:
    if not server.registry_path.exists():
        return None
    registry = json.loads(server.registry_path.read_text(encoding="utf-8"))
    return registry.get("calendars_by_season", {}).get(season)


def read_audit_records(server: Server) -> list[dict]:
    if not server.audit_log_path.exists() or server.audit_log_path.is_dir():
        return []
    return [json.loads(line) for line in server.audit_log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def records_for_audit_id(server: Server, audit_record_id: str) -> list[dict]:
    return [record for record in read_audit_records(server) if record["audit_record_id"] == audit_record_id]


def assert_audited_response(body: dict) -> None:
    assert body["audit_persisted"] is True
    assert body["audit_record_id"]
    assert body["audit_record_fingerprint"]
    assert body["audit_preview"]["audit_record_id"] == body["audit_record_id"]
    assert body["audit_preview"]["audit_record_fingerprint"] == body["audit_record_fingerprint"]


def assert_command_rejected_without_application(
    status: int,
    body: dict,
    *,
    expected_status: int | set[int] = {400, 409, 422},
) -> None:
    expected_statuses = {expected_status} if isinstance(expected_status, int) else expected_status
    assert status in expected_statuses
    if "applied" in body:
        assert body["applied"] is False
        assert body["can_mutate"] is False
        assert body["created_calendar_summary"] == {}
        assert body["created_event_preview"] == []
        assert body["created_calendar_validation_preview"] == {}


def assert_target_calendar_absent(server: Server, season: str) -> None:
    status, calendar = call("GET", calendar_url(server, season))
    assert status == 200
    assert calendar["calendar"] is None
    assert calendar["summary"]["calendar_exists"] is False

    validation_status, validation = call("GET", validation_url(server, season))
    assert validation_status == 200
    assert validation["calendar_exists"] is False
    assert validation["validation_summary"]["event_count"] == 0

    assert read_persisted_calendar(server, season) is None

    readiness_payload = build_valid_payload(server, season=season)
    readiness_status, readiness = call(
        "POST",
        f"{server.base_url}/admin/seasons/builder/apply-create-only-readiness",
        readiness_payload,
    )
    assert readiness_status == 200
    assert readiness["can_execute_apply"] is True
    assert readiness["would_create_calendar"] is True
    assert readiness["apply_gate_summary"]["target_absent_before_apply"] is True


def apply_create_only(server: Server, payload: dict) -> tuple[int, dict]:
    return call("POST", f"{server.base_url}{CREATE_ONLY_COMMAND_PATH}", payload)



def test_apply_create_only_matching_candidate_identity_fields_succeeds_and_creates_calendar(
    tmp_path: Path,
) -> None:
    season = "2034/2035"
    with Server(tmp_path) as server:
        payload = build_valid_payload(server, season=season)

        status, body = apply_create_only(server, payload)

        assert status == 200
        assert body["applied"] is True
        assert body["can_mutate"] is True
        assert body["created_calendar_summary"]["calendar_exists"] is True
        assert_audited_response(body)
        assert body["audit_persistence_status"] == "persisted_success"
        assert body["audit_storage_summary"]["backend"] == "append_only_jsonl"
        assert body["created_calendar_identity"]["requested_candidate_identity_reference_id"] == payload["requested_candidate_identity_reference_id"]
        assert body["created_calendar_identity"]["requested_candidate_identity_fingerprint"] == payload["requested_candidate_identity_fingerprint"]
        assert body["created_calendar_identity"]["requested_candidate_identity_reference_type"] == payload["requested_candidate_identity_reference_type"]
        assert body["apply_gate_summary"]["candidate_identity_fields_present"] is True
        assert body["apply_gate_summary"]["candidate_identity_reference_contract_available"] is True
        assert body["apply_gate_summary"]["candidate_identity_reference_id_matched"] is True
        assert body["apply_gate_summary"]["candidate_identity_fingerprint_matched"] is True
        assert body["apply_gate_summary"]["candidate_identity_reference_type_matched"] is True
        assert body["apply_gate_summary"]["candidate_identity_reference_matched"] is True

        persisted = read_persisted_calendar(server, season)
        assert persisted is not None
        assert len(persisted["events"]) == body["applied_event_count"]
        records = records_for_audit_id(server, body["audit_record_id"])
        assert [record["audit_stage"] for record in records] == ["pre_mutation_reserved", "succeeded"]
        success_record = records[-1]
        assert success_record["applied"] is True
        assert success_record["mutation_performed"] is True
        assert success_record["applied_event_count"] == len(persisted["events"])
        assert success_record["created_calendar_event_ids_fingerprint"]
        assert success_record["apply_gate_summary"]["service_insert_succeeded"] is True
        assert success_record["validation_errors"] == []


@pytest.mark.parametrize(
    ("field", "value", "expected_status"),
    [
        pytest.param("explicit_confirmation", "I understand.", 400, id="wrong-confirmation-phrase"),
        pytest.param("mutation_scope", "merge_preview", 400, id="wrong-mutation-scope-preview"),
        pytest.param("mutation_scope", "repair", 400, id="wrong-mutation-scope-repair"),
        pytest.param("source_type", "calendar_clone", 400, id="wrong-source-type"),
        pytest.param("source_template_id", None, 400, id="missing-source-template-id-null"),
        pytest.param("source_template_id", "", 422, id="missing-source-template-id-empty"),
        pytest.param("dry_run_result_fingerprint", "drf_stale", 400, id="stale-dry-run-fingerprint"),
        pytest.param("dry_run_result_id", "drr_stale", 400, id="stale-dry-run-id"),
        pytest.param("overwrite_policy", "merge", 400, id="merge-overwrite-policy-attempt"),
        pytest.param("overwrite_policy", "overwrite", 400, id="overwrite-policy-attempt"),
        pytest.param("requested_by", "", 400, id="missing-requested-by-empty"),
        pytest.param("requested_by", None, 422, id="missing-requested-by-null"),
        pytest.param("audit_reason", "", 400, id="missing-audit-reason-empty"),
        pytest.param("audit_reason", None, 422, id="missing-audit-reason-null"),
        pytest.param("requested_candidate_identity_reference_id", "", 400, id="blank-candidate-reference-id"),
        pytest.param("requested_candidate_identity_fingerprint", "", 400, id="blank-candidate-fingerprint"),
        pytest.param("requested_candidate_identity_reference_type", "", 400, id="blank-candidate-reference-type"),
        pytest.param("requested_candidate_identity_reference_id", "wrong_ref", 400, id="wrong-candidate-reference-id"),
        pytest.param("requested_candidate_identity_fingerprint", "wrong_fp", 400, id="wrong-candidate-fingerprint"),
        pytest.param("requested_candidate_identity_reference_type", "wrong_type", 400, id="wrong-candidate-reference-type"),
    ],
)
def test_apply_create_only_guard_rejections_do_not_create_calendar(
    tmp_path: Path,
    field: str,
    value: object,
    expected_status: int,
) -> None:
    season = "2035/2036"
    with Server(tmp_path) as server:
        payload = build_valid_payload(server, season=season)
        payload[field] = value

        status, body = apply_create_only(server, payload)

        assert_command_rejected_without_application(status, body, expected_status=expected_status)
        if expected_status != 422:
            assert_audited_response(body)
            records = records_for_audit_id(server, body["audit_record_id"])
            assert len(records) == 1
            assert records[0]["audit_stage"] == "rejected"
            assert records[0]["applied"] is False
            assert records[0]["mutation_performed"] is False
            assert records[0]["apply_gate_summary"]
            assert records[0]["validation_errors"]
            if field == "explicit_confirmation":
                assert records[0]["explicit_confirmation_valid"] is False
            if field == "mutation_scope":
                assert records[0]["apply_gate_summary"]["mutation_scope_valid"] is False
            if field.startswith("requested_candidate_identity_") and str(value).startswith("wrong"):
                assert records[0]["requested_candidate_identity_reference_id"]
                assert records[0]["expected_candidate_identity_reference_id"]
                assert records[0]["apply_gate_summary"]["candidate_identity_reference_matched"] is False
        assert_target_calendar_absent(server, season)


@pytest.mark.parametrize(
    "field",
    [
        "requested_candidate_identity_reference_id",
        "requested_candidate_identity_fingerprint",
        "requested_candidate_identity_reference_type",
    ],
)
def test_apply_create_only_missing_candidate_identity_fields_rejects_without_mutation(
    tmp_path: Path,
    field: str,
) -> None:
    season = "2035/2036"
    with Server(tmp_path) as server:
        payload = build_valid_payload(server, season=season)
        payload.pop(field)

        status, body = apply_create_only(server, payload)

        assert_command_rejected_without_application(status, body, expected_status=422)
        assert_target_calendar_absent(server, season)


@pytest.mark.parametrize(
    "field",
    [
        "requested_candidate_identity_reference_id",
        "requested_candidate_identity_fingerprint",
        "requested_candidate_identity_reference_type",
    ],
)
def test_apply_create_only_null_candidate_identity_fields_rejects_without_mutation(
    tmp_path: Path,
    field: str,
) -> None:
    season = "2035/2036"
    with Server(tmp_path) as server:
        payload = build_valid_payload(server, season=season)
        payload[field] = None

        status, body = apply_create_only(server, payload)

        assert_command_rejected_without_application(status, body, expected_status=422)
        assert_target_calendar_absent(server, season)



def test_apply_create_only_rejects_target_that_already_exists_without_modifying_it(
    tmp_path: Path,
) -> None:
    season = "2036/2037"
    with Server(tmp_path) as server:
        first_payload = build_valid_payload(server, season=season)
        first_status, first_body = apply_create_only(server, first_payload)
        assert first_status == 200
        assert first_body["applied"] is True
        first_audit_id = first_body["audit_record_id"]
        before_status, before_calendar = call("GET", calendar_url(server, season))
        assert before_status == 200
        before_persisted = read_persisted_calendar(server, season)
        assert before_persisted is not None

        second_payload = build_valid_payload(server, season=season)
        status, body = apply_create_only(server, second_payload)

        assert_command_rejected_without_application(status, body, expected_status=409)
        assert_audited_response(body)
        assert body["audit_record_id"] != first_audit_id
        conflict_records = records_for_audit_id(server, body["audit_record_id"])
        assert len(conflict_records) == 1
        assert conflict_records[0]["audit_stage"] == "rejected"
        assert conflict_records[0]["rejection_status_code"] == 409
        assert conflict_records[0]["applied"] is False
        assert conflict_records[0]["mutation_performed"] is False
        after_status, after_calendar = call("GET", calendar_url(server, season))
        assert after_status == 200
        assert after_calendar == before_calendar
        assert len(after_calendar["calendar"]["events"]) == len(before_calendar["calendar"]["events"])
        assert read_persisted_calendar(server, season) == before_persisted


def test_apply_create_only_rejects_identical_duplicate_request_after_success(
    tmp_path: Path,
) -> None:
    season = "2037/2038"
    with Server(tmp_path) as server:
        payload = build_valid_payload(server, season=season)
        first_status, first_body = apply_create_only(server, copy.deepcopy(payload))
        assert first_status == 200
        assert first_body["applied"] is True
        first_audit_id = first_body["audit_record_id"]
        before_status, before_calendar = call("GET", calendar_url(server, season))
        assert before_status == 200
        before_persisted = read_persisted_calendar(server, season)
        assert before_persisted is not None
        before_event_count = len(before_calendar["calendar"]["events"])

        status, body = apply_create_only(server, copy.deepcopy(payload))

        assert_command_rejected_without_application(status, body, expected_status=409)
        assert_audited_response(body)
        assert body["audit_record_id"] != first_audit_id
        duplicate_records = records_for_audit_id(server, body["audit_record_id"])
        assert len(duplicate_records) == 1
        assert duplicate_records[0]["audit_stage"] == "rejected"
        assert duplicate_records[0]["applied"] is False
        assert duplicate_records[0]["mutation_performed"] is False
        after_status, after_calendar = call("GET", calendar_url(server, season))
        assert after_status == 200
        assert len(after_calendar["calendar"]["events"]) == before_event_count
        assert after_calendar == before_calendar
        assert read_persisted_calendar(server, season) == before_persisted


def test_apply_create_only_audit_write_failure_fails_closed_before_mutation(
    tmp_path: Path,
) -> None:
    season = "2038/2039"
    failing_audit_path = tmp_path / "audit-as-directory.jsonl"
    failing_audit_path.mkdir()
    with Server(tmp_path, audit_log_path=failing_audit_path) as server:
        payload = build_valid_payload(server, season=season)

        status, body = apply_create_only(server, payload)

        assert status == 500
        assert body["applied"] is False
        assert body["can_mutate"] is False
        assert body["audit_persisted"] is False
        assert body["audit_persistence_status"] == "failed_closed_before_mutation"
        assert any("Audit persistence failed" in error for error in body["validation_errors"])
        assert read_persisted_calendar(server, season) is None
        calendar_status, calendar = call("GET", calendar_url(server, season))
        assert calendar_status == 200
        assert calendar["calendar"] is None
