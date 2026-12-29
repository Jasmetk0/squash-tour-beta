"""A withdrawn Main seed qualifies for parallel Finals from a different event."""
import json
import subprocess
import sys
from collections import Counter

import pytest

from tests.api.test_gen2_live_entry_declines import CONCRETE_AVAILABILITY, _generation, _plan, _prepare
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_finals import _mixed, _spec
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _create, _inspect, _play, _selection, _source, format_template,
)
from tests.api.test_gen2_saved_template_seats import _commit, _read
from tests.support.ordinary_template_season_runner import _finals_occupancy

FEEDER = "synthetic-feeder"
SHARED = "P-2030-BOG-0003"


def _package():
    # Fixed choices by fictional players. Normal live ranking, entry and
    # real match results determine whether the shared player reaches Finals.
    roster = {p.player_id for p in _prepare("Synthetic native W52", CLOCK, _generation(48), None)[0].world.players}
    first = {
        f"P-2030-{country}-{number:04d}"
        for country, numbers in (
            ("BOG", (1, 3, 8, 9)), ("GER", (1, 5, 6, 7, 11, 15, 17, 20, 24)),
            ("HUN", (4, 5, 6)), ("POL", (3, 5)),
        )
        for number in numbers
    }
    absent = {f"P-2030-GER-{n:04d}" for n in (3, 14, 19, 22, 25, 26)}
    absent.update(("P-2030-HUN-0003", "P-2030-POL-0004"))
    assert SHARED in first and first.isdisjoint(absent) and first | absent <= roster
    fmt = format_template(SMALL, qualification_seed_policy="template-count.v2", revision=2)

    def item(eid, week, declines):
        source = _selection(_source(CLOCK, SMALL, event=eid, week=week), format_template=fmt)
        profile = source.profile.model_copy(update={"main_close_declines": _plan(tuple(sorted(declines)))})
        return source.model_copy(update={"profile": profile})

    return _mixed().model_copy(update={
        "availability_policy": CONCRETE_AVAILABILITY,
        "editions": (item(FEEDER, 9, roster - first), item(EVENT, 11, (first | absent) - {SHARED})),
        "finals": (_spec(FEEDER, 0, 12),),
    })


def _through_qualification(tour, request):
    a, b = [item.source.schedule for item in request.editions]
    rounds = {9: a.qualification, 10: a.main, 11: b.qualification}
    draws = {}
    for week in range(1, 12):
        finish_due(tour, week)
        if week in (8, 10):
            eid = FEEDER if week == 8 else EVENT
            row, = [r for r in tour.view()["state"]["editions"] if r["edition"]["edition_id"] == eid]
            draws[eid] = row["canonical_binding"]
        if week in rounds:
            _play(tour, rounds[week])
        if week == 10:
            tour.step("confirm-result", "confirm-feeder", edition_id=FEEDER)
            tour.save()
        if week < 11:
            tour.step("transition", f"open-w{week+1}")
            tour.save()

    def field(binding):
        raw = binding["draw_input"]
        return set(raw["direct_main_player_ids"] + raw["qualification_player_ids"])

    assert field(draws[FEEDER]) & field(draws[EVENT]) == {SHARED}
    return draws[FEEDER]


def _play_both(tour, spec):
    counts = Counter({1: 2, 2: 2, 3: 1})
    for _, slot, count in _finals_occupancy(spec):
        counts[slot] += count
    for slot, count in sorted(counts.items()):
        assert tour.view()["next_slot"]["number"] == slot
        outcome = tour.step("next-slot", f"w12-s{slot}")
        assert len(outcome["match_ids"]) == count
        tour.save()
    for eid in (EVENT, spec.edition_id):
        tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
        tour.save()
    tour.step("transition", "publish-both")
    return tour.save()


def _check_unreleased_place(career):
    branch = "no-main-withdrawal"
    career.fork(branch=branch, revision="before-main-withdrawal")
    with career.serve(branch=branch) as tour:
        tour.step("transition", "open-w12")
        admission = tour.save()["pending_auto_entry"]
        result = tour.step("resolve-live-entry", admission["command_id"], data=admission["data"])
        assert SHARED in {p["player_id"] for p in result["entry"]["admission"]["selection"]["participants"]}
        before = tour.save()
        draw = before["pending_auto_entry"]
        assert draw["stage"] == "finals-draw"
        refusal = tour.review("resolve-live-entry", draw["command_id"], data=draw["data"], expected=409)
        assert "conflicting committed players" in refusal["detail"]["message"]
        assert tour.view() == before


def _check_replacement_conflicts(request, repaired, seat):
    from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.native_creation import _read_edition_document
    from beta_engine.experiment_gen2.native_entry_portfolio import _check_finals_overlap, _finals_commitments
    from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package

    doc = compile_native_template_package(request)
    pilot = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)
    ordinary, = [e for e in pilot.editions if e.edition_id == EVENT]
    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(repaired["canonical_binding"]))
    draw = TournamentDrawAuthority.model_validate_json(json.dumps(repaired["draw"]))
    committed = _finals_commitments(binding, draw)
    with pytest.raises(ValueError, match="conflicting committed players"):
        _check_finals_overlap(request.finals[0], {seat["replacement"]}, ordinary, committed)
    _check_finals_overlap(request.finals[0], {SHARED}, ordinary, committed)


@pytest.mark.smoke
def test_withdrawn_direct_player_can_play_concurrent_finals_after_ll(tmp_path):
    request = _package()
    spec, = request.finals
    career = _create(tmp_path, request, entry_result="entry_portfolio_result.v2")
    with career.serve() as tour:
        feeder = _through_qualification(tour, request)
    _check_unreleased_place(career)
    command = subprocess.check_output(
        [sys.executable, "-m", "tests.api.test_gen2_template_finals_overlap",
         str(career.database), career.run, career.source], text=True, timeout=90,
    )
    saved, repair = _commit(career, json.loads(command))
    seat, = repair["seats"]
    assert seat["withdrawn"] == SHARED
    repaired, = [r for r in saved["state"]["editions"] if r.get("canonical_binding")]
    _check_replacement_conflicts(request, repaired, seat)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == saved["tour_fingerprint"]
        tour.step("transition", "open-w12")
        tour.save()
        admission, drawn = finish_due(tour, 12)
        assert drawn["stage"] == "finals-draw"
        finalists = {p["player_id"] for p in admission["admission"]["selection"]["participants"]}
        assert SHARED in finalists and seat["replacement"] not in finalists
        published = _play_both(tour, spec)
    history = published["edition_evidence"]
    assert [len(history[e]["matches"]) for e in (FEEDER, EVENT, spec.edition_id)] == [11, 11, 15]
    entrants = {r["player_id"] for r in history[EVENT]["results"]}
    assert seat["replacement"] in entrants and entrants.isdisjoint(finalists)
    assert career.audit()["head"] == published["saved_head_revision_id"]
    matches = history[spec.edition_id]["matches"]
    formats = [(m["match_id"], spec.group_best_of if i < 12 else spec.knockout_best_of)
               for i, m in enumerate(matches)]
    _inspect(career, career.source, request, published, feeder, repaired["canonical_binding"], group_formats=formats)


if __name__ == "__main__":
    print(json.dumps(_read(*sys.argv[1:], "6", "2", request=_package(), direct_only=SHARED)))
