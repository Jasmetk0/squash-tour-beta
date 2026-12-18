"""Small schema/owner checks; real Entry and MatchEngine evidence is in HTTP acceptance."""

from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_qmain import (
    ADOPT, BINDING, KIND, NativeQMainSpec, verify_live_sources,
)


def settings():
    clock = {"schema_version": "run_calendar.v1", "weeks_per_year": 61,
             "season_start_year_week": 37, "start_year": 2030, "season_count": 2}
    return {
        "schema_version": KIND, "edition_id": "synthetic-qmain", "name": "Generated Cup",
        "week": {"calendar": dict(clock), "season_index": 0, "week": 4},
        "announcement_week": {"calendar": dict(clock), "season_index": 0, "week": 3},
        "seed": 891, "qualification_slots": [1], "main_slots": [2, 3, 4],
        "point_table": {
            "champion": 100, "finalist": 60, "semifinal": 30, "quarterfinal": 15,
            "qualification_winner": 7, "qualification_final": 2,
        },
    }


@pytest.mark.parametrize("damage", ["clock", "overlap", "rounds", "points", "bool", "name", "announce"])
def test_synthetic_pilot_profile_requires_exact_supported_sporting_shape(damage):
    payload = settings()
    match damage:
        case "clock":
            for key in ("week", "announcement_week"):
                payload[key]["calendar"]["weeks_per_year"] = 52
        case "overlap":
            payload["main_slots"][0] = 1
        case "rounds":
            payload["main_slots"].pop()
        case "points":
            payload["point_table"].pop("qualification_final")
        case "bool":
            payload["point_table"]["qualification_final"] = False
        case "name":
            payload["edition_id"] = "real-atp-edition"
        case "announce":
            payload["announcement_week"]["week"] = 4
    with pytest.raises(ValueError):
        NativeQMainSpec.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize("damage", [
    None, "foreign_owner", "foreign_head", "changed_package", "wrong_geometry", "changed_seed",
    "wrong_expected_head", "wrong_entrants", "unconfirmed", "receipt_plan",
])
def test_live_synthetic_binding_is_checked_against_owned_package_and_exact_reviewed_receipt(damage):
    spec = NativeQMainSpec.model_validate_json(json.dumps(settings()))
    source = spec.source_event()
    players = tuple(f"p{i}" for i in range(10))
    stored_root, package_hash, plan_hash = "1" * 64, "2" * 64, "3" * 64
    inputs = SimpleNamespace(
        run_id="run", branch_id="source", draw_seed=spec.seed,
        direct_main_player_ids=players[:6], qualification_player_ids=players[6:],
        wild_card_player_ids=(),
    )
    binding = SimpleNamespace(
        schema_version=BINDING, source_event=source, calendar_projection_fingerprint=spec.fingerprint,
        run_package_state_fingerprint=package_hash, schedule=spec.schedule(), saved_revision_id="adoption-base",
        saved_content_hash=stored_root, draw_input=inputs, source_plan_fingerprint=plan_hash,
    )
    reviewed = dict(
        action="create-edition", command_id="adopt", edition_id=None, expected_saved_head="adoption-base",
        data={"schema_version": ADOPT, "edition_id": spec.edition_id, "player_ids": list(players)},
    )
    receipt = SimpleNamespace(command_id="adopt", request={
        "command": deepcopy(reviewed), "explicit_confirmation": True,
    }, result={"adopted_source_plan_fingerprint": plan_hash})
    authority = SimpleNamespace(
        edition=SimpleNamespace(edition_id=spec.edition_id), canonical_binding=binding, created_command_id="adopt",
        draft_promotion=None,
    )
    runtime = SimpleNamespace(
        run_id="run", branch_id="source", pointer_id="fork",
        # Direct adoption does not have a linked Edition Draft or scheduling proof.
        comp_texts={},
        state=SimpleNamespace(editions=(authority,), receipts=(receipt,)),
        cp=SimpleNamespace(competition_root=SimpleNamespace(package_fingerprint=package_hash)),
    )
    chain = [("later", "4" * 64, {}), ("adoption-base", stored_root, {})]
    match damage:
        case "foreign_owner":
            inputs.branch_id = runtime.pointer_id
        case "foreign_head":
            binding.saved_content_hash = "4" * 64
        case "changed_package":
            binding.run_package_state_fingerprint = "5" * 64
        case "wrong_geometry":
            source.wild_cards = 1
        case "changed_seed":
            inputs.draw_seed += 1
        case "wrong_expected_head":
            receipt.request["command"]["expected_saved_head"] = "later"
        case "wrong_entrants":
            receipt.request["command"]["data"]["player_ids"][-1] = "unowned"
        case "unconfirmed":
            receipt.request["explicit_confirmation"] = False
        case "receipt_plan":
            receipt.result["adopted_source_plan_fingerprint"] = "6" * 64
    if damage is None:
        verify_live_sources(runtime, spec, chain)
        # Closed receipt fallback reads the exact command, not the latest head.
        runtime.state.receipts = ()
        runtime.history_receipt = lambda command: receipt if command == "adopt" else None
        verify_live_sources(runtime, spec, chain)
    else:
        with pytest.raises(G2IntegrityError, match="Synthetic Q/Main"):
            verify_live_sources(runtime, spec, chain)


