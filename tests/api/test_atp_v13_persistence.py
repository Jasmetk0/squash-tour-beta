"""Which parts of a v13 Q-WC projection can be confirmed on the native W52 path?"""

import pytest

from beta_engine.experiment_gen2.portable import standalone
from tests.api.test_gen2_l5_post_draw_repair_e2e import _RepairOptions, _repair_payload
from tests.api.test_gen2_ordinary_lucky_losers import _probe, _selection_for_order
from tests.api.test_gen2_ordinary_template_package import EVENT, _create, _entry, _play, _published_results
from tests.support.gen2_native import NativeCareer


def _play_qualification(tour, schedule):
    _entry(tour)
    due = tour.view()["pending_auto_entry"]
    draw = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    assert draw["entry"]["outcome"] == "drawn"
    tour.save()
    tour.step("transition", "open-q")
    tour.save()
    qualification = _play(tour, schedule.qualification)
    assert list(map(len, qualification)) == [4, 2]
    return draw, tour.view()


def _check_repair(before, receipt, withdrawn, reserve):
    assert receipt["entry"]["repair_kinds"] == ["frozen_wild_card_repair"]
    revision, = receipt["post_draw_repair"]["revisions"]
    proof = revision["wild_card_repair_authority"]
    assert (proof["reserve_ordinal"], proof["replacement_player_id"]) == (2, reserve)
    inputs = revision["successor_draw_input"]
    assert inputs["schema_version"] == "tournament_draw_input_authority.q_wc_repair.v1"
    assert inputs["wild_card_player_ids"] == [reserve]
    assert proof["withdrawn_player_id"] == withdrawn
    for key in ("qualification_player_ids", "qualification_seed_player_ids", "qualification_wild_card_player_ids",
                "qualification_wild_card_authority_fingerprint", "qualifier_placeholder_ids"):
        assert inputs[key] == before["canonical_binding"]["draw_input"][key]
    previous, current = before["draw"], revision["successor_draw"]
    assert previous["qualification_sections"] == current["qualification_sections"]
    assert previous["main"]["bye_slot_indexes"] == current["main"]["bye_slot_indexes"]
    for old, new in zip(previous["main"]["slots"], current["main"]["slots"], strict=True):
        if old["player_id"] == withdrawn:
            assert new == {**old, "player_id": reserve}
        else:
            assert old == new


def _full_transfer(career, tmp_path, head):
    archive = tmp_path / "repaired.sqg2"
    target = tmp_path / "imported.sqlite"
    preview = standalone.preview_full_export(career.database)
    assert preview["expected_branch_heads"][career.source][0] == head
    receipt, _ = standalone.export_full_archive(
        career.database, archive, expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    assert receipt == preview == standalone.validate_archive_file(archive)
    restored = standalone.import_standalone_archive(archive, target, expected_archive_digest=preview["archive_digest"])
    assert restored["run_id"] == career.run
    return NativeCareer(target, career.opening)


def _projected_q2_winner(career, complete, draw):
    # The read-only v13 projection checks both reserve choices and the Q2 vacancy.
    proof = _probe(career, complete, case="q-reserve")
    assert len(proof["preview"]) == 64
    losers = {row["player_id"] for row in proof["candidates"]}
    assert len(losers) == 6
    q2, = (section for section in draw["qualification_sections"] if section["section_id"] == "Q2")
    winner, = {s["player_id"] for s in q2["slots"]} - losers
    return winner


@pytest.mark.smoke
def test_v13_post_q_main_reserve_survives_restart_full_transfer_and_publication(tmp_path):
    request = _selection_for_order("q-reserve")
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request)
    with career.serve() as tour:
        drawn, complete = _play_qualification(tour, schedule)
    before, = complete["state"]["editions"]
    original = before["canonical_binding"]["draw_input"]
    assert original["schema_version"] == "tournament_draw_input_authority.v13"
    assert len(original["qualification_wild_card_player_ids"]) == 2
    withdrawn, = original["wild_card_player_ids"]
    first, second = drawn["initial_wild_card_authority"]["reserve_wild_card_player_ids"]

    winner = _projected_q2_winner(career, complete, before["draw"])
    with career.serve() as tour:
        # The native command looks up a physical Main player. Q2 is still a placeholder.
        conflict = tour.review("resolve-live-entry", "withdraw-q2", expected=409,
                               data=_repair_payload(EVENT, winner, _RepairOptions(q_window=None)))
        assert conflict["detail"]["message"] == "Withdrawn player is not active in the current Main Draw"
        receipt = tour.step("resolve-live-entry", "withdraw-wc", data=_repair_payload(
            EVENT, withdrawn, _RepairOptions(q_window=None, unavailable=(first,)),
        ))
        _check_repair(before, receipt, withdrawn, second)
        saved = tour.save()
    head = saved["saved_head_revision_id"]
    assert head != complete["saved_head_revision_id"]
    repaired, = saved["state"]["editions"]
    assert repaired["draw"] == receipt["draw"]
    assert repaired["canonical_binding"]["post_draw_revision_fingerprints"] == receipt["entry"]["revision_fingerprints"]
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == head
        assert cold["state"]["editions"] == saved["state"]["editions"]
        assert cold["tour_fingerprint"] == saved["tour_fingerprint"]
    original_audit = career.audit()
    assert original_audit["head"] == head
    imported = _full_transfer(career, tmp_path, head)
    assert imported.audit() == original_audit
    with imported.serve() as tour:
        assert tour.view() == cold
        tour.step("transition", "open-main")
        tour.save()
        main = _play(tour, schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    _published_results(published, main)
    players = {r["player_id"] for r in published["edition_evidence"][EVENT]["results"]}
    assert players == {*original["qualification_player_ids"], *original["direct_main_player_ids"], second}
    assert imported.audit()["head"] == published["saved_head_revision_id"]
