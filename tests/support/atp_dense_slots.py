"""Compare synthetic global slot receipts with the actual public match history."""
from collections import Counter, defaultdict

from beta_engine.domain.run_packages import canonical_hash


def _position(match, season, week):
    slot = match["slot"]
    assert type(slot) is int and slot > 0
    return 52 * season + week, slot


def expected_slots(evidence, details, players):
    """Build the expected slots from played opponents, including separate Finals weeks."""
    by_slot, active = {}, defaultdict(set)
    identities = {p["player_id"]: p["name"] for p in players}
    assert len(identities) == len(players)
    for eid, row in evidence.items():
        matches = row.get("matches", [])
        if not matches:
            continue
        last, finals, players = (0, 0), None, set()
        for match in matches:
            mid = match["match_id"]
            original, _, season, week, final_id = details[mid]
            assert original == match and final_id in (None, eid)
            assert finals is None or finals == (final_id is not None)
            finals = final_id is not None
            pos = _position(match, season, week)
            slot = by_slot.setdefault(pos, {"ids": [], "closing": {}})
            slot["ids"].append(mid)
            for pid in (match["player_a_id"], match["player_b_id"]):
                assert pid and pid not in active[pos]
                active[pos].add(pid)
                players.add(pid)
            last = max(pos, last)
        results = row["results"]
        champion, = [r["player_id"] for r in results if r["stage"] == "champion"]
        awards = {r["player_id"]: [r["stage"], r["main_points"], r["qualification_points"]] for r in results}
        assert len(awards) == len(results) and awards.keys() == players
        # Stage is projected from the award. The confirmation signs the other fields.
        confirmed = [{k: value for k, value in r.items() if k != "stage"} for r in results]
        assert all(r["edition_id"] == eid for r in results)
        by_slot[last]["closing"][eid] = {
            "ids": [m["match_id"] for m in matches], "champion": champion, "awards": awards, "finals": finals,
            "confirmed": canonical_hash(confirmed),
        }

    all_ids = [mid for slot in by_slot.values() for mid in slot["ids"]]
    assert len(set(all_ids)) == len(all_ids) == len(details) and set(all_ids) == details.keys()
    expected = {}
    for week, number in sorted(by_slot):
        slot = by_slot[week, number]
        names = active[week, number]
        for closed in slot["closing"].values():
            names.update(closed["awards"])
        people = {pid: identities[pid] for pid in sorted(names)}
        expected[f"w{week}-slot-{number}"] = dict(week=week, number=number, people=people, **slot)
    return expected


def _awards(closed, observed):
    assert observed["winner_player_id"] == closed["champion"]
    assert Counter(observed["match_ids"]) == Counter(closed["ids"])
    prepared = observed["prepared_awards"]
    projected = closed["awards"]
    assert len(prepared) == len(projected) and {a["player_id"] for a in prepared} == projected.keys()
    for award in prepared:
        stage, main, q = projected[award["player_id"]]
        assert award["reached_stage"] == stage
        if closed["finals"]:
            assert q == 0 and award["group_points"] + award["knockout_points"] == main == award["main_points"]
        else:
            assert award["qualifier"] is bool(q)
            assert award["ranking_points_awarded"] == award["race_points_awarded"] == main + q


def check_slot(expected, result):
    impact, ids = result["impact"], result["match_ids"]
    assert result["action"] == impact["action"] == "next-slot"
    assert result["manual_save_required"] is impact["manual_save_required"] is True
    assert result["snapshot_fingerprint"] == impact["snapshot_fingerprint"]
    assert result["slot"] == impact["slot"] == expected["number"]
    week = result["week"]
    assert 52 * week["season_index"] + week["week"] == expected["week"]
    assert impact["completed"] == result["remaining"] == 0
    assert result["completed"] == impact["remaining"] == len(ids)
    assert ids == impact["selected_match_ids"] and Counter(ids) == Counter(expected["ids"])
    # The receipt also identifies everyone in editions closing in this slot.
    assert {pid: p["name"] for pid, p in result["participant_identities"].items()} == expected["people"]
    assert result["completed_editions"].keys() == expected["closing"].keys()
    for eid, closed in expected["closing"].items():
        _awards(closed, result["completed_editions"][eid])


def _check_commands(commands, expected):
    played, waiting, confirmed = [], {}, {}
    week = None
    for command in commands:
        action = command["action"]
        assert action != "next-match"
        if action == "next-slot":
            cid = command["command_id"]
            assert cid in expected and command["edition_id"] is None
            current = expected[cid]
            assert not waiting or week == current["week"]
            week = current["week"]
            played.append(cid)
            for eid, closed in current["closing"].items():
                assert eid not in waiting and f"confirm-{eid}" not in confirmed
                waiting[eid] = closed["confirmed"]
        elif action == "confirm-result":
            eid = command["edition_id"]
            assert eid in waiting and command["command_id"] == f"confirm-{eid}"
            confirmed[command["command_id"]] = waiting.pop(eid)
        elif action in {"transition", "season-transition"}:
            assert not waiting
    assert played == list(expected)
    assert not waiting
    return confirmed


def check_signed_slots(runtime, expected):
    lineage = runtime.store.authenticated_lineage(
        runtime.run_id, runtime.pointer_id, expected_head=(runtime.head_id, runtime.head_root),
    )
    commands = (runtime.store.get_json(digest)["command"] for _, _, header in reversed(lineage)
                for digest in header["steps"])
    confirmed = _check_commands(commands, expected)
    seen = set()
    required = expected.keys() | confirmed.keys()
    for receipt in runtime.iter_history_receipts(required):
        cid, result = receipt.command_id, receipt.result
        assert cid not in seen and cid == result["command_id"]
        if cid in confirmed:
            assert result["action"] == "confirm-result" and result["manual_save_required"] is True
            assert canonical_hash(result["results"]) == confirmed[cid]
        else:
            check_slot(expected[cid], result)
        seen.add(cid)
    assert seen == required
