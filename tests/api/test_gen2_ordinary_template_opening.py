"""Cross the opening boundary with a real reviewed Calendar, native Tour and cold SQLite."""
from typing import NamedTuple

import pytest

from beta_engine.application.native_entry_validation import field_applications
from beta_engine.application.opening_template_publication import saved_opening_entry_slot, saved_opening_publication
from beta_engine.application.prestart_draw import _saved_history
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.tournaments.models import CalendarEvent
from beta_engine.domain.tournaments.opening_main import AnnouncedOpeningMain, OpeningMainTiming
from beta_engine.domain.tournaments.opening_template_package import (
    OpeningEntrySource, OpeningSelection, compile_opening_entry,
    project_opening_timing, verify_saved_opening_entry,
)
from beta_engine.domain.tournaments.prestart_entry import ANNOUNCEMENT, PublicAnnouncement, edition_version
from beta_engine.infrastructure.db.application_validation_slots import load_saved_application_validation_slots
from beta_engine.infrastructure.db.tournament_application_submissions import load_saved_application_submissions
from tests.api.test_automatic_prestart_validation import URL as AUTOMATIC
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup
from tests.api.test_gen2_ordinary_template_prestart import _ref
from tests.api.test_gen2_ordinary_template_prestart_package import _adopt, _row, _state
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, period, timeline
from tests.api.test_native_canonical_knockout_turn_pro_v87 import _v87
from tests.api.test_prestart_eligibility import DecisionWindow, pro_record, save_packages
from tests.api.test_prestart_entry import dump
from tests.api.test_run_edition_entry_timing_api import EVENT, document
from tests.api.test_saved_revision_history_api import ApiServer, _request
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
    assert type(timing) is OpeningMainTiming
    assert timing.model_dump(mode="json") == {
        "schema_version": "opening_main_timing.v1",
        "announcement": entry_position(clock, first - 7).model_dump(mode="json"),
        "main_open": entry_position(clock, first - 5).model_dump(mode="json"),
        "draw": entry_position(clock, first - 1).model_dump(mode="json"),
    }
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


def _select(state, eid, template=None):
    entity, = [e for e in state.entities if e.source_entity_id == eid]
    template = template or _template()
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


class _OpeningDates(NamedTuple):
    main_duration: int
    qualification_duration: int
    first_play: int
    main_close: int


@pytest.mark.parametrize("clock", [CLOCK, RunCalendar(61, 37, 2000, 3)])
@pytest.mark.parametrize(
    "case",
    [_OpeningDates(3, 1, 5, 1), _OpeningDates(3, 2, 5, 1), _OpeningDates(4, 2, 6, 2), _OpeningDates(1, 2, 6, 0)],
    ids=["3-1-5-1", "3-2-5-1", "4-2-6-2", "1-2-6-0"],
)
def test_explicit_durations_preserve_publication_and_completed_data(clock, case):
    main, q, first, cut = case
    play = entry_position(clock, first)
    lead = first - cut + main - 1
    template = _template(
        revision=2, announcement_before_play_weeks=lead + 1,
        first_operation_before_play_weeks=lead, main_open_before_play_weeks=lead,
        main_duration_weeks=main, qualification_duration_weeks=q,
        final_commitment_before_play_weeks=first - cut - q,
    )
    timing = _project(template, _ref(template, "f" * 64), play)
    dates = timing.resolve(play)
    assert timing.schema_version == "opening_main_timing.v2"
    assert dates["main_open"].ordinal == cut - main + 1
    assert dates["default_ranking_completed_week"].ordinal == cut - 1
    assert dates["main_close"].ordinal == dates["ranking_publication_week"].ordinal == cut
    assert dates["qualification_open"].ordinal == cut + 1
    assert dates["qualification_close"].ordinal == dates["final_commitment"].ordinal == cut + q
    with pytest.raises(ValueError, match="Opening Draw"):
        timing.model_copy(update={"draw": dates["qualification_close"]}).resolve(play)


