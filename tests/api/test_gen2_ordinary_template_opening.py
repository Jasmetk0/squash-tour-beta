"""Cross the opening boundary with a real reviewed Calendar, native Tour and cold SQLite."""
import pytest

from beta_engine.application.opening_template_publication import saved_opening_publication
from beta_engine.application.prestart_draw import _saved_history
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.tournaments.models import CalendarEvent
from beta_engine.domain.tournaments.opening_template_package import (
    OpeningEntrySource, OpeningSelection, compile_opening_entry,
    project_opening_timing, verify_saved_opening_entry,
)
from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT, PublicAnnouncement, edition_version
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup
from tests.api.test_gen2_ordinary_template_prestart import _ref
from tests.api.test_gen2_ordinary_template_prestart_package import _adopt, _row, _state
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, period, timeline
from tests.api.test_native_canonical_knockout_turn_pro_v87 import _v87
from tests.api.test_prestart_eligibility import DecisionWindow, pro_record, save_packages
from tests.api.test_prestart_entry import dump
from tests.api.test_run_edition_entry_timing_api import EVENT, document
from tests.api.test_saved_revision_history_api import ApiServer
from tests.domain.test_ordinary_edition_template import timing_template

pytestmark = pytest.mark.pr_critical
CLOCK = RunCalendar.earth_default(start_year=2000, season_count=3)
LATER = OfficialRankingPolicy(policy_id="synthetic-w3.v1", best_n=7)
SCOPE = {"run_id": "run", "branch_id": "branch"}
EVENTS = (EVENT, "edition-b", "edition-c")


def _template(**changes):
    return timing_template(**{
        "announcement_before_play_weeks": 7, "first_operation_before_play_weeks": 5,
        "main_open_before_play_weeks": 5, "final_commitment_before_play_weeks": 3, **changes,
    })


def _project(template, ref, play):
    return project_opening_timing(
        template=template, edition=ref, schedule_fingerprint=ref.schedule_fingerprint, first_play=play,
    )


@pytest.mark.parametrize("clock", [CLOCK, RunCalendar(61, 37, 2000, 3)])
@pytest.mark.parametrize("first", [4, 5, 6])
def test_opening_dates_use_exact_clock_and_live_cut(clock, first):
    template = _template()
    play = entry_position(clock, first)
    timing = _project(template, _ref(template, "f" * 64), play)
    dates = timing.resolve(play)
    assert timing.announcement.ordinal == first - 7
    assert dates["main_open"].ordinal == dates["default_ranking_completed_week"].ordinal == first - 5
    assert dates["ranking_publication_week"].ordinal == first - 4
    assert dates["qualification_close"].ordinal == first - 3


@pytest.mark.parametrize("first,changes", [
    (3, {}), (7, {}), (5, {"first_operation_before_play_weeks": 6}),
    (6, {"main_duration_weeks": 1}), (5, {"final_commitment_before_play_weeks": 2}),
    (6, {"ranking_reference_rule": "single-explicit-publication.v1",
         "main_ranking_publication_before_play_weeks": 4}),
])
def test_no_silent_reinterpretation_of_other_contracts(first, changes):
    template = _template(**changes)
    with pytest.raises(ValueError, match="OPENING_"):
        _project(template, _ref(template, "f" * 64), entry_position(CLOCK, first))


def _calendar():
    doc = CanonicalPackageDocument.model_validate(document())
    meta, proto = doc.entities

    def at(eid, week):
        position = CLOCK.season_to_calendar(0, week)
        event = CalendarEvent(
            event_id=eid, season=proto.payload["season"], season_week=week,
            calendar_year=position.calendar_year, year_week=position.year_week,
            template_id="template-a", host_country="CZE", region="Europe", main_draw_size=4,
        )
        return proto.model_copy(update={"source_entity_id": eid, "payload": event.model_dump(mode="json")})

    return doc.model_copy(update={"entities": (meta, *(at(eid, w) for w, eid in enumerate(EVENTS, 5)))})


def _select(state, eid):
    entity, = [e for e in state.entities if e.source_entity_id == eid]
    template = _template()
    ref = _ref(template, edition_version(entity)).model_copy(update={"edition_id": eid})
    timing = _project(template, ref, entry_position(CLOCK, entity.payload["season_week"] - 1))
    notice = PublicAnnouncement(
        schema_version=ANNOUNCEMENT, **SCOPE, record_id="notice-" + eid,
        source_fingerprint=canonical_hash(["synthetic-notice", eid]), provenance="Synthetic opening bulletin",
        event_id=eid, edition_version=ref.schedule_fingerprint, effective=timing.announcement,
        timing_fingerprint=canonical_hash(timing.model_dump(mode="json")),
    )
    return OpeningSelection(template=template, edition=ref, notice=notice)


def _package(state, life):
    selections = tuple(_select(state, eid) for eid in EVENTS)
    at = entry_position(CLOCK, -1)
    player = next(p for p in life.players if hasattr(p, "tour_entry_week") and p.age >= 17)
    archived = _row(player, life, DecisionWindow(at, selections[0].notice.model_dump(mode="json")))
    return OpeningEntrySource(
        package_id="synthetic-opening", revision=1, selections=selections,
        entry_ranking=timeline(period(CLOCK, 0, 1, LIVE), period(CLOCK, 2, 4, LATER)),
        professionals=(pro_record(life, player, at),), actions=(archived,),
    )


