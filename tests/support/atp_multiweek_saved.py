"""Signed inspection of the synthetic M128/Q128 opening and season boundary."""
from contextlib import closing
import json
import sys

from tests.support import atp_template_saved as saved


def check_upcoming(plans, positions, completed, week):
    """Project the exact ordered pairs before the first slot of a new Main week."""
    past = {mid: pos for mid, pos in positions.items() if pos.week.ordinal < week - 1}
    assert set(completed) == set(past)
    played = [node for node in plans if node.match_id in past]
    saved.check_feeders(played, past, completed)
    for row, *_ in completed.values():
        assert row["player_a_id"] != row["player_b_id"]
        assert row["winner_player_id"] in (row["player_a_id"], row["player_b_id"])
    due = []
    for node in plans:
        pos = positions[node.match_id]
        if (pos.week.ordinal, pos.slot) != (week - 1, 1):
            continue
        players = []
        for source in node.participant_sources:
            kind, key = source.split(":", 1)
            assert kind == "player" or kind == "winner" and key in completed
            players.append(key if kind == "player" else completed[key][0]["winner_player_id"])
        assert len(players) == 2 and players[0] != players[1]
        due.append({"match_id": node.match_id, "player_a_id": players[0], "player_b_id": players[1]})
    assert len({pid for m in due for pid in (m["player_a_id"], m["player_b_id"])}) == 2 * len(due)
    return sorted(due, key=lambda match: match["match_id"])


def _played(runtime, groups, binding, draw):
    from beta_engine.domain.tournaments.native_cross_week import expected_positions
    from tests.support.ordinary_template_audit import _match_details

    assert list(map(len, groups)) == [64, 32, 16, 64, 32, 16, 8]
    keys = [f"w1-slot-{n}" for n in range(1, 4)] + [f"w2-slot-{n}" for n in range(1, 5)]
    receipts = {r.command_id: r.result for r in runtime.iter_history_receipts(set(keys))}
    assert receipts.keys() == set(keys)
    slots = {}
    for key, group in zip(keys, groups, strict=True):
        result = receipts[key]
        when, number = int(key[1]), int(key[-1])
        assert result["action"] == "next-slot" and result["match_ids"] == group
        assert (result["week"]["season_index"], result["week"]["week"], result["slot"]) == (0, when, number)
        assert not result["remaining"] and not result["completed_editions"]
        assert result["completed"] == len(group) and result["impact"]["selected_match_ids"] == group
        for mid in group:
            assert mid not in slots
            slots[mid] = (when, number)
    assert len(slots) == 232
    complete = {}
    for match, (week, slot) in _match_details(runtime, slots):
        assert match.week.ordinal == week - 1 and match.input_context.best_of == 5
        game = match.result
        assert game.winner_player_id in {game.player_a_id, game.player_b_id} and game.rally_log.events
        row = dict(match_id=match.match_id, player_a_id=game.player_a_id, player_b_id=game.player_b_id,
                   winner_player_id=game.winner_player_id, slot=slot)
        complete[match.match_id] = (row, 5, 0, week, None)
    positions = expected_positions(binding, draw)
    plans = binding.plan(draw).topology.plans
    assert len(positions) == len(plans) == 239
    assert {node.match_id for node in plans} == positions.keys()
    return check_upcoming(plans, positions, complete, 3)


def partial(path, run, branch):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    proof = json.load(sys.stdin)
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as runtime:
        assert runtime.head_id == proof["head"] and runtime.state.week.ordinal == 2
        event = runtime.history_edition(proof["edition_id"])
        assert event.played_saved_head and not event.result_confirmed and event.tournament_fingerprint is None
        assert event.canonical_binding.model_dump(mode="json") == proof["binding"]
        assert event.draw.model_dump(mode="json") == proof["draw"]
        due = _played(runtime, proof["groups"], event.canonical_binding, event.draw)
        assert len(due) == 4
    print(json.dumps(due))


def check_handoff(commands, draw_id, first_head=None):
    """The S1 W52 Saved draw must be the immediate parent of S2 W1."""
    positions = [i for i, (_, cmd) in enumerate(commands) if cmd["command_id"] == draw_id]
    assert len(positions) == 1
    i, = positions
    assert 0 < i < len(commands) - 1
    (opened, start), (drawn, draw), (rolled, rollover) = commands[i - 1:i + 2]
    assert (start["action"], start["command_id"]) == ("transition", "open-w52")
    assert draw["action"] == "resolve-live-entry" and draw["expected_saved_head"] == opened
    assert (rollover["action"], rollover["command_id"]) == ("season-transition", "open-w53")
    assert rollover["expected_saved_head"] == drawn and len({opened, drawn, rolled}) == 3
    assert first_head == rolled
    return opened


