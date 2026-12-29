"""Frozen Main withdrawals through real L5 Save, play, publication and Replay."""
from contextlib import closing
import json
import subprocess
import sys

import pytest

from tests.api.test_gen2_bound_main_seeds import _four_dates, _request_with_tiers, _resolve_draw
from tests.api.test_gen2_ordinary_template_full_fields import FULL128
from tests.api.test_gen2_ordinary_template_package import (
    EVENT, SMALL as FINALS_FEEDER, _check_lineages, _create, _entry, _inspect, _play,
)

SMALL = (16, 12, 2, 2, 8, 4, 4, 16, 8)
# A smaller full field keeps six independent final-round losses affordable.
MULTIPLE = (32, 20, 4, 8, 8, 8, 16, 32, 8)


def _selection(shape, main_seeds):
    if shape == FINALS_FEEDER:
        from tests.api.test_gen2_ordinary_template_finals import _mixed
        from tests.api.test_gen2_ordinary_template_package import CLOCK, _selection as select, _source, format_template

        fmt = format_template(shape, qualification_seed_policy="template-count.v2", revision=2)
        feeder = select(_source(CLOCK, shape), shape, format_template=fmt)
        return _mixed().model_copy(update={"editions": (feeder,)})
    if shape in (MULTIPLE, FULL128):
        return _request_with_tiers(shape, main_seeds, explicit=main_seeds < shape[5])
    return _four_dates(_request_with_tiers(SMALL, main_seeds), SMALL)


@pytest.mark.pr_critical
@pytest.mark.parametrize("main_seeds", [16, 32])
def test_large_replacement_selection_preserves_the_main_tier_policy(main_seeds):
    selection = _selection(FULL128, main_seeds)
    fmt = selection.editions[0].components.format_template
    assert fmt.main_seeds == main_seeds
    assert fmt.main_seed_policy == ("template-count.v1" if main_seeds == 16 else None)


def _direct_windows(rt, draw, order, base, inputs):
    """Stress vacancy counts without inferring an admission rule from them."""
    from beta_engine.experiment_gen2.ordinary_replacement_window import MainWithdrawal

    terminals = order.qualification_terminal_match_ids
    losers = {rt.match_detail(mid).result.loser_player_id for mid in terminals}
    available = [pid for pid in order.ordered_player_ids if pid in losers][:6]
    assert len(available) == 6
    replies = tuple(r.model_copy(update={
        "status": "available" if r.player_id in available else "unavailable",
    }) for r in base.responses)
    direct = [s.player_id for s in draw.main.slots if s.entrant_kind == "player"
              and s.seed_number is None and s.entry_status is None and s.player_id not in inputs.wild_card_player_ids]
    withdrawals = tuple(MainWithdrawal(player_id=pid, vacancy_ordinal=i)
                        for i, pid in enumerate(direct[:6], 1))
    for count in (2, 3, 6):
        yield base.model_copy(update={"withdrawals": withdrawals[:count][::-1], "responses": replies}), available[:count]


def _read(path, run, owner, size, main_seeds, *, request=None, direct_only=None):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.ordinary_template_lucky_losers import saved_lucky_loser_order
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
    from beta_engine.experiment_gen2.template_seat_preview import preview_template_seats
    from tests.support.template_seats import _window

    shape = {"6": FINALS_FEEDER, "16": SMALL, "32": MULTIPLE, "128": FULL128}[size]
    if request is None:
        request = _selection(shape, int(main_seeds))
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, owner, pointer=owner)) as rt:
        target = rt.history_edition(EVENT)
        binding = target.canonical_binding
        policy = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
        digest = canonical_hash(policy.model_dump(mode="json"))
        order = saved_lucky_loser_order(rt, request, binding, ranking_policy_sha256=digest)
        first = order.qualification_terminal_match_ids[0]
        winner = rt.match_detail(first).result.winner_player_id
        window = _window(rt.head_id, target.draw, binding.draw_input, order, winner)
        if direct_only is not None:
            assert direct_only in binding.draw_input.direct_main_player_ids
            vacancy = window.withdrawals[-1].model_copy(update={"player_id": direct_only})
            window = window.model_copy(update={"withdrawals": (vacancy,)})
        def project(value):
            return preview_template_seats(rt, request, binding, ranking_policy_sha256=digest, window=value)

        if shape == MULTIPLE:
            for current, expected in _direct_windows(rt, target.draw, order, window, binding.draw_input):
                result = project(current)
                assert [s.candidate.player_id for s in result.seats] == expected
            window = current
            short = tuple(r.model_copy(update={"status": "declined"}) if r.player_id == expected[-1] else r
                          for r in window.responses)
            with pytest.raises(ValueError, match="external reserve"):
                project(window.model_copy(update={"responses": short}))
        preview = project(window)
        return dict(schema_version="native_template_seats.v1", window=window.model_dump(mode="json"),
                    ranking_policy_sha256=digest, selection=request.model_dump(mode="json"),
                    preview_fingerprint=preview.fingerprint)


