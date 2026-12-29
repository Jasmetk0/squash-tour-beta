"""Two real W52 events. The first Draw precedes the second season's W1 notice."""
from collections import Counter
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.experiment_gen2.ordinary_template_notices import _NoticeCut, _visible_ids
from tests.api.test_gen2_ordinary_template_best_n import _play_segment
from tests.api.test_gen2_ordinary_template_full_fields import _check_awards
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, _audit_saved_evidence, _create, _inspect, _play, _request, _selection, _source, format_template,
)
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, period, timeline
from tests.api.test_gen2_ordinary_template_seasons import _advance_to_draw
from tests.api.test_gen2_ordinary_template_seed_execution import _assert_seed_binding

FIRST, SECOND = "synthetic-early", "synthetic-later"
SHAPE = (28, 24, 0, 4, 4, 8, 4, 32, 4)
BEFORE = ((44, ()), (45, (FIRST,)), (51, (FIRST,)))
AFTER = (*BEFORE, (52, (FIRST, SECOND)))


def _selection_pair():
    fmt = format_template(SHAPE, qualification_seed_policy="template-count.v2", qualification_seeds=8, revision=2)
    items = tuple(
        _selection(_source(CLOCK, SHAPE, event=eid, season=1, week=week), SHAPE, format_template=fmt)
        for eid, week in ((FIRST, 1), (SECOND, 8))
    )
    # Two narrow evidence periods. Publication W49 belongs to season 1,
    # even though its tournament is played entirely in season 2.
    ranking = timeline(period(CLOCK, 48, 48, LIVE), period(CLOCK, 55, 55, LIVE, "b"))
    return _request(*items).model_copy(update={"entry_ranking": ranking})


def _public(view):
    return {row["edition_id"] for row in view["entry_portfolio"]["edition_lists"]}


def _draw(tour, item, ranking):
    eid = item.source.edition_id
    due = tour.view()["pending_auto_entry"]
    assert (due["stage"], due["edition_id"]) == ("draw", eid)
    result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    assert result["entry"]["outcome"] == "drawn" and result["entry"]["ranking"] == ranking
    assert len(result["draw"]["main"]["bye_slot_indexes"]) == 4
    saved = tour.save()
    row, = [r for r in saved["state"]["editions"] if r["edition"]["edition_id"] == eid]
    _assert_seed_binding(item, row["canonical_binding"], result["draw"])
    return saved, row["canonical_binding"]


def _play_open(tour, item, binding):
    eid, schedule = item.source.edition_id, item.source.schedule
    q = _play(tour, schedule.qualification)
    tour.step("transition", "main-" + eid)
    tour.save()
    main = _play(tour, schedule.main)
    tour.step("confirm-result", "confirm-" + eid, edition_id=eid)
    tour.save()
    tour.step("transition", "publish-" + eid)
    view = tour.save()
    evidence = view["edition_evidence"][eid]
    matches, results = evidence["matches"], evidence["results"]
    assert len(matches) == 39 and len(results) == 40
    assert {mid for group in q + main for mid in group} == {m["match_id"] for m in matches}
    _check_awards(binding, q, main, matches, results)
    assert all(m["rally_count"] > 0 for m in matches)
    return view


