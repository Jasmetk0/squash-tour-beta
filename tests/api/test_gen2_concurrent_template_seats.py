"""Two concurrent W52 draws. Keep one field sealed while the other loses two players."""
import json
import subprocess
import sys
from contextlib import closing
from functools import lru_cache

import pytest

from beta_engine.domain.tournaments.prestart_entry import Standing
from beta_engine.domain.tournaments.prestart_template import project_prestart_timing
from beta_engine.experiment_gen2.native_creation import _prepare
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from tests.api.test_gen2_ordinary_template_concurrent_opening import _member, _named
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, _create, _play, _selection, _source, award_template, format_template,
)
from tests.api.test_gen2_ordinary_template_prior_publication import _generation
from tests.api.test_gen2_ordinary_template_seed_execution import _assert_seed_binding
from tests.api.test_gen2_ordinary_template_w1_draw import _step

FEATURE = "synthetic-centre"
NEIGHBOUR = "synthetic-side"
SHORT = (28, 24, 0, 4, 4, 8, 8, 32, 4)
PADDED = (28, 24, 0, 4, 8, 8, 8, 32, 8)
LARGE = (128, 112, 0, 16, 8, 32, 32, 128, 8)


@lru_cache(maxsize=2)
def _roster(population):
    root, _ = _prepare("Synthetic native W52", CLOCK, _generation(population), None)
    return sorted(p.player_id for p in root.world.players if p.age_weeks_at_season_start >= 25*52)


def _opening(base, players, shape, seeds):
    source = _source(CLOCK, shape, event=FEATURE, week=1)
    fmt = format_template(
        shape, revision=shape[0]+shape[4]+seeds, qualification_seed_policy="template-count.v2", main_seeds=seeds,
        main_seed_policy="template-count.v1" if seeds == 16 else None,
    )
    template = base.components.timing_template
    item = _selection(source, shape, format_template=fmt, timing_template=template,
                      award_template=award_template(shape).model_copy(update={"revision": 2}))
    item = item.model_copy(update={"profile": base.profile})
    timing = project_prestart_timing(
        template=template, edition=item.binding.timing_ref, schedule_fingerprint=source.schedule.fingerprint,
        first_play=source.schedule.qualification[0].week,
    )
    old = base.opening_notice
    direct = shape[1]

    def slots(groups, ids):
        first, last = groups
        return _named((first, last.model_copy(update={"count": len(ids)-first.count})), ids)

    notice = old.model_copy(update={
        "selection_fingerprint": item.notice_target, "timing": timing,
        "archived_main": slots(old.archived_main, players[:direct]),
        "archived_qualification": slots(old.archived_qualification, players[direct:]),
        "commitment": old.commitment.model_copy(update={"decisions": ("retain",)*len(players)}),
    })
    return item.model_copy(update={"opening_notice": notice})


def _pair(shape, seeds):
    size = shape[1] + shape[3]*shape[4]
    population = 384 if seeds == 8 else 896
    players = _roster(population)[:size+60]
    assert len(players) == size+60
    table = tuple(Standing(player_id=pid, rank=i, points=len(players)+1-i)
                  for i, pid in enumerate(reversed(players), 1))
    base = _member(FEATURE, players[:60], table)
    first, = base.editions
    first = _opening(first, players[:size], shape, seeds)
    other, = _member(NEIGHBOUR, players[size:], table).editions
    return base.model_copy(update={
        "editions": (first, other), "availability_policy": CONCRETE_AVAILABILITY,
    }), population


@lru_cache(maxsize=1)
def _padded_seat_projection():
    """Only slot projection here. The full career proves the elimination records."""
    from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
    from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
    from beta_engine.domain.tournaments.frozen_main_seats import FrozenMainSeats, FrozenSeat
    from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package

    request, count = _pair(PADDED, 8)
    _, facts = _prepare("Synthetic native W52", CLOCK, _generation(count), compile_native_template_package(request))
    source = facts["prestart_draws"][FEATURE]
    draw = TournamentDrawAuthority.model_validate_json(json.dumps(source["draw"]))
    inputs = TournamentDrawInputAuthority.model_validate_json(json.dumps(source["draw_input"]))
    seed = next(slot for slot in draw.main.slots if slot.seed_number == 1)
    seat = FrozenSeat(previous=seed, withdrawn=seed.player_id, replacement=inputs.qualification_player_ids[0],
                      elimination_match_id="pending-proof", vacancy_fingerprint="b"*64)
    repair = FrozenMainSeats(
        schema_version="frozen_template_seats.v1", command_id="projection",
        previous_command=draw.generated_by_command_id,
        previous_draw=draw.fingerprint, revision_id="original", preview_fingerprint="c"*64, seats=(seat,),
    )
    return request, draw, inputs, repair