@pytest.mark.parametrize(("damage", "error"), [
    ("unsupported-width", "61-week ranking clock"),
    ("unsupported-base-year", "calendar_year"),
    ("unsupported-mapped-year", "calendar_year"),
    ("no-next-publication", "following publication week"),
])
def test_native_qmain_rejects_unsupported_source_during_creation_preview(damage, error):
    from beta_engine.application.run_calendar_initial_pool_preview_service import RunCalendarInitialPoolPreviewRequest
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity, PackageType
    from beta_engine.experiment_gen2.native_creation import _prepare
    from beta_engine.experiment_gen2.native_qmain import SCOPE

    payload = settings()
    clock = payload["week"]["calendar"]
    match damage:
        case "unsupported-width":
            clock["weeks_per_year"] = 52
        case "unsupported-base-year":
            clock["start_year"] = 1899
        case "unsupported-mapped-year":
            clock.update(start_year=2100, season_start_year_week=61)
        case "no-next-publication":
            payload["week"].update(season_index=1, week=61)
            payload["announcement_week"].update(season_index=1, week=60)
    payload["announcement_week"]["calendar"] = dict(clock)
    package = CanonicalPackageDocument(
        package_type=PackageType.CATEGORY, package_id="synthetic_qmain_preview", source_version=1,
        explicit_scope=(SCOPE,), entities=(PackageEntity(
            source_entity_id=payload["edition_id"], entity_kind=KIND, scope=SCOPE, payload=payload,
        ),),
    )
    setup = RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=16, seed=802,
    )
    # This is the exact read-only path shared by CLI Preview and confirmation.
    # An unplayable authored source must fail before producing an opening.
    with pytest.raises(ValueError, match=error):
        _prepare("Synthetic Q/Main preview", RunCalendar.from_metadata(clock), setup, package)


def configured_settings():
    payload = settings()
    payload.update(schema_version="native_qmain_edition.v2", geometry={
        "main_entrants": 8, "qualification_entrants": 4, "qualifier_spots": 2, "main_seed_count": 2,
    })
    for name in ("week", "announcement_week"):
        payload[name]["calendar"].update(weeks_per_year=52, season_start_year_week=1)
    return payload


