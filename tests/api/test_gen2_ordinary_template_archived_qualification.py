"""An original Q window spans the Run boundary. All data are synthetic."""
import pytest

from beta_engine.application.native_entry_portfolio_slot import validate_calendar_entry_submissions
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource
from beta_engine.domain.tournaments.prestart_template import project_prestart_timing
from beta_engine.experiment_gen2.native_creation import _prepare
from beta_engine.experiment_gen2.native_entry_portfolio import _entry_schedule
from beta_engine.experiment_gen2.ordinary_template_carry import reconstruct_main
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_carry import _group
from tests.api.test_gen2_ordinary_template_package import CLOCK, EVENT, _selection, _source, timing_template
from tests.api.test_gen2_ordinary_template_prior_publication import _at, _generation, _pilot, _prior
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, PROPOSAL, period, timeline
from tests.api.test_gen2_ordinary_template_seed_execution import OPEN28, _exercise_seeded, _seeded

pytestmark = pytest.mark.pr_critical


def _crossing(players=tuple("abcdefgh"), *, main=None, qualification=None, version=5):
    template = timing_template(
        revision=6, announcement_before_play_weeks=7, first_operation_before_play_weeks=5,
        main_open_before_play_weeks=5, main_duration_weeks=2, qualification_duration_weeks=2,
        final_commitment_before_play_weeks=2, draw_before_play_weeks=1,
    )
    base = _seeded(OPEN28, with_wc=True)
    old, = base.editions
    source = _source(CLOCK, OPEN28, week=3)
    item = _selection(source, OPEN28, format_template=old.components.format_template, timing_template=template)
    item = item.model_copy(update={"nominations": old.nominations})
    timing = project_prestart_timing(
        template=template, edition=item.binding.timing_ref, schedule_fingerprint=source.schedule.fingerprint,
        first_play=source.schedule.qualification[0].week,
    )
    prior = _prior(players).model_copy(update={"effective": _at(-2), "completed_through": _at(-3)})
    notice = OpeningNoticeSource(
        schema_version=f"synthetic_opening_notice.v{version}", record_id=EVENT + "-notice",
        event_id=EVENT, provenance="Synthetic calendar evidence", source_fingerprint="b" * 64,
        selection_fingerprint=item.notice_target, timing=timing, prior=prior,
        archived_main=(_group(-3), _group(-2, 2, count=21)) if main is None else main,
        archived_qualification=(_group(-1, count=12), _group(-1, 2, count=4)) if qualification is None else qualification,
    )
    return base.model_copy(update={
        "editions": (item.model_copy(update={"opening_notice": notice}),),
        "entry_ranking": timeline(period(CLOCK, -2, -1, PROPOSAL), period(CLOCK, 0, 10, LIVE)),
    })


@pytest.mark.parametrize("changes,error", [
    ({"version": 4}, "OPENING_HISTORICAL_Q_SLOTS_REQUIRED"),
    ({"qualification": ()}, "OPENING_HISTORICAL_Q_SLOTS_REQUIRED"),
    ({"version": 4, "qualification": ()}, "OPENING_HISTORICAL_PUBLICATION_SCOPE"),
    ({"main": (_group(-3),), "qualification": (_group(-2),)}, "OPENING_HISTORICAL_ENTRY_WINDOW"),
    ({"main": (_group(-1),), "qualification": (_group(-1, 2),)}, "OPENING_HISTORICAL_ENTRY_WINDOW"),
    ({"qualification": (_group(-1), _group(-1))}, "OPENING_HISTORICAL_SLOT_ORDER"),
    ({"qualification": (_group(-1, 3),)}, "OPENING_HISTORICAL_PUBLICATION_SCOPE"),
])
def test_crossing_requires_separate_ordered_q_evidence(changes, error):
    with pytest.raises(ValueError, match=error):
        _pilot(_crossing(**changes))


def test_changed_q_group_requires_a_new_review():
    original = _crossing()
    other = _crossing(qualification=(_group(-1, count=16),))
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(original, compile_native_template_package(other))


def _reviewed():
    fixture, _ = _prepare("Synthetic native W52", CLOCK, _generation(96), None)
    ids = sorted(p.player_id for p in fixture.world.players if p.age_weeks_at_season_start >= 25 * 52)
    return _crossing(ids[:4] + ids[-4:])


def test_sealed_q_is_never_main_and_requires_the_original_slot():
    request = _reviewed()
    spec, = _pilot(request).editions
    root, _ = _prepare("Synthetic native W52", CLOCK, _generation(96), compile_native_template_package(request))
    archive = reconstruct_main(root.world, (spec,))
    origins = archive.origins()
    assert [len(rows) for rows in origins.values()] == [3, 21, 12, 4]
    row = next(iter(origins[(-1, 1)].values()))
    assert row.entry_window == "qualification"
    schedule = _entry_schedule(spec)
    proof = spec.bound_notice(root.world), origins

    def check(value, *, stage="draw"):
        return validate_calendar_entry_submissions(
            schedule, submissions=(value,), scope=(root.world.run_id, root.world.branch_id),
            as_of=spec.draw_week if stage == "draw" else _at(-2), stage=stage,
            decision_slot=None if stage == "draw" else 2, archived_main=proof,
        )

    assert check(row) == (row,)
    with pytest.raises(ValueError, match="outside its reviewed window"):
        check(row, stage="main_close")
    for changes in ({"entry_window": "main"}, {"decision_slot_ordinal": 2},
                    {"submission_week": _at(-2)}, {"validation_authority_fingerprint": "0"*64}):
        with pytest.raises(ValueError, match="exact archived"):
            check(row.model_copy(update=changes))


