"""The synthetic S2 W1 pair receives all its decisions and both Draws in S1."""

from itertools import product


# Reporting calls the first week W1. Receipt weeks are zero-based.
SLOTS = tuple(product((47, 48, 49), (1, 2)))


def _applications(row, ids):
    apps = [app for app in row["portfolio_result"]["applications"] if app["edition_id"] in ids]
    assert len({a["application_id"] for a in apps}) == len(apps)
    result = {eid: {} for eid in ids}
    for app in apps:
        assert app["origin"] == "main" and app["origin_position"] == [47, 1]
        pid, eid = app["player_id"], app["edition_id"]
        assert pid and pid not in result[eid] and app["application_id"]
        result[eid][pid] = app["application_id"], app["status"]
    return result


def check_entries(positions, draws, portfolio, payload):
    """Check all six signed decisions independently of the season runner's counters."""
    refs = payload["crossing"]
    counts = payload["prior_season_main_applications"]
    ids = set(refs)
    assert len(ids) == 2 and ids == set(draws) == set(counts)
    assert positions.keys() == set(SLOTS)
    initial, committed = {}, {}
    for week, slot in SLOTS:
        row = positions[week, slot]
        assert (row["stage"], row["week"], row["ordinal"], row["portfolio"]) == (
            "decide", week, slot, portfolio,
        )
        expected = refs if week >= 48 else {}
        assert {k: v for k, v in row["rankings"].items() if k in ids} == expected
        current = _applications(row, ids)
        kept = {}
        for eid, apps in current.items():
            ownership = {pid: app for pid, (app, _) in apps.items()}
            assert ownership and initial.setdefault(eid, ownership) == ownership
            assert counts[eid] == {"48": len(ownership)}
            if (week, slot) < (48, 2):
                assert {status for _, status in apps.values()} == {"provisional"}
            else:
                state = "confirmed" if (week, slot) == SLOTS[-1] else "provisional"
                assert {status for _, status in apps.values()} == {state, "withdrawn"}
                kept[eid] = {pid for pid, (_, status) in apps.items() if status == state}
        if kept:
            left, right = kept.values()
            assert left.isdisjoint(right) and all(own.keys() == left | right for own in initial.values())
            if not committed:
                committed = kept
            assert kept == committed
    for eid, draw in draws.items():
        assert (draw["stage"], draw["edition_id"], draw["week"], draw["ordinal"], draw["portfolio"]) == (
            "draw", eid, 51, 1, portfolio,
        )
        assert draw["outcome"] == "drawn" and draw["ranking"] == refs[eid]
        field = payload["bindings"][eid]["draw_input"]
        assert not field.get("wild_card_player_ids") and not field.get("qualification_wild_card_player_ids")
        for key in ("direct_main_player_ids", "qualification_player_ids"):
            assert field[key] and set(field[key]) <= committed[eid]
    return {eid: len(group) for eid, group in committed.items()}


def check_signed_crossing(runtime, payload):
    from beta_engine.experiment_gen2.native_entry_portfolio import key

    commands = {key(week, "decide", slot): (week, slot) for week, slot in SLOTS}
    commands.update({key(51, "draw", edition_id=eid): eid for eid in payload["crossing"]})
    positions, draws = {}, {}
    for receipt in runtime.iter_history_receipts(commands):
        identity = commands[receipt.command_id]
        rows = draws if isinstance(identity, str) else positions
        assert identity not in rows
        rows[identity] = receipt.result["entry"]
    return check_entries(positions, draws, runtime.native_qmain.fingerprint, payload)
