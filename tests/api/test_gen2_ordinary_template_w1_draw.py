"""An original Final Commitment leads to W1 Draw without a live Q decision."""
import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource, SyntheticCommitmentSlot
from beta_engine.domain.tournaments.prestart_template import project_prestart_timing
from beta_engine.experiment_gen2.native_creation import _prepare
from beta_engine.experiment_gen2.ordinary_template_carry import reconstruct_main
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_archived_qualification import _reviewed
from tests.api.test_gen2_ordinary_template_carry import _group
from tests.api.test_gen2_ordinary_template_package import CLOCK, EVENT, _create, _selection, _source, timing_template
from tests.api.test_gen2_ordinary_template_prior_publication import _generation, _package, _pilot, _prior
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, PROPOSAL, period, timeline
from tests.api.test_gen2_ordinary_template_seed_execution import OPEN28, _exercise_seeded, _seeded

pytestmark = pytest.mark.pr_critical
DECISIONS = ("retain",) * 43 + ("withdraw",)


def _closed(players=tuple("abcdefgh"), *, effective=-1, slot=2, decisions=DECISIONS, version=6,
            play=2, shape=OPEN28, with_wc=True, event=EVENT, format_revision=2, slot_offsets=(0, 0), clock=CLOCK):
    shift = play - 2
    template = timing_template(
        revision=7 + int(play == 1), announcement_before_play_weeks=7, first_operation_before_play_weeks=5,
        main_open_before_play_weeks=5, main_duration_weeks=2, qualification_duration_weeks=2,
        final_commitment_before_play_weeks=2, draw_before_play_weeks=1,
    )
    base = _seeded(shape, with_wc=with_wc, revision=format_revision)
    main_count = shape[0] - shape[3]
    if not with_wc:
        shape = (shape[0], main_count, 0, *shape[3:])
    old, = base.editions
    source = _source(clock, shape, week=play, event=event)
    if slot_offsets != (0, 0):
        rounds = {
            lane: tuple(pos.model_copy(update={"slot": pos.slot + shift_by})
                        for pos in getattr(source.schedule, lane))
            for lane, shift_by in zip(("qualification", "main"), slot_offsets, strict=True)
        }
        source = source.model_copy(update={"schedule": source.schedule.model_copy(update=rounds)})
    item = _selection(source, shape, format_template=old.components.format_template, timing_template=template)
    item = item.model_copy(update={"nominations": old.nominations})
    timing = project_prestart_timing(
        template=template, edition=item.binding.timing_ref, schedule_fingerprint=source.schedule.fingerprint,
        first_play=source.schedule.qualification[0].week,
    )
    prior = _prior(players).model_copy(update={
        "effective": entry_position(clock, -3 + shift), "completed_through": entry_position(clock, -4 + shift),
    })
    commitment = None if decisions is None else SyntheticCommitmentSlot(
        effective=entry_position(clock, effective), slot=slot, decisions=decisions, source_fingerprint="e"*64,
    )
    notice = OpeningNoticeSource(
        schema_version=f"synthetic_opening_notice.v{version}", record_id=event + "-notice",
        event_id=event, provenance="Synthetic calendar evidence", source_fingerprint="b"*64,
        selection_fingerprint=item.notice_target, timing=timing, prior=prior, commitment=commitment,
        archived_main=(_group(-4 + shift), _group(-3 + shift, 2, count=main_count - 3)),
        archived_qualification=(_group(-2 + shift, count=12), _group(-1 + shift, count=44 - main_count - 12)),
    )
    return base.model_copy(update={
        "editions": (item.model_copy(update={"opening_notice": notice}),),
        "calendar": clock,
        "entry_ranking": timeline(period(clock, -3 + shift, -1, PROPOSAL), period(clock, 0, 10, LIVE)),
    })


def _players():
    prior = _reviewed().editions[0].opening_notice.prior
    return [row.player_id for row in reversed(prior.rows)]


@pytest.mark.parametrize("changes,reason", [
    ({"decisions": None}, "OPENING_COMMITMENT_REQUIRED"),
    ({"version": 5}, "OPENING_COMMITMENT_REQUIRED"),
    ({"version": 5, "decisions": None}, "OPENING_COMMITMENT_REQUIRED"),
    ({"decisions": DECISIONS[:-1]}, "OPENING_COMMITMENT_INCOMPLETE"),
    ({"decisions": ("withdraw",) + DECISIONS[1:]}, "OPENING_MAIN_WITHDRAWAL"),
    ({"effective": -2}, "OPENING_COMMITMENT_POSITION"),
    ({"slot": 1}, "OPENING_COMMITMENT_POSITION"),
    ({"slot": 3}, "OPENING_COMMITMENT_POSITION"),
])
def test_closed_q_requires_complete_prior_evidence(changes, reason):
    with pytest.raises(ValueError, match=reason):
        _pilot(_closed(**changes))


def test_changed_choice_invalidates_review_and_seals_the_actual_withdrawal():
    req = _closed(_players())
    changed = _closed(_players(), decisions=("retain",)*44)
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(req, compile_native_template_package(changed))
    root, facts = _prepare("Synthetic native W52", CLOCK, _generation(96), compile_native_template_package(req))
    archive = reconstruct_main(root.world, _pilot(req).editions)
    assert archive.fingerprint == facts["archived_main_fingerprint"]
    apps = archive.applications()
    removed, = [a for a in apps if a.status == "withdrawn"]
    assert removed.origin == "qualification" and removed.origin_position == (-1, 1)
    assert removed.player_id == max(a.player_id for a in apps if a.origin_position == (-1, 1))
    assert sum(a.status == "confirmed" for a in apps) == 43
    assert archive.model_copy(update={"commitments": ()}).fingerprint != archive.fingerprint


