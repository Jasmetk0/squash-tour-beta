"""Scoped partial imports and an explicit midseason change in an active professional Tour."""

import pytest

from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.synthetic_squash_midseason import (
    NEW_PLAN, NEW_PLAN_ID, NEW_SERIES_ID, change_at_publication, check_entities,
    check_versions, confirm_and_save, partial_setup, play_new_plan, published_evidence,
    register_new_plan, review,
)
from tests.support.synthetic_squash_packages import CLOCK, edition_request
from tests.support.synthetic_squash_season import PACKAGES, historical_packages, post, saved_packages
from tests.support.synthetic_squash_updates import LABEL, award, play_spring, upgrade


@pytest.mark.pr_critical
def test_select_plan_then_resolve_series_and_points_separately(tmp_path):
    path = tmp_path / "scopes.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        head = upgrade(server, path, "use_source")
        original = saved_packages(server, head)
        source = partial_setup()
        _, first = review(server, source, "plan-only")
        _, incomplete = confirm_and_save(server, {**first, "selected_entities": [NEW_PLAN_ID]})
        assert award(incomplete) == award(original)
        with pytest.raises(ValueError, match="Unresolved sample_series/summer"):
            edition_request(incomplete, CLOCK.to_metadata(), plan_key=NEW_PLAN)
        stale = {**first, "command_id": "obsolete-selection", "selected_entities": [LABEL]}
        before = _dump(path)
        blocked = post(server.base_url + PACKAGES + "/confirm", stale, 409)
        assert "preview is stale" in blocked["detail"]
        assert _dump(path) == before
        preview, series = review(server, source, "series-only")
        assert preview["automatically_resolvable"] == [f"{NEW_PLAN_ID}->{NEW_SERIES_ID}"]
        _, resolved = confirm_and_save(server, {**series, "selected_entities": [NEW_SERIES_ID]})
        data = edition_request(resolved, CLOCK.to_metadata(), plan_key=NEW_PLAN)
        assert data["point_table"]["champion"] == 120
        preview, points = review(server, source, "points-only")
        assert preview["updates"] == [LABEL] and not preview["additions"]
        _, final = confirm_and_save(server, {**points, "selected_entities": [LABEL]})
        check_entities(original, final)
        check_versions(original, final, source)
        data = edition_request(final, CLOCK.to_metadata(), plan_key=NEW_PLAN)
        assert data["point_table"]["champion"] == 130


@pytest.mark.smoke
@pytest.mark.long_season
def test_published_results_and_registered_edition_survive_source_change(tmp_path):
    path = tmp_path / "midseason.sqlite"
    db = f"sqlite:///{path}"
    with ApiServer(database_url=db) as first:
        spring = play_spring(first, path)
        saved = change_at_publication(first, path)
    with ApiServer(database_url=db) as second:
        registered = register_new_plan(second, path, saved)
        published = play_new_plan(second, registered)
        proof = published_evidence(second, published, spring)
        assert proof["package"] == historical_packages(second, saved[0]).fingerprint
    with ApiServer(database_url=db) as third:
        assert published_evidence(third, inspect(third), spring) == proof
    print("SAMPLE_MIDSEASON_PASS", proof, flush=True)
