"""Approved S2 variant. Real SQLite Package flow and bounded, controlled sport inputs."""

from collections import Counter
import json
from pathlib import Path
from types import SimpleNamespace as Record

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_reference_entry_schedule import operations_due
from beta_engine.application.fax_second_season import prepare_second_season
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_KEY, FaxReferenceFinalsPlan
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.finals import WorldTourFinalsRacePlayer, WorldTourFinalsRaceResult
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingResult, CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy, RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.domain.tournaments.opening_main import regular_command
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
    repository.engine.dispose()
    reopened = repo(url)
    state = RunPackageService(reopened).get(**SCOPE)
    reopened.engine.dispose()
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


def test_tampering_after_success_cannot_reuse_a_review(pair):
    state = pair.state.model_copy(deep=True)
    reviewed_calendar(pair.review, state)
    event = next(e for e in state.entities if e.source_entity_id == S2 + "021")
    event.payload["host_country"] = "QAT"
    with pytest.raises(G2IntegrityError):
        reviewed_calendar(pair.review, state)
