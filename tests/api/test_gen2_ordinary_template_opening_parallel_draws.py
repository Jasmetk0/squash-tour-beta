"""Two synthetic Entry windows, a single W7 and independent Saved publications."""
import pytest

from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.experiment_gen2.native_commitment_review import ReviewedTransfer
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_best_n import _assert_best_fifteen_by_edition, _replay_from_root
from tests.api.test_gen2_ordinary_template_full_fields import _check_awards
from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
from tests.api.test_gen2_ordinary_template_notice_boundary import _public
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, _audit_saved_evidence, _create, _inspect, _play, _request, _source, binding, timing_template,
)
from tests.api.test_gen2_ordinary_template_seed_execution import _assert_seed_binding, _seeded
from tests.api.test_gen2_ordinary_template_wild_cards import OPEN28, OPEN32

pytestmark = pytest.mark.pr_critical
EARLY = "synthetic-early-m28"
LATER = "synthetic-later-m32"
CUTS = [[0, [EARLY]], [1, [EARLY, LATER]], [6, [EARLY, LATER]]]
MOVE = ReviewedTransfer(
    from_edition_id=LATER, from_site_id="site-b", to_site_id="site-a",
    after_position=(6, 7), by_position=(6, 8),
)


def _edition(shape, eid, first_slot, site):
    early = eid == EARLY
    base, = _seeded(shape, with_wc=early, revision=2 if early else 3).editions
    source = _source(CLOCK, shape, event=eid, week=7)
    plan = KnockoutRunSchedule.on_one_week(
        week=source.schedule.qualification[0].week, qualification=(first_slot, first_slot + 1),
        main=tuple(range(first_slot + 2, first_slot + 7)),
    )
    source = source.model_copy(update={"schedule": plan})
    parts = base.components
    if not early:
        timing = timing_template(
            revision=2, announcement_before_play_weeks=5, first_operation_before_play_weeks=4,
            main_open_before_play_weeks=4, final_commitment_before_play_weeks=2,
        )
        parts = parts.model_copy(update={"timing_template": timing})
    return base.model_copy(update={
        "profile": base.profile.model_copy(update={"site_id": site}),
        "components": parts, "source": source, "binding": binding(parts, source.witness),
    })


def _pair(*, collision=False, move=MOVE):
    # The earlier announcement plays second. Neither ID nor Draw order decides priority.
    early = _edition(OPEN28, EARLY, 1 if collision else 8, "site-a")
    later = _edition(OPEN32, LATER, 1, "site-a" if collision else "site-b")
    if move is not None:
        early = early.model_copy(update={"reviewed_transfers": (move,)})
    return _request(_with_notice(early), later).model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})


@pytest.mark.parametrize("change", [
    {"from_edition_id": "synthetic-other"}, {"from_site_id": "site-c"},
    {"after_position": (6, 6)}, {"by_position": (6, 9)},
])
def test_opening_transfer_must_match_both_owned_schedules(change):
    request = _pair(move=MOVE.model_copy(update=change))
    with pytest.raises(ValueError, match="Reviewed transfer does not match"):
        compile_native_template_package(request)


def test_opening_transfer_cannot_be_substituted_after_review():
    original, later = _pair().editions
    changed = original.model_copy(update={"reviewed_transfers": ()})
    with pytest.raises(ValueError, match="OPENING_NOTICE_SELECTION_MISMATCH"):
        compile_native_template_package(_request(changed, later))
    with pytest.raises(ValueError, match="Reviewed transfer does not match"):
        compile_native_template_package(_pair(collision=True))
    with pytest.raises(ValueError, match="explicit availability policy"):
        compile_native_template_package(_request(original, later))


def _play_opening_weeks(tour):
    assert _public(tour.view()) == {EARLY}
    weeks = {}
    for week in range(1, 6):
        weeks[week] = finish_due(tour, week)
        tour.step("transition", f"open-w{week+1}")
        if week == 1:
            assert _public(tour.view()) == {EARLY}
        saved = tour.save()
        assert _public(saved) == {EARLY, LATER}
        announced = saved["state"]["transitions"][-1]["public_event"].get("announced_edition_ids", [])
        assert announced == ([LATER] if week == 1 else [])
    return weeks


