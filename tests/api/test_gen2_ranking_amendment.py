"""Use the actual Gen II Admin against a disposable Saved timeline."""
import pytest

from tests.api.test_gen2_publication_timeline import _create, selection
from tests.api.test_gen2_ranking_change_review import reviewed_amendment, saved_before_amendment
from tests.support.gen2_http import call


@pytest.mark.smoke
def test_saved_best_n_change_matches_preview_and_stops_at_next_root_version(tmp_path):
    from tests.api.test_gen2_publication_timeline import publication

    career, before = saved_before_amendment(tmp_path)
    with career.serve() as tour:
        cold, reviewed, _, path, data, report = reviewed_amendment(tour, before)
        other = tour.review("transition", "different-administrative-id")
        other_witness = {k: v for k, v in other.items() if k != "explicit_confirmation"}
        same = call("POST", path, 200, dict(data, transition=other_witness))
        assert report["projection"] == same["projection"]
        assert report["review_fingerprint"] != same["review_fingerprint"]
        body = {"schema_version": "native_best_n_change.v1", "review": data,
                "review_fingerprint": report["review_fingerprint"]}
        tour.review("policy", "bad-review", data=dict(body, review_fingerprint="0"*64), expected=409)
        tour.review("policy", "no-preview", data=dict(body, review=dict(data, transition=None)), expected=409)
        tour.review("policy", "next-week", data=body, expected=409)
        assert tour.view() == cold
        commit = tour.review("policy", "change-n", data=body)
        tour.execute(dict(commit, expected_preview_fingerprint="1"*64), expected=409)
        assert tour.view() == cold
        result = tour.execute(commit)
        assert tour.execute(commit) == result
        assert result["amendment"]["proposed_fingerprint"] == report["projection"]["proposed_fingerprint"]
        amended = tour.save()
        assert publication(amended, 4) == publication(before, 4)
        assert amended["state"]["policies"] == before["state"]["policies"]
    with career.serve() as tour:
        tour.execute(reviewed, expected=409)
        tour.review("policy", "stale", data=body, expected=409)
        tour.step("transition", "next-week")
        first_save = tour.save()
        actual = publication(first_save, 1)
        assert actual["policy"] == result["amendment"]["ranking"]
        by_id = {row["player_id"]: row for row in actual["rows"]}
        assert report["projection"]["changes"]
        for delta in report["projection"]["changes"]:
            row = by_id[delta["player_id"]]
            assert (row["rank"], row["points"]) == (delta["proposed_rank"], delta["proposed_points"])
        tour.step("transition", "after-change")
        end = tour.save()
        publication(end, 2)
    assert career.audit()["head"] == end["saved_head_revision_id"]
    branch = "best-n-fork"
    career.fork(branch=branch, revision="changed-branch")
    with career.serve(branch=branch) as tour:
        tour.restore(before["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        assert publication(tour.view(), 4) == publication(before, 4)
        tour.step("transition", "unchanged")
        restored = tour.save()
        publication(restored, 4)
    assert career.audit(branch=branch)["head"] == restored["saved_head_revision_id"]
    with career.serve() as tour:
        assert publication(tour.view(), 2) == publication(end, 2)


def _proposal(tour, week, n):
    transition = tour.review("transition", f"to-{week}")
    review = dict(expected_revision=tour.view()["saved_head_revision_id"], season_index=0, week=week, best_n=n,
                  transition={k: v for k, v in transition.items() if k != "explicit_confirmation"})
    report = call("POST", tour.url + "/ranking-policy/impact", 200, review)
    return dict(schema_version="native_best_n_change.v1", review=review, review_fingerprint=report["review_fingerprint"])


@pytest.mark.smoke
def test_fork_can_own_two_amendments_and_recover_an_unsaved_one(tmp_path):
    from tests.api.test_gen2_publication_timeline import publication

    from tests.api.test_gen2_ordinary_template_package import finish_due

    career = _create(tmp_path, selection())
    branch = "two-changes"
    career.fork(branch=branch, revision="own-plan")
    with career.serve(branch=branch) as tour:
        finish_due(tour, 1)
        body = _proposal(tour, 2, 6)
        commit = tour.review("policy", "best-six", data=body)
        wrong = dict(commit["command"], audit_reason="Changed after review")
        tour.execute(dict(commit, command=wrong), expected=409)
        receipt = tour.execute(commit)
        assert not tour.view()["saved"]
    with career.serve(branch=branch) as tour:
        assert not tour.view()["saved"]
        assert tour.execute(commit) == receipt
        first = tour.save()
        duplicate = dict(body["review"], expected_revision=first["saved_head_revision_id"], best_n=7)
        duplicate.pop("transition")
        call("POST", tour.url + "/ranking-policy/impact", 409, duplicate)
        tour.step("transition", "to-2")
        publication(tour.save(), 6)
        finish_due(tour, 2)
        second = _proposal(tour, 3, 5)
        tour.step("policy", "best-five", data=second)
        tour.save()
        tour.step("transition", "to-3")
        publication(tour.save(), 5)
        finish_due(tour, 3)
        tour.step("transition", "to-4")
        end = tour.save()
        publication(end, 5)
    assert career.audit(branch=branch)["head"] == end["saved_head_revision_id"]
    assert career.audit()["head"] == career.root


@pytest.mark.smoke
@pytest.mark.parametrize(("weeks", "offset"), [(52, 1), (61, 37)])
def test_effective_at_actual_run_boundary(tmp_path, weeks, offset):
    from tests.api.test_gen2_publication_timeline import (
        RunCalendar, _entry_for_week, _request, change, plan, publication, saved_segment,
    )

    clock = RunCalendar(weeks, offset, 2030, 3)
    rules = plan(change(clock, 4, 4), change(clock, weeks + 1, 2))
    request = _request(_entry_for_week(clock, 1, 0, 9), clock=clock).model_copy(update={"ranking_timeline": rules})
    career = _create(tmp_path, request)
    final = saved_segment(career, request, 1, weeks, career.root)
    assert len(final["matches"]) == 11
    with career.serve() as tour:
        command = tour.review("season-transition", "year-two")
        witness = {k: v for k, v in command.items() if k != "explicit_confirmation"}
        review = dict(expected_revision=final["saved_head_revision_id"], season_index=1, week=1,
                      best_n=12, transition=witness)
        report = call("POST", tour.url + "/ranking-policy/impact", 200, review)
        assert not report["warnings"] and report["publications_in_scope"] == 1
        data = dict(schema_version="native_best_n_change.v1", review=review,
                    review_fingerprint=report["review_fingerprint"])
        tour.step("policy", "as-of-season-two", data=data)
        assert publication(tour.save(), 4) == publication(final, 4)
    with career.serve() as tour:
        tour.step("season-transition", "year-two")
        first = publication(tour.save(), 12)
        assert first["week"] == {"season_index": 1, "week": 1}
        tour.step("transition", "year-two-second")
        end = tour.save()
        publication(end, 2)
    assert career.audit()["head"] == end["saved_head_revision_id"]


@pytest.mark.smoke
def test_admin_cannot_silently_replace_a_pinned_entry_publication(tmp_path):
    from tests.api.test_gen2_publication_timeline import CLOCK, INITIAL, period, saved_segment, timeline

    request = selection()
    expected = timeline(period(CLOCK, 0, 3, INITIAL), period(CLOCK, 4, 9, request.ranking_timeline.changes[0].ranking))
    request = request.model_copy(update={"entry_ranking": expected})
    career = _create(tmp_path, request)
    saved_segment(career, request, 1, 5, career.root)
    with career.serve() as tour:
        from tests.api.test_gen2_native_entry_portfolio import finish_due

        finish_due(tour, 5)
        before = tour.view()
        body = _proposal(tour, 6, 8)
        error = tour.review("policy", "conflict", data=body, expected=409)
        assert "RANKING_AMENDMENT_PINNED_ENTRY_REFERENCE" in str(error)
        assert tour.view() == before


def _amendment_receipt(amendments, state):
    from types import SimpleNamespace

    from beta_engine.application.calendar_tour_contracts import CalendarTourCommit

    position = dict(expected_saved_head="head", expected_checkpoint_fingerprint="a" * 64,
                    expected_tour_fingerprint="f" * 64, operator_label="admin", audit_reason="review")
    witness = dict(command=dict(position, command_id="next", action="transition"),
                   expected_preview_fingerprint="b" * 64)
    review = dict(expected_revision="head", season_index=0, week=2, best_n=1, transition=witness)
    body = dict(schema_version="native_best_n_change.v1", review=review, review_fingerprint="c" * 64)
    data = amendments.AmendmentRequest.model_validate(body)
    event = amendments._event(state, "change", data, "d" * 64, state.policies[0].effective_week)
    command = dict(position, command_id="change", action="policy", data=body)
    request = CalendarTourCommit(
        command=command, expected_preview_fingerprint="e" * 64, explicit_confirmation=True,
    ).model_dump(mode="json")
    return event, SimpleNamespace(command_id="change", result=amendments._result(event), request=request)


def _verified_amendment(monkeypatch):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2 import native_ranking_amendment as amendments
    from tests.api.test_gen2_publication_timeline import CLOCK, change

    state = SimpleNamespace(policies=(change(CLOCK, 0, 4),))
    event, receipt = _amendment_receipt(amendments, state)
    state.ranking_amendments = (event,)
    state.week = event.decided_week
    rt = SimpleNamespace(state=state, iter_history_receipts=lambda ids: (receipt,))
    monkeypatch.setattr(amendments, "_source", lambda runtime: {})
    amendments.verify_saved_amendments(rt)
    return amendments, rt, receipt


@pytest.mark.pr_critical
@pytest.mark.parametrize("field,value", [("expected_saved_head", "other"), ("action", "transition"),
                                          ("command_id", "unrelated"), ("transition", None)])
def test_saved_amendment_requires_its_confirmed_command(monkeypatch, field, value):
    amendments, rt, receipt = _verified_amendment(monkeypatch)
    command = receipt.request["command"]
    target = command["data"]["review"] if field == "transition" else command
    target[field] = value
    with pytest.raises(amendments.G2IntegrityError, match="Best N event differs from its confirmed request"):
        amendments.verify_saved_amendments(rt)


@pytest.mark.pr_critical
@pytest.mark.parametrize("field,value", [
    ("command_id", "change"), ("action", "season-transition"), ("edition_id", "foreign"),
    ("data", {"unexpected": True}), ("expected_saved_head", "other"),
    ("expected_checkpoint_fingerprint", "f" * 64), ("expected_tour_fingerprint", "a" * 64),
])
def test_saved_best_n_requires_the_same_transition_position(monkeypatch, field, value):
    amendments, rt, receipt = _verified_amendment(monkeypatch)
    witness = receipt.request["command"]["data"]["review"]["transition"]["command"]
    witness[field] = value
    with pytest.raises(amendments.G2IntegrityError, match="Best N event differs"):
        amendments.verify_saved_amendments(rt)


@pytest.mark.pr_critical
@pytest.mark.parametrize("value", [False, 1, 1.0, None])
def test_saved_best_n_requires_exact_confirmation(monkeypatch, value):
    amendments, rt, receipt = _verified_amendment(monkeypatch)
    receipt.request["explicit_confirmation"] = value
    with pytest.raises(amendments.G2IntegrityError, match="lacks an explicit confirmation"):
        amendments.verify_saved_amendments(rt)


@pytest.mark.pr_critical
@pytest.mark.parametrize("fingerprint", [None, "", "wrong", "F" * 64])
def test_saved_best_n_requires_a_tour_digest_even_if_both_commands_agree(monkeypatch, fingerprint):
    amendments, rt, receipt = _verified_amendment(monkeypatch)
    command = receipt.request["command"]
    command["expected_tour_fingerprint"] = fingerprint
    command["data"]["review"]["transition"]["command"]["expected_tour_fingerprint"] = fingerprint
    with pytest.raises(amendments.G2IntegrityError, match="Best N event differs"):
        amendments.verify_saved_amendments(rt)


@pytest.mark.pr_critical
@pytest.mark.parametrize("field", ["operator_label", "audit_reason"])
def test_saved_best_n_cannot_drop_its_audit_identity(monkeypatch, field):
    amendments, rt, receipt = _verified_amendment(monkeypatch)
    receipt.request["command"][field] = "   "
    with pytest.raises(amendments.G2IntegrityError, match="Best N event differs"):
        amendments.verify_saved_amendments(rt)


@pytest.mark.pr_critical
@pytest.mark.parametrize("value", [True, 1.0])
def test_saved_best_n_rejects_numeric_aliases_in_the_result(monkeypatch, value):
    amendments, rt, receipt = _verified_amendment(monkeypatch)
    receipt.result["amendment"]["ranking"]["best_n"] = value
    with pytest.raises(amendments.G2IntegrityError, match="divergent Best N receipt"):
        amendments.verify_saved_amendments(rt)


@pytest.mark.pr_critical
def test_saved_best_n_cannot_skip_a_publication_even_if_event_and_request_agree(monkeypatch):
    amendments, rt, receipt = _verified_amendment(monkeypatch)
    prior, = rt.state.ranking_amendments
    body = receipt.request["command"]["data"]
    body["review"]["week"] = 3
    data = amendments.AmendmentRequest.model_validate(body)
    changed = amendments._event(rt.state, prior.command_id, data, prior.proposed_fingerprint, prior.decided_week)
    rt.state.ranking_amendments = (changed,)
    receipt.result = amendments._result(changed)
    with pytest.raises(amendments.G2IntegrityError, match="Best N event differs"):
        amendments.verify_saved_amendments(rt)


@pytest.mark.pr_critical
@pytest.mark.parametrize("archived", [False, True])
def test_saved_best_n_requires_the_effective_ranking_publication(monkeypatch, archived):
    from types import SimpleNamespace

    from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot, CalendarRankingWeek
    from tests.api.test_gen2_publication_timeline import CLOCK

    amendments, rt, receipt = _verified_amendment(monkeypatch)
    event, = rt.state.ranking_amendments
    rt.run_id, rt.branch_id, rt.clock = "run", "main", CLOCK
    rt.state.week = event.effective_week
    ranking = CalendarOfficialRankingSnapshot(
        run_id=rt.run_id, branch_id=rt.branch_id, run_calendar=CLOCK.to_metadata(),
        week=CalendarRankingWeek(season_index=0, week=2), policy=event.ranking,
        input_fingerprint="e" * 64, rows=(),
    )
    if archived:
        def read_blob(digest):
            assert digest == "requested"
            return ranking.model_dump_json()

        rt.summary = {"facts": {"initial_ranking_ordinal": 0}}
        rt.sink = SimpleNamespace(get_blob=read_blob, pending={})
        rt.closed = {"tour.rankings": SimpleNamespace(
            element_digests=lambda store: ["unrelated-earlier-publication", "requested"],
        )}
    rt.state.rankings = () if archived else (ranking,)

    confirmed = event.model_copy(update={"proposed_fingerprint": ranking.fingerprint})
    rt.state.ranking_amendments = (confirmed,)
    receipt.result = amendments._result(confirmed)
    amendments.verify_saved_amendments(rt)

    changed = event.model_copy(update={"proposed_fingerprint": "1" * 64})
    rt.state.ranking_amendments = (changed,)
    receipt.result = amendments._result(changed)
    with pytest.raises(amendments.G2IntegrityError, match="differs from its Saved ranking publication"):
        amendments.verify_saved_amendments(rt)
