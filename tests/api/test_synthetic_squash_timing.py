"""Cross-clock Entry timing, stored Calendar projection and native Tour diagnostics."""

from dataclasses import replace

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming, entry_window_at,
)
from tests.api.test_calendar_tour_flow import command, inspect, tour_url
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_edition_entry_timing_api import reviewed
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.api.test_synthetic_squash_calendar import FAX, OFFSET, _basis, _foreign
from tests.support.synthetic_squash_calendar import Dates, target_clock
from tests.support.synthetic_squash_packages import CLOCK
from tests.support.synthetic_squash_season import (
    BRANCH, apply_package, get, historical_packages, history_rows, post, prepare_players,
    saved_packages, start_tour, transition,
)
from tests.support.synthetic_squash_timing import (
    Decision, EntrySource, confirm_windows, entry_url, position, read_windows, resolve_plan,
    review_windows,
)
from tests.support.synthetic_squash_transfer import recover_leaf
from tests.support.synthetic_squash_updates import EARLY


def _timing(clock, opening, **extra):
    return EditionEntryTiming(main_open=position(clock, opening), **extra)


def _source():
    return EntrySource(
        calendar=_foreign(FAX, 58, announcement_week=51),
        timing=_timing(FAX, 52),
    )


def _decision(clock=OFFSET):
    return Decision(Dates(0, 3, 8), _timing(clock, 4))


def _open(server, clock):
    return apply_package(server, _basis(), calendar=clock)


def _weeks(resolved):
    keys = ("announcement", "main_open", "main_close", "qualification_open",
            "qualification_close", "final_commitment", "play")
    return [resolved[key]["week"] for key in keys]


def _check_boundaries(report):
    assert _weeks(report["source"]) == [51, 52, 53, 54, 54, 54, 58]
    assert _weeks(report["target"]) == [3, 4, 5, 6, 6, 6, 8]
    for side, completed, publication in (("source", 52, 53), ("target", 4, 5)):
        assert report[side]["default_ranking_completed_week"]["week"] == completed
        assert report[side]["ranking_publication_week"]["week"] == publication


def _store(server, source, decision):
    report = review_windows(server, source, decision)
    _check_boundaries(report.impact)
    assert len(report.preview["additions"]) == 3
    head, state = confirm_windows(server, source, decision, report.fingerprint)
    event, stored = read_windows(state)
    assert stored == decision.timing
    assert event.start_season_week == decision.dates.week
    assert event.event_id == EARLY.key
    return head, state


@pytest.mark.pr_critical
def test_previous_two_date_choice_cannot_fit_the_entry_windows(tmp_path):
    path = tmp_path / "too-short.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        head = _open(server, CLOCK)
        before = _dump(path)
        # The main-only W4 fixture has no room for an opening after W3 announcement.
        old = Decision(Dates(0, 3, 4), _timing(CLOCK, 4))
        with pytest.raises(ValueError, match="finish before"):
            review_windows(server, _source(), old)
        assert _dump(path) == before
        assert len(history_rows(server, head)) == 2


@pytest.mark.pr_critical
def test_invalid_or_mixed_window_inputs_never_stage_either_child(tmp_path):
    path = tmp_path / "rejected.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        _open(server, OFFSET)
        before = _dump(path)
        source = _source()
        bad_source = source.model_copy(update={"timing": _timing(FAX, 51)})
        with pytest.raises(ValueError, match="before Main"):
            review_windows(server, bad_source, _decision())
        _reject_windows(server, source)
        assert _dump(path) == before


def _reject_windows(server, source):
    invalid = (
        (_timing(OFFSET, 3), "before Main"),
        (_timing(OFFSET, 4, qualification_duration_weeks=3), "finish before"),
        (_timing(OFFSET, 4, final_commitment=position(OFFSET, 8)), "Final Commitment"),
        (_timing(OFFSET, 4, ranking_publication_override=position(OFFSET, 8)), "override"),
        (_timing(OFFSET, 4, final_commitment=position(CLOCK, 6)), "Run calendar"),
        (_timing(FAX, 4), "Run calendar"),
    )
    for timing, message in invalid:
        with pytest.raises(ValueError, match=message):
            review_windows(server, source, replace(_decision(), timing=timing))


