"""Persist proposals as partial Calendar documents, then recover with only the Run DB."""

import json
import multiprocessing
import os
from dataclasses import replace

import pytest

from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, calculate_calendar_official_ranking,
    load_calendar_official_ranking_candidate,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority, TournamentApplicationSubmissionBatchAuthority,
)
from beta_engine.domain.tournaments.calendar_tour import ranking_week
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryFieldCapacity, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from tests.api.test_calendar_tour_flow import edition, inspect
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_synthetic_squash_calendar import OFFSET
from tests.api.test_synthetic_squash_entry import (
    FIRST, SECOND, _check_cut, _check_draw, _check_storage_boundary, _opening, _reject_newer_snapshot,
)
from tests.support.synthetic_squash_entry import bind_at_publication, exact_publication, saved_inputs
from tests.support.synthetic_squash_midseason import _tour_evidence
from tests.support.synthetic_squash_packages import CATEGORY, CLOCK, SERIES
from tests.support.synthetic_squash_plan import (
    Plan, _check_delta, _replay_one, preview_plan, read_plan, require_next_week,
)
from tests.support.synthetic_squash_rehearsal import (
    rehearse, require_original_roster, resolve_pair, slot_pairs,
)
from tests.support.synthetic_squash_season import (
    BRANCH, PACKAGES, apply_package, get, history_rows, package_confirmation, post,
    saved_packages, transition,
)
from tests.support.synthetic_squash_slots import EVENT, REVIEW, SCOPE, field_rows
from tests.support.synthetic_squash_timing import position, read_windows
from tests.support.synthetic_squash_transfer import DESTINATION
from tests.support.synthetic_squash_updates import _save


@pytest.mark.pr_critical
@pytest.mark.parametrize("count,season,week", [
    (0, 0, 5), (1, 0, 4), (1, 1, 5), (2, 0, 7), (3, 0, 8), (4, 0, 8),
])
def test_review_rejects_skipped_repeated_late_or_other_season(count, season, week):
    with pytest.raises(ValueError, match="next synthetic plan week|already has both"):
        require_next_week(count, position(OFFSET, week, season))


@pytest.mark.pr_critical
def test_delta_requires_a_single_new_item_and_exact_saved_version(tmp_path):
    path = tmp_path / "delta.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        category = CATEGORY.document({"discipline": "mens_singles"})
        series = SERIES.document({"name": "Synthetic Cup"}, CATEGORY.reference)
        prior = saved_packages(server, apply_package(server, category))
        head = DESTINATION.save(server, DESTINATION.review(server, series))
        saved = saved_packages(server, head)
        before = _dump(path)
        _check_delta(prior, saved, series)
        with pytest.raises(ValueError, match="one addition"):
            _check_delta(saved, saved, series)
        with pytest.raises(ValueError, match="Unexpected source"):
            _check_delta(prior, saved, category)
        with pytest.raises(ValueError, match="Earlier package versions"):
            _check_delta(prior.model_copy(update={"package_versions": ()}), saved, series)
        changed = SERIES.document({"name": "Other Cup"}, CATEGORY.reference)
        with pytest.raises(ValueError, match="direct successor"):
            _check_delta(prior, saved, changed)
        assert _dump(path) == before


@pytest.mark.pr_critical
@pytest.mark.parametrize("sources", [
    ("winner:missing", "player:b"), ("Q1", "player:b"),
    ("winner:q", "player:a"), ("bye", "player:b"),
])
def test_rehearsal_requires_an_actual_distinct_pair(sources):
    winners = {"q": "a"}
    assert resolve_pair(("player:b", "winner:q"), winners) == ("b", "a")
    with pytest.raises(ValueError, match="Unresolved|different players"):
        resolve_pair(sources, winners)


@pytest.mark.pr_critical
def test_same_slot_cannot_consume_qualifier_twice():
    with pytest.raises(ValueError, match="twice"):
        slot_pairs([("winner:q", "player:b"), ("player:c", "player:a")], {"q": "a"})