def test_new_w52_geometry_does_not_change_legacy_w61_package_or_derived_source_bytes():
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.native_qmain import ConfiguredNativeQMainSpec

    historical = NativeQMainSpec.model_validate_json(json.dumps(settings()))
    # Frozen under the predecessor a924e97; both values bind signed history.
    assert historical.fingerprint == "6578092bc5db31e133a85482df0c437638452245feeb4df46330d12bb225a397"
    assert canonical_hash(historical.source_event().model_dump(mode="json")) == (
        "7a207448d52e3a3bdf2f26a3a9b3a227e4814e30fc886aa225233925cb223ecc"
    )
    neutral = ConfiguredNativeQMainSpec.model_validate_json(json.dumps(configured_settings()))
    assert neutral.shape.population == 10 and neutral.shape.standard_main_seeds == 2
    assert neutral.source_schema != historical.source_schema and neutral.binding_schema != historical.binding_schema
    assert neutral.source_event().template_id != historical.source_event().template_id
    legacy_w52 = configured_settings()
    del legacy_w52["geometry"]
    legacy_w52["schema_version"] = KIND
    with pytest.raises(ValueError, match="61-week ranking clock"):
        NativeQMainSpec.model_validate_json(json.dumps(legacy_w52))


@pytest.mark.parametrize(("damage", "error"), [
    ("unapproved-geometry", "Unsupported configured Q/Main geometry"),
    ("noncanonical-seeds", "canonical seeding rule"),
    ("unknown-switch", "Extra inputs"),
    ("wrong-qualification-slots", "cover every round"),
    ("unsupported-width", "supported W52 or W61"),
])
def test_configured_source_fail_closed_on_unreviewed_shape(damage, error):
    from beta_engine.experiment_gen2.native_qmain import ConfiguredNativeQMainSpec

    payload = configured_settings()
    match damage:
        case "unapproved-geometry":
            payload["geometry"]["qualification_entrants"] = 16
        case "noncanonical-seeds":
            payload["geometry"]["main_seed_count"] = 3
        case "unknown-switch":
            payload["geometry"]["wild_cards"] = 1
        case "wrong-qualification-slots":
            payload["qualification_slots"] = [5, 6]
            payload["main_slots"] = [7, 8, 9]
        case "unsupported-width":
            for name in ("week", "announcement_week"):
                payload[name]["calendar"]["weeks_per_year"] = 53
    with pytest.raises(ValueError, match=error):
        ConfiguredNativeQMainSpec.model_validate_json(json.dumps(payload))


def test_configured_w52_boundary_uses_actual_next_season_only_if_in_horizon():
    from beta_engine.experiment_gen2.native_qmain import ConfiguredNativeQMainSpec

    payload = configured_settings()
    payload["week"]["week"] = 52
    payload["announcement_week"]["week"] = 51
    spec = ConfiguredNativeQMainSpec.model_validate_json(json.dumps(payload))
    following = spec.week.calendar.position_at_ordinal(spec.week.ordinal + 1)
    assert (following.season_index, following.season_week) == (1, 1)
    for name in ("week", "announcement_week"):
        payload[name]["season_index"] = 1
    with pytest.raises(ValueError, match="following publication week"):
        ConfiguredNativeQMainSpec.model_validate_json(json.dumps(payload))


def test_configured_second_geometry_compiles_one_actual_four_player_q_section():
    from beta_engine.domain.tournaments.fax_reference_bracket_topology import build_configured_qmain_topology
    from beta_engine.experiment_gen2.native_qmain import ConfiguredNativeQMainSpec, _read_adoption

    payload = configured_settings()
    payload.update(
        geometry={"main_entrants": 4, "qualification_entrants": 4, "qualifier_spots": 1, "main_seed_count": 1},
        qualification_slots=[1, 2], main_slots=[3, 4],
    )
    del payload["point_table"]["quarterfinal"]
    payload["point_table"]["qualification_semifinal"] = 1
    spec = ConfiguredNativeQMainSpec.model_validate_json(json.dumps(payload))
    assert spec.shape.population == 7 and spec.shape.standard_main_seeds == 1
    topology = build_configured_qmain_topology(spec.source_event())
    assert len(topology.qualification_sections) == 1
    assert topology.qualification_sections[0].actual_match_count_if_fully_played == 3
    assert topology.main.actual_match_count_if_fully_played == 3
    assert set(topology.ranked_point_stages) == set(payload["point_table"])
    assert "quarterfinal" not in topology.ranked_point_stages
    command = {"schema_version": "native_qmain_adoption.v2", "edition_id": spec.edition_id,
               "player_ids": [f"p{i}" for i in range(7)]}
    assert _read_adoption(spec, command).player_ids == tuple(command["player_ids"])
    with pytest.raises(ValueError, match="entrant count differs"):
        _read_adoption(spec, {**command, "player_ids": [*command["player_ids"], "p8"]})
    for bad in (
        {**payload["point_table"], "quarterfinal": 15},
        {k: v for k, v in payload["point_table"].items() if k != "qualification_semifinal"},
    ):
        with pytest.raises(ValueError, match="exact descending Main and Qualification"):
            ConfiguredNativeQMainSpec.model_validate_json(json.dumps({**payload, "point_table": bad}))


