"""Actual neutral Category on native W52: CLI, loopback HTTP, SQLite, replay."""

from contextlib import closing

import pytest

from tests.support.gen2_native_qmain import (
    ADOPTION, CompositionCase, players_in, published_professionals, same_sporting_state,
)


def play_rounds(tour, edition_id, counts, *, first_slot, phase):
    all_ids = []
    first_players = None
    for slot, count in enumerate(counts, first_slot):
        due = tour.view()["next_slot"]
        assert due["number"] == slot, due
        rows = [m for m in due["matches"] if m["edition_id"] == edition_id]
        assert len(rows) == count
        if first_players is None:
            first_players = players_in(rows)
        result = tour.step("next-slot", f"{phase}-{slot}")
        assert result["slot"] == slot
        ids = result["match_ids"]
        assert len(ids) == len(set(ids)) == count == len(rows)
        assert set(ids) == {m["match_id"] for m in rows}
        assert not set(all_ids) & set(ids)
        all_ids.extend(ids)
    return all_ids, first_players


@pytest.mark.smoke
def test_neutral_native_w52_qmain_publishes_actual_rankings_and_replays(tmp_path):
    case = CompositionCase("synthetic-neutral-w52")
    play_composition(tmp_path, case)


@pytest.mark.smoke
def test_neutral_native_w52_two_round_q_feeds_single_qualifier_into_four_main(tmp_path):
    case = CompositionCase(
        "synthetic-neutral-w52-two-round-q", main=4, qualification=4, qualifier_spots=1,
        main_seed_count=1,
    )
    play_composition(tmp_path, case)


def play_composition(tmp_path, case):
    career = case.create(tmp_path, confirm_changed_source=True)
    event = case.edition_id
    q_counts, main_counts = case.rounds
    with closing(career.sqlite()) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"l5_revisions", "l5_branches"} <= tables
        assert all(t.startswith(("l5_", "sqlite_")) for t in tables)

    with career.serve() as tour:
        opening = tour.view()
        assert opening["run_calendar"] == case.scenario.calendar
        assert opening["saved_head_revision_id"] == career.root
        assert not opening["state"]["editions"] and len(opening["players"]) == case.population
        tour.step("transition", "open-w2")
        before_edition = tour.save()
        entrants = published_professionals(before_edition)[:case.entrants]
        assert len(entrants) == case.entrants
        data = {"schema_version": ADOPTION, "edition_id": event, "player_ids": entrants}
        # No client-supplied qualifiers or fallback to foreign/partial admission.
        for name, ids in (
            ("foreign-entry", [*entrants[:-1], "not-on-this-tour"]),
            ("duplicate-entry", [*entrants[:-1], entrants[0]]),
            ("incomplete-field", entrants[:-1]),
        ):
            tour.review("create-edition", name, data={**data, "player_ids": ids}, expected=409)
        tour.review("create-edition", "untrusted-q-results",
                    data={**data, "qualification_winners": entrants[:2]}, expected=409)
        tour.review("create-edition", "obsolete-review-schema",
                    data={**data, "schema_version": "native_qmain_adoption.v1"}, expected=409)
        reviewed = tour.review("create-edition", "saved-approved-field", data=data)
        added = tour.execute(reviewed)
        assert tour.execute(reviewed) == added
        tour.save()
        tour.review("next-slot", "blocks-before-announcement", expected=409)
        tour.step("transition", "announce-w3")
        announced = tour.save()
        assert event in announced["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]
        tour.step("transition", "play-w4")
        tour.save()
        tour.review("confirm-result", "not-played-yet", edition_id=event, expected=409)
        q_ids, q_field = play_rounds(tour, event, q_counts, first_slot=1, phase="qualification")
        assert len(q_field) == case.qualification and q_field <= set(entrants)
        q_saved = tour.save()
        tour.review("confirm-result", "main-not-played-yet", edition_id=event, expected=409)

    with career.serve() as reopened:
        control = reopened.view()
        assert control["saved_head_revision_id"] == q_saved["saved_head_revision_id"]
        same_sporting_state(control, q_saved)
        main_ids, main_field = play_rounds(
            reopened, event, main_counts, first_slot=1 + len(q_counts), phase="main",
        )
        ended = reopened.save()
        matches = {m["match_id"]: m for m in ended["edition_evidence"][event]["matches"]}
        assert set(matches) == {*q_ids, *main_ids}
        assert all(m["rally_count"] > 0 for m in matches.values())
        assert len(matches) == case.qualification - case.qualifier_spots + case.main - 1
        winners = {matches[mid]["winner_player_id"] for mid in q_ids[-case.qualifier_spots:]}
        losers = q_field - winners
        assert len(winners) == case.qualifier_spots
        assert len(main_field) == case.main and main_field == set(entrants) - losers
        assert winners <= main_field and not losers & main_field

        reopened.step("confirm-result", "confirm-played-result", edition_id=event)
        closing_qmain = reopened.save()
        assert not any(
            result["edition_id"] == event
            for row in closing_qmain["state"]["rankings"][-1]["rows"]
            for result in row["counted_results"]
        )
        reopened.step("transition", "publish-w5")
        published = reopened.save()
        assert published["state"]["week"]["week"] == 5
        awards = {r["player_id"]: r for r in published["edition_evidence"][event]["results"]}
        assert set(awards) == set(entrants)
        assert all(awards[p]["validity_weeks"] == case.width for p in entrants)
        assert all(awards[p]["qualification_points"] == 7 for p in winners)
        assert all(awards[p]["main_points"] == 0 for p in losers)
        assert awards[matches[main_ids[-1]]["winner_player_id"]]["main_points"] == 100
        assert all(awards[p]["qualification_points"] in (1, 2) for p in losers)
        assert sum(awards[p]["qualification_points"] == 2 for p in losers) == case.qualifier_spots
        rankings = {r["player_id"]: r for r in published["state"]["rankings"][-1]["rows"]}
        for p, award in awards.items():
            items = [r for r in rankings[p]["counted_results"] if r["edition_id"] == event]
            assert len(items) == 1
            assert items[0]["qualification_points"] == award["qualification_points"]
            assert items[0]["main_points"] == award["main_points"]
            assert rankings[p]["points"] == award["qualification_points"] + award["main_points"]
        history = reopened.lineage()
        assert history["native_root_revision_id"] == career.root
        revision, total_revisions = published["saved_head_revision_id"], len(history["saved_revisions"])

    with career.serve() as reopened:
        same_sporting_state(reopened.view(), published)
    audit = career.audit()
    assert audit["head"] == revision and audit["revisions"] == total_revisions - 1
    assert audit["steps"] == 6 + len(q_counts) + len(main_counts)
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT count(*) FROM l5_drafts").fetchone() == (0,)
