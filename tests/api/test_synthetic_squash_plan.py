"""Persist proposals as partial Calendar documents, then recover with only the Run DB."""

import json
import multiprocessing
import os
from dataclasses import replace
from functools import partial

import pytest

from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, calculate_calendar_official_ranking,
    load_calendar_official_ranking_candidate,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority, TournamentApplicationSubmissionBatchAuthority,
)
from beta_engine.domain.tournaments.calendar_tour import ranking_week
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryFieldCapacity, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.models import CalendarEvent
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from tests.api.test_calendar_tour_flow import command, edition, inspect, tour_url
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_synthetic_squash_calendar import OFFSET
from tests.api.test_synthetic_squash_entry import (
    FIRST, SECOND, _check_cut, _check_draw, _check_storage_boundary, _open_tour,
    _reject_newer_snapshot, _setup,
)
from tests.support.synthetic_squash_awards import (
    combined_table, physical_stages, saved_profile, supplement_document, trial_awards, trial_facts,
)
from tests.support.synthetic_squash_entry import (
    bind_at_publication, draw_proposal, exact_publication, saved_inputs,
)
from tests.support.synthetic_squash_midseason import _tour_evidence
from tests.support.synthetic_squash_packages import CATEGORY, CLOCK, SERIES
from tests.support.synthetic_squash_plan import (
    Plan, _check_delta, _replay_one, preview_plan, read_plan, require_next_week,
)
from tests.support.synthetic_squash_projection import (
    PROJECTION, preview_projection, projection_proof, restore_projection, review_fields,
    verify_projection,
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
from tests.support.synthetic_squash_updates import EARLY, _save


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


def _confirm(server, path, preview, before):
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
    before = _dump(path)
    preview = preview_plan(server, players)
    _commit_review(server, path, preview, before)


def _commit_review(server, path, preview, before):
    view = inspect(server)
    prior = view["saved_head_revision_id"]
    history = history_rows(server, prior)
    request, applied = _confirm(server, path, preview, before)
    assert get(server.base_url + BRANCH + "/saved-revisions")["saved_head_revision_id"] == prior
    head = _save(server, applied["draft_version"])
    assert history_rows(server, head)[:-1] == history
    assert _tour_evidence(inspect(server)) == _tour_evidence(view)
    _check_retry(server, path, request, applied)
    print("SAMPLE_PLAN_SAVE", request["document"]["source_version"], prior, head, flush=True)
    return head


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


def _small_event():
    return CalendarEvent(
        event_id="test-q", template_id="test-template", season="2020/2021",
        season_week=8, host_country="XAA", region="REG",
        main_draw_size=4, qualification_draw_size=2, qualifier_spots=1,
        ranking_configuration_legacy=False,
        ranking_points_table={"champion": 120, "finalist": 60, "semifinal": 30},
    )


@pytest.mark.pr_critical
def test_the_qualification_loser_still_needs_an_explicit_value():
    event = _small_event()
    assert event.missing_required_point_stages == ["qualification_winner"]
    required = physical_stages(event)
    assert required - event.ranking_points_table.keys() == {
        "qualification_winner", "qualification_final",
    }
    event.ranking_points_table["qualification_winner"] = 17
    assert event.points_table_complete
    with pytest.raises(ValueError, match="qualification_final"):
        combined_table(event, {})
    # A missing award and an explicitly authored zero are distinct.
    assert combined_table(event, {"qualification_final": 0})["qualification_final"] == 0


@pytest.mark.pr_critical
@pytest.mark.parametrize("change", [
    {"qualification_winner": True}, {"qualification_final": -1},
    {"qualification_final": "11"}, {"qualification_round": 3},
    {"champion": 999}, {"qualification_winner": None},
])
def test_supplement_cannot_override_or_coerce_a_stage(change):
    extra = {"qualification_winner": 17, "qualification_final": 11, **change}
    with pytest.raises(ValueError, match="integer|physical stages|Only missing"):
        combined_table(_small_event(), extra)


@pytest.mark.pr_critical
def test_reject_supplement_for_another_source_after_regular_save(tmp_path):
    path = tmp_path / "foreign.sqlite"
    url = f"sqlite:///{path}"
    with ApiServer(database_url=url) as server:
        _, prior = _setup(server)
        doc = supplement_document(prior)
        doc.entities[0].payload["binding"]["main"] = "0" * 64
        head = DESTINATION.save(server, DESTINATION.review(server, doc))
    with ApiServer(database_url=url) as server:
        before = _dump(path)
        with pytest.raises(ValueError, match="different source"):
            saved_profile(saved_packages(server, head))
        assert _dump(path) == before


def _with_supplement(server, path):
    head, prior = _setup(server)
    doc = supplement_document(prior)
    before = _dump(path)
    preview = DESTINATION.review(server, doc)
    assert preview["saved_head_revision_id"] == head
    assert not any(preview[k] for k in ("invalid", "conflicts", "unresolved", "updates", "unchanged"))
    assert preview["additions"] == [f"{doc.package_id}/{doc.entities[0].source_entity_id}"]
    assert _dump(path) == before
    saved = DESTINATION.save(server, preview)
    packages = saved_packages(server, saved)
    _check_delta(prior, packages, doc)
    assert saved_profile(packages).fingerprint == doc.source_fingerprint
    print("SAMPLE_Q_PROFILE", saved, doc.source_fingerprint, flush=True)
    return saved


def _start(server, path):
    view = _open_tour(server, _with_supplement(server, path))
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


def _check_trial_awards(review, played):
    result = review.result
    qualifying, = (m for m in result.matches if m.draw_type == "qualification")
    winner, = result.qualification_winner_ids
    assert qualifying.winner_player_id == winner
    assert len(result.matches) == len(played) == 4
    for m in result.matches:
        assert m.result_fingerprint == played[m.match_id].fingerprint
    rows = {r.player_id: r for r in review.rows}
    assert len(rows) == len(review.rows) == 5
    assert rows[winner].qualification_points == 17 and rows[winner].main_points > 0
    loser = rows[qualifying.loser_player_id]
    assert (loser.qualification_points, loser.main_points) == (11, 0)
    assert sorted(r.main_points for r in rows.values()) == [0, 30, 30, 60, 120]
    assert sorted(r.qualification_points for r in rows.values()) == [0, 0, 0, 11, 17]
    assert rows[result.champion_player_id].main_points == 120
    assert rows[result.finalist_player_id].main_points == 60
    return rows


def _check_next_week(review, rows, reserve):
    assert review.previous.week.week == 8
    projected = review.candidate
    assert projected.week == review.control.week == ranking_week(position(OFFSET, 9))
    assert projected.previous_fingerprint == review.previous.fingerprint
    control = {r.player_id: r.points for r in review.control.rows}
    assert set(control) == set(rows) | {reserve} and reserve not in rows
    assert len(projected.rows) == len(control) == 6 and sum(control.values()) == 480
    for item in projected.rows:
        _check_counted(item, rows.get(item.player_id), control[item.player_id], review.result.event_id)
    assert sum(r.points for r in projected.rows) == 748
    print("SAMPLE_W9_TRIAL", "480 + 240 + 28 = 748", projected.fingerprint, flush=True)


def _check_counted(item, award, prior, event_id):
    added = tuple(r for r in item.counted_results if r.edition_id == event_id)
    if award is None:
        assert not added and item.points == prior
        return
    assert added == (award,) and item.points == prior + award.points
    assert award.completed_week == ranking_week(position(OFFSET, 8))
    assert award.first_publication_week == ranking_week(position(OFFSET, 9))
    assert award.validity_weeks == 52


def _compare_fields(review, plan):
    prior, after = review_fields(review, plan)
    assert prior.applications_fingerprint == after.applications_fingerprint
    assert prior.ranking_snapshot_fingerprint != after.ranking_snapshot_fingerprint
    before = {r.player_id: r.rank for r in review.control.rows}
    moved = sum(before[r.player_id] != r.rank for r in review.candidate.rows)
    new_main = set(after.direct_main_player_ids) - set(prior.direct_main_player_ids)
    new_q = set(after.qualification_player_ids) - set(prior.qualification_player_ids)
    print("SAMPLE_W9_CUT", "ranks", moved, "new_main", len(new_main), "new_q", len(new_q),
          after.fingerprint, flush=True)
    return prior.fingerprint, after.fingerprint


def _reject_incomplete_results(plan, review, event, played):
    ticket, draw = draw_proposal(plan.ranking, plan.field)
    winner_only = {**event.ranking_points_table, "qualification_winner": 17}
    with pytest.raises(ValueError, match="no frozen point mapping"):
        trial_awards(review.result, winner_only, ticket.draw_seed)
    few = dict(played)
    a, b = tuple(few)[:2]
    few.pop(a)
    with pytest.raises(ValueError, match="four trial matches"):
        trial_facts(draw, few, plan.parent)
    with pytest.raises(ValueError, match="draw node"):
        trial_facts(draw, {**played, a: played[b]}, plan.parent)


def _check_one_trial(trial, event, stream, reverse):
    plan, topology, played, terminal, review = trial
    assert len(played) == len(topology.plans) == 4 and not topology.bye_match_ids
    order = _check_promotion(plan.field, topology, played)
    _check_effects(played, terminal)
    for game in played.values():
        assert game.result.timeline_log and game.result.stamina_log
        assert game.result.rally_log.events and len(game.effects) == 2
    count = sum(len(game.result.rally_log.events) for game in played.values())
    print("SAMPLE_REHEARSAL", reverse, stream, order, count, terminal.fingerprint, flush=True)
    rows = _check_trial_awards(review, played)
    reserve, = plan.field.below_qualification_cut_player_ids
    _check_next_week(review, rows, reserve)
    _reject_incomplete_results(plan, review, event, played)
    cuts = _compare_fields(review, plan)
    seeds = {game.seed for game in played.values()}
    return order, seeds, (terminal.fingerprint, review.candidate.fingerprint, cuts)


def _check_rehearsal(server, _path, *, reverse):
    head = inspect(server)["saved_head_revision_id"]
    event, _ = read_windows(saved_packages(server, head))
    assert event.missing_required_point_stages == ["qualification_winner"]
    anchor, trials = rehearse(server, reverse=reverse)
    proofs, orders, seeds = [], set(), set()
    for stream, trial in enumerate(trials):
        order, current, proof = _check_one_trial(trial, event, stream, reverse)
        orders.add(order)
        proofs.append(proof)
        seeds.update(current)
    assert len(proofs) == 8 and len(seeds) == 32
    assert len({cuts[0] for _, _, cuts in proofs}) == 1
    common_order, = orders
    _check_storage_boundary(server, anchor)
    digest = canonical_hash(proofs)
    print("SAMPLE_W9_SET", reverse, len(proofs), digest, flush=True)
    return common_order, digest


@pytest.mark.pr_critical
@pytest.mark.parametrize("streams", [
    list(range(7)), [*range(7), 6], [1, 0, *range(2, 8)], list(range(9)),
])
def test_projection_rejects_missing_repeated_reordered_or_extra_streams(streams):
    with pytest.raises(ValueError, match="complete ordered set"):
        projection_proof([{"stream": stream} for stream in streams])


def _blocked_transition(server):
    view = inspect(server)
    cmd = command(view, "transition", name="open-0-9")
    denial = post(tour_url(server) + "/preview", cmd, 409)
    reason = "edition_not_terminal:" + EARLY.key
    message = denial["detail"]["message"]
    assert reason in message
    assert view["state"]["week"]["week"] == 8
    assert sum(r["points"] for r in view["state"]["rankings"][-1]["rows"]) == 480
    public = get(server.base_url + "/viewer/runs/run/calendar-tour")
    assert public["official_ranking"]["week"]["week"] == 8
    assert PROJECTION not in json.dumps(public)
    print("SAMPLE_W9_BLOCKED", view["saved_head_revision_id"], message, flush=True)
    return canonical_hash(public["official_ranking"])


def _report_projection(doc, operation):
    payload = doc.entities[0].payload
    assert projection_proof(payload["cases"]) == payload["proof"]
    size = len(doc.model_dump_json().encode())
    print("SAMPLE_W9_PACKAGE", operation, len(payload["cases"]), size,
          doc.source_fingerprint, payload["proof"], flush=True)
    return doc.source_fingerprint, payload["proof"]


def _save_projection(server, path):
    before = _dump(path)
    official = _blocked_transition(server)
    preview, doc = preview_projection(server)
    assert _dump(path) == before
    head = _commit_review(server, path, preview, before)
    assert head != doc.provenance["source_revision"]
    return _report_projection(doc, "save"), official


def _reject_changes(stored, regenerated):
    changed = stored.model_copy(deep=True)
    changed.provenance["source_revision"] = "unrelated-head"
    with pytest.raises(ValueError, match="independent replay"):
        verify_projection(changed, regenerated)
    changed = stored.model_copy(deep=True)
    payload = changed.entities[0].payload
    payload["cases"][4]["points"][0]["main_points"] += 1
    # The summary still matches. The full independently regenerated document must differ.
    assert projection_proof(payload["cases"]) == payload["proof"]
    with pytest.raises(ValueError, match="independent replay"):
        verify_projection(changed, regenerated)


def _restore_projection(server, path):
    stored, regenerated, anchor = restore_projection(server)
    _reject_changes(stored, regenerated)
    _check_storage_boundary(server, anchor)
    official = _blocked_transition(server)
    return _report_projection(stored, "restart"), official


def _trial_process(path, action, sender):
    before = _dump(path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        evidence = action(server, path)
    assert not server.thread.is_alive()
    if action is not _save_projection:
        assert _dump(path) == before
    sender.send(evidence)
    sender.close()


def _trial(context, path, action):
    # Only the parent receives the short outputs. No child receives the other's proof.
    receiver, sender = context.Pipe(duplex=False)
    with receiver, sender:
        child = context.Process(target=_trial_process, args=(path, action, sender))
        child.start()
        child.join()
        assert child.exitcode == 0, (action, child.exitcode)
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
    order, proof = _trial(context, path, partial(_check_rehearsal, reverse=False))
    other, replay = _trial(context, path, partial(_check_rehearsal, reverse=True))
    assert order == other[::-1] and proof == replay
    (saved, archived), original = _trial(context, path, _save_projection)
    (restored, regenerated), official = _trial(context, path, _restore_projection)
    assert saved == restored and archived == regenerated == proof
    assert original == official