def _at_boundary(career, schedule, shape, main_seeds):
    with career.serve() as tour:
        _entry(tour)
        _, draw, _ = _resolve_draw(tour, shape, shape[2])
        seeds = [s["seed_number"] for s in draw["main"]["slots"] if s.get("seed_number")]
        assert sorted(seeds) == list(range(1, main_seeds + 1))
        tour.step("transition", "open-q")
        tour.save()
        _play(tour, schedule.qualification)
        return tour.view()


def _commit(career, data):
    with career.serve() as tour:
        wrong = dict(data, preview_fingerprint="e"*64)
        tour.review("resolve-live-entry", "wrong-ll", data=wrong, expected=409)
        response = tour.step("resolve-live-entry", "repair-main", data=data)
        dirty = tour.view()
        assert not dirty["saved"]
    # Recover the exact confirmed command from SQLite while its draft row
    # still exists. Independent Saved replay is exercised after publication.
    with career.serve() as tour:
        recovered = tour.view()
        assert not recovered["saved"]
        assert recovered["saved_head_revision_id"] == dirty["saved_head_revision_id"]
        assert recovered["tour_fingerprint"] == dirty["tour_fingerprint"]
        saved = tour.save()
        row, = [e for e in saved["state"]["editions"] if e["edition"]["edition_id"] == EVENT]
        repair = row["canonical_binding"]["main_repair"]
        assert response["template_seats"] == repair
        assert [s["previous"]["slot_index"] for s in repair["seats"]] == [
            slot["slot_index"] for slot in sorted(
                (slot for slot in row["draw"]["main"]["slots"] if slot.get("entry_status") == "lucky_loser"),
                key=lambda slot: slot["lucky_loser_placeholder_id"],
            )
        ]
        tour.review("resolve-live-entry", "repeat-ll", data=data, expected=409)
        return saved, repair


def _finish(career, schedule, saved):
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == saved["tour_fingerprint"]
        tour.step("transition", "open-main")
        tour.save()
        main = _play(tour, schedule.main)
        tour.step("confirm-result", "confirm", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish")
        published = tour.save()
    return main, published


def _check_successor(before, saved):
    for old, current in zip(before["state"]["editions"], saved["state"]["editions"], strict=True):
        if old["edition"]["edition_id"] == EVENT:
            _check_repaired_edition(old, current)
        else:
            assert current == old


def _check_repaired_edition(old, current):
    from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding

    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(current["canonical_binding"]))
    mixed = dict(current["canonical_binding"], post_draw_revision_fingerprints=["e" * 64])
    with pytest.raises(ValueError, match="Conflicting template and post-draw repair histories"):
        NativeCanonicalDrawBinding.model_validate_json(json.dumps(mixed))
    prior = TournamentDrawAuthority.model_validate_json(json.dumps(old["draw"]))
    revised = TournamentDrawAuthority.model_validate_json(json.dumps(current["draw"]))
    delta = binding.main_repair
    assert delta.original(revised) == prior
    assert delta.apply(prior, binding.draw_input) == revised
    assert prior.qualification_brackets == revised.qualification_brackets
    with pytest.raises(ValueError, match="LL_WRONG_PREDECESSOR"):
        delta.apply(revised, binding.draw_input)
    with pytest.raises(ValueError, match="LL_ORIGINAL_DRAW_CHANGED"):
        delta.model_copy(update={"previous_draw": "0"*64}).original(revised)
    with pytest.raises(ValueError, match="LL_PLAYED_LOSS_REQUIRED"):
        delta.verify_played(prior, ())
    forged = delta.seats[0].model_copy(update={"replacement": delta.seats[0].withdrawn})
    with pytest.raises(ValueError, match="LL_NOT_QUALIFICATION_PLAYER"):
        forged.check_entrants(binding.draw_input.qualification_player_ids)


def _check_awards(repair, players, points, shape):
    for seat in repair["seats"]:
        assert seat["replacement"] in players and seat["withdrawn"] not in players
        award = points[seat["replacement"]]
        assert award["qualification_points"] == 3 and award["main_points"] > 0
    if shape == MULTIPLE:
        assert len(repair["seats"]) == 6
        assert all(seat["withdrawn"] not in points for seat in repair["seats"])
        winners = {pid for pid, row in points.items() if row["qualification_points"] == 20}
        assert len(winners) == shape[3] and winners <= players
    else:
        direct, qualified = repair["seats"]
        assert direct["withdrawn"] not in points
        assert points[qualified["withdrawn"]]["main_points"] == 0
        assert points[qualified["withdrawn"]]["qualification_points"] == 20


def _check_ranking(published, points):
    ranking = published["state"]["rankings"][-1]["rows"]
    assert {r["player_id"]: r["points"] for r in ranking if r["points"]} == {
        pid: r["qualification_points"] + r["main_points"] for pid, r in points.items()
    }


