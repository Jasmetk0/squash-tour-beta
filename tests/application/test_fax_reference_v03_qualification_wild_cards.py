"""Qualification WC commitment contracts on the exact reviewed FAX season."""
from copy import deepcopy

import pytest

from beta_engine.application.fax_reference_v03_qualification_wild_cards import build_fax_v03_qualification_draw_input
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority, TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority, TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import TournamentEntryApplication, TournamentEntryFieldCapacity, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.qualification_wild_card_authority import QualificationWildCardAuthority, build_qualification_wild_cards
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthorityBuilder
from tests.application.test_fax_reference_v03_round_plan import DESIGN, PLAYERS, plan, snapshot

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]


def field_sources(row, snapshot):
    event = f"FAX-V03-{row['id']}"
    ranking = TournamentRankingSnapshotAuthority(
        run_id="run", branch_id="branch", event_id=event,
        ranking_week=snapshot.week, ranking_snapshot=snapshot,
        adopted_by_command_id="ranking",
    )
    count = row["main_wild_cards"]
    field = TournamentEntryFieldResolver.build_initial(
        authority=ranking,
        applications=tuple(TournamentEntryApplication(
            application_id=f"app-{p}", run_id="run", branch_id="branch",
            event_id=event, player_id=p, entry_window="main",
            decision_slot_ordinal=10, nr_tie_break_token=p,
        ) for p in PLAYERS[:-count]),
        capacity=TournamentEntryFieldCapacity.for_main_entrant_count(
            main_entrant_count=row["main_draw_size"],
            qualification_draw_size=row["qualification_draw_size"],
            qualifier_spots=row["qualifier_spots"], wild_card_slots=count,
        ),
    )
    main = TournamentWildCardAuthorityBuilder.build(
        field=field, field_sequence=1, command_id="main-wc",
        original_wild_card_player_ids=PLAYERS[-count:],
    )
    return ranking, field, main


def q_authority(field, main, **kwargs):
    args = dict(field=field, main_wild_cards=main, field_sequence=1, command_id="q-wc",
                slot_count=4, original_player_ids=main.adjusted_below_qualification_cut_player_ids[-4:])
    args.update(kwargs)
    return build_qualification_wild_cards(**args)


def inputs(ranking, field, main, q, **kwargs):
    args = dict(design=DESIGN, ranking=ranking, field=field, field_sequence=1,
                main_wild_cards=main, qualification_wild_cards=q, command_id="input", draw_seed=555)
    args.update(kwargs)
    return build_fax_v03_qualification_draw_input(**args)


@pytest.mark.parametrize("index", range(len(DESIGN["editions"])), ids=[r["id"] for r in DESIGN["editions"]])
def test_reviewed_q_wc_reaches_real_canonical_draw(plan, snapshot, index):
    row = DESIGN["editions"][index]
    ranking, field, main = field_sources(row, snapshot)
    q = q_authority(field, main)
    committed = inputs(ranking, field, main, q)
    draw = TournamentDrawAuthorityBuilder.build(draw_input=committed, command_id="draw")
    slots = [slot for bracket in draw.qualification_brackets for slot in bracket.slots]
    assert len(slots) == row["qualification_draw_size"]
    assert {s.player_id for s in slots} == set(q.qualification_player_ids)
    assert {s.player_id for s in slots if s.entry_status == "wild_card"} == set(q.active_player_ids)
    assert len(q.active_player_ids) == row["qualification_wild_cards"]
    assert len(q.direct_qualification_player_ids) == row["qualification_direct_slots"]
    assert not set(q.active_player_ids) & set(q.direct_qualification_player_ids)
    assert committed.qualification_wild_card_authority_fingerprint == q.fingerprint
    assert draw.draw_input_fingerprint == committed.fingerprint
    assert QualificationWildCardAuthority.model_validate_json(q.model_dump_json()) == q
    assert TournamentDrawInputAuthority.model_validate_json(committed.model_dump_json()).fingerprint == committed.fingerprint
    assert TournamentDrawAuthority.model_validate_json(draw.model_dump_json()).fingerprint == draw.fingerprint
    assert len(plan.ordinary[index].project_reviewed_draw_geometry(draw)["matches"]) == row["main_match_count"] + row["qualification_match_count"]


