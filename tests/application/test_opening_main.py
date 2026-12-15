"""Cross the first live publication without relaxing historical validation."""

from types import SimpleNamespace

import pytest

from beta_engine.application.fax_opening_history import (
    CALENDAR, ELEVEN_NOTICE, EIGHT_MAIN, HISTORY, OPENING_MAIN,
    archived_main_binding, reviewed_plan,
)
from beta_engine.application.fax_opening_main_review import (
    _verified_main_submissions,
    exact_entry_publication,
)
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import ranking_week
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming, resolve_entry_timing
from beta_engine.domain.tournaments.opening_main import AnnouncedOpeningMain, OpeningMainTiming
from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT, PublicAnnouncement

pytestmark = pytest.mark.pr_critical
CLOCK = RunCalendar.fax_default()


def at(ordinal):
    return entry_position(CLOCK, ordinal)


def timing():
    return OpeningMainTiming(announcement=at(-2), main_open=at(-1), draw=at(5))


def test_week_one_publication_does_not_invent_week_zero():
    source = timing()
    dates = source.resolve(at(6))
    assert dates["main_close"] == dates["ranking_publication_week"] == at(0)
    assert dates["default_ranking_completed_week"] == at(-1)
    assert dates["qualification_open"] == dates["qualification_close"] == at(1)
    old = PrestartEntryTiming(
        schema_version="prestart_entry_timing.v1",
        announcement=at(-2), main_open=at(-1), draw=at(5),
    )
    with pytest.raises(ValueError, match="prestart publication"):
        resolve_entry_timing(old, at(6))
    assert reviewed_plan(dict(EIGHT_MAIN)) == EIGHT_MAIN
    with pytest.raises(ValueError, match="Unreviewed"):
        reviewed_plan(dict(ELEVEN_NOTICE, archived_main=[]))


def test_only_notice_for_third_edition_before_w1():
    source = OpeningMainTiming(announcement=at(-1), main_open=at(0), draw=at(6))
    dates = source.resolve(at(7))
    assert dates["default_ranking_completed_week"] == at(0)
    assert dates["ranking_publication_week"] == at(1)
    assert dates["qualification_close"] == at(2)


@pytest.mark.parametrize("changes", [
    {"announcement": at(-1)}, {"announcement": at(-3), "main_open": at(-2)},
    {"draw": at(1)}, {"draw": at(6)},
    {"draw": entry_position(RunCalendar.fax_default(start_year=2001), 5)},
])
def test_invalid_boundaries(changes):
    with pytest.raises(ValueError):
        timing().model_copy(update=changes).resolve(at(6))


def test_archived_notice_does_not_project_a_live_ranking():
    t = timing()
    notice = PublicAnnouncement(
        schema_version=ANNOUNCEMENT, run_id="r", branch_id="b", record_id="n",
        event_id="e", edition_version="1" * 64, effective=at(-2),
        provenance="test", source_fingerprint="2" * 64,
        timing_fingerprint=canonical_hash(t.model_dump(mode="json")),
    )
    source = AnnouncedOpeningMain(timing=t, announcement=notice)
    args = dict(run_id="r", branch_id="b", event_id="e", version="1" * 64, play=at(6))
    assert source.verify(**args) == source
    assert source.public_at(at(-3), play=at(6)) is None
    assert source.public_at(at(-2), play=at(6))["window"] == "not_open"
    assert source.public_at(at(-1), play=at(6)) == {
        "event_id": "e", "window": "main", "ranking": None
    }
    with pytest.raises(ValueError, match="historical dates"):
        source.public_at(at(0), play=at(6))
    for changes in ({"branch_id": "c"}, {"event_id": "other"}, {"version": "2" * 64}):
        with pytest.raises(ValueError, match="Opening notice"):
            source.verify(**{**args, **changes})


def snapshot(ordinal):
    return SimpleNamespace(
        week=ranking_week(at(ordinal)), run_id="r", branch_id="b",
        run_calendar=CLOCK.to_metadata(),
    )


