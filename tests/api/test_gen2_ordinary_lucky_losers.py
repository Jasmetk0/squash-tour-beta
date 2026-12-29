"""Cold LL reconstruction under the original ranking, including on a restored Fork."""
from contextlib import closing
import json
import subprocess
import sys

import pytest

from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _create, _draw, _entry, _play, _request, _selection, _source,
)


def _frozen_window_contract():
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.draw_process_authority import TournamentDrawProcessAuthorityBuilder
    from beta_engine.experiment_gen2.ordinary_replacement_window import CandidateResponse, FrozenWindow, MainWithdrawal

    draw = SimpleNamespace(run_id="run", branch_id="branch", event_id="event",
                           fingerprint="d" * 64, qualification_brackets=("Q1",))
    order = SimpleNamespace(fingerprint="a" * 64, ordered_player_ids=("third", "first"))
    process = TournamentDrawProcessAuthorityBuilder.build(
        draw=draw, command_id="windows", main_process_window_count=3, qualification_process_window_count=2,
    )
    window = FrozenWindow(
        schema_version="frozen-main-ll.v1", revision_id="head", process=process, main_window=3,
        withdrawals=(MainWithdrawal(player_id="main-a", vacancy_ordinal=2),
                     MainWithdrawal(player_id="main-z", vacancy_ordinal=1)),
        responses=(CandidateResponse(player_id="first", status="available"),
                   CandidateResponse(player_id="third", status="declined")),
        order_fingerprint=order.fingerprint,
    )
    return window, draw, order


@pytest.mark.pr_critical
def test_frozen_window_keeps_vacancy_chronology_separate_from_candidate_order():
    from beta_engine.experiment_gen2.ordinary_replacement_window import _normalize

    window, draw, order = _frozen_window_contract()
    original = window.model_dump_json()
    normalized = _normalize(window, draw, order)
    assert normalized.withdrawals == window.withdrawals[::-1]
    assert normalized.responses == window.responses[::-1]
    assert _normalize(normalized, draw, order) == normalized
    assert window.model_dump_json() == original


@pytest.mark.pr_critical
def test_frozen_window_rejects_duplicate_or_foreign_players_and_ordinal_gaps():
    from beta_engine.experiment_gen2.ordinary_replacement_window import _normalize

    window, draw, order = _frozen_window_contract()
    later, earlier = window.withdrawals
    replies = window.responses
    foreign = replies[0].model_copy(update={"player_id": "unranked"})
    for responses in (replies + replies[:1], (foreign, replies[1])):
        with pytest.raises(ValueError, match="^LL_RESPONSE_SET$"):
            _normalize(window.model_copy(update={"responses": responses}), draw, order)
    for conflict in ({"vacancy_ordinal": 3}, {"vacancy_ordinal": 1}, {"player_id": earlier.player_id}):
        rows = (earlier, later.model_copy(update=conflict))
        with pytest.raises(ValueError, match="^LL_VACANCY_CHRONOLOGY$"):
            _normalize(window.model_copy(update={"withdrawals": rows}), draw, order)


@pytest.mark.pr_critical
def test_frozen_window_reports_draw_and_order_mismatches_before_ambiguous_evidence():
    from beta_engine.experiment_gen2.ordinary_replacement_window import _normalize

    window, draw, order = _frozen_window_contract()
    later = window.withdrawals[0]
    invalid = dict(responses=(), withdrawals=(later,))
    with pytest.raises(ValueError, match="^LL_VACANCY_CHRONOLOGY$"):
        _normalize(window.model_copy(update=invalid), draw, order)
    invalid["order_fingerprint"] = "b" * 64
    with pytest.raises(ValueError, match="^LL_STALE_ORDER$"):
        _normalize(window.model_copy(update=invalid), draw, order)
    invalid["main_window"] = 2
    with pytest.raises(ValueError, match="^LL_MAIN_NOT_FROZEN$"):
        _normalize(window.model_copy(update=invalid), draw, order)
    invalid["process"] = window.process.model_copy(update={"branch_id": "other"})
    with pytest.raises(ValueError, match="^LL_PROCESS_DRAW_MISMATCH$"):
        _normalize(window.model_copy(update=invalid), draw, order)


