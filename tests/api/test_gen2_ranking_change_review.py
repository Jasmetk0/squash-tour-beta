"""Use the actual Gen II Admin against a disposable Saved timeline."""
import pytest

from tests.api.test_gen2_publication_timeline import _create, selection
from tests.support.gen2_http import call


@pytest.mark.smoke
def test_prospective_ranking_review_is_scoped_and_read_only(tmp_path):
    request = selection()
    career = _create(tmp_path, request)
    with career.serve() as tour:
        before = tour.view()
        path = tour.url + "/ranking-policy/impact"
        change = {"expected_revision": career.root, "season_index": 0, "week": 6, "best_n": 8}
        report = call("POST", path, 200, change)
        assert report["previous"]["best_n"] == 4
        assert report["publications_in_scope"] == 5
        assert report["exclusive_stop_ordinal"] == 10
        assert report["warnings"] == ["MID_SEASON_CHANGE", "OUTSIDE_RECOMMENDED_BEST_N"]
        assert [ref["edition_id"] for ref in report["entry_references"]] == [request.editions[1].source.edition_id]
        assert report["review_only"] and not report["player_positions_projected"]
        assert call("POST", path, 200, change) == report
        for invalid in ({"week": 1}, {"week": 5}, {"expected_revision": "stale"}, {"best_n": 4}):
            call("POST", path, 409, {**change, **invalid})
        for invalid in ({"best_n": True}, {"best_n": 0}, {"apply": True}):
            call("POST", path, 422, {**change, **invalid})
        assert tour.view() == before
    assert career.audit()["head"] == career.root


def saved_before_amendment(tmp_path):
    from tests.api.test_gen2_ordinary_template_best_n import _play_segment
    from tests.api.test_gen2_ordinary_template_package import _play
    from tests.api.test_gen2_publication_timeline import plan

    request = selection()
    first, _, third, fourth = request.ranking_timeline.changes
    request = request.model_copy(update={"ranking_timeline": plan(first, third, fourth)})
    career = _create(tmp_path, request)
    segment = _play_segment(career, request, 1, 10, career.root)
    assert len(segment["matches"]) == 11
    edition = request.editions[-1].source
    with career.serve() as tour:
        matches = _play(tour, (*edition.schedule.qualification, *edition.schedule.main))
        assert sum(map(len, matches)) == 11
        tour.step("confirm-result", "confirm-second", edition_id=edition.edition_id)
        before = tour.save()
    return career, before


def reviewed_amendment(tour, before):
    # Restart resets the session draft counter. Compare the entire cold view
    # on both sides of the review and the Saved authority across restart.
    cold = tour.view()
    assert cold == dict(before, draft_version=0)
    reviewed = tour.review("transition", "next-week")
    witness = {k:v for k, v in reviewed.items() if k != "explicit_confirmation"}
    path = tour.url + "/ranking-policy/impact"
    data = dict(expected_revision=before["saved_head_revision_id"], season_index=0, week=11, best_n=1,
                transition=witness)
    report = call("POST", path, 200, data)
    return cold, reviewed, witness, path, data, report


@pytest.mark.smoke
def test_next_publication_uses_exact_reviewed_transition_without_mutating_the_save(tmp_path):
    from tests.api.test_gen2_publication_timeline import publication

    career, before = saved_before_amendment(tmp_path)
    with career.serve() as tour:
        cold, reviewed, witness, path, data, report = reviewed_amendment(tour, before)
        assert report["player_positions_projected"] and report["review_only"]
        assert report["publications_in_scope"] == 1
        assert report["schema"] == "ordinary-ranking-impact.v2"
        proposal = report["projection"]
        changes = proposal["changes"]
        assert any(row["no_longer_counted"] and row["proposed_points"] < row["prior_points"] for row in changes)
        assert proposal["baseline_fingerprint"] != proposal["proposed_fingerprint"]
        assert call("POST", path, 200, data) == report
        call("POST", path, 409, {**data, "week": 13})
        call("POST", path, 409, {**data, "transition": {**witness, "expected_preview_fingerprint": "a"*64}})
        wrong = {**witness, "command": {**witness["command"], "action": "next-match"}}
        call("POST", path, 409, {**data, "transition": wrong})
        assert tour.view() == cold
        tour.execute(reviewed)
        after = tour.save()
        call("POST", path, 409, data)
        current = publication(after, 4)
        by_id = {r["player_id"]: r for r in current["rows"]}
        assert len(by_id) == proposal["roster_size"]
        for row in changes:
            original = by_id[row["player_id"]]
            assert (original["rank"], original["points"]) == (row["prior_rank"], row["prior_points"])
        print(f"reviewed changes={len(changes)} roster={len(by_id)}", flush=True)
    assert career.audit()["head"] == after["saved_head_revision_id"]


