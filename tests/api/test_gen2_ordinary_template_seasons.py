"""Check native W52 publication and ranking references across real played editions."""
from collections import Counter
import json

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package

from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_best_n import (
    _assert_best_fifteen, _entry_for_week, _play_segment, _replay_from_root,
)
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, PADDED, SMALL, _audit_saved_evidence, _create, _inspect, _play, _request, _second, _selection, _source,
    format_template,
)


def _pair(explicit):
    first = _selection(_source(CLOCK, SMALL))
    previous = first.components.award_template
    champion, *rest = previous.main_awards
    revised = previous.model_copy(update={
        "revision": 2, "main_awards": (champion.model_copy(update={"points": 111}), *rest),
    })
    # Synthetic publication stress case. S2W3 minus 45 weeks is S1W10,
    # just before the first result changes the official ranking.
    timing = first.components.timing_template.model_copy(update={
        "revision": 2, "ranking_reference_rule": "single-explicit-publication.v1",
        "main_ranking_publication_before_play_weeks": 45,
    })
    second = _second(
        PADDED, season=1, week=3, format_template=format_template(PADDED, revision=2),
        award_template=revised, timing_template=timing if explicit else first.components.timing_template,
    )
    return first, second


def _advance_to_draw(tour, start, draw, edition_id, announcement):
    applications = {}
    for week in range(start, draw):
        if tour.view().get("pending_auto_entry"):
            applications[week] = finish_due(tour, week)
        # The public Tour API deliberately rejects weekly transitions at W52.
        current = CLOCK.position_at_ordinal(week - 1)
        last_week = current.season_week == CLOCK.weeks_per_year
        action = "season-transition" if last_week else "transition"
        tour.step(action, f"open-absolute-{week+1}")
        saved = tour.save()
        if last_week:
            opened = saved["state"]["week"]
            assert (opened["season_index"], opened["week"]) == (current.season_index + 1, 1)
            print(f"W52 official season transition to S{current.season_index+2}W1")
        if week+1 == announcement:
            event = saved["state"]["transitions"][-1]["public_event"]
            assert event["announced_edition_ids"] == [edition_id]
    assert [len(applications[w]) for w in range(draw-4, draw-1)] == [2, 2, 2]
    snapshots = {r["rankings"][edition_id] for w in (draw-3, draw-2) for r in applications[w]}
    assert len(snapshots) == 1
    return snapshots.pop()


def _draw(tour, edition_id, ranking, byes):
    pending = tour.view()["pending_auto_entry"]
    assert pending["stage"] == "draw" and pending["edition_id"] == edition_id
    receipt = tour.step("resolve-live-entry", pending["command_id"], data=pending["data"])
    assert receipt["entry"]["outcome"] == "drawn"
    assert receipt["entry"]["ranking"] == ranking
    draw = receipt["draw"]
    assert len(draw["main"]["bye_slot_indexes"]) == 2
    assert [len(q["bye_slot_indexes"]) for q in draw["qualification_sections"]] == [byes, byes]
    saved = tour.save()
    return next(row["canonical_binding"] for row in saved["state"]["editions"]
                if row["edition"]["edition_id"] == edition_id)


def _play_and_publish(tour, item):
    eid = item.source.edition_id
    schedule = item.source.schedule
    for phase, rounds in (("q", schedule.qualification), ("main", schedule.main)):
        tour.step("transition", f"open-{phase}-{eid}")
        opened = tour.save()
        _play(tour, rounds)
    tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
    tour.save()
    tour.step("transition", f"publish-{eid}")
    tour.save()
    return tour.full_view(), opened["state"]["rankings"][-1]


def _edition_totals(evidence, second_id):
    matches, points = set(), Counter()
    for eid, count, champion in ((EVENT, 11, 100), (second_id, 9, 111)):
        rows = evidence[eid]
        assert len(rows["matches"]) == count
        assert all(m["rally_count"] > 0 for m in rows["matches"])
        matches.update(m["match_id"] for m in rows["matches"])
        assert len(rows["results"]) == count+1
        assert max(r["main_points"] for r in rows["results"]) == champion
        for row in rows["results"]:
            points[row["player_id"]] += row["main_points"] + row["qualification_points"]
    assert len(matches) == 20
    return points


