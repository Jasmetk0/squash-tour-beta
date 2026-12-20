"""Real L5 package creation -> Schedule -> public announcement -> cutoff guard."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.native_finals_reservation import BLOCKER
from beta_engine.experiment_gen2.native_finals_admission import DRAW_BLOCKER
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


@pytest.mark.pr_critical
def test_saved_finals_reservation_announces_and_stops_before_unowned_draw(tmp_path):
    scenario = NativeScenario(population=72)
    clock = RunCalendar.from_metadata(scenario.calendar)
    document = synthetic_document(clock)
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
    career = NativeCareer(path, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    ordinary = ("synthetic-portfolio-a", "synthetic-portfolio-b")
    finals = "synthetic-finals"
    with career.serve() as tour:
        tour.review("transition", "cannot-skip", expected=409)
        results = finish_due(tour, 1)
        assert results[0]["stage"] == "schedule"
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
        admissions = finish_due(tour, 10)
        assert len(admissions) == 1
        entry = admissions[0]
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
        admitted = tour.view()
        assert DRAW_BLOCKER in admitted["transition_blockers"]
        assert BLOCKER not in admitted["transition_blockers"]
        public = admitted["entry_portfolio"]["finals"]
        assert public["participants"] == selected
        assert all("tie_break_token" not in row for row in public["race"])
        assert not admitted.get("pending_auto_entry")
        tour.review("draw", "cannot-bypass-native-group-adoption", edition_id=finals, expected=409)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == admitted["saved_head_revision_id"]
        assert DRAW_BLOCKER in tour.view()["transition_blockers"]
        assert tour.view()["entry_portfolio"]["finals"] == public
        assert not tour.view().get("pending_auto_entry")
    assert career.audit()["head"] == admitted["saved_head_revision_id"]