@pytest.mark.pr_critical
@pytest.mark.parametrize("cross_week", [True, False])
def test_saved_qualification_checks_each_played_round_before_ordering_losers(monkeypatch, cross_week):
    from types import SimpleNamespace as Row

    from beta_engine.experiment_gen2 import ordinary_template_lucky_losers as ll

    opening, last, main = (Row(ordinal=day) for day in (4, 5, 6))
    rounds = (Row(week=opening), Row(week=last)) if cross_week else (1, 2)
    schedule = Row(qualification=rounds)
    section = Row(nodes=(
        Row(node_id="bye", round_number=1), Row(node_id="q1", round_number=1), Row(node_id="q2", round_number=2),
    ))
    authority = Row(
        edition=Row(week=main), canonical_binding=Row(schedule=schedule),
        draw=Row(qualification_brackets=(section,)),
    )
    plan = Row(topology=Row(plans=(Row(match_id="q1"), Row(match_id="q2"), Row(match_id="main"))))
    played = (Row(match_id="q1", week=opening if cross_week else main),
              Row(match_id="q2", week=last if cross_week else main))
    reads = []
    calls = []

    def read(ids):
        reads.append(ids)
        return played

    def progress(actual, records):
        calls.append((actual, records))
        return Row(main_blocked_by_qualification=False, qualification_winners=("winner",))

    monkeypatch.setattr(ll, "native_progress", progress)
    runtime = Row(match_details=read)
    assert ll._qualification_records(runtime, plan, authority) == played
    assert reads == [("q1", "q2")]
    assert calls == [(plan, played)]
    played[0].week = last
    with pytest.raises(ValueError, match="LL_QUALIFICATION_WEEK_MISMATCH"):
        ll._qualification_records(runtime, plan, authority)
    runtime.match_details = lambda ids: played[1:]
    with pytest.raises(ValueError, match="LL_REQUIRES_ALL_PLAYED_QUALIFICATION_MATCHES"):
        ll._qualification_records(runtime, plan, authority)
    assert len(calls) == 1


@pytest.mark.pr_critical
def test_frozen_window_rechecks_draft_and_root_after_building_seats():
    from types import SimpleNamespace as Row

    from beta_engine.experiment_gen2.ordinary_replacement_window import check_window_position

    window, _, _ = _frozen_window_contract()
    runtime = Row(
        head_id=window.revision_id, head_root="before", pending=[], sink=Row(pending=[]),
        pointer_id="local", _replay=False, _replaying_draft=False, _check_head=lambda: None,
        store=Row(
            db=Row(in_transaction=False, execute=lambda sql, *args: Row(
                fetchone=lambda: (1,) if sql == "PRAGMA data_version" else None,
            )),
            assert_same_file=lambda: None,
        ),
    )
    check_window_position(runtime, window, "before")
    for owner, field, changed, reason in (
        (runtime, "head_id", "new", "LL_STALE_REVISION"),
        (runtime, "head_root", "other", "LL_SAVED_HEAD_CHANGED"),
        (runtime, "pending", ["draft"], "LL_REQUIRES_CLEAN_HEAD"),
        (runtime.sink, "pending", ["write"], "LL_REQUIRES_CLEAN_HEAD"),
        (runtime.store.db, "in_transaction", True, "LL_REQUIRES_CLEAN_HEAD"),
    ):
        previous = getattr(owner, field)
        setattr(owner, field, changed)
        with pytest.raises(ValueError, match=reason):
            check_window_position(runtime, window, "before")
        setattr(owner, field, previous)
    check_window_position(runtime, window, "before")

    def changed_elsewhere():
        raise RuntimeError("concurrent save")

    runtime._check_head = changed_elsewhere
    with pytest.raises(RuntimeError, match="concurrent save"):
        check_window_position(runtime, window, "before")