def check_publications(runtime, request, awards, positions):
    """Check all active components on either side of the S1/S2 publication boundary."""
    from collections import defaultdict
    from tests.api.test_gen2_ordinary_template_large_campaign import _check_ranked_points, _record_active_awards
    from tests.support.atp_dense_saved import check_official_order

    ends = {item.source.edition_id: item.source.schedule.main[-1].week.ordinal for item in request.editions}
    ends.update({spec.edition_id: spec.week.ordinal for spec in request.finals})
    tables = runtime.rankings_at(tuple(sorted(set(positions) | {n - 1 for n in positions})))
    for n in positions:
        current, previous = tables[n], tables[n - 1]
        assert current.previous_fingerprint == previous.fingerprint
        assert current.policy.best_n == (15 if n < 5 else 5)
        assert current.week.season_index * 52 + current.week.week == n + 1
        expected = defaultdict(dict)
        for eid, result in awards.items():
            if ends[eid] < n:
                _record_active_awards(expected, {pid: tuple(v) for pid, v in result.items()}, eid, ends[eid], n)
        assert all(len(v) <= current.policy.best_n for v in expected.values())
        life, _ = runtime.history_at(n)
        assert life.week.ordinal == n and life.policy.requires_turn_pro
        tokens = {p.player_id: p.tie_break_token for p in life.players
                  if p.status != "retired" and p.tour_entry_week is not None and p.tour_entry_week.ordinal < n}
        ranking = current.model_dump(mode="json")
        _check_ranked_points(ranking, expected)
        check_official_order(ranking["rows"], {r.player_id: r.rank for r in previous.rows}, tokens)
        active = {r.edition_id for row in current.rows for r in row.counted_results}
        assert active == {eid for eid in awards if ends[eid] < n <= ends[eid] + 52}


def check_prepared_draws(observed, saved_draws):
    """Include the frozen Main positions as well as the next qualification pairs."""
    from beta_engine.domain.run_packages import canonical_hash

    assert canonical_hash(observed) == canonical_hash(saved_draws)


def _draws(runtime, request, proof):
    from beta_engine.domain.tournaments.native_cross_week import expected_positions
    from beta_engine.experiment_gen2.native_entry_portfolio import key
    from tests.support.atp_dense_fields import check_signed_field
    from tests.support.atp_dense_slots import check_signed_slots

    saved._draws(runtime, request, proof)
    prepared = {}
    for i, item in enumerate(request.editions):
        eid = item.source.edition_id
        if eid not in proof["bindings"]:
            continue
        authority = runtime.history_edition(eid)
        assert authority.canonical_binding.model_dump(mode="json") == proof["bindings"][eid]
        if i:
            check_signed_field(runtime, item, proof["bindings"][eid]["draw_input"], later=True)
        if eid not in proof["awards"]:
            assert i == 4 and len(proof["rankings"]) == 1
            assert not authority.result_confirmed and authority.tournament_fingerprint is None and authority.draw
            assert authority.played_saved_head == authority.created_saved_head == authority.canonical_binding.saved_revision_id
            prepared[eid] = authority.draw.model_dump(mode="json")
            binding = authority.canonical_binding
            positions = expected_positions(binding, authority.draw)
            due = check_upcoming(binding.plan(authority.draw).topology.plans, positions, {}, 53)
            assert [dict(m, edition_id=eid, completed=False) for m in due] == proof["next_q"]
        else:
            assert authority.result_confirmed and authority.tournament_fingerprint

    check_prepared_draws(proof["prepared_draws"], prepared)
    first = request.editions[4].source.edition_id
    chain = runtime.store.authenticated_lineage(
        runtime.run_id, runtime.pointer_id, expected_head=(runtime.head_id, runtime.head_root),
    )
    ordered = []
    for rid, _, header in reversed(chain):
        assert len(header["steps"]) == (0 if header["sequence"] == 1 else 1)
        for digest in header["steps"]:
            ordered.append((rid, runtime.store.get_json(digest)["command"]))
    opened = check_handoff(ordered, key(51, "draw", edition_id=first), proof["first_head"])
    assert opened == proof["bindings"][first]["saved_revision_id"]
    assert len(proof["slots"]) == 45 * len(proof["rankings"])
    check_signed_slots(runtime, proof["slots"])
    positions = (1, 2, 3, 52) if len(proof["rankings"]) == 1 else (1, 2, 3, 52, 53, 54, 55, 104)
    check_publications(runtime, request, proof["awards"], positions)


def extra_checks(view, expected, first_head):
    from tests.support.atp_dense_slots import expected_slots

    evidence = view["edition_evidence"]
    awards = {eid: {r["player_id"]: [r["main_points"], r["qualification_points"]] for r in row["results"]}
              for eid, row in evidence.items() if row.get("results")}
    assert len(awards) == 5 * view["state"]["week"]["season_index"]
    assert sum(map(len, awards.values())) == 968 * view["state"]["week"]["season_index"]
    first_rollover = view["state"]["week"]["season_index"] == 1
    pending = [row for row in view["state"]["editions"] if row.get("draw") and not row["result_confirmed"]]
    assert len(pending) == (1 if first_rollover else 0)
    return "tests.support.atp_multiweek_saved", {
        "awards": awards, "slots": expected_slots(evidence, expected, view["players"]), "first_head": first_head,
        "prepared_draws": {row["edition"]["edition_id"]: row["draw"] for row in pending},
        "next_q": view["next_slot"]["matches"] if first_rollover else [],
    }


if __name__ == "__main__":
    if sys.argv[1] == "--opening":
        partial(*sys.argv[2:])
    else:
        saved.main(*sys.argv[1:], check_draws=_draws)
