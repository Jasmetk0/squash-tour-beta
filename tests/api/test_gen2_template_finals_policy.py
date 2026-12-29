"""Cutoff, feeder evidence and exact mixed template proposals for a two-season W52 roster."""
import pytest

from beta_engine.domain.rankings.publication_timeline import INITIAL, RankingChange, RankingTimeline
from beta_engine.domain.tournaments.award_template_period import AwardTemplatePeriod
from beta_engine.experiment_gen2.native_template_finals_review import native_mixed_template_review_input
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from beta_engine.experiment_gen2.ordinary_template_review import ReviewEdition
from tests.api.test_gen2_ordinary_template_finals_review import _case, _metadata
from tests.api.test_gen2_ordinary_template_package import EVENT
from tests.api.test_gen2_ordinary_template_ranking_periods import PROPOSAL, period, timeline
from tests.api.test_gen2_ordinary_template_review import COMPILER

pytestmark = pytest.mark.pr_critical


def _official(request, policy=INITIAL, revision=1):
    at = request.finals[-1].cutoff_week
    change = RankingChange(effective_week=at, ranking=policy)
    official = RankingTimeline(
        basis="official-publication.v1", template_id="synthetic-official", revision=revision, changes=(change,),
    )
    return request.model_copy(update={"ranking_timeline": official})


def test_finals_cutoff_requires_the_actual_policy_and_keeps_race_separate():
    request, scope, reviews = _case(distinct_versions=True)
    changed = _official(request, PROPOSAL)
    with pytest.raises(ValueError, match="FINALS_RANKING_CUTOFF_MISMATCH"):
        _metadata(changed, scope, reviews)
    fixed = (reviews[0], reviews[1].model_copy(update={"ranking": PROPOSAL}))
    old, new = _metadata(changed, scope, fixed)["templates"]
    assert old["components"]["ranking"] != new["components"]["ranking"]
    assert old["components"]["entry"] == new["components"]["entry"]


def test_timeline_revision_alone_changes_finals_evidence():
    request, scope, reviews = _case()
    before = _metadata(_official(request), scope, reviews)
    after = _metadata(_official(request, revision=2), scope, reviews)
    assert before["templates"] == after["templates"]
    assert all(a != b for a, b in zip(before["bindings"], after["bindings"], strict=True))


def test_feeder_entry_publication_is_independent_of_finals_cutoff():
    request, scope, reviews = _case(distinct_versions=True)
    request = _official(request, PROPOSAL)
    reviewed = (reviews[0], reviews[1].model_copy(update={"ranking": PROPOSAL}))

    def candidate(evidence):
        entry = timeline(period(request.calendar, 0, 60, INITIAL, evidence))
        return _metadata(request.model_copy(update={"entry_ranking": entry}), scope, reviewed)

    before, after = candidate("a"), candidate("b")
    assert before["templates"] == after["templates"]
    assert all(a != b for a, b in zip(before["bindings"], after["bindings"], strict=True))


def _dated(request, evidence):
    def window(item, digest):
        week = item.source.schedule.main[-1].week
        return AwardTemplatePeriod(
            basis="scheduled-main-end.v1", category_id="synthetic-open", first=week, last=week,
            format_fingerprint=item.components.format_template.fingerprint,
            award=item.components.award_template, evidence_fingerprint=digest * 64,
        )

    items = tuple(item.model_copy(update={"award_category_id": "synthetic-open"}) for item in request.editions)
    periods = (window(items[0], evidence), window(items[1], "c"))
    return request.model_copy(update={"editions": items, "award_periods": periods})


def test_only_the_finals_using_a_changed_award_period_is_rebound():
    request, scope, reviews = _case()
    before = _metadata(_dated(request, "a"), scope, reviews)
    after = _metadata(_dated(request, "b"), scope, reviews)
    assert before["templates"] == after["templates"]
    assert before["bindings"][0] != after["bindings"][0]
    assert before["bindings"][1] == after["bindings"][1]


def _portfolio():
    request, scope, finals = _case()
    ordinary = (ReviewEdition(id=EVENT, year=2030), ReviewEdition(id="synthetic-template-second", year=2031))
    reviews = tuple(finals[1].model_copy(update={
        "edition_id": row.id, "template_id": "synthetic-ordinary", "evidence": b"synthetic knockout",
    }) for row in ordinary)
    mixed = scope.model_copy(update={"expected_editions": (*ordinary, *scope.expected_editions)})
    return request, mixed, (*reviews, *finals)


def _mixed_metadata(request, scope, reviews):
    return native_mixed_template_review_input(
        request, compile_native_template_package(request), scope=scope, reviews=reviews, compiler=COMPILER,
    )


def test_mixed_review_binds_all_editions_by_identity_across_both_seasons():
    request, scope, reviews = _portfolio()
    document = compile_native_template_package(request)
    assert document.entities[0].source_entity_id == "synthetic-finals"
    assert len(_mixed_metadata(request, scope, reviews)["templates"]) == 2
    with pytest.raises(ValueError, match="TEMPLATE_REVIEW_VERSION_CONFLICT"):
        _mixed_metadata(_dated(request, "a"), scope, reviews)
    reviews = (reviews[0].model_copy(update={"template_version": "v2"}), *reviews[1:])
    original = _mixed_metadata(_dated(request, "a"), scope, reviews[::-1])
    changed = _mixed_metadata(_dated(request, "b"), scope, reviews)
    assert len(original["templates"]) == 3
    assert [b["edition_id"] for b in original["bindings"]] == [e.id for e in scope.expected_editions]
    assert {b["state"] for b in original["bindings"]} == {"review_candidate"}
    assert [b["edition_id"] for b, c in zip(original["bindings"], changed["bindings"], strict=True)
            if b != c] == [EVENT, "synthetic-finals"]


@pytest.mark.parametrize("error", ["roster", "ordinary", "finals", "collision", "year"])
def test_mixed_review_does_not_infer_membership_or_share_incompatible_definitions(error):
    request, scope, reviews = _portfolio()
    expected = "TEMPLATE_REVIEW_ROSTER_MISMATCH"
    if error == "roster":
        scope = scope.model_copy(update={"expected_editions": scope.expected_editions[1:]})
    elif error == "ordinary":
        reviews = reviews[1:]
    elif error == "finals":
        reviews = reviews[:-1]
    elif error == "year":
        first, *rest = scope.expected_editions
        scope = scope.model_copy(update={"expected_editions": (first.model_copy(update={"year": 2031}), *rest)})
        expected = "TEMPLATE_REVIEW_YEAR_MISMATCH"
    else:
        reviews = (reviews[0].model_copy(update={"template_id": reviews[-1].template_id}), *reviews[1:])
        expected = "TEMPLATE_REVIEW_VERSION_CONFLICT"
    with pytest.raises(ValueError, match=expected):
        _mixed_metadata(request, scope, reviews)
