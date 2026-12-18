"""Two independently reviewed W52 editions share Q slots; only one Main is deferred."""

import json

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_gen2_native_qmain_cross_week import (
    CROSS_ADOPTION,
    CrossWeekCompositionCase,
)
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tests.support.gen2_native_qmain import (
    ADOPTION,
    CompositionCase,
    complete_match_hashes,
    players_in,
    published_professionals,
    same_sporting_state,
)

CROSS = "synthetic-mixed-alpha"
ORDINARY = "synthetic-mixed-beta"
EVENTS = (CROSS, ORDINARY)
MIXED_SCOPE = "native_qmain_mixed_pair.v1"
MIXED_GEOMETRY_SCOPE = "native_qmain_mixed_geometry_pair.v1"


def _make_category(tmp_path, *, varied=False):
    label = "Independently reviewed mixed W52 Editions"
    setup = NativeScenario(name=label + (" with different bracket sizes" if varied else ""), population=32)
    geometry = {"main": 4, "qualification": 4, "qualifier_spots": 1, "main_seed_count": 1}
    ordinary_geometry = ({"main": 8, "qualification": 4, "qualifier_spots": 2, "main_seed_count": 2}
                         if varied else geometry)
    ordinary = CompositionCase(ORDINARY, **ordinary_geometry).category()
    cross = CrossWeekCompositionCase(CROSS, **geometry).category()
    scope = MIXED_GEOMETRY_SCOPE if varied else MIXED_SCOPE
    doc = {**ordinary, "explicit_scope": [scope],
           "package_id": "generated-synthetic-w52-mixed"}
    doc["entities"] = [
        {**entry["entities"][0], "scope": scope}
        for entry in (ordinary, cross)
    ]
    doc["entities"][0]["payload"]["seed"] += 1
    source, db = tmp_path / "source.json", tmp_path / "origin.sqlite"
    source.write_text(json.dumps(doc, sort_keys=True), encoding="utf-8")
    args = (
        "create", db, "--name", setup.name, "--world", "official_fax_world",
        "--players", setup.population, "--seed", setup.seed, "--year", setup.year,
        "--weeks", setup.width, "--offset", setup.offset, "--seasons", setup.seasons,
        "--edition-package", source,
    )
    preview = run_cli(*args)
    assert preview["preview_only"] and not any(tmp_path.glob("origin.sqlite*"))
    admitted = preview["edition_package"]
    assert admitted["schema_version"] == (
        "native_qmain_mixed_geometry_pair_source.v1" if varied else "native_qmain_mixed_pair_source.v1"
    )
    assert tuple(row["edition_id"] for row in admitted["editions"]) == EVENTS
    assert len({row["edition_fingerprint"] for row in admitted["editions"]}) == 2
    saved = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    assert saved == {**preview, "preview_only": False, "root": saved["root"]}
    return NativeCareer(db, saved)