def _selection_for_order(case="ordinary"):
    if case in {"q-only", "q-and-main", "q-reserve", "q-overlap"}:
        from tests.api.test_gen2_ordinary_template_wild_cards import _positions, _reviewed

        if case == "q-only":
            return _reviewed(SMALL, qualification=_positions((7, 8)), count=2)
        reserves = {"q-reserve": (18, 19), "q-overlap": (18, 5)}.get(case, ())
        return _reviewed((6, 3, 1, 2, 4, 2, 2, 8, 4), main=_positions((4,), reserves),
                         qualification=_positions((7, 8)), count=2)
    if case != "ordinary":
        from tests.api.test_gen2_ordinary_template_wild_cards import _reviewed, ReviewedInitialMainWildCards

        # Owned by this 48-player synthetic world only. Chosen below the original Q cut.
        nominee = ("P-2030-GER-0012",)
        reserve = ("P-2030-GER-0016", "P-2030-GER-0024") if case == "reserve" else ()
        if case == "mixed":
            nominee += ("P-2030-GER-0005",)
            reserve = ("P-2030-GER-0016",)
        main = ReviewedInitialMainWildCards(
            nominees=nominee, reserve_order=reserve, explicitly_available=nominee+reserve,
            operator_label="Synthetic", audit_reason="Frozen vacancy exercise",
        )
        return _reviewed((6, 4-len(nominee), len(nominee), 2, 4, 2, 2, 8, 4), main=main)
    return _request(_selection(_source(CLOCK, SMALL)))


def _probe(career, view, *, branch=None, case="ordinary"):
    row, = view["state"]["editions"]
    result = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_ordinary_lucky_losers", str(career.database),
         career.run, career.source, branch or career.source, view["saved_head_revision_id"], case],
        input=json.dumps(row["canonical_binding"]), text=True, capture_output=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.smoke
def test_saved_order_requires_the_complete_played_qualification(tmp_path):
    request = _selection_for_order()
    career = _create(tmp_path, request)
    with career.serve() as tour:
        _entry(tour)
        _draw(tour)
        tour.step("transition", "open-q")
        tour.save()
        first, last = request.editions[0].source.schedule.qualification
        _play(tour, (first,))
        partial = tour.view()
        _play(tour, (last,))
        complete = tour.view()
    proof = _probe(career, complete)
    assert [r["qualification_round_reached"] for r in proof["candidates"]] == [2, 2, 1, 1, 1, 1]
    branch = "ll-fork"
    career.fork(branch=branch, revision="ll-fork-root")
    with career.serve(branch=branch) as tour:
        fork = tour.view()
        tour.restore(partial["saved_head_revision_id"])
        restored = tour.view()
    assert _probe(career, restored, branch=branch) == {"incomplete": True}
    assert _probe(career, complete) == proof
    assert fork["tour_fingerprint"] == complete["tour_fingerprint"]
    assert career.audit(branch=branch)["head"] == restored["saved_head_revision_id"]
    assert career.audit()["head"] == complete["saved_head_revision_id"]


@pytest.mark.smoke
@pytest.mark.parametrize("case", ["released", "reserve", "mixed"])
def test_wild_card_fallback_requires_the_reviewed_reserve_queue_to_be_exhausted(tmp_path, case):
    request = _selection_for_order(case)
    career = _create(tmp_path, request)
    with career.serve() as tour:
        _entry(tour)
        due = tour.view()["pending_auto_entry"]
        receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        slot = receipt["initial_wild_card_authority"]["slots"][0]
        assert slot["active_player_id"] == "P-2030-GER-0012"
        tour.save()
        tour.step("transition", "open-q")
        tour.save()
        _play(tour, request.editions[0].source.schedule.qualification)
        complete = tour.view()
    proof = _probe(career, complete, case=case)
    assert len(proof["preview"]) == 64
    assert career.audit()["head"] == complete["saved_head_revision_id"]


