"""Reviewed W1 route uses real canonical plans but cannot activate a runtime."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from beta_engine.application.fax_opening_draw import DRAWS
from beta_engine.application.fax_opening_history import CALENDAR, document
from beta_engine.application.pre_alpha_fax_reference_opening import with_opening_plan
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
)
from beta_engine.experiment_gen2 import saved_draw
from beta_engine.experiment_gen2.l5store import FAX_SETUP_SCHEMA
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from tests.experiment_gen2.test_fax_setup_draw import _draw_source
from tests.infrastructure import test_fax_reference_player_draw as fixtures

_HEADS = (("activation", "a" * 64), ("first-save", "b" * 64), ("second-save", "c" * 64))
_SCOPE = {"run_id": "run", "branch_id": "branch"}


@pytest.fixture
def w1(monkeypatch):
    request, builder = _draw_source()
    world = builder.world_adapter.build_document.return_value
    calendar = builder.calendar_adapter.build_document.return_value
    calendar = with_opening_plan(world, calendar, request.opening_plan)
    expected_ids = tuple(request.opening_plan["edition_ids"])
    records = []
    for index, eid in enumerate(expected_ids):
        row = next(e for e in calendar.entities if e.source_entity_id == eid)
        event = SeasonCalendarEvent.model_validate(row.payload)
        with monkeypatch.context() as context:
            players = tuple(f"test-{index}-{pid}" for pid in fixtures.PLAYERS)
            context.setattr(fixtures, "PLAYERS", players)
            inputs = fixtures.in_memory_input(event, fixtures.ranking_snapshot(players))
        draw = TournamentDrawAuthorityBuilder.build(
            draw_input=inputs, command_id="draw"
        )
        records.append(
            {
                "schema_version": "fax_opening_draw.v1",
                "record_id": f"draw-{eid}",
                "draw_input": inputs.model_dump(mode="json"),
                "draw": draw.model_dump(mode="json"),
            }
        )
    # Reverse Draw Package rows to prove iteration follows the approved plan.
    draw_document = document(DRAWS, tuple(reversed(records)), {"fixture": True})
    packages = snapshot_new_run_packages((world, calendar, draw_document), **_SCOPE)
    clock = RunCalendar.fax_default()
    week = RunWeekPosition(calendar=clock, season_index=0, week=1)
    root = SimpleNamespace(
        **_SCOPE,
        week=week,
        schema_version="fax_sporting_root.v1",
        package_fingerprint=packages.fingerprint,
    )
    root.model_dump = lambda **_: {
        "schema_version": root.schema_version,
        "package_fingerprint": root.package_fingerprint,
    }
    signed = SimpleNamespace(
        **_SCOPE,
        week=week,
        editions=(),
        slot_cursor=0,
        checkpoint_fingerprint="e" * 64,
    )
    runtime = SimpleNamespace(
        **_SCOPE,
        clock=clock,
        pointer_id="branch",
        saved=SimpleNamespace(competition_root=root),
        summary={"facts": {}},
        payload={
            "content": {
                "run_package_state": {
                    "fingerprint": packages.fingerprint,
                    "state": packages.model_dump(mode="json"),
                }
            }
        },
        _native_inputs=lambda: ("test-life", None),
    )
    _save(runtime, signed, 0, packages.fingerprint, draw_document.source_fingerprint)
    assert calendar.package_id == CALENDAR
    return runtime, packages, expected_ids


def _save(runtime, signed, index, packages_fp=None, draw_fp=None):
    rid, root = _HEADS[index]
    runtime.head_id, runtime.head_root = rid, root
    runtime.pending = ()
    runtime.state = runtime.signed = signed
    scope = {k: getattr(runtime, k) for k in _SCOPE}
    runtime.header = {
        **scope,
        "revision_id": rid,
        "sporting_branch_id": scope["branch_id"],
        "payload_schema_version": FAX_SETUP_SCHEMA,
        "checkpoint_fingerprint": signed.checkpoint_fingerprint,
        "tour_fingerprint": str(index + 1) * 64,
    }
    prior = getattr(runtime, "_authenticated_fax_w1_draw", None)
    runtime._authenticated_fax_w1_draw = saved_draw.AuthenticatedFaxW1Draw(
        **scope,
        head=(rid, root),
        clock=runtime.clock,
        checkpoint_fingerprint=signed.checkpoint_fingerprint,
        tour_fingerprint=runtime.header["tour_fingerprint"],
        package_fingerprint=packages_fp or prior.package_fingerprint,
        draw_package_fingerprint=draw_fp or prior.draw_package_fingerprint,
        signed=signed,
        competition_root=runtime.saved.competition_root,
        allowed_review_heads=_HEADS[: index + 1],
    )


def _signed_edition(plan):
    return SimpleNamespace(
        edition=SimpleNamespace(edition_id=plan.source.source_event.event_id),
        canonical_binding=NativeCanonicalDrawBinding.from_plan(
            plan, saved_draw.reviewed_schedule(plan.source)
        ),
        draw=plan.source.draw,
    )


def test_reviewed_real_w1_plans_require_each_separate_signed_save(w1):
    runtime, packages, (first, second) = w1
    assert saved_draw.has_saved_draw_sources(runtime)
    assert [row["event_id"] for row in saved_draw.adoption_inputs(runtime)] == [
        first,
        second,
    ]
    with pytest.raises(ValueError, match="due FAX Draws before play"):
        saved_draw.require_signed_draws(runtime)
    plan = saved_draw.plan_for(runtime, first, "2000/2001", packages)
    assert (plan.source_saved_revision_id, plan.source_saved_content_hash) == _HEADS[0]
    with pytest.raises(ValueError, match="reviewed common Q/Main slots"):
        saved_draw.SavedDrawService(
            runtime, SimpleNamespace(data={"event_id": first, "schedule": {}})
        )
    one = _signed_edition(plan)
    runtime.state = SimpleNamespace(**(vars(runtime.signed) | {"editions": (one,)}))
    runtime.pending = ("adopted in Draft",)
    assert saved_draw.required_draws(runtime) == (first, second)
    with pytest.raises(ValueError, match="clean Saved Tour"):
        saved_draw.eligible_sources(runtime)
    _save(runtime, runtime.state, 1)
    assert saved_draw.required_draws(runtime) == (second,)
    assert [row["event_id"] for row in saved_draw.adoption_inputs(runtime)] == [second]
    with pytest.raises(ValueError, match="before play"):
        saved_draw.require_signed_draws(runtime)
    plan = saved_draw.plan_for(runtime, second, "2000/2001", packages)
    assert (plan.source_saved_revision_id, plan.source_saved_content_hash) == _HEADS[1]
    two = _signed_edition(plan)
    runtime.state = SimpleNamespace(**(vars(runtime.signed) | {"editions": (one, two)}))
    runtime.pending = ("adopted in Draft",)
    assert saved_draw.required_draws(runtime) == (second,)
    _save(runtime, runtime.state, 2)
    assert not saved_draw.required_draws(runtime)
    saved_draw.require_signed_draws(runtime)
    assert saved_draw.adoption_inputs(runtime) == []
    with pytest.raises(ValueError, match="not due"):
        saved_draw.plan_for(runtime, first, "2000/2001", packages)


def test_persisted_facts_alone_cannot_open_reviewed_w1_provider(w1):
    runtime, _, _ = w1
    runtime.summary["facts"] = {
        "root_prefix_verified": True,
        "native_fax_activation": {"verified": True, "package": "native"},
    }
    runtime.header["payload_schema_version"] = "older_archive"
    proof = runtime._authenticated_fax_w1_draw
    del runtime._authenticated_fax_w1_draw
    assert not saved_draw.has_saved_draw_sources(runtime)
    with pytest.raises(ValueError, match="authenticated migration"):
        saved_draw.eligible_sources(runtime)
    runtime.summary["facts"][saved_draw.KEY] = {"foreign": {}}
    runtime.summary["facts"]["native_creation"] = {}
    with pytest.raises(ValueError, match="native custom Tour"):
        saved_draw.eligible_sources(runtime)
    runtime.header["payload_schema_version"] = FAX_SETUP_SCHEMA
    runtime.summary["facts"]["_authenticated_fax_w1_draw"] = proof
    with pytest.raises(G2IntegrityError, match="authenticated native FAX activation"):
        saved_draw.has_saved_draw_sources(runtime)


@pytest.mark.parametrize(
    "change", ["head", "branch", "clock", "package", "draw", "slot", "later"]
)
def test_w1_review_fails_closed_outside_exact_saved_scope(w1, change):
    runtime, _, _ = w1
    proof = runtime._authenticated_fax_w1_draw
    if change == "head":
        runtime.head_root = "0" * 64
    elif change == "branch":
        runtime.pointer_id = "fork"
    elif change == "clock":
        runtime.clock = RunCalendar.fax_default(season_count=51)
    elif change == "package":
        runtime.payload["content"]["run_package_state"]["fingerprint"] = "0" * 64
    elif change == "draw":
        runtime._authenticated_fax_w1_draw = replace(
            proof, draw_package_fingerprint="0" * 64
        )
    elif change == "slot":
        runtime.signed.slot_cursor = 1
    else:
        runtime.signed.week = runtime.signed.week.model_copy(update={"week": 2})
        assert saved_draw.required_draws(runtime) == ()
    with pytest.raises(ValueError, match="Saved|source|W1|Branch|approved"):
        saved_draw.eligible_sources(runtime)


@pytest.mark.parametrize("change", ["binding_head", "schedule", "unattested_signed"])
def test_w1_play_gate_rejects_malformed_signed_draw_binding(w1, change):
    runtime, packages, (first, _) = w1
    plan = saved_draw.plan_for(runtime, first, "2000/2001", packages)
    authority = _signed_edition(plan)
    signed = SimpleNamespace(**(vars(runtime.signed) | {"editions": (authority,)}))
    if change == "unattested_signed":
        runtime.signed = signed
        with pytest.raises(G2IntegrityError, match="authenticated Saved owner"):
            saved_draw.required_draws(runtime)
        return
    binding = authority.canonical_binding
    if change == "binding_head":
        binding = binding.model_copy(update={"saved_content_hash": "0" * 64})
        expected = "unverified source head"
    else:
        shifted = binding.schedule.model_copy(update={"main": (4, 5, 6, 7, 9)})
        binding = binding.model_copy(update={"schedule": shifted})
        expected = "original reviewed source"
    authority.canonical_binding = binding
    _save(runtime, signed, 1)
    with pytest.raises(G2IntegrityError, match=expected):
        saved_draw.require_signed_draws(runtime)


def _request_data(plan):
    return {
        "season": str(plan.source.source_event.season),
        "event_id": plan.source.source_event.event_id,
        "source_plan_fingerprint": plan.fingerprint,
        "schedule": saved_draw.reviewed_schedule(plan.source).model_dump(mode="json"),
    }


def test_dedup_preserves_review_rows_and_rederives_first_and_second_draw_per_call(
    w1, monkeypatch
):
    from collections import Counter

    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.ledger import u_text

    runtime, packages, (first, second) = w1
    old_first = saved_draw.plan_for(runtime, first, "2000/2001", packages)
    signed = SimpleNamespace(
        **(vars(runtime.signed) | {"editions": (_signed_edition(old_first),)})
    )
    _save(runtime, signed, 1)
    old_second = saved_draw.plan_for(runtime, second, "2000/2001", packages)
    counters = Counter()
    read = saved_draw._w1_saved_source
    seen = []

    for key in ("_require_clean_review", "_w1_opening", "_w1_due"):
        original = getattr(saved_draw, key)

        def tracked(*args, original=original, key=key, **kwargs):
            counters[key] += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(saved_draw, key, tracked)

    def read_source(current, eid, season):
        seen.append((eid, current.head_id, current.head_root))
        return read(current, eid, season)

    monkeypatch.setattr(saved_draw, "_w1_saved_source", read_source)
    expected_data = _request_data(old_second)
    preview_rows = saved_draw.adoption_inputs(runtime)
    assert u_text(preview_rows) == u_text([expected_data])
    assert counters == {"_require_clean_review": 1, "_w1_opening": 1, "_w1_due": 1}
    expected_reads = [(first, *_HEADS[1]), (second, *_HEADS[1])]
    assert seen == expected_reads

    command = CalendarTourCommand(
        action="adopt-saved-draw",
        command_id="commit-2",
        expected_saved_head=runtime.head_id,
        expected_checkpoint_fingerprint=runtime.signed.checkpoint_fingerprint,
        data=preview_rows[0],
        operator_label="control",
        audit_reason="Exact draw preparation",
    )
    service = saved_draw.SavedDrawService(runtime, command)
    assert counters == {"_require_clean_review": 2, "_w1_opening": 2, "_w1_due": 2}
    assert seen == expected_reads * 2
    assert service.inputs[2] == old_second
    assert u_text(service.inputs[2].model_dump(mode="json")) == u_text(
        old_second.model_dump(mode="json")
    )
    assert u_text(command.data) == u_text(_request_data(service.inputs[2]))


@pytest.mark.parametrize(
    "change", ["working", "stale", "foreign", "tampered_binding", "tampered_schedule"]
)
def test_dedup_preparation_reauthenticates_after_previous_review(w1, change):
    runtime, packages, (first, _) = w1
    first_plan = saved_draw.plan_for(runtime, first, "2000/2001", packages)
    authority = _signed_edition(first_plan)
    signed = SimpleNamespace(**(vars(runtime.signed) | {"editions": (authority,)}))
    _save(runtime, signed, 1)
    (review,) = saved_draw.adoption_inputs(runtime)
    if change == "working":
        runtime.pending = ("unsaved",)
        expected = "clean Saved Tour"
    elif change == "stale":
        runtime.head_root = "0" * 64
        expected = "authenticated Saved owner"
    elif change == "foreign":
        runtime.pointer_id = "foreign"
        expected = "original sporting Branch"
    elif change == "tampered_binding":
        binding = authority.canonical_binding
        authority.canonical_binding = binding.model_copy(
            update={
                "schedule": binding.schedule.model_copy(
                    update={"main": (4, 5, 6, 7, 9)}
                )
            }
        )
        expected = "original reviewed source"
    else:
        review["schedule"]["main"][-1] += 1
        expected = "reviewed common Q/Main slots"
    with pytest.raises((ValueError, G2IntegrityError), match=expected):
        saved_draw.SavedDrawService(runtime, SimpleNamespace(data=review))


def test_stock_adoption_still_rejects_tampered_fingerprint_from_optimized_preparation(
    w1,
):
    from beta_engine.application.native_canonical_draw_adoption import adopt_saved_draw

    runtime, _, _ = w1
    review = {
        **saved_draw.adoption_inputs(runtime)[0],
        "source_plan_fingerprint": "0" * 64,
    }
    command = SimpleNamespace(
        expected_saved_head=runtime.head_id, edition_id=None, data=review
    )
    service = saved_draw.SavedDrawService(runtime, command)
    ctx = (runtime.clock, None, None, None, runtime.saved, None, None)
    state = SimpleNamespace(schema_version="calendar_tour_authority.v5", **_SCOPE)
    with pytest.raises(ValueError, match="differs from its authenticated source"):
        adopt_saved_draw(None, ctx, state, command, replay_plan=service.inputs[2])
