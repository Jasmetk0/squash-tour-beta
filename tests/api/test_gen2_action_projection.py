"""Focused projection/HTTP dispatch checks; no career server or disk fixture."""
import asyncio
import json
from contextlib import nullcontext
from types import SimpleNamespace

from pydantic import BaseModel, field_serializer

from beta_engine.api import gen2_admin
from beta_engine.api.gen2_managed_admin import READ_MANUAL, READ_TOUR, WRITE_TOUR
from beta_engine.application.calendar_tour_service import (
    CalendarTourService,
    _inspection_state_fields,
)
from beta_engine.experiment_gen2 import (
    native_auto_entry,
    native_draft_recovery_status,
    native_entry_portfolio,
    native_qmain,
)


class _Ranking(BaseModel):
    week: int
    rows: tuple[str, ...]

    @field_serializer("rows")
    def serialize_rows(self, rows):
        serialized.append(("ranking", self.week))
        return rows


class _State(BaseModel):
    schema_version: str = "calendar_tour_authority.v1"
    week: int
    rankings: tuple[_Ranking, ...]
    receipts: tuple[str, ...]
    transitions: tuple[str, ...]

    @field_serializer("receipts", "transitions")
    def serialize_history(self, value, info):
        serialized.append(("history", info.field_name))
        return value


serialized = []


def test_projection_never_serializes_omitted_history_and_leaves_full_state_intact():
    state = _State(
        week=3,
        rankings=tuple(_Ranking(week=i, rows=(f"player-{i}",)) for i in (1, 2, 3)),
        receipts=("executed",),
        transitions=("week advanced",),
    )
    serialized.clear()
    original = _inspection_state_fields(state, action_projection=False)
    assert serialized == [
        ("ranking", 1), ("ranking", 2), ("ranking", 3),
        ("history", "receipts"), ("history", "transitions"),
    ]
    serialized.clear()
    projection = _inspection_state_fields(state, action_projection=True)
    assert serialized == [("ranking", 3)]
    assert projection == {
        "action_state": {"week": 3},
        "current_ranking": original["state"]["rankings"][-1],
    }
    assert _inspection_state_fields(state, action_projection=False) == original


def test_no_state_remains_explicitly_absent():
    assert _inspection_state_fields(None, action_projection=False) == {"state": None}
    assert _inspection_state_fields(None, action_projection=True) == {
        "action_state": None, "current_ranking": None,
    }


def test_action_route_is_read_only_and_scoped_to_managed_tour():
    path = "/calendar-tour/action-inspection"
    assert READ_TOUR.fullmatch(path)
    assert not WRITE_TOUR.fullmatch(path)
    assert not READ_MANUAL.fullmatch(path)
    assert not READ_TOUR.fullmatch(path + "/another-resource")


