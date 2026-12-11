from __future__ import annotations

import pytest

from tests.api.fax_reference_points import configure_fax_test_points
from tests.api.test_saved_revision_history_api import ApiServer, _request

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
        assert body["world_entity_count"] > 0
        assert body["calendar_event_count"] == 80
        assert body["world_tour_edition_count"] == 80
        assert body["lower_tour_edition_count"] == 0
        assert body["required_world_tour_edition_count"] == 80
        assert len(body["world_source_fingerprint"]) == 64
        assert len(body["calendar_source_fingerprint"]) == 64

        from beta_engine.domain.run_packages import canonical_hash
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
        assert server.app.state.runtime.repository.list_run_containers() == []