def cross_week_settings():
    payload = configured_settings()
    payload.update(schema_version="native_qmain_edition.v3", geometry={
        "main_entrants": 4, "qualification_entrants": 4, "qualifier_spots": 1, "main_seed_count": 1,
    })
    payload["qualification_week"] = deepcopy(payload["week"])
    payload["week"]["week"] = 5
    payload["qualification_slots"] = [1, 2]
    payload["main_slots"] = [1, 2]
    payload["point_table"]["qualification_semifinal"] = 1
    del payload["point_table"]["quarterfinal"]
    return payload


def test_cross_week_uses_exact_signed_round_dates_and_allows_only_the_slot_numbers_to_repeat():
    from beta_engine.domain.tournaments.configured_qmain import cross_week_source_schedule
    from beta_engine.experiment_gen2.native_qmain import CrossWeekNativeQMainSpec

    spec = CrossWeekNativeQMainSpec.model_validate_json(json.dumps(cross_week_settings()))
    source = spec.source_event()
    schedule = cross_week_source_schedule(source)
    assert source.duration_in_season_weeks == 2 and schedule == spec.schedule()
    assert [r.chronological_key for r in (*schedule.qualification, *schedule.main)] == [
        (3, 1), (3, 2), (4, 1), (4, 2),
    ]
    broken = source.model_copy(update={"start_season_week": 3})
    with pytest.raises(ValueError, match="consecutive same-season W52 pilot"):
        cross_week_source_schedule(broken)


@pytest.mark.parametrize("damage", ["wrong-clock", "different-horizon", "gap", "same-week", "new-season", "announce-at-q"])
def test_cross_week_scope_rejects_broader_calendars_or_wrong_phase_windows(damage):
    from beta_engine.experiment_gen2.native_qmain import CrossWeekNativeQMainSpec

    payload = cross_week_settings()
    match damage:
        case "wrong-clock":
            for name in ("qualification_week", "week", "announcement_week"):
                payload[name]["calendar"]["weeks_per_year"] = 61
        case "different-horizon":
            payload["qualification_week"]["calendar"]["season_count"] = 3
        case "gap":
            payload["week"]["week"] = 6
        case "same-week":
            payload["week"]["week"] = 4
        case "new-season":
            payload["week"]["season_index"] = payload["announcement_week"]["season_index"] = 1
        case "announce-at-q":
            payload["announcement_week"]["week"] = 4
    with pytest.raises(ValueError, match="consecutive same-season W52 pilot"):
        CrossWeekNativeQMainSpec.model_validate_json(json.dumps(payload))


def _configured_pair_settings():
    first = configured_settings()
    first.update(
        edition_id="synthetic-pair-first",
        geometry={"main_entrants": 4, "qualification_entrants": 4, "qualifier_spots": 1, "main_seed_count": 1},
        qualification_slots=[1, 2], main_slots=[3, 4],
    )
    del first["point_table"]["quarterfinal"]
    first["point_table"]["qualification_semifinal"] = 1
    second = deepcopy(first)
    second.update(edition_id="synthetic-pair-second", seed=892)
    return first, second


def _pair_source(payloads):
    from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity, PackageType
    from beta_engine.experiment_gen2.native_qmain import SCOPE

    return CanonicalPackageDocument(
        package_type=PackageType.CATEGORY, package_id="synthetic_qmain_pair", source_version=1,
        explicit_scope=(SCOPE,), entities=tuple(PackageEntity(
            source_entity_id=p["edition_id"], entity_kind=p["schema_version"],
            entity_schema_version=int(p["schema_version"][-1]), scope=SCOPE, payload=p,
        ) for p in payloads),
    )


