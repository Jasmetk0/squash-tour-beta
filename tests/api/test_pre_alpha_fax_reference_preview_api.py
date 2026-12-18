from __future__ import annotations

from pathlib import Path
import json

import pytest

from beta_engine.domain.run_packages import canonical_hash
from tests.api.fax_reference_points import configure_fax_test_points
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.fax_reference import fax_opening_plan

pytestmark = pytest.mark.pr_critical


def test_copied_fax_preview_reports_missing_points_before_creating_a_run(
    tmp_path,
) -> None:
    with ApiServer(
        database_url=f"sqlite:///{tmp_path / 'fax-80-edition-preview.db'}"
    ) as server:
        points_path = tmp_path / "category-points.json"
        server.app.state.season_category_points_registry_path = points_path
        status, body = _request(
            "POST",
            f"{server.base_url}/run-containers/pre-alpha/fax-reference/preview",
            {
                "display_name": "Copied FAX acceptance preview",
                "world_package_id": "official_fax_world",
                "season": "2000/2001",
                "seed": 200001,
                "target_pool_size": 1000,
                "best_n": 15,
                "automatic_retirement_age": 46,
            },
        )

        assert status == 200, body
        assert body["schema_version"] == "pre_alpha_fax_reference_preview.v1"
        assert body["ready_to_materialize"] is False
        assert body["incomplete_points_event_ids"] == [
            f"FAX-ACCEPT-WT-{ordinal:03d}" for ordinal in range(1, 81)
        ]
        common = ["qualification_winner", "qualification_final", "qualification_semifinal"]
        assert len(body["point_blockers"]) == 80
        assert body["point_blockers"][:2] == [
            {
                "event_id": "FAX-ACCEPT-WT-001", "category": "GOLD", "season_week": 1,
                "missing_bracket_stages": common, "invalid_bracket_stages": [],
                "additional_calendar_gaps": ["qualification_round"],
            },
            {
                "event_id": "FAX-ACCEPT-WT-002", "category": "PLATINUM", "season_week": 1,
                "missing_bracket_stages": [*common, "qualification_round"],
                "invalid_bracket_stages": [], "additional_calendar_gaps": [],
            },
        ]
        assert body["world_entity_count"] > 0
        assert body["calendar_event_count"] == 80
        assert body["world_tour_edition_count"] == 80
        assert body["lower_tour_edition_count"] == 0
        assert body["required_world_tour_edition_count"] == 80
        assert len(body["world_source_fingerprint"]) == 64
        assert len(body["calendar_source_fingerprint"]) == 64

        status, rejected = _request(
            "POST", f"{server.base_url}/run-containers/pre-alpha/fax-reference/materialize",
            {"request": body["request"], "expected_preview_fingerprint": canonical_hash(body)},
        )
        assert status == 409, rejected
        assert "complete authored ranking points" in rejected["detail"]["message"]
        assert server.app.state.runtime.repository.list_run_containers() == []
        assert not points_path.exists()


def test_gold_first_physical_main_round_is_required_before_creating_a_run(tmp_path):
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'gold-r32.db'}") as server:
        tables = configure_fax_test_points(server, tmp_path)
        url = server.base_url + "/run-containers/pre-alpha/fax-reference"
        request = {
            "display_name": "FAX physical bracket coverage",
            "world_package_id": "official_fax_world",
            "target_pool_size": 1000,
            "seed": 200001,
        }
        code, complete = _request("POST", url + "/preview", request)
        assert code == 200 and complete["ready_to_materialize"], complete
        assert complete["point_blockers"] == []

        # Gold has 24 players plus 8 BYEs in a 32-position bracket.
        gold = tables["GOLD"].copy()
        del gold["round_of_32"]
        code, edited = _request(
            "PUT", server.base_url + "/admin/seasons/2000/2001/category-points/GOLD",
            {"ranking_points_table": gold},
        )
        assert code == 200 and edited["ranking_points_table"] == gold, edited
        code, preview = _request("POST", url + "/preview", request)
        assert code == 200, preview
        assert not preview["ready_to_materialize"], preview
        assert preview["incomplete_points_event_ids"] == [
            f"FAX-ACCEPT-WT-{ordinal:03d}" for ordinal in range(1, 81, 2)
        ]
        assert len(preview["point_blockers"]) == 40
        for issue in preview["point_blockers"]:
            assert issue["category"] == "GOLD"
            assert issue["missing_bracket_stages"] == ["round_of_32"]
            assert not issue["invalid_bracket_stages"] and not issue["additional_calendar_gaps"]
        for review, reason in (
            (complete, "changed since review"),
            (preview, "complete authored ranking points"),
        ):
            code, rejected = _request("POST", url + "/materialize", {
                "request": review["request"], "expected_preview_fingerprint": canonical_hash(review),
            })
            assert code == 409 and reason in rejected["detail"]["message"], rejected
        assert server.app.state.runtime.repository.list_run_containers() == []