def test_released_direct_nomination_respects_original_priority_and_reserve_order(snapshot):
    ranking, field, main = field_sources(DESIGN["editions"][0], snapshot)
    a, b, c, d, e, f = main.adjusted_below_qualification_cut_player_ids[-6:]
    direct_q = main.adjusted_qualification_player_ids[0]
    q = q_authority(
        field, main, original_player_ids=(direct_q, a, main.active_wild_card_player_ids[0], b),
        reserve_player_ids=(a, c, d, e, f), unavailable_nominee_ids=(c,),
    )
    assert q.active_player_ids == (d, a, e, b)
    assert q.slots[0].released_because_direct_acceptance
    assert not q.slots[2].released_because_direct_acceptance
    assert q.slots[0].reserve_ordinal == 3
    assert q.slots[2].reserve_ordinal == 4
    assert direct_q in q.direct_qualification_player_ids
    assert q.qualification_player_ids == tuple(p for p in (
        *main.adjusted_qualification_player_ids, *main.adjusted_below_qualification_cut_player_ids
    ) if p in set(q.direct_qualification_player_ids) | set(q.active_player_ids))
    assert inputs(ranking, field, main, q).qualification_wild_card_player_ids == q.active_player_ids


@pytest.mark.parametrize("fault", ["wrong_field", "bad_resolution", "wrong_slots", "unfilled", "design", "historical", "historical_payload", "bad_main", "unknown_nominee", "duplicate", "wrong_algorithm"])
def test_fail_closed(snapshot, fault):
    ranking, field, main = field_sources(DESIGN["editions"][0], snapshot)
    q = q_authority(field, main)
    with pytest.raises(ValueError):
        if fault == "wrong_field":
            inputs(ranking, field, main, q, field_sequence=2)
        elif fault == "bad_resolution":
            inputs(ranking, field, main, q.model_copy(update={"below_cut_player_ids": ()}))
        elif fault == "wrong_slots":
            inputs(ranking, field, main, q.model_copy(update={"slot_count": 3}))
        elif fault == "unfilled":
            inputs(ranking, field, main, q_authority(field, main, original_player_ids=(None,) * 4))
        elif fault == "design":
            design = deepcopy(DESIGN)
            design["editions"][0]["qualification_wild_cards"] -= 1
            inputs(ranking, field, main, q, design=design)
        elif fault == "historical":
            TournamentDrawInputAuthorityBuilder.build(
                authority=ranking, field=field, field_sequence=1, command_id="input",
                draw_seed=555, main_seed_count=None, qualification_seed_count=None,
                schema_version="tournament_draw_input_authority.v3", wild_card_authority=main,
                qualification_wild_card_authority=q,
            )
        elif fault == "historical_payload":
            payload = inputs(ranking, field, main, q).model_dump(mode="json")
            payload["schema_version"] = "tournament_draw_input_authority.v3"
            TournamentDrawInputAuthority.model_validate(payload)
        elif fault == "bad_main":
            q_authority(field, main.model_copy(update={"adjusted_below_qualification_cut_player_ids": ()}))
        elif fault == "unknown_nominee":
            q_authority(field, main, original_player_ids=("unregistered", None, None, None))
        elif fault == "duplicate":
            q_authority(field, main, original_player_ids=(q.active_player_ids[0],) * 4)
        else:
            TournamentDrawAuthorityBuilder.build(
                draw_input=inputs(ranking, field, main, q), command_id="draw",
                algorithm_version="protected_seed_shuffle.v1",
            )


def test_historical_v3_still_omits_q_wc_evidence(snapshot):
    ranking, field, main = field_sources(DESIGN["editions"][0], snapshot)
    old = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=field, field_sequence=1, command_id="input", draw_seed=555,
        main_seed_count=None, qualification_seed_count=None, schema_version="tournament_draw_input_authority.v3",
        wild_card_authority=main,
    )
    assert not any(key.startswith("qualification_wild_card_") for key in old.model_dump(mode="json"))
    draw = TournamentDrawAuthorityBuilder.build(draw_input=old, command_id="draw")
    assert all(s.entry_status != "wild_card" for bracket in draw.qualification_brackets for s in bracket.slots)