@pytest.mark.parametrize(("damage", "error"), [
    ("cross-week", "exactly two configured same-week W52 4/4/1 Editions"),
    ("geometry", "exactly two configured same-week W52 4/4/1 Editions"),
    ("play-week", "distinct IDs and exactly matching play and review weeks/slots"),
    ("review-week", "distinct IDs and exactly matching play and review weeks/slots"),
    ("slots", "distinct IDs and exactly matching play and review weeks/slots"),
    ("third-edition", "one Edition or one supported configured Q/Main pair"),
])
def test_configured_pair_preview_refuses_unreviewed_compositions(damage, error):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2.native_creation import _read_edition_document

    first, second = _configured_pair_settings()
    match damage:
        case "cross-week":
            second = {**cross_week_settings(), "edition_id": second["edition_id"]}
        case "geometry":
            second = {**configured_settings(), "edition_id": second["edition_id"]}
        case "play-week":
            second["week"]["week"] += 1
        case "review-week":
            second["announcement_week"]["week"] -= 1
        case "slots":
            second.update(qualification_slots=[1, 2], main_slots=[4, 5])
    payloads = (first, second)
    if damage == "third-edition":
        payloads += ({**first, "edition_id": "synthetic-pair-third"},)
    category = _pair_source(payloads)
    clock = RunCalendar.from_metadata(first["week"]["calendar"])
    with pytest.raises(ValueError, match=error):
        _read_edition_document(category.entities, clock, category.explicit_scope)


def test_configured_pair_preview_freezes_exact_members_and_requires_combined_population():
    from beta_engine.application.run_calendar_initial_pool_preview_service import RunCalendarInitialPoolPreviewRequest
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2.native_creation import _edition_evidence, _prepare, _read_edition_document

    first, second = _configured_pair_settings()
    category = _pair_source((second, first))
    clock = RunCalendar.from_metadata(first["week"]["calendar"])
    pair = _read_edition_document(category.entities, clock, category.explicit_scope)
    assert pair.population == 14 and pair.review_week.week == 2
    assert _edition_evidence(category, pair) == {
        "schema_version": "native_qmain_pair_source.v1",
        "package_id": category.package_id,
        "source_fingerprint": category.source_fingerprint,
        "editions": [
            {"edition_id": spec.edition_id, "edition_fingerprint": spec.fingerprint}
            for spec in pair.editions
        ],
    }
    assert tuple(spec.edition_id for spec in pair.editions) == (first["edition_id"], second["edition_id"])
    setup = RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=13, seed=802,
    )
    with pytest.raises(ValueError, match="enough generated players"):
        _prepare("Synthetic Q/Main pair preview", clock, setup, category)


def _two_season_payloads():
    first = _configured_pair_settings()
    second = deepcopy(first)
    for payload in second:
        payload["edition_id"] += "-year-two"
        payload["week"].update(season_index=1, week=5)
        payload["announcement_week"].update(season_index=1, week=4)
    return (*first, *second)


def _parsed_two_season(payloads):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2.native_creation import _read_edition_document

    category = _pair_source(payloads)
    clock = RunCalendar.from_metadata(payloads[0]["week"]["calendar"])
    return category, _read_edition_document(category.entities, clock, category.explicit_scope)


@pytest.mark.parametrize("damage", ["three-in-one", "wrong-play-week", "wrong-review-week", "third-year"])
def test_two_season_source_is_not_unbounded_composition(damage):
    payloads = _two_season_payloads()
    match damage:
        case "three-in-one":
            payloads[2]["week"]["season_index"] = payloads[2]["announcement_week"]["season_index"] = 0
        case "wrong-play-week":
            for payload in payloads[2:]:
                payload["week"]["week"] = 6
        case "wrong-review-week":
            for payload in payloads[2:]:
                payload["announcement_week"]["week"] = 3
        case "third-year":
            for payload in payloads:
                for key in ("week", "announcement_week"):
                    payload[key]["calendar"]["season_count"] = 3
            for payload in payloads[2:]:
                payload["week"]["season_index"] = payload["announcement_week"]["season_index"] = 2
    with pytest.raises(ValueError, match="two configured same-week W52|S1 W4 and S2 W5"):
        _parsed_two_season(payloads)