@pytest.mark.pr_critical
def test_rehearsal_cannot_add_a_player_or_substitute_their_profile():
    original = set("abcdef")
    owners = [original.copy() for _ in range(4)]
    require_original_roster(owners, set("abcde"))
    with pytest.raises(ValueError, match="must belong"):
        require_original_roster(owners, set("abcdx"))
    owners[1] = set("abcdex")
    with pytest.raises(ValueError, match="six original"):
        require_original_roster(owners, set("abcde"))


def _nr_submission(player, token, week, slot=1):
    return TournamentApplicationSubmissionAuthority(
        **EVENT, schema_version="tournament_application_submission_authority.v2",
        player_id=player, application_id="test-" + player, nr_tie_break_token=token,
        entry_window="main" if week == 5 else "qualification",
        submission_week=position(OFFSET, week), decision_slot_ordinal=slot,
        validation_authority_id=REVIEW, validation_authority_fingerprint="a" * 64,
        provenance="Pure chronology regression. Never a Saved application.",
    )


def _batch(*rows):
    return TournamentApplicationSubmissionBatchAuthority.from_submissions(rows)


def _zero_point_ranking():
    at = position(OFFSET, 5)
    players = tuple(
        CalendarRankingPlayer(
            player_id=player, tie_break_token=player,
            tour_entry_week=ranking_week(position(OFFSET, week)),
        )
        for player, week in (("classified", 4), ("early", 5))
    )
    ranking = calculate_calendar_official_ranking(
        **SCOPE, run_calendar=OFFSET, week=ranking_week(at), players=players,
        results=(), policy=OfficialRankingPolicy(policy_id="synthetic-nr"),
    )
    assert [(row.player_id, row.points) for row in ranking.rows] == [("classified", 0)]
    return exact_publication((ranking,), at)


def _nr_cut(rows):
    return TournamentEntryFieldResolver.build_initial(
        authority=_zero_point_ranking(), applications=rows,
        capacity=TournamentEntryFieldCapacity(
            main_draw_size=2, qualification_draw_size=2, qualifier_spots=1,
        ),
    )


@pytest.mark.pr_critical
def test_nr_uses_week_then_slot_then_token_and_zero_points_need_not_mean_nr():
    main = _batch(_nr_submission("classified", "zz", 5), _nr_submission("early", "z", 5))
    first = _batch(_nr_submission("alpha", "b", 6), _nr_submission("beta", "a", 6))
    second = _batch(_nr_submission("last", "0", 6, 2))
    batches = (main, first, second)
    before = [b.fingerprint for b in batches]
    rows = field_rows(batches, OFFSET)
    assert rows == field_rows(reversed(batches), OFFSET)
    assert [b.fingerprint for b in batches] == before
    result = _nr_cut(rows)
    assert result.direct_main_player_ids == ("classified",)
    assert result.qualification_player_ids == ("early", "beta")
    assert result.below_qualification_cut_player_ids == ("alpha", "last")
    flat = _nr_cut([r.model_copy(update={"decision_slot_ordinal": 1}) for r in rows])
    assert flat.qualification_player_ids == ("last", "beta")
    print("SAMPLE_NR_CUT", flat.qualification_player_ids, result.qualification_player_ids, flush=True)


@pytest.mark.pr_critical
def test_same_slot_cannot_be_submitted_from_two_separate_previews():
    a, b = _nr_submission("a", "a", 5), _nr_submission("b", "b", 5)
    with pytest.raises(ValueError, match="two proposals"):
        field_rows((_batch(a), _batch(b)), OFFSET)
    other = b.model_copy(update={"validation_authority_fingerprint": "b" * 64})
    with pytest.raises(ValueError, match="single source"):
        field_rows((_batch(a, other),), OFFSET)


@pytest.mark.pr_critical
@pytest.mark.parametrize("changes,reason", [
    ({"branch_id": "foreign"}, "another Run or Branch"),
    ({"event_id": "other-edition"}, "synthetic proposal"),
    ({"submission_week": position(CLOCK, 5)}, "same native clock"),
    ({"validation_authority_id": "other"}, "synthetic proposal"),
])
def test_review_does_not_mix_scopes(changes, reason):
    row = _nr_submission("a", "a", 5).model_copy(update=changes)
    with pytest.raises(ValueError, match=reason):
        field_rows((_batch(row),), OFFSET)