def _check_played(main, published, repair, shape):
    evidence = published["edition_evidence"][EVENT]
    ids = {mid for group in main for mid in group}
    players = {m[key] for m in evidence["matches"] if m["match_id"] in ids for key in ("player_a_id", "player_b_id")}
    assert len(players) == shape[0]
    points = {r["player_id"]: r for r in evidence["results"]}
    _check_awards(repair, players, points, shape)
    count = shape[0] + shape[3] * (shape[4] - 1) - 1
    assert len(evidence["matches"]) == count
    # Each withdrawn direct entrant has no result. A withdrawn qualifier
    # retains the Q result. Each LL already appears among the Q players.
    missing = sum(s["previous"]["entrant_kind"] == "player" for s in repair["seats"])
    assert len(points) == len(evidence["results"]) == shape[0] + shape[3] * (shape[4] - 1) - missing
    _check_ranking(published, points)
    print("LL played", len(evidence["matches"]), sum(m["rally_count"] for m in evidence["matches"]), flush=True)


def _seat_command(career, shape, main_seeds):
    return json.loads(subprocess.check_output(
        [sys.executable, "-m", "tests.api.test_gen2_saved_template_seats", str(career.database),
         career.run, career.source, str(shape[0]), str(main_seeds)], text=True, timeout=90,
    ))


def _check_effective_field(saved, cut):
    from beta_engine.api.gen2_saved_player_results import _entrants
    from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.native_entry_portfolio import _finals_commitments
    from beta_engine.experiment_gen2.native_finals_admission import _award_entrants

    row, = [e for e in saved["state"]["editions"] if e["edition"]["edition_id"] == EVENT]
    draw = TournamentDrawAuthority.model_validate_json(json.dumps(row["draw"]))
    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(row["canonical_binding"]))
    expected = {r["player_id"] for r in cut["edition_evidence"][EVENT]["results"]}
    assert _entrants(row) == _award_entrants(binding, draw) == expected
    committed = _finals_commitments(binding, draw)
    assert committed == expected - {seat.withdrawn for seat in binding.main_repair.seats}
    assert all(seat.replacement in committed for seat in binding.main_repair.seats)
    broken = binding.main_repair.model_copy(update={"previous_draw": "0"*64})
    for read in (_award_entrants, _finals_commitments):
        with pytest.raises(ValueError, match="LL_ORIGINAL_DRAW_CHANGED"):
            read(binding.model_copy(update={"main_repair": broken}), draw)
    return row["canonical_binding"]


@pytest.mark.smoke
def test_finals_after_a_direct_and_a_qualified_main_withdrawal(tmp_path):
    from tests.api.test_gen2_ordinary_template_finals import _advance_to_feeder_draw, _play_finals, _qualify_finals
    from tests.api.test_gen2_ordinary_template_package import _draw

    request = _selection(FINALS_FEEDER, 2)
    spec, = request.finals
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request)
    with career.serve() as tour:
        _advance_to_feeder_draw(tour)
        _draw(tour)
        tour.step("transition", "open-q")
        tour.save()
        assert [len(row) for row in _play(tour, schedule.qualification)] == [4, 2]
        before = tour.view()
    saved, repair = _commit(career, _seat_command(career, FINALS_FEEDER, 2))
    _check_successor(before, saved)
    main, cut = _finish(career, schedule, saved)
    _check_played(main, cut, repair, FINALS_FEEDER)
    binding = _check_effective_field(saved, cut)
    with career.serve() as tour:
        drawn = _qualify_finals(tour, spec, cut, eligible_results=11)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == drawn["tour_fingerprint"]
        finals, published = _play_finals(tour, spec)
    with career.serve() as tour:
        cold = tour.view()
        assert cold["tour_fingerprint"] == published["tour_fingerprint"]
        assert cold["edition_evidence"][EVENT] == cut["edition_evidence"][EVENT]
        matches = cold["edition_evidence"][spec.edition_id]["matches"]
        assert {m["match_id"] for m in matches} == set(finals)
        assert all(m["rally_count"] > 0 for m in matches)
    assert career.audit()["head"] == published["saved_head_revision_id"]
    formats = tuple((mid, spec.group_best_of if i < 12 else spec.knockout_best_of) for i, mid in enumerate(finals))
    _inspect(career, career.source, request, published, binding, group_formats=formats)


@pytest.mark.smoke
@pytest.mark.parametrize("shape,players,main_seeds", [
    pytest.param(SMALL, 80, 2, id="small"),
    pytest.param(MULTIPLE, 192, 4, id="multiple"),
    pytest.param(FULL128, 480, 16, id="large"),
    pytest.param(FULL128, 480, 32, id="large-32-seeds"),
])
def test_saved_main_replacements(tmp_path, shape, players, main_seeds):
    request = _selection(shape, main_seeds)
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request, players=players)
    before = _at_boundary(career, schedule, shape, main_seeds)
    data = _seat_command(career, shape, main_seeds)
    saved, repair = _commit(career, data)
    assert repair["revision_id"] == before["saved_head_revision_id"]
    _check_successor(before, saved)
    main, published = _finish(career, schedule, saved)
    _check_played(main, published, repair, shape)
    _inspect(career, career.source, request, published, saved["state"]["editions"][0]["canonical_binding"])
    _check_lineages(career, before, published, request)


if __name__ == "__main__":
    print(json.dumps(_read(*sys.argv[1:])))