@pytest.mark.pr_critical
def test_timing_review_covers_source_and_target_independently(tmp_path):
    path = tmp_path / "drift.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        _open(server, OFFSET)
        source = _source()
        decision = _decision()
        before = _dump(path)
        proof = review_windows(server, source, decision).fingerprint
        changed = source.model_copy(update={"timing": _timing(FAX, 53)})
        with pytest.raises(ValueError, match="review is stale"):
            confirm_windows(server, changed, decision, proof)
        for option in (_timing(OFFSET, 5), _timing(OFFSET, 4, qualification_duration_weeks=2),
                       _timing(OFFSET, 4, final_commitment=position(OFFSET, 7))):
            with pytest.raises(ValueError, match="review is stale"):
                confirm_windows(server, source, replace(decision, timing=option), proof)
        assert _dump(path) == before


@pytest.mark.pr_critical
def test_single_year_saved_calendar_is_refused_by_entry_timing_service(tmp_path):
    path = tmp_path / "year.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        _open(server, CLOCK)
        head, _ = _store(server, _source(), _decision(CLOCK))
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        event, timing = read_windows(saved_packages(server, head))
        assert event.season == CLOCK.label(0) == "2020"
        url = entry_url(server)
        before = _dump(path)
        status, response = _request("GET", url)
        assert status == 409, response
        blocked = post(url + "/preview", {"timing": timing.model_dump(mode="json")}, 409)
        assert response["detail"] == blocked["detail"]
        assert "explicit year/year season" in blocked["detail"]
        assert _dump(path) == before
        print("SAMPLE_SINGLE_YEAR", status, blocked["detail"], flush=True)


def _check_unbound(preview):
    assert preview["preflight_status"] == "unsupported_execution"
    assert preview["can_confirm_configuration"] and not preview["timing_and_ranking_ready"]
    assert preview["ranking_authority_fingerprint"] is None
    assert preview["ranking_snapshot_fingerprint"] is None
    assert not preview["ranking_will_be_bound"]
    assert preview["resolved"]["ranking_publication_week"]["week"] == 5
    assert preview["resolved"]["default_ranking_completed_week"]["week"] == 4


def _stage_review(server, path, original):
    url = entry_url(server)
    config = original.model_dump(mode="json")
    before = _dump(path)
    preview, request = reviewed(server, url, config)
    _check_unbound(preview)
    assert preview["before"] == config
    altered = {**request, "timing": {**config, "qualification_duration_weeks": 2}}
    assert "changed since review" in post(url + "/confirm", altered, 409)["detail"]
    assert _dump(path) == before
    staged = post(url + "/confirm", request, 200)
    assert staged["ranking_authority_fingerprint"] is None
    assert get(server.base_url + BRANCH + "/saved-revisions")["saved_head_revision_id"] == preview["saved_head_revision_id"]
    receipt = post(server.base_url + BRANCH + "/working-draft/save", {
        "expected_draft_version": staged["draft_version"],
    })
    return receipt["saved_revision"]["revision_id"], request


@pytest.mark.pr_critical
def test_production_entry_review_save_reopen_and_lost_receipt_retry(tmp_path):
    path = tmp_path / "entry.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        initial = _open(server, OFFSET)
        imported, state = _store(server, _source(), _decision())
        original, timing = read_windows(state)
        assert (original.season, original.calendar_year, original.year_week) == ("2020/2021", 2020, 42)
        saved, request = _stage_review(server, path, timing)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        _check_unbound(get(entry_url(server)))
        event, reopened = read_windows(saved_packages(server, saved))
        assert timing == reopened
        assert event.event_level_overrides["entry_timing_review"]["command_id"] == request["command_id"]
        assert historical_packages(server, imported) == state
        assert [r["revision_id"] for r in history_rows(server, saved)] == ["r0", initial, imported, saved]
        before = _dump(path)
        assert post(entry_url(server) + "/confirm", request, 200)["already_applied"]
        assert _dump(path) == before
        print("SAMPLE_ENTRY_SAVED", saved, "publication=W5", "binding=unsupported", flush=True)


