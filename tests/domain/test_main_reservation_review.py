"""Synthetic reservation evidence. No historical assignments."""
import pytest

from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication, TournamentEntryFieldCapacity, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.main_reservation_review import (
    MainReservationQuota, MainReservationReview, MainReservationTemplate,
    MainReservationUse, project_main_reservations,
)
from tests.domain.test_ordinary_knockout_template import build_fixture_ranking, edition_ref, make_template

pytestmark = pytest.mark.pr_critical
IDS = tuple(f"player-{i:02}" for i in range(1, 41))


def _case(with_late=True):
    size = 3 if with_late else 2
    template = make_template(direct_main_entrants=21-size, other_main_reserved=size)
    ref = edition_ref(template)
    authority = build_fixture_ranking(ref.edition_id, IDS)
    apps = tuple(TournamentEntryApplication(
        run_id=authority.run_id, branch_id=authority.branch_id, event_id=ref.edition_id,
        application_id="entry-" + pid, player_id=pid, entry_window="qualification" if i == 38 else "main",
        eligible=i != 39, decision_slot_ordinal=1, nr_tie_break_token=pid,
    ) for i, pid in enumerate(IDS))
    # Independent use of the original resolver with all reservations released.
    ordinary = TournamentEntryFieldResolver.build_initial(
        authority=authority, applications=apps,
        capacity=TournamentEntryFieldCapacity.for_main_entrant_count(
            main_entrant_count=28, qualification_draw_size=16, qualifier_spots=4, wild_card_slots=3,
        ),
    )
    assert ordinary.direct_main_player_ids == IDS[:21]
    quotas = (MainReservationQuota(kind="special_exempt", places=2),)
    if with_late:
        quotas = (MainReservationQuota(kind="late_entry", places=1), *quotas)
    policy = MainReservationTemplate(schema_version="main_reservations.v1", template_id="synthetic-main",
                                     revision=size, format_fingerprint=template.fingerprint, quotas=quotas)
    review = MainReservationReview(
        edition=ref, template_fingerprint=policy.fingerprint, ranking_authority_fingerprint=authority.fingerprint,
        applications_fingerprint=ordinary.applications_fingerprint,
        uses=tuple(_use(quota.kind) for quota in quotas),
    )
    return dict(template=template, authority=authority, applications=apps, policy=policy, review=review)


def _use(kind, assigned=(), released=0):
    return MainReservationUse(kind=kind, assigned=assigned, released_to_direct=released, evidence_fingerprint="a"*64)


def _project(case, *uses):
    review = case["review"].model_copy(update={"uses": uses})
    return project_main_reservations(**dict(case, review=review))


@pytest.mark.parametrize("with_late", [False, True])
def test_unresolved_is_not_released_and_explicit_release_preserves_the_draw_block(with_late):
    case = _case(with_late)
    pending = project_main_reservations(**case)
    size = 3 if with_late else 2
    assert pending.pending_places == size and pending.direct_main_player_ids == IDS[:21-size]
    uses = tuple(_use(q.kind, released=q.places) for q in case["policy"].quotas)
    full = _project(case, *uses)
    assert full.pending_places == 0 and full.direct_main_player_ids == IDS[:21]
    assert full.fingerprint != pending.fingerprint and full.format == pending.format
    assert "OTHER_MAIN_RESERVATION_AUTHORITY_REQUIRED" in full.format.blockers
    assert full.format.initial_entry_capacity is None and not full.sporting_execution_ready
    assert full.format.main_physical_capacity == 32 and full.format.nominal_played_match_count == 39


def test_two_reserved_players_and_one_release_leave_exactly_nineteen_direct():
    case = _case()
    late = _use("late_entry", released=1)
    special = _use("special_exempt", IDS[30:32])
    result = _project(case, special, late)
    assert result.direct_main_player_ids == IDS[:19] and result.pending_places == 0
    reverse = dict(case, applications=case["applications"][::-1])
    assert _project(reverse, late, _use("special_exempt", IDS[31:29:-1])) == result
    assert _project(case, late.model_copy(update={"evidence_fingerprint": "b"*64}), special).fingerprint != result.fingerprint


@pytest.mark.parametrize("late,special,error", [
    (_use("late_entry"), _use("late_entry"), "USE_SET"),
    (_use("other"), _use("special_exempt"), "USE_SET"),
    (_use("late_entry", released=2), _use("special_exempt"), "OVERFLOW"),
    (_use("late_entry", IDS[30:31]), _use("special_exempt", IDS[30:31]), "ASSIGNEE"),
    (_use("late_entry", IDS[38:39]), _use("special_exempt"), "ASSIGNEE"),
    (_use("late_entry", IDS[39:]), _use("special_exempt"), "ASSIGNEE"),
    (_use("late_entry", ("foreign",)), _use("special_exempt"), "ASSIGNEE"),
    (_use("late_entry", IDS[:1]), _use("special_exempt"), "DIRECT_CONFLICT"),
    (_use("late_entry", IDS[18:19]), _use("special_exempt", released=1), "DIRECT_CONFLICT"),
])
def test_no_implicit_or_double_assignment(late, special, error):
    with pytest.raises(ValueError, match=error):
        _project(_case(), late, special)


def test_refuse_mutated_evidence_and_unreviewed_quota_changes():
    case = _case()
    apps = case["applications"]
    policy = case["policy"]
    for change, error in [
        ({"applications": apps[:-1]}, "APPLICATIONS_CHANGED"),
        ({"applications": (*apps, apps[-1])}, "Duplicate"),
        ({"policy": policy.model_copy(update={"revision": 4})}, "TEMPLATE_MISMATCH"),
        ({"review": case["review"].model_copy(update={"ranking_authority_fingerprint": "e"*64})}, "AUTHORITY"),
    ]:
        with pytest.raises(ValueError, match=error):
            project_main_reservations(**dict(case, **change))
    with pytest.raises(ValueError, match="USE_SET"):
        _project(case, _use("special_exempt"))
    changed = policy.model_copy(update={"quotas": policy.quotas[1:]})
    record = case["review"].model_copy(update={"template_fingerprint": changed.fingerprint})
    with pytest.raises(ValueError, match="CAPACITY_MISMATCH"):
        project_main_reservations(**dict(case, policy=changed, review=record))