def _check_opening_references(weeks):
    assert [len(rows) for rows in weeks.values()] == [1, 2, 2, 2, 2]
    for week, expected in ((2, set()), (3, {EARLY}), (4, {EARLY, LATER}), (5, {LATER})):
        assert all(set(row["rankings"]) == expected for row in weeks[week])
    refs = weeks[4][-1]["rankings"]
    assert refs[EARLY] != refs[LATER]
    assert weeks[3][-1]["rankings"][EARLY] == refs[EARLY]
    assert weeks[5][-1]["rankings"][LATER] == refs[LATER]
    assert weeks[4][-1]["final_commitment_fields"][EARLY]["qualification_wc_allocation_pending"] == 2
    return refs


def _entry(tour):
    weeks = _play_opening_weeks(tour)
    refs = _check_opening_references(weeks)
    attention = [note for rows in weeks.values() for row in rows for note in row.get("cutoff_attention", [])]
    return refs, attention


def _draw(tour, item, ranking):
    eid = item.source.edition_id
    due = tour.view()["pending_auto_entry"]
    assert (due["stage"], due["edition_id"]) == ("draw", eid)
    result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    entry = result["entry"]
    assert entry["outcome"] == "drawn" and entry["ranking"] == ranking
    if eid == EARLY:
        for lane in ("initial_wild_card_authority", "initial_qualification_wild_card_authority"):
            assert result[lane]["slots"][0]["source"] == "reserve_wc"
    assert len(result["draw"]["main"]["bye_slot_indexes"]) == (4 if eid == EARLY else 0)
    saved = tour.save()
    row, = (r for r in saved["state"]["editions"] if r["edition"]["edition_id"] == eid)
    frozen = row["canonical_binding"]
    _assert_seed_binding(item, frozen, result["draw"])
    return frozen, entry["commitment_review"]


def _both_draws(tour, request, refs):
    proofs = [_draw(tour, item, refs[item.source.edition_id]) for item in request.editions]
    (first, warnings), (second, other) = proofs
    assert warnings == other
    note, = warnings
    fields = []
    for proof in (first, second):
        raw = proof["draw_input"]
        fields.append(set(raw["direct_main_player_ids"] + raw["qualification_player_ids"]
                          + raw.get("wild_card_player_ids", [])))
    assert [len(field) for field in fields] == [40, 44]
    assert note["players_in_both_fields"] == len(fields[0] & fields[1]) > 0
    return (first, second), note


def _check_publication(view, request, proofs, rounds, *, publication=7):
    match_ids = set()
    rallies = 0
    for item, proof in zip(request.editions, proofs, strict=True):
        eid = item.source.edition_id
        q, main = rounds[eid]
        evidence = view["edition_evidence"][eid]
        matches = evidence["matches"]
        assert len(matches) == (39 if eid == EARLY else 43)
        assert {mid for group in q + main for mid in group} == {m["match_id"] for m in matches}
        _check_awards(proof, q, main, matches, evidence["results"])
        match_ids.update(m["match_id"] for m in matches)
        rallies += sum(m["rally_count"] for m in matches)
    assert len(match_ids) == 82
    _, counted = _assert_best_fifteen_by_edition(
        view, [(publication, e) for e in request.editions], match_ids, CLOCK, publication,
    )
    assert counted == {EARLY, LATER}
    return rallies