@pytest.mark.pr_critical
def test_reverse_transfer_retains_explicit_qualification_length_and_commitment(tmp_path):
    path = tmp_path / "reverse-entries.sqlite"
    src = EntrySource(calendar=_foreign(CLOCK, 8, announcement_week=3), timing=_timing(CLOCK, 4))
    timing = _timing(FAX, 52, qualification_duration_weeks=2, final_commitment=position(FAX, 56))
    decision = Decision(Dates(0, 51, 58), timing)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        _open(server, FAX)
        review = review_windows(server, src, decision)
        assert _weeks(review.impact["target"]) == [51, 52, 53, 54, 55, 56, 58]
        head, _ = confirm_windows(server, src, decision, review.fingerprint)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        event, stored = read_windows(saved_packages(server, head))
        assert event.calendar_year == 2021 and event.year_week == 33
        assert stored == timing
        live = get(entry_url(server))
        assert live["resolved"]["qualification_close"]["week"] == 55
        assert live["resolved"]["final_commitment"]["week"] == 56
        assert live["ranking_authority_fingerprint"] is None


def _entry_schedule(server, view):
    state = saved_packages(server, view["saved_head_revision_id"])
    plan = recover_leaf(state, EARLY.package, 1)
    event, timing = read_windows(state)
    edition, = view["state"]["editions"]
    assert event.event_id == edition["edition"]["edition_id"]
    assert event.start_season_week == edition["edition"]["week"]["week"]
    assert not edition["submissions"]
    return resolve_plan(plan, timing)


def _probe(server, path, view, player):
    week = view["state"]["week"]["week"]
    resolved = _entry_schedule(server, view)
    window = entry_window_at(resolved, position(target_clock(server), week))
    request = command(
        view, "submit", name=f"timing-probe-w{week}", edition_id=EARLY.key,
        data={"player_ids": [player]},
    )
    before = _dump(path)
    status, data = _request("POST", tour_url(server) + "/preview", request)
    assert _dump(path) == before
    if status == 409:
        assert "outside its scheduled current week" in data["detail"]["message"], data
    else:
        assert status == 200 and data["preview_fingerprint"], data
    print("SAMPLE_ENTRY_PREVIEW", week, window, status, flush=True)
    return window, status


def _through_publication(server, path, head):
    view = start_tour(server, prepare_players(server, head), plans=(EARLY,))
    player = view["players"][0]["player_id"]
    view = transition(server, view, 0, 3)
    assert view["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == [EARLY.key]
    trace = []
    for week in (4, 5):
        view = transition(server, view, 0, week)
        trace.append(_probe(server, path, view, player))
    snapshot = view["state"]["rankings"][-1]
    assert snapshot["week"]["week"] == 5
    _check_unbound(get(entry_url(server)))
    return player, trace, canonical_hash(snapshot)


def _from_qualification(server, path, checkpoint):
    player, trace, published = checkpoint
    view = inspect(server)
    assert view["saved"] and view["state"]["week"]["week"] == 5
    assert canonical_hash(view["state"]["rankings"][-1]) == published
    for week in (6, 7, 8):
        view = transition(server, view, 0, week)
        trace.append(_probe(server, path, view, player))
    stored, = (r for r in view["state"]["rankings"] if r["week"]["week"] == 5)
    assert canonical_hash(stored) == published
    _check_unbound(get(entry_url(server)))
    assert trace == [
        ("main", 409), ("main", 409), ("qualification", 409),
        ("all_entries_closed", 409), ("all_entries_closed", 200),
    ]
    return view["tour_fingerprint"]


@pytest.mark.smoke
@pytest.mark.long_season
def test_saved_entry_windows_against_real_native_submit_previews(tmp_path):
    """Characterize the implementation gap. Never execute an out-of-window entry."""
    path = tmp_path / "native.sqlite"
    file = tmp_path / "entry-input.json"
    file.write_text(_source().model_dump_json(), encoding="utf-8")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        _open(server, OFFSET)
        source = EntrySource.model_validate_json(file.read_bytes())
        head, imported = _store(server, source, _decision())
    file.unlink()
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        assert saved_packages(server, head) == imported
        checkpoint = _through_publication(server, path, head)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        final = _from_qualification(server, path, checkpoint)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        reopened = inspect(server)
        assert reopened["saved"] and reopened["tour_fingerprint"] == final
        assert _entry_schedule(server, reopened)["ranking_publication_week"].week == 5
        assert historical_packages(server, head) == imported
        print("SAMPLE_WINDOWS_GAP", final, checkpoint[2], flush=True)