@pytest.mark.pr_critical
def test_existing_bye_is_not_a_vacancy():
    _, draw, inputs, repair = _padded_seat_projection()
    seat, = repair.seats
    bye = draw.main.slots[(seat.previous.slot_index-1) ^ 1]
    assert bye.entrant_kind == "bye"
    successor = repair.apply(draw, inputs)
    assert successor.main.slots[bye.slot_index-1] == bye
    assert successor.main.bye_slot_indexes == draw.main.bye_slot_indexes
    assert repair.original(successor) == draw
    with pytest.raises(ValueError, match="LL_PLAYED_LOSS_REQUIRED"):
        repair.verify_played(draw, ())
    invalid = seat.model_copy(update={"previous": bye})
    with pytest.raises(ValueError, match="LL_REQUIRES_OCCUPIED_MAIN_SLOT"):
        repair.model_copy(update={"seats": (invalid,)}).apply(draw, inputs)


def _seat_receipts(*, qualifier=False):
    from types import SimpleNamespace

    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand, CalendarTourCommit
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
    from beta_engine.domain.tournaments.draw_process_authority import TournamentDrawProcessAuthorityBuilder
    from beta_engine.experiment_gen2.ordinary_replacement_window import CandidateResponse, FrozenWindow, MainWithdrawal
    from beta_engine.experiment_gen2.template_seat_command import SeatCommand

    request, draw, inputs, repair = _padded_seat_projection()
    seat, = repair.seats
    if qualifier:
        section = draw.qualification_brackets[0]
        placeholder = next(slot for slot in draw.main.slots if slot.placeholder_id == section.section_id)
        winner = next(s.player_id for s in section.slots if s.player_id and s.player_id != seat.replacement)
        seat = seat.model_copy(update={"previous": placeholder, "withdrawn": winner})
        repair = repair.model_copy(update={"seats": (seat,)})
    process = TournamentDrawProcessAuthorityBuilder.build(
        draw=draw, command_id="windows", main_process_window_count=3, qualification_process_window_count=2,
    )
    window = FrozenWindow(
        schema_version="frozen-main-ll.v1", revision_id=repair.revision_id, process=process, main_window=3,
        withdrawals=(MainWithdrawal(player_id=seat.withdrawn, vacancy_ordinal=1),),
        responses=(CandidateResponse(player_id=seat.replacement, status="available"),), order_fingerprint="e"*64,
    )
    intent = SeatCommand(
        schema_version="native_template_seats.v1", selection=request, ranking_policy_sha256="a"*64,
        window=window, preview_fingerprint=repair.preview_fingerprint,
    )
    command = CalendarTourCommand(
        action="resolve-live-entry", command_id=repair.command_id,
        expected_saved_head=repair.revision_id, expected_checkpoint_fingerprint="1"*64,
        expected_tour_fingerprint="2"*64, operator_label="admin", audit_reason="Review LL replacements",
        data=intent.model_dump(mode="json"),
    )
    confirmation = CalendarTourCommit(
        command=command, expected_preview_fingerprint="3"*64, explicit_confirmation=True,
    )
    receipt = CalendarTourReceipt(
        command_id=repair.command_id, request=confirmation.model_dump(mode="json"),
        result=dict(command_id=repair.command_id, action=command.action, manual_save_required=True,
                    template_seats=repair.model_dump(mode="json"),
                    effective_draw=repair.apply(draw, inputs).fingerprint),
    )
    original = CalendarTourReceipt(
        command_id=repair.previous_command, request={}, result={"draw": draw.model_dump(mode="json")},
    )
    return SimpleNamespace(main_repair=repair, draw_input=inputs), original, receipt