@pytest.mark.parametrize("case", ["missing", "ambiguous", "foreign", "calendar", "future", "historical"])
def test_only_exact_owned_publication_including_after_w2(case):
    one, two = snapshot(0), snapshot(1)
    tour = SimpleNamespace(week=at(1), rankings=(one, two), run_id="r", branch_id="b")
    assert exact_entry_publication(tour, at(0)) is one
    position = at(0)
    if case == "missing":
        tour.rankings = (two,)
    elif case == "ambiguous":
        tour.rankings = (one, one, two)
    elif case == "foreign":
        one.branch_id = "other"
    elif case == "calendar":
        one.run_calendar = RunCalendar.fax_default(start_year=2001).to_metadata()
    elif case == "future":
        tour.week = at(0)
        position = at(1)
    else:
        position = at(-1)
    with pytest.raises(ValueError):
        exact_entry_publication(tour, position)


def test_imported_history_cannot_bypass_the_approved_opening_and_policy():
    packages = SimpleNamespace(package_versions=[
        SimpleNamespace(package_id=HISTORY, provenance={"following": ELEVEN_NOTICE})
    ])
    event = SimpleNamespace(source_package_id=CALENDAR, source_entity_id=OPENING_MAIN[0])
    life = SimpleNamespace(policy=SimpleNamespace(policy_id="other", requires_turn_pro=True))
    with pytest.raises(ValueError, match="reviewed FAX lifecycle"):
        archived_main_binding(packages, event, at(6), life)
    life.policy.policy_id = "fax-opening-native.v1"
    with pytest.raises(ValueError, match="approved FAX Calendar"):
        archived_main_binding(packages, event, at(6), life)


@pytest.mark.parametrize("changed", [{"event_id": OPENING_MAIN[1]}, {"player_id": "foreign"},
                                     {"nr_tie_break_token": "changed"}])
def test_same_application_id_does_not_authorize_another_submission(changed):
    row = SimpleNamespace(application_id="a", player_id="p", event_id=OPENING_MAIN[0],
                          nr_tie_break_token="original", entry_window="main")
    batch = SimpleNamespace(submissions=(row,))
    slot = SimpleNamespace(to_validated_entry_slot=lambda: SimpleNamespace(
        to_submission_batch=lambda: batch
    ))
    assert _verified_main_submissions(slot, [row]) == [row]
    with pytest.raises(ValueError, match="original simultaneous"):
        _verified_main_submissions(slot, [SimpleNamespace(**{**vars(row), **changed})])


@pytest.mark.parametrize("change", ["order", "command", "publication", "authority", "week"])
def test_w2_restores_distinct_w1_authorities_and_detects_replacement(change):
    from beta_engine.application.fax_opening_week import restore_main_cuts
    from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority

    shared = dict(
        run_id="r", branch_id="b", run_calendar=CLOCK.to_metadata(),
        policy=OfficialRankingPolicy(policy_id="test", best_n=15), rows=(),
    )
    first = CalendarOfficialRankingSnapshot(**shared, week=ranking_week(at(0)), input_fingerprint="a" * 64)
    second = CalendarOfficialRankingSnapshot(**shared, week=ranking_week(at(1)), input_fingerprint="b" * 64,
                                             previous_fingerprint=first.fingerprint)
    rows = []
    for eid in OPENING_MAIN[:2]:
        auth = TournamentRankingSnapshotAuthority(
            schema_version="tournament_ranking_snapshot_authority.v2",
            run_id="r", branch_id="b", event_id=eid, ranking_week=at(0),
            ranking_snapshot=first, adopted_by_command_id="opening",
        )
        rows.append(dict(
            event_id=eid, adopted_by_command_id="opening", ranking_fingerprint=first.fingerprint,
            ranking_authority_fingerprint=auth.fingerprint, ranking_publication_week=at(0).model_dump(mode="json"),
        ))
    receipt = SimpleNamespace(command_id="opening", result={"entry": {"main_closures": rows}})
    signed = SimpleNamespace(run_id="r", branch_id="b", week=at(1), receipts=(receipt,), rankings=(first, second))
    a, b = restore_main_cuts(signed).values()
    assert a.fingerprint != b.fingerprint
    assert a.ranking_snapshot == b.ranking_snapshot == first
    if change == "order":
        rows.reverse()
    elif change == "command":
        receipt.command_id = "other"
    elif change == "publication":
        rows[1]["ranking_fingerprint"] = second.fingerprint
    elif change == "authority":
        rows[1]["ranking_authority_fingerprint"] = a.fingerprint
    else:
        rows[1]["ranking_publication_week"] = at(1).model_dump(mode="json")
    with pytest.raises(ValueError):
        restore_main_cuts(signed)