@pytest.mark.pr_critical
def test_equal_ordinals_do_not_imply_equal_calendars_within_one_slot():
    a, b = _nr_submission("a", "a", 5), _nr_submission("b", "b", 5)
    other = b.model_copy(update={"submission_week": position(CLOCK, 5)})
    assert other.decision_position == a.decision_position
    with pytest.raises(ValueError, match="equal ordinal"):
        field_rows((_batch(a, other),), OFFSET)


def _confirm(server, path, players):
    before = _dump(path)
    preview = preview_plan(server, players)
    request = package_confirmation(
        {"document": preview["document"]}, preview, preview["preview_fingerprint"],
    )
    url = server.base_url + PACKAGES + "/confirm"
    bad = {**request, "expected_preview_fingerprint": "0" * 64}
    assert "stale" in post(url, bad, 409)["detail"]
    assert _dump(path) == before
    applied = post(url, request, 200)
    assert not applied["already_applied"]
    return request, applied


def _check_retry(server, path, request, applied):
    after = _dump(path)
    url = server.base_url + PACKAGES + "/confirm"
    assert post(url, request, 200) == {**applied, "already_applied": True}
    stale = {**request, "command_id": "retry-" + str(request["document"]["source_version"])}
    assert "stale" in post(url, stale, 409)["detail"]
    assert _dump(path) == after


def _write(server, path, players):
    view = inspect(server)
    prior = view["saved_head_revision_id"]
    history = history_rows(server, prior)
    request, applied = _confirm(server, path, players)
    assert get(server.base_url + BRANCH + "/saved-revisions")["saved_head_revision_id"] == prior
    head = _save(server, applied["draft_version"])
    assert history_rows(server, head)[:-1] == history
    assert _tour_evidence(inspect(server)) == _tour_evidence(view)
    _check_retry(server, path, request, applied)
    print("SAMPLE_PLAN_SAVE", request["document"]["source_version"], prior, head, flush=True)


def _check_saved_slots(plan):
    data = [doc.entities[0].payload for doc in plan.documents]
    assert set(data[0]) == {"batch"}
    n = min(len(data), 3)
    assert [b.submission_week.week for b in plan.batches] == [4, 5, 6][:n]
    assert [b.decision_slot_ordinal for b in plan.batches] == [1] * n
    assert [b.model_dump(mode="json") for b in plan.batches] == [d["batch"] for d in data[:n]]
    slots = [r.decision_slot_ordinal for r in plan.rows]
    assert slots == [1, 1, 2, 2, 2, 3][:len(plan.rows)]
    if plan.ranking is not None:
        _check_saved_binding(data, plan.ranking)
    print("SAMPLE_SLOTS", n, slots, flush=True)


def _check_saved_binding(data, anchor):
    payload = data[1]["ranking_binding"]
    binding = TournamentRankingSnapshotAuthority.model_validate_json(json.dumps(payload))
    assert binding == anchor and anchor.ranking_week == position(OFFSET, 5)
    copy = load_calendar_official_ranking_candidate(
        json.dumps(payload["ranking_snapshot"]),
        expected_fingerprint=anchor.ranking_snapshot_fingerprint,
        **SCOPE, week=ranking_week(anchor.ranking_week), run_calendar=OFFSET,
    )
    assert binding.ranking_snapshot == copy
    for later in data[2:]:
        assert "ranking_binding" not in later
        assert later["binding_fingerprint"] == binding.fingerprint
    print("SAMPLE_W5_BINDING", len(data), binding.fingerprint, flush=True)


