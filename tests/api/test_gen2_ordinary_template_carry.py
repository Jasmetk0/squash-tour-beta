"""An explicitly synthetic historical Main and live W1+ compete in one L5 field."""
import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.tournaments.ordinary_opening_notice import SyntheticMainSlot
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _check_lineages, _create, _play, _published_results, _request, _selection, _source,
)
from tests.domain.test_ordinary_edition_template import timing_template

pytestmark = pytest.mark.pr_critical


def _group(week, slot=1, count=3):
    return SyntheticMainSlot(week_ordinal=week, slot=slot, count=count)


def _timing():
    return timing_template(
        revision=3, announcement_before_play_weeks=9, first_operation_before_play_weeks=8,
        main_open_before_play_weeks=8, main_duration_weeks=5, qualification_duration_weeks=2,
        final_commitment_before_play_weeks=2,
    )


def _item(*groups):
    return _with_notice(_selection(_source(CLOCK, SMALL, week=7), timing_template=_timing()),
                        archived_main=groups)


@pytest.mark.parametrize("groups,error", [
    ((), "OPENING_LIVE_MAIN_REQUIRED"),
    ((_group(-3),), "OPENING_HISTORICAL_SLOT_ORDER"),
    ((_group(-1), _group(-2)), "OPENING_HISTORICAL_SLOT_ORDER"),
    ((_group(-2), _group(-2)), "OPENING_HISTORICAL_SLOT_ORDER"),
    ((_group(-1, 3),), "OPENING_ARCHIVED_MAIN_SCOPE"),
])
def test_bad_original_slots_fail_before_creation(groups, error):
    with pytest.raises(ValueError, match=error):
        compile_native_template_package(_request(_item(*groups)))


def _root_applicants(tour):
    listing, = tour.view()["entry_portfolio"]["edition_lists"]
    rows = listing["applications"]
    assert listing["edition_id"] == EVENT and len(rows) == 6
    assert all(set(r) == {"player_id", "origin", "status"} and r["origin"] == "main" for r in rows)
    return {r["player_id"] for r in rows}


def _decisions(tour, original):
    slots = []
    for week in range(1, 6):
        rows = finish_due(tour, week)
        if week == 1:
            schedule = rows.pop(0)
            assert len(schedule["archived_main_fingerprint"]) == 64
        assert len(rows) == 2
        slots.extend(rows)
        tour.step("transition", f"open-w{week+1}")
        tour.save()
    assert all(EVENT not in row["rankings"] for row in slots[:4])
    assert len({row["rankings"][EVENT] for row in slots[4:]}) == 1
    decisions = [d for row in slots for d in row["resolution"]["slot"]["decisions"]]
    assert decisions and not original.intersection(d["player_id"] for d in decisions)
    confirmed = [a for a in slots[-1]["portfolio_result"]["applications"] if a["status"] == "confirmed"]
    assert len({a["player_id"] for a in confirmed}) == len(confirmed)
    early = [a for a in confirmed if a["player_id"] in original]
    assert sorted(tuple(a["origin_position"]) for a in early) == [(-2, 1)] * 3 + [(-1, 2)] * 3
    assert len(confirmed) > len(early)
    return slots, len(confirmed)


def _through_draw(tour, original):
    _, count = _decisions(tour, original)
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == "draw"
    result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    field = result["approved_field"]
    main = field["direct_main_player_ids"]
    qualification = field["qualification_player_ids"]
    assert len(main) == 4 and len(qualification) == 8
    selected = set(main + qualification)
    assert len(selected) == 12 and selected & original and selected - original
    draw = result["draw"]
    assert len(draw["main"]["bye_slot_indexes"]) == len(draw["qualification_sections"]) == 2
    print(f"W52 confirmed={count} archived={len(original)} archived_in_draw={len(selected & original)}",
          flush=True)
    return tour.save(), (field, draw["main"], draw["qualification_sections"])