def test_original_and_live_q_play_in_one_ranked_field(tmp_path):
    request = _reviewed()
    ranked = [row.player_id for row in request.editions[0].opening_notice.prior.rows]
    main, early_q, live_q = set(), set(), set()
    selected = []

    def enter(tour):
        listing, = tour.view()["entry_portfolio"]["edition_lists"]
        for row in listing["applications"]:
            (main if row["origin"] == "main" else early_q).add(row["player_id"])
        assert len(main) == 24 and len(early_q) == 16 and main.isdisjoint(early_q)
        assert main.intersection(ranked) == set(ranked[4:])
        schedule, first, final = finish_due(tour, 1)
        selected.extend(_check_cutoffs(schedule, first, final, ranked, main))
        _check_archived_slots(first, final, early_q)
        apps = final["portfolio_result"]["applications"]
        live_q.update(a["player_id"] for a in apps if a["origin"] == "qualification"
                      and a["origin_position"][0] == 0 and a["status"] == "confirmed")
        assert set(ranked[:4]) <= live_q
        tour.step("transition", "open-w2")
        tour.save()

    inputs = _exercise_seeded(tmp_path, OPEN28, 2, request, 96, enter,
                              notice_cuts=[[0, [EVENT]], [1, [EVENT]], [4, [EVENT]]])
    assert inputs["direct_main_player_ids"] == selected
    q = set(inputs["qualification_player_ids"])
    assert q & early_q and q & live_q
    assert q <= main | early_q | live_q
    print(f"W52 M28 Q16 original_main={len(q & main)} archived_q={len(q & early_q)} "
          f"live_q={len(q & live_q)} stable_archived_q_ids=16", flush=True)


def _check_archived_slots(first, final, early_q):
    slots = {}
    for receipt in (first, final):
        apps = receipt["portfolio_result"]["applications"]
        earlier = {a["player_id"]: (a["application_id"], a["origin_position"])
                   for a in apps if a["origin"] == "qualification" and a["origin_position"][0] < 0}
        assert earlier.keys() == early_q
        assert sum(pos == [-1, 1] for _, pos in earlier.values()) == 12
        assert sum(pos == [-1, 2] for _, pos in earlier.values()) == 4
        if slots:
            assert slots == earlier
        slots.update(earlier)


def _check_cutoffs(schedule, first, final, ranked, main):
    cut = schedule["main_cutoff"][EVENT]
    selected = list(cut["selected_main"])
    assert cut["position"] == [-2, 2] and len(selected) == 21
    assert selected[:4] == ranked[4:] and set(selected) <= main
    assert first["rankings"] == final["rankings"] == {EVENT: cut["ranking"]}
    committed = final["final_commitment_fields"][EVENT]
    assert committed["selected_main"] == selected and committed["position"] == [0, 2]
    assert committed["selected_qualification"][:4] == ranked[:4]
    assert committed["qualification_wc_allocation_pending"] == 2
    return selected


def test_one_player_can_apply_to_main_and_q_at_the_same_archived_position():
    from tests.api.test_gen2_ordinary_template_prior_publication import _package

    earlier_table = _reviewed().editions[0].opening_notice.prior
    names = [row.player_id for row in reversed(earlier_table.rows)]
    first = _crossing(names, qualification=(_group(-1, 2, count=16),))
    prior = _prior(names).model_copy(update={"record_id": "other-effective-table"})
    second = _package(prior, event="synthetic-z", seeded=True)
    request = first.model_copy(update={"editions": first.editions + second.editions})
    specs = _pilot(request).editions
    root, _ = _prepare("Synthetic native W52", CLOCK, _generation(96), compile_native_template_package(request))
    archive = reconstruct_main(root.world, specs)
    batch = archive.origins()[(-1, 2)]
    earlier = {pid for eid, pid, window in batch if eid == EVENT and window == "qualification"}
    later = {pid for eid, pid, window in batch if eid == "synthetic-z" and window == "main"}
    assert (len(batch), len(earlier), len(later), len(earlier & later)) == (45, 16, 29, 8)
    apps = archive.applications()
    for pid in earlier & later:
        pair = [app for app in apps if app.player_id == pid]
        assert [(a.origin, a.priority) for a in pair] == [("qualification", 1), ("main", 2)]
        assert pair[0].application_id != pair[1].application_id
        assert pair[0].origin_position == pair[1].origin_position == (-1, 2)
    assert reconstruct_main(root.world, specs[::-1]) == archive
    print("W52 opening preview combined 29 Main and 16 Q decisions with 8 shared applicants")
