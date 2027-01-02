"""One real configured W52 Qualification week and a distinct Main week."""

from dataclasses import dataclass

import pytest

from tests.api.test_gen2_native_qmain_composition import play_rounds
from tests.support.gen2_native_qmain import (
    CompositionCase, players_in, published_professionals, same_sporting_state,
)

CROSS_KIND = "native_qmain_edition.v3"
CROSS_ADOPTION = "native_qmain_adoption.v3"


@dataclass(frozen=True)
class CrossWeekCompositionCase(CompositionCase):
    def category(self):
        doc = super().category()
        entity = doc["entities"][0]
        entity["entity_kind"] = CROSS_KIND
        entity["entity_schema_version"] = 3
        payload = entity["payload"]
        payload["schema_version"] = CROSS_KIND
        payload["qualification_week"] = dict(payload["week"])
        payload["week"] = {**payload["week"], "week": 5}
        payload["main_slots"] = [1, 2]
        return doc


@pytest.mark.smoke
def test_native_w52_cross_week_qmain_retains_actual_q_winner_over_transition_and_cold_restart(tmp_path):
    case = CrossWeekCompositionCase(
        "synthetic-cross-week-w52", main=4, qualification=4, qualifier_spots=1, main_seed_count=1,
    )
    event = case.edition_id
    career = case.create(tmp_path, confirm_changed_source=True)

    with career.serve() as tour:
        tour.step("transition", "before-adoption")
        initial = tour.save()
        entrants = published_professionals(initial)[:case.entrants]
        assert len(entrants) == case.entrants
        tour.step("create-edition", "review-cross-week-plan", data={
            "schema_version": CROSS_ADOPTION, "edition_id": event, "player_ids": entrants,
        })
        tour.save()
        tour.step("transition", "announce-w3")
        announced = tour.save()
        assert event in announced["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]
        tour.review("next-slot", "blocks-in-announcement-week", expected=409)
        tour.step("transition", "open-qualification-w4")
        qstart = tour.save()
        assert qstart["state"]["week"]["week"] == 4
        blocked = tour.review("transition", "cannot-skip-all-qualification", expected=409)
        assert f"cross_week_qualification_incomplete:{event}" in str(blocked)

        first_q, q_field = play_rounds(tour, event, (2,), first_slot=1, phase="qualification")
        assert len(q_field) == 4
        partial = tour.save()
        blocked = tour.review("transition", "cannot-skip-last-qualification", expected=409)
        assert f"cross_week_qualification_incomplete:{event}" in str(blocked)

    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == partial["saved_head_revision_id"]
        same_sporting_state(tour.view(), partial)
        q_final, _ = play_rounds(tour, event, (1,), first_slot=2, phase="qualification")
        completed_q = tour.save()
        assert completed_q["next_slot"] is None
        tour.review("next-slot", "main-is-not-in-q-week", expected=409)
        tour.review("confirm-result", "q-alone-is-not-edition-completion", edition_id=event, expected=409)
        tour.step("transition", "open-main-w5")
        opening_main = tour.save()
        assert opening_main["state"]["week"]["week"] == 5
        assert opening_main["next_slot"]["number"] == 1

    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == opening_main["saved_head_revision_id"]
        same_sporting_state(tour.view(), opening_main)
        main_ids, main_field = play_rounds(tour, event, (2, 1), first_slot=1, phase="main")
        played = tour.save()
        matches = {m["match_id"]: m for m in played["edition_evidence"][event]["matches"]}
        assert set(matches) == {*first_q, *q_final, *main_ids} and len(matches) == 6
        assert all(m["rally_count"] > 0 for m in matches.values())
        assert all(matches[mid]["week"]["week"] == 4 for mid in (*first_q, *q_final))
        assert all(matches[mid]["week"]["week"] == 5 for mid in main_ids)
        assert [matches[mid]["slot"] for mid in (*first_q, *q_final)] == [1, 1, 2]
        assert [matches[mid]["slot"] for mid in main_ids] == [1, 1, 2]
        assert players_in([matches[m] for m in first_q]) == q_field
        qualifier = matches[q_final[0]]["winner_player_id"]
        assert qualifier in q_field
        assert main_field == set(entrants) - (q_field - {qualifier})
        tour.step("confirm-result", "confirm-at-main-terminal", edition_id=event)
        confirmed = tour.save()
        assert not any(
            row["edition_id"] == event
            for player in confirmed["state"]["rankings"][-1]["rows"]
            for row in player["counted_results"]
        )
        tour.step("transition", "publish-only-after-main-w6")
        published = tour.save()
        assert published["state"]["week"]["week"] == 6
        ranking = published["state"]["rankings"][-1]["rows"]
        counted = {
            r["player_id"]: r for row in ranking for r in row["counted_results"]
            if r["edition_id"] == event
        }
        assert set(counted) == set(entrants)
        assert all(r["completed_week"]["week"] == 5 for r in counted.values())
        assert all(r["first_publication_week"]["week"] == 6 and r["validity_weeks"] == 52
                   for r in counted.values())
        assert counted[qualifier]["qualification_points"] == 7
        assert all(counted[p]["main_points"] == 0 for p in q_field - {qualifier})
        assert counted[matches[main_ids[-1]]["winner_player_id"]]["main_points"] == 100

    with career.serve() as tour:
        same_sporting_state(tour.view(), published)
        closed_matches = {m["match_id"]: m for m in tour.full_view()["edition_evidence"][event]["matches"]}
        assert closed_matches == matches
        assert tour.lineage()["native_root_revision_id"] == career.root

    child = "cross-week-restored-child"
    career.fork(branch=child, revision="cross-week-fork")
    with career.serve(branch=child) as tour:
        qhead = completed_q["saved_head_revision_id"]
        tour.restore(qhead)
        same_sporting_state(tour.view(), completed_q)
        tour.step("transition", "child-open-main-from-owned-q")
        tour.save()
        ids, participants = play_rounds(tour, event, (2,), first_slot=1, phase="child-main")
        assert participants == main_field and ids == main_ids[:2]
        child_head = tour.save()["saved_head_revision_id"]

    source_audit = career.audit()
    child_audit = career.audit(branch=child)
    assert source_audit["head"] == published["saved_head_revision_id"] and source_audit["steps"] == 11
    assert child_audit["head"] == child_head and child_audit["steps"] == 13
