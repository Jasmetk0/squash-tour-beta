"""Counterexamples where the right counts or the right sets conceal a wrong field."""
from itertools import product

import pytest

from beta_engine.domain.run_packages import canonical_hash
from tests.support.atp_dense_fields import _applicants, _entry_order, _validated, check_field

pytestmark = pytest.mark.smoke
PLAY = 12
EID = "synthetic-large"
SCOPE = ("run", "branch")
IDS = [f"p{i}" for i in range(246)]


def _entry():
    rows = {}
    for w, slot in product(range(7, 10), (1, 2)):
        final = (w, slot) == (9, 2)
        apps = [
            dict(player_id=pid, edition_id=EID, application_id=canonical_hash([*SCOPE, pid, EID, [7, 1]]),
                 origin="main", origin_position=[7, 1], status="confirmed" if final else "provisional")
            for pid in IDS
        ]
        valid = [dict(player_id=p, event_id=EID, run_id="run", branch_id="branch", outcome="valid",
                      entry_window="main", decision_slot_ordinal=1) for p in IDS] if (w, slot) == (7, 1) else []
        rows[w, slot] = dict(
            resolution=dict(validations=valid),
            stage="decide", week=w, ordinal=slot, rankings={EID: "ref"} if w > 7 else {},
            phase_entry_cutoffs={EID: "cut"} if final else {}, portfolio_result=dict(applications=apps),
        )
    return rows


@pytest.mark.parametrize("change", [
    "status", "id", "owner", "origin", "opening", "ref", "cutoff", "slot",
    "consistent swap", "invalid", "duplicate validation", "revalidation",
])
def test_six_decisions_share_the_same_original_applications(change):
    rows = _entry()
    assert _applicants(rows, EID, PLAY, "ref", SCOPE) == set(IDS)
    one, two, *_ = rows[8, 1]["portfolio_result"]["applications"]
    if change == "status":
        one["status"] = "confirmed"
    elif change == "id":
        one["application_id"] = "changed"
    elif change == "owner":
        one["player_id"], two["player_id"] = two["player_id"], one["player_id"]
    elif change == "origin":
        one["origin"] = "qualification"
    elif change == "opening":
        one["origin_position"] = [7, 2]
    elif change == "ref":
        rows[7, 2]["rankings"] = {EID: "ref"}
    elif change == "cutoff":
        del rows[9, 2]["phase_entry_cutoffs"]
    elif change == "consistent swap":
        for row in rows.values():
            first, second, *_ = row["portfolio_result"]["applications"]
            first["application_id"], second["application_id"] = second["application_id"], first["application_id"]
    elif change == "invalid":
        rows[7, 1]["resolution"]["validations"][0]["outcome"] = "invalid"
    elif change == "duplicate validation":
        validations = rows[7, 1]["resolution"]["validations"]
        validations[-1] = validations[0]
    elif change == "revalidation":
        rows[7, 2]["resolution"]["validations"].append(rows[7, 1]["resolution"]["validations"][0])
    else:
        del rows[9, 1]
    with pytest.raises(AssertionError):
        _applicants(rows, EID, PLAY, "ref", SCOPE)


def _wild(direct, seven, reserve):
    slots = [dict(wildcard_index=1, original_player_id=direct, active_player_id=reserve, source="reserve_wc",
                  reserve_ordinal=1, released_because_direct_acceptance=True)]
    slots += [dict(wildcard_index=n, original_player_id=pid, active_player_id=pid, source="original_wc",
                   reserve_ordinal=None, released_because_direct_acceptance=False)
              for n, pid in enumerate(seven, 2)]
    return dict(slots=slots, resolved_by_command_id="draw", field_sequence=1, event_id=EID)