@pytest.mark.pr_critical
def test_saved_qualifier_cannot_release_another_sections_main_placeholder():
    from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority

    binding, original, _ = _seat_receipts(qualifier=True)
    draw = TournamentDrawAuthority.model_validate_json(json.dumps(original.result["draw"]))
    repair = binding.main_repair
    seat, = repair.seats
    first, other = draw.qualification_brackets[:2]
    assert seat.previous.placeholder_id == first.section_id
    foreign = next(s.player_id for s in other.slots if s.player_id and s.player_id != seat.replacement)
    assert foreign in binding.draw_input.qualification_player_ids
    before = draw.fingerprint
    changed = seat.model_copy(update={"withdrawn": foreign})
    with pytest.raises(ValueError, match="LL_WRONG_QUALIFICATION_SECTION"):
        repair.model_copy(update={"seats": (changed,)}).apply(draw, binding.draw_input)
    assert repair.original(repair.apply(draw, binding.draw_input)) == draw
    assert draw.fingerprint == before


@pytest.mark.pr_critical
def test_signed_seat_receipt_requires_exact_slot_types_and_command_identity():
    from beta_engine.experiment_gen2.template_seat_command import verify_receipt

    binding, original, receipt = _seat_receipts()
    verify_receipt(binding, original, receipt)
    index = binding.main_repair.seats[0].previous.slot_index
    for field, alias in (("slot_index", float(index)), ("seed_number", True)):
        altered = receipt.model_copy(deep=True)
        altered.result["template_seats"]["seats"][0]["previous"][field] = alias
        assert altered.result == receipt.result
        with pytest.raises(ValueError, match="LL_RECEIPT_MISMATCH"):
            verify_receipt(binding, original, altered)
    for changes in ({"manual_save_required": 1}, {"command_id": "other"}, {"action": "draw"}):
        altered = receipt.model_copy(update={"result": {**receipt.result, **changes}})
        with pytest.raises(ValueError, match="LL_RECEIPT_MISMATCH"):
            verify_receipt(binding, original, altered)
    verify_receipt(binding, original, receipt)


@pytest.mark.pr_critical
def test_signed_seat_receipt_requires_complete_confirmation():
    from beta_engine.experiment_gen2.template_seat_command import verify_receipt

    binding, original, receipt = _seat_receipts()
    for field in ("explicit_confirmation", "expected_preview_fingerprint"):
        altered = receipt.model_copy(deep=True)
        del altered.request[field]
        error = "LL_MISSING_CONFIRMATION" if field == "explicit_confirmation" else "LL_RECEIPT_MISMATCH"
        with pytest.raises(ValueError, match=error):
            verify_receipt(binding, original, altered)

    for field in ("seed", "edition_id", "expected_checkpoint_fingerprint", "audit_reason"):
        altered = receipt.model_copy(deep=True)
        del altered.request["command"][field]
        with pytest.raises(ValueError, match="LL_RECEIPT_MISMATCH"):
            verify_receipt(binding, original, altered)

    for field, value in (("expected_tour_fingerprint", None), ("expected_tour_fingerprint", "invalid"),
                         ("expected_checkpoint_fingerprint", "invalid")):
        altered = receipt.model_copy(deep=True)
        altered.request["command"][field] = value
        with pytest.raises(ValueError, match="LL_RECEIPT_MISMATCH"):
            verify_receipt(binding, original, altered)

    altered = receipt.model_copy(deep=True)
    altered.request["explicit_confirmation"] = 1
    with pytest.raises(ValueError, match="LL_MISSING_CONFIRMATION"):
        verify_receipt(binding, original, altered)

    # The live seat command accepts a nonempty label or reason containing spaces.
    accepted = receipt.model_copy(deep=True)
    accepted.request["command"].update(operator_label=" ", audit_reason=" ")
    verify_receipt(binding, original, accepted)
    verify_receipt(binding, original, receipt)


@pytest.mark.pr_critical
def test_saved_seats_require_the_same_draw_withdrawals_and_available_replacements():
    from beta_engine.experiment_gen2.template_seat_command import verify_receipt

    binding, original, receipt = _seat_receipts()
    window = receipt.request["command"]["data"]["window"]
    response, = window["responses"]
    for changes, error in (
        ({"process": {**window["process"], "branch_id": "foreign"}}, "LL_PROCESS_DRAW_MISMATCH"),
        ({"main_window": 2}, "LL_MAIN_NOT_FROZEN"),
        ({"withdrawals": [{"player_id": "other", "vacancy_ordinal": 1}]}, "LL_RECEIPT_MISMATCH"),
        ({"responses": [response, response]}, "LL_RECEIPT_MISMATCH"),
        ({"responses": [{**response, "status": "declined"}]}, "LL_RECEIPT_MISMATCH"),
    ):
        altered = receipt.model_copy(deep=True)
        altered.request["command"]["data"]["window"].update(changes)
        with pytest.raises(ValueError, match=error):
            verify_receipt(binding, original, altered)
    verify_receipt(binding, original, receipt)