@pytest.mark.smoke
@pytest.mark.parametrize("case", ["q-only", "q-and-main", "q-reserve", "q-overlap"])
def test_saved_q_wild_cards_survive_a_qualifier_and_a_second_main_withdrawal(tmp_path, case):
    request = _selection_for_order(case)
    career = _create(tmp_path, request)
    with career.serve() as tour:
        _entry(tour)
        due = tour.view()["pending_auto_entry"]
        receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        q = receipt["initial_qualification_wild_card_authority"]
        nominees = [slot["active_player_id"] for slot in q["slots"]]
        assert len(set(nominees)) == 2 and None not in nominees
        tour.save()
        tour.step("transition", "open-q")
        tour.save()
        played = _play(tour, request.editions[0].source.schedule.qualification)
        assert list(map(len, played)) == [4, 2]
        complete = tour.view()
    row, = complete["state"]["editions"]
    inputs = row["canonical_binding"]["draw_input"]
    assert inputs["schema_version"] == "tournament_draw_input_authority.v13"
    assert inputs["qualification_wild_card_player_ids"] == nominees
    assert len(inputs.get("wild_card_player_ids", [])) == int(case != "q-only")
    proof = _probe(career, complete, case=case)
    if case == "q-overlap":
        assert proof["preview"] == "held"
    else:
        assert len(proof["preview"]) == 64
    # The candidate repair is a read-only projection of the Saved Q.
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == complete["saved_head_revision_id"]
        assert cold["tour_fingerprint"] == complete["tour_fingerprint"]
        assert cold["state"]["editions"] == complete["state"]["editions"]
    assert career.audit()["head"] == complete["saved_head_revision_id"]


def _read(path, run, owner, pointer, revision, case):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_template_lucky_losers import saved_lucky_loser_order
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    binding = NativeCanonicalDrawBinding.model_validate_json(sys.stdin.read())
    digest = canonical_hash(OfficialRankingPolicy(policy_id="native-tour.initial.v1").model_dump(mode="json"))
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, owner, pointer=pointer)) as rt:
        assert rt.head_id == revision
        try:
            proof = saved_lucky_loser_order(rt, _selection_for_order(case), binding, ranking_policy_sha256=digest)
        except ValueError as exc:
            if str(exc) != "LL_REQUIRES_ALL_PLAYED_QUALIFICATION_MATCHES":
                raise
            return {"incomplete": True}
        assert proof.tournament_ranking_authority_fingerprint == binding.draw_input.tournament_ranking_authority_fingerprint
        ranks = {r.player_id:r.rank for r in rt.ranking_at(4).rows}
        for row in proof.candidates:
            match = rt.match_detail(row.elimination_match_id).result
            assert row.player_id in {match.player_a_id, match.player_b_id} - {match.winner_player_id}
            assert row.tournament_ranking == ranks[row.player_id]
        preview = _check_window(rt, binding, digest, proof, case)
        assert rt.head_id == revision and not rt.pending
        return dict(proof.model_dump(mode="json"), preview=preview.fingerprint if preview else "held")


