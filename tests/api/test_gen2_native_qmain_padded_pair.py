"""Two larger native brackets using the same real frozen Global Slots."""

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_native import NativeCareer
from tests.support.gen2_native_qmain import (
    PaddedPairCase,
    complete_match_hashes,
    players_in,
    same_sporting_state,
)


@pytest.mark.smoke
def test_two_padded_editions_save_shared_40_match_week_and_replay(tmp_path):
    case = PaddedPairCase("synthetic-padded-pair", play_week=4)
    career = case.create(tmp_path, confirm_changed_source=True)
    with career.serve() as tour:
        review = _advance_to(tour, 0, 2)
        fields = case.review_fields(review)
        left, right = case.edition_ids
        tour.step("create-edition", f"approve-{left}", data=case.intent(left, fields[left]))
        tour.save()
        refusal = tour.review("transition", "cannot-omit-right", expected=409)
        assert f"configured_pair_saved_approval_required:{right}" in str(refusal)
        refusal = tour.review(
            "create-edition", "cannot-reuse-a-player", data=case.intent(right, [fields[left][0], *fields[right][1:]]),
            expected=409,
        )
        assert "cannot double-book a player" in str(refusal)
        tour.step("create-edition", f"approve-{right}", data=case.intent(right, fields[right]))
        tour.save()
        _advance_to(tour, 0, case.play_week)
        q_slot_rows = case.play(tour, last_slot=2)
        after_q = tour.save()

    with career.serve() as tour:
        same_sporting_state(tour.view(), after_q)
        all_slots = {**q_slot_rows, **case.play(tour, first_slot=3)}
        done = tour.save()
        assert [len(rows) for rows in all_slots.values()] == [8, 8, 10, 8, 4, 2]
        assert set(done["edition_evidence"]) == set(case.edition_ids)
        for event, roster in fields.items():
            matches = {r["match_id"]: r for r in done["edition_evidence"][event]["matches"]}
            assert len(matches) == 20
            assert set(matches) == {m["match_id"] for rows in all_slots.values() for m in rows if m["edition_id"] == event}
            q = [matches[r["match_id"]] for rows in q_slot_rows.values() for r in rows if r["edition_id"] == event]
            q_winners = {r["winner_player_id"] for r in q[4:]}
            q_losers = players_in(q) - q_winners
            main = [matches[r["match_id"]] for sid, rows in all_slots.items() if sid > 2
                    for r in rows if r["edition_id"] == event]
            assert len(q_winners) == 4 and len(q_losers) == 8
            assert players_in(main) == set(roster) - q_losers
            assert all(r["rally_count"] for r in matches.values())
            tour.step("confirm-result", f"confirm-{event}", edition_id=event)
            tour.save()
        published = _advance_to(tour, 0, case.play_week + 1)
        assert _points(published).keys() == {(p, event) for event, roster in fields.items() for p in roster}

    with career.serve() as tour:
        same_sporting_state(tour.view(), published)
    audit = career.audit()
    assert audit["head"] == published["saved_head_revision_id"] and audit["steps"] == 14
    ids = [row["match_id"] for rows in all_slots.values() for row in rows]
    exact = complete_match_hashes(career, audit["head"], ids)
    assert len(exact) == 40
    assert all(len({exact[r["match_id"]]["slot_checkpoint"] for r in rows}) == 1 for rows in all_slots.values())


def _execute_first_padded_slot(career, base, *, reverse):
    with career.serve() as tour:
        opening = tour.view()
        assert opening["saved_head_revision_id"] == base["saved_head_revision_id"]
        same_sporting_state(opening, base)
        assert opening["next_slot"] == base["next_slot"]
        due = opening["next_slot"]
        scheduled = [m["match_id"] for m in due["matches"]]
        assert due["number"] == 1 and not due["conflicts"] and len(set(scheduled)) == 8

        if reverse:
            replies = []
            for index, mid in enumerate(reversed(scheduled), 1):
                reply = tour.step("next-match", f"reverse-slot-one-{index}", data={"match_id": mid})
                assert reply["match_ids"] == [mid] and reply["remaining"] == len(scheduled) - index
                replies.append(reply)
        else:
            reply = tour.step("next-slot", "batch-slot-one")
            assert set(reply["match_ids"]) == set(scheduled) and reply["remaining"] == 0
            replies = [reply]
        snapshots = {r["snapshot_fingerprint"] for r in replies}
        assert len(snapshots) == 1 and all(r["slot"] == due["number"] for r in replies)
        saved = tour.save()
        assert saved["next_slot"]["number"] == 2

    # A new process reads the authenticated Saved checkpoint and every full
    # Match record (rallies, health/source/participant data, stamina, timeline).
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == saved["saved_head_revision_id"]
        same_sporting_state(cold, saved)
    head = saved["saved_head_revision_id"]
    exact = complete_match_hashes(career, head, scheduled)
    assert exact.keys() == set(scheduled) and {r["slot_checkpoint"] for r in exact.values()} == snapshots
    return head, exact, saved["checkpoint_fingerprint"], saved["players"]