def _negative_checks(state, life, source):
    def reject(message, **changes):
        with pytest.raises(ValueError, match=message):
            compile_opening_entry(source.model_copy(update=changes), state=state, lifecycle=life)

    action, = source.actions
    first, *rest = source.selections
    notices = source.model_copy(update={"selections": tuple(rest), "actions": (), "professionals": ()})
    doc = compile_opening_entry(notices, state=state, lifecycle=life)
    assert len(doc.entities) == 2 and all(e.entity_kind == ANNOUNCEMENT for e in doc.entities)
    old = life.policy.model_copy(update={"tour_entry_rule": None})
    with pytest.raises(ValueError, match="OPENING_V87_LIFECYCLE_REQUIRED"):
        compile_opening_entry(notices, state=state, lifecycle=life.model_copy(update={"policy": old}))
    with pytest.raises(ValueError, match="another Run or Branch"):
        compile_opening_entry(notices, state=state, lifecycle=life.model_copy(update={"branch_id": "foreign"}))
    reject("ARCHIVED_MAIN_SCOPE", actions=())
    reject("ARCHIVED_MAIN_SCOPE", actions=(action.model_copy(update={"action": "qualification"}),))
    reject("future or different ranking", actions=(action.model_copy(update={"known_publication_fingerprint": "f"*64}),))
    reject("identity or policy", professionals=())
    reject("DUPLICATE_SELECTION", selections=(first, first))
    reject("PERIOD_MISSING", entry_ranking=timeline(period(CLOCK, 0, 1, LIVE)))
    bad = first.notice.model_copy(update={"branch_id": "foreign"})
    reject("Opening notice differs", selections=(first.model_copy(update={"notice": bad}), *rest))
    bad = first.edition.model_copy(update={"schedule_fingerprint": "f"*64})
    reject("ENTRY_TIMING_BINDING_MISMATCH", selections=(first.model_copy(update={"edition": bad}), *rest))
    changed = first.template.model_copy(update={"announcement_before_play_weeks": 8})
    reject("TEMPLATE_CONFLICT", selections=(first, rest[0].model_copy(update={"template": changed})))


def _check_notice(repo, source):
    _, _, state, life = _saved_history(repo, **SCOPE)
    binding, play = verify_saved_opening_entry(source, state=state, lifecycle=life, event_id=EVENT)
    assert binding.public_at(entry_position(CLOCK, -4), play=play) is None
    assert binding.public_at(entry_position(CLOCK, -1), play=play) == {
        "event_id": EVENT, "window": "main", "ranking": None,
    }
    with pytest.raises(ValueError, match="historical dates"):
        binding.public_at(entry_position(CLOCK, 0), play=play)
    with pytest.raises(ValueError, match="SAVED_VERSION_MISMATCH"):
        verify_saved_opening_entry(source.model_copy(update={"revision": 2}), state=state, lifecycle=life, event_id=EVENT)


def test_native_opening_saved_publication_at_policy_change(tmp_path, monkeypatch):
    _v87(monkeypatch, min_age=26, max_age=30)
    path = tmp_path / "opening.db"
    db = f"sqlite:///{path}"
    with ApiServer(database_url=db) as server:
        repo, _ = setup(server, CLOCK, count=12)
        view = inspect(server)
        assert view["state"]["week"]["week"] == 2
        _, _, _, life = _saved_history(repo, **SCOPE)
        package = server.base_url + "/admin/runs/run/branches/branch/packages"
        _adopt(package, _calendar())
        state = _state(server)
        source = _package(state, life)
        _negative_checks(state, life, source)
        doc = compile_opening_entry(source, state=state, lifecycle=life)
        reversed_source = source.model_copy(update={"selections": source.selections[::-1]})
        assert doc == compile_opening_entry(reversed_source, state=state, lifecycle=life)
        assert len(doc.entities) == 5
        _adopt(package, doc)
        save_packages(server)
        _check_notice(repo, source)
        execute(server, command(inspect(server), "policy", name="future", data={
            "effective_week": entry_position(CLOCK, 2).model_dump(mode="json"),
            "ranking": LATER.model_dump(mode="json"),
        }))
        save_tour(server)
    with ApiServer(database_url=db) as server:
        repo = server.app.state.runtime.repository
        before = dump(path)
        # Native Tour initialized in W2. W1 cannot be replaced with W2.
        with pytest.raises(ValueError, match="EXACT_PUBLICATION_REQUIRED"):
            saved_opening_publication(repo, source, **SCOPE, event_id=EVENT)
        previous = saved_opening_publication(repo, source, **SCOPE, event_id=EVENTS[1])
        assert previous.week.week == 2 and previous.policy == LIVE
        assert saved_opening_publication(repo, source, **SCOPE, event_id=EVENTS[2]) is None
        assert dump(path) == before
        execute(server, command(inspect(server), "transition", name="open-third"))
        assert saved_opening_publication(repo, source, **SCOPE, event_id=EVENTS[2]) is None
        save_tour(server)
    with ApiServer(database_url=db) as fresh:
        repo = fresh.app.state.runtime.repository
        before = dump(path)
        _check_notice(repo, source)
        assert saved_opening_publication(repo, source, **SCOPE, event_id=EVENTS[1]) == previous
        actual = saved_opening_publication(repo, source, **SCOPE, event_id=EVENTS[2])
        assert actual.week.week == 3 and actual.policy == LATER
        assert actual.previous_fingerprint == previous.fingerprint
        assert actual.model_dump(mode="json") == inspect(fresh)["state"]["rankings"][-1]
        assert dump(path) == before
