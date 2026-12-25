"""Synthetic pre-Entry quota release through both Saved lineages."""
import pytest

from beta_engine.domain.tournaments.main_reservation_release import MainReservationRelease
from beta_engine.domain.tournaments.main_reservation_review import (
    MainReservationQuota, MainReservationTemplate, MainReservationUse,
)
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeTemplateUnsupported, compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _play_template_career, _request, _selection, _source, format_template,
)
from tests.domain.test_ordinary_knockout_template import edition_ref

pytestmark = pytest.mark.pr_critical


def _released(event=EVENT, evidence="a", revision=1):
    fmt = format_template(SMALL, direct_main_entrants=3, other_main_reserved=1)
    item = _selection(_source(CLOCK, SMALL, event=event), format_template=fmt)
    policy = MainReservationTemplate(
        schema_version="main_reservations.v1", template_id="synthetic-quota", revision=revision,
        format_fingerprint=fmt.fingerprint, quotas=(MainReservationQuota(kind="special_exempt", places=1),),
    )
    use = MainReservationUse(kind="special_exempt", assigned=(), released_to_direct=1,
                             evidence_fingerprint=evidence * 64)
    release = MainReservationRelease(
        schema_version="main_reservation_release.v1", template=fmt,
        edition=edition_ref(fmt, event), policy=policy, uses=(use,),
    )
    return item.model_copy(update={"main_release": release})


def _live(*items):
    return _request(*items).model_copy(update={"availability_policy": "concrete-same-venue-slots.v1"})


def test_release_is_pinned_by_package_and_never_implicit():
    item = _released()
    with pytest.raises(NativeTemplateUnsupported, match="MAIN_RELEASE_CUTOFF_POLICY"):
        compile_native_template_package(_request(item))
    complete = compile_native_template_package(_live(item))
    assert complete.entities[0].payload["main_release"] == item.main_release.model_dump(mode="json")
    for changed in (_released(evidence="b"), _released(revision=2)):
        assert complete.source_fingerprint != compile_native_template_package(_live(changed)).source_fingerprint
        with pytest.raises(ValueError):
            verify_native_template_package(_live(changed), complete)
    with pytest.raises(NativeTemplateUnsupported, match="OTHER_MAIN_RESERVATION_AUTHORITY_REQUIRED"):
        compile_native_template_package(_live(item.model_copy(update={"main_release": None})))
    ordinary = _selection(_source(CLOCK, SMALL))
    assert "main_release" not in compile_native_template_package(_request(ordinary)).entities[0].payload


@pytest.mark.parametrize("change", ["pending", "assigned", "foreign", "too_many", "wrong_kind"])
def test_only_exact_explicit_release_enters_live_compiler(change):
    item = _released()
    plan = item.main_release
    use, = plan.uses
    if change == "foreign":
        other = _released(event="other-event").main_release
    else:
        changes = {
            "pending": dict(released_to_direct=0),
            "assigned": dict(released_to_direct=0, assigned=("some-player",)),
            "too_many": dict(released_to_direct=2),
            "wrong_kind": dict(kind="another"),
        }
        other = plan.model_copy(update={"uses": (use.model_copy(update=changes[change]),)})
    with pytest.raises(ValueError, match="MAIN_RELEASE"):
        compile_native_template_package(_live(item.model_copy(update={"main_release": other})))


def test_native_release_reaches_both_cuts_draw_and_restart(tmp_path):
    item = _released()
    from tests.api.test_gen2_publication_timeline import change, plan, publication
    from tests.api.test_gen2_ranking_amendment import _proposal

    request = _live(item).model_copy(update={"ranking_timeline": plan(change(CLOCK, 6, 2))})
    evidence = {}

    def enter(tour):
        for week in range(1, 8):
            for receipt in finish_due(tour, week):
                for key in ("main_cutoff", "final_commitment_fields"):
                    if EVENT in receipt.get(key, {}):
                        cut = receipt[key][EVENT]
                        assert cut["main_release"] == item.main_release.fingerprint
                        assert len(cut["selected_main"]) == 4
                        assert len(cut["main_release_cut"]) == 64
                        evidence[key] = cut
            if week == 4:
                before = tour.view()["state"]["rankings"][-1]
                body = _proposal(tour, 5, 1)
                result = tour.execute(tour.review("policy", "reviewed-best-one", data=body))
                amended = tour.save()
                assert amended["state"]["rankings"][-1] == before
                assert result["amendment"]["ranking"]["best_n"] == 1
            tour.step("transition", f"open-w{week+1}")
            saved = tour.save()
            if week in (4, 5):
                publication(saved, 1)
            if week in (6, 7):
                publication(saved, 2)
        print("W52 Admin amendment W5 Best 1, W7 authored Best 2, both explicit release receipts")
        assert len(evidence) == 2
        assert evidence["main_cutoff"]["main_release_cut"] != evidence["final_commitment_fields"]["main_release_cut"]

    def check(draw):
        assert len(draw["entry_field_fingerprint"]) == 64
        assert set(draw["direct_main_player_ids"]) == set(evidence["final_commitment_fields"]["selected_main"])

    from beta_engine.domain.rankings.publication_timeline import INITIAL
    from beta_engine.domain.run_packages import canonical_hash

    key = dict(season_index=0, week=5, best_n=1, tie_break_version=INITIAL.tie_break_version)
    expected = INITIAL.model_copy(update={"policy_id": "best-n-" + canonical_hash(key), "best_n": 1})
    _play_template_career(tmp_path, request, entry=enter, check_draw=check,
                          expected_entry_policies={EVENT: expected.model_dump(mode="json")})


def test_released_draw_verifies_exact_scope_and_evidence():
    from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity, TournamentEntryFieldResolver
    from tests.domain.test_main_reservation_review import _case, _use

    case = _case()
    release = MainReservationRelease(
        schema_version="main_reservation_release.v1", template=case["template"],
        edition=case["review"].edition, policy=case["policy"],
        uses=tuple(_use(q.kind, released=q.places) for q in case["policy"].quotas),
    )
    args = dict(authority=case["authority"], applications=case["applications"])
    ordinary = TournamentEntryFieldResolver.build_initial(
        **args, capacity=TournamentEntryFieldCapacity.for_main_entrant_count(
            main_entrant_count=28, qualification_draw_size=16, qualifier_spots=4, wild_card_slots=3,
        ),
    )
    released = release.resolve(**args, ordinary=ordinary)
    release.verify_draw_field(released)
    with pytest.raises(ValueError, match="DRAW_SCOPE"):
        release.verify_draw_field(ordinary)
    with pytest.raises(ValueError, match="DRAW_EVIDENCE"):
        release.verify_draw_field(released.model_copy(update={"applications_fingerprint": "d" * 64}))
    few = dict(args, applications=args["applications"][:3])
    short = TournamentEntryFieldResolver.build_initial(**few, capacity=ordinary.capacity)
    assert release.resolve(**few, ordinary=short) == short