def test_two_season_manifest_and_review_scope_remain_separate_from_one_pair_wire():
    from beta_engine.experiment_gen2.native_creation import _edition_evidence
    from beta_engine.experiment_gen2.native_qmain import pair_review_blocker

    payloads = _two_season_payloads()
    category, spec = _parsed_two_season(tuple(reversed(payloads)))
    assert spec.population == 14  # the same eligible players can return next season
    assert [(group.review_week.season_index, group.review_week.week) for group in spec.groups] == [(0, 2), (1, 3)]
    result = _edition_evidence(category, spec)
    assert result["schema_version"] == "native_qmain_two_season_source.v1"
    assert result["package_id"] == category.package_id and result["source_fingerprint"] == category.source_fingerprint
    assert [
        (group["season_index"], [member["edition_id"] for member in group["editions"]])
        for group in result["groups"]
    ] == [(0, [p["edition_id"] for p in payloads[:2]]), (1, [p["edition_id"] for p in payloads[2:]])]
    for group in spec.groups:
        first, second = group.editions
        authority = SimpleNamespace(edition=first)
        runtime = SimpleNamespace(
            native_qmain=spec, state=SimpleNamespace(week=group.review_week, editions=(authority,)),
            signed=SimpleNamespace(editions=()),
        )
        assert pair_review_blocker(runtime).endswith(first.edition_id + "," + second.edition_id)
        runtime.signed.editions = (authority,)
        assert pair_review_blocker(runtime).endswith(":" + second.edition_id)
        runtime.signed.editions = (authority, SimpleNamespace(edition=second))
        assert pair_review_blocker(runtime) is None


def test_two_season_cold_read_requires_exact_previous_approvals_even_after_compaction():
    from beta_engine.experiment_gen2.native_qmain import _authorities

    _, spec = _parsed_two_season(_two_season_payloads())
    first_year, second_year = spec.groups
    ids_read = []
    archive = {source.edition_id: SimpleNamespace(edition=source) for source in first_year.editions}

    def history(edition_id):
        ids_read.append(edition_id)
        return archive.get(edition_id)

    state = SimpleNamespace(week=second_year.review_week, editions=())
    runtime = SimpleNamespace(state=state, history_edition=history)
    assert _authorities(runtime, spec) == tuple(archive.values())
    assert ids_read == [source.edition_id for source in first_year.editions]
    del archive[first_year.editions[0].edition_id]
    with pytest.raises(G2IntegrityError, match="required Saved approval"):
        _authorities(runtime, spec)
    state.week = first_year.review_week
    state.editions = (SimpleNamespace(edition=second_year.editions[0]),)
    with pytest.raises(G2IntegrityError, match="predates its exact review week"):
        _authorities(runtime, spec)


def _parse_mixed(payloads, *, campaign=False, varied=False):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import (
        CanonicalPackageDocument,
        PackageEntity,
        PackageType,
    )
    from beta_engine.experiment_gen2.native_creation import _read_edition_document
    from beta_engine.experiment_gen2.native_qmain import (
        MIXED_CAMPAIGN_SCOPE,
        MIXED_GEOMETRY_SCOPE,
        MIXED_SCOPE,
    )

    scope = MIXED_CAMPAIGN_SCOPE if campaign else MIXED_GEOMETRY_SCOPE if varied else MIXED_SCOPE
    package = CanonicalPackageDocument(
        package_type=PackageType.CATEGORY, package_id="synthetic_qmain_mixed_pair", source_version=1,
        explicit_scope=(scope,), entities=tuple(PackageEntity(
            source_entity_id=p["edition_id"], entity_kind=p["schema_version"],
            entity_schema_version=int(p["schema_version"][-1]), scope=scope, payload=p,
        ) for p in payloads),
    )
    clock = RunCalendar.from_metadata(payloads[0]["week"]["calendar"])
    return package, _read_edition_document(package.entities, clock, package.explicit_scope)