def _check_window(rt, binding, digest, order, case):
    from beta_engine.domain.tournaments.draw_process_authority import TournamentDrawProcessAuthorityBuilder
    from beta_engine.experiment_gen2.ordinary_replacement_window import (
        CandidateResponse, FrozenWindow, MainWithdrawal, preview_saved_replacements,
    )

    draw = rt.history_edition(order.event_id).draw
    player = binding.draw_input.main_seed_player_ids[0]
    winner = rt.match_detail(order.qualification_terminal_match_ids[-1]).result.winner_player_id
    if case not in {"ordinary", "q-only"}:
        player = binding.draw_input.wild_card_player_ids[0]
    process = TournamentDrawProcessAuthorityBuilder.build(
        draw=draw, command_id="windows", main_process_window_count=3, qualification_process_window_count=2,
    )
    queue = (MainWithdrawal(player_id=winner, vacancy_ordinal=1), MainWithdrawal(player_id=player, vacancy_ordinal=2))
    statuses = ("declined", "unavailable", "available", "available", "available", "available")
    replies = tuple(CandidateResponse(player_id=pid, status=status)
                    for pid, status in zip(order.ordered_player_ids, statuses, strict=True))
    window = FrozenWindow(
        schema_version="frozen-main-ll.v1", revision_id=rt.head_id, process=process, main_window=3,
        withdrawals=queue, responses=replies, order_fingerprint=order.fingerprint,
    )

    def project(**changes):
        return preview_saved_replacements(rt, _selection_for_order(case), binding, ranking_policy_sha256=digest,
                                          window=window.model_copy(update=changes))

    if case == "mixed":
        return _check_two_wild_cards(rt, binding, digest, order, draw, window)
    if case in {"reserve", "q-reserve", "q-overlap"}:
        with pytest.raises(ValueError, match="LL_WC_RESERVE_DECISION_REQUIRED"):
            project()
        return _check_reserves(rt, binding, digest, order, draw, window, case)
    preview = project()
    assert project(withdrawals=queue[::-1], responses=replies[::-1]) == preview
    _assert_placements(draw, preview, order)
    if case in {"q-only", "q-and-main"}:
        _check_q_nominations(preview, binding)
    if case == "q-only":
        _check_both_qualifiers(rt, draw, binding, order, queue, project)
    if case in {"released", "q-and-main"}:
        assert preview.revisions[-1].successor_draw_input.released_qualifier_placeholder_ids == ("Q2",)
        earlier = project(withdrawals=tuple(row.model_copy(update={"vacancy_ordinal": 3-row.vacancy_ordinal})
                                            for row in queue))
        if case == "q-and-main":
            _check_q_nominations(earlier, binding)
        assert earlier.revisions[0].replacement_source_authority.source == "lucky_loser_pending"
        changed = earlier.revisions[-1].successor_draw_input
        assert changed.released_qualifier_placeholder_ids == ("Q2",)
        assert changed.released_wild_card_slot_ordinals == (1,)
        assert changed.lucky_loser_player_ids == order.ordered_player_ids[2:4]
        assert changed.late_bye_count == 0 and changed.capacity.bye_slots == 2
        assert earlier.revisions[-1].successor_draw.main.bye_slot_indexes == draw.main.bye_slot_indexes
        for wrong in (1, 3):
            capacity = changed.capacity.model_copy(update={"bye_slots": wrong})
            altered = changed.model_copy(update={"capacity": capacity})
            with pytest.raises(ValueError, match="physical occupancy"):
                type(changed).model_validate_json(altered.model_dump_json())
        assert earlier.fingerprint != preview.fingerprint
        _play_repaired(rt, earlier, order)
    for changes, error in (
        (dict(revision_id="another"), "STALE_REVISION"),
        (dict(order_fingerprint="e"*64), "STALE_ORDER"),
        (dict(main_window=2), "MAIN_NOT_FROZEN"),
        (dict(withdrawals=(queue[0], queue[0])), "VACANCY_CHRONOLOGY"),
        (dict(responses=replies[:-1]), "RESPONSE_SET"),
        (dict(responses=tuple(r.model_copy(update={"status": "declined"}) for r in replies)), "EXTERNAL_RESERVE"),
    ):
        with pytest.raises(ValueError, match=error):
            project(**changes)
    _play_repaired(rt, preview, order)
    return preview


def _check_both_qualifiers(rt, draw, binding, order, queue, project):
    q1, q2 = (rt.match_detail(mid).result.winner_player_id for mid in order.qualification_terminal_match_ids)
    for winners, links in (((q1, q2), ("Q1", "Q2")), ((q2, q1), ("Q2", "Q1"))):
        requests = tuple(row.model_copy(update={"player_id": winner})
                         for row, winner in zip(queue, winners, strict=True))
        projected = project(withdrawals=requests)
        _check_q_nominations(projected, binding, links=links)
        assert projected.revisions[0].successor_draw_input.released_qualifier_placeholder_ids == links[:1]
        final = projected.revisions[-1]
        assert final.successor_draw_input.main_seed_player_ids == binding.draw_input.main_seed_player_ids
        replacements = dict(zip(links, order.ordered_player_ids[2:4], strict=True))
        for old, new in zip(draw.main.slots, final.successor_draw.main.slots, strict=True):
            if old.placeholder_id in replacements:
                assert new.player_id == replacements[old.placeholder_id] and new.seed_number is None
                assert new.lucky_loser_placeholder_id == f"LL{links.index(old.placeholder_id) + 1}"
            else:
                assert old == new
        _play_repaired(rt, projected, order)


def _check_q_nominations(preview, binding, *, count=4, links=("Q2",)):
    before = binding.draw_input
    assert len(preview.revisions) == count
    for rev in preview.revisions:
        after = rev.successor_draw_input
        assert after.schema_version == "tournament_draw_input_authority.q_wc_repair.v1"
        assert after.qualification_wild_card_slot_count == before.qualification_wild_card_slot_count == 2
        assert after.qualification_wild_card_player_ids == before.qualification_wild_card_player_ids
        assert after.qualification_wild_card_authority_fingerprint == before.qualification_wild_card_authority_fingerprint
        assert after.qualification_player_ids == before.qualification_player_ids
        assert after.qualification_seed_player_ids == before.qualification_seed_player_ids
    assert preview.revisions[-1].successor_draw_input.released_qualifier_placeholder_ids == links


