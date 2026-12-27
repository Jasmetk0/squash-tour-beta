"""Synthetic Entry policy periods do not install new rules in a sporting root."""
import json

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_ranking_template import EntryRankingPeriod, EntryRankingTemplate
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, inspect_native_ordinary_editions, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _play_template_career, _request, _selection, _source,
)
from tests.api.test_gen2_ordinary_template_review import _fixture, _metadata
from tests.api.test_gen2_ordinary_template_seasons import _pair

pytestmark = pytest.mark.pr_critical
LIVE = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
PROPOSAL = OfficialRankingPolicy(policy_id="synthetic-alternate", best_n=7)


def period(clock, first, last, policy, evidence="a"):
    return EntryRankingPeriod(
        first=entry_position(clock, first), last=entry_position(clock, last),
        policy=policy, evidence_fingerprint=evidence * 64,
    )


def timeline(*periods):
    return EntryRankingTemplate(
        basis="entry-publication.v1", template_id="synthetic-reference", revision=1, periods=periods,
    )


def _with(request, *periods):
    return request.model_copy(update={"entry_ranking": timeline(*periods)})


@pytest.mark.parametrize("clock", [CLOCK, RunCalendar(61, 37, 2000, 3)])
def test_exact_boundaries_and_no_forward_or_backward_fill(clock):
    n = clock.weeks_per_year
    model = timeline(period(clock, -8, -1, PROPOSAL), period(clock, 0, n-1, LIVE), period(clock, n, n, PROPOSAL))
    restored = EntryRankingTemplate.model_validate_json(model.model_dump_json())
    for i, policy in ((-1, PROPOSAL), (0, LIVE), (n-1, LIVE), (n, PROPOSAL)):
        assert restored.require_publication(entry_position(clock, i), policy).policy == policy
    for i in (-9, n+1):
        with pytest.raises(ValueError, match="PERIOD_MISSING"):
            restored.at_publication(entry_position(clock, i))
    with pytest.raises(ValueError, match="PUBLICATION_MISMATCH"):
        restored.require_publication(entry_position(clock, -1), LIVE)


def test_periods_are_ordered_nonoverlapping_and_unambiguous():
    base = period(CLOCK, 1, 4, LIVE)
    foreign = period(RunCalendar.fax_default(), 5, 6, LIVE)
    with pytest.raises(ValueError, match="PERIOD_INVALID"):
        period(CLOCK, 4, 3, LIVE)
    with pytest.raises(ValueError, match="CLOCK_MISMATCH"):
        timeline(base, foreign)
    with pytest.raises(ValueError, match="CLOCK_MISMATCH"):
        timeline(base).at_publication(foreign.first)
    for first in (-1, 4):
        with pytest.raises(ValueError, match="UNORDERED_OR_OVERLAPPING"):
            timeline(base, period(CLOCK, first, 5, LIVE))
    with pytest.raises(ValueError, match="POLICY_CONFLICT"):
        timeline(base, period(CLOCK, 5, 6, LIVE.model_copy(update={"best_n": 9})))


def test_prior_season_reference_is_independent_of_main_and_award_year():
    request = _request(*_pair(explicit=True))
    pinned = _with(request, period(CLOCK, 0, 9, LIVE), period(CLOCK, 10, 103, PROPOSAL))
    assert [pinned.publication_for(item).ordinal for item in pinned.editions] == [4, 9]
    assert len(compile_native_template_package(pinned).entities) == 2
    for suffix, error in (
        ((), "ENTRY_RANKING_PERIOD_MISSING"),
        ((period(CLOCK, 9, 103, PROPOSAL),), "ENTRY_RANKING_NATIVE_POLICY_UNSUPPORTED"),
    ):
        blocked = _with(request, period(CLOCK, 0, 8, LIVE), *suffix)
        first, second = inspect_native_ordinary_editions(blocked)
        assert not first.blockers and second.blockers == (error,)
        with pytest.raises(ValueError, match=error):
            compile_native_template_package(blocked)


def test_review_pins_policy_and_evidence_without_changing_legacy_documents():
    request, scope, reviews = _fixture(years=1)
    legacy = compile_native_template_package(request)
    assert "entry_ranking" not in json.loads(request.model_dump_json())
    first = _with(request, period(request.calendar, 0, 51, LIVE))
    second = _with(request, period(request.calendar, 0, 51, LIVE, "b"))
    a, b = map(compile_native_template_package, (first, second))
    assert legacy.entities == a.entities == b.entities
    assert len({doc.source_fingerprint for doc in (legacy, a, b)}) == 3
    with pytest.raises(ValueError):
        verify_native_template_package(second, a)
    with pytest.raises(ValueError, match="PUBLICATION_MISMATCH"):
        _metadata(first, scope, reviews)
    proposals = tuple(r.model_copy(update={"ranking": LIVE}) for r in reviews)
    meta = _metadata(first, scope, proposals)
    assert meta["templates"][0]["components"]["ranking"] == canonical_hash(LIVE.model_dump(mode="json"))
    revised = _metadata(second, scope, proposals)
    assert {b["binding_sha256"] for b in meta["bindings"]}.isdisjoint(
        b["binding_sha256"] for b in revised["bindings"]
    )


@pytest.mark.smoke
def test_actual_native_publication_selected_at_w5_and_checked_after_recovery(tmp_path):
    request = _request(_selection(_source(CLOCK, SMALL)))
    # Only the actual Entry reference is in scope. This does not instruct
    # the Tour to change ranking at the announcement, Draw or result.
    pinned = _with(request, period(CLOCK, 4, 4, LIVE))
    _play_template_career(tmp_path, pinned)
