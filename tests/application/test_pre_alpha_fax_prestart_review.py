"""Small synthetic history only. No FAX plan, Run or player data is installed."""

import json

import pytest

from beta_engine.application.fax_opening_review import review_evidence
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import (
    AppliedPackageVersion,
    PackageType,
    RunPackageEntity,
    RunPackageState,
    canonical_hash,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.prestart_entry import (
    BINDING,
    PrestartBinding,
    edition_version,
)
from beta_engine.domain.tournaments.prestart_participation import PrestartParticipation
from tests.api.test_prestart_eligibility import DecisionWindow, action, pro_record
from tests.api.test_prestart_entry import examples
from tests.domain.test_turn_pro_opening import opening

pytestmark = pytest.mark.pr_critical
EVENT = "FAX-ACCEPT-WT-003"


def _entity(index, key, kind, payload):
    item = RunPackageEntity(
        run_local_id=index,
        source_package_id="synthetic",
        source_package_version=1,
        source_package_fingerprint="e" * 64,
        source_entity_id=key,
        entity_kind=kind,
        scope="entry_history",
        payload=payload,
        source_baseline_fingerprint="0" * 64,
    )
    return item.model_copy(
        update={"source_baseline_fingerprint": item.content_fingerprint}
    )


def _players(at):
    life = opening(pros=("a", "b"))
    a, b = [
        p.model_copy(update={"tour_entry_week": at(0), "birth_year": 1984})
        for p in life.players
    ]
    life = type(life).model_validate_json(
        life.model_copy(update={"week": at(0), "players": (a, b)}).model_dump_json()
    )
    return life, a, b


def _approved_source(clock, life, at):
    entity = _entity(1, EVENT, "calendar.event.v1", {"event_level_overrides": {}})
    timing, notice, publication = examples(
        clock, life.run_id, life.branch_id, edition_version(entity), EVENT
    )
    timing.update(
        announcement=at(-7).model_dump(mode="json"),
        main_open=at(-6).model_dump(mode="json"),
        draw=at(0).model_dump(mode="json"),
    )
    notice.update(
        effective=timing["announcement"], timing_fingerprint=canonical_hash(timing)
    )
    publication.update(
        effective=at(-5).model_dump(mode="json"),
        completed_through=timing["main_open"],
        rows=[{"player_id": "a", "rank": 1, "points": 0}],
    )
    frozen = PrestartBinding.model_validate_json(
        json.dumps(
            {"timing": timing, "announcement": notice, "publication": publication}
        )
    )
    overrides = {"entry_timing": timing, BINDING: frozen.model_dump(mode="json")}
    return entity, timing, notice, publication, overrides


def _alter_actions(case, decisions, pros, publication):
    main, wc = decisions
    if case == "missing_pro":
        del pros["a"]
    elif case == "no_wc":
        decisions.pop()
    elif case == "other_edition":
        wc["event_id"] = "FAX-ACCEPT-WT-004"
    elif case == "future":
        main["known_publication_fingerprint"] = canonical_hash(publication)
    elif case == "policy":
        wc["policy_fingerprint"] = "c" * 64
    elif case == "wrong_window":
        main["action"] = "qualification"


def _alter_records(case, at, records, timing):
    notice, publication = records
    if case == "foreign":
        notice["branch_id"] = "elsewhere"
    elif case == "version":
        notice["edition_version"] = "a" * 64
    elif case == "short_notice":
        timing["announcement"] = timing["main_open"]
    elif case == "yw31":
        publication.update(
            effective=at(-6).model_dump(mode="json"),
            completed_through=at(-7).model_dump(mode="json"),
        )
    elif case == "ambiguous":
        records.append(dict(publication, record_id="second"))
    elif case == "rebound":
        publication["source_fingerprint"] = "c" * 64


def _review(case=""):
    clock = RunCalendar(61, 37, 2000, 1)

    def at(offset):
        return entry_position(clock, offset)

    life, a, b = _players(at)
    entity, timing, notice, publication, overrides = _approved_source(clock, life, at)
    main = action(a, life, DecisionWindow(at(-6), notice)) | {"event_id": EVENT}
    wc = action(b, life, DecisionWindow(at(-4), notice, "definitive_wc", publication)) | {
        "event_id": EVENT
    }
    records = [notice, publication]
    decisions = [main, wc]
    pros = {
        "a": pro_record(life, a, at(-5 if case == "late" else -6)),
        "b": pro_record(life, b, at(-3 if case == "late_wc" else -4)),
    }
    _alter_actions(case, decisions, pros, publication)
    _alter_records(case, at, records, timing)
    if case == "duplicate":
        second = DecisionWindow(at(-4), notice, "qualification", publication)
        decisions.append(action(a, life, second) | {"event_id": EVENT})
    entity = entity.model_copy(update={"payload": {"event_level_overrides": overrides}})
    sources = tuple(
        _entity(n, r["record_id"], r["schema_version"], r)
        for n, r in enumerate(records, 2)
    )
    state = RunPackageState(
        run_id=life.run_id,
        branch_id=life.branch_id,
        entities=(entity, *sources),
        package_versions=(
            AppliedPackageVersion(
                package_type=PackageType.CALENDAR,
                package_id="synthetic",
                source_version=1,
                source_fingerprint="e" * 64,
                provenance={},
            ),
        ),
    )
    return review_evidence(
        state,
        entity,
        at(1),
        life,
        TournamentEntryFieldCapacity(main_draw_size=2, wild_card_slots=1),
        [PrestartParticipation.model_validate_json(json.dumps(d)) for d in decisions],
        pros,
    )


def test_separate_synthetic_publication_and_dated_decisions():
    report = _review()
    assert report["required_publication"]["year_week"] == 32
    assert report["publication_fingerprint"]
    assert report["evidence_issues"] == []


@pytest.mark.parametrize(
    ("case", "issue"),
    [
        ("late", "turn_pro_invalid_at_action"),
        ("late_wc", "turn_pro_invalid_at_action"),
        ("missing_pro", "turn_pro_missing"),
        ("no_wc", "wc_nominations_missing"),
        ("foreign", "announcement_missing"),
        ("version", "announcement_missing"),
        ("other_edition", "wc_nominations_missing"),
        ("short_notice", "prestart_timing_invalid"),
        ("yw31", "ranking_publication_missing"),
        ("ambiguous", "historical_records_invalid_or_ambiguous"),
        ("rebound", "historical_binding_mismatch"),
        ("future", "participation_evidence_mismatch"),
        ("policy", "participation_evidence_mismatch"),
        ("wrong_window", "application_outside_window"),
        ("duplicate", "duplicate_application"),
    ],
)
def test_reject_incomplete_or_substituted_evidence(case, issue):
    assert _review(case)["evidence_issues"] == [issue]


def test_following_birthday_is_evaluated_at_play_with_the_stored_policy():
    from types import SimpleNamespace

    from beta_engine.application.fax_opening_history import _active_at_play

    clock = RunCalendar(61, 37, 2000, 1)
    player = SimpleNamespace(birth_year=1954, birth_year_week=39)
    policy = SimpleNamespace(automatic_retirement_age=46)
    gold = SimpleNamespace(calendar_year=2000, year_week=38)
    platinum = SimpleNamespace(calendar_year=2000, year_week=39)
    assert _active_at_play(player, gold, clock, policy)
    assert not _active_at_play(player, platinum, clock, policy)
    assert _active_at_play(
        player, platinum, clock, SimpleNamespace(automatic_retirement_age=47)
    )


def test_stored_following_version_is_exact_and_keeps_old_draws_replayable():
    from types import SimpleNamespace

    from beta_engine.application.fax_opening_history import (
        _FOLLOWING_V1,
        FOLLOWING,
        HISTORY,
        following_plan,
    )

    def stored(config):
        version = SimpleNamespace(package_id=HISTORY, provenance={"following": config})
        return SimpleNamespace(package_versions=(version,))

    for plan in (_FOLLOWING_V1, FOLLOWING):
        assert following_plan(stored(dict(plan))) == plan
    with pytest.raises(ValueError, match="Unreviewed"):
        following_plan(stored(dict(FOLLOWING, entry_availability="disabled")))


def test_shared_official_is_one_week_even_if_editions_arrive_out_of_order():
    from beta_engine.application.fax_native_opening import _latest_publication
    from beta_engine.domain.tournaments.prestart_entry import OfficialPublication

    clock = RunCalendar.fax_default()
    _, _, raw = examples(clock, "run", "branch", "a" * 64, EVENT)

    def publication(yw):
        return OfficialPublication.model_validate_json(
            json.dumps(
                dict(
                    raw,
                    record_id=f"pub-{yw}",
                    effective=entry_position(clock, yw - 37).model_dump(mode="json"),
                    completed_through=entry_position(clock, yw - 38).model_dump(
                        mode="json"
                    ),
                )
            )
        )

    first, shared, last = map(publication, (33, 34, 35))
    chain = [first, shared, publication(34), last]
    assert _latest_publication(chain) == _latest_publication(reversed(chain)) == last
    changed = shared.model_copy(update={"source_fingerprint": "1" * 64})
    with pytest.raises(ValueError, match="Conflicting"):
        _latest_publication([first, shared, changed, last])
    with pytest.raises(ValueError, match="Missing weekly"):
        _latest_publication([first, last])


def test_missing_draws_belong_to_the_saved_history_only():
    from types import SimpleNamespace

    from beta_engine.application.fax_native_opening import missing_opening_editions
    from beta_engine.application.fax_opening_history import (
        _FOLLOWING_V1,
        FOLLOWING,
        HISTORY,
        SEVEN,
    )

    def missing(plan):
        version = {"package_id": HISTORY, "provenance": {"following": plan}}
        package = {"entities": [], "package_versions": [version]}
        payload = {"content": {"run_package_state": {"state": package}}}
        state = SimpleNamespace(
            week=entry_position(RunCalendar.fax_default(), 2), editions=()
        )
        return missing_opening_editions(state, payload)

    assert missing(_FOLLOWING_V1) == missing(FOLLOWING) == []
    assert missing(SEVEN) == ["FAX-ACCEPT-WT-005", "FAX-ACCEPT-WT-006"]
    with pytest.raises(ValueError, match="Unreviewed"):
        missing(dict(SEVEN, editions=FOLLOWING["editions"]))
