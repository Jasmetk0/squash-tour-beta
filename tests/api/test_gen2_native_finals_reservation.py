"""Real L5 package creation through actual Finals group/KO execution and publication."""
from contextlib import closing
import json
import subprocess

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.native_finals_reservation import BLOCKER
from beta_engine.experiment_gen2.native_finals_admission import DRAW_BLOCKER
from tests.api.test_gen2_native_entry_portfolio import finish_due
from beta_engine.experiment_gen2.native_finals_reservation import CHRONOLOGICAL_ORDER
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document, later_season_document
from tests.support.gen2_http import invoke, run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


@pytest.mark.parametrize("continue_season,chronological", [
    pytest.param(False, False, marks=pytest.mark.pr_critical, id="restore"),
    pytest.param(True, False, marks=pytest.mark.smoke, id="season"),
    pytest.param(True, True, marks=pytest.mark.smoke, id="chronological"),
])
def test_saved_finals_reservation_admission_draw_play_publish_and_replay(tmp_path, continue_season, chronological):
    scenario = NativeScenario(population=72)
    clock = RunCalendar.from_metadata(scenario.calendar)
    document = (later_season_document(clock, chronological=chronological) if continue_season
                else synthetic_document(clock))
    later = "synthetic-portfolio-later"
    source = tmp_path / "source.json"
    source.write_text(document.model_dump_json(), encoding="utf-8")
    path = tmp_path / "career.sqlite"
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", scenario.population, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", 2)
    preview = run_cli(*args)
    assert preview["preview_only"] and not path.exists()
    assert preview["edition_package"]["schema_version"] == "native_entry_portfolio_source.v2"
    assert preview["edition_package"]["finals"]["edition_id"] == "synthetic-finals"
    assert preview["edition_package"]["finals"].get("portfolio_order_policy") == (
        CHRONOLOGICAL_ORDER if chronological else None)
    career = NativeCareer(path, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    ordinary = ("synthetic-portfolio-a", "synthetic-portfolio-b")
    finals = "synthetic-finals"
    with career.serve() as tour:
        tour.review("transition", "cannot-skip", expected=409)
        results = finish_due(tour, 1)
        assert results[0]["stage"] == "schedule"
        if chronological:
            assert results[0]["scheduled_edition_ids"] == [*ordinary, finals, later]
        assert results[0]["finals_reservation_fingerprint"] == preview["edition_package"]["finals"]["reservation_fingerprint"]
        schedule_head = tour.view()["saved_head_revision_id"]
        # A manual field/draw route cannot bypass the Race reservation, even
        # while the reserved tournament is still in the future.
        tour.review("draw", "manual-final-draw", edition_id=finals, expected=409)
        tour.step("transition", "open-w2")
        announced = tour.save()
        assert set(announced["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]) == {*ordinary, finals}
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == announced["saved_head_revision_id"]
        # Verify the reservation survived restart and does not become an ordinary
        # Main or Q application target.
        assert {row["edition_id"] for row in tour.view()["entry_portfolio"]["edition_lists"]} == set(ordinary)
        for week in range(2, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        for slot in range(1, 9):
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"slot-{slot}")
            tour.save()
        for edition in ordinary:
            tour.step("confirm-result", f"confirm-{edition}", edition_id=edition)
            tour.save()
        tour.step("transition", "publish-w10-cutoff")
        cutoff = tour.save()
        assert cutoff["saved_head_revision_id"] != schedule_head
        assert BLOCKER in cutoff["transition_blockers"]
        assert BLOCKER in str(tour.review("transition", "cannot-cross-cutoff", expected=409))
        tour.review("draw", "cannot-invent-finalists", edition_id=finals, expected=409)
        tour.review("next-slot", "cannot-play-without-draw", expected=409)
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "finals-admission"
        tour.review("resolve-live-entry", due["command_id"],
                    data={**due["data"], "player_ids": ["invented"]}, expected=409)
        reviewed_admission = tour.review("resolve-live-entry", due["command_id"], data=due["data"])
        before = tour.view()["entry_portfolio"]
        entry = tour.execute(reviewed_admission)["entry"]
        assert tour.view()["entry_portfolio"] == before
        admitted = tour.save()
        admission = entry["admission"]
        assert admission["source_saved_head"] == cutoff["saved_head_revision_id"]
        assert admission["race"]["eligible_result_count"] == 14
        selected = admission["selection"]["participants"]
        assert len(selected) == len({row["player_id"] for row in selected}) == 8
        assert [row["seed"] for row in selected] == list(range(1, 9))
        assert admission["direct_winners"][0][0] == ordinary[0]
        champion_id = admission["direct_winners"][0][1]
        assert next(row for row in selected if row["player_id"] == champion_id)["qualification_source"] == "direct_entry"
        assert admission["configuration"]["cutoff_official_ranking_fingerprint"] == cutoff["state"]["transitions"][-1]["ranking_fingerprint"]
        assert DRAW_BLOCKER in admitted["transition_blockers"]
        assert BLOCKER not in admitted["transition_blockers"]
        public = admitted["entry_portfolio"]["finals"]
        assert public["participants"] == selected
        assert all("tie_break_token" not in row for row in public["race"])
        assert admitted["pending_auto_entry"]["stage"] == "finals-draw"
        tour.review("draw", "cannot-bypass-native-group-adoption", edition_id=finals, expected=409)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == admitted["saved_head_revision_id"]
        assert DRAW_BLOCKER in tour.view()["transition_blockers"]
        assert tour.view()["entry_portfolio"]["finals"] == public
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "finals-draw"
        tour.review("resolve-live-entry", due["command_id"], data={**due["data"], "seed": 999}, expected=409)
        draw_receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert draw_receipt["entry"]["admission_fingerprint"] == entry["admission_fingerprint"]
        assert {s["player_id"] for s in draw_receipt["draw"]["topology"]["group_slots"]} == {p["player_id"] for p in selected}
        assert tour.view()["entry_portfolio"]["finals"]["draw_status"] == "admission_saved"
        tour.review("next-slot", "no-unsaved-final-draw", expected=409)
        drawn = tour.save()
        assert drawn["entry_portfolio"]["finals"]["draw_status"] == "draw_saved"
        assert not drawn.get("pending_auto_entry")
        assert DRAW_BLOCKER not in drawn["transition_blockers"]
        tour.review("confirm-result", "cannot-confirm-unplayed-final", edition_id=finals, expected=409)
        tour.review("transition", "cannot-skip-finals", expected=409)
        assert drawn["next_slot"]["number"] == 1 and drawn["next_slot"]["remaining"] == 4
        first = tour.step("next-match", "finals-first-match")
        assert len(first["match_ids"]) == 1
        partial = tour.save()
        assert partial["next_slot"]["remaining"] == 3
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == partial["saved_head_revision_id"]
        assert tour.view()["next_slot"]["remaining"] == 3
        match_ids = list(first["match_ids"])
        for slot, count in ((1, 3), (3, 4), (5, 4), (7, 2), (9, 1)):
            view = tour.view()
            assert view["next_slot"]["number"] == slot
            receipt = tour.step("next-slot", f"finals-slot-{slot}")
            assert len(receipt["match_ids"]) == count
            match_ids.extend(receipt["match_ids"])
            if slot == 1:
                first_remainder = receipt
            tour.save()
        assert len(match_ids) == len(set(match_ids)) == 15
        terminal = receipt["completed_editions"][finals]
        awards = terminal["prepared_awards"]
        assert len(awards) == 8 and {a["player_id"] for a in awards} == {p["player_id"] for p in selected}
        assert sum(a["group_points"] for a in awards) == 12 * 7
        assert sum(a["knockout_points"] for a in awards) == 100 + 60 + 2 * 30
        assert all(a["main_points"] == a["group_points"] + a["knockout_points"] for a in awards)
        assert next(a for a in awards if a["player_id"] == terminal["winner_player_id"])["reached_stage"] == "champion"
        confirmed = tour.step("confirm-result", "confirm-finals", edition_id=finals)
        assert len(confirmed["results"]) == 8
        tour.save()
        tour.step("transition", "publish-finals-w11")
        published = tour.save()
        points = {r["player_id"]: r["main_points"] for row in published["state"]["rankings"][-1]["rows"]
                  for r in row["counted_results"] if r["edition_id"] == finals}
        assert points == {a["player_id"]: a["main_points"] for a in awards}
        assert published["entry_portfolio"]["finals"]["participants"] == selected
    if chronological:
        # Exactly three completed Editions already belong to the closed
        # prefix at W11; the distant next-season reservation cannot pin them
        # or their 15 Finals matches in the active sporting window.
        from beta_engine.experiment_gen2.l5store import L5Store
        with closing(L5Store(path, run_id=career.run)) as store:
            head, root = store.branch_head(career.run, career.source)
            assert head == published["saved_head_revision_id"]
            summary = store.get_json(store.read_header(career.run, head, root)["summary"])
            assert summary["closed"]["tour.editions"]["base"] == 3
            assert summary["closed_played"] >= 15
            assert summary["closed"]["cp.events"]["base"] > 0
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
        assert tour.view()["entry_portfolio"]["finals"]["participants"] == selected
        assert tour.view()["entry_portfolio"]["finals"]["draw_status"] == "draw_saved"
        if continue_season:
            for week in range(11, 52):
                tour.step("transition", f"open-w{week+1}")
                tour.save()
            tour.step("season-transition", "open-season-two")
            final = tour.save()
            ranking = final["state"]["rankings"][-1]
            assert ranking["week"] == {"season_index": 1, "week": 1}
            ranked_ids = {row["player_id"] for row in ranking["rows"]}
            assert {r["player_id"]: r["main_points"] for row in ranking["rows"]
                    for r in row["counted_results"] if r["edition_id"] == finals} == {
                        pid: value for pid, value in points.items() if pid in ranked_ids
                    }
            assert ranked_ids.intersection(points)
            assert final["entry_portfolio"]["finals"]["participants"] == selected
            # Continue past expiry of the first season's W9 ordinary results.
            # The historical Finals Race must survive both summary pruning and
            # a physical reopen, although these awards no longer rank today.
            for week in range(1, 14):
                finish_due(tour, clock.weeks_per_year + week)
                tour.step("transition", f"open-season-two-w{week+1}")
                final = tour.save()
            for slot in range(1, 5):
                assert tour.view()["next_slot"]["number"] == slot
                tour.step("next-slot", f"later-edition-slot-{slot}")
                tour.save()
            tour.step("confirm-result", "confirm-later", edition_id=later)
            tour.save()
            tour.step("transition", "publish-later-and-prune-old-awards")
            final = tour.save()
            assert final["state"]["rankings"][-1]["week"] == {"season_index": 1, "week": 15}
            expired_ordinary = {r["edition_id"] for row in final["state"]["rankings"][-1]["rows"]
                                for r in row["counted_results"]} & set(ordinary)
            assert not expired_ordinary
            assert final["entry_portfolio"]["finals"]["participants"] == selected
        else:
            tour.restore(partial["saved_head_revision_id"])
            restored = tour.view()
            assert restored["next_slot"] == partial["next_slot"]
            assert restored["entry_portfolio"]["finals"]["participants"] == selected
            assert restored["state"]["rankings"][-1] == partial["state"]["rankings"][-1]
            repeated = tour.step("next-slot", "finals-slot-1-after-restore")
            assert repeated["match_ids"] == first_remainder["match_ids"]
            assert repeated["checkpoint_fingerprint"] == first_remainder["checkpoint_fingerprint"]
            final = tour.save()
    if continue_season:
        from beta_engine.experiment_gen2.l5store import L5Store
        with closing(L5Store(path, run_id=career.run)) as store:
            head, root = store.branch_head(career.run, career.source)
            assert head == final["saved_head_revision_id"]
            summary = store.get_json(store.read_header(career.run, head, root)["summary"])
            assert {entry["edition_id"] for entry in summary["ranking_results"]} == {later}
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
        assert tour.view()["entry_portfolio"]["finals"]["participants"] == selected
    # The full-season acceptance is intentionally separate from the fast
    # critical restore case and may need a longer independent replay timeout.
    audit = (json.loads(subprocess.run(invoke("audit", path, *career.owner()), check=True,
                                       capture_output=True, text=True, timeout=600).stdout)
             if continue_season else career.audit())
    assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
    assert audit["head"] == final["saved_head_revision_id"]


@pytest.mark.smoke
def test_two_finals_in_one_native_career_with_isolated_races_and_replay(tmp_path):
    from beta_engine.experiment_gen2.l5store import L5Store
    from tests.experiment_gen2.test_native_finals_reservation import two_finals_document

    scenario = NativeScenario(population=72)
    clock = RunCalendar.from_metadata(scenario.calendar)
    source = tmp_path / "source.json"
    source.write_text(two_finals_document(clock).model_dump_json(), encoding="utf-8")
    path = tmp_path / "career.sqlite"
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", scenario.population, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", 2)
    review = run_cli(*args)
    assert review["edition_package"]["schema_version"] == "native_entry_portfolio_source.v3"
    reservations = review["edition_package"]["finals_reservations"]
    assert [r["edition_id"] for r in reservations] == ["synthetic-finals", "synthetic-finals-second"]
    career = NativeCareer(path, run_cli(*args, "--confirm", review["preview_fingerprint"]))
    first_editions = ("synthetic-portfolio-a", "synthetic-portfolio-b")
    later = "synthetic-portfolio-later"
    seen_matches, frozen = set(), {}

    def transition(tour, command, action="transition"):
        tour.step(action, command)
        return tour.save()

    def play_slots(tour, prefix, slots):
        match_ids = []
        for slot in slots:
            assert tour.view()["next_slot"]["number"] == slot
            answer = tour.step("next-slot", f"{prefix}-slot-{slot}")
            match_ids.extend(answer["match_ids"])
            tour.save()
        assert len(match_ids) == len(set(match_ids))
        assert not seen_matches.intersection(match_ids)
        seen_matches.update(match_ids)
        return match_ids

    def play_finals(tour, index, week, expected_sources):
        eid = reservations[index]["edition_id"]
        before = tour.view()["entry_portfolio"]["finals_reservations"]
        assert len(before) == index
        assert BLOCKER in tour.view()["transition_blockers"]
        assert tour.view()["pending_auto_entry"]["stage"] == "finals-admission"
        tour.review("draw", f"manual-{eid}", edition_id=eid, expected=409)
        tour.review("transition", f"skip-{eid}", expected=409)
        results = finish_due(tour, week)
        assert [r["stage"] for r in results] == ["finals-admission", "finals-draw"]
        admission = results[0]["admission"]
        assert admission["reservation_fingerprint"] == reservations[index]["reservation_fingerprint"]
        assert admission["configuration"]["target_season_index"] == index
        assert admission["configuration"]["finals_event_id"] == eid
        assert {winner[0] for winner in admission["direct_winners"]} == {expected_sources[0]}
        assert admission["race"]["eligible_result_count"] == 7 * len(expected_sources)
        public = tour.view()["entry_portfolio"]["finals_reservations"]
        assert public[:index] == before
        assert public[index]["edition_id"] == eid
        assert public[index]["participants"] == admission["selection"]["participants"]
        assert public[index]["draw_status"] == "draw_saved"
        assert len(play_slots(tour, eid, (1, 3, 5, 7, 9))) == 15
        confirmed = tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
        assert len(confirmed["results"]) == 8
        tour.save()
        frozen[eid] = public[index]
        return transition(tour, f"publish-{eid}")

    with career.serve() as tour:
        schedule = finish_due(tour, 1)[0]
        assert schedule["finals_reservation_fingerprints"] == {
            r["edition_id"]: r["reservation_fingerprint"] for r in reservations}
        assert schedule["scheduled_edition_ids"] == [*first_editions, "synthetic-finals", later, "synthetic-finals-second"]
        for week in range(1, 9):
            if week > 1:
                finish_due(tour, week)
            transition(tour, f"s0-open-{week+1}")
        play_slots(tour, "s0-ordinary", range(1, 9))
        for eid in first_editions:
            tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
            tour.save()
        transition(tour, "s0-cutoff")
        first = play_finals(tour, 0, 10, first_editions)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == first["saved_head_revision_id"]
        assert tour.view()["entry_portfolio"]["finals_reservations"] == [frozen["synthetic-finals"]]
        for week in range(11, 52):
            transition(tour, f"s0-open-{week+1}")
        transition(tour, "s1-open-1", action="season-transition")
        for week in range(1, 14):
            finish_due(tour, 52 + week)
            transition(tour, f"s1-open-{week+1}")
        play_slots(tour, "s1-ordinary", range(1, 5))
        tour.step("confirm-result", "confirm-later", edition_id=later)
        tour.save()
        cutoff = transition(tour, "s1-cutoff")
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == cutoff["saved_head_revision_id"]
        final = play_finals(tour, 1, 52 + 15, (later,))
        assert final["entry_portfolio"]["finals_reservations"] == list(frozen.values())
        assert not ({row["edition_id"] for row in final["entry_portfolio"]["finals_reservations"]} & set(first_editions))
    with closing(L5Store(path, run_id=career.run)) as store:
        head, root = store.branch_head(career.run, career.source)
        assert head == final["saved_head_revision_id"]
        summary = store.get_json(store.read_header(career.run, head, root)["summary"])
        assert summary["closed"]["tour.editions"]["base"] == 5
        assert summary["closed_played"] >= 30
        assert {entry["edition_id"] for entry in summary["ranking_results"]} == {later, "synthetic-finals-second"}
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
        assert tour.view()["entry_portfolio"]["finals_reservations"] == list(frozen.values())
    audit = json.loads(subprocess.run(invoke("audit", path, *career.owner()), check=True,
                                      capture_output=True, text=True, timeout=600).stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
    assert audit["head"] == final["saved_head_revision_id"]