def _check_results(view, previous, second_id, retired_points):
    evidence = view["edition_evidence"]
    assert evidence[EVENT] == previous
    points = _edition_totals(evidence, second_id)
    latest = view["state"]["rankings"][-1]["rows"]
    # A retirement removes the player from the current official ranking,
    # never from the signed evidence above. Derive eligibility from the
    # actual lifecycle, independently of the ranking under test.
    status = {r["player_id"]: r["status"] for r in view["players"]}
    retired = {pid for pid in points if status[pid] == "retired"}
    assert tuple(sorted(points[pid] for pid in retired)) == retired_points
    assert retired.isdisjoint(r["player_id"] for r in latest)
    eligible = {pid: score for pid, score in points.items() if pid not in retired}
    assert {r["player_id"]: r["points"] for r in latest if r["points"]} == eligible


def _publication(view):
    return CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(view["state"]["rankings"][-1]))


def _counted(view, evidence, later, week):
    assert view["edition_evidence"] == evidence
    snapshot = _publication(view)
    assert (snapshot.week.season_index, snapshot.week.week) == (1, week)
    assert (snapshot.policy.policy_id, snapshot.policy.best_n) == ("native-tour.initial.v1", 15)
    retired = {p["player_id"] for p in view["players"] if p["status"] == "retired"}
    included = (EVENT, later) if week == 10 else (later,)
    expected = {
        (eid, r["player_id"]): (r["qualification_points"], r["main_points"])
        for eid in included for r in evidence[eid]["results"] if r["player_id"] not in retired
    }
    sources = {EVENT: (0, 11), later: (1, 5)}
    counted = {}
    for row in snapshot.rows:
        assert row.player_id not in retired
        for result in row.counted_results:
            first = result.first_publication_week
            assert (first.season_index, first.week) == sources[result.edition_id]
            assert result.validity_weeks == 52
            counted[result.edition_id, row.player_id] = (result.qualification_points, result.main_points)
    assert counted == expected
    assert {eid for eid, _ in counted} == set(included)
    return snapshot


def _cross_expiry(career, before, earlier, evidence, later, *, branch=None):
    with career.serve(branch=branch) as tour:
        resumed = tour.full_view()
        assert resumed["tour_fingerprint"] == before["tour_fingerprint"]
        assert _counted(resumed, evidence, later, 10) == earlier
        tour.step("transition", "expire-fork" if branch else "expire-source")
        after = tour.save()
    with career.serve(branch=branch) as tour:
        cold = tour.full_view()
        assert cold["saved_head_revision_id"] == after["saved_head_revision_id"]
        snapshot = _counted(cold, evidence, later, 11)
        assert snapshot.previous_fingerprint == earlier.fingerprint
        assert snapshot == _publication(after)
    return cold


def _expiry_recovery(career, view, request, later, draws):
    evidence = view["edition_evidence"]
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == view["saved_head_revision_id"]
        for week in range(6, 11):
            tour.step("transition", f"retain-into-w{week}")
            tour.save()
        before = tour.full_view()
    earlier = _counted(before, evidence, later, 10)
    source = _cross_expiry(career, before, earlier, evidence, later)
    branch = "expiry-fork"
    career.fork(branch=branch, revision="expiry-root")
    with career.serve(branch=branch) as tour:
        assert _publication(tour.view()) == _publication(source)
        tour.restore(before["saved_head_revision_id"])
    fork = _cross_expiry(career, before, earlier, evidence, later, branch=branch)
    assert fork["saved_head_revision_id"] != source["saved_head_revision_id"]
    assert _publication(fork) == _publication(source)
    for pointer, end in ((career.source, source), (branch, fork)):
        assert career.audit(branch=pointer)["head"] == end["saved_head_revision_id"]
        _inspect(career, pointer, request, end, *draws)
    print("W52 expiry S1W11 age=51 counted S2W10 age=52 expired S2W11 "
          "S2W5 retained original_results=22 matches=20 restore=1 fork=1 replay=2 rankings_identical=1")


