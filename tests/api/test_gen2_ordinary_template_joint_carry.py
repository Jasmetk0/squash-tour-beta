"""Two synthetic v3 bulletins feed the same native Entry slots before and after W1."""
from collections import defaultdict
from contextlib import closing

import pytest

from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.ordinary_template_carry import reconstruct_main
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_carry import _group, _timing
from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
from tests.api.test_gen2_ordinary_template_opening_parallel_draws import (
    EARLY, LATER, _both_draws, _pair, _play_pair,
)
from tests.api.test_gen2_ordinary_template_package import _create, binding

pytestmark = pytest.mark.pr_critical


def _dated(item, groups):
    components = item.components.model_copy(update={"timing_template": _timing()})
    item = item.model_copy(update={
        "components": components, "binding": binding(components, item.source.witness), "opening_notice": None,
    })
    return _with_notice(item, record_id=item.source.edition_id, archived_main=groups)


def _joint(*, live_second=False, second_count=2):
    request = _pair()
    first, second = request.editions
    first = _dated(first, (_group(-2), _group(-1, 2)))
    if not live_second:
        second = _dated(second, (_group(-2, count=second_count), _group(-1, 1)))
    return request.model_copy(update={"editions": (first, second)})


def test_second_bulletin_changes_package_and_requires_unique_notice():
    trusted = _joint()
    changed = compile_native_template_package(_joint(second_count=3))
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(trusted, changed)
    first, second = trusted.editions
    copied = second.opening_notice.model_copy(update={"record_id": first.opening_notice.record_id})
    with pytest.raises(ValueError, match="unique records"):
        compile_native_template_package(trusted.model_copy(update={
            "editions": (first, second.model_copy(update={"opening_notice": copied})),
        }))


def test_joint_root_orders_priorities_and_rejects_cross_edition_evidence(tmp_path):
    from tests.support.ordinary_template_audit import run_isolated_l5

    run_isolated_l5("joint-root", tmp_path)


def _check_joint_root(tmp_path):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    career = _create(tmp_path, _joint(), players=96)
    with (
        closing(L5Store(career.database, run_id=career.run)) as store,
        closing(L5Runtime.open(store, career.run, career.source, pointer=career.source)) as rt,
    ):
        pilot = rt.native_qmain
        saved = portfolio._root_main(rt, pilot)
        assert saved == reconstruct_main(rt.world, pilot.editions[::-1])
        assert saved.fingerprint == career.opening["archived_main_fingerprint"]
        origins = saved.origins()
        assert list(origins) == [(-2, 1), (-1, 1), (-1, 2)]
        assert [len(rows) for rows in origins.values()] == [5, 3, 3]
        assert len({v.source_slot_fingerprint for v in saved.resolutions[0].validations}) == 1
        rows = saved.applications()
        assert len({a.application_id for a in rows}) == len(rows) == 11
        players = defaultdict(list)
        for app in rows:
            players[app.player_id].append(app)
        assert sorted(map(len, players.values())) == [1, 2, 2, 2, 2, 2]
        for pair in players.values():
            ordered = sorted(pair, key=lambda a: (a.origin_position, a.edition_id))
            assert [a.priority for a in ordered] == list(range(1, len(pair) + 1))
        left, right = next(pair for pair in players.values() if len(pair) == 2
                           and pair[0].origin_position == pair[1].origin_position)
        forged = left.model_copy(update={"application_id": right.application_id})
        with pytest.raises(G2IntegrityError, match="original eligibility"):
            portfolio._application_evidence(rt, pilot, (forged,), archived_origins=origins)
        # Rebuilding only the first Edition must not authorize its old half of the shared slot.
        partial = reconstruct_main(rt.world, pilot.editions[:1])
        assert partial.fingerprint != saved.fingerprint
        with pytest.raises(G2IntegrityError, match="original eligibility"):
            portfolio._application_evidence(rt, pilot, (left,), archived_origins=partial.origins())
        assert rt.head_id == career.root


def _visible(tour):
    return {row["edition_id"]: {a["player_id"] for a in row["applications"]}
            for row in tour.view()["entry_portfolio"]["edition_lists"]}


