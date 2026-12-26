"""A complete Finals group tie waits for the Admin and keeps the decision (Master 15.14)."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document
from tests.support.gen2_group_tie import forced_group_tie, fork
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario

FINALS = "synthetic-finals"
BLOCKER = f"group_tie_resolution_required:{FINALS}"


def drawn_finals(tmp_path, *, seed=802, create=run_cli):
    """An ordinary career up to the Saved draw of its Finals."""
    scenario = NativeScenario(population=72)
    source = tmp_path / "source.json"
    source.write_text(synthetic_document(RunCalendar.from_metadata(scenario.calendar)).model_dump_json(), encoding="utf-8")
    path = tmp_path / "career.sqlite"
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", scenario.population, "--seed", seed,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", 2)
    career = NativeCareer(path, create(*args, "--confirm", create(*args)["preview_fingerprint"]))
    return advance_to_finals(career)


def advance_to_finals(career):
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}")
            tour.save()
        for slot in range(1, 9):
            tour.step("next-slot", f"slot-{slot}")
            tour.save()
        for edition in ("synthetic-portfolio-a", "synthetic-portfolio-b"):
            tour.step("confirm-result", f"confirm-{edition}", edition_id=edition)
            tour.save()
        tour.step("transition", "publish-w10-cutoff")
        tour.save()
        finish_due(tour, 10)
    return career


def group_rows(view, tie):
    group = next(g for g in view["groups"][FINALS]["standings"]["groups"] if g["group_index"] == tie["group_index"])
    return [row["player_id"] for row in sorted(group["rows"], key=lambda row: row["position"])]


def semifinalists(view):
    return {p for m in view["next_slot"]["matches"] for p in (m["player_a_id"], m["player_b_id"])}


def finish(tour, name):
    for slot in (7, 9):
        assert tour.view()["next_slot"]["number"] == slot
        receipt = tour.step("next-slot", f"{name}-slot-{slot}")
        tour.save()
    tour.step("confirm-result", f"{name}-confirm", edition_id=FINALS)
    tour.save()
    tour.step("transition", f"{name}-open-w11")
    return receipt["completed_editions"][FINALS], tour.save()


@pytest.mark.smoke
def test_complete_group_tie_waits_for_the_admin_through_save_restart_replay_restore_and_fork(tmp_path, monkeypatch):
    career = drawn_finals(tmp_path)
    with forced_group_tie(monkeypatch, tmp_path / "seeds"):
        with career.serve() as tour:
            for slot in (1, 3):
                tour.step("next-slot", f"finals-slot-{slot}")
                tour.save()
            tour.step("next-slot", "finals-slot-5")
            unsaved = tour.view()
            tie = unsaved["groups"][FINALS]["tie_case"]
            assert len(tie["player_ids"]) == 3 and tie["reason"] == "automatic_tie_breaks_exhausted"
            order = tie["player_ids"][::-1]

            def refused(name, data, edition_id=FINALS):
                tour.review("resolve-group-tie", name, edition_id=edition_id, data=data, expected=409)

            # A decision belongs to Saved results only.
            refused("unsaved-results", {"case": tie, "ordered_player_ids": order})
            tied = tour.save()
        with career.serve() as tour:
            view = tour.view()
            assert view["saved_head_revision_id"] == tied["saved_head_revision_id"]
            # The case is visible and nothing picks an order: play, confirmation and the week wait.
            assert view["groups"][FINALS]["tie_case"] == tie
            assert view["next_slot"]["blockers"] == [BLOCKER]
            tour.review("next-slot", "cannot-play-on", expected=409)
            tour.review("next-match", "cannot-play-one", expected=409)
            tour.review("confirm-result", "cannot-confirm", edition_id=FINALS, expected=409)
            tour.review("transition", "cannot-skip", expected=409)
            outsider = next(s["player_id"] for s in view["entry_portfolio"]["finals"]["participants"]
                            if s["player_id"] not in order)
            refused("incomplete", {"case": tie, "ordered_player_ids": order[:2]})
            refused("repeated", {"case": tie, "ordered_player_ids": [order[0], order[0], order[1]]})
            refused("outsider", {"case": tie, "ordered_player_ids": [*order[:2], outsider]})
            refused("no-order", {"case": tie})
            refused("foreign-case", {"case": {**tie, "group_index": 2}, "ordered_player_ids": order})
            refused("other-edition", {"case": tie, "ordered_player_ids": order}, "synthetic-portfolio-a")

            decision = tour.step("resolve-group-tie", "admin-decides", edition_id=FINALS,
                                 data={"case": tie, "ordered_player_ids": order})["decision"]["decision"]
            assert decision["ordered_player_ids"] == order and decision["admin_reason"]
            draft = tour.view()
            assert not draft["saved"] and draft["groups"][FINALS]["tie_case"] is None
        with career.serve() as tour:
            # The executed, not yet Saved decision survives a restart.
            recovered = tour.view()
            assert recovered["tour_fingerprint"] == draft["tour_fingerprint"] and not recovered["saved"]
            assert recovered["groups"] == draft["groups"]
            decided = tour.save()
            [recorded] = decided["groups"][FINALS]["standings"]["admin_tie_resolutions"]
            assert (recorded["ordered_player_ids"], recorded["admin_reason"]) == (order, decision["admin_reason"])
            # Only the tied players are ordered; the fourth one keeps the place that the results gave.
            assert group_rows(decided, tie)[1:] == order
            assert order[0] in semifinalists(decided) and not semifinalists(decided) & set(order[1:])
            tour.review("resolve-group-tie", "twice", edition_id=FINALS,
                        data={"case": tie, "ordered_player_ids": order}, expected=409)
            result, finished = finish(tour, "original")
            assert result["prepared_awards"] and finished["state"]["week"]["week"] == 11
            # The week is closed, yet the case, the order and the reason stay with the tournament.
            assert finished["groups"] == {}
            assert finished["edition_evidence"][FINALS]["group_tie_decisions"] == [decision]
            assert all("group_tie_decisions" not in evidence
                       for eid, evidence in finished["edition_evidence"].items() if eid != FINALS)
        with career.serve() as tour:
            assert tour.view()["saved_head_revision_id"] == finished["saved_head_revision_id"]
        # The replay plays every match again and needs the stored decision to reach the same root.
        assert career.audit()["head"] == finished["saved_head_revision_id"]

        branch = "other-decision"
        fork(career, branch=branch, revision=f"{branch}-v1")
        other = [order[1], order[0], order[2]]
        with career.serve(branch=branch) as tour:
            tour.restore(tied["saved_head_revision_id"])
            restored = tour.view()
            assert restored["groups"][FINALS]["tie_case"] == tie and restored["next_slot"]["blockers"] == [BLOCKER]
            tour.step("resolve-group-tie", "fork-decides", edition_id=FINALS,
                      data={"case": tie, "ordered_player_ids": other})
            changed = tour.save()
            assert group_rows(changed, tie)[1:] == other
            assert other[0] in semifinalists(changed) and order[0] not in semifinalists(changed)
            _, child = finish(tour, "fork")
            # A Restore behind the decision brings back the decision itself.
            tour.restore(decided["saved_head_revision_id"])
            again = tour.view()
            assert again["groups"] == decided["groups"] and semifinalists(again) == semifinalists(decided)
            _, repeated = finish(tour, "again")
        assert career.audit(branch=branch)["head"] == repeated["saved_head_revision_id"]
        assert child["state"]["rankings"][-1] != repeated["state"]["rankings"][-1]
        with career.serve() as tour:
            parent = tour.view()
        assert parent["saved_head_revision_id"] == finished["saved_head_revision_id"]
        assert parent["edition_evidence"] == finished["edition_evidence"]
        assert repeated["edition_evidence"][FINALS]["group_tie_decisions"] == [decision]
        assert child["edition_evidence"][FINALS]["group_tie_decisions"][0]["ordered_player_ids"] == other