def _reject_rewritten_review(server, plan):
    prior = Plan(plan.documents[:1], plan.batches[:1])
    doc = plan.documents[1]
    inputs = saved_inputs(server, doc.provenance["source_revision"])
    changed = doc.model_copy(deep=True)
    batch = changed.entities[0].payload["batch"]
    batch["decision_slot_ordinal"] = 2
    for item in batch["submissions"]:
        item["decision_slot_ordinal"] = 2
    with pytest.raises(ValueError, match="Plan differs"):
        _replay_one(server, prior, changed, inputs)
    changed = doc.model_copy(deep=True)
    changed.entities[0].payload["ranking_binding"]["adopted_by_command_id"] = "other-command"
    with pytest.raises(ValueError, match="Plan differs"):
        _replay_one(server, prior, changed, inputs)


def _restore(server, path, count):
    before = _dump(path)
    plan, (head, inputs) = read_plan(server)
    assert len(plan.documents) == count
    assert len(plan.rows) == (2, 5, 6, 6)[count - 1]
    assert (plan.ranking is None) == (count == 1)
    assert (plan.field is not None) == (count == 4)
    _check_saved_slots(plan)
    assert _dump(path) == before
    print("SAMPLE_PLAN_RESTORE", inputs[1].week.week, head, plan.parent, flush=True)
    return plan


def _start(server, path):
    view = _opening(server)
    _write(server, path, [p["player_id"] for p in view["players"][4:]])


def _main(server, path):
    plan = _restore(server, path, 1)
    edition(server, FIRST.key, size=4)
    view = transition(server, inspect(server), 0, 5)
    ranking = bind_at_publication(saved_inputs(server, view["saved_head_revision_id"]))
    rows = ranking.ranking_snapshot.rows
    assert [r.points for r in rows] == [120, 60, 30, 30, 0, 0]
    assert {r.player_id for r in rows[4:]} == {r.player_id for r in plan.rows}
    _write(server, path, [r.player_id for r in rows[1:4]])


def _qualifying(server, path):
    plan = _restore(server, path, 2)
    snapshot = _dump(path)
    _reject_rewritten_review(server, plan)
    assert _dump(path) == snapshot
    transition(server, inspect(server), 0, 6)
    before = _dump(path)
    with pytest.raises(ValueError, match="already proposed"):
        preview_plan(server, [plan.rows[0].player_id])
    assert _dump(path) == before
    _write(server, path, [plan.ranking.ranking_snapshot.rows[0].player_id])


def _draw(server, path):
    plan = _restore(server, path, 3)
    transition(server, inspect(server), 0, 7)
    before = _dump(path)
    with pytest.raises(ValueError, match="does not accept selections"):
        preview_plan(server, [plan.rows[0].player_id])
    assert _dump(path) == before
    _write(server, path, ())


def _reject_changed_draw(server, plan):
    previous = replace(plan, documents=plan.documents[:-1], field=None)
    changed = plan.documents[-1].model_copy(deep=True)
    source = saved_inputs(server, changed.provenance["source_revision"])
    changed.entities[0].payload["brackets"]["main"]["slots"].reverse()
    with pytest.raises(ValueError, match="Plan differs"):
        _replay_one(server, previous, changed, source)


def _verify(server, path):
    plan = _restore(server, path, 4)
    before = _dump(path)
    _check_cut(plan.rows, plan.field, plan.ranking)
    proof = _check_draw(plan.ranking, plan.field)
    _check_storage_boundary(server, plan.ranking)
    _reject_changed_draw(server, plan)
    with pytest.raises(ValueError, match="already has both"):
        preview_plan(server, ())
    assert _dump(path) == before
    print("SAMPLE_PLAN_DRAW", plan.parent, proof, flush=True)
    return plan


def _play_control(server, path):
    _verify(server, path)
    before = _dump(path)
    with pytest.raises(ValueError, match="exact playing week"):
        rehearse(server, reverse=False)
    assert _dump(path) == before
    edition(server, SECOND.key, size=4)
    transition(server, inspect(server), 0, 8)


def _after_publication(server, path):
    plan = _verify(server, path)
    before = _dump(path)
    _reject_newer_snapshot(server, inspect(server), plan.ranking, plan.field)
    assert _dump(path) == before