def _approve(career, *, ordinary_entrants=7):
    with career.serve() as tour:
        tour.step("transition", "enter-shared-review")
        start = tour.save()
        players = published_professionals(start)
        assert len(players) >= 7 + ordinary_entrants
        field = {CROSS: players[:7], ORDINARY: players[7:7 + ordinary_entrants]}

        def review(event, entrants):
            schema = CROSS_ADOPTION if event == CROSS else ADOPTION
            return {"schema_version": schema, "edition_id": event, "player_ids": entrants}

        # Approve the ordinary Edition first so W5 compacts its authority
        # while the cross-week peer still needs the same Q match records.
        tour.step("create-edition", "review-ordinary-field", data=review(ORDINARY, field[ORDINARY]))
        tour.save()
        incomplete = tour.review("transition", "blocked-until-both-saved", expected=409)
        assert f"configured_pair_saved_approval_required:{CROSS}" in str(incomplete)
        refused = tour.review(
            "create-edition", "cannot-approve-conflicting-field",
            data=review(CROSS, [field[ORDINARY][0], *field[CROSS][1:]]), expected=409,
        )
        assert "cannot double-book a player" in str(refused)
        tour.step("create-edition", "review-disjoint-cross-field", data=review(CROSS, field[CROSS]))
        tour.save()
        tour.step("transition", "announce-both-w3")
        announced = tour.save()["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]
        assert set(announced) == set(EVENTS)
        tour.step("transition", "open-shared-qualification-w4")
        return field, tour.save()


def _points(view):
    return {(
        row["player_id"], result["edition_id"],
    ): result for row in view["state"]["rankings"][-1]["rows"] for result in row["counted_results"]}


def _round(tour, *, week, number, counts, individually):
    view = tour.view()
    assert view["state"]["week"]["week"] == week
    due = view["next_slot"]
    assert due["number"] == number and not due["conflicts"]
    rows = due["matches"]
    assert len(rows) == sum(counts.values())
    assert {row["edition_id"] for row in rows} == counts.keys()
    for eid, count in counts.items():
        assert sum(row["edition_id"] == eid for row in rows) == count
    ids = {row["match_id"] for row in rows}
    assert len(ids) == len(rows) and len(players_in(rows)) == 2 * len(ids)
    if individually:
        for index, row in enumerate(reversed(rows)):
            result = tour.step(
                "next-match", f"reverse-w{week}-s{number}-i{index}",
                data={"match_id": row["match_id"]},
            )
            assert result["match_ids"] == [row["match_id"]]
    else:
        result = tour.step("next-slot", f"batch-w{week}-s{number}")
        assert set(result["match_ids"]) == ids
    return rows, ids


def _play(career, *, individually):
    frozen_slots = []
    with career.serve() as tour:
        for number, counts in enumerate((
            {CROSS: 2, ORDINARY: 2}, {CROSS: 1, ORDINARY: 1}, {ORDINARY: 2}, {ORDINARY: 1},
        ), 1):
            rows, ids = _round(tour, week=4, number=number, counts=counts, individually=individually)
            frozen_slots.append(ids)
            if number == 1:
                q_fields = {eid: players_in([r for r in rows if r["edition_id"] == eid]) for eid in EVENTS}
            elif number == 2:
                q_finals = {row["edition_id"]: row["match_id"] for row in rows}
            elif number == 3:
                ordinary_main = players_in(rows)
        played = tour.save()
        assert set(played["edition_evidence"]) == {ORDINARY}
        premature = tour.review("confirm-result", "not-cross-main-yet", edition_id=CROSS, expected=409)
        assert premature
        tour.step("confirm-result", "confirm-ordinary-w4", edition_id=ORDINARY)
        signed = tour.save()
        assert not _points(signed)
        tour.step("transition", "publish-ordinary-open-cross-main")
        opening = tour.save()

    assert len(_points(opening)) == 7
    assert {eid for _, eid in _points(opening)} == {ORDINARY}
    assert [a["edition"]["edition_id"] for a in opening["state"]["editions"]] == [CROSS]
    # Ordinary is already compacted and must read from actual shared Q slots
    # even while the cross-week peer still requires those same slots for Main.
    assert opening["edition_evidence"][ORDINARY] == signed["edition_evidence"][ORDINARY]

    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == opening["saved_head_revision_id"]
        same_sporting_state(cold, opening)
        for number, count in enumerate((2, 1), 1):
            rows, ids = _round(tour, week=5, number=number, counts={CROSS: count}, individually=individually)
            frozen_slots.append(ids)
            if number == 1:
                cross_main = players_in(rows)
        tour.save()
        tour.step("confirm-result", "confirm-cross-w5", edition_id=CROSS)
        confirmed = tour.save()
        assert _points(confirmed) == _points(opening)
        tour.step("transition", "publish-cross-w6")
        published = tour.save()

    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == published["saved_head_revision_id"]
        same_sporting_state(reopened, published)
        assert tour.lineage()["native_root_revision_id"] == career.root

    records = {eid: {r["match_id"]: r for r in published["edition_evidence"][eid]["matches"]} for eid in EVENTS}
    assert all(len(matches) == 6 and all(m["rally_count"] for m in matches.values()) for matches in records.values())
    assert {r["week"]["week"] for r in records[CROSS].values()} == {4, 5}
    assert q_finals[CROSS] in records[CROSS] and q_finals[ORDINARY] in records[ORDINARY]
    assert records[CROSS][q_finals[CROSS]]["winner_player_id"] in cross_main
    assert records[ORDINARY][q_finals[ORDINARY]]["winner_player_id"] in ordinary_main
    for eid, main in ((ORDINARY, ordinary_main), (CROSS, cross_main)):
        assert len(q_fields[eid] & main) == 1  # only the actual qualifier carries into Main
        counted = [r for (pid, event), r in _points(published).items() if event == eid]
        assert len(counted) == 7
        assert {r["first_publication_week"]["week"] for r in counted} == {5 if eid == ORDINARY else 6}
        assert {r["completed_week"]["week"] for r in counted} == {4 if eid == ORDINARY else 5}
        assert all(r["validity_weeks"] == 52 for r in counted)
        assert sum(r["qualification_points"] == 7 for r in counted) == 1
        assert sum(r["main_points"] == 100 for r in counted) == 1

    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["head"] == published["saved_head_revision_id"]
    assert audit["steps"] == (21 if individually else 15)
    match_ids = [mid for matches in records.values() for mid in matches]
    hashes = complete_match_hashes(career, audit["head"], match_ids)
    assert all(len({hashes[mid]["slot_checkpoint"] for mid in ids}) == 1 for ids in frozen_slots)
    return hashes, _points(published)


@pytest.mark.smoke
def test_mixed_w52_shared_qualification_then_independent_main_and_cold_rankings(tmp_path):
    career = _make_category(tmp_path)
    entrants, start = _approve(career)
    assert set(entrants[CROSS]).isdisjoint(entrants[ORDINARY])
    results = []
    for arm in ("batch", "reverse"):
        target = tmp_path / f"{arm}.sqlite"
        copy_database(career.database, target)
        results.append(_play(NativeCareer(target, career.opening), individually=arm == "reverse"))
    assert results[0] == results[1]
    result_entrants = {(pid, eid) for eid, field in entrants.items() for pid in field}
    assert set(results[0][1]) == result_entrants
    with career.serve() as source:
        unchanged = source.view()
        assert unchanged["saved_head_revision_id"] == start["saved_head_revision_id"]
        same_sporting_state(unchanged, start)


@pytest.mark.smoke
def test_distinct_geometry_shares_ordinary_main_with_other_qualification(tmp_path):
    career = _make_category(tmp_path, varied=True)
    fields, _ = _approve(career, ordinary_entrants=10)
    assert set(fields[CROSS]).isdisjoint(fields[ORDINARY])
    matches_by_edition = {eid: [] for eid in EVENTS}
    shared = []

    def play_round(tour, index, counts):
        rows, ids = _round(tour, week=4, number=index, counts=counts, individually=False)
        for row in rows:
            matches_by_edition[row["edition_id"]].append(row["match_id"])
        if index < 3:
            shared.append(ids)
        return rows

    with career.serve() as tour:
        play_round(tour, 1, {ORDINARY: 2, CROSS: 2})
        rows = play_round(tour, 2, {ORDINARY: 4, CROSS: 1})
        ordinary_main = players_in([r for r in rows if r["edition_id"] == ORDINARY])
        midweek = tour.save()
        due = midweek["next_slot"]
        assert due["number"] == 3 and not due["conflicts"]
        assert {row["edition_id"] for row in due["matches"]} == {ORDINARY}
        next_match_ids = {row["match_id"] for row in due["matches"]}
        assert len(next_match_ids) == len(due["matches"]) == 2
        assert next_match_ids.isdisjoint(set.union(*shared))

    with career.serve() as tour:
        cold_midweek = tour.view()
        # The clean process-local draft counter resets; the exact Saved
        # provenance, played state and scheduled read model must not change.
        assert cold_midweek == {**midweek, "draft_version": 0}
        assert cold_midweek["saved_head_revision_id"] == midweek["saved_head_revision_id"]
        assert cold_midweek["saved"]
        resumed = play_round(tour, 3, {ORDINARY: 2})
        assert {row["match_id"] for row in resumed} == next_match_ids
        play_round(tour, 4, {ORDINARY: 1})
        tour.save()
        tour.step("confirm-result", "confirm-eight-main-w4", edition_id=ORDINARY)
        tour.save()
        tour.step("transition", "publish-eight-main-open-four-main")
        middle = tour.save()
        assert len(_points(middle)) == 10 and {eid for _, eid in _points(middle)} == {ORDINARY}

    with career.serve() as tour:
        same_sporting_state(tour.view(), middle)
        for index, count in enumerate((2, 1), 1):
            rows, ids = _round(tour, week=5, number=index, counts={CROSS: count}, individually=False)
            assert ids
            matches_by_edition[CROSS].extend(row["match_id"] for row in rows)
            if index == 1:
                cross_main = players_in(rows)
        tour.save()
        tour.step("confirm-result", "confirm-four-main-w5", edition_id=CROSS)
        tour.save()
        tour.step("transition", "publish-four-main-w6")
        final = tour.save()

    with career.serve() as tour:
        same_sporting_state(tour.view(), final)
        assert tour.lineage()["native_root_revision_id"] == career.root
    records = {eid: {r["match_id"]: r for r in final["edition_evidence"][eid]["matches"]} for eid in EVENTS}
    assert [len(records[eid]) for eid in (ORDINARY, CROSS)] == [9, 6]
    for eid in EVENTS:
        assert set(records[eid]) == set(matches_by_edition[eid])
        assert all(m["rally_count"] for m in records[eid].values())
    ordinary_q_winners = {records[ORDINARY][mid]["winner_player_id"] for mid in matches_by_edition[ORDINARY][:2]}
    assert len(ordinary_q_winners) == 2 and ordinary_q_winners <= ordinary_main
    assert records[CROSS][matches_by_edition[CROSS][2]]["winner_player_id"] in cross_main
    assert set(_points(final)) == {(player, eid) for eid, field in fields.items() for player in field}
    assert len({p for (p, _), r in _points(final).items() if r["main_points"] == 15}) == 4

    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["steps"] == 15
    assert audit["head"] == final["saved_head_revision_id"]
    hashes = complete_match_hashes(career, audit["head"], [mid for matches in records.values() for mid in matches])
    assert len(hashes) == 15
    assert all(len({hashes[mid]["slot_checkpoint"] for mid in ids}) == 1 for ids in shared)