@pytest.mark.pr_critical
def test_shared_publication_preserves_both_seed_roles_but_only_one_ll_reference():
    from types import SimpleNamespace
    from beta_engine.experiment_gen2.ranking_change_review import _entry_impacts

    # Exercise the report adapter independently of the optional phase package.
    timing = SimpleNamespace(first_play=SimpleNamespace(ordinal=54), nominal_ordinals=SimpleNamespace(
        main_ranking_publication=50, qualification_ranking_publication=51,
    ))
    policy = SimpleNamespace(main_seed_before_play_weeks=2, qualification_seed_before_play_weeks=2,
                             fingerprint="e"*64, lucky_loser_reference="qualification_seed")
    dates = {"main_close": SimpleNamespace(ordinal=50), "qualification_close": SimpleNamespace(ordinal=51)}
    item = SimpleNamespace(edition_id="rollover", phase_timing=timing, phase_policy=policy, dates=lambda: dates)
    portfolio = SimpleNamespace(editions=(item,))
    before = _entry_impacts(portfolio, 51, 52)
    assert [row["role"] for row in before] == ["qualification_entry"]
    seeds = _entry_impacts(portfolio, 52, 53)
    assert [row["role"] for row in seeds] == ["main_seed", "qualification_seed"]
    assert all(row["publication"] == 52 and row["phase_policy"] == policy.fingerprint for row in seeds)
    assert "also_used_for_lucky_losers" not in seeds[0]
    assert seeds[1]["also_used_for_lucky_losers"] is True
    assert _entry_impacts(portfolio, 53, 54) == []


def _review_source_with_amendment():
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.calendar_tour import BestNAmendment, CalendarTourPolicy
    from beta_engine.experiment_gen2.native_creation import _read_edition_document
    from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
    from tests.api.test_gen2_publication_timeline import CLOCK, change

    document = compile_native_template_package(selection())
    portfolio = _read_edition_document(document.entities, CLOCK, document.explicit_scope)
    initial, next_policy = change(CLOCK, 0, 15), change(CLOCK, 52, 3)
    policies = tuple(CalendarTourPolicy(effective_week=row.effective_week, ranking=row.ranking)
                     for row in (initial, next_policy))
    amended = change(CLOCK, 53, 6)
    amendment = BestNAmendment(
        command_id="amend", decided_week=next_policy.effective_week, effective_week=amended.effective_week,
        ranking=amended.ranking, review_fingerprint="a"*64, proposed_fingerprint="b"*64,
    )
    state = SimpleNamespace(week=next_policy.effective_week, policies=policies, ranking_amendments=(amendment,))
    runtime = SimpleNamespace(
        clock=CLOCK, state=state, native_qmain=portfolio, pending=False, sink=SimpleNamespace(pending=False),
        run_id="run", head_id="saved", head_root="c"*64, pointer_id="fork", header={"branch_id": "origin"},
    )
    return runtime, amended.ranking