def _phase(path, step):
    phases = (_start, _main, _qualifying, _draw, _play_control, _after_publication)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        phases[step](server, path)
    assert not server.thread.is_alive()


def _pair(game):
    return game.result.player_a_id, game.result.player_b_id


def _check_promotion(field, topology, played):
    link, = topology.qualifier_promotions
    assert link.qualifier_index == 1
    qualifying = played[link.source_match_id]
    assert set(_pair(qualifying)) == set(field.qualification_player_ids)
    winner = qualifying.result.winner_player_id
    target = played[link.target_match_id]
    assert _pair(target)[{"top": 0, "bottom": 1}[link.target_side]] == winner
    final = played[topology.terminal_group_id]
    semis = [g for g in played.values() if g is not qualifying and g is not final]
    assert len(semis) == 2 and semis[0].baseline == semis[1].baseline
    assert len({qualifying.baseline, semis[0].baseline, final.baseline}) == 3
    assert {pid for game in semis for pid in _pair(game)} == {*field.direct_main_player_ids, winner}
    assert set(_pair(final)) == {game.result.winner_player_id for game in semis}
    return tuple(g.result.match_id for g in semis)


def _check_effects(played, terminal):
    latest = {}
    for game in played.values():
        for effect in game.effects:
            if effect.player_id in latest:
                assert latest[effect.player_id] == (
                    effect.form_before, effect.sharpness_before, effect.fatigue_before,
                )
            latest[effect.player_id] = (
                effect.form_after, effect.sharpness_after, effect.fatigue_after,
            )
    states = {p.player_id: (p.current_form, p.match_sharpness, p.long_term_fatigue)
              for p in terminal.players if p.player_id in latest}
    assert len(latest) == 5 and states == latest


def _check_rehearsal(server, reverse):
    plan, topology, played, terminal = rehearse(server, reverse=reverse)
    assert len(played) == len(topology.plans) == 4 and not topology.bye_match_ids
    order = _check_promotion(plan.field, topology, played)
    _check_effects(played, terminal)
    head = inspect(server)["saved_head_revision_id"]
    event, _ = read_windows(saved_packages(server, head))
    assert event.missing_required_point_stages == ["qualification_winner"]
    assert len({game.seed for game in played.values()}) == 4
    for game in played.values():
        assert game.result.timeline_log and game.result.stamina_log
        assert game.result.rally_log.events and len(game.effects) == 2
    count = sum(len(game.result.rally_log.events) for game in played.values())
    _check_storage_boundary(server, plan.ranking)
    print("SAMPLE_REHEARSAL", reverse, order, count, terminal.fingerprint, flush=True)
    return order, terminal.fingerprint


def _trial_process(path, reverse, sender):
    before = _dump(path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        evidence = _check_rehearsal(server, reverse)
    assert not server.thread.is_alive()
    assert _dump(path) == before
    sender.send(evidence)
    sender.close()


def _trial(context, path, reverse):
    # Only the parent receives the two short outputs. Neither child sees the other's proof.
    receiver, sender = context.Pipe(duplex=False)
    with receiver, sender:
        child = context.Process(target=_trial_process, args=(path, reverse, sender))
        child.start()
        child.join()
        assert child.exitcode == 0, (reverse, child.exitcode)
        child.close()
        assert receiver.poll()
        return receiver.recv()


@pytest.mark.smoke
@pytest.mark.long_season
def test_proposals_and_both_brackets_recover_from_only_the_saved_run(tmp_path):
    context = multiprocessing.get_context("spawn")
    pids = []
    for step in range(6):
        child = context.Process(target=_phase, args=(tmp_path / "review.sqlite", step))
        child.start()
        child.join()
        assert child.exitcode == 0, (step, child.exitcode)
        pids.append(child.pid)
        child.close()
    assert len(set(pids)) == 6 and os.getpid() not in pids
    print("SAMPLE_PLAN_PASS", pids, flush=True)
    path = tmp_path / "review.sqlite"
    order, proof = _trial(context, path, False)
    other, replay = _trial(context, path, True)
    assert order == other[::-1] and proof == replay
