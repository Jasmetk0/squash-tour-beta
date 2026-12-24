from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from urllib import request

import uvicorn

from beta_engine.main import create_app


MESSAGE = "Apply command contract exists, but execution is disabled in this phase."


def write_templates(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"templates": [
        {"template_id": "wt_a", "tour_level": "WORLD_TOUR", "category": "PLATINUM", "event_name": "World A", "region": "EUROPE", "host_country": "ENG", "main_draw_size": 32, "qualification_draw_size": 16, "seeds_count": 8, "qualifier_spots": 4, "wild_cards": 2, "byes": 0, "lucky_loser_rules": {"enabled": True, "max_spots": 2, "replacement_window": "pre_main_draw_round_1"}, "point_distribution_ref": "world", "prize_money": 100000, "prestige": 9, "event_duration_days": 6, "qualification_duration_days": 2, "duration_in_season_weeks": 1, "active": True}
    ]}), encoding="utf-8")


def call(method: str, url: str, payload: dict | None = None) -> tuple[int, dict]:
    req = request.Request(url, data=None if payload is None else json.dumps(payload).encode(), method=method)
    req.add_header("content-type", "application/json")
    with request.urlopen(req, timeout=60) as response:
        raw = response.read().decode()
        return response.status, json.loads(raw) if raw else {}


def free_port() -> int:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class Server:
    def __init__(self, tmp_path: Path) -> None:
        self.port = free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        template_path = tmp_path / "templates.json"
        write_templates(template_path)
        app = create_app(
            database_url=f"sqlite:///{tmp_path / 'api.db'}",
            tournament_templates_config_path=str(template_path),
            season_calendar_registry_path=str(tmp_path / "season_calendars.json"),
            season_category_points_registry_path=str(tmp_path / "season_category_points.json"),
        )
        self.server = uvicorn.Server(uvicorn.Config(app=app, host="127.0.0.1", port=self.port, log_level="error"))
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


