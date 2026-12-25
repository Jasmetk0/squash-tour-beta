"""Category-scoped effective dates on the real Run calendar, before package publication."""
import pytest

from beta_engine.domain.tournaments.award_template_period import AwardTemplatePeriod
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, inspect_native_ordinary_editions,
)
from tests.api.test_gen2_ordinary_template_review import _fixture, _metadata

pytestmark = pytest.mark.pr_critical


def _dated():
    request, scope, reviews = _fixture()
    items = tuple(item.model_copy(update={"award_category_id": "synthetic-open"}) for item in request.editions)
    first, _, _, last = items
    period = AwardTemplatePeriod(
        basis="scheduled-main-end.v1", category_id="synthetic-open",
        format_fingerprint=first.components.format_template.fingerprint,
        first=first.source.schedule.main[-1].week, last=last.source.schedule.main[-1].week,
        award=first.components.award_template, evidence_fingerprint="a" * 64,
    )
    return request.model_copy(update={"editions": items, "award_periods": (period,)}), scope, reviews


def test_chronological_order_changes_the_shared_review_contract():
    request, scope, reviews = _fixture()
    chronological = request.model_copy(update={"schema_version": "synthetic_ordinary_chronological_package.v1"})
    original = _metadata(request, scope, reviews)["templates"][0]
    updated = _metadata(chronological, scope, reviews)["templates"][0]
    assert original["components"]["entry"] != updated["components"]["entry"]
    assert original["components"]["seeding"] == updated["components"]["seeding"]


def test_multiseason_approval_scope_pins_evidence_even_for_identical_points():
    request, scope, reviews = _dated()
    original = _metadata(request, scope, reviews)
    period, = request.award_periods
    replacement = period.model_copy(update={"evidence_fingerprint": "b" * 64})
    other = request.model_copy(update={"award_periods": (replacement,)})
    updated = _metadata(other, scope, reviews)
    assert original["templates"][0]["components"]["award"] != updated["templates"][0]["components"]["award"]
    assert all(a["binding_sha256"] != b["binding_sha256"]
               for a, b in zip(original["bindings"], updated["bindings"], strict=True))
    assert compile_native_template_package(request).source_fingerprint != compile_native_template_package(other).source_fingerprint


@pytest.mark.parametrize("kind", ["category", "missing", "overlap", "format", "gap", "revision", "clock"])
def test_periods_never_pick_a_nearby_or_ambiguous_revision(kind):
    request, _, _ = _dated()
    period, = request.award_periods
    changes = {
        "category": {"category_id": "unrelated"},
        "format": {"format_fingerprint": "c" * 64},
        "gap": {"last": request.editions[-1].source.schedule.qualification[0].week},
        "revision": {"award": period.award.model_copy(update={"revision": 2})},
        "clock": {"last": period.last.model_copy(update={"calendar": _fixture(3)[0].calendar})},
    }
    altered = period.model_copy(update=changes.get(kind, {}))
    periods = {"missing": (), "overlap": (period, altered)}.get(kind, (altered,))
    with pytest.raises(ValueError, match="AWARD_PERIOD_"):
        compile_native_template_package(request.model_copy(update={"award_periods": periods}))


def test_nonmatching_category_may_have_a_different_award_at_the_same_time():
    request, _, _ = _dated()
    current, = request.award_periods
    other = current.model_copy(update={
        "category_id": "unrelated", "award": current.award.model_copy(update={"revision": 3}),
    })
    variant = request.model_copy(update={"award_periods": (other, current)})
    assert compile_native_template_package(variant).entities == compile_native_template_package(request).entities
    assert inspect_native_ordinary_editions(variant) == inspect_native_ordinary_editions(request)


def test_preflight_pins_only_the_award_period_owning_each_edition():
    request, _, _ = _dated()
    period, = request.award_periods
    _, second, third, _ = request.editions
    first = period.model_copy(update={"last": second.source.schedule.main[-1].week})
    last = period.model_copy(update={"first": third.source.schedule.main[-1].week})

    def inspect(evidence):
        changed = last.model_copy(update={"evidence_fingerprint": evidence * 64})
        return inspect_native_ordinary_editions(request.model_copy(update={"award_periods": (first, changed)}))

    before, after = inspect("b"), inspect("c")
    assert before[:2] == after[:2]
    for old, new in zip(before[2:], after[2:], strict=True):
        assert old.resolved_fingerprint == new.resolved_fingerprint is not None
        assert old.selection_fingerprint != new.selection_fingerprint
