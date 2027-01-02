"""Actual W52 season transitions, recurring pairs, point expiry and recovery."""

import json

import pytest

from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tests.support.gen2_native_qmain import (
    ADOPTION, CompositionCase, published_professionals, same_sporting_state,
)

GROUPS = (
    ("synthetic-campaign-a-2030", "synthetic-campaign-b-2030"),
    ("synthetic-campaign-a-2031", "synthetic-campaign-b-2031"),
)


def _campaign_root(tmp_path):
    scenario = NativeScenario(name="Generated W52 recurring Qualification", population=32, seasons=3)
    fixtures = {
        event: CompositionCase(event, main=4, qualification=4, qualifier_spots=1, main_seed_count=1)
        for group in GROUPS for event in group
    }
    doc = fixtures[GROUPS[0][0]].category()
    doc["package_id"] = "generated-synthetic-w52-two-season"
    doc["entities"] = []
    for season, group in enumerate(GROUPS):
        for event in group:
            entity = fixtures[event].category()["entities"][0]
            entity["payload"]["week"] = {
                "calendar": scenario.calendar, "season_index": season, "week": 4 + season,
            }
            entity["payload"]["announcement_week"] = {
                "calendar": scenario.calendar, "season_index": season, "week": 3 + season,
            }
            doc["entities"].append(entity)
    path, source = tmp_path / "campaign.sqlite", tmp_path / "campaign.json"
    with source.open("x", encoding="utf-8") as file:
        json.dump(doc, file, sort_keys=True)
    args = (
        "create", path, "--name", scenario.name, "--world", "official_fax_world",
        "--players", scenario.population, "--seed", scenario.seed, "--year", scenario.year,
        "--weeks", scenario.width, "--offset", scenario.offset, "--seasons", scenario.seasons,
        "--edition-package", source,
    )
    preview = run_cli(*args)
    assert preview["preview_only"] and not any(tmp_path.glob("campaign.sqlite*"))
    proof = preview["edition_package"]
    assert proof["schema_version"] == "native_qmain_two_season_source.v1"
    assert proof["package_id"] == doc["package_id"]
    assert [g["season_index"] for g in proof["groups"]] == [0, 1]
    assert [tuple(e["edition_id"] for e in g["editions"]) for g in proof["groups"]] == list(GROUPS)
    opened = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    assert opened == {**preview, "preview_only": False, "root": opened["root"]}
    return NativeCareer(path, opened)


def _position(view):
    week = view["state"]["week"]
    return week["season_index"], week["week"]


def _advance_to(tour, season, week, view=None):
    """Advance the actual native calendar, including immutable Save at every week."""
    view = tour.view() if view is None else view
    expected = (season, week)
    for _ in range(110):
        current = _position(view)
        if current == expected:
            return view
        assert current < expected
        year, cursor = current
        action = "season-transition" if cursor == 52 else "transition"
        tour.step(action, f"advance-{year}-{cursor}")
        view = tour.save()
    raise AssertionError(f"Native campaign never reached {expected}")


def _approve_pair(tour, season, view):
    assert _position(view) == (season, 2 + season)
    events = GROUPS[season]
    adults = {row["player_id"] for row in view["players"] if row["age"] <= 41}
    entrants = [p for p in published_professionals(view) if p in adults][:14]
    assert len(entrants) == 14
    groups = {events[0]: entrants[:7], events[1]: entrants[7:]}
    for event, roster in groups.items():
        tour.step("create-edition", f"approve-{event}", data={
            "schema_version": ADOPTION, "edition_id": event, "player_ids": roster,
        })
        tour.save()
    return groups


def _play_and_confirm_pair(tour, groups):
    for slot, per_edition in enumerate((2, 1, 2, 1), 1):
        next_slot = tour.view()["next_slot"]
        assert next_slot["number"] == slot and not next_slot["conflicts"]
        rows = next_slot["matches"]
        assert len(rows) == per_edition * len(groups)
        assert all(sum(row["edition_id"] == e for row in rows) == per_edition for e in groups)
        result = tour.step("next-slot", f"{next(iter(groups))}-play-slot-{slot}")
        assert set(result["match_ids"]) == {row["match_id"] for row in rows}
    tour.save()
    for event in groups:
        tour.step("confirm-result", f"confirm-{event}", edition_id=event)
        tour.save()


