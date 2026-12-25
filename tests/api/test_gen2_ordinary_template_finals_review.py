"""Ranked Finals review binds exact reservations and eligible feeder versions."""
import pytest

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.experiment_gen2.native_template_finals_review import native_finals_review_input
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from beta_engine.experiment_gen2.ordinary_template_review import (
    EditionReview, ReviewEdition, ReviewException, ReviewScope,
)
from tests.api.test_gen2_ordinary_template_finals import _mixed
from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _selection, _source, binding
from tests.api.test_gen2_ordinary_template_review import COMPILER

pytestmark = pytest.mark.pr_critical


def _case(*, distinct_versions=False):
    request = _mixed(second=True)
    roster = tuple(ReviewEdition(id=f.edition_id, year=2030+i) for i, f in enumerate(request.finals))
    scope = ReviewScope(id="synthetic-ranked-finals", first_year=2030, last_year=2031, expected_editions=roster)
    venue = ReviewException(id="venue", change=b"synthetic venue review", evidence=b"venue fixture")
    reviews = tuple(EditionReview(
        edition_id=e.id, template_id="synthetic-group-playoff",
        template_version=f"v{i+1}" if distinct_versions else "v1",
        ranking=OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15),
        evidence=b"Fictional group playoff review",
        exceptions=(venue,) if i == 0 else (),
    ) for i, e in enumerate(roster))
    return request, scope, reviews


def _metadata(request, scope, reviews):
    return native_finals_review_input(
        request, compile_native_template_package(request), scope=scope, reviews=reviews, compiler=COMPILER,
    )


def _revise_feeder(request, *, points_change):
    first, *rest = request.editions
    award = first.components.award_template
    champion, *remaining = award.main_awards
    revised = award.model_copy(update={
        "revision": award.revision + 1,
        "main_awards": (champion.model_copy(update={"points": champion.points + points_change}), *remaining),
    })
    parts = first.components.model_copy(update={"award_template": revised})
    feeder = first.model_copy(update={"components": parts, "binding": binding(parts, first.source.witness)})
    return request.model_copy(update={"editions": (feeder, *rest)})


def test_one_ranked_finals_template_can_group_exact_reservations_from_two_seasons():
    request, scope, reviews = _case()
    metadata = _metadata(request, scope, reviews)
    shared, = metadata["templates"]
    assert shared["version"] == "v1"
    assert [row["edition_id"] for row in metadata["bindings"]] == [e.id for e in scope.expected_editions]
    assert [len(row["exceptions"]) for row in metadata["bindings"]] == [1, 0]
    assert len({row["binding_sha256"] for row in metadata["bindings"]}) == 2


@pytest.mark.parametrize("points_change", [0, 1], ids=("same-points-new-revision", "changed-awards"))
def test_a_feeder_revision_only_rebinds_the_finals_that_can_select_its_players(points_change):
    request, scope, reviews = _case()
    before = _metadata(request, scope, reviews)
    after = _metadata(_revise_feeder(request, points_change=points_change), scope, reviews)
    assert before["templates"] == after["templates"]
    assert before["bindings"][0] != after["bindings"][0]
    assert before["bindings"][1] == after["bindings"][1]


@pytest.mark.parametrize(("field", "value", "component"), [
    ("best_n", 1, "entry"),
    ("group_win_points", 8, "award"),
    ("validity_weeks", 2, "award"),
    ("group_best_of", 5, "format"),
])
def test_one_finals_version_cannot_claim_two_sport_policies(field, value, component):
    request, scope, reviews = _case()
    first, second = request.finals
    revised = first.model_copy(update={field: value})
    changed = request.model_copy(update={"finals": (revised, second)})
    with pytest.raises(ValueError, match="TEMPLATE_REVIEW_VERSION_CONFLICT"):
        _metadata(changed, scope, reviews)
    first, second = reviews
    revised = first.model_copy(update={"template_version": "v2"})
    before, = _metadata(request, scope, reviews)["templates"]
    new, unchanged = _metadata(changed, scope, (revised, second))["templates"]
    assert unchanged == before
    assert {k for k in before["components"] if before["components"][k] != new["components"][k]} == {component}
    assert before["components"]["ranking"] == new["components"]["ranking"]


@pytest.mark.parametrize("error", ["roster", "year", "document"])
def test_finals_proposal_requires_exact_independent_years_and_native_sources(error):
    request, scope, reviews = _case()
    doc = compile_native_template_package(request)
    a, b = scope.expected_editions
    if error == "roster":
        scope = scope.model_copy(update={"expected_editions": (a,)})
        expected = "TEMPLATE_REVIEW_ROSTER_MISMATCH"
    elif error == "year":
        scope = scope.model_copy(update={"expected_editions": (a.model_copy(update={"year": b.year}), b)})
        expected = "TEMPLATE_REVIEW_YEAR_MISMATCH"
    else:
        request = _revise_feeder(request, points_change=1)
        expected = "NATIVE_TEMPLATE_PACKAGE_MISMATCH"
    with pytest.raises(ValueError, match=expected):
        native_finals_review_input(request, doc, scope=scope, reviews=reviews, compiler=COMPILER)


def _with_ordinary_edition(request, *, name, season, week):
    extra = _selection(_source(CLOCK, SMALL, event=name, season=season, week=week))
    editions = tuple(sorted((*request.editions, extra), key=lambda item: item.source.edition_id))
    return request.model_copy(update={"editions": editions})


def test_editions_finishing_after_cutoff_are_outside_the_finals_review():
    request, scope, reviews = _case()
    extended = _with_ordinary_edition(request, name="synthetic-after-finals", season=1, week=17)
    assert _metadata(extended, scope, reviews) == _metadata(request, scope, reviews)


def test_race_only_feeder_is_bound_even_without_a_direct_entry_place():
    request, scope, reviews = _case(distinct_versions=True)
    first, second = request.finals
    moved = RunWeekPosition(calendar=CLOCK, season_index=0, week=18)
    amended = request.model_copy(update={
        "finals": (first.model_copy(update={"week": moved, "cutoff_week": moved}), second),
    })
    extended = _with_ordinary_edition(amended, name="synthetic-race-only", season=0, week=13)
    assert extended.editions[0].source.edition_id == "synthetic-race-only"
    assert "synthetic-race-only" not in first.direct_entry_event_ids
    before = _metadata(extended, scope, reviews)
    after = _metadata(_revise_feeder(extended, points_change=0), scope, reviews)
    assert before["templates"] == after["templates"]
    assert before["bindings"][0] != after["bindings"][0]
    assert before["bindings"][1] == after["bindings"][1]