@pytest.mark.pr_critical
def test_last_publication_review_uses_inherited_amendment_and_saved_branch():
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.ranking_change_review import RankingChangeReview, review_change

    runtime, amended = _review_source_with_amendment()
    request = RankingChangeReview(expected_revision="saved", season_index=2, week=52, best_n=18)
    expected = {
        "schema": "ordinary-ranking-impact.v1", "run_id": "run", "branch_id": "fork", "saved_root": "c"*64,
        "request": request.model_dump(mode="json"),
        "effective_ordinal": 155, "previous": amended.model_dump(mode="json"),
        "exclusive_stop_ordinal": 156, "publications_in_scope": 1, "warnings": ["MID_SEASON_CHANGE"],
        "entry_references": [], "review_only": True, "player_positions_projected": False,
    }
    assert review_change(runtime, request) == {**expected, "review_fingerprint": canonical_hash(expected)}
    runtime._replay = True
    expected["branch_id"] = "origin"
    assert review_change(runtime, request) == {**expected, "review_fingerprint": canonical_hash(expected)}

    # Already published outranks a pinned policy. A pinned amendment outranks an unchanged Best N.
    with pytest.raises(ValueError, match="^RANKING_REVIEW_ALREADY_PUBLISHED$"):
        review_change(runtime, request.model_copy(update={"season_index": 1, "week": 1, "best_n": 3}))
    with pytest.raises(ValueError, match="^RANKING_REVIEW_EXPLICIT_VERSION_AT_TARGET$"):
        review_change(runtime, request.model_copy(update={"season_index": 1, "week": 2, "best_n": 6}))
    with pytest.raises(ValueError, match="^RANKING_REVIEW_NO_CHANGE$"):
        review_change(runtime, request.model_copy(update={"best_n": 6}))


@pytest.mark.pr_critical
def test_projection_binds_the_transition_to_the_next_season_and_saved_inputs():
    from types import SimpleNamespace

    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
    from beta_engine.experiment_gen2.ranking_change_review import _require_transition_command
    from tests.api.test_gen2_publication_timeline import CLOCK, change

    runtime = SimpleNamespace(
        state=SimpleNamespace(week=change(CLOCK, 51, 4).effective_week),
        head_id="saved", tour_fingerprint="d"*64, cp_fp="e"*64,
    )
    target = change(CLOCK, 52, 4).effective_week
    command = CalendarTourCommand(
        action="season-transition", command_id="next", expected_saved_head="saved",
        expected_checkpoint_fingerprint="e"*64, expected_tour_fingerprint="d"*64,
        operator_label="Admin", audit_reason="Season boundary",
    )
    _require_transition_command(runtime, target, command)
    for invalid in (
        {"action": "transition"}, {"edition_id": "extra"}, {"data": {"extra": True}},
        {"expected_saved_head": "stale"}, {"expected_checkpoint_fingerprint": "f"*64},
        {"expected_tour_fingerprint": None},
    ):
        with pytest.raises(ValueError, match="^RANKING_PROJECTION_TRANSITION_MISMATCH$"):
            _require_transition_command(runtime, target, command.model_copy(update=invalid))
    with pytest.raises(ValueError, match="^RANKING_PROJECTION_NEXT_PUBLICATION_ONLY$"):
        _require_transition_command(runtime, change(CLOCK, 53, 4).effective_week, command)


@pytest.mark.pr_critical
def test_ranking_panel_only_accepts_publications_and_reviewed_policy():
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
    from beta_engine.experiment_gen2.ranking_window import require_ranking_action

    def command(action, edition_id=None, data=None):
        return CalendarTourCommand(
            action=action, command_id="ranking", expected_saved_head="saved",
            expected_checkpoint_fingerprint="e"*64, operator_label="Admin", audit_reason="Panel",
            edition_id=edition_id, data={} if data is None else data,
        )

    policy = {"schema_version": "native_best_n_change.v1"}
    require_ranking_action(command("policy", data=policy))
    for action in ("transition", "season-transition"):
        require_ranking_action(command(action))
    for action, edition, data in (
        ("transition", "extra", {}), ("season-transition", None, policy),
        ("policy", None, {}), ("policy", None, {"schema_version": "native_best_n_change.v2"}),
        ("draw", None, {}),
    ):
        with pytest.raises(ValueError, match="The ranking panel supports only"):
            require_ranking_action(command(action, edition, data))