def _step(tour, stage):
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == stage
    receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    assert receipt["entry"]["week"] == 0
    tour.save()
    return receipt["entry"]


def _check_schedule(schedule):
    main = schedule["main_cutoff"][EVENT]
    final = schedule["final_commitment_fields"][EVENT]
    assert main["position"] == [-3, 2] and final["position"] == [-1, 2]
    assert main["selected_main"] == final["selected_main"] and len(main["selected_main"]) == 21
    assert main["ranking"] == final["ranking"]
    assert len(final["selected_qualification"]) == 14 and final["qualification_wc_allocation_pending"] == 2
    return final


def test_native_w1_draw_from_original_commitment(tmp_path):
    request = _closed(_players())
    cut = {}
    eligible = set()

    def enter(tour):
        root, = tour.view()["entry_portfolio"]["edition_lists"]
        assert len(root["applications"]) == 43
        assert all(a["status"] == "confirmed" for a in root["applications"])
        eligible.update(a["player_id"] for a in root["applications"])
        cut.update(_check_schedule(_step(tour, "schedule")))
        assert tour.view()["pending_auto_entry"]["stage"] == "draw"
        assert tour.view()["entry_portfolio"]["saved_slot"] is None

    inputs = _exercise_seeded(tmp_path, OPEN28, 2, request, 96, enter,
                              notice_cuts=[[0, [EVENT]], [1, [EVENT]], [3, [EVENT]]])
    assert inputs["entry_field_fingerprint"] == cut["field_fingerprint"]
    assert inputs["direct_main_player_ids"] == cut["selected_main"]
    assert inputs["ranking_snapshot_fingerprint"] == cut["ranking"]
    for field in ("direct_main_player_ids", "wild_card_player_ids", "qualification_player_ids"):
        assert set(inputs[field]) <= eligible
    print("W52 Draw W1 from 43 confirmed and 1 withdrawn, no live Entry decision", flush=True)


def test_other_w1_decisions_cannot_reopen_the_closed_field(tmp_path):
    ids = _players()
    req = _closed(ids)
    prior = _prior(ids).model_copy(update={"record_id": "other-table"})
    other = _package(prior, event="synthetic-z", seeded=True)
    mixed = req.model_copy(update={"editions": req.editions + other.editions})
    career = _create(tmp_path, mixed, players=96)
    with career.serve() as tour:
        initial, live = tour.view()["entry_portfolio"]["edition_lists"]
        assert all(a["status"] == "provisional" for a in live["applications"])
        final = _check_schedule(_step(tour, "schedule"))
        for _ in range(2):
            decision = _step(tour, "decide")
            assert set(decision["rankings"]) == {"synthetic-z"}
            assert tour.view()["entry_portfolio"]["edition_lists"][0] == initial
    with career.serve() as tour:
        assert _step(tour, "draw")["outcome"] == "drawn"
        edition, = tour.view()["state"]["editions"]
        inputs = edition["canonical_binding"]["draw_input"]
        assert inputs["entry_field_fingerprint"] == final["field_fingerprint"]
        saved = tour.view()["saved_head_revision_id"]
    assert career.audit()["head"] == saved
    print("W52 mixed W1, two live decisions, cold Draw and replay preserved the closed field")


def test_v2_closed_list_reads_the_w1_root_after_live_entry_drops_it(tmp_path):
    from tests.api.test_gen2_native_entry_portfolio import finish_due
    from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
    from tests.api.test_gen2_ordinary_template_package import _play

    req = _closed(_players())
    early, = req.editions
    source = _source(CLOCK, OPEN28, event="synthetic-z", week=7)
    later = _selection(source, OPEN28, format_template=early.components.format_template)
    later = _with_notice(later.model_copy(update={"nominations": early.nominations}))
    mixed = req.model_copy(update={"editions": (early, later)})
    career = _create(tmp_path, mixed, players=96, entry_result="entry_portfolio_result.v2")
    with career.serve() as tour:
        original = tour.view()["entry_portfolio"]["edition_lists"][0]["applications"]
        _check_schedule(_step(tour, "schedule"))
        assert _step(tour, "draw")["outcome"] == "drawn"
        tour.step("transition", "enter-w2")
        tour.save()
        w2 = finish_due(tour, 2)
        assert len(w2) == 2
        assert all(not e["portfolio_result"]["closed"] for e in w2)
        assert [len(g) for g in _play(tour, early.source.schedule.qualification)] == [8, 4]
        tour.step("transition", "enter-w3")
        tour.save()
        first, second = finish_due(tour, 3)
        closed, = first["portfolio_result"]["closed"]
        assert closed["edition_id"] == EVENT and closed["applications"] == 44
        assert not second["portfolio_result"]["closed"]
        assert all(a["edition_id"] != EVENT for a in second["portfolio_result"]["applications"])
        head = tour.view()["saved_head_revision_id"]
    with career.serve() as tour:
        restored = tour.view()["entry_portfolio"]["edition_lists"][0]
        assert restored["applications"] == original and len(original) == 43
        assert restored["draw_outcome"] == "drawn"
    assert career.audit()["head"] == head
    print("W52 v2 W3 drop 44, reopened 43 public applications from W1 root, Q played 12")
