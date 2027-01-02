"""One-shot hand-over of a private Preview application. Real SQLite counters, isolated planner."""

import gc
import sqlite3
import weakref
from contextlib import closing
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from beta_engine.experiment_gen2 import prepared_application as sharing
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.private_copy import private_json_copy

pytestmark = pytest.mark.pr_critical


class Edition(BaseModel, frozen=True):
    edition_id: str
    entrants: list[str]


class Tour(BaseModel, frozen=True):
    schema_version: str = sharing.TOUR_SCHEMA
    slot_cursor: int = 0
    editions: tuple[Edition, ...]
    rankings: tuple[str, ...] = ()


class Service:
    def __init__(self, *, extra=None):
        self.calls = 0
        self.extra = extra or {}

    def _apply(self, _session, _ctx, state, _authority, command, **_kwargs):
        self.calls += 1
        drawn = Edition(edition_id="E2", entrants=["a", "b"])
        return (state.model_copy(update={"editions": (state.editions[0], drawn), **self.extra}),
                {"action": command.action, "entry": {"field": ["a", "b"]}})


@pytest.fixture
def rt(tmp_path, monkeypatch):
    monkeypatch.setenv(sharing.FLAG, "1")
    with closing(sqlite3.connect(tmp_path / "career.db")) as db:
        db.execute("CREATE TABLE history (value TEXT)")
        db.commit()
        checks = []

        def branch_head(*_):
            checks.append(1)
            return rt.saved_head

        rt = SimpleNamespace(
            store=SimpleNamespace(db=db, assert_same_file=lambda: None, branch_head=branch_head),
            saved_head=("h", "r"), run_id="run", pointer_id="p", branch_id="b", head_id="h", head_root="r",
            draft_link="d", draft_version=0, cp_fp="cp", tour_fingerprint="tour", pending=[], _replay=False,
            _finals_execution=None, _prepared_application=None, native_qmain=None,
            state=Tour(editions=(Edition(edition_id="E1", entrants=["x"]), Edition(edition_id="E2", entrants=[]))),
            checks=checks, _check_head=lambda: pytest.fail("must not reload"), path=tmp_path / "career.db",
        )
        yield rt


def command(payload="confirm E2", action="confirm-result"):
    return SimpleNamespace(action=action, data={}, model_dump_json=lambda: payload)


def preview(rt, service, cmd):
    shared = sharing.share_application(rt, service, cmd)
    return shared._apply(None, None, rt.state, None, cmd, persist=False)


def execute(rt, service, cmd, impact, *, state=None, authority=None, successor=None):
    shared = sharing.share_application(rt, service, cmd)
    return shared._apply(None, None, state or rt.state, authority, cmd, transition_candidate=(impact, successor))


@pytest.mark.parametrize("mode", ["1", "verify"])
def test_the_shared_service_is_no_cycle(rt, monkeypatch, mode):
    """The step may freeze the cyclic heap: reference counting must release both services."""
    monkeypatch.setenv(sharing.FLAG, mode)
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        service = Service()
        shared = sharing.share_application(rt, service, command())
        assert shared is not service and "_apply" not in vars(service)
        original, wrapped = weakref.ref(service), weakref.ref(shared)
        del service
        assert original() is not None  # the wrapper's bound method owns it
        del shared
        assert wrapped() is None and original() is None
    finally:
        if was_enabled:
            gc.enable()


def test_head_moved_by_another_writer_is_a_conflict_not_a_reload(rt):
    service = Service()
    _, impact = preview(rt, service, command())
    rt.saved_head = ("h2", "r2")
    with pytest.raises(G2ConflictError, match="HEAD changed"):
        execute(rt, service, command(), impact)
    assert service.calls == 1


def test_confirmation_consumes_exactly_the_reviewed_objects_once(rt):
    first, second = Service(), Service()
    planned, impact = preview(rt, first, command())
    checks = len(rt.checks)
    got = execute(rt, second, command(), impact)
    assert got[0] is planned and got[1] is impact and second.calls == 0
    assert len(rt.checks) == checks + 1  # the HEAD is read again
    assert rt._prepared_application is None
    assert execute(rt, second, command(), impact) == got and second.calls == 1


@pytest.mark.parametrize("attribute", ["pointer_id", "head_id", "head_root", "draft_link", "draft_version",
                                       "cp_fp", "tour_fingerprint"])