def _counted(view):
    return {
        (row["player_id"], award["edition_id"]):
        (award["qualification_points"], award["main_points"])
        for row in view["state"]["rankings"][-1]["rows"]
        for award in row["counted_results"]
    }


def _check_award_set(view, fields):
    rows = _counted(view)
    assert set(rows) == {(pid, event) for event, entrants in fields.items() for pid in entrants}
    assert all(sum(item) > 0 for item in rows.values())
    for event in fields:
        awarded = {player: score for (player, key), score in rows.items() if key == event}
        assert sorted(score[0] for score in awarded.values()) == [0, 0, 0, 1, 1, 2, 7]
        assert sorted(score[1] for score in awarded.values()) == [0, 0, 0, 30, 30, 60, 100]


@pytest.mark.smoke
def test_native_w52_recurring_qmain_to_s3_with_real_expiry_and_older_saved_restore(tmp_path):
    career = _campaign_root(tmp_path)
    with career.serve() as tour:
        fields_s1 = _approve_pair(tour, 0, _advance_to(tour, 0, 2))
        _advance_to(tour, 0, 4)
        _play_and_confirm_pair(tour, fields_s1)
        _advance_to(tour, 0, 5)
        first = tour.full_view()
        _check_award_set(first, fields_s1)
        first_saved = first["saved_head_revision_id"]

        fields_s2 = _approve_pair(tour, 1, _advance_to(tour, 1, 3))
        still_valid = _advance_to(tour, 1, 4)
        assert still_valid["saved_completed_seasons"] == [0]
        assert _counted(still_valid) == _counted(first)
        _advance_to(tour, 1, 5)
        old_expires = tour.full_view()
        # One deliberately staggered week: prior W5 publication is now exactly
        # 52 weeks old; the new W5 Main has not yet been played or published.
        assert _counted(old_expires) == {}
        assert all(row["points"] == 0 for row in old_expires["state"]["rankings"][-1]["rows"])
        contributions = [
            r for rows in old_expires["contributions"].values() for r in rows
            if r["edition_id"] in GROUPS[0]
        ]
        assert len(contributions) == 14 and all(r["status"] == "expired" for r in contributions)

        _play_and_confirm_pair(tour, fields_s2)
        second = _advance_to(tour, 1, 6)
        _check_award_set(second, fields_s2)
        _advance_to(tour, 2, 2)
        season3 = tour.full_view()
        season3_head = season3["saved_head_revision_id"]
        assert season3["saved_completed_seasons"] == [0, 1]
        assert _counted(season3) == _counted(second)
        matches = {e: len(rows["matches"]) for e, rows in season3["edition_evidence"].items()}
        assert matches == {event: 6 for group in GROUPS for event in group}

    with career.serve() as tour:
        same_sporting_state(tour.full_view(), season3)
        assert tour.view()["saved_completed_seasons"] == [0, 1]
        assert tour.lineage()["total_count"] > 104
        assert tour.lineage()["native_root_revision_id"] == career.root
        assert tour.revision(first_saved)["revision_id"] == first_saved

    child = "campaign-first-points-restore"
    career.fork(branch=child, revision="campaign-s3-fork")
    with career.serve(branch=child) as tour:
        restored_head = tour.restore(first_saved)["saved_revision"]["revision_id"]
        same_sporting_state(tour.full_view(), first)
        assert _counted(tour.view()) == _counted(first)
    with career.serve(branch=child) as tour:
        assert tour.view()["saved_head_revision_id"] == restored_head
        assert _position(tour.view()) == (0, 5)
        _check_award_set(tour.view(), fields_s1)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == season3_head
        tour.revision(restored_head, expected=409)

    main_audit = career.audit()
    restore_audit = career.audit(branch=child)
    # 105 real transitions, then 4 adoptions/4 confirmations/8 global slots.
    assert main_audit["head"] == season3_head and main_audit["steps"] == 121
    assert restore_audit["head"] == restored_head and restore_audit["steps"] == 121