def _recover(career, request, proofs, between, final, *, notice_cuts, replay_timeout=120):
    branch = "parallel-fork"
    career.fork(branch=branch, revision="parallel-root")
    with career.serve(branch=branch) as tour:
        tour.restore(between["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        assert tour.view()["tour_fingerprint"] == between["tour_fingerprint"]
        tour.restore(final["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        restored = tour.view()
        assert restored["tour_fingerprint"] == final["tour_fingerprint"]
        assert restored["edition_evidence"] == final["edition_evidence"]
    for pointer, view in ((career.source, final), (branch, restored)):
        _replay_from_root(career, view, branch=pointer, timeout=replay_timeout)
        print(f"W52 root Replay verified for {pointer}", flush=True)
        _inspect(career, pointer, request, view, *proofs, notice_cuts=notice_cuts)


def _play_one(tour, item):
    plan = item.source.schedule
    return _play(tour, plan.qualification), _play(tour, plan.main)


def test_opening_transfer_plays_both_draws_and_publishes_once(tmp_path):
    _play_pair(tmp_path, _pair(), _entry, CUTS)


def _play_pair(tmp_path, request, enter, notice_cuts):
    early, later = request.editions
    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        refs, attention = enter(tour)
        assert not attention
        proofs, note = _both_draws(tour, request, refs)
        assert note["kind"] == "reviewed_separate_venue_transfer"
        assert note["transfer"] == MOVE.model_dump(mode="json")
        tour.step("transition", "play-both")
        tour.save()
        rounds = {LATER: _play_one(tour, later)}
        between = tour.view()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == between["saved_head_revision_id"]
        rounds[EARLY] = _play_one(tour, early)
        for eid in (LATER, EARLY):
            tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
            tour.save()
        tour.step("transition", "publish-both")
        final = tour.save()
    rallies = _check_publication(final, request, proofs, rounds)
    _recover(career, request, proofs, between, final, notice_cuts=notice_cuts)
    print(f"W52 mixed opening M28+M32 matches=82 rallies={rallies} shared={note['players_in_both_fields']} "
          "ranking=W8 replay=2 restore=2 fork=1")
    return proofs


def test_opening_actual_collision_preserves_both_draws(tmp_path):
    request = _pair(collision=True, move=None)
    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        refs, attention = _entry(tour)
        assert attention and all(row["reason"] == "potential_schedule_overlap" for row in attention)
        proofs, note = _both_draws(tour, request, refs)
        assert note["kind"] == "potential_schedule_overlap"
        tour.step("transition", "open-conflict")
        before = tour.save()
        conflicts = before["next_slot"]["conflicts"]
        assert conflicts
        assert "collides in" in str(tour.review("next-slot", "blocked-slot", expected=409))
        for mid in conflicts[0]["match_ids"]:
            rejected = tour.review("next-match", "blocked-" + mid, data={"match_id": mid}, expected=409)
            assert "collides in" in str(rejected)
        assert tour.view()["saved_head_revision_id"] == before["saved_head_revision_id"]
    with career.serve() as tour:
        after = tour.view()
        assert after["saved"] and after["next_slot"] == before["next_slot"]
        assert after["tour_fingerprint"] == before["tour_fingerprint"]
    assert career.audit()["head"] == before["saved_head_revision_id"]
    # No match has been played. Authenticate both signed Draws directly,
    # without asking the completed-match reader for nonexistent results.
    assert not after["edition_evidence"]
    _audit_saved_evidence(career, career.source, {
        "selection": request.model_dump_json(), "revision": after["saved_head_revision_id"],
        "bindings": proofs, "matches": {}, "notice_cuts": CUTS,
    })
    print(f"W52 collision conflicts={len(conflicts)} shared={note['players_in_both_fields']} "
          "both draws retained, no automatic priority")


def test_opening_missing_transfer_does_not_choose_the_first_draw(tmp_path):
    request = _pair(move=None)
    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        _, attention = _entry(tour)
        assert attention and {row["reason"] for row in attention} == {"travel_unresolved"}
        before = tour.view()
        due = before["pending_auto_entry"]
        assert (due["edition_id"], due["stage"]) == (EARLY, "draw")
        rejected = tour.review("resolve-live-entry", due["command_id"], data=due["data"], expected=409)
        assert "lack reviewed movement availability" in str(rejected)
        assert "No automatic priority or sanction" in str(rejected)
        assert tour.view()["saved_head_revision_id"] == before["saved_head_revision_id"]
    with career.serve() as tour:
        restored = tour.view()
        assert restored["tour_fingerprint"] == before["tour_fingerprint"]
        assert restored["pending_auto_entry"] == due
        assert _public(restored) == {EARLY, LATER}
        assert all(row["draw_outcome"] is None for row in restored["entry_portfolio"]["edition_lists"])
    assert career.audit()["head"] == before["saved_head_revision_id"]
    print("W52 missing transfer refused before either Draw, both entries preserved")