def test_changed_source_recomputes(rt, attribute):
    _, impact = preview(rt, Service(), command())
    setattr(rt, attribute, "changed")
    rt.saved_head = (rt.head_id, rt.head_root)  # this runtime itself moved on
    service = Service()
    execute(rt, service, command(), impact)
    assert service.calls == 1 and rt._prepared_application is None


@pytest.mark.parametrize("external", [False, True])
def test_any_intervening_sqlite_write_recomputes(rt, external):
    _, impact = preview(rt, Service(), command())
    with closing(sqlite3.connect(rt.path)) as other:
        db = other if external else rt.store.db
        db.execute("INSERT INTO history VALUES ('write')")
        db.commit()
    service = Service()
    execute(rt, service, command(), impact)
    assert service.calls == 1


def test_equal_but_foreign_review_command_tour_or_edition_recomputes(rt):
    def attempt(**changes):
        _, impact = preview(rt, Service(), command())
        service = Service()
        execute(rt, service, changes.pop("cmd", command()), changes.pop("impact", impact), **changes)
        return service.calls

    assert attempt() == 0
    assert attempt(impact={"action": "confirm-result", "entry": {"field": ["a", "b"]}}) == 1
    assert attempt(cmd=command("confirm E3")) == 1
    assert attempt(state=rt.state.model_copy()) == 1
    assert attempt(authority=rt.state.editions[0]) == 1
    assert attempt(successor=object()) == 1


@pytest.mark.parametrize("target", ["impact", "planned"])
def test_changed_private_preparation_fails_closed(rt, target):
    planned, impact = preview(rt, Service(), command())
    (impact["entry"]["field"] if target == "impact" else planned.editions[1].entrants).reverse()
    service = Service()
    with pytest.raises(G2ConflictError, match="changed before its confirmation"):
        execute(rt, service, command(), impact)
    assert service.calls == 0 and rt._prepared_application is None


def test_unexpected_tour_change_or_failed_preview_is_never_prepared(rt):
    preview(rt, Service(), command())
    preview(rt, Service(extra={"rankings": ("new",)}), command())
    assert rt._prepared_application is None

    class Broken(Service):
        def _apply(self, *args, **kwargs):
            raise ValueError("invalid review")

    preview(rt, Service(), command())
    with pytest.raises(ValueError, match="invalid review"):
        preview(rt, Broken(), command())
    assert rt._prepared_application is None


def test_verify_mode_recomputes_and_rejects_a_difference(rt, monkeypatch):
    monkeypatch.setenv(sharing.FLAG, "verify")
    planned, impact = preview(rt, Service(), command())
    service = Service()
    assert execute(rt, service, command(), impact)[0] is planned and service.calls == 1
    _, impact = preview(rt, Service(), command())
    with pytest.raises(G2ConflictError, match="complete recomputation"):
        execute(rt, Service(extra={"slot_cursor": 7}), command(), impact)


@pytest.mark.parametrize("change", [
    {"_replay": True}, {"_finals_execution": object()}, {"pending": [object()]},
    {"state": SimpleNamespace(schema_version="calendar_tour_authority.v3")},
])
def test_ineligible_runtime_keeps_the_original_service(rt, change):
    vars(rt).update(change)
    service = Service()
    assert "_apply" not in vars(sharing.share_application(rt, service, command()))


@pytest.mark.parametrize("action", ["next-slot", "transition", "season-transition", "adopt-saved-draw",
                                    "create-edition", "resolve-live-entry"])
def test_only_owned_portfolio_entry_and_confirmation_are_shared(rt, action, monkeypatch):
    service = Service()
    assert "_apply" not in vars(sharing.share_application(rt, service, command(action=action)))
    monkeypatch.delenv(sharing.FLAG)
    assert "_apply" not in vars(sharing.share_application(rt, service, command()))


def test_private_json_copy_is_equal_and_independent():
    shared = ["š", 1, 1.0, True, None, -0.0]
    value = {"a": shared, "b": {"c": shared, "d": ({"x": [1]},)}, "e": []}
    copied = private_json_copy(value)
    assert copied == value and repr(copied) == repr(value)
    copied["a"].append(1)
    copied["b"]["d"][0]["x"].append(2)
    copied["e"].append(3)
    assert value == {"a": shared, "b": {"c": shared, "d": ({"x": [1]},)}, "e": []} and len(shared) == 6