# A different edition package creates a different Run identity. The baseline
# must still prove retirement with preserved points, independently of W10.
@pytest.mark.parametrize(("explicit", "retired_points"), [
    pytest.param(False, (70,), id="default-W51", marks=pytest.mark.pr_critical),
    pytest.param(True, (), id="explicit-W10", marks=pytest.mark.smoke),
])
def test_two_actual_editions_entry_in_prior_season_and_padded_q(tmp_path, explicit, retired_points):
    first, second = _pair(explicit)
    later = second.source.edition_id
    request = _request(first, second)
    career = _create(tmp_path, request)
    with career.serve() as tour:
        initial = _advance_to_draw(tour, 1, 8, EVENT, 2)
        early_draw = _draw(tour, EVENT, initial, 0)
        published, before = _play_and_publish(tour, first)
        target = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(before))
        assert (target.week.season_index, target.week.week) == (0, 10)
        assert not any(row.points for row in target.rows)
        evidence = published["edition_evidence"][EVENT]
        scores = {r["player_id"]: r["main_points"] + r["qualification_points"] for r in evidence["results"]}
        ranking = published["state"]["rankings"][-1]["rows"]
        assert {r["player_id"]: r["points"] for r in ranking if r["points"]} == scores
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
        # The second draw is season index 1, W2. W50–51 Main and W52 Q
        # belong to season index 0. No calendar jumps or injected rankings.
        later_ranking = _advance_to_draw(tour, 11, 54, later, 48)
        assert later_ranking != initial
        assert (later_ranking == target.fingerprint) is explicit
        at_draw = tour.view()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == at_draw["saved_head_revision_id"]
        late_draw = _draw(tour, later, later_ranking, 1)
        final, _ = _play_and_publish(tour, second)
        _check_results(final, evidence, later, retired_points)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
        _check_results(tour.full_view(), evidence, later, retired_points)
    assert career.audit()["head"] == final["saved_head_revision_id"]
    _inspect(career, career.source, request, final, early_draw, late_draw)
    print(f"W52 rollover prior-season Entry editions=2 matches=20 publication=S2W5 "
          f"retired_points={retired_points} replay=1")
    if not explicit:
        _expiry_recovery(career, final, request, later, (early_draw, late_draw))


@pytest.mark.smoke
@pytest.mark.parametrize(("feeder_week", "target_season", "target_week"), [
    (9, 0, 13), (52, 1, 4),
], ids=["same-season", "season-rollover"])
def test_w52_compares_a_separate_qualification_ranking_after_a_real_publication(
    tmp_path, feeder_week, target_season, target_week,
):
    _compare_cutoffs(tmp_path, feeder_week, target_season, target_week)


@pytest.mark.smoke
def test_independent_qualification_policy_witness_across_a_best_n_change(tmp_path):
    from tests.api.test_gen2_publication_timeline import change, plan
    from tests.api.test_gen2_ordinary_template_ranking_periods import period, timeline

    switch = change(CLOCK, 9, 3)
    _compare_cutoffs(tmp_path, 9, 0, 13, rules=plan(switch), witness=timeline(period(CLOCK, 9, 9, switch.ranking)))


