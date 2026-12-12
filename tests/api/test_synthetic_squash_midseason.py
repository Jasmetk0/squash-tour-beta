"""Scoped partial imports and an explicit midseason change in an active professional Tour."""

from itertools import combinations

import pytest

from beta_engine.domain.run_packages import CanonicalPackageDocument
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.synthetic_squash_midseason import (
    NEW_PLAN, NEW_PLAN_ID, NEW_SERIES_ID, change_at_publication, check_entities,
    check_versions, partial_setup, play_new_plan, published_evidence,
    register_new_plan,
)
from tests.support.synthetic_squash_packages import CLOCK, POINTS, edition_request
from tests.support.synthetic_squash_season import (
    PACKAGES, historical_packages, package_confirmation, post, saved_packages,
)
from tests.support.synthetic_squash_selection import Selection, confirm_selection, preview_selection
from tests.support.synthetic_squash_updates import LABEL, award, play_spring, upgrade


ITEMS = (NEW_PLAN_ID, NEW_SERIES_ID, LABEL)
LINK = f"{NEW_PLAN_ID}->{NEW_SERIES_ID}"
SCOPES = [group for size in range(len(ITEMS) + 1) for group in combinations(ITEMS, size)]


def _check_choice(review, selected):
    impact = review.impact
    assert impact["selected"] == sorted(selected)
    assert impact["excluded"] == sorted(set(ITEMS) - set(selected))
    expected = 130 if LABEL in selected else 120
    assert impact["points_before"]["point_table"]["champion"] == 120
    assert impact["points_after"]["point_table"]["champion"] == expected
    assert not review.preview["unresolved"]
    blocked = NEW_PLAN_ID in selected and NEW_SERIES_ID not in selected
    assert impact["unresolved"] == ([LINK] if blocked else [])
    if NEW_PLAN_ID in selected:
        proposal = impact["plans"][NEW_PLAN_ID]["proposal"]
        assert proposal == (None if blocked else impact["points_after"]["point_table"])
    else:
        assert NEW_PLAN_ID not in impact["plans"]


def _compare_saved(review, state):
    impact = review.impact
    assert award(state).payload == impact["points_after"]
    labels = {f"{e.source_package_id}/{e.source_entity_id}" for e in state.entities}
    assert labels.intersection({NEW_PLAN_ID, NEW_SERIES_ID}) == set(impact["selected"]) - {LABEL}
    if NEW_PLAN_ID not in labels:
        return
    if impact["unresolved"]:
        with pytest.raises(ValueError, match="Unresolved sample_series/summer"):
            edition_request(state, CLOCK.to_metadata(), plan_key=NEW_PLAN)
    else:
        actual = edition_request(state, CLOCK.to_metadata(), plan_key=NEW_PLAN)
        assert actual["point_table"] == impact["plans"][NEW_PLAN_ID]["proposal"]


@pytest.mark.pr_critical
@pytest.mark.parametrize("selected", SCOPES)
def test_exact_scope_against_reopened_run(tmp_path, selected):
    path = tmp_path / "subset.sqlite"
    db = f"sqlite:///{path}"
    source = partial_setup()
    choice = Selection(selected)
    with ApiServer(database_url=db) as server:
        head = upgrade(server, path, "use_source")
        before = _dump(path)
        review = preview_selection(server, source, choice)
        _check_choice(review, selected)
        assert _dump(path) == before
        if selected:
            head, _ = confirm_selection(server, source, choice, review.fingerprint)
        else:
            with pytest.raises(ValueError, match="Empty selection"):
                confirm_selection(server, source, choice, review.fingerprint)
            assert _dump(path) == before
    with ApiServer(database_url=db) as reopened:
        _compare_saved(review, saved_packages(reopened, head))
    print("SAMPLE_SCOPE", selected, review.impact["unresolved"], review.fingerprint, flush=True)


def _reject_stale_selection(server, source, first, path):
    stale = package_confirmation({"document": first.preview["document"]}, first.preview, "obsolete")
    before = _dump(path)
    with pytest.raises(ValueError, match="Selection preview is stale"):
        confirm_selection(server, source, Selection((NEW_PLAN_ID,)), first.fingerprint)
    blocked = post(server.base_url + PACKAGES + "/confirm", {
        **stale, "selected_entities": [LABEL],
    }, 409)
    assert "preview is stale" in blocked["detail"]
    assert _dump(path) == before


@pytest.mark.pr_critical
def test_select_plan_then_resolve_series_and_points_separately(tmp_path):
    path = tmp_path / "scopes.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        head = upgrade(server, path, "use_source")
        original = saved_packages(server, head)
        source = partial_setup()
        plan = Selection((NEW_PLAN_ID,))
        first = preview_selection(server, source, plan)
        _, incomplete = confirm_selection(server, source, plan, first.fingerprint)
        assert award(incomplete) == award(original)
        _compare_saved(first, incomplete)
        _reject_stale_selection(server, source, first, path)
        series = Selection((NEW_SERIES_ID,))
        second = preview_selection(server, source, series)
        assert second.preview["automatically_resolvable"] == second.impact["resolved"] == [LINK]
        _, resolved = confirm_selection(server, source, series, second.fingerprint)
        data = edition_request(resolved, CLOCK.to_metadata(), plan_key=NEW_PLAN)
        assert data["point_table"] == second.impact["plans"][NEW_PLAN_ID]["proposal"]
        assert data["point_table"]["champion"] == 120
        points = Selection((LABEL,))
        third = preview_selection(server, source, points)
        assert third.preview["updates"] == [LABEL] and not third.preview["additions"]
        _, final = confirm_selection(server, source, points, third.fingerprint)
        check_entities(original, final)
        check_versions(original, final, source)
        data = edition_request(final, CLOCK.to_metadata(), plan_key=NEW_PLAN)
        assert data["point_table"] == third.impact["plans"][NEW_PLAN_ID]["proposal"]
        assert data["point_table"]["champion"] == 130


