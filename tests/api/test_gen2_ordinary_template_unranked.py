"""Exercise unranked group and playoff matches on a directly created L5 branch."""

import pytest

from tests.api.test_gen2_ordinary_template_finals import _spec
from tests.api.test_gen2_ordinary_template_package import EVENT
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer


def _create_unranked_career(tmp_path):
    db = (tmp_path / "synthetic-unranked.sqlite").absolute()
    args = ("create", db, "--name", "Synthetic unranked W52", "--world", "official_fax_world",
            "--players", "48", "--seed", "802", "--year", "2030", "--weeks", "52",
            "--offset", "1", "--seasons", "2")
    preview = run_cli(*args)
    assert not db.exists()
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    return career


def _draw_unranked(tour, authored, spec):
    tour.step("create-edition", "schedule-unranked", data=authored.model_dump(mode="json"))
    tour.save()
    for week in range(2, 10):
        tour.step("transition", f"open-w{week}")
        view = tour.save()
    ranked = view["state"]["rankings"][-1]["rows"]
    players = [row["player_id"] for row in ranked[:spec.participant_capacity]]
    assert len(players) == spec.participant_capacity == 8
    tour.step("submit", "submit-unranked", edition_id=spec.edition_id, data={"player_ids": players})
    tour.step("approve", "approve-unranked", edition_id=spec.edition_id)
    tour.step("draw", "draw-unranked", edition_id=spec.edition_id)
    tour.save()


def _check_unranked_evidence(view, spec):
    evidence = view["edition_evidence"][spec.edition_id]
    assert len(evidence["matches"]) == 15
    assert all(m["rally_count"] > 0 for m in evidence["matches"])
    assert all(row["main_points"] == row["qualification_points"] == 0 for row in evidence["results"])
    assert all(not row["counted_results"] and row["points"] == 0
               for row in view["state"]["rankings"][-1]["rows"])
    assert not any(row["edition_id"] == spec.edition_id and row["status"] == "counted"
                   for entries in view["contributions"].values() for row in entries)


@pytest.mark.smoke
def test_direct_native_w52_unranked_hybrid_keeps_matches_without_official_contributions(tmp_path):
    career = _create_unranked_career(tmp_path)
    spec = _spec(EVENT, 0, 9, eid="synthetic-unranked-hybrid")
    planned = spec.planned_edition(run_id=career.run, branch_id=career.source, command_id="schedule-unranked")
    group = planned.group_configuration.model_copy(update={"played_group_win_points": 0})
    authored = planned.model_copy(update={"ranked": False, "point_table": {}, "group_configuration": group})
    slots = (*spec.slot_schedule.group_slots, *spec.slot_schedule.knockout_slots)

    with career.serve() as tour:
        _draw_unranked(tour, authored, spec)
        assert tour.view()["next_slot"]["number"] == slots[0]
        tour.step("next-slot", "unranked-first-slot")
        first = tour.save()

    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == first["saved_head_revision_id"]
        for slot in slots[1:]:
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"unranked-slot-{slot}")
            tour.save()
        tour.step("confirm-result", "confirm-unranked", edition_id=spec.edition_id)
        tour.save()
        tour.step("transition", "publish-after-unranked")
        final = tour.save()

    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == final["saved_head_revision_id"]
        _check_unranked_evidence(view, spec)
    assert career.audit()["head"] == final["saved_head_revision_id"]
    print("W52 unranked hybrid groups plus playoff matches=15 counted_awards=0 replay=1", flush=True)
