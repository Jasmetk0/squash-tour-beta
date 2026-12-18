"""Approved S2 variant. Real SQLite Package flow and bounded, controlled sport inputs."""

from collections import Counter
import json
from pathlib import Path
from types import SimpleNamespace as Record

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_opening_draw import draw_from_field
from beta_engine.application.native_entry_validation import validate_native_decisions
from beta_engine.application.fax_reference_entry_schedule import operations_due
from beta_engine.application.fax_second_season import SecondSeasonFinals, prepare_second_season
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_KEY, FaxReferenceFinalsPlan
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.entries import EntryTarget
from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration, WorldTourFinalsRacePlayer, WorldTourFinalsRaceResult,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingResult, CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy, RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt, CalendarTourTransition
from beta_engine.domain.tournaments.opening_main import REGULAR_SCOPE, regular_command
from beta_engine.domain.tournaments.run_entry_decision_slot import EntryDecisionEvidence
from beta_engine.experiment_gen2 import fax_finals_notice, fax_regular_entry as entry
from beta_engine.experiment_gen2.fax_finals_draw import capture
from beta_engine.experiment_gen2.fax_finals_draw_models import stage_draw_models
from beta_engine.experiment_gen2.fax_regular_draw import _notice, _qualified
from beta_engine.experiment_gen2.fax_second_preview import boundary_work, race_preview, reviewed_calendar
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.api.fax_reference_points import FAX_2000_QUALIFICATION_V1
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source
from tests.application.test_run_package_snapshot import apply, empty, ids, repo
from tests.support.fax_reference import fax_finals_plan

pytestmark = pytest.mark.pr_critical
CLOCK = RunCalendar.fax_default()
S1 = "FAX-ACCEPT-WT-"
S2 = "FAX-ACCEPT-2001-WT-"
SCOPE = {"run_id": "run", "branch_id": "a"}


def at(season, week):
    return entry_position(CLOCK, CLOCK.ordinal(season, week))


def inputs(path):
    source = _source(path)
    registry = source.calendar_validation_service.category_points_service
    original = registry.initialize("2000/2001")
    for row in original.categories:
        if row.category in FAX_2000_QUALIFICATION_V1:
            registry.update("2000/2001", row.category, {
                **row.ranking_points_table, **FAX_2000_QUALIFICATION_V1[row.category],
            })
    finals = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    first = source.build_document("2000/2001", finals_plan=finals)
    delta = json.loads(Path("tests/support/fax_reference_second_season_v1.json").read_text())
    return dict(source=source, first=first, clock=CLOCK, finals=finals, delta=delta)


def open_pair(path):
    options = inputs(path)
    original = options["first"]
    before = original.model_dump_json()
    registry = options["source"].calendar_validation_service.category_points_service
    registry.initialize("2001/2002")
    fingerprint = registry.registry_path.read_bytes()
    review = prepare_second_season(**options)
    assert review == prepare_second_season(**options)
    assert before == original.model_dump_json() and fingerprint == registry.registry_path.read_bytes()
    url = f"sqlite:///{path / 'pair.db'}"
    repository = repo(url)
    empty(repository)
    service = RunPackageService(repository)
    prior = apply(service, original)
    old = CalendarPackageRunAdapter.project_calendar(prior.state, package_id=original.package_id)
    preview = service.preview(**SCOPE, document=review.setup)
    assert not (preview.unresolved or preview.conflicts or preview.invalid or preview.updates)
    assert len(preview.additions) == 83 + 82
    applied = apply(service, review.setup, "season-two", 1, prior.state.fingerprint)
    saved = RunWorkingDraftService(repository, ids("r1", "audit1")).save(**SCOPE, expected_draft_version=2)
    assert saved.saved_revision.payload["content"]["run_package_state"]["fingerprint"] == applied.state.fingerprint
    repository._engine.dispose()
    reopened = repo(url)
    state = RunPackageService(reopened).get(**SCOPE)
    reopened._engine.dispose()
    assert state == applied.state
    after = CalendarPackageRunAdapter.project_calendar(state, package_id=original.package_id)
    assert after.content_fingerprint == old.content_fingerprint
    calendar = reviewed_calendar(review, state)
    return Record(
        state=state, review=review, first={e.event_id: e for e in old.calendar.events},
        second={e.event_id: e for e in calendar.calendar.events},
    )