def _compare_cutoffs(tmp_path, feeder_week, target_season, target_week, *, rules=None, witness=None):
    feeder = _entry_for_week(CLOCK, 1, 0, feeder_week)
    target = _entry_for_week(CLOCK, 2, target_season, target_week)
    play_week = CLOCK.ordinal(target_season, target_week) + 1
    main_ordinal = CLOCK.ordinal(0, feeder_week)
    request = _request(feeder, target).model_copy(update={"ranking_timeline": rules})
    proposed = target.components.timing_template.model_copy(update={
        "revision": 2, "ranking_reference_rule": "separate-reference-proposal.v1",
        "main_ranking_publication_before_play_weeks": 4,
        "qualification_ranking_publication_before_play_weeks": 3,
    })
    revised = _entry_for_week(CLOCK, 2, target_season, target_week, timing_template=proposed)
    with pytest.raises(ValueError, match="SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY"):
        compile_native_template_package(_request(feeder, revised))

    career = _create(tmp_path, request)
    drawn = _play_segment(career, request, 1, play_week, career.root)
    assert len(drawn["matches"]) == 11
    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == drawn["saved_head_revision_id"]
        eid = target.source.edition_id
        row, = [e for e in view["state"]["editions"] if e["edition"]["edition_id"] == eid]
        binding = row["canonical_binding"]

    final = _play_segment(career, request, play_week, play_week + 1, drawn["saved_head_revision_id"])
    assert len(final["matches"]) == 11 and not set(drawn["matches"]) & set(final["matches"])
    ranking_review = {
        "proposed": proposed.model_dump_json(), "main_ordinal": main_ordinal, "qualification_ordinal": main_ordinal + 1,
        "binding": binding,
    }
    if witness is not None:
        ranking_review["q_witness"] = witness.model_dump_json()
    request_evidence = {"selection": request.model_dump_json(), "bindings": [], "matches": {}}
    _audit_saved_evidence(career, career.source, {
        **request_evidence, "revision": final["saved_head_revision_id"],
        "qualification_ranking_review": {**ranking_review, "check_rejections": True},
    })
    _replay_from_root(career, final)

    branch = "entry-reference-review-fork"
    career.fork(branch=branch, revision="entry-reference-review-fork-root")
    with career.serve(branch=branch) as tour:
        tour.restore(drawn["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        restored = tour.view()
        assert restored["tour_fingerprint"] == drawn["tour_fingerprint"]
        row, = [e for e in restored["state"]["editions"] if e["edition"]["edition_id"] == eid]
        assert row["canonical_binding"] == binding
    _audit_saved_evidence(career, branch, {
        **request_evidence, "revision": restored["saved_head_revision_id"],
        "qualification_ranking_review": ranking_review,
    })
    _replay_from_root(career, restored, branch=branch)
    with career.serve(branch=branch) as tour:
        receipt = tour.restore(binding["saved_revision_id"])
    _audit_saved_evidence(career, branch, {
        **request_evidence, "revision": receipt["saved_revision"]["revision_id"],
        "qualification_ranking_review": {**ranking_review, "expected_error": "SAVED_TEMPLATE_DRAW_RECEIPT_MISSING"},
    })
    print("W52 separate Q publication compared on original and restored fork, played=22 replay=2", flush=True)


@pytest.mark.smoke
def test_same_ordinary_template_plays_and_replays_on_native_w61(tmp_path):
    clock = RunCalendar.fax_default(start_year=CLOCK.start_year, season_count=CLOCK.season_count)
    item = _selection(_source(clock, SMALL, week=60))
    w52 = _selection(_source(CLOCK, SMALL, week=51))
    assert item.components == w52.components
    assert item.binding.schedule.schedule_fingerprint != w52.binding.schedule.schedule_fingerprint
    request = _request(item, clock=clock)
    career = _create(tmp_path, request)
    assert career.opening["calendar"] == clock.to_metadata()

    qualification = _play_segment(career, request, 1, 61, career.root)
    assert len(qualification["matches"]) == 6
    finished = _play_segment(career, request, 61, 62, qualification["saved_head_revision_id"])
    matches = set(qualification["matches"]) | set(finished["matches"])
    assert len(finished["matches"]) == 5 and len(matches) == 11

    with career.serve() as tour:
        original = tour.full_view()
        assert original["saved_head_revision_id"] == finished["saved_head_revision_id"]
        _, counted = _assert_best_fifteen(original, {61: item}, matches, clock=clock, target=61)
        assert counted == {item.source.edition_id}
    _replay_from_root(career, finished)

    branch = "synthetic-w61-fork"
    career.fork(branch=branch, revision="w61-fork-root")
    with career.serve(branch=branch) as tour:
        receipt = tour.restore(qualification["saved_head_revision_id"])
    continued = _play_segment(
        career, request, 61, 62, receipt["saved_revision"]["revision_id"], branch=branch,
    )
    assert continued["matches"] == finished["matches"]
    with career.serve(branch=branch) as tour:
        cold = tour.full_view()
        assert cold["saved_head_revision_id"] == continued["saved_head_revision_id"]
        assert cold["edition_evidence"] == original["edition_evidence"]
        assert cold["state"]["rankings"][-1] == original["state"]["rankings"][-1]
    _replay_from_root(career, continued, branch=branch)
    print("W61 shared ordinary template matches=11 qualification=6 main=5 publication=S2W1 "
          "validity_weeks=61 restored_fork=1 root_replays=2", flush=True)
