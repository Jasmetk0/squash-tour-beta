"""The result totals alone do not authenticate joint slots or confirm each edition."""

import pytest

from tests.support.atp_dense_slots import _check_commands, check_slot, expected_slots

pytestmark = pytest.mark.smoke


def _match(mid, a, b, slot):
    return {"match_id": mid, "player_a_id": a, "player_b_id": b, "slot": slot}


def _row(eid, a, b):
    return [
        dict(edition_id=eid, player_id=p, stage=stage, main_points=points, qualification_points=0)
        for p, stage, points in ((a, "champion", 15), (b, "final", 6))
    ]


def _evidence():
    return {
        "red": {"matches": [_match("m1", "a", "b", 1)], "results": _row("red", "a", "b")},
        "blue": {"matches": [_match("m2", "c", "d", 1)], "results": _row("blue", "d", "c")},
        "cup": {"matches": [_match("m3", "a", "d", 1)], "results": _row("cup", "d", "a")},
    }


def _expected(evidence):
    matches = {
        m["match_id"]: (m, 5, 0, 51 if eid == "cup" else 10, eid if eid == "cup" else None)
        for eid, row in evidence.items() for m in row["matches"]
    }
    names = [dict(player_id=p, name=p.upper()) for p in "abcd"]
    return expected_slots(evidence, matches, names)


def _signed(slot):
    ids = list(slot["ids"])
    impact = dict(action="next-slot", completed=0, remaining=len(ids), selected_match_ids=ids[:],
                  slot=1, snapshot_fingerprint="snap", manual_save_required=True)
    closing = {}
    for eid, closed in slot["closing"].items():
        prepared = []
        for pid, (stage, main, q) in closed["awards"].items():
            points = (dict(main_points=main, group_points=6, knockout_points=main - 6) if closed["finals"]
                      else dict(qualifier=False, race_points_awarded=main, ranking_points_awarded=main))
            prepared.append(dict(player_id=pid, reached_stage=stage, **points))
        closing[eid] = dict(match_ids=list(closed["ids"]), winner_player_id=closed["champion"],
                            prepared_awards=prepared)
    return dict(action="next-slot", impact=impact, match_ids=ids, remaining=0, completed=len(ids), slot=1,
                week=dict(season_index=0, week=slot["week"]), snapshot_fingerprint="snap",
                participant_identities={p: dict(name=name) for p, name in slot["people"].items()},
                completed_editions=closing, manual_save_required=True)


def test_same_player_cannot_appear_in_two_simultaneous_matches():
    rows = _evidence()
    assert list(_expected(rows)) == ["w10-slot-1", "w51-slot-1"]
    rows["blue"]["matches"][0]["player_a_id"] = "a"
    rows["blue"]["results"][1]["player_id"] = "a"
    with pytest.raises(AssertionError):
        _expected(rows)


@pytest.mark.parametrize("change", ["duplicate", "preview", "identity", "week", "slot", "winner", "match",
                                     "stage", "race", "ranking", "closing", "finals", "snapshot", "save"])
def test_receipt_must_describe_the_exact_slot(change):
    expected = _expected(_evidence())
    selected = expected["w51-slot-1" if change == "finals" else "w10-slot-1"]
    signed = _signed(selected)
    check_slot(selected, signed)
    closing = next(iter(signed["completed_editions"].values()))
    award = closing["prepared_awards"][0]
    if change == "duplicate":
        signed["match_ids"][1] = signed["impact"]["selected_match_ids"][1] = "m1"
    elif change == "preview":
        signed["impact"]["selected_match_ids"].reverse()
    elif change == "identity":
        signed["participant_identities"]["a"]["name"] = "D"
    elif change == "week":
        signed["week"]["week"] += 1
    elif change == "slot":
        signed["slot"] = signed["impact"]["slot"] = 2
    elif change == "winner":
        closing["winner_player_id"] = "b"
    elif change == "match":
        closing["match_ids"] = ["m2"]
    elif change == "stage":
        award["reached_stage"] = "final"
    elif change in ("race", "ranking"):
        award[f"{change}_points_awarded"] -= 1
    elif change == "closing":
        signed["completed_editions"].pop("blue")
    elif change == "finals":
        award["group_points"] = 7
    elif change == "snapshot":
        signed["impact"]["snapshot_fingerprint"] = "other"
    else:
        signed["manual_save_required"] = False
    with pytest.raises(AssertionError):
        check_slot(selected, signed)


@pytest.mark.parametrize("change", ["late", "early", "duplicate", "missing", "single", "reverse", "scope"])
def test_signed_order_and_confirmation_cannot_cross_the_week(change):
    expected = _expected(_evidence())

    def play(week):
        return dict(action="next-slot", command_id=f"w{week}-slot-1", edition_id=None)

    def confirm(eid):
        return dict(action="confirm-result", command_id=f"confirm-{eid}", edition_id=eid)

    commands = [play(10), confirm("blue"), confirm("red"), dict(action="transition"), play(51), confirm("cup")]
    assert len(_check_commands(commands, expected)) == 3
    if change == "late":
        commands.insert(3, commands.pop(2))
    elif change == "early":
        commands.insert(0, commands.pop(1))
    elif change == "duplicate":
        commands.insert(2, confirm("blue"))
    elif change == "missing":
        commands.pop()
    elif change == "single":
        commands.insert(0, dict(action="next-match"))
    elif change == "reverse":
        commands = commands[4:] + commands[:4]
    else:
        commands[0]["edition_id"] = "red"
    with pytest.raises(AssertionError):
        _check_commands(commands, expected)