def _check_two_wild_cards(rt, binding, digest, order, draw, window):
    from beta_engine.experiment_gen2.ordinary_replacement_window import (
        FrozenReserveWindow, MainWithdrawal, ReserveAvailability, preview_saved_replacements,
    )

    first, second = binding.draw_input.wild_card_player_ids
    reserve = "P-2030-GER-0016"
    # The second WC holder leaves first among WCs. Q2 is first overall.
    queue = (window.withdrawals[0], MainWithdrawal(player_id=second, vacancy_ordinal=2),
             MainWithdrawal(player_id=first, vacancy_ordinal=3))
    data = window.model_dump(exclude={"schema_version", "withdrawals"})
    review = FrozenReserveWindow(**data, schema_version="frozen-main-ll.v2", withdrawals=queue,
                                 nomination_fingerprint=binding.draw_input.wild_card_authority_fingerprint,
                                 reserves=(ReserveAvailability(player_id=reserve, status="available"),))

    def project(facts):
        return preview_saved_replacements(rt, _selection_for_order("mixed"), binding,
                                          ranking_policy_sha256=digest, window=facts)

    preview = project(review)
    assert project(review.model_copy(update={"withdrawals": queue[::-1]})) == preview
    repair, qualifier, fallback, fill_one, fill_two = preview.revisions
    assert repair.wild_card_repair_authority.withdrawn_player_id == second
    assert repair.wild_card_repair_authority.replacement_player_id == reserve
    assert qualifier.lucky_loser_vacancy_authority.placeholder_id == "LL1"
    assert fallback.replacement_source_authority.source == "lucky_loser_pending"
    assert fallback.replacement_source_authority.withdrawn_player_id == first
    assert fill_one.lucky_loser_fill_authority.placeholder_id == "LL1"
    assert fill_two.lucky_loser_fill_authority.placeholder_id == "LL2"
    assert fill_two.successor_draw_input.wild_card_player_ids == (reserve,)
    assert fill_two.successor_draw_input.released_wild_card_slot_ordinals == (1,)
    assert fill_two.successor_draw_input.released_qualifier_placeholder_ids == ("Q2",)
    assert fill_two.successor_draw.qualification_brackets == draw.qualification_brackets
    _play_repaired(rt, preview, order)
    return preview


