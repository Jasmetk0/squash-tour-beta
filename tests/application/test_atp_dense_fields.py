"""Counterexamples where the right counts or the right sets conceal a wrong field."""
from itertools import product

import pytest

from beta_engine.domain.run_packages import canonical_hash
from tests.support.atp_dense_fields import _applicants, check_field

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
