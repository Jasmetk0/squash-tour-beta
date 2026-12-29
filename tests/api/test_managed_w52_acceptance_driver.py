"""Boundary controls for the explicit synthetic Managed Admin driver."""
import sqlite3
from collections import defaultdict
from contextlib import closing
from copy import deepcopy

import pytest

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_ordinary_template_large_campaign import _campaign, _record_active_awards
from tests.support.managed_w52_acceptance import (
    ATP_MATCHES, CHECKS, _check_format, _check_publication, _check_seats, _copy_stopped, _verify_page,
)


def test_frozen_w52_format_cannot_redistribute_the_same_players_or_relabel_direct_entry():
    fmt = _campaign().editions[-1].components.format_template
    inputs = {
        "direct_main_player_ids": list("abcd"),
        "main_seed_player_ids": list("ab"), "qualification_seed_player_ids": list("eh"),
    }

    def section(players):
        return {"slots": [{"player_id": x} for x in players]}

    draw = {"main": {"slots": [None] * 8}, "qualification_sections": [section("efg"), section("hij")]}
    _check_format(draw, inputs, fmt)
    with pytest.raises(AssertionError):
        _check_format(draw, inputs, fmt.model_copy(update={"qualification_wild_cards": 1}))
    with pytest.raises(AssertionError):
        _check_format({**draw, "qualification_sections": [section("efgh"), section("ij")]}, inputs, fmt)
    with pytest.raises(AssertionError):
        _check_format(draw, {**inputs, "direct_main_player_ids": list("abc"), "wild_card_player_ids": ["d"]}, fmt)


def test_frozen_w52_seats_reject_swapped_seed_wild_card_and_qualified_place():
    inputs = {
        "direct_main_player_ids": ["one", "two"], "wild_card_player_ids": ["invite"],
        "qualification_player_ids": ["q", "qwc"], "qualification_wild_card_player_ids": ["qwc"],
        "main_seed_player_ids": ["two", "one"], "qualification_seed_player_ids": ["qwc"],
    }
    main = [
        {"player_id": "two", "seed_number": 1}, {"player_id": None, "placeholder_id": "Q1"},
        {"player_id": "invite"}, {"player_id": "one", "seed_number": 2},
    ]
    qualification = [{"player_id": "qwc", "seed_number": 1}, {"player_id": "q"}]
    draw = {"draw_input_fingerprint": canonical_hash(inputs), "main": {"slots": main},
            "qualification_sections": [{"section_id": "Q1", "slots": qualification}]}
    _check_seats(draw, inputs)
    for seat, changes in [(0, {"seed_number": 2}), (1, {"placeholder_id": "Q2"}),
                          (2, {"player_id": "qwc"}), (3, {"player_id": "two"})]:
        invalid = deepcopy(draw)
        invalid["main"]["slots"][seat].update(changes)
        with pytest.raises(AssertionError):
            _check_seats(invalid, inputs)
    swapped = {**inputs, "qualification_wild_card_player_ids": ["invite"]}
    with pytest.raises(AssertionError):
        _check_seats({**draw, "draw_input_fingerprint": canonical_hash(swapped)}, swapped)
    with pytest.raises(AssertionError):
        _check_seats({**draw, "draw_input_fingerprint": "0"*64}, inputs)


def _read(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT value FROM proof").fetchone()[0]


def test_stopped_backup_has_both_databases_and_preserves_input(tmp_path):
    root, copy = tmp_path.resolve() / "source", tmp_path.resolve() / "copy"
    relative = "runs/one/career.sqlite"
    (root / relative).parent.mkdir(parents=True)
    for path, number in ((root / "catalogue.sqlite", 2), (root / relative, 3)):
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE proof(value INTEGER)")
            db.execute("INSERT INTO proof VALUES (?)", (number,))
            db.commit()
    target = _copy_stopped(root, copy)
    assert target == copy / relative
    assert _read(copy / "catalogue.sqlite") == 2 and _read(target) == 3
    with closing(sqlite3.connect(target)) as db:
        db.execute("UPDATE proof SET value = 4")
        db.commit()
    assert _read(root / relative) == 3
    with pytest.raises(FileExistsError):
        _copy_stopped(root, copy)
    assert _read(target) == 4


def test_reopened_viewer_requires_exact_page_and_revision():
    week = {"season_index": 1, "week": 1}
    rows = [dict(player_id=str(i), points=40-i, rank=i) for i in range(1, 32)]
    saved = dict(run_id="run", branch_id="branch", saved_head_revision_id="head",
                 state=dict(rankings=[dict(week=week, rows=rows)]))
    page = dict(run_id="run", viewer_branch_id="branch", revision_id="head", ranking_week=week,
                offset=30, total_rows=31, next_offset=None, rows=rows[30:])
    _verify_page(page, saved, 30)
    for changed in (dict(revision_id="stale"), dict(viewer_branch_id="fork"), dict(total_rows=30),
                    dict(rows=[]), dict(rows=[dict(rows[30], points=11)]), dict(next_offset=60),
                    dict(ranking_week={"season_index": 0, "week": 1})):
        with pytest.raises(AssertionError):
            _verify_page({**page, **changed}, saved, 30)


@pytest.mark.parametrize("target,old_counts", [(61, True), (62, False)])
def test_managed_expiry_changes_ranking_without_another_completed_edition(target, old_counts):
    assert (61, 62) == CHECKS["atp-full"][-3:-1]
    assert ATP_MATCHES[61] == ATP_MATCHES[62] == 1204
    first, second = "synthetic-large-0-1", "synthetic-large-1-1"
    expected = defaultdict(dict)
    _record_active_awards(expected, {"p": (100, 4)}, first, 9, target)
    _record_active_awards(expected, {"p": (111, 3)}, second, 56, target)
    assert (first in expected["p"]) == old_counts

    def result(eid, year, week, main, q):
        return dict(edition_id=eid, completed_week=dict(season_index=year, week=week),
                    first_publication_week=dict(season_index=year, week=week + 1),
                    validity_weeks=52, main_points=main, qualification_points=q)

    old = result(first, 0, 10, 100, 4)
    current = result(second, 1, 5, 111, 3)

    def publication(rows):
        total = sum(r["main_points"] + r["qualification_points"] for r in rows)
        player = dict(player_id="p", points=total, counted_results=rows)
        ranking = dict(week=dict(season_index=1, week=target - 51), rows=[player])
        return dict(players=[dict(player_id="p", status="active")], state=dict(rankings=[ranking]))

    retained = [old] if old_counts else []
    _check_publication(publication([current, *retained]), target, expected)
    with pytest.raises(AssertionError):
        _check_publication(publication([current] if old_counts else [current, old]), target, expected)
    # Same total, different attribution between Q and Main.
    reassigned = dict(current, main_points=110, qualification_points=4)
    with pytest.raises(AssertionError):
        _check_publication(publication([reassigned, *retained]), target, expected)