def live_notice(nation, announcement, play):
    return {"host_country": nation, "week": at(announcement).model_dump(mode="json"),
            "play_week": at(play).model_dump(mode="json")}


def second_week_tour():
    host = live_notice("GBR", -1, 1)
    first = dict(live_notice("CZE", 0, 3), kind="opening_edition_announced",
                 announced_edition_ids=["012"], name="First", category="PLATINUM",
                 main_open=at(1).model_dump(mode="json"))
    opening = {"schema_version": "fax_opening_week.v1", "week": first["week"],
               "preannounced_hosts": [host], "opening_public_event": first}
    current = {"schema_version": "fax_second_week.v1", "week": at(1).model_dump(mode="json"),
               "prior_notices": [host, first], "announcements": [live_notice("USA", 1, 4)]}
    def receipt(scope, entry):
        cmd = {"action": "resolve-live-entry", "command_id": scope, "data": {"scope": scope}}
        return SimpleNamespace(command_id=scope, request={"command": cmd, "explicit_confirmation": True},
                               result={"action": cmd["action"], "command_id": scope, "entry": entry})

    return SimpleNamespace(
        editions=(), opening_finals_race=object(), week=at(1),
        receipts=(receipt("fax-opening-week.v1", opening), receipt("fax-second-week.v1", current)),
    )


def test_closed_w1_does_not_change_home_opportunities_for_w3():
    from beta_engine.domain.tournaments.calendar_tour import turn_pro_home_opportunities

    countries = {n: n for n in ("GBR", "CZE", "USA", "FRA")}
    tour = second_week_tour()
    assert turn_pro_home_opportunities(tour, at(1), countries) == {"GBR": True, "CZE": True}
    active = turn_pro_home_opportunities(tour, at(2), countries)
    assert active == {"CZE": True, "USA": True}
    tour.receipts = tour.receipts[1:]
    assert turn_pro_home_opportunities(tour, at(2), countries) == active


@pytest.mark.parametrize("change", ["action", "scope", "publication", "duplicate"])
def test_w2_bulletin_requires_an_unambiguous_original_command(change):
    from beta_engine.domain.tournaments.opening_main import public_opening_notices

    tour = second_week_tour()
    receipt = tour.receipts[-1]
    if change == "action":
        receipt.result["action"] = "next-slot"
    elif change == "scope":
        receipt.request["command"]["data"]["scope"] = "fax-opening-week.v1"
    elif change == "publication":
        receipt.result["entry"]["week"] = at(2).model_dump(mode="json")
    else:
        tour.receipts += (receipt,)
    with pytest.raises(ValueError):
        public_opening_notices(tour, at(2))


def test_unconfirmed_w2_slot_cannot_authorise_a_saved_draw():
    from beta_engine.experiment_gen2.saved_draw import pending_entry, has_saved_draw_sources

    tour = second_week_tour()
    runtime = SimpleNamespace(
        state=tour, pending=True, summary={"facts": {}},
        signed=SimpleNamespace(week=at(1), receipts=tour.receipts[:1]),
    )
    assert not has_saved_draw_sources(runtime)
    with pytest.raises(ValueError, match="Save the W2"):
        pending_entry(runtime)
    runtime.pending = False
    runtime.signed = tour
    assert has_saved_draw_sources(runtime)
    assert pending_entry(runtime) == {}


def regular_state():
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
    from beta_engine.domain.tournaments.opening_main import REGULAR_SCOPE, regular_command

    now = at(2)
    command = {"command_id": regular_command(now), "action": "resolve-live-entry", "data": dict(REGULAR_SCOPE)}
    entry = {
        "schema_version": "fax_regular_week.v1", "week": now.model_dump(mode="json"),
        "prior_notices": [live_notice("USA", 1, 4), live_notice("GBR", -2, 2)],
        "announcements": [live_notice("FRA", 2, 10)], "draws": ["event-5", "event-6"],
    }
    receipt = CalendarTourReceipt(
        command_id=command["command_id"], request={"command": command, "explicit_confirmation": True},
        result={"command_id": command["command_id"], "action": command["action"], "entry": entry},
    )
    return SimpleNamespace(receipts=(receipt,), editions=(), opening_finals_race=object(), week=now)