@pytest.fixture(scope="module")
def pair(tmp_path_factory):
    return open_pair(tmp_path_factory.mktemp("two-calendars"))


def test_series_links_geometry_hosts_and_final_cutoff(pair):
    old, new = pair.first, pair.second
    assert len(old) == 80 and len(new) == 81 and not old.keys() & new.keys()
    assert Counter(e.category for e in new.values()) == {"GOLD": 40, "PLATINUM": 40, "FINALS": 1}
    weeks = Counter(e.season_week for e in new.values())
    assert set(weeks) == set(range(1, 62)) and Counter(weeks.values()) == {1: 41, 2: 20}
    assert set(new) == {S2 + k.removeprefix(S1) for k in old if k not in (S1 + "027", S1 + "060")} | {
        S2 + "A", S2 + "B", S2 + "C",
    }
    series, calendar = pair.review.setup.children
    mapping = calendar.provenance["s1_series"]
    assert mapping.keys() == old.keys()
    links = {e.event_level_overrides["series_id"] for e in new.values()}
    assert len(links) == 81 and len(links & set(mapping.values())) == 78
    assert links | set(mapping.values()) == {e.source_entity_id for e in series.entities}
    plans = {e.event_level_overrides["edition_plan_id"] for e in new.values()}
    assert len(plans) == 81 and not plans & (new.keys() | old.keys() | links)
    moved = {"014": 11, "034": 25, "051": 38, "068": 51}
    changed = {"021": "PLATINUM", "037": "PLATINUM", "062": "GOLD"}
    for key, event in new.items():
        code = key.removeprefix(S2)
        if S1 + code in old:
            prior = old[S1 + code]
            assert event.event_level_overrides["series_id"] == mapping[prior.event_id]
            assert event.season_week == moved.get(code, prior.season_week)
            assert event.category == changed.get(code, prior.category)
            assert (event.host_country, event.region) == (prior.host_country, prior.region)
        if event.category != "FINALS":
            target = old[S1 + ("001" if event.category == "GOLD" else "002")]
            assert event.ranking_points_table == target.ranking_points_table
            assert (event.main_draw_size, event.qualification_draw_size, event.byes) == (
                target.main_draw_size, target.qualification_draw_size, target.byes,
            )
    assert [(new[S2 + k].host_country, new[S2 + k].season_week) for k in "ABC"] == [
        ("ENG", 24), ("QAT", 40), ("ENG", 50),
    ]
    final = new[S2 + "FINALS"]
    assert (final.calendar_year, final.year_week, final.season_week) == (2002, 36, 61)
    assert final.event_level_overrides["native_announcement_week"] == at(1, 60).model_dump(mode="json")
    assert final.event_level_overrides[FINALS_KEY]["direct_entry_event_ids"] == [S2 + "003", S2 + "004"]
    assert final.main_draw_size == 8 and final.qualification_draw_size == 0


def test_entry_dates_across_the_year_are_not_permission_to_post(pair):
    review = pair.review
    opening = (S2 + "001", S2 + "002")
    assert regular_command(at(0, 3)) == "fax-regular-entry-w3"
    assert len({regular_command(at(s, w)) for s in (0, 1) for w in range(1, 62)}) == 122
    expected = {"announcement": 54, "main_open": 55, "main_close": 56, "qualification": 57, "draw": 61}
    for operation, week in expected.items():
        work = boundary_work(review, at(0, week))
        assert not work["supported"] and work["operations"][operation] == opening
    assert "main_open" not in boundary_work(review, at(0, 54))["operations"]
    assert "main_close" not in boundary_work(review, at(0, 55))["operations"]
    assert "qualification" not in boundary_work(review, at(0, 56))["operations"]
    due = boundary_work(review, at(1, 1))
    assert due["season_index"] == 1 and due["operations"] == {
        "announcement": (S2 + "012",), "main_open": (S2 + "011",),
        "main_close": (S2 + "009", S2 + "010"), "qualification": (S2 + "008",),
        "draw": (S2 + "003",), "play": opening,
    }
    plans = [p for p in review.entries if p.play.season_index == 1]
    assert len(plans) == 80
    assert all(p.ranking_publication_week == p.main_close and p.ranking_completed_week == p.main_open for p in plans)
    assert operations_due(review.entries, at(1, 61)) == {}
    with pytest.raises(ValueError):
        boundary_work(review, at(2, 1))
    with pytest.raises(ValueError):
        boundary_work(review, entry_position(RunCalendar.fax_default(start_year=2001), 55))


