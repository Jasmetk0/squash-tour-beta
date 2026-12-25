"""Independent cold-read checks at the Q / Main boundary of a tiered Draw."""
import json

import pytest


def check_template_seats(runtime, selection, raw):
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_template_lucky_losers import saved_lucky_loser_order
    from beta_engine.experiment_gen2.template_seat_preview import preview_template_seats

    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(raw))
    source = binding.draw_input
    draw = runtime.history_edition(source.event_id).draw
    before = runtime.head_id, runtime.head_root, draw.fingerprint
    policy = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
    digest = canonical_hash(policy.model_dump(mode="json"))
    order = saved_lucky_loser_order(runtime, selection, binding, ranking_policy_sha256=digest)
    first = order.qualification_terminal_match_ids[0]
    winner = runtime.match_detail(first).result.winner_player_id
    window = _window(runtime.head_id, draw, source, order, winner)

    def project(**changes):
        return preview_template_seats(runtime, selection, binding, ranking_policy_sha256=digest,
                                      window=window.model_copy(update=changes))

    result = project()
    assert result.fingerprint == project(responses=window.responses[::-1]).fingerprint
    assert len(order.candidates) == sum(len(b.nodes) for b in draw.qualification_brackets)
    _check_seats(result, draw, source, order)
    _reject_unsafe(project, window, source)
    assert before == (runtime.head_id, runtime.head_root, runtime.history_edition(source.event_id).draw.fingerprint)
    assert not runtime.pending and not runtime.sink.pending and not runtime.store.db.in_transaction
    print("LL seats", len(order.candidates), result.fingerprint, flush=True)


def _window(head, draw, source, order, winner):
    from beta_engine.domain.tournaments.draw_process_authority import TournamentDrawProcessAuthorityBuilder
    from beta_engine.experiment_gen2.ordinary_replacement_window import CandidateResponse, FrozenWindow, MainWithdrawal

    process = TournamentDrawProcessAuthorityBuilder.build(
        draw=draw, command_id="windows", main_process_window_count=3, qualification_process_window_count=2,
    )
    players = (source.main_seed_player_ids[0], winner)
    rows = tuple(MainWithdrawal(player_id=pid, vacancy_ordinal=i) for i, pid in enumerate(players, 1))
    status = {0: "declined", 1: "unavailable"}
    replies = tuple(CandidateResponse(player_id=pid, status=status.get(i, "available"))
                    for i, pid in enumerate(order.ordered_player_ids))
    return FrozenWindow(
        schema_version="frozen-main-ll.v1", revision_id=head, process=process, main_window=3,
        withdrawals=rows[::-1], responses=replies, order_fingerprint=order.fingerprint,
    )


def _check_seats(result, draw, source, order):
    direct, qualifier = result.seats
    assert direct.vacancy.vacated_main_seed_number == 1
    assert qualifier.vacancy.vacated_main_seed_number is None
    slots = {s.slot_index: s for s in draw.main.slots}
    assert slots[direct.vacancy.physical_slot_index].player_id == source.main_seed_player_ids[0]
    assert slots[qualifier.vacancy.physical_slot_index].placeholder_id == "Q1"
    assert tuple(s.candidate.player_id for s in result.seats) == order.ordered_player_ids[2:4]
    assert direct.skipped == order.ordered_player_ids[:2]
    assert qualifier.skipped == order.ordered_player_ids[:3]


def _reject_unsafe(project, window, source):
    winner, seed = window.withdrawals
    wc = seed.model_copy(update={"player_id": source.wild_card_player_ids[0]})
    declined = tuple(row.model_copy(update={"status": "declined"}) for row in window.responses)
    for changes, error in (
        (dict(withdrawals=(winner, wc)), "WC_RESERVE_DECISION_REQUIRED"),
        (dict(withdrawals=(seed, seed)), "VACANCY_CHRONOLOGY"),
        (dict(revision_id="stale"), "STALE_REVISION"),
        (dict(order_fingerprint="e"*64), "STALE_ORDER"),
        (dict(responses=declined), "external reserve"),
        (dict(responses=window.responses[1:]), "RESPONSE_SET"),
    ):
        with pytest.raises(ValueError, match=error):
            project(**changes)