def test_closed_receipts_keep_active_public_home_opportunities():
    from beta_engine.domain.tournaments.calendar_tour import turn_pro_home_opportunities

    countries = {n: n for n in ("GBR", "CZE", "USA", "FRA")}
    state = regular_state()
    kept = turn_pro_home_opportunities(state, at(3), countries)
    assert kept == {"USA": True, "FRA": True}
    assert turn_pro_home_opportunities(state, at(2), countries) == {}
    first_two = second_week_tour().receipts
    for i, receipt in enumerate(first_two):
        receipt.command_id = f"prior-{i}"
    state.receipts = (*first_two, *state.receipts)
    assert turn_pro_home_opportunities(state, at(3), countries) == kept


@pytest.mark.parametrize("change", ["action", "week", "id", "duplicate", "scope"])
def test_regular_receipt_rejects_altered_or_ambiguous_evidence(change):
    from beta_engine.domain.tournaments.opening_main import regular_receipt

    state = regular_state()
    row, = state.receipts
    if change == "action":
        row.result["action"] = "next-slot"
    elif change == "week":
        row.result["entry"]["week"] = at(3).model_dump(mode="json")
    elif change == "id":
        row.request["command"]["command_id"] = "other"
    elif change == "duplicate":
        state.receipts += (row,)
    else:
        row.request["command"]["data"]["players"] = []
    with pytest.raises(ValueError):
        regular_receipt(state, state.week)


def test_signed_draws_cannot_be_substituted_by_a_working_draft():
    from beta_engine.experiment_gen2.saved_draw import require_signed_draws, required_draws

    def edition(eid):
        return SimpleNamespace(canonical_binding=object(), edition=SimpleNamespace(edition_id=eid))

    state, signed = regular_state(), regular_state()
    state.editions = (edition("event-5"), edition("event-6"))
    signed.editions = state.editions[:1]
    runtime = SimpleNamespace(state=state, signed=signed)
    assert required_draws(runtime) == ("event-6",)
    with pytest.raises(ValueError, match="event-6"):
        require_signed_draws(runtime)
    signed.editions = state.editions
    require_signed_draws(runtime)


@pytest.mark.parametrize("week", [7, 9, 24])
def test_mixed_announcement_never_changes_original_edition_or_cut(week):
    from beta_engine.domain.tournaments.fax_live_qualification import LiveFaxQualification

    event = SimpleNamespace(event_id="edition", start_season_week=week, model_dump=lambda **kw: {"n": 123})
    inputs = SimpleNamespace(event_id="edition", entry_field_fingerprint="e"*64,
                             tournament_ranking_authority_fingerprint="a"*64, ranking_snapshot_fingerprint="b"*64)
    source = SimpleNamespace(source_event=event, draw_input=inputs, run_package_state_fingerprint="f"*64)
    proof = LiveFaxQualification(
        announcement=at(week - 9), opening=at(week - 8), closing=at(week - 7), qualification=at(week - 6),
        draw=at(week - 2), play=at(week - 1), notice_fingerprint="c"*64, qualification_receipt="d"*64,
        field_fingerprint="e"*64, authority_fingerprint="a"*64, official_fingerprint="b"*64,
        event_fingerprint=canonical_hash({"n": 123}), package_fingerprint="f"*64,
    )
    assert proof.verify(source) == proof.announcement
    for name in ("closing", "qualification", "announcement", "draw"):
        with pytest.raises(ValueError):
            proof.model_copy(update={name: at(week - 1)}).verify(source)
    for name in ("field_fingerprint", "authority_fingerprint", "official_fingerprint",
                 "package_fingerprint", "event_fingerprint"):
        with pytest.raises(ValueError):
            proof.model_copy(update={name: "0" * 64}).verify(source)