@pytest.mark.pr_critical
@pytest.mark.parametrize("qualifier", [False, True])
def test_saved_seats_reject_foreign_and_withdrawn_respondents(qualifier):
    from beta_engine.experiment_gen2.template_seat_command import verify_receipt

    binding, original, receipt = _seat_receipts(qualifier=qualifier)
    seat, = binding.main_repair.seats
    field = binding.draw_input.qualification_player_ids
    assert (seat.withdrawn in field) is qualifier
    other = next(pid for pid in field if pid not in (seat.replacement, seat.withdrawn))
    replies = receipt.request["command"]["data"]["window"]["responses"]
    replies.insert(0, {"player_id": other, "status": "declined"})
    verify_receipt(binding, original, receipt)
    for player in ("outside-this-draw", seat.withdrawn):
        altered = receipt.model_copy(deep=True)
        altered.request["command"]["data"]["window"]["responses"][0]["player_id"] = player
        with pytest.raises(ValueError, match="LL_RECEIPT_MISMATCH"):
            verify_receipt(binding, original, altered)
    verify_receipt(binding, original, receipt)


@pytest.mark.pr_critical
def test_saved_response_scope_distinguishes_opening_and_terminal_byes():
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.template_seat_command import _possible_respondents

    def section(*ids):
        return SimpleNamespace(slots=tuple(SimpleNamespace(player_id=pid) for pid in ids))

    automatic = section("auto", None)
    contested = section("first-round-bye", None, "a", "b")
    draw = SimpleNamespace(qualification_brackets=(automatic, contested))
    assert _possible_respondents(draw) == {"first-round-bye", "a", "b"}


def _adopt(tour, request, sources, seeds):
    scheduled = _step(tour, "schedule")
    for item in request.editions:
        eid = item.source.edition_id
        adopted = _step(tour, "adopt-draw")
        assert adopted["edition_id"] == eid and not adopted["commitment_review"]
        assert adopted["original_draw_fingerprint"] == scheduled["prestart_draws"][eid]
        source = sources[eid]
        _assert_seed_binding(item, source, source["draw"])
        raw = source["draw_input"]
        n = seeds if eid == FEATURE else 8
        assert len(raw["main_seed_player_ids"]) == n
        assert len(raw["qualification_player_ids"]) == sum(item.components.format_template.qualification_sections)
    assert _field(sources[FEATURE]).isdisjoint(_field(sources[NEIGHBOUR]))


def _field(source):
    raw = source["draw_input"]
    return set(raw["direct_main_player_ids"] + raw["qualification_player_ids"])


def _preview(path, run, owner, selection):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.ordinary_template_lucky_losers import saved_lucky_loser_order
    from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
    from beta_engine.experiment_gen2.template_seat_preview import preview_template_seats
    from tests.support.template_seats import _check_seats, _window

    request = NativeTemplatePackage.model_validate_json(selection)
    policy = request.editions[0].opening_notice.prior.policy
    digest = canonical_hash(policy.model_dump(mode="json"))
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, owner, pointer=owner)) as rt:
        target = rt.history_edition(FEATURE)
        binding = target.canonical_binding
        order = saved_lucky_loser_order(rt, request, binding, ranking_policy_sha256=digest)
        first = order.qualification_terminal_match_ids[0]
        winner = rt.match_detail(first).result.winner_player_id
        window = _window(rt.head_id, target.draw, binding.draw_input, order, winner)
        preview = preview_template_seats(rt, request, binding, ranking_policy_sha256=digest, window=window)
        _check_seats(preview, target.draw, binding.draw_input, order)
        other = rt.history_edition(NEIGHBOUR)
        if len(binding.draw_input.qualification_player_ids) == 32:
            # Both Q fields are complete and equal-sized. A valid window
            # belonging to the other event must still be rejected.
            with pytest.raises(ValueError, match="LL_PROCESS_DRAW_MISMATCH"):
                preview_template_seats(rt, request, other.canonical_binding, ranking_policy_sha256=digest, window=window)
        return dict(schema_version="native_template_seats.v1", window=window.model_dump(mode="json"),
                    ranking_policy_sha256=digest, selection=request.model_dump(mode="json"),
                    preview_fingerprint=preview.fingerprint)


