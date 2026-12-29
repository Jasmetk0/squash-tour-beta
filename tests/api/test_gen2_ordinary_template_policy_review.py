"""Distinguish shared admission and ranking rules from edition-local facts."""
import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.ordinary_template_package import inspect_native_ordinary_editions
from beta_engine.experiment_gen2.ordinary_template_review import ReviewEdition, ReviewScope
from tests.api.test_gen2_initial_qualification_byes import _partial
from tests.api.test_gen2_joint_entry import _joint
from tests.api.test_gen2_live_entry_declines import EVENTS, _cluster, _plan
from tests.api.test_gen2_ordinary_template_periods import _dated
from tests.api.test_gen2_ordinary_template_review import _fixture, _metadata
from tests.api.test_gen2_ordinary_template_wc_reserves import _request
from tests.api.test_gen2_ordinary_template_wild_cards import EVENT

pytestmark = pytest.mark.pr_critical


def _review(request, roster):
    _, _, (review, _) = _fixture(1)
    scope = ReviewScope(
        id="synthetic-w52-policy", first_year=2030, last_year=2030,
        expected_editions=tuple(ReviewEdition(id=eid, year=2030) for eid in roster),
    )
    reviews = tuple(review.model_copy(update={"edition_id": eid}) for eid in roster)
    return _metadata(request, scope, reviews)


def _changed_component(first, other):
    assert first["bindings"] != other["bindings"]
    a, = first["templates"]
    b, = other["templates"]
    return {key for key, value in a["components"].items() if value != b["components"][key]}


def test_compatibility_pins_chronological_order_without_rewriting_legacy():
    request, _, _ = _fixture()
    before = inspect_native_ordinary_editions(request)
    assert before[0].selection_fingerprint == "24337c614c329de22201a94965b96feb6065d00bd4242ffd9192e0df37eec10b"
    other = request.model_copy(update={"schema_version": "synthetic_ordinary_chronological_package.v1"})
    after = inspect_native_ordinary_editions(other)
    for left, right in zip(before, after, strict=True):
        assert left.resolved_fingerprint != right.resolved_fingerprint
        assert left.selection_fingerprint != right.selection_fingerprint


def test_a_strict_field_and_an_initial_bye_field_need_separate_reviews():
    with pytest.raises(ValueError, match="TEMPLATE_REVIEW_VERSION_CONFLICT"):
        _review(_partial(_cluster({})), EVENTS)


def test_reserve_limit_is_an_entry_rule_even_when_all_candidates_are_identical():
    assert _changed_component(_review(_request(), (EVENT,)), _review(_request(limit=1), (EVENT,))) == {"entry"}


def test_joint_choice_is_a_separate_entry_rule():
    assert _changed_component(_review(_cluster({}), EVENTS), _review(_joint(), EVENTS)) == {"entry"}


def test_decline_method_is_shared_but_player_lists_are_local():
    def proposal(player):
        return _review(_cluster({eid: _plan((player,)) for eid in EVENTS}), EVENTS)

    original = proposal("athlete-a")
    assert _changed_component(_review(_cluster({}), EVENTS), original) == {"entry"}
    assert not _changed_component(original, proposal("athlete-b"))


@pytest.mark.parametrize("fixture", [_fixture, _dated])
def test_expiry_needs_a_separate_award_definition_and_keeps_the_saved_policy_digest(fixture):
    request, scope, reviews = fixture()
    item, *others = request.editions
    profile = item.profile.model_copy(update={"result_validity_weeks": 7})
    changed = request.model_copy(update={"editions": (item.model_copy(update={"profile": profile}), *others)})
    with pytest.raises(ValueError, match="TEMPLATE_REVIEW_VERSION_CONFLICT"):
        _metadata(changed, scope, reviews)
    revised = reviews[0].model_copy(update={"template_version": "v2"})
    first, unchanged = _metadata(changed, scope, (revised, *reviews[1:]))["templates"]
    assert {k for k, v in first["components"].items() if v != unchanged["components"][k]} == {"award"}
    assert first["components"]["ranking"] == canonical_hash(revised.ranking.model_dump(mode="json"))