def test_reject_changed_plan_clock_and_missing_authorities(tmp_path):
    kwargs = inputs(tmp_path)
    registry = kwargs["source"].calendar_validation_service.category_points_service
    with pytest.raises(ValueError, match="Initialize"):
        prepare_second_season(**kwargs)
    registry.initialize("2001/2002")
    with pytest.raises(ValueError, match="room for S2"):
        prepare_second_season(**{**kwargs, "clock": RunCalendar.fax_default(season_count=1)})
    with pytest.raises(ValueError, match="original reviewed S1"):
        prepare_second_season(**{**kwargs, "first": kwargs["source"].build_document("2000/2001")})
    with pytest.raises(ValueError, match="Unreviewed"):
        prepare_second_season(**{**kwargs, "delta": {**kwargs["delta"], "removed": ["004"]}})
    registry.update("2001/2002", "GOLD", {"champion": 10})
    with pytest.raises(ValueError):
        prepare_second_season(**kwargs)


def test_s2_seasonal_points_rebind_a_promotion_without_changing_s1(tmp_path):
    kwargs = inputs(tmp_path)
    registry = kwargs["source"].calendar_validation_service.category_points_service
    registry.initialize("2001/2002")
    old = registry.resolve_table("2000/2001", "PLATINUM")
    before = kwargs["first"].source_fingerprint
    # Controlled alternative, confined to this temporary registry.
    updated = {**old, "champion": old["champion"] + 1}
    registry.update("2001/2002", "PLATINUM", updated)
    _, document = prepare_second_season(**kwargs).setup.children
    events = {e.source_entity_id: e.payload for e in document.entities}
    assert events[S2 + "021"]["ranking_points_table"] == updated
    assert events[S2 + "062"]["ranking_points_table"] == registry.resolve_table("2001/2002", "GOLD")
    assert kwargs["first"].source_fingerprint == before
    assert registry.resolve_table("2000/2001", "PLATINUM") == old


def test_tampering_after_success_cannot_reuse_a_review(pair):
    state = pair.state.model_copy(deep=True)
    reviewed_calendar(pair.review, state)
    event = next(e for e in state.entities if e.source_entity_id == S2 + "021")
    event.payload["host_country"] = "QAT"
    with pytest.raises(G2IntegrityError):
        reviewed_calendar(pair.review, state)


def ranking(week, pids=("p0", "p1"), *, previous=None, results=()):
    return calculate_calendar_official_ranking(
        **SCOPE, run_calendar=CLOCK, week=CalendarRankingWeek(season_index=week.season_index, week=week.week),
        policy=OfficialRankingPolicy(policy_id=f"best-15-s{week.season_index + 1}"),
        players=tuple(CalendarRankingPlayer(
            player_id=p, tie_break_token=p, tour_entry_week=CalendarRankingWeek(season_index=0, week=1),
        ) for p in pids),
        results=results, previous=previous,
    )


def test_rolling_official_retains_s1_result_until_its_actual_expiry(pair):
    old = CalendarRankingResult(
        edition_id=S1 + "001", player_id="p1", source_fingerprint="e" * 64,
        completed_week=CalendarRankingWeek(season_index=0, week=1),
        first_publication_week=CalendarRankingWeek(season_index=0, week=2),
        main_points=pair.first[S1 + "001"].ranking_points_table["champion"],
    )
    new = CalendarRankingResult(
        edition_id=S2 + "001", player_id="p0", source_fingerprint="c" * 64,
        completed_week=CalendarRankingWeek(season_index=1, week=1),
        first_publication_week=CalendarRankingWeek(season_index=1, week=2),
        main_points=pair.second[S2 + "001"].ranking_points_table["champion"],
    )
    last = ranking(at(0, 61), results=(old,))
    start = ranking(at(1, 1), previous=last, results=(old,))
    assert start.rows[0].counted_results == (old,)
    with pytest.raises(ValueError, match="future leakage"):
        ranking(at(1, 1), previous=last, results=(old, new))
    following = ranking(at(1, 2), previous=start, results=(old, new))
    assert following.rows[0].counted_results == (new,)
    assert following.rows[1].points == 0
    assert start.rows == last.rows