def _editions(view):
    return {row["edition"]["edition_id"]: row for row in view["state"]["editions"]}


def _repair(career, request, before):
    from tests.api.test_gen2_saved_template_seats import _check_repaired_edition

    data = json.loads(subprocess.check_output(
        [sys.executable, "-m", "tests.api.test_gen2_concurrent_template_seats",
         str(career.database), career.run, career.source],
        input=request.model_dump_json(), text=True, timeout=150,
    ))
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == before["tour_fingerprint"]
        wrong = dict(data, preview_fingerprint="e"*64)
        tour.review("resolve-live-entry", "wrong-ll", data=wrong, expected=409)
        response = tour.step("resolve-live-entry", "repair-main", data=data)
        assert not tour.view()["saved"]
        saved = tour.save()
        tour.review("resolve-live-entry", "repeat-ll", data=data, expected=409)
    previous, current = _editions(before), _editions(saved)
    assert previous[NEIGHBOUR] == current[NEIGHBOUR]
    _check_repaired_edition(previous[FEATURE], current[FEATURE])
    repair = current[FEATURE]["canonical_binding"]["main_repair"]
    assert repair == response["template_seats"] and repair["revision_id"] == before["saved_head_revision_id"]
    _check_fixed_slots(previous[FEATURE], current[FEATURE], repair)
    return saved, repair


def _check_fixed_slots(old, new, repair):
    original = old["draw"]["main"]
    updated = new["draw"]["main"]
    assert original["bye_slot_indexes"] == updated["bye_slot_indexes"]
    assert original["nodes"] == updated["nodes"]
    changed = {seat["previous"]["slot_index"] for seat in repair["seats"]}
    assert changed == {a["slot_index"] for a, b in zip(original["slots"], updated["slots"], strict=True) if a != b}
    if original["bye_slot_indexes"]:
        assert len(original["bye_slot_indexes"]) == 4
        seed = repair["seats"][0]["previous"]
        assert seed["seed_number"] == 1
        opponent = ((seed["slot_index"] - 1) ^ 1) + 1
        assert opponent in original["bye_slot_indexes"]
    slots = {s["slot_index"]: s for s in updated["slots"]}
    for seat in repair["seats"]:
        slot = slots[seat["previous"]["slot_index"]]
        assert slot["entry_status"] == "lucky_loser" and slot["player_id"] == seat["replacement"]
        assert slot.get("seed_number") is None
        assert not slot["is_seed_protected"]


def _qualification_winners(raw, q, size, winners):
    expected_sections = 16 if size == 128 else 4
    q_width = len(raw["qualification_player_ids"]) // expected_sections
    q_rounds = [set(group).intersection(winners) for group in q]
    q_depth = q_width.bit_length() - 1
    assert [len(r) for r in q_rounds] == [
        expected_sections * (q_width >> i) for i in range(1, len(q) + 1)
    ]
    terminals = q_rounds[q_depth-1]
    return {winners[mid] for mid in terminals}


def _active_field(binding, qualified, size):
    raw = binding["draw_input"]
    active = set(raw["direct_main_player_ids"]) | qualified
    for seat in (binding.get("main_repair") or {}).get("seats", []):
        active.remove(seat["withdrawn"])
        active.add(seat["replacement"])
    assert len(active) == size
    return active


def _main_points(matches, main, active, winners):
    size = len(active)
    depth = (size - 1).bit_length()
    rounds = [set(group).intersection(winners) for group in main[:depth]]
    capacity = 1 << depth
    counts = [capacity >> i for i in range(1, capacity.bit_length())]
    counts[0] -= capacity-size
    assert [len(r) for r in rounds] == counts
    ids = set().union(*rounds)
    entrants = {m[key] for m in matches if m["match_id"] in ids for key in ("player_a_id", "player_b_id")}
    assert entrants == active
    main_points = dict.fromkeys(active, 100-10*len(rounds))
    for stage, group in enumerate(rounds, 1):
        for mid in group:
            main_points[winners[mid]] = 100-10*(len(rounds)-stage)
    return main_points