def test_apply_command_contract_minimal_identity_request(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        payload = {
            "target_season_label": "2002/2003",
            "source_type": "season_template",
            "source_template_id": "default_msa_template_preview",
            "overwrite_policy": "merge_preview",
            "preflight_fingerprint": "pf_123",
            "reviewed_diff_id": "rd_123",
            "dry_run_result_fingerprint": "drf_123",
            "dry_run_result_id": "drr_123",
            "requested_by": "qa",
        }
        status, body = call("POST", f"{server.base_url}/admin/seasons/builder/apply-command-contract", payload)
        assert status == 200
        assert body["enabled"] is False
        assert body["can_execute"] is False
        assert body["can_mutate"] is False
        assert body["required_identity"]["all_identity_fields_present"] is True
        assert body["required_audit_metadata"]["all_audit_metadata_present"] is False
        assert "audit_reason will be required before apply execution is enabled in a future phase." in body["validation_warnings"]
        assert "explicit_confirmation will be required before apply execution is enabled in a future phase." in body["validation_warnings"]
        assert "mutation_scope will be required before apply execution is enabled in a future phase." in body["validation_warnings"]
        assert body["audit_preview"]["mutation_permitted"] is False
        assert body["audit_preview"]["audit_trail_contract_preview_available"] is True
        assert body["audit_preview"]["safety_gate_contract_preview_available"] is True
        assert body["audit_trail_contract_preview"]["status"] == "contract_preview_only"
        assert body["audit_trail_contract_preview"]["will_persist_audit"] is False
        assert body["audit_trail_contract_preview"]["audit_event_type"] == "season_builder_apply_command"
        assert set(body["audit_trail_contract_preview"]["required_identity_fields"]) >= {
            "preflight_fingerprint", "reviewed_diff_id", "dry_run_result_fingerprint", "dry_run_result_id"
        }
        assert set(body["audit_trail_contract_preview"]["required_actor_fields"]) >= {
            "requested_by", "audit_reason", "explicit_confirmation", "mutation_scope"
        }
        audit_record_shape = body["audit_trail_contract_preview"]["audit_record_shape"]
        for key in (
            "audit_id", "timestamp_utc", "action", "target_season_label", "dry_run_result_fingerprint",
            "dry_run_result_id", "explicit_confirmation_present", "result"
        ):
            assert key in audit_record_shape
        assert body["audit_trail_contract_preview"]["blocked_reason"] == "Audit trail persistence is not implemented in this phase."
        safety_gate_preview = body["safety_gate_contract_preview"]
        assert safety_gate_preview["status"] == "contract_preview_only"
        assert safety_gate_preview["will_execute_apply"] is False
        assert safety_gate_preview["will_mutate_calendar"] is False
        assert safety_gate_preview["gate_result"] == "blocked_disabled_phase"
        gate_map = {gate["gate"]: gate for gate in safety_gate_preview["required_gates"]}
        assert set(gate_map) >= {"identity", "audit_metadata", "execution_enabled", "mutation_permission", "audit_trail"}
        assert gate_map["identity"]["currently_satisfied"] is True
        assert gate_map["audit_metadata"]["currently_satisfied"] is False
        assert gate_map["execution_enabled"]["currently_satisfied"] is False
        assert gate_map["mutation_permission"]["currently_satisfied"] is False
        assert gate_map["audit_trail"]["currently_satisfied"] is False
        assert set(safety_gate_preview["future_allowed_mutation_scopes"]) >= {
            "create_only_preview", "merge_preview", "overwrite_preview", "repair_preview"
        }
        assert safety_gate_preview["blocked_reason"] == "Final apply safety gate is contract-only and disabled in this phase."
        assert body["message"] == MESSAGE


def test_apply_command_contract_missing_identity_fields(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        payload = {
            "target_season_label": "2002/2003",
            "source_type": "season_template",
            "preflight_fingerprint": "",
            "reviewed_diff_id": "",
            "dry_run_result_fingerprint": "",
            "dry_run_result_id": "",
        }
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/apply-command-contract", payload)
        assert "preflight_fingerprint is required before any future apply command." in body["validation_errors"]
        assert "reviewed_diff_id is required before any future apply command." in body["validation_errors"]
        assert "dry_run_result_fingerprint is required before any future apply command." in body["validation_errors"]
        assert "dry_run_result_id is required before any future apply command." in body["validation_errors"]
        assert body["required_identity"]["all_identity_fields_present"] is False
        safety_gate_preview = body["safety_gate_contract_preview"]
        gate_map = {gate["gate"]: gate for gate in safety_gate_preview["required_gates"]}
        assert gate_map["identity"]["currently_satisfied"] is False
        assert body["can_execute"] is False
        assert body["can_mutate"] is False


def test_apply_command_contract_full_metadata_present(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        payload = {
            "target_season_label": "2002/2003",
            "source_type": "season_template",
            "source_template_id": "default_msa_template_preview",
            "overwrite_policy": "overwrite_preview",
            "preflight_fingerprint": "pf_123",
            "reviewed_diff_id": "rd_123",
            "dry_run_result_fingerprint": "drf_123",
            "dry_run_result_id": "drr_123",
            "requested_by": "qa",
            "audit_reason": "ticket-123",
            "explicit_confirmation": "Acknowledged",
            "mutation_scope": "none",
        }
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/apply-command-contract", payload)
        assert "audit_reason will be required before apply execution is enabled in a future phase." not in body["validation_warnings"]
        assert "explicit_confirmation will be required before apply execution is enabled in a future phase." not in body["validation_warnings"]
        assert "mutation_scope will be required before apply execution is enabled in a future phase." not in body["validation_warnings"]
        assert body["required_audit_metadata"]["all_audit_metadata_present"] is True
        assert body["audit_preview"]["explicit_confirmation_present"] is True
        assert "audit_trail_contract_preview" in body
        gate_map = {gate["gate"]: gate for gate in body["safety_gate_contract_preview"]["required_gates"]}
        assert gate_map["audit_metadata"]["currently_satisfied"] is True
        assert gate_map["execution_enabled"]["currently_satisfied"] is False
        assert gate_map["mutation_permission"]["currently_satisfied"] is False
        assert gate_map["audit_trail"]["currently_satisfied"] is False
        assert body["can_execute"] is False
        assert body["can_mutate"] is False


def test_apply_command_contract_does_not_create_calendar(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        payload = {
            "target_season_label": "2035/2036",
            "source_type": "season_template",
            "preflight_fingerprint": "pf_123",
            "reviewed_diff_id": "rd_123",
            "dry_run_result_fingerprint": "drf_123",
            "dry_run_result_id": "drr_123",
        }
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/apply-command-contract", payload)
        assert body["can_mutate"] is False

        _, calendar_body = call("GET", f"{server.base_url}/admin/seasons/2035%2F2036/calendar")
        assert calendar_body["calendar"] is None
        assert calendar_body["summary"]["calendar_exists"] is False