def _later_entries():
    rows = _entry()
    for v in rows[7, 1]["resolution"]["validations"]:
        v.update(week=dict(season_index=0, week=8), nr_tie_break_token=v["player_id"])
    for start, window in ((8, "main"), (9, "qualification")):
        pid = f"later-{start}"
        rows[start, 1]["resolution"]["validations"].append(dict(
            player_id=pid, event_id=EID, run_id="run", branch_id="branch", outcome="valid",
            entry_window=window, decision_slot_ordinal=1, week=dict(season_index=0, week=start + 1),
            nr_tie_break_token=pid,
        ))
        for (week, slot), row in rows.items():
            if week >= start:
                row["portfolio_result"]["applications"].append(dict(
                    player_id=pid, edition_id=EID, application_id=canonical_hash([*SCOPE, pid, EID, [start, 1]]),
                    origin=window, origin_position=[start, 1],
                    status="confirmed" if (week, slot) == (9, 2) else "provisional",
                ))
    return rows


@pytest.mark.parametrize("defect", [
    "phase", "wrong week", "wrong slot", "missing validation", "changed origin", "changed ID",
    "dropped", "duplicate validation", "invalid", "unknown owner", "absent token",
])
def test_staggered_entry_requires_each_new_signed_application_in_its_own_window(defect):
    rows = _later_entries()
    assert _validated(rows, EID, PLAY, "ref", SCOPE, later=True).keys() == {*IDS, "later-8", "later-9"}
    with pytest.raises(AssertionError):
        _applicants(rows, EID, PLAY, "ref", SCOPE)
    verdicts = rows[9, 1]["resolution"]["validations"]
    v, = verdicts
    final = rows[9, 2]["portfolio_result"]["applications"]
    if defect == "phase":
        v["entry_window"] = "main"
    elif defect == "wrong week":
        v["week"]["week"] = 9
    elif defect == "wrong slot":
        v["decision_slot_ordinal"] = 2
    elif defect == "missing validation":
        verdicts.clear()
    elif defect == "changed origin":
        final[-2]["origin_position"] = [7, 1]
    elif defect == "changed ID":
        final[-1]["application_id"] = "another"
    elif defect == "dropped":
        final.pop()
    elif defect == "duplicate validation":
        verdicts.append(v)
    elif defect == "invalid":
        v["outcome"] = "invalid"
    elif defect == "unknown owner":
        v["run_id"] = "other"
    else:
        v["nr_tie_break_token"] = ""
    with pytest.raises(AssertionError):
        _validated(rows, EID, PLAY, "ref", SCOPE, later=True)


def test_entry_priority_uses_slot_and_token_for_the_unranked_only():
    submissions = {
        p: dict(decision_slot_ordinal=slot, nr_tie_break_token=token)
        for p, slot, token in (("x", 1, "b"), ("y", 1, "c"), ("z", 2, "a"), ("ranked", 2, "d"))
    }
    ranks = {"ranked": 1}
    assert _entry_order(set(submissions), ranks, submissions) == ["ranked", "x", "y", "z"]
    submissions["y"]["nr_tie_break_token"] = "b"
    with pytest.raises(AssertionError):
        _entry_order(set(submissions), ranks, submissions)


def _table(order):
    return {p: n for n, p in enumerate(order, 1)}


def _case(n):
    # Q entry promotes p105 over p104. The two reserve Wild Cards then
    # move to #1 in their respective seeding publications.
    q_order = [*IDS[:104], "p105", "p104", *IDS[106:]]
    main_seeds = ["p111", *IDS[:111], *IDS[112:]]
    q_seeds = ["p239", *IDS[:239], *IDS[240:]]
    ranks = [_table(order) for order in (IDS, q_order, main_seeds, q_seeds)]
    seven = ["p105", "p104", *IDS[106:111]]
    wc = _wild("p0", seven, "p111")
    wc.update(original_wild_card_player_ids=["p0", *seven], reserve_wild_card_player_ids=["p111"],
              unavailable_player_ids=[], adjusted_qualification_player_ids=IDS[112:240],
              adjusted_below_qualification_cut_player_ids=IDS[240:])
    q_wc = _wild("p112", IDS[232:239], "p239")
    q_wc.update(original_player_ids=["p112", *IDS[232:239]], reserve_player_ids=["p239"],
                unavailable_nominee_ids=["p112"], direct_qualification_player_ids=IDS[112:232],
                slot_count=8, qualification_player_ids=IDS[112:240], below_cut_player_ids=IDS[240:])
    field = dict(event_id=EID, direct_main_player_ids=IDS[:104], qualification_player_ids=q_order[104:232],
                 below_qualification_cut_player_ids=IDS[232:], withdrawn_player_ids=[])
    result = dict(approved_field=field, command_id="draw", initial_wild_card_authority=wc,
                  initial_qualification_wild_card_authority=q_wc)
    inputs = dict(event_id=EID, committed_by_command_id="draw", field_sequence=1,
                  direct_main_player_ids=IDS[:104], wild_card_player_ids=["p111", *seven],
                  qualification_player_ids=["p239", *IDS[112:239]], withdrawn_player_ids=[],
                  qualification_wild_card_player_ids=["p239", *IDS[232:239]],
                  main_seed_count=n, main_seed_player_ids=["p111", *IDS[:n - 1]],
                  qualification_seed_count=32, qualification_seed_player_ids=["p239", *IDS[112:143]])
    return result, inputs, ranks