def test_fax_opening_plan_is_exact_and_cannot_be_substituted_after_preview(tmp_path):
    plan = fax_opening_plan()
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'opening-review.db'}") as server:
        configure_fax_test_points(server, tmp_path)
        url = server.base_url + "/run-containers/pre-alpha/fax-reference"
        request = {"display_name": "Opening review", "world_package_id": "official_fax_world"}
        code, old = _request("POST", url + "/preview", request)
        assert code == 200 and "opening_plan" not in old["request"], old
        code, planned = _request("POST", url + "/preview", {**request, "opening_plan": plan})
        assert code == 200 and planned["ready_to_materialize"], planned
        assert old["world_source_fingerprint"] == planned["world_source_fingerprint"]
        assert old["calendar_source_fingerprint"] != planned["calendar_source_fingerprint"]
        for change in (
            {"initial_ranking_publication_year_week": 37}, {"announcement_year_week": 30},
            {"edition_ids": ["FAX-ACCEPT-WT-001", "FAX-ACCEPT-WT-003"]},
            {"requires_turn_pro_before_application_or_wild_card": False},
            {"requires_historical_ranking_evidence": 1}, {"published": True},
        ):
            altered = {**request, "opening_plan": {**plan, **change}}
            code, denied = _request("POST", url + "/preview", altered)
            assert code == 409 and "exact owner-reviewed" in denied["detail"]["message"], denied
        for reviewed, replacement in ((old, planned), (planned, old)):
            code, denied = _request("POST", url + "/materialize", {
                "request": replacement["request"], "expected_preview_fingerprint": canonical_hash(reviewed),
            })
            assert code == 409 and "changed since review" in denied["detail"]["message"], denied
        assert server.app.state.runtime.repository.list_run_containers() == []


def test_provisional_reference_profile_allows_review_and_preserves_old_preview_identity(tmp_path):
    profile = Path("config/points/fax_reference_2000_2001_v1.json")
    original = profile.read_bytes()
    copy = tmp_path / "fax-provisional-points-v1.json"
    copy.write_bytes(original)
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'provisional-review.db'}") as server:
        server.app.state.season_category_points_registry_path = copy
        url = server.base_url + "/run-containers/pre-alpha/fax-reference"
        request = {
            "display_name": "FAX provisional reference v1",
            "world_package_id": "official_fax_world",
            "opening_plan": fax_opening_plan(),
        }
        code, old = _request("POST", url + "/preview", request)
        assert code == 200 and old["ready_to_materialize"], old
        assert old["point_blockers"] == [] and old["incomplete_points_event_ids"] == []
        assert old["calendar_event_count"] == 80
        assert copy.read_bytes() == original
        gold = next(row["ranking_points_table"] for row in json.loads(original)["seasons"]["2000/2001"]
                    if row["category"] == "GOLD")
        # A future operator tuning is reviewed as a new snapshot, not an
        # implicit replacement of a previously approved preview.
        code, changed = _request(
            "PUT", server.base_url + "/admin/seasons/2000/2001/category-points/GOLD",
            {"ranking_points_table": {**gold, "qualification_winner": 41}},
        )
        assert code == 200, changed
        code, new = _request("POST", url + "/preview", request)
        assert code == 200 and new["ready_to_materialize"], new
        assert new["calendar_source_fingerprint"] != old["calendar_source_fingerprint"]
        code, denied = _request("POST", url + "/materialize", {
            "request": old["request"], "expected_preview_fingerprint": canonical_hash(old),
        })
        assert code == 409 and "changed since review" in denied["detail"]["message"], denied
        assert server.app.state.runtime.repository.list_run_containers() == []
    assert profile.read_bytes() == original