def test_native_action_route_strict_selectors_and_consistency_guard(tmp_path, monkeypatch):
    path = tmp_path / "dummy.sqlite"
    path.touch()
    monkeypatch.delenv("SQUASH_GEN2_READ_V2", raising=False)
    monkeypatch.setattr(gen2_admin, "check_store", lambda *args: {})
    app = gen2_admin.create_gen2_admin_app(path, "run", "pointer")
    events = []
    version = 10

    def inspect(*args, **kwargs):
        action = kwargs.get("action_projection", False)
        events.append(("inspect", action))
        return {
            "branch_id": "sporting-owner", "transition_blockers": ["lifecycle"],
            "saved_head_revision_id": "head", "draft_version": 2, "saved": False,
            **({"action_state": None} if action else {"state": None}),
        }

    def position(runtime):
        events.append(("position", version))
        return version

    def attach(runtime, view):
        nonlocal version
        events.append(("attach", view["branch_id"]))
        assert view["sporting_branch_id"] == "sporting-owner"
        if fail_closed:
            version += 1
        return {**view, "authenticated_evidence": True}

    for module, function in (
        (native_auto_entry, "pending"), (native_auto_entry, "draw_outcome"),
        (native_auto_entry, "withdrawal_options"), (native_entry_portfolio, "pending"),
        (native_entry_portfolio, "public_inspection"), (native_entry_portfolio, "admin_commitment_attention"),
        (native_qmain, "pair_review_blocker"), (native_draft_recovery_status, "admin_draft_recovery_status"),
    ):
        monkeypatch.setattr(module, function, lambda *args: None)

    monkeypatch.setattr(CalendarTourService, "_inspection_from_context", inspect)
    monkeypatch.setattr(gen2_admin, "_inspection_version", position)
    app.state.edition_history = SimpleNamespace(attach=attach)
    app.state.gen2 = SimpleNamespace(
        _check_head=lambda: events.append(("check-head",)),
        _step_scope=nullcontext, _patches=lambda _: nullcontext(),
        _ctx=lambda: None, mirror=SimpleNamespace(session=None), signed=None, state=None,
        branch_id="sporting-owner", pointer_id="pointer", cp=None, cp_fp=None,
        pending=[], comp_texts={},
    )
    fail_closed = False
    def request(target, method="GET"):
        path, _, query = target.partition("?")
        scope = {
            "type": "http", "asgi": {"version": "3.0"}, "method": method,
            "path": path, "query_string": query.encode(), "headers": [],
        }
        messages = []

        async def receive():
            return {"type": "http.request"}

        async def send(message):
            messages.append(message)

        asyncio.run(app(scope, receive, send))
        return messages[0]["status"], messages[1]["body"]

    full = "/admin/runs/run/branches/pointer/calendar-tour"
    compact = full + "/action-inspection"
    for query in ("?revision=other", "?projection=action&projection=full", "?empty"):
        assert request(compact + query)[0] == 422
    assert request(compact, "POST")[0] == 405
    assert not events

    status, baseline = request(full + "?ignored-as-before=1")
    assert status == 200
    expected = [("position", 10), ("check-head",), ("inspect", False),
                ("attach", "pointer"), ("position", 10)]
    assert events == expected
    events.clear()
    status, action = request(compact)
    assert status == 200
    assert events == [*expected[:2], ("inspect", True), *expected[3:]]
    body = json.loads(baseline)
    assert body.pop("state") is None
    assert json.loads(action) == {**body, "action_state": None}
    assert request(full) == (200, baseline)
    fail_closed = True
    status, rejected = request(compact)
    assert status == 409
    assert "Saved source changed during inspection" in json.loads(rejected)["detail"]["message"]
    assert "authenticated_evidence" not in json.loads(rejected)


def test_application_assembles_same_live_authority_and_blockers(monkeypatch):
    from beta_engine.application import calendar_tour_service

    state = _State(
        week=2,
        rankings=(_Ranking(week=2, rows=()),),
        receipts=("prior",),
        transitions=("prior",),
    )
    authority = SimpleNamespace(
        model_dump=state.model_dump, rankings=state.rankings, fingerprint="tour-fingerprint",
        week=SimpleNamespace(ordinal=2), editions=(),
    )
    monkeypatch.setattr(calendar_tour_service, "get_lifecycle", lambda *args, **kwargs: None)
    monkeypatch.setattr(CalendarTourService, "_transition_blockers", lambda *args, season=False, **kwargs: (
        ["season blocked"] if season else ["week blocked"]
    ))
    revision = SimpleNamespace(
        saved_head_revision_id="saved-head", working_draft=SimpleNamespace(draft_version=4),
    )
    checkpoint = SimpleNamespace(schema_version="calendar_sporting_checkpoint.v13", tournaments=(), players=())
    context = (
        SimpleNamespace(to_metadata=lambda: {"weeks_per_year": 52}), revision,
        SimpleNamespace(players=()), None, checkpoint, checkpoint, None,
    )
    inputs = (None, "run", "branch", context, authority, None, {
        id(checkpoint): (checkpoint, "checkpoint-fingerprint"),
    })
    service = CalendarTourService(None)
    full = service._inspection_from_context(*inputs)
    compact = service._inspection_from_context(*inputs, action_projection=True)
    assert full["schema_version"] == "calendar_tour_inspection.v1"
    assert compact["schema_version"] == "gen2_calendar_tour_action_inspection.v1"
    assert compact["saved_head_revision_id"] == "saved-head"
    assert compact["draft_version"] == 4
    assert compact["tour_fingerprint"] == "tour-fingerprint"
    assert compact["checkpoint_fingerprint"] == "checkpoint-fingerprint"
    assert compact["transition_blockers"] == ["week blocked"]
    assert compact["season_transition_blockers"] == ["season blocked"]
    assert compact["current_ranking"] == full.pop("state")["rankings"][-1]
    assert compact.pop("action_state") == {"week": 2}
    del compact["current_ranking"]
    assert compact == {**full, "schema_version": "gen2_calendar_tour_action_inspection.v1"}