def _early_main(state, life):
    template = _template(
        revision=2, announcement_before_play_weeks=9, first_operation_before_play_weeks=8,
        main_open_before_play_weeks=8, main_duration_weeks=5, qualification_duration_weeks=2,
        final_commitment_before_play_weeks=2,
    )
    eid = EVENTS[2]
    selected = _select(state, eid, template)
    players = [p for p in life.players if getattr(p, "tour_entry_week", None) is not None and p.age >= 17]
    players = sorted(players, key=lambda p: p.tie_break_token, reverse=True)[:6]
    assert len(players) == 6
    notice = selected.notice.model_dump(mode="json")
    actions = tuple(
        _row(player, life, DecisionWindow(entry_position(CLOCK, -2 if i < 3 else -1), notice))
        .model_copy(update={
            "event_id": eid, "source_fingerprint": canonical_hash(["synthetic-main", eid, player.player_id]),
        })
        for i, player in enumerate(players)
    )
    return OpeningEntrySource(
        package_id="synthetic-long-main", revision=2, selections=(selected,),
        entry_ranking=timeline(period(CLOCK, 0, 1, LIVE), period(CLOCK, 2, 4, LATER)),
        professionals=tuple(pro_record(life, p, entry_position(CLOCK, -3)) for p in players),
        actions=actions,
    )


def _submitted(repo, source):
    rows = []
    for ordinal in (-2, -1):
        at = entry_position(CLOCK, ordinal)
        slot = saved_opening_entry_slot(repo, source, **SCOPE, week=at, decision_slot_ordinal=1)
        batch = slot.to_validated_entry_slot().to_submission_batch()
        assert len(slot.validations) == len(batch.submissions) == 3
        assert {s.player_id for s in batch.submissions} == {
            a.player_id for a in source.actions if a.effective == at
        }
        for row in batch.submissions:
            assert row.entry_window == "main" and row.event_id == EVENTS[2]
            assert row.decision_position == (ordinal, 1)
            assert row.schema_version == "tournament_application_submission_authority.v3"
            with pytest.raises(ValueError, match="cannot create Tour entry"):
                row.to_tour_entry_trigger()
        rows.extend(batch.submissions)
    assert len({row.application_id for row in rows}) == 6
    assert [app.decision_slot_ordinal for app in field_applications(rows)] == [1, 1, 1, 2, 2, 2]
    return tuple(rows)


def _commit_original_slots(server, source, path):
    repo = server.app.state.runtime.repository
    url = server.base_url + AUTOMATIC
    fingerprints = set()
    for ordinal in (-2, -1):
        at = entry_position(CLOCK, ordinal)
        slot = saved_opening_entry_slot(repo, source, **SCOPE, week=at, decision_slot_ordinal=1)
        head = repo.get_branch_revision_state(branch_id="branch")
        request = {
            "expected_week": at.model_dump(mode="json"),
            "expected_revision_id": head.saved_head_revision_id,
            "decision_slot_ordinal": 1,
        }
        before = dump(path)
        code, preview = _request("POST", url + "preview", request)
        assert code == 200, preview
        assert preview["validation_fingerprint"] == slot.fingerprint
        assert dump(path) == before
        command_data = request | {
            "expected_" + key: preview[key] for key in (
                "entry_slot_fingerprint", "position_fingerprint", "validation_fingerprint",
            )
        }
        code, result = _request("POST", url + "commit", command_data)
        assert code == 200, result
        assert result["valid_submission_count"] == 3 and not result["already_applied"]
        assert not result["first_tour_entry_trigger_fingerprints"]
        assert _request("POST", url + "commit", command_data)[1]["already_applied"]
        save_packages(server)
        fingerprints.add(slot.fingerprint)
    assert len(fingerprints) == 2
    return fingerprints