def test_season_scoped_race_excludes_late_removed_or_reused_editions(pair):
    official = ranking(at(1, 60))
    transition = CalendarTourTransition(
        command_id="controlled-transition-s2-w60", target_week=at(1, 60), completed_week=at(1, 59),
        ranking_fingerprint=official.fingerprint, sporting_advance_fingerprint="a" * 64,
        health_fingerprint="b" * 64, public_event={}, retired_player_ids=(), ages=(),
    )
    players = tuple(WorldTourFinalsRacePlayer(player_id=p, tie_break_token=p) for p in ("p0", "p1"))
    result = WorldTourFinalsRaceResult(
        **SCOPE, edition_id=S2 + "021", event_id=S2 + "021", player_id="p0",
        completed_week=RankingWeek(season_index=1, week=16), source_award_fingerprint="f" * 64,
        race_points=pair.second[S2 + "021"].ranking_points_table["champion"],
    )

    def race(row, snapshot=official):
        return race_preview(pair.review, pair.state, transition, snapshot, players, (row,))[1]

    projection = race(result)
    assert projection.target_season_index == 1 and projection.best_n == 15
    assert projection.rows[0].race_points == pair.first[S1 + "002"].ranking_points_table["champion"]
    for eid, week in ((S1 + "021", 16), (S2 + "027", 20), (S2 + "079", 60), (S2 + "021", 17)):
        with pytest.raises(ValueError, match="Ineligible S2"):
            race(result.model_copy(update={
                "edition_id": eid, "event_id": eid, "completed_week": RankingWeek(season_index=1, week=week),
            }))
    with pytest.raises(ValueError, match="another season"):
        race(result.model_copy(update={"completed_week": RankingWeek(season_index=0, week=16)}))
    with pytest.raises(ValueError, match="another Run/Branch"):
        race(result.model_copy(update={"branch_id": "foreign"}))
    with pytest.raises(ValueError, match="cutoff publication"):
        race(result, ranking(at(0, 60)))


# The following harness supplies a controlled W52 prefix, lifecycle, AI choices
# and publication inputs. It has no L5 ledger and cannot grant Saved trust.
class Projection(Record):
    def model_copy(self, *, update):
        return Record(**{**vars(self), **update})


class Policy:
    requires_turn_pro = True

    def model_dump(self, **kwargs):
        return {"policy": "v87"}


def choices(_world, life, _entities, _packages, _roster, windows):
    decisions = []
    for target, events, occupied in windows:
        for index, event in enumerate(events):
            start = index * 64 + (0 if target == EntryTarget.MAIN else 36)
            stop = start + (36 if target == EntryTarget.MAIN else 20)
            for player in life.players[start:stop]:
                assert player.player_id not in occupied
                decisions.append(EntryDecisionEvidence(
                    event_id=event, player_id=player.player_id, target=target.value,
                    source_decision_fingerprint=canonical_hash([event, player.player_id, life.week.ordinal]),
                ))
    return tuple(sorted(decisions, key=lambda d: (d.event_id, d.player_id, d.target)))


def receipt(at_week, payload):
    command_id = regular_command(at_week)
    command = {"command_id": command_id, "action": "resolve-live-entry", "data": REGULAR_SCOPE}
    return CalendarTourReceipt(
        command_id=command_id, request={"command": command, "explicit_confirmation": True},
        result={"command_id": command_id, "action": "resolve-live-entry", "entry": payload},
    )


def seed_main(rt, life, entities, plans):
    week = life.week
    due = operations_due(plans, week)
    rows = choices(None, life, entities, None, None, [(EntryTarget.MAIN, due["main_open"], set())])
    resolved, batch = validate_native_decisions(
        life, rows, slot_ordinal=1, batch_fp=canonical_hash([d.model_dump(mode="json") for d in rows]),
        context=canonical_hash(due), policy_id="native_entry_concurrent.v1",
    )
    closed = []
    if week.week == 53:
        prior = at(0, 52)
        closed = entry._close_mains(
            rt, life, prior, rt.history_receipt(regular_command(prior)), due["main_close"], regular_command(week),
        )
    return {
        "schema_version": "fax_regular_week.v1", "week": week.model_dump(mode="json"),
        "validation": resolved.model_dump(mode="json"), "submission_batch_fingerprint": batch.fingerprint,
        "main_closed": closed, "prior_notices": [], "announcements": entry.notices(entities, plans, week),
    }