@pytest.mark.parametrize(("damage", "error"), [
    ("single", "exactly two owned Editions"),
    ("ordinary-twice", "one ordinary and one cross-week W52 4/4/1 Edition"),
    ("cross-twice", "one ordinary and one cross-week W52 4/4/1 Edition"),
    ("nonshared-qualification", "exactly matching Qualification and review slots"),
    ("different-review", "exactly matching Qualification and review slots"),
    ("different-play-week", "exactly matching Qualification and review slots"),
])
def test_explicit_mixed_scope_does_not_weaken_either_source(damage, error):
    ordinary, peer = _configured_pair_settings()
    cross = {**cross_week_settings(), "edition_id": peer["edition_id"]}
    sources = (ordinary, cross)
    match damage:
        case "single":
            sources = (ordinary,)
        case "ordinary-twice":
            sources = (ordinary, peer)
        case "cross-twice":
            sources = ({**cross, "edition_id": ordinary["edition_id"]}, cross)
        case "nonshared-qualification":
            ordinary.update(qualification_slots=[2, 3], main_slots=[4, 5])
        case "different-review":
            ordinary["announcement_week"]["week"] = 2
        case "different-play-week":
            ordinary["week"]["week"] = 5
    with pytest.raises(ValueError, match=error):
        _parse_mixed(sources)


def test_mixed_manifest_keeps_both_signed_sources_bound_after_ordinary_compaction():
    from beta_engine.experiment_gen2.native_creation import _edition_evidence
    from beta_engine.experiment_gen2.native_qmain import _authorities

    ordinary, peer = _configured_pair_settings()
    cross = {**cross_week_settings(), "edition_id": peer["edition_id"]}
    package, spec = _parse_mixed((cross, ordinary))
    assert spec.cross_week and spec.population == 14 and spec.review_week.week == 2
    assert _edition_evidence(package, spec) == {
        "schema_version": "native_qmain_mixed_pair_source.v1",
        "package_id": package.package_id,
        "source_fingerprint": package.source_fingerprint,
        "editions": [
            {"edition_id": source.edition_id, "edition_fingerprint": source.fingerprint}
            for source in spec.editions
        ],
    }
    ordinary_spec, cross_spec = spec.editions
    cross_authority = SimpleNamespace(edition=cross_spec)
    archived_ordinary = SimpleNamespace(edition=ordinary_spec)
    runtime = SimpleNamespace(
        state=SimpleNamespace(week=cross_spec.week, editions=(cross_authority,)),
        history_edition={ordinary_spec.edition_id: archived_ordinary}.get,
    )
    assert _authorities(runtime, spec) == (cross_authority, archived_ordinary)
    runtime.history_edition = {}.get
    with pytest.raises(G2IntegrityError, match="required Saved approval"):
        _authorities(runtime, spec)


def test_original_qualification_slot_is_authorized_only_for_owned_mixed_sources():
    ordinary, peer = _configured_pair_settings()
    cross = {**cross_week_settings(), "edition_id": peer["edition_id"]}
    _, spec = _parse_mixed((cross, ordinary))

    def authority(source):
        binding = SimpleNamespace(
            schema_version=source.binding_schema, calendar_projection_fingerprint=source.fingerprint,
            schedule=source.schedule(),
        )
        return SimpleNamespace(edition=source, canonical_binding=binding)

    same, split = spec.editions
    a, b = authority(same), authority(split)
    q_slot = SimpleNamespace(week=same.week, number=1, authorities=(a, b))
    assert spec.owns_shared_slot(q_slot)
    q_slot.number = 3  # same-week Main is not a shared Qualification slot
    assert not spec.owns_shared_slot(q_slot)
    q_slot.number = 1
    assert not spec.owns_shared_slot(SimpleNamespace(week=split.week, number=1, authorities=(a, b)))
    b.canonical_binding.calendar_projection_fingerprint = "0" * 64
    assert not spec.owns_shared_slot(q_slot)


