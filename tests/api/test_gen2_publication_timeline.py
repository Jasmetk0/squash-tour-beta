"""Synthetic ordinary rankings through the native creation and Saved history paths."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.rankings.publication_timeline import INITIAL, RankingChange, RankingTimeline
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_best_n import _entry_for_week, _play_segment
from tests.api.test_gen2_ordinary_template_package import _create, _request
from tests.api.test_gen2_ordinary_template_ranking_periods import period, timeline

CLOCK = RunCalendar(61, 37, 2030, 3)


def change(clock, ordinal, n):
    season, index = divmod(ordinal, clock.weeks_per_year)
    return RankingChange(
        effective_week=RunWeekPosition(calendar=clock, season_index=season, week=index + 1),
        ranking=OfficialRankingPolicy(policy_id=f"synthetic-best-{n}.v1", best_n=n),
    )


def plan(*changes):
    return RankingTimeline(
        basis="official-publication.v1", template_id="synthetic", revision=1, changes=changes,
    )


@pytest.mark.pr_critical
@pytest.mark.parametrize("clock", [RunCalendar(52, 1, 2030, 3), RunCalendar(61, 37, 2030, 3)])
def test_effective_publication_and_inheritance(clock):
    w = clock.weeks_per_year
    a, b = change(clock, w-1, 2), change(clock, w+1, 5)
    rules = plan(a, b)
    assert rules.at(change(clock, w-2, 1).effective_week) == INITIAL
    assert rules.at(a.effective_week) == a.ranking
    assert rules.at(change(clock, w, 1).effective_week) == a.ranking
    assert rules.at(change(clock, w*2, 1).effective_week) == b.ranking
    assert plan(change(clock, 0, 4)).at(a.effective_week).best_n == 4
    with pytest.raises(ValueError, match="CHANGE_CLOCK"):
        rules.at(change(RunCalendar(52, 1, 2031, 3), 1, 2).effective_week)
    for pair in ((a, a), (b, a)):
        with pytest.raises(ValueError, match="CHANGE_ORDER"):
            plan(*pair)
    with pytest.raises(ValueError, match="POLICY_CONFLICT"):
        plan(a, b.model_copy(update={"ranking": a.ranking.model_copy(update={"best_n": 5})}))


def selection():
    first = _entry_for_week(CLOCK, 1, 0, 9)
    first = first.model_copy(update={"profile": first.profile.model_copy(update={"result_validity_weeks": 3})})
    second = _entry_for_week(CLOCK, 2, 0, 10)
    rules = plan(change(CLOCK, 4, 4), change(CLOCK, 10, 1), change(CLOCK, 11, 2), change(CLOCK, 61, 3))
    return _request(first, second, clock=CLOCK).model_copy(update={"ranking_timeline": rules})


@pytest.mark.pr_critical
def test_entry_is_a_witness_not_a_live_policy_source():
    request = selection()
    rules = request.ranking_timeline
    expected = timeline(period(CLOCK, 0, 3, INITIAL), period(CLOCK, 4, 9, rules.changes[0].ranking))
    checked = request.model_copy(update={"entry_ranking": expected})
    assert compile_native_template_package(checked).entities == compile_native_template_package(request).entities
    with pytest.raises(ValueError, match="ENTRY_RANKING_NATIVE_POLICY_UNSUPPORTED"):
        compile_native_template_package(checked.model_copy(update={"ranking_timeline": None}))


def saved_segment(career, request, start, end, head):
    run = _play_segment(career, request, start, end, head)
    with career.serve() as tour:
        view = tour.view()
    assert view["saved_head_revision_id"] == run["saved_head_revision_id"]
    assert view["tour_fingerprint"] == run["tour_fingerprint"]
    return {**view, "matches": run["matches"]}


def publication(view, n):
    snapshot = view["state"]["rankings"][-1]
    assert snapshot["policy"]["best_n"] == n
    assert all(len(row["counted_results"]) <= n for row in snapshot["rows"])
    return snapshot


def counted(snapshot):
    return {(r["edition_id"], r["validity_weeks"]) for row in snapshot["rows"] for r in row["counted_results"]}


@pytest.mark.smoke
def test_real_ordinary_expiry_and_immutable_publications(tmp_path):
    request = selection()
    career = _create(tmp_path, request)
    review = career.opening["ranking_review"]
    first, second = [x.source.edition_id for x in request.editions]
    assert review["nonannual_results"] == [{"edition_id": first, "weeks": 3, "default_weeks": 61}]
    assert [r["mid_season"] for r in review["official_changes"]] == [True, True, True, False]
    a = saved_segment(career, request, 1, 10, career.root)
    assert counted(publication(a, 4)) == {(first, 3)}
    b = saved_segment(career, request, 10, 11, a["saved_head_revision_id"])
    prior = publication(b, 1)
    assert len(set(a["matches"] + b["matches"])) == 22
    c = saved_segment(career, request, 11, 12, b["saved_head_revision_id"])
    expanded = publication(c, 2)
    assert any(len(row["counted_results"]) == 2 for row in expanded["rows"])
    assert counted(expanded) == {(first, 3), (second, 61)}
    expiry = saved_segment(career, request, 12, 13, c["saved_head_revision_id"])
    assert counted(publication(expiry, 2)) == {(second, 61)}
    end = saved_segment(career, request, 13, 62, expiry["saved_head_revision_id"])
    assert counted(publication(end, 3)) == {(second, 61)}
    assert len(end["edition_evidence"][first]["matches"]) == 11
    _check_history(career, b, prior, end)


def _check_history(career, before, prior, end):
    branch = "ranking-fork"
    career.fork(branch=branch, revision="ranking-fork-root")
    with career.serve(branch=branch) as tour:
        assert publication(tour.view(), 3) == publication(end, 3)
        tour.restore(before["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        restored = tour.view()
        assert publication(restored, 1) == prior
    with career.serve() as tour:
        assert publication(tour.view(), 3) == publication(end, 3)
    assert career.audit(branch=branch)["head"] == restored["saved_head_revision_id"]
    assert career.audit()["head"] == end["saved_head_revision_id"]