def exercise(pair, monkeypatch):
    plans = pair.review.entries
    all_events = {**pair.first, **pair.second}
    entities = {e.source_entity_id: (e, all_events[e.source_entity_id]) for e in pair.state.entities
                if e.source_entity_id in all_events}
    lives, rankings, history = {}, {}, {}
    players = tuple(Record(player_id=f"p{i:03d}", status="active", tie_break_token=f"p{i:03d}",
                           tour_entry_week=at(0, 1)) for i in range(128))
    rt = Record(**SCOPE, world=Record(bootstrap_seed=200001), history_receipt=history.get,
                history_at=lambda ordinal: (lives[ordinal], None), ranking_at=rankings.get)
    monkeypatch.setattr(entry, "active_roster", lambda *_: None)
    monkeypatch.setattr(entry, "window_decisions", choices)
    # S1 Finals publication is a separate command, outside this component test.
    monkeypatch.setattr(fax_finals_notice, "planned", lambda _: None)
    for ordinal in range(51, 64):
        week = entry_position(CLOCK, ordinal)
        life = Record(**SCOPE, policy=Policy(), players=players, week=week, fingerprint=canonical_hash(ordinal))
        lives[ordinal] = life
        rankings[ordinal] = ranking(week, tuple(p.player_id for p in players), previous=rankings.get(ordinal - 1))
        rt.signed = Projection(week=week, opening_finals_race=True)
        if ordinal < 53:
            result = seed_main(rt, life, entities, plans)
        else:
            work = boundary_work(pair.review, week)
            due = {**dict.fromkeys(("main_open", "main_close", "qualification", "draw"), ()), **work["operations"]}
            result = entry._resolve_week(
                rt, Record(command_id=work["command_id"]), life, (pair.state, entities, plans), due,
            )
        history[regular_command(week)] = receipt(week, result)
    return rt, entities, history


def rebuild(rt, entities, pair, eid):
    plans = pair.review.entries
    dates, = [p for p in plans if p.event_id == eid]
    rt.signed = Projection(week=dates.draw, opening_finals_race=True)
    _notice(rt, pair.state, entities[eid][0], dates)
    authority, field, wc, _ = _qualified(rt, pair.state, entities, plans, dates)
    seed = int(canonical_hash([rt.world.bootstrap_seed, eid, "draw"])[:12], 16)
    return draw_from_field(authority, field, wc, seed)


def test_controlled_main_q_draw_and_replay_across_finals(pair, monkeypatch):
    rt, entities, history = exercise(pair, monkeypatch)
    eid = S2 + "001"
    assert len(history) == 13
    for season, week, present in [(0, 53, False), (0, 54, True), (0, 61, True), (1, 1, False)]:
        row = history[regular_command(at(season, week))].result["entry"]
        assert any(n["event_id"] == eid for n in row["prior_notices"] + row["announcements"]) == present
    second, copies, replay = exercise(pair, monkeypatch)
    assert history == replay
    for key in ("001", "002", "003", "004"):
        inputs, draw = rebuild(rt, entities, pair, S2 + key)
        assert inputs.event_id == draw.event_id == S2 + key
        expected = 56 if key in ("001", "002") else 57 if key == "003" else 58
        assert inputs.ranking_snapshot_fingerprint == rt.ranking_at(at(0, expected).ordinal).fingerprint
        assert len(inputs.qualification_player_ids) == pair.second[S2 + key].qualification_draw_size
        assert len(inputs.wild_card_player_ids) == 2
        assert (inputs, draw) == rebuild(second, copies, pair, S2 + key)


@pytest.mark.parametrize("damage", ["notice", "cut", "owner", "ranking", "pro"])
def test_cannot_reconstruct_a_missing_or_foreign_opening(pair, monkeypatch, damage):
    rt, entities, history = exercise(pair, monkeypatch)
    eid = S2 + "001"
    rebuild(rt, entities, pair, eid)
    if damage == "notice":
        history.pop(regular_command(at(0, 54)))
    elif damage == "cut":
        history[regular_command(at(0, 56))].result["entry"]["main_closed"][0]["ranking"] = "0" * 64
    elif damage == "owner":
        rt.branch_id = "other"
    elif damage == "ranking":
        rt.ranking_at = lambda _: ranking(at(0, 57))
    else:
        life, _ = rt.history_at(at(0, 57).ordinal)
        life.players[0].tour_entry_week = at(0, 56)
    with pytest.raises((ValueError, G2IntegrityError)):
        rebuild(rt, entities, pair, eid)