def _check_reserves(rt, binding, digest, order, draw, window, case):
    from beta_engine.experiment_gen2.ordinary_replacement_window import (
        FrozenReserveWindow, ReserveAvailability, preview_saved_replacements,
    )

    if case in {"q-reserve", "q-overlap"}:
        from beta_engine.experiment_gen2 import native_entry_portfolio
        from beta_engine.experiment_gen2.ordinary_replacement_window import _qualification_nominations

        receipt = native_entry_portfolio.receipt(rt, binding.draw_input.committed_by_command_id)
        result = receipt.result
        with pytest.raises(ValueError, match="LL_Q_WC_AUTHORITY_REQUIRED"):
            _qualification_nominations(receipt.model_copy(update={"result": {}}), binding.draw_input)
        for key, changed in (
            ("qualification_wild_card_authority_fingerprint", "e" * 64),
            ("qualification_wild_card_slot_count", 1),
            ("qualification_wild_card_player_ids", binding.draw_input.qualification_wild_card_player_ids[::-1]),
            ("qualification_player_ids", binding.draw_input.qualification_player_ids[::-1]),
        ):
            with pytest.raises(ValueError, match="LL_Q_WC_AUTHORITY_MISMATCH"):
                _qualification_nominations(receipt, binding.draw_input.model_copy(update={key: changed}))
        field = result["approved_field"]
        pool = (field["direct_main_player_ids"] + field["qualification_player_ids"]
                + field["below_qualification_cut_player_ids"])
        first, second = result["initial_wild_card_authority"]["reserve_wild_card_player_ids"]
        assert (first, second) == (pool[17], pool[4 if case == "q-overlap" else 18])
    else:
        first, second = "P-2030-GER-0016", "P-2030-GER-0024"
    active = tuple(ReserveAvailability(player_id=pid, status="available") for pid in (first, second))
    unavailable = (active[0].model_copy(update={"status": "ineligible"}),
                   active[1].model_copy(update={"status": "withdrawn"}))

    def project(reserves, **changes):
        data = window.model_dump(mode="python", exclude={"schema_version"})
        data.update(schema_version="frozen-main-ll.v2", reserves=reserves,
                    nomination_fingerprint=binding.draw_input.wild_card_authority_fingerprint)
        data.update(changes)
        return preview_saved_replacements(rt, _selection_for_order(case), binding, ranking_policy_sha256=digest,
                                          window=FrozenReserveWindow.model_validate(data))

    if case == "q-overlap":
        assert second in binding.draw_input.qualification_player_ids
        with pytest.raises(ValueError, match="LL_WC_PLAYED_Q_RESERVE_UNSUPPORTED"):
            project(active)
        return None
    preview = project(active)
    assert project(active[::-1], withdrawals=window.withdrawals[::-1], responses=window.responses[::-1]) == preview
    _assert_reserve_fill(preview, draw, order, first, 1)
    _play_repaired(rt, preview, order)
    alternate = project((unavailable[0], active[1]))
    _assert_reserve_fill(alternate, draw, order, second, 2)
    assert alternate.revisions[0].wild_card_repair_authority.unavailable_player_ids == (first,)
    assert alternate.fingerprint != preview.fingerprint
    exhausted = project(unavailable)
    _assert_placements(draw, exhausted, order)
    if case == "q-reserve":
        _check_q_nominations(preview, binding, count=3)
        _check_q_nominations(alternate, binding, count=3)
        _check_q_nominations(exhausted, binding)
    assert exhausted.revisions[1].replacement_source_authority.unavailable_player_ids == tuple(sorted((first, second)))
    withdrawn = active[0].model_copy(update={"status": "withdrawn"})
    assert project((withdrawn, unavailable[1])).fingerprint != exhausted.fingerprint
    _play_repaired(rt, exhausted, order)
    _check_reserve_guards(project, active, window, first)
    return preview


def _check_reserve_guards(project, active, window, first):
    foreign = active[1].model_copy(update={"player_id": "foreign"})
    for invalid in (active[:1], (active[0], active[0]), (active[0], foreign)):
        with pytest.raises(ValueError, match="LL_WC_RESERVE_SET"):
            project(invalid)
    with pytest.raises(ValueError, match="STALE_NOMINATIONS"):
        project(active, nomination_fingerprint="e"*64)
    with pytest.raises(ValueError, match="WC_WITHDRAWAL_REQUIRED"):
        project(active, withdrawals=window.withdrawals[:1])
    with pytest.raises(ValueError, match="STALE_REVISION"):
        project(active, revision_id="old")
    with pytest.raises(ValueError, match="declined"):
        project((dict(player_id=first, status="declined"), active[1]))
    wc = window.withdrawals[1].model_copy(update={"vacancy_ordinal": 1})
    nobody = tuple(r.model_copy(update={"status": "unavailable"}) for r in window.responses)
    only = project(active, withdrawals=(wc,), responses=nobody)
    repair, = only.revisions
    assert repair.wild_card_repair_authority.replacement_player_id == first
    assert not repair.successor_draw_input.lucky_loser_player_ids


def _assert_reserve_fill(preview, draw, order, expected, ordinal):
    repair, vacancy, fill = preview.revisions
    proof = repair.wild_card_repair_authority
    assert proof.reserve_ordinal == ordinal and proof.replacement_player_id == expected
    assert repair.successor_draw_input.post_draw_wild_card_repair_fingerprints == (proof.fingerprint,)
    assert vacancy.lucky_loser_vacancy_authority.placeholder_id == "LL1"
    assert fill.successor_draw_input.lucky_loser_player_ids == order.ordered_player_ids[2:3]
    assert fill.successor_draw_input.wild_card_player_ids == (expected,)
    assert not fill.successor_draw_input.released_wild_card_slot_ordinals
    final = fill.successor_draw
    assert final.qualification_brackets == draw.qualification_brackets
    assert final.main.bye_slot_indexes == draw.main.bye_slot_indexes
    slot = final.main.slots[proof.physical_slot_index - 1]
    assert slot.player_id == expected and slot.entry_status == "wild_card"
    assert slot.seed_number is None