@pytest.mark.smoke
def test_same_saved_padded_pair_first_slot_is_invariant_to_batch_or_reverse_matches(tmp_path):
    case = PaddedPairCase("synthetic-padded-pair-first-slot", play_week=4)
    source = case.create(tmp_path)
    with source.serve() as tour:
        _advance_to(tour, 0, 2)
        case.approve(tour)
        base = _advance_to(tour, 0, case.play_week)
        assert all(sum(m["edition_id"] == eid for m in base["next_slot"]["matches"]) == 4 for eid in case.edition_ids)

    results = []
    for arm in ("batch", "reverse"):
        path = tmp_path / f"{arm}.sqlite"
        copy_database(source.database, path)
        results.append(_execute_first_padded_slot(NativeCareer(path, source.opening), base, reverse=arm == "reverse"))
    batch, reverse = results
    # The different administrative command histories do not imply different
    # sporting checkpoints or different records under the existing RNG policy.
    assert batch[0] != reverse[0] and batch[1:] == reverse[1:]
    with source.serve() as tour:
        unchanged = tour.view()
        assert unchanged["saved_head_revision_id"] == base["saved_head_revision_id"]
        same_sporting_state(unchanged, base)


@pytest.mark.smoke
def test_next_match_draft_only_persists_saved_slot_versions(tmp_path, monkeypatch):
    """Replacing the live slot must keep the receipts and any explicitly Saved prefix."""
    from contextlib import closing

    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
    from beta_engine.experiment_gen2 import runtime_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
    from tests.api.test_calendar_tour_flow import command

    case = PaddedPairCase("synthetic-slot-draft", population=64)
    career = case.create(tmp_path)
    with career.serve() as tour:
        _advance_to(tour, 0, 2)
        case.approve(tour)
        opening = _advance_to(tour, 0, case.play_week)
    assert len(opening["next_slot"]["matches"]) == 8

    monkeypatch.setenv("G2_L5", "1")
    monkeypatch.setenv("G2_K27", "1")
    # This runtime has no compiled writer, which the digest proof mode needs.
    monkeypatch.delenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", raising=False)
    monkeypatch.setattr(runtime_l2, "INCR", True)
    monkeypatch.setattr(runtime_l2, "SHARE", True)
    requests, replies, versions = [], [], []

    def check_staging(rt):
        replaced = set(versions[:-1])
        assert not replaced.intersection(rt.sink.pending)
        assert replaced.isdisjoint(digest for _, digest, _ in rt._digests.values())

    def play(rt, count):
        for _ in range(count):
            cmd = CalendarTourCommand.model_validate(command(
                rt.tour_view(), "next-match", name=f"individual-{len(requests)}",
            ))
            requests.append({
                "command": cmd.model_dump(mode="json"),
                "expected_preview_fingerprint": rt.preview(cmd)[0]["preview_fingerprint"],
                "explicit_confirmation": True,
            })
            if len(requests) == 2:
                # Reject a successor without losing the prior verified partial slot.
                prior = rt.cp_fp, rt.tour_fingerprint, rt.draft_link
                with monkeypatch.context() as patch:
                    patch.setenv("G2_FAULT", "draft_before_commit")
                    with pytest.raises(RuntimeError, match="draft_before_commit"):
                        rt.execute(requests[-1])
                assert (rt.cp_fp, rt.tour_fingerprint, rt.draft_link) == prior
                assert rt.windows["cp.events"].digests[-1] == versions[-1]
                assert len(rt.pending) == 1
            replies.append(rt.execute(requests[-1]))
            versions.append(rt.windows["cp.events"].digests[-1])
            check_staging(rt)

    with closing(L5Store(career.database, run_id=career.run)) as store:
        def opened():
            return closing(L5Runtime.open(store, career.run, career.source))

        with opened() as rt:
            initial_receipts = rt.receipts_total()
            play(rt, 4)
            assert len(set(versions)) == 4
            before = rt.cp_fp, rt.tour_fingerprint
        with opened() as rt:
            assert rt.recovery == {"status": "recovered", "entries": 4}
            assert (rt.cp_fp, rt.tour_fingerprint) == before
            check_staging(rt)
            with monkeypatch.context() as patch:
                patch.setenv("G2_FAULT", "save_before_commit")
                with pytest.raises(RuntimeError, match="save_before_commit"):
                    rt.save("partial")
            assert not store.has_blob(versions[-1])
            rt.save("partial")
            assert store.has_blob(versions[-1])
        with opened() as rt:
            play(rt, 4)
            assert not rt.cp.events[-1].remaining
            rt.save("complete")
        with opened() as rt:
            assert [rt.execute(request) for request in requests] == replies
            assert not rt.pending
            assert [i for i, digest in enumerate(versions, 1) if store.has_blob(digest)] == [4, 8]
            assert rt.receipts_total() == initial_receipts + 8
    assert career.audit()["head"] == "complete"