def test_finals_selection_and_sqlite_capture_have_distinct_s2_authorities(pair):
    final = pair.second[S2 + "FINALS"]
    plan = SecondSeasonFinals.model_validate(final.event_level_overrides[FINALS_KEY])
    with pytest.raises(ValueError):
        FaxReferenceFinalsPlan.model_validate(final.event_level_overrides[FINALS_KEY])
    players = tuple(WorldTourFinalsRacePlayer(player_id=f"p{i}", tie_break_token=f"p{i}") for i in range(10))
    official = ranking(at(1, 60), tuple(p.player_id for p in players))
    transition = CalendarTourTransition(
        command_id="controlled-transition-s2-w60", target_week=at(1, 60), completed_week=at(1, 59),
        ranking_fingerprint=official.fingerprint, sporting_advance_fingerprint="a" * 64,
        health_fingerprint="b" * 64, public_event={}, retired_player_ids=(), ages=(),
    )
    champions = ((S2 + "003", "p9"), (S2 + "004", "p8"))
    results = tuple(WorldTourFinalsRaceResult(
        **SCOPE, edition_id=eid, event_id=eid, player_id=pid,
        completed_week=RankingWeek(season_index=1, week=pair.second[eid].season_week),
        race_points=pair.second[eid].ranking_points_table["champion"], source_award_fingerprint=canonical_hash(eid),
    ) for eid, pid in champions)
    config, snapshot = race_preview(pair.review, pair.state, transition, official, players, results)
    selection = WorldTourFinalsParticipantSelectionConfiguration(
        **SCOPE, target_season_index=1, finals_event_id=plan.finals_event_id,
        calendar_content_fingerprint=config.calendar_content_fingerprint, adopted_by_command_id="s2-test-selection",
        participant_capacity=plan.capacity, direct_entry_event_ids=tuple(plan.direct_entry_event_ids),
        race_snapshot_fingerprint=snapshot.fingerprint,
    )
    selected = select_world_tour_finals_participants(
        configuration=selection, race_snapshot=snapshot, direct_entry_winners=champions,
    )
    assert {p.player_id for p in selected.participants if p.qualification_source == "direct_entry"} == {"p8", "p9"}
    qualification = config, snapshot, selection, selected
    data = capture(qualification, 231, plan)
    assert capture(qualification, 231, plan) == data
    models = stage_draw_models(qualification, 231, plan)
    for table, proposed in models.items():
        row, = data[table]
        assert proposed.model_dump_json() == row["payload_json"]
        assert proposed.fingerprint == row[
            "field_fingerprint" if table == "entry_fields" else "authority_fingerprint"
        ]
    for table in ("finals_race_configurations", "finals_race_snapshots", "finals_participant_snapshots"):
        row, = data[table]
        assert row["target_season_index"] == 1
    for table in ("entry_fields", "draw_inputs", "draw_authorities", "topology_authorities"):
        row, = data[table]
        assert row["event_id"] == plan.finals_event_id
    inputs = json.loads(data["draw_inputs"][0]["payload_json"])
    assert inputs["draw_seed"] == int(canonical_hash([231, plan.finals_event_id, "draw"])[:12], 16)
    assert inputs["finals_race_snapshot_fingerprint"] == snapshot.fingerprint
    assert inputs["finals_participant_selection_fingerprint"] == selected.fingerprint
    with pytest.raises(ValueError, match="Foreign"):
        capture(qualification, 231, FaxReferenceFinalsPlan.model_validate(fax_finals_plan()))
    with pytest.raises(ValueError, match="Foreign"):
        stage_draw_models(qualification, 231, FaxReferenceFinalsPlan.model_validate(fax_finals_plan()))
    with pytest.raises(ValueError, match="Unreviewed"):
        capture(qualification, 231, plan.model_copy(update={"race_best_n": 12}))
    with pytest.raises(ValueError, match="Foreign"):
        capture((config, snapshot.model_copy(update={"branch_id": "other"}), selection, selected), 231, plan)
    with pytest.raises(ValueError, match="configured events"):
        select_world_tour_finals_participants(
            configuration=selection, race_snapshot=snapshot,
            direct_entry_winners=((S1 + "003", "p9"), (S1 + "004", "p8")),
        )