def _check_persisted_slots(repo, fingerprints, submitted):
    payload = repo.get_branch_revision_state(branch_id="branch").saved_revision.payload
    validations = load_saved_application_validation_slots(payload, **SCOPE)
    rows = load_saved_application_submissions(payload, **SCOPE)
    assert len(validations) == 2 and {v.fingerprint for v in validations} == fingerprints
    assert len(rows) == 6
    assert sorted(s.model_dump_json() for s in rows) == sorted(s.model_dump_json() for s in submitted)


def test_reviewed_historical_main_waits_for_exact_live_publication(tmp_path, monkeypatch):
    _v87(monkeypatch, min_age=26, max_age=30)
    path = tmp_path / "long-main.db"
    db = f"sqlite:///{path}"
    eid = EVENTS[2]
    with ApiServer(database_url=db) as server:
        repo, _ = setup(server, CLOCK, count=12)
        _, _, _, life = _saved_history(repo, **SCOPE)
        package = server.base_url + "/admin/runs/run/branches/branch/packages"
        _adopt(package, _calendar())
        state = _state(server)
        source = _early_main(state, life)
        a, b, *others = source.actions
        duplicate = b.model_copy(update={"source_fingerprint": a.source_fingerprint})
        with pytest.raises(ValueError, match="duplicate historical Entry decisions"):
            compile_opening_entry(
                source.model_copy(update={"actions": (a, duplicate, *others)}), state=state, lifecycle=life,
            )
        doc = compile_opening_entry(source, state=state, lifecycle=life)
        assert len(doc.entities) == 13
        _adopt(package, doc)
        save_packages(server)
        execute(server, command(inspect(server), "policy", name="future", data={
            "effective_week": entry_position(CLOCK, 2).model_dump(mode="json"),
            "ranking": LATER.model_dump(mode="json"),
        }))
        save_tour(server)
    with ApiServer(database_url=db) as server:
        repo = server.app.state.runtime.repository
        _, _, state, life = _saved_history(repo, **SCOPE)
        binding, play = verify_saved_opening_entry(source, state=state, lifecycle=life, event_id=eid)
        assert AnnouncedOpeningMain.model_validate_json(binding.model_dump_json()) == binding
        submitted = _submitted(repo, source)
        fingerprints = _commit_original_slots(server, source, path)
        _check_persisted_slots(repo, fingerprints, submitted)
        with pytest.raises(ValueError, match="UNREVIEWED_APPLICATION"):
            saved_opening_entry_slot(
                repo, source.model_copy(update={"actions": source.actions[1:], "professionals": source.professionals[1:]}),
                **SCOPE, week=entry_position(CLOCK, -2), decision_slot_ordinal=1,
            )
        with pytest.raises(ValueError, match="Missing or duplicate historical Entry decisions"):
            saved_opening_entry_slot(repo, source, **SCOPE, week=entry_position(CLOCK, -1), decision_slot_ordinal=2)
        for ordinal in (-2, -1):
            assert binding.public_at(entry_position(CLOCK, ordinal), play=play) == {
                "event_id": eid, "window": "main", "ranking": None,
            }
        changed = binding.timing.model_copy(update={"main_duration_weeks": 4})
        with pytest.raises(ValueError, match="Opening notice differs"):
            binding.model_copy(update={"timing": changed}).verify(
                **SCOPE, event_id=eid, version=source.selections[0].edition.schedule_fingerprint, play=play,
            )
        assert saved_opening_publication(repo, source, **SCOPE, event_id=eid) is None
        execute(server, command(inspect(server), "transition", name="open-third"))
        assert saved_opening_publication(repo, source, **SCOPE, event_id=eid) is None
        save_tour(server)
    with ApiServer(database_url=db) as server:
        repo = server.app.state.runtime.repository
        before = dump(path)
        _check_persisted_slots(repo, fingerprints, submitted)
        assert _submitted(repo, source.model_copy(update={"actions": source.actions[::-1]})) == submitted
        snapshot = saved_opening_publication(repo, source, **SCOPE, event_id=eid)
        assert snapshot.week.week == 3 and snapshot.policy == LATER
        assert snapshot.model_dump(mode="json") == inspect(server)["state"]["rankings"][-1]
        assert dump(path) == before