@pytest.mark.parametrize("n", [16, 32])
def test_wild_card_players_can_be_seeded_from_the_two_later_tables(n):
    check_field(set(IDS), *_case(n), n)


def test_qualification_application_cannot_take_a_direct_main_place_even_at_number_one():
    result, inputs, ranks = _case(16)
    ranks[0] = _table([IDS[-1], *IDS[:-1]])
    submissions = {p: dict(entry_window="main") for p in IDS}
    submissions[IDS[-1]]["entry_window"] = "qualification"
    check_field(set(IDS), result, inputs, ranks, 16, submissions=submissions)
    submissions[IDS[-1]]["entry_window"] = "main"
    with pytest.raises(AssertionError):
        check_field(set(IDS), result, inputs, ranks, 16, submissions=submissions)


def test_unranked_below_cut_still_require_the_exact_signed_priority_order():
    result, inputs, ranks = _case(32)
    submissions = {p: dict(entry_window="main", decision_slot_ordinal=1, nr_tie_break_token=p) for p in IDS}
    for pid in IDS[-2:]:
        del ranks[1][pid]
    check_field(set(IDS), result, inputs, ranks, 32, submissions=submissions)
    submissions[IDS[-1]]["nr_tie_break_token"] = "first"
    with pytest.raises(AssertionError):
        check_field(set(IDS), result, inputs, ranks, 32, submissions=submissions)


@pytest.mark.parametrize("change", [
    "main rank", "q rank", "main seeds", "q seeds", "unranked", "duplicate rank", "first reserve",
    "q reserve", "wc order", "q order", "q cut", "q direct", "main direct", "conflicting owner", "below",
])
def test_same_sized_mutations_do_not_qualify(change):
    result, inputs, ranks = _case(16)
    main = result["initial_wild_card_authority"]
    q = result["initial_qualification_wild_card_authority"]
    if change in ("main rank", "q rank", "main seeds", "q seeds"):
        first = {"main rank": 0, "q rank": 1, "main seeds": 2, "q seeds": 3}[change]
        # The two Entry tables agree above the Main cutoff in this case.
        # The seed publication changes a directly accepted player.
        ranks[first] = ranks[2 if first == 0 else (first + 1) % 4]
    elif change == "unranked":
        del ranks[0][IDS[-1]]
    elif change == "duplicate rank":
        ranks[1]["p245"] = 1
    elif change == "first reserve":
        main["slots"][0]["released_because_direct_acceptance"] = False
    elif change == "q reserve":
        q["reserve_player_ids"] = ["p238"]
    elif change == "wc order":
        inputs["wild_card_player_ids"][:2] = ["p105", "p111"]
    elif change == "q order":
        inputs["qualification_player_ids"][-2:] = ["p238", "p237"]
    elif change == "q cut":
        q["below_cut_player_ids"][0] = "p239"
    elif change == "q direct":
        q["direct_qualification_player_ids"][-1] = "p232"
    elif change == "main direct":
        inputs["direct_main_player_ids"][-1] = "p104"
    elif change == "conflicting owner":
        main["event_id"] = "other"
    else:
        result["approved_field"]["below_qualification_cut_player_ids"][-1] = "p0"
    with pytest.raises(AssertionError):
        check_field(set(IDS), result, inputs, ranks, 16)