def _recover(career, request, drawn, published, bindings):
    branch = "opening-recovery"
    career.fork(branch=branch, revision="opening-recovery-root")
    with career.serve(branch=branch) as tour:
        tour.restore(drawn["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        previous = tour.view()
        assert previous["tour_fingerprint"] == drawn["tour_fingerprint"]
        assert _public(previous) == {FIRST}
    _audit_saved_evidence(career, branch, {
        "selection": request.model_dump_json(), "revision": previous["saved_head_revision_id"],
        "bindings": [], "matches": {}, "notice_cuts": BEFORE,
    })
    with career.serve(branch=branch) as tour:
        tour.restore(published["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        restored = tour.view()
        assert restored["tour_fingerprint"] == published["tour_fingerprint"]
        assert restored["edition_evidence"] == published["edition_evidence"]
    for pointer, view in ((career.source, published), (branch, restored)):
        assert career.audit(branch=pointer)["head"] == view["saved_head_revision_id"]
        _inspect(career, pointer, request, view, *bindings, notice_cuts=AFTER)


@pytest.mark.smoke
def test_w52_prior_season_draw_and_opening_world_event(tmp_path):
    request = _selection_pair()
    first, second = request.editions
    career = _create(tmp_path, request, players=96)
    before = _play_segment(career, request, 1, 52, career.root)
    assert not before["matches"] and before["prior_season_main_applications"][FIRST]["48"] > 0
    references = before["prior_season_refs"][FIRST]
    assert set(references) == {"49", "50"} and len(set(references.values())) == 1
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == before["saved_head_revision_id"]
        assert _public(tour.view()) == {FIRST}
        drawn, early = _draw(tour, first, references["49"])
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == drawn["saved_head_revision_id"]
        tour.step("season-transition", "open-second-season")
        assert _public(tour.view()) == {FIRST}
        start = tour.save()
        event = start["state"]["transitions"][-1]["public_event"]
        assert event["kind"] == "season_transition_completed"
        assert event["announced_edition_ids"] == [SECOND]
        assert _public(start) == {FIRST, SECOND}
        print("W52 S1W49 ranking, S1W52 Draw and S2W1 public announcement verified", flush=True)
        middle = _play_open(tour, first, early)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        ranking = _advance_to_draw(tour, 55, 59, SECOND, 53)
        assert ranking != references["49"]
        _, later = _draw(tour, second, ranking)
        tour.step("transition", "second-open-q")
        tour.save()
        final = _play_open(tour, second, later)
    points = Counter()
    for eid in (FIRST, SECOND):
        for row in final["edition_evidence"][eid]["results"]:
            points[row["player_id"]] += row["main_points"] + row["qualification_points"]
    active = {r["player_id"] for r in final["players"] if r["status"] != "retired"}
    official = final["state"]["rankings"][-1]
    assert official["week"] == {"season_index": 1, "week": 10}
    assert {r["player_id"]: r["points"] for r in official["rows"] if r["points"]} == {
        pid: value for pid, value in points.items() if pid in active
    }
    rallies = sum(m["rally_count"] for eid in (FIRST, SECOND) for m in final["edition_evidence"][eid]["matches"])
    print(f"W52 M28/Q16 x2 seeds=8 matches=78 rallies={rallies} publication=S2W10", flush=True)
    _recover(career, request, drawn, final, (early, later))
    print("W52 notice boundary cold=3 replay=2 restore=2 fork=1", flush=True)


@pytest.mark.pr_critical
@pytest.mark.parametrize("failure", [
    "partial", "duplicate", "wrong_week", "wrong_kind", "ranking", "absent", "boolean_week", "float_season",
])
def test_opening_batch_rejects_bad_history_even_after_archiving(failure):
    previous, first = (entry_position(CLOCK, n) for n in (51, 52))
    event = {
        "announced_edition_ids": [FIRST, SECOND], "week": first.model_dump(mode="json"),
        "kind": "season_transition_completed", "source_command_id": "open", "ranking_fingerprint": "actual",
    }
    transition = SimpleNamespace(
        completed_week=previous, target_week=first, command_id="open", ranking_fingerprint="actual", public_event=event,
    )
    rankings = {52: SimpleNamespace(week=first, fingerprint="actual")}
    weeks = {SECOND: first, FIRST: first}
    records = [transition]
    assert _visible_ids(weeks, records, rankings, _NoticeCut(first, previous)) == ()
    assert _visible_ids(weeks, records, rankings, _NoticeCut(first, first)) == (FIRST, SECOND)
    if failure == "partial":
        event["announced_edition_ids"] = [FIRST]
    elif failure == "duplicate":
        records.append(transition)
    elif failure == "wrong_week":
        transition.target_week = previous
    elif failure == "wrong_kind":
        event["kind"] = "week_transition_completed"
    elif failure == "ranking":
        rankings[52].fingerprint = "different"
    elif failure == "boolean_week":
        event["week"]["week"] = True
    elif failure == "float_season":
        event["week"]["season_index"] = 1.0
    else:
        records.clear()
    with pytest.raises(ValueError, match="announcement"):
        _visible_ids(weeks, records, rankings, _NoticeCut(first, first))


@pytest.mark.pr_critical
@pytest.mark.parametrize("change", ["pending", "saved", "journal", "other_pointer"])
def test_notice_read_rechecks_saved_position_before_return(tmp_path, monkeypatch, change):
    from contextlib import closing
    import sqlite3

    from beta_engine.experiment_gen2 import ordinary_template_notices as notices

    week = entry_position(CLOCK, 1)
    signed = SimpleNamespace(week=week, transitions=())
    path = tmp_path / "notice.sqlite"
    with closing(sqlite3.connect(path, isolation_level=None)) as reader, closing(
        sqlite3.connect(path, isolation_level=None)
    ) as writer:
        reader.execute("CREATE TABLE l5_drafts(branch_id TEXT)")
        runtime = SimpleNamespace(
            signed=signed, state=signed, clock=CLOCK, pointer_id="fork", branch_id="owner",
            head_id="revision", head_root="root", pending=[], sink=SimpleNamespace(pending={}),
            store=SimpleNamespace(db=reader, assert_same_file=lambda: None),
            _check_head=lambda: None, _replay=False, _replaying_draft=False,
        )

        def load_records(*args):
            if change == "pending":
                runtime.pending.append("draft")
            elif change == "saved":
                runtime.head_id = "next"
            else:
                pointer = "fork" if change == "journal" else "owner"
                writer.execute("INSERT INTO l5_drafts VALUES (?)", (pointer,))
            return ()

        monkeypatch.setattr(notices, "_notice_weeks", lambda *args: {})
        monkeypatch.setattr(notices, "_records", load_records)
        request = SimpleNamespace(editions=())
        if change == "other_pointer":
            assert notices.saved_template_announcements(runtime, request, as_of=week) == ()
        else:
            with pytest.raises(ValueError, match="TEMPLATE_NOTICE_"):
                notices.saved_template_announcements(runtime, request, as_of=week)