def _compact_finals_qualification(pair, plan, season):
    from beta_engine.domain.finals import (
        WorldTourFinalsRaceConfiguration, WorldTourFinalsRaceInput,
        calculate_world_tour_finals_race,
    )

    common = dict(
        **SCOPE, target_season_index=season, finals_event_id=plan.finals_event_id,
        calendar_content_fingerprint="c" * 64, adopted_by_command_id="approved-sélection",
    )
    players = tuple(
        WorldTourFinalsRacePlayer(player_id=f"p{i}", tie_break_token=f"p{i}")
        for i in range(10)
    )
    events = pair.first if season == 0 else pair.second
    winners = tuple(zip(plan.direct_entry_event_ids, ("p9", "p8"), strict=True))
    results = tuple(WorldTourFinalsRaceResult(
        **SCOPE, edition_id=eid, event_id=eid, player_id=pid,
        completed_week=RankingWeek(season_index=season, week=events[eid].season_week),
        race_points=events[eid].ranking_points_table["champion"],
        source_award_fingerprint=canonical_hash(eid),
    ) for eid, pid in winners)
    config = WorldTourFinalsRaceConfiguration(
        **common, eligible_categories=tuple(plan.eligible_categories), best_n=plan.race_best_n,
        cutoff_week=RankingWeek(season_index=season, week=plan.cutoff_week),
        cutoff_official_ranking_fingerprint="a" * 64,
        cutoff_transition_fingerprint="b" * 64,
    )
    race = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        **SCOPE, target_season_index=season, cutoff_week=config.cutoff_week,
        cutoff_official_ranking_fingerprint=config.cutoff_official_ranking_fingerprint,
        eligibility_fingerprint=config.eligibility_fingerprint, policy_id=config.policy_id,
        best_n=config.best_n, players=players, eligible_results=results,
    ))
    field = WorldTourFinalsParticipantSelectionConfiguration(
        **common, participant_capacity=plan.capacity,
        direct_entry_event_ids=tuple(plan.direct_entry_event_ids),
        race_snapshot_fingerprint=race.fingerprint,
    )
    return config, race, field, select_world_tour_finals_participants(
        configuration=field, race_snapshot=race, direct_entry_winners=winners,
    )


@pytest.mark.parametrize("season", [0, 1])
def test_opt_in_initial_finals_component_matches_sql_bytes_and_restore_validator(pair, season):
    from beta_engine.experiment_gen2.fax_finals_saved_proposal import (
        propose_saved_initial_finals_component,
    )
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.infrastructure.db.simulation_slot_state import (
        COMPONENT_KEY, load_saved_simulation_slot_component,
    )

    plan = (
        FaxReferenceFinalsPlan.model_validate(fax_finals_plan()) if season == 0 else
        SecondSeasonFinals.model_validate(pair.second[S2 + "FINALS"].event_level_overrides[FINALS_KEY])
    )
    qualification = _compact_finals_qualification(pair, plan, season)
    config, race, field, selected = qualification
    hashes = []
    for seed in (231, 742):
        sql = capture(qualification, seed, plan)
        proposed = propose_saved_initial_finals_component(qualification, seed, plan)
        assert proposed == sql
        assert u_text(proposed) == u_text(sql)
        payload = {"content": {COMPONENT_KEY: proposed}}
        assert load_saved_simulation_slot_component(payload, **SCOPE) == proposed
        with pytest.raises(ValueError, match="scope mismatch"):
            load_saved_simulation_slot_component(payload, **{**SCOPE, "branch_id": "foreign"})
        hashes.append(sql["fingerprint"])
    assert len(set(hashes)) == 2

    with pytest.raises(ValueError, match="Unreviewed"):
        propose_saved_initial_finals_component(qualification, 231, plan.model_copy(update={"race_best_n": 12}))
    with pytest.raises(ValueError, match="Foreign|configuration"):
        propose_saved_initial_finals_component(
            (config, race.model_copy(update={"branch_id": "other"}), field, selected), 231, plan,
        )
    with pytest.raises(ValueError, match="schema_version"):
        propose_saved_initial_finals_component(
            (config, race, field, selected.model_copy(update={"schema_version": "unknown.v9"})), 231, plan,
        )
    with pytest.raises(ValueError, match="does not match stored configuration"):
        propose_saved_initial_finals_component(
            (config, race, field, selected.model_copy(update={"configuration_fingerprint": "d" * 64})), 231, plan,
        )