def _originals(rows):
    by_key = {}
    priorities = set()
    for app in rows:
        if app["status"] == "withdrawn":
            continue
        label = app["player_id"], app["priority"]
        assert label not in priorities
        priorities.add(label)
        if app["origin_position"][0] < 0:
            key = app["edition_id"], app["player_id"]
            by_key[key] = (app["application_id"], tuple(app["origin_position"]))
    return by_key


def _play_joint_entry_slots(tour):
    slots = []
    for week in range(1, 6):
        rows = finish_due(tour, week)
        if week == 1:
            schedule = rows.pop(0)
            assert len(schedule["opening_notices"]) == 2 and schedule["archived_main_fingerprint"]
        assert len(rows) == 2
        slots.extend(rows)
        tour.step("transition", f"open-w{week+1}")
        tour.save()
    return slots


def _check_joint_origins(slots, applicants):
    initial = _originals(slots[0]["portfolio_result"]["applications"])
    assert set(initial) == {(eid, pid) for eid, pids in applicants.items() for pid in pids}
    for row in slots:
        assert _originals(row["portfolio_result"]["applications"]) == initial


def _check_joint_cutoffs(slots, refs):
    cut = slots[5]["main_cutoff"]
    final = slots[-1]["final_commitment_fields"]
    for eid, size in ((EARLY, 21), (LATER, 28)):
        assert cut[eid]["ranking"] == final[eid]["ranking"] == refs[eid]
        assert len(cut[eid]["selected_main"]) == len(final[eid]["selected_main"]) == size
    assert final[EARLY]["qualification_wc_allocation_pending"] == 2
    assert len(final[LATER]["selected_qualification"]) == 16


def _joint_entry(tour, applicants):
    applicants.update(_visible(tour))
    assert len(applicants[EARLY]) == 6 and len(applicants[LATER]) == 5
    assert applicants[LATER] < applicants[EARLY]
    slots = _play_joint_entry_slots(tour)
    assert all(not row["rankings"] for row in slots[:4])
    refs = slots[4]["rankings"]
    assert set(refs) == {EARLY, LATER}
    assert all(row["rankings"] == refs for row in slots[4:])
    _check_joint_origins(slots, applicants)
    _check_joint_cutoffs(slots, refs)
    print("W52 joint 11 archived applications, 5 dual entrants, 10 live slots, W3 cut, W5 final", flush=True)
    return refs, [note for row in slots for note in row.get("cutoff_attention", [])]


def test_two_archived_main_lists_through_both_native_tournaments(tmp_path):
    applicants = {}
    cuts = [[n, [EARLY, LATER]] for n in (0, 2, 6)]
    proofs = _play_pair(tmp_path, _joint(), lambda tour: _joint_entry(tour, applicants), cuts)
    counts = []
    for proof in proofs:
        raw = proof["draw_input"]
        field = set(raw["direct_main_player_ids"] + raw["qualification_player_ids"]
                    + raw.get("wild_card_player_ids", []))
        counts.append(len(field & applicants[raw["event_id"]]))
    print(f"W52 prestart applicants in M28 and M32 draws={counts}", flush=True)
    assert sum(counts) > 0


def test_later_live_edition_cannot_inherit_prestart_origins(tmp_path):
    request = _joint(live_second=True)
    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        assert set(_visible(tour)) == {EARLY}
        for week in range(1, 6):
            slots = finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            if week == 1:
                assert set(_visible(tour)) == {EARLY}
            tour.save()
            if week == 1:
                assert not _visible(tour)[LATER]
        final = slots[-1]
        assert set(final["final_commitment_fields"]) == {EARLY, LATER}
        original = _originals(final["portfolio_result"]["applications"])
        assert len(original) == 6 and {eid for eid, pid in original} == {EARLY}
        _, note = _both_draws(tour, request, final["rankings"])
        assert note["kind"] == "reviewed_separate_venue_transfer"
        drawn = tour.view()
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == drawn["tour_fingerprint"]
    assert career.audit()["head"] == drawn["saved_head_revision_id"]
    print("W52 later live M32 hidden until W2 Save, 6 earlier origins only in M28, both draws audited")