def _check_points(view, event, binding, q, main, size):
    evidence = view["edition_evidence"][event]
    matches, results = evidence["matches"], evidence["results"]
    winners = {m["match_id"]: m["winner_player_id"] for m in matches}
    raw = binding["draw_input"]
    qualified = _qualification_winners(raw, q, size, winners)
    active = _active_field(binding, qualified, size)
    main_points = _main_points(matches, main, active, winners)
    q_points = dict.fromkeys(raw["qualification_player_ids"], 3)
    q_points.update(dict.fromkeys(qualified, 20))
    expected = {p: (main_points.get(p, 0), q_points.get(p, 0)) for p in active | q_points.keys()}
    assert len(results) == len(expected)
    assert {r["player_id"]: (r["main_points"], r["qualification_points"]) for r in results} == expected
    return {p: sum(pair) for p, pair in expected.items()}


def _published(view, proofs, q, main, shape):
    size = shape[0]
    totals = _check_points(view, FEATURE, proofs[0], q, main, size)
    other = _check_points(view, NEIGHBOUR, proofs[1], q, main, 32)
    assert totals.keys().isdisjoint(other)
    ranking = view["state"]["rankings"][-1]
    assert ranking["policy"]["best_n"] == 15
    assert {r["player_id"]: r["points"] for r in ranking["rows"] if r["points"]} == totals | other
    matches = [m for eid in (FEATURE, NEIGHBOUR) for m in view["edition_evidence"][eid]["matches"]]
    assert len(matches) == len({m["match_id"] for m in matches}) == size-1 + shape[3]*(shape[4]-1) + 59
    assert {m["match_id"] for m in matches} == {mid for group in q + main for mid in group}
    assert all(m["rally_count"] > 0 for m in matches)
    print("W3 published", len(matches), "matches", sum(m["rally_count"] for m in matches), "rallies", flush=True)


@pytest.mark.smoke
@pytest.mark.parametrize("shape,seeds", [
    pytest.param(SHORT, 8, id="short"),
    pytest.param(PADDED, 8, id="padded"),
    pytest.param(LARGE, 16, id="large16"),
    pytest.param(LARGE, 32, id="large32"),
])
def test_concurrent_saved_replacements(tmp_path, shape, seeds):
    from tests.api.test_gen2_ordinary_template_opening_parallel_draws import _recover

    request, population = _pair(shape, seeds)
    schedule = request.editions[0].source.schedule
    remaining = request.editions[1].source.schedule.qualification[len(schedule.qualification):]
    career = _create(tmp_path, request, players=population)
    with career.serve() as tour:
        _adopt(tour, request, career.opening["prestart_draws"], seeds)
        q = _play(tour, schedule.qualification)
        assert [len(r) for r in q] == {SHORT: [24, 12], PADDED: [32, 16, 8], LARGE: [80, 40, 20]}[shape]
        before = tour.view()
    print("W1 target Q complete, remaining adjacent rounds", len(remaining), flush=True)
    saved, repair = _repair(career, request, before)
    assert len(repair["seats"]) == 2
    proofs = tuple(_editions(saved)[eid]["canonical_binding"] for eid in (FEATURE, NEIGHBOUR))
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == saved["tour_fingerprint"]
        if remaining:
            tail = _play(tour, remaining)
            assert [len(r) for r in tail] == [4]
            q.extend(tail)
        tour.step("transition", "enter-main")
        tour.save()
        main = _play(tour, schedule.main)
        for event in (NEIGHBOUR, FEATURE):
            tour.step("confirm-result", f"confirm-{event}", edition_id=event)
            tour.save()
        tour.step("transition", "publish")
        published = tour.save()
    _published(published, proofs, q, main, shape)
    cuts = [[i, [FEATURE, NEIGHBOUR]] for i in range(3)]
    _recover(career, request, proofs, before, published, notice_cuts=cuts,
             replay_timeout=600 if shape == LARGE else 120)


if __name__ == "__main__":
    print(json.dumps(_preview(*sys.argv[1:], sys.stdin.read())))
