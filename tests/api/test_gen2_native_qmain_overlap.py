"""Two reviewed W52 editions share GlobalSlots without sharing players."""

import json

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tests.support.gen2_native_qmain import (
    ADOPTION, CompositionCase, complete_match_hashes, published_professionals,
)

EVENTS = ("synthetic-overlap-alpha", "synthetic-overlap-beta")


def _make_paired_category(tmp_path):
    scenario = NativeScenario(name="Two reviewed synthetic W52 Editions", population=32)
    fixtures = [
        CompositionCase(eid, main=4, qualification=4, qualifier_spots=1, main_seed_count=1)
        for eid in EVENTS
    ]
    doc = fixtures[0].category()
    doc["package_id"] = "generated-synthetic-w52-overlap"
    doc["entities"] = [c.category()["entities"][0] for c in fixtures]
    source, db = tmp_path / "overlap.json", tmp_path / "origin.sqlite"
    with source.open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, sort_keys=True)
    args = (
        "create", db, "--name", scenario.name, "--world", "official_fax_world",
        "--players", scenario.population, "--seed", scenario.seed, "--year", scenario.year,
        "--weeks", scenario.width, "--offset", scenario.offset, "--seasons", scenario.seasons,
        "--edition-package", source,
    )
    preview = run_cli(*args)
    assert preview["preview_only"] and not any(tmp_path.glob("origin.sqlite*"))
    assert preview["edition_package"]["package_id"] == doc["package_id"]
    evidence = preview["edition_package"]
    assert evidence["schema_version"] == "native_qmain_pair_source.v1"
    assert tuple(row["edition_id"] for row in evidence["editions"]) == EVENTS
    assert len({row["edition_fingerprint"] for row in evidence["editions"]}) == 2
    saved = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    assert saved == {**preview, "preview_only": False, "root": saved["root"]}
    return NativeCareer(db, saved)


def _prepare_two(career):
    with career.serve() as tour:
        tour.step("transition", "enter-w2")
        start = tour.save()
        players = published_professionals(start)
        assert len(players) >= 14
        fields = {EVENTS[0]: players[:7], EVENTS[1]: players[7:14]}

        def data(event, entries):
            return {"schema_version": ADOPTION, "edition_id": event, "player_ids": entries}

        tour.step("create-edition", "review-alpha-owned-field", data=data(EVENTS[0], fields[EVENTS[0]]))
        tour.save()
        blocked = tour.review("transition", "cannot-omit-reviewed-beta", expected=409)
        assert f"configured_pair_saved_approval_required:{EVENTS[1]}" in str(blocked)
        invalid = [fields[EVENTS[0]][0], *fields[EVENTS[1]][1:]]
        overlap = tour.review("create-edition", "cannot-double-book-player",
                              data=data(EVENTS[1], invalid), expected=409)
        assert "cannot double-book a player" in str(overlap)
        tour.step("create-edition", "review-beta-disjoint-field", data=data(EVENTS[1], fields[EVENTS[1]]))
        tour.save()
        tour.step("transition", "announce-both-w3")
        announced = tour.save()
        announced_ids = announced["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]
        assert set(announced_ids) == set(EVENTS)
        tour.step("transition", "open-both-w4")
        ready = tour.save()
        assert ready["state"]["week"]["week"] == 4
    return fields, ready


def _play_two(career, *, individually):
    all_ids_by_edition = {eid: [] for eid in EVENTS}
    frozen_slots = []
    q_final_ids = {}
    first_main_fields = {}
    with career.serve() as tour:
        for index, count_per_edition in enumerate((2, 1, 2, 1), 1):
            due = tour.view()["next_slot"]
            assert due["number"] == index and not due["conflicts"]
            matches = due["matches"]
            assert len(matches) == 2 * count_per_edition
            frozen_slots.append([row["match_id"] for row in matches])
            for event in EVENTS:
                rows = [r for r in matches if r["edition_id"] == event]
                assert len(rows) == count_per_edition
                all_ids_by_edition[event].extend(row["match_id"] for row in rows)
                if index == 2:
                    q_final_ids[event] = rows[0]["match_id"]
                if index == 3:
                    first_main_fields[event] = {
                        row[k] for row in rows for k in ("player_a_id", "player_b_id")
                    }
            if individually:
                for seq, row in enumerate(reversed(matches)):
                    result = tour.step(
                        "next-match", f"reverse-slot-{index}-match-{seq}", data={"match_id": row["match_id"]},
                    )
                    assert result["match_ids"] == [row["match_id"]]
            else:
                result = tour.step("next-slot", f"batch-slot-{index}")
                assert set(result["match_ids"]) == {row["match_id"] for row in matches}
        tour.save()
        evidence = tour.view()["edition_evidence"]
        assert set(evidence) == set(EVENTS)
        for event in EVENTS:
            actual = {m["match_id"]: m for m in evidence[event]["matches"]}
            assert len(actual) == 6 and set(actual) == set(all_ids_by_edition[event])
            assert all(m["rally_count"] > 0 for m in actual.values())
            assert actual[q_final_ids[event]]["winner_player_id"] in first_main_fields[event]
            tour.step("confirm-result", f"confirm-{event}", edition_id=event)
            tour.save()
        tour.step("transition", "publish-both-w5")
        published = tour.save()
        assert published["state"]["week"]["week"] == 5
    with career.serve() as reopened:
        current = reopened.view()
        assert current["saved_head_revision_id"] == published["saved_head_revision_id"]
        assert current["edition_evidence"] == published["edition_evidence"]
    verified = career.audit()
    assert verified["head"] == published["saved_head_revision_id"]
    ids = sorted(mid for mids in all_ids_by_edition.values() for mid in mids)
    assert len(set(ids)) == 12
    hashes = complete_match_hashes(career, verified["head"], ids)
    assert all(len({hashes[mid]["slot_checkpoint"] for mid in slot}) == 1 for slot in frozen_slots)
    points = {}
    for row in published["state"]["rankings"][-1]["rows"]:
        counted = row["counted_results"]
        points[row["player_id"]] = (row["points"], tuple(
            (v["edition_id"], v["main_points"], v["qualification_points"]) for v in counted
        ))
    return hashes, points


@pytest.mark.smoke
def test_two_frozen_w52_editions_overlap_and_preserve_complete_results_under_reverse_work(tmp_path):
    source = _make_paired_category(tmp_path)
    entrants, ready = _prepare_two(source)
    arms = []
    for name in ("batch", "reverse"):
        path = tmp_path / f"{name}.sqlite"
        copy_database(source.database, path)
        arms.append(_play_two(NativeCareer(path, source.opening), individually=name == "reverse"))
    assert arms[0] == arms[1]
    _, points = arms[0]
    assert set(entrants[EVENTS[0]]).isdisjoint(entrants[EVENTS[1]])
    assert {pid for pid, row in points.items() if row[0]} == {*entrants[EVENTS[0]], *entrants[EVENTS[1]]}
    for event, roster in entrants.items():
        assert all({v[0] for v in points[player][1]} == {event} for player in roster)
    with source.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == ready["saved_head_revision_id"]
        assert not tour.view()["edition_evidence"]
