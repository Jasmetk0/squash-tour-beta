from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from urllib import request

import uvicorn

from beta_engine.main import create_app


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


def test_builder_preflight_valid_template_read_only(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        payload = {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "default_msa_template_preview", "overwrite_policy": "merge_preview", "requested_by": "qa"}
        status, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", payload)
        assert status == 200
        assert body["can_build"] is False
        assert body["preflight_fingerprint"].startswith("pf_")
        assert body["reviewed_diff_id"].startswith("rd_")
        assert body["source_resolved"] is True
        diff = body["authoritative_diff_summary"]
        assert diff["status"] == "read_only_preflight"
        assert diff["can_build"] is False
        assert diff["source_resolved"] is True
        assert diff["source_slot_count"] is not None
        assert diff["source_week_count"] is not None
        assert "structural_comparison" in diff
        assert "blocking_reasons" in diff
        assert "advisory_notes" in diff
        assert diff["preflight_fingerprint"] == body["preflight_fingerprint"]
        assert diff["reviewed_diff_id"] == body["reviewed_diff_id"]
        assert body["audit_preview"]["preflight_fingerprint"] == body["preflight_fingerprint"]
        assert body["audit_preview"]["reviewed_diff_id"] == body["reviewed_diff_id"]
        assert "Event-level additions/replacements/conflicts remain planned for a future phase." in diff["placeholder"]


def test_builder_preflight_existing_calendar_requires_policy(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        call("POST", f"{server.base_url}/admin/seasons/2000%2F2001/category-points/initialize")
        build_payload = {"seed": 1, "dry_run": False, "overwrite_existing": False, "season_start_calendar_year": 2000, "season_start_year_week": 37, "include_inactive_templates": False, "max_events": None}
        call("POST", f"{server.base_url}/admin/seasons/2000%2F2001/calendar/build", build_payload)
        payload = {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "default_msa_template_preview"}
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", payload)
        assert any("overwrite/merge policy" in message for message in body["validation_errors"])
        diff = body["authoritative_diff_summary"]
        assert diff["structural_comparison"]["requires_overwrite_or_merge_policy"] is True
        assert any("overwrite/merge policy" in message for message in diff["blocking_reasons"])


def test_builder_preflight_existing_calendar_merge_preview_policy(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        call("POST", f"{server.base_url}/admin/seasons/2000%2F2001/category-points/initialize")
        build_payload = {"seed": 1, "dry_run": False, "overwrite_existing": False, "season_start_calendar_year": 2000, "season_start_year_week": 37, "include_inactive_templates": False, "max_events": None}
        call("POST", f"{server.base_url}/admin/seasons/2000%2F2001/calendar/build", build_payload)
        payload = {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "default_msa_template_preview", "overwrite_policy": "merge_preview"}
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", payload)
        assert body["can_build"] is False
        assert not any("overwrite/merge policy" in message for message in body["validation_errors"])
        assert any("Merge policy preview selected" in note for note in body["authoritative_diff_summary"]["advisory_notes"])
        assert body["authoritative_diff_summary"]["structural_comparison"]["requires_overwrite_or_merge_policy"] is False


def test_builder_preflight_existing_calendar_overwrite_preview_policy(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        call("POST", f"{server.base_url}/admin/seasons/2000%2F2001/category-points/initialize")
        build_payload = {"seed": 1, "dry_run": False, "overwrite_existing": False, "season_start_calendar_year": 2000, "season_start_year_week": 37, "include_inactive_templates": False, "max_events": None}
        call("POST", f"{server.base_url}/admin/seasons/2000%2F2001/calendar/build", build_payload)
        payload = {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "default_msa_template_preview", "overwrite_policy": "overwrite_preview"}
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", payload)
        assert body["can_build"] is False
        assert not any("overwrite/merge policy" in message for message in body["validation_errors"])
        assert any("Overwrite policy preview selected" in note for note in body["authoritative_diff_summary"]["advisory_notes"])
        assert body["authoritative_diff_summary"]["structural_comparison"]["requires_overwrite_or_merge_policy"] is False


def test_builder_preflight_unsupported_overwrite_policy(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "default_msa_template_preview", "overwrite_policy": "merge"})
        assert any("Unsupported overwrite_policy 'merge'" in message for message in body["validation_errors"])
        assert any("Unsupported overwrite_policy 'merge'" in message for message in body["authoritative_diff_summary"]["blocking_reasons"])
        assert body["can_build"] is False


def test_builder_preflight_no_calendar_missing_policy_is_allowed(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "default_msa_template_preview"})
        assert not any("overwrite/merge policy" in message for message in body["validation_errors"])


def test_builder_preflight_no_calendar_policy_preview_advisory(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        for policy in ("merge_preview", "overwrite_preview"):
            _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "default_msa_template_preview", "overwrite_policy": policy})
            assert not any("overwrite/merge policy" in message for message in body["validation_errors"])
            assert any(
                "Policy preview selected for an empty target calendar; future build would still require audit." in note
                for note in body["authoritative_diff_summary"]["advisory_notes"]
            )


def test_builder_preflight_planned_source_type(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", {"target_season_label": "2000/2001", "source_type": "blank_calendar_planned"})
        assert body["source_resolved"] is False
        diff = body["authoritative_diff_summary"]
        assert diff["source_resolved"] is False
        assert any("planned" in note.lower() for note in diff["advisory_notes"])


def test_builder_preflight_missing_template_reference(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "does_not_exist"})
        assert any("was not found" in message for message in body["validation_errors"])
        assert any("was not found" in message for message in body["authoritative_diff_summary"]["blocking_reasons"])


def test_builder_preflight_invalid_target_label(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        _, body = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", {"target_season_label": "invalid", "source_type": "season_template", "source_template_id": "default_msa_template_preview"})
        assert any("Invalid target season label" in message for message in body["validation_errors"])
        assert any("Invalid target season label" in message for message in body["authoritative_diff_summary"]["blocking_reasons"])


def test_builder_preflight_fingerprint_is_stable_and_policy_sensitive(tmp_path: Path) -> None:
    with Server(tmp_path) as server:
        payload = {"target_season_label": "2000/2001", "source_type": "season_template", "source_template_id": "default_msa_template_preview", "requested_by": "qa"}
        _, first = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", payload)
        _, second = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", payload)
        assert first["preflight_fingerprint"] == second["preflight_fingerprint"]
        assert first["reviewed_diff_id"] == second["reviewed_diff_id"]
        assert first["authoritative_diff_summary"]["preflight_fingerprint"] == first["preflight_fingerprint"]
        assert first["authoritative_diff_summary"]["reviewed_diff_id"] == first["reviewed_diff_id"]
        assert first["audit_preview"]["preflight_fingerprint"] == first["preflight_fingerprint"]
        assert first["audit_preview"]["reviewed_diff_id"] == first["reviewed_diff_id"]
        assert first["can_build"] is False

        merge_payload = {**payload, "overwrite_policy": "merge_preview"}
        _, merge = call("POST", f"{server.base_url}/admin/seasons/builder/preflight", merge_payload)
        assert merge["preflight_fingerprint"] != first["preflight_fingerprint"]
        assert merge["reviewed_diff_id"] != first["reviewed_diff_id"]
        assert merge["can_build"] is False