def _mixed_campaign_settings(weeks=(4, 20, 51)):
    sources = []
    ordinary, peer = _configured_pair_settings()
    cross = {**cross_week_settings(), "edition_id": peer["edition_id"]}
    for index, q_week in enumerate(weeks):
        a, b = deepcopy((ordinary, cross))
        for payload in (a, b):
            payload["edition_id"] += f"-group-{index}"
            payload["announcement_week"]["week"] = q_week - 1
        a["week"]["week"] = q_week
        b["week"]["week"] = q_week + 1
        b["qualification_week"]["week"] = q_week
        sources.extend((a, b))
    return sources


@pytest.mark.parametrize(("damage", "error"), [
    ("five", "exactly six owned Editions"),
    ("overlap", "before the next pair review"),
    ("wrong-season", "one first W52 season"),
])
def test_mixed_campaign_requires_disjoint_owned_review_windows(damage, error):
    settings = _mixed_campaign_settings((4, 6, 51) if damage == "overlap" else (4, 20, 51))
    if damage == "five":
        settings.pop()
    elif damage == "wrong-season":
        for payload in settings[2:4]:
            for key in ("week", "announcement_week", "qualification_week"):
                if key in payload:
                    payload[key]["season_index"] = 1
    with pytest.raises(ValueError, match=error):
        _parse_mixed(settings, campaign=True)


def test_mixed_campaign_seals_all_six_authorities_in_chronological_groups():
    from beta_engine.experiment_gen2.native_creation import _edition_evidence

    settings = _mixed_campaign_settings()
    package, campaign = _parse_mixed(tuple(reversed(settings)), campaign=True)
    assert campaign.cross_week and campaign.configured and campaign.population == 14
    assert len(campaign.editions) == 6 and len(campaign.groups) == 3
    manifest = _edition_evidence(package, campaign)
    assert manifest["schema_version"] == "native_qmain_mixed_campaign_source.v1"
    assert manifest["source_fingerprint"] == package.source_fingerprint
    assert [g["review_week"]["week"] for g in manifest["groups"]] == [2, 18, 49]
    assert [e["edition_id"] for g in manifest["groups"] for e in g["editions"]] == [
        item["edition_id"] for item in settings
    ]
    assert len({e["edition_fingerprint"] for g in manifest["groups"] for e in g["editions"]}) == 6


def test_mixed_geometry_preserves_original_scope_and_requires_exact_interleaving():
    from beta_engine.experiment_gen2.native_creation import _edition_evidence

    ordinary = {**configured_settings(), "edition_id": "synthetic-pair-first"}
    cross = {**cross_week_settings(), "edition_id": "synthetic-pair-second"}
    with pytest.raises(ValueError, match="differs from its reviewed mixed geometry"):
        _parse_mixed((ordinary, cross))

    package, varied = _parse_mixed((ordinary, cross), varied=True)
    assert varied.population == 17
    assert _edition_evidence(package, varied)["schema_version"] == "native_qmain_mixed_geometry_pair_source.v1"
    regular, deferred = varied.editions
    assert regular.shape.standard_main_seeds == 2 and deferred.shape.standard_main_seeds == 1

    def authority(source):
        binding = SimpleNamespace(
            schema_version=source.binding_schema, calendar_projection_fingerprint=source.fingerprint,
            schedule=source.schedule(),
        )
        return SimpleNamespace(edition=source, canonical_binding=binding)

    frozen = (authority(regular), authority(deferred))
    for number, shared in ((1, True), (2, True), (3, False)):
        assert varied.owns_shared_slot(
            SimpleNamespace(week=regular.week, number=number, authorities=frozen),
        ) is shared
    cross["qualification_slots"] = [1, 3]
    with pytest.raises(ValueError, match="shared Q/Q and Main/Q slots"):
        _parse_mixed((ordinary, cross), varied=True)
