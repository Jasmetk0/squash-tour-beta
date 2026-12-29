"""An offered seat is neither an application nor an automatic sporting entitlement."""
import pytest

from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.main_reservation_offer import MainReservationOffer
from beta_engine.domain.tournaments.main_reservation_release import MainReservationRelease
from beta_engine.domain.tournaments.main_reservation_review import MainReservationQuota
from beta_engine.domain.tournaments.ordinary_knockout_template import capacity_after_main_review
from tests.domain.test_main_reservation_review import IDS, _case, _use
from tests.domain.test_ordinary_knockout_template import edition_ref

pytestmark = pytest.mark.pr_critical


def _inputs(pid, *, evidence="b"):
    case = _case()
    fmt = case["template"].model_copy(update={"other_main_reserved": 1, "direct_main_entrants": 20})
    policy = case["policy"].model_copy(update={
        "format_fingerprint": fmt.fingerprint, "quotas": (MainReservationQuota(kind="reserved", places=1),),
    })
    release = MainReservationRelease(
        schema_version="main_reservation_release.v1", template=fmt, edition=edition_ref(fmt),
        policy=policy, uses=(_use("reserved", released=1),),
    )
    offer = MainReservationOffer(
        schema_version="main_reservation_offer.v1", condition="eligible-main-outside-direct-at-each-cut.v1",
        otherwise=release, nomination=_use("reserved", (pid,)).model_copy(update={"evidence_fingerprint": evidence*64}),
    )
    rows = dict(authority=case["authority"], applications=case["applications"])
    ordinary = TournamentEntryFieldResolver.build_initial(**rows, capacity=capacity_after_main_review(release.shape))
    return offer, dict(**rows, ordinary=ordinary)


@pytest.mark.parametrize("index", [20, 30, 37])
def test_one_confirmed_main_nominee_keeps_direct_priority_and_cannot_enter_twice(index):
    offer, args = _inputs(IDS[index])
    result = offer.resolve(**args)
    assert result.direct_main_player_ids == IDS[:20] + (IDS[index],)
    assert result.main_reservation.assigned_player_ids == (IDS[index],)
    assert result.qualification_player_ids == tuple(pid for pid in IDS[20:38] if pid != IDS[index])[:16]
    offer.verify_draw_field(result)
    changed, _ = _inputs(IDS[index], evidence="d")
    with pytest.raises(ValueError, match="DRAW_EVIDENCE"):
        changed.verify_draw_field(result)
    with pytest.raises(ValueError, match="DRAW_ASSIGNEE"):
        _inputs(IDS[27])[0].verify_draw_field(result)


@pytest.mark.parametrize("pid", [IDS[0], IDS[19], IDS[38], IDS[39], "absent"])
def test_direct_q_only_ineligible_or_absent_cannot_consume_the_seat(pid):
    offer, args = _inputs(pid)
    field = offer.resolve(**args)
    returned = offer.otherwise.resolve(**args)
    assert field.direct_main_player_ids == returned.direct_main_player_ids == IDS[:21]
    assert field.qualification_player_ids == returned.qualification_player_ids
    assert field.main_reservation.assigned_player_ids == ()
    assert field.fingerprint != returned.fingerprint
    offer.verify_draw_field(field)
    with pytest.raises(ValueError, match="DRAW_EVIDENCE"):
        offer.verify_draw_field(returned)


def test_missing_nominee_at_next_cut_uses_only_the_authored_return_and_keeps_first_cut():
    offer, args = _inputs(IDS[30])
    original = offer.resolve(**args)
    before = original.model_dump_json()
    args["applications"] = tuple(a for a in args["applications"] if a.player_id != IDS[30])
    with pytest.raises(ValueError, match="CUT_CHANGED"):
        offer.resolve(**args)
    rows = {k: args[k] for k in ("authority", "applications")}
    capacity = original.capacity
    ordinary = TournamentEntryFieldResolver.build_initial(**rows, capacity=capacity)
    final = offer.resolve(**rows, ordinary=ordinary)
    assert final.direct_main_player_ids == IDS[:21]
    assert offer.cut_evidence(final)["assigned"] == []
    assert original.model_dump_json() == before
    offer.verify_draw_field(original)
    offer.verify_draw_field(final)
    rows["applications"] = rows["applications"][:5]
    short = TournamentEntryFieldResolver.build_initial(**rows, capacity=capacity)
    assert offer.resolve(**rows, ordinary=short) == short
    assert offer.cut_evidence(short)["projection"] is None
    with pytest.raises(ValueError, match="DRAW_SCOPE"):
        offer.verify_draw_field(short)


def test_short_offer_cut_rejects_a_foreign_branch_or_changed_qualification_without_allocating():
    offer, args = _inputs(IDS[30])
    _check_short_cut(offer, args, "^MAIN_OFFER_CUT_CHANGED$")


def test_short_release_cut_rejects_a_foreign_branch_or_changed_qualification_without_allocating():
    offer, args = _inputs(IDS[30])
    _check_short_cut(offer.otherwise, args, "^MAIN_RELEASE_CUT_CHANGED$")


def _check_short_cut(plan, args, error):
    rows = args["applications"][:5] + (args["applications"][38],)
    short = TournamentEntryFieldResolver.build_initial(
        authority=args["authority"], applications=rows, capacity=args["ordinary"].capacity,
    )
    assert short.direct_main_player_ids == IDS[:5]
    assert short.qualification_player_ids == (IDS[38],)
    before = short.model_dump_json()
    assert plan.resolve(authority=args["authority"], applications=reversed(rows), ordinary=short) is short
    with pytest.raises(ValueError, match=error):
        plan.resolve(authority=args["authority"], applications=rows[:-1], ordinary=short)

    for changes in (
        {"branch_id": "foreign"},
        {"ranking_snapshot_fingerprint": "e" * 64},
        {"qualification_player_ids": (), "below_qualification_cut_player_ids": (IDS[38],)},
    ):
        altered = type(short).model_validate_json(short.model_copy(update=changes).model_dump_json())
        with pytest.raises(ValueError, match=error):
            plan.resolve(authority=args["authority"], applications=rows, ordinary=altered)
    assert short.model_dump_json() == before


def test_draw_scope_precedes_assignee_and_projection_evidence():
    offer, args = _inputs(IDS[30])
    field = offer.resolve(**args)
    stamp = field.main_reservation.model_copy(update={"projection_fingerprint": "e" * 64})
    stale = field.model_copy(update={"main_reservation": stamp})
    wrong_nominee, _ = _inputs(IDS[31])
    with pytest.raises(ValueError, match="^MAIN_OFFER_DRAW_SCOPE$"):
        wrong_nominee.verify_draw_field(stale.model_copy(update={"event_id": "other"}))
    with pytest.raises(ValueError, match="^MAIN_OFFER_DRAW_ASSIGNEE$"):
        wrong_nominee.verify_draw_field(stale)
    with pytest.raises(ValueError, match="^MAIN_OFFER_DRAW_EVIDENCE$"):
        offer.verify_draw_field(stale)
    offer.verify_draw_field(field)
