"""Verify the native compiler at a full synthetic ATP-sized roster."""
from collections import Counter

import pytest

from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_horizon import HORIZON
from tests.api.test_gen2_ordinary_template_package import SMALL, _create, _request, _selection, _source
from tests.api.test_gen2_ordinary_template_best_n import _play_segment, _replay_from_root
from tests.domain.test_ordinary_edition_template import award_template


def _volume_roster():
    first = award_template(SMALL)
    champion, *rest = first.main_awards
    revised = first.model_copy(update={
        "revision": 2, "main_awards": (champion.model_copy(update={"points": 111}), *rest),
    })
    items = []
    for season in range(HORIZON.season_count):
        for week in range(9, 39):
            for lane, offset in enumerate((0, 5), 1):
                eid = f"synthetic-volume-{season:02}-{week:02}-{lane}"
                source = _source(HORIZON, SMALL, event=eid, season=season, week=week)
                season_week = source.schedule.qualification[0].week
                schedule = KnockoutRunSchedule.on_one_week(
                    week=season_week, qualification=(offset+1, offset+2), main=(offset+3, offset+4, offset+5),
                )
                award = first if season < 14 else revised
                items.append(_selection(source.model_copy(update={"schedule": schedule}), award_template=award))
    return _request(*items, clock=HORIZON)


@pytest.mark.smoke
def test_native_template_compiler_roundtrips_1620_synthetic_editions_over_27_seasons():
    request = _volume_roster()
    package = compile_native_template_package(request)
    decoded = CanonicalPackageDocument.model_validate_json(package.model_dump_json())
    trusted = verify_native_template_package(request, decoded)
    assert package == trusted and len(trusted.entities) == 1_620
    portfolio = _read_edition_document(trusted.entities, HORIZON, trusted.explicit_scope)
    assert Counter(row.week.season_index for row in portfolio.editions) == dict.fromkeys(range(27), 60)
    assert Counter(row.point_table["champion"] for row in portfolio.editions) == {100: 840, 111: 780}
    slots = set()
    for spec in portfolio.editions:
        schedule = spec.schedule()
        positions = {(p.week.ordinal, p.slot) for p in (*schedule.qualification, *schedule.main)}
        assert len(positions) == 5 and not positions.intersection(slots)
        slots.update(positions)
    assert len(slots) == 8_100
    print("W52 synthetic volume seasons=27 compiled_and_read_editions=1620 "
          "format_versions=1 award_versions=2 disjoint_round_positions=8100")


@pytest.mark.smoke
def test_full_volume_native_career_plays_the_first_pair_of_template_editions(tmp_path):
    request = _volume_roster().model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})
    career = _create(tmp_path, request, players=96)
    assert career.opening["calendar"] == HORIZON.to_metadata()
    compiled = career.opening["edition_package"]["editions"]
    assert [row["edition_id"] for row in compiled] == [e.source.edition_id for e in request.editions]
    assert len(compiled) == 1_620
    print("W52 full-volume parentless root opened with 1620 editions", flush=True)

    midpoint = _play_segment(career, request, 1, 9, career.root)
    assert not midpoint["matches"]
    final = _play_segment(career, request, 9, 10, midpoint["saved_head_revision_id"])
    matches = set(final["matches"])
    assert len(matches) == len(final["matches"]) == 22

    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == final["saved_head_revision_id"]
        assert view["tour_fingerprint"] == final["tour_fingerprint"]
        played = {e.source.edition_id for e in request.editions[:2]}
        next_pair = {e.source.edition_id for e in request.editions[2:4]}
        saved_draws = {row["edition"]["edition_id"] for row in view["state"]["editions"]
                       if row.get("draw") is not None}
        # At W10 the W10 pair already has its scheduled W9 Draw. Only the
        # W9 pair has played and later editions cannot yet carry a Draw.
        assert next_pair <= saved_draws <= played | next_pair
        evidence_by_edition = view["edition_evidence"]
        assert evidence_by_edition.keys() <= played | next_pair
        assert {eid for eid, row in evidence_by_edition.items() if row["matches"]} == played
        published = [{row["player_id"] for row in evidence_by_edition[eid]["results"]} for eid in played]
        shared = len(set.intersection(*published))
        assert shared > 0, "The same-site fixture must exercise shared participants"
        # Both published editions contribute to the same Official snapshot.
        awarded = Counter()
        read_ids = set()
        for eid in played:
            evidence = evidence_by_edition[eid]
            assert len(evidence["matches"]) == 11 and len(evidence["results"]) == 12
            for result in evidence["results"]:
                awarded[result["player_id"]] += result["main_points"] + result["qualification_points"]
            assert all(m["rally_count"] > 0 for m in evidence["matches"])
            read_ids.update(m["match_id"] for m in evidence["matches"])
        assert read_ids == matches
        ranked = {r["player_id"]: r["points"] for r in view["state"]["rankings"][-1]["rows"] if r["points"]}
        retired = {r["player_id"] for r in view["players"] if r["status"] == "retired"}
        assert ranked == {p: points for p, points in awarded.items() if p not in retired}
        allowed = {e.source.edition_id for e in request.editions
                   if e.source.schedule.qualification[0].week.ordinal - 7 <= 9}
        entry_lists = view["entry_portfolio"]["edition_lists"]
        assert {e["edition_id"] for e in entry_lists} == allowed
        assert {e["edition_id"] for e in entry_lists if e["draw_outcome"] == "drawn"} == played | next_pair
    print(f"W52 full-volume opening played_editions=2 matches=22 shared_participants={shared} "
          "saved_selection=1620", flush=True)
    _replay_from_root(career, final)
    print("W52 full-volume opening replay=1", flush=True)