def test_native_mixed_origins_fork_play_and_restart(tmp_path):
    item = _item(_group(-2), _group(-1, 2))
    request = _request(item)
    assert request.publication_for(item) == entry_position(CLOCK, 2)
    career = _create(tmp_path, request)
    with career.serve() as tour:
        original = _root_applicants(tour)
    branch = "carry-w1"
    career.fork(branch=branch, revision="carry-root")
    with career.serve(branch=branch) as tour:
        assert _root_applicants(tour) == original
        alternate, expected = _through_draw(tour, original)
    assert career.audit(branch=branch)["head"] == alternate["saved_head_revision_id"]
    with career.serve() as tour:
        draw, actual = _through_draw(tour, original)
        assert actual == expected
        tour.step("transition", "open-q")
        tour.save()
        _play(tour, item.source.schedule.qualification)
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        rounds = _play(tour, item.source.schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    rallies = _published_results(published, rounds)
    _check_lineages(career, draw, published, request, notice_cuts=[[0, [EVENT]], [2, [EVENT]], [7, [EVENT]]])
    print(f"W52 mixed origins matches=11 rallies={rallies} replay=3 restore=2 fork=2 saved_log_checks=22")


def test_archived_evidence_and_native_cutoff_are_bound_to_root(tmp_path):
    from tests.support.ordinary_template_audit import run_isolated_l5

    run_isolated_l5("single-root", tmp_path)


def _check_archived_root(tmp_path):
    from contextlib import closing
    from types import SimpleNamespace

    from beta_engine.application.native_entry_portfolio_slot import validate_calendar_entry_submissions
    from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    request = _request(_item(_group(-2), _group(-1, 2)))
    career = _create(tmp_path, request)
    with (
        closing(L5Store(career.database, run_id=career.run)) as store,
        closing(L5Runtime.open(store, career.run, career.source, pointer=career.source)) as rt,
    ):
        pilot = rt.native_qmain
        spec, = pilot.editions
        archived = portfolio._root_main(rt, pilot)
        assert archived.fingerprint == career.opening["archived_main_fingerprint"]
        inconsistent = SimpleNamespace(
            run_id=rt.run_id, branch_id=rt.branch_id, world=rt.world,
            summary={"facts": {"native_creation": {"archived_main_fingerprint": "0"*64}}},
        )
        with pytest.raises(G2IntegrityError, match="original native root"):
            portfolio._root_main(inconsistent, pilot)
        origins = archived.origins()
        row = next(iter(origins[(-2, 1)].values()))
        schedule = portfolio._entry_schedule(spec)
        evidence = spec.bound_notice(rt), origins
        args = dict(as_of=spec.draw_week, stage="draw", scope=(rt.run_id, rt.branch_id))

        def check(rows, proof=evidence):
            return validate_calendar_entry_submissions(schedule, submissions=rows, archived_main=proof, **args)

        assert check([row]) == (row,)
        with pytest.raises(ValueError, match="real Run weeks"):
            check([row], None)
        with pytest.raises(ValueError, match="duplicate active"):
            check([row, row])
        with pytest.raises(ValueError, match="foreign Run"):
            check([row.model_copy(update={"branch_id": "foreign"})])
        for changes in (
            {"decision_slot_ordinal": 2}, {"submission_week": entry_position(CLOCK, -1)},
            {"validation_authority_fingerprint": "0"*64}, {"entry_window": "qualification"},
        ):
            with pytest.raises(ValueError, match="exact archived Main"):
                check([row.model_copy(update=changes)])
        fake = archived.applications()[0].model_copy(update={"application_id": "fake"})
        with pytest.raises(G2IntegrityError, match="original eligibility"):
            portfolio._application_evidence(rt, pilot, (fake,), archived_origins=origins)
        assert rt.head_id == career.root



def test_native_mixed_origins_seeded_main_and_q_reserves(tmp_path):
    from tests.api.test_gen2_ordinary_template_seed_execution import OPEN28, _exercise_seeded, _seeded

    base = _seeded(OPEN28, with_wc=True, count=8, q_slots=2)
    old, = base.editions
    item = _selection(_source(CLOCK, OPEN28, week=7), OPEN28,
                      format_template=old.components.format_template, timing_template=_timing())
    item = item.model_copy(update={"nominations": old.nominations})
    dated = _with_notice(item, archived_main=(_group(-2), _group(-1, 2)))
    request = base.model_copy(update={"editions": (dated,)})
    original = set()

    def enter(tour):
        original.update(_root_applicants(tour))
        slots, count = _decisions(tour, original)
        cutoff = slots[5]["main_cutoff"][EVENT]
        final = slots[9]["final_commitment_fields"][EVENT]
        assert cutoff["position"] == [2, 2] and final["position"] == [4, 2]
        assert cutoff["ranking"] == final["ranking"] == slots[4]["rankings"][EVENT]
        assert len(cutoff["selected_main"]) == len(final["selected_main"]) == 21
        assert len(final["selected_qualification"]) == 14
        assert final["qualification_wc_allocation_pending"] == 2
        print(f"W52 seeded confirmed={count} original={len(original)} cut=W3 final=W5", flush=True)

    inputs = _exercise_seeded(tmp_path, OPEN28, 2, request, 96, enter,
                              notice_cuts=[[0, [EVENT]], [2, [EVENT]], [7, [EVENT]]])
    players = set(inputs["direct_main_player_ids"] + inputs["qualification_player_ids"] + inputs["wild_card_player_ids"])
    assert len(players) == 40 and players - original and players & original
    print(f"W52 M28 archived_in_draw={len(players & original)} live_in_draw={len(players - original)}", flush=True)


@pytest.mark.parametrize("recorded", [False, True])
def test_archived_preseason_uses_the_lifecycle_stream_when_present(monkeypatch, recorded):
    """Boundary contract only. The combined v3 driver checks real Turn Pro history."""
    from types import SimpleNamespace
    from unittest.mock import Mock

    from beta_engine.experiment_gen2 import ordinary_template_carry as carry

    life = SimpleNamespace(week="w1", players=[])
    stream = object()
    if recorded:
        life.sport_rng = stream
    world = SimpleNamespace(run_id="r", branch_id="b", run_calendar=CLOCK, players=[],
                            initial_turn_pro=SimpleNamespace(seed=802, sporting_bootstrap_policy=True))
    factory = Mock()
    monkeypatch.setattr(carry, "PreseasonSource", factory)
    with pytest.raises(ValueError, match="OPENING_DATED_PROFESSIONALS_INSUFFICIENT"):
        carry._dated_professionals(world, life, -2, 1)
    assert factory.call_count == 1
    assert factory.call_args.args == ("r", "b", CLOCK, 802)
    assert factory.call_args.kwargs == ({"sport_rng": stream} if recorded else {})


def _dated_sample(monkeypatch, *, inactive=(), missing=()):
    from types import SimpleNamespace
    from beta_engine.experiment_gen2 import ordinary_template_carry as carry

    players = [SimpleNamespace(player_id=pid, status="retired" if pid in inactive else "active",
                               tour_entry_week="w1") for pid in "fedcba"]
    life = SimpleNamespace(week="w1", players=players)
    world = SimpleNamespace(run_id="r", branch_id="b", run_calendar=CLOCK, players=players,
                            initial_turn_pro=SimpleNamespace(seed=802, sporting_bootstrap_policy=True))
    calls = []

    def record(world, life, source, player, active_player, before):
        assert player is active_player and before == -2
        calls.append(player.player_id)
        return None if player.player_id in missing else player.player_id

    monkeypatch.setattr(carry, "_dated_record", record)
    return world, life, calls


def test_archived_roster_keeps_original_prefix_then_only_required_identities(monkeypatch):
    from beta_engine.experiment_gen2.ordinary_template_carry import _dated_professionals

    world, life, calls = _dated_sample(monkeypatch, missing="b")
    actual = _dated_professionals(world, life, -2, 2, ranked=("f", "a"), applicants=("e", "f"))
    assert list(actual) == ["a", "c", "e", "f"]
    assert calls == ["a", "b", "c", "e", "f"]


@pytest.mark.parametrize("inactive,missing,ranked,applicants,error", [
    ("ef", "", "e", "f", "OPENING_HISTORICAL_RANKING_ROSTER"),
    ("f", "", "e", "f", "OPENING_SLOT_ROSTER_INELIGIBLE"),
    ("", "ef", "e", "f", "OPENING_SLOT_ROSTER_INELIGIBLE"),
    ("", "e", "e", "f", "OPENING_HISTORICAL_RANKING_ROSTER"),
    ("", "bcdef", "", "", "OPENING_DATED_PROFESSIONALS_INSUFFICIENT"),
])
def test_archived_roster_distinguishes_inactive_and_undated(monkeypatch, inactive, missing, ranked, applicants, error):
    from beta_engine.experiment_gen2.ordinary_template_carry import _dated_professionals

    world, life, calls = _dated_sample(monkeypatch, inactive=inactive, missing=missing)
    with pytest.raises(ValueError, match=error):
        _dated_professionals(world, life, -2, 2, ranked=ranked, applicants=applicants)
    if inactive:
        assert calls == []
