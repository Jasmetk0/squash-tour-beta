"""Cold LL reconstruction under the original ranking, including on a restored Fork."""
from contextlib import closing
import json
import subprocess
import sys

import pytest

from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _create, _draw, _entry, _play, _request, _selection, _source,
)


def _selection_for_order():
    return _request(_selection(_source(CLOCK, SMALL)))


def _probe(career, view, *, branch=None):
    row, = view["state"]["editions"]
    result = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_ordinary_lucky_losers", str(career.database),
         career.run, career.source, branch or career.source, view["saved_head_revision_id"]],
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


def _read(path, run, owner, pointer, revision):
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
            proof = saved_lucky_loser_order(rt, _selection_for_order(), binding, ranking_policy_sha256=digest)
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
        preview = _check_window(rt, binding, digest, proof)
        assert rt.head_id == revision and not rt.pending
        return dict(proof.model_dump(mode="json"), preview=preview.fingerprint)


def _check_window(rt, binding, digest, order):
    from beta_engine.domain.tournaments.draw_process_authority import TournamentDrawProcessAuthorityBuilder
    from beta_engine.experiment_gen2.ordinary_replacement_window import (
        CandidateResponse, FrozenWindow, MainWithdrawal, preview_saved_replacements,
    )

    draw = rt.history_edition(order.event_id).draw
    player = binding.draw_input.main_seed_player_ids[0]
    winner = rt.match_detail(order.qualification_terminal_match_ids[-1]).result.winner_player_id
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
        return preview_saved_replacements(rt, _selection_for_order(), binding, ranking_policy_sha256=digest,
                                          window=window.model_copy(update=changes))

    preview = project()
    assert project(withdrawals=queue[::-1], responses=replies[::-1]) == preview
    _assert_placements(draw, preview, order)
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


def _assert_placements(draw, preview, order):
    q, direct, first, second = preview.revisions
    assert q.lucky_loser_vacancy_authority.qualification_winner_evidence.section_id == "Q2"
    assert direct.lucky_loser_vacancy_authority.vacated_main_seed_number == 1
    assert first.lucky_loser_fill_authority.skipped_candidate_player_ids == order.ordered_player_ids[:2]
    assert second.lucky_loser_fill_authority.skipped_candidate_player_ids == order.ordered_player_ids[:3]
    assert second.successor_draw_input.lucky_loser_player_ids == order.ordered_player_ids[2:4]
    assert second.successor_draw.qualification_brackets == draw.qualification_brackets
    replacements = {r.lucky_loser_fill_authority.physical_slot_index: r.lucky_loser_fill_authority
                    for r in (first, second)}
    for old, new in zip(draw.main.slots, second.successor_draw.main.slots, strict=True):
        if old.slot_index not in replacements:
            assert old == new
            continue
        proof = replacements[old.slot_index]
        assert new.player_id == proof.selected_candidate.player_id and new.seed_number is None
        assert new.lucky_loser_placeholder_id == proof.placeholder_id
        assert old.placeholder_id == "Q2" if proof.placeholder_id == "LL1" else old.seed_number == 1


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
    assert set(order.ordered_player_ids[2:4]) <= played
    assert played.isdisjoint(w.player_id for w in preview.request.withdrawals)


if __name__ == "__main__":
    print(json.dumps(_read(*sys.argv[1:])))