def _assert_vacancy_sources(draw, preview, order):
    q, direct, _, second = preview.revisions
    assert q.lucky_loser_vacancy_authority.qualification_winner_evidence.section_id == "Q2"
    source = direct.replacement_source_authority
    if any(slot.entry_status == "wild_card" for slot in draw.main.slots):
        assert source.source == "lucky_loser_pending"
        assert source.predecessor_draw_fingerprint == q.successor_draw.fingerprint
        assert source.qualification_start_evidence.match_id in {
            row.elimination_match_id for row in order.candidates if row.qualification_round_reached == 1
        }
        assert direct.schema_version == "tournament_draw_revision.v13"
        assert second.successor_draw_input.released_wild_card_slot_ordinals == (1,)
        assert second.successor_draw_input.replacement_source_authority_fingerprints == (source.fingerprint,)
        assert not second.successor_draw_input.wild_card_player_ids
    else:
        assert source is None
        assert direct.lucky_loser_vacancy_authority.vacated_main_seed_number == 1
    return source


def _assert_placements(draw, preview, order):
    source = _assert_vacancy_sources(draw, preview, order)
    _, _, first, second = preview.revisions
    assert first.lucky_loser_fill_authority.skipped_candidate_player_ids == order.ordered_player_ids[:2]
    assert second.lucky_loser_fill_authority.skipped_candidate_player_ids == order.ordered_player_ids[:3]
    assert second.successor_draw_input.lucky_loser_player_ids == order.ordered_player_ids[2:4]
    assert second.successor_draw.qualification_brackets == draw.qualification_brackets
    replacements = {r.lucky_loser_fill_authority.physical_slot_index: r.lucky_loser_fill_authority
                    for r in (first, second)}
    assert {proof.placeholder_id for proof in replacements.values()} == {"LL1", "LL2"}
    assert replacements.keys() <= {slot.slot_index for slot in draw.main.slots}
    for old, new in zip(draw.main.slots, second.successor_draw.main.slots, strict=True):
        if old.slot_index not in replacements:
            assert old == new
            continue
        proof = replacements[old.slot_index]
        assert new.player_id == proof.selected_candidate.player_id and new.seed_number is None
        assert new.lucky_loser_placeholder_id == proof.placeholder_id
        if proof.placeholder_id == "LL1":
            assert old.placeholder_id == "Q2"
        elif source is not None:
            assert old.entry_status == "wild_card" and old.player_id == source.withdrawn_player_id
        else:
            assert old.seed_number == 1


def _play_repaired(rt, preview, order):
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine
    from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
    from tests.domain.test_match_engine import _player, _context

    last = preview.revisions[-1]
    draw = last.successor_draw
    plan = project_canonical_draw_nodes(draw=draw)
    assert plan.fingerprint == preview.topology_fingerprint
    winners = {mid: rt.match_detail(mid).result.winner_player_id for mid in order.qualification_terminal_match_ids}
    engine = MatchEngine(rng=DeterministicRng(713))
    main = {node.node_id for node in draw.main.nodes}
    played = set()
    for match in plan.plans:
        if match.match_id not in main:
            continue
        ids = tuple(src[7:] if src.startswith("player:") else winners[src[7:]] for src in match.participant_sources)
        assert len(set(ids)) == 2
        players = [_player(player_id=pid, base=76) for pid in ids]
        result = engine.simulate(_context(match.match_id, *players))
        winners[match.match_id] = result.winner_player_id
        played.update(ids)
    assert len(played) == 6 and len(winners) == 7 and plan.terminal_group_id in winners
    fills = sum(r.lucky_loser_fill_authority is not None for r in preview.revisions)
    expected = order.ordered_player_ids[2:2+fills]
    assert expected == last.successor_draw_input.lucky_loser_player_ids
    assert set(expected) <= played
    assert set(last.successor_draw_input.wild_card_player_ids) <= played
    assert played.isdisjoint(w.player_id for w in preview.request.withdrawals)


if __name__ == "__main__":
    print(json.dumps(_read(*sys.argv[1:])))