@pytest.mark.pr_critical
def test_selection_fingerprint_binds_exact_scope_and_source(tmp_path):
    path = tmp_path / "changed.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        upgrade(server, path, "use_source")
        source = partial_setup()
        before = _dump(path)
        first = preview_selection(server, source, Selection(ITEMS))
        reverse = preview_selection(server, source, Selection(tuple(reversed(ITEMS))))
        assert first.fingerprint == reverse.fingerprint
        with pytest.raises(ValueError, match="Selection preview is stale"):
            confirm_selection(server, source, Selection(ITEMS[:2]), first.fingerprint)
        altered = source.model_copy(deep=True)
        altered.children[0].entities[0].payload["point_table"]["champion"] = 131
        with pytest.raises(ValueError, match="Selection preview is stale"):
            confirm_selection(server, altered, Selection(ITEMS), first.fingerprint)
        for key in (NEW_PLAN_ID, "other/sample-summer-01"):
            with pytest.raises(ValueError, match="Unknown or duplicate"):
                preview_selection(server, source, Selection((NEW_PLAN_ID, key)))
        assert _dump(path) == before


@pytest.mark.pr_critical
@pytest.mark.parametrize(("resolution", "expected"), [("keep_run", 110), ("use_source", 130)])
def test_selection_binds_manual_decision(tmp_path, resolution, expected):
    path = tmp_path / "manual.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        upgrade(server, path, "keep_run")
        source = partial_setup()
        before = _dump(path)
        with pytest.raises(ValueError, match="Choose keep_run"):
            preview_selection(server, source, Selection(ITEMS))
        choice = Selection(ITEMS, resolution)
        other = Selection(ITEMS, "use_source" if resolution == "keep_run" else "keep_run")
        review = preview_selection(server, source, choice)
        assert review.impact["plans"][NEW_PLAN_ID]["proposal"]["champion"] == expected
        with pytest.raises(ValueError, match="Selection preview is stale"):
            confirm_selection(server, source, other, review.fingerprint)
        assert _dump(path) == before
        _, applied = confirm_selection(server, source, choice, review.fingerprint)
        assert award(applied).payload == review.impact["points_after"]


def _require_new_points_schema(source):
    table, series, calendar = source.children
    item, = table.entities
    plan, = calendar.entities
    refs = tuple(r.model_copy(update={"minimum_schema_version": 2})
                 if r == POINTS.reference else r for r in plan.references)
    updated = item.model_copy(update={"entity_schema_version": 2})
    dependent = plan.model_copy(update={"references": refs})
    return source.model_copy(update={"children": (
        table.model_copy(update={"entities": (updated,)}), series,
        calendar.model_copy(update={"entities": (dependent,)}),
    )})


@pytest.mark.pr_critical
def test_excluded_upgrade_cannot_satisfy_higher_minimum_schema(tmp_path):
    path = tmp_path / "schema.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        upgrade(server, path, "use_source")
        source = _require_new_points_schema(partial_setup())
        before = _dump(path)
        full = preview_selection(server, source, Selection(ITEMS))
        assert not full.preview["conflicts"]
        with pytest.raises(ValueError, match="wrong schema"):
            confirm_selection(server, source, Selection(ITEMS[:2]), full.fingerprint)
        assert _dump(path) == before


@pytest.mark.pr_critical
def test_transitive_missing_category_is_not_a_ready_plan(tmp_path):
    path = tmp_path / "category.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        upgrade(server, path, "use_source")
        source = partial_setup().model_dump(mode="json")
        ref = source["children"][1]["entities"][0]["references"][0]
        ref["source_entity_id"] = "missing-class"
        source = CanonicalPackageDocument.model_validate(source)
        before = _dump(path)
        review = preview_selection(server, source, Selection(ITEMS))
        report = review.impact["plans"][NEW_PLAN_ID]
        assert report["missing"] == [f"{NEW_SERIES_ID}->sample_classes/missing-class"]
        assert report["proposal"] is None
        assert _dump(path) == before


@pytest.mark.pr_critical
@pytest.mark.parametrize(("field", "value", "reason"), [
    ("entity_kind", "sample.other.v1", "Incompatible selection"),
    ("valid", False, "Invalid selected entity"),
])
def test_bad_series_does_not_block_independent_points(tmp_path, field, value, reason):
    path = tmp_path / "isolation.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        upgrade(server, path, "use_source")
        data = partial_setup().model_dump(mode="json")
        data["children"][1]["entities"][0][field] = value
        source = CanonicalPackageDocument.model_validate(data)
        before = _dump(path)
        with pytest.raises(ValueError, match=reason):
            preview_selection(server, source, Selection(ITEMS))
        points = Selection((LABEL,))
        review = preview_selection(server, source, points)
        assert _dump(path) == before
        head, saved = confirm_selection(server, source, points, review.fingerprint)
        _compare_saved(review, saved)
        repeated = preview_selection(server, source, points)
        same, unchanged = confirm_selection(server, source, points, repeated.fingerprint)
        assert same == head and unchanged.fingerprint == saved.fingerprint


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
