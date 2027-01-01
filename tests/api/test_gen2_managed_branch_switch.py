"""Another Branch of the open career takes over the events that both share."""

import asyncio
import gc
import weakref

import pytest

from beta_engine.api import gen2_managed_viewer
from beta_engine.api.gen2_managed_admin import BASE
from beta_engine.experiment_gen2 import history_lookup, saved_reader, strict_events, verified_heads
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.api.test_gen2_managed_auto_runner import invoke
from tests.api.test_gen2_managed_fork import SNAPSHOT, _advance
from tests.support.gen2_managed import call, create, route
from tests.support.gen2_portable_support import serve_app_inprocess


def _decodes(monkeypatch):
    decoded, original = [], history_lookup.decode_checkpoint_event

    def decode(text, model):
        decoded.append(bytes(text))
        return original(text, model)

    monkeypatch.setattr(history_lookup, "decode_checkpoint_event", decode)
    return decoded


def _refused_in_a_repeat(execute):
    def refuse(self, *args, **kwargs):
        if self._replaying_draft:
            raise ValueError("no longer possible")
        return execute(self, *args, **kwargs)

    return refuse


def _fork(client, url, view, target=None):
    command = {"command_id": "fork", "display_name": "Druhá",
               "target_revision_id": target or view.json()["saved_head_revision_id"]}
    proof = call(client, "POST", url + "/fork/preview", 200, data=command, snapshot=view.headers[SNAPSHOT]).json()
    return call(client, "POST", url + "/fork/execute", 201, snapshot=view.headers[SNAPSHOT], data={
        "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
        "explicit_confirmation": True}).json()


def _views(client, urls):
    return [call(client, "GET", url, 200).json() for url in urls]


@pytest.mark.parametrize("next_step", ["open", "page", "command", "damage"])
def test_a_new_branch_takes_over_what_its_fork_has_verified(tmp_path, monkeypatch, next_step):
    """Commands of this session built the events, so the Fork from an older position decodes them."""
    monkeypatch.setenv(verified_heads.FLAG, "process")
    monkeypatch.setenv(saved_reader.FLAG, "1")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    decoded = _decodes(monkeypatch)
    with serve_app_inprocess(tmp_path / "owned") as (app, client, __):
        parent = create(client, "Fork po hraní", "synthetic-w52-w4-v1", "create-taken-over")
        url = route(parent, "calendar-tour")
        target = _advance(client, url, "parent-w2").json()["saved_head_revision_id"]
        view = _advance(client, url, "parent-last")
        decoded.clear()
        child = _fork(client, url, view, target)
        verified = list(decoded)
        assert len(verified) == 1 and strict_events._kept is not None
        decoded.clear()
        if next_step == "page":  # of the same older position, while the parent stays open
            call(client, "GET", f"{url}/saved-revisions/{target}/sport-history?kind=editions", 200)
            assert not decoded and strict_events._kept is not None
        if next_step == "command":  # it gets the memory
            call(client, "POST", url + "/preview", 409, data={}, snapshot="stale")
            assert strict_events._kept is None
        if next_step == "damage":  # an event changed in memory is not the stored one
            __, (events, __) = strict_events._kept
            event, = events.values()
            object.__setattr__(event, "health_fingerprint", "0" * 64)
        left = weakref.ref(app.state.active[1].state.gen2)
        shown = _views(client, [route(child, "calendar-tour")])
        assert strict_events._kept is None and left() is None
        assert len(decoded) == {"open": 0, "page": 0, "command": 1, "damage": 1}[next_step]
        app.state.active = None
        monkeypatch.setenv(verified_heads.FLAG, "off")
        assert _views(client, [route(child, "calendar-tour")]) == shown


def test_the_verified_events_join_those_of_the_career_itself(monkeypatch):
    class Career:
        borrows_heap = head_check = None

    career, own = ("career.sqlite", "run"), {}
    monkeypatch.setattr(strict_events, "events_of", lambda rt: own.get("loan"))
    strict_events.offer(career, ({"b": 2, "c": 3}, "names"))
    try:
        rt = Career()
        assert strict_events.left_behind(career, rt) == ({"b": 2, "c": 3}, "names") and rt.borrows_heap
        own["loan"] = {"a": 1, "b": 1}, "own names"
        assert strict_events.left_behind(career, Career()) == ({"a": 1, "b": 2, "c": 3}, "names")
        assert strict_events.left_behind(("other.sqlite", "run"), Career()) == own["loan"]
        assert strict_events._kept is None  # it belonged to another career
        own.clear()
        rt = Career()
        assert strict_events.left_behind(career, rt) is None and not rt.borrows_heap
    finally:
        strict_events.forget()


@pytest.mark.parametrize("mode", ["off", "process"])
def test_a_switch_between_branches_decodes_no_shared_event_again(tmp_path, monkeypatch, mode):
    monkeypatch.setenv(verified_heads.FLAG, mode)
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    decoded = _decodes(monkeypatch)
    root = tmp_path / "owned"
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    with serve_app_inprocess(root) as (app, client, __):
        parent = create(client, "Dvě větve", "synthetic-w52-w4-v1", "create-switch")
        url = route(parent, "calendar-tour")
        _advance(client, url, "parent-w2")
        view = _advance(client, url, "parent-w3")
        child = _fork(client, url, view)
        urls = [url, route(child, "calendar-tour")]
        _views(client, urls)  # the events of the commands above are decoded once
        decoded.clear()
        warm = _views(client, urls)
        assert bool(decoded) is (mode == "off")
        _advance(client, urls[1], "child-w4")
        _advance(client, urls[1], "child-w5", save=False)  # a Working Draft waits in the journal
        left = weakref.ref(app.state.active[1].state.gen2)
        moved = _views(client, urls)
        assert left() is None  # the career that was left is not kept
        assert moved[0] == warm[0] and moved[1]["state"]["week"]["week"] == 5 and moved[1]["draft_version"] == 1
        with monkeypatch.context() as patch:
            patch.setattr(L5Runtime, "execute", _refused_in_a_repeat(L5Runtime.execute))
            _views(client, urls[:1])
            call(client, "GET", urls[1], 409)
            left = app.state.active[1].state.gen2
            assert left.recovery["reason"] == "replay failed: no longer possible"
            left = weakref.ref(left)
            _views(client, urls[:1])
            assert left() is None  # nor is one whose Working Draft was refused
    with serve_app_inprocess(root) as (_, client, __):
        assert _views(client, urls) == moved


def test_a_failed_start_keeps_no_events(tmp_path):
    from beta_engine.api import gen2_admin

    run, branch = "run", "branch"
    path = tmp_path / "career.sqlite"

    class Loan:
        pass

    async def start(app):
        async with app.router.lifespan_context(app):
            raise AssertionError("must not start")

    with pytest.MonkeyPatch.context() as patch:
        path.touch()
        patch.setattr(gen2_admin, "check_store", lambda *_: {})
        patch.setattr("beta_engine.experiment_gen2.runtime_l5.L5Store", _refuses)
        app = gen2_admin.create_gen2_admin_app(path, run, branch)
        app.state.decoded = loan = Loan()
        left = weakref.ref(loan)
        del loan
        with pytest.raises(OSError, match="locked"):
            asyncio.run(start(app))
    gc.collect()
    assert left() is None and app.state.decoded is None


def _refuses(*_, **__):
    raise OSError("locked")


@pytest.mark.parametrize("mode", ["off", "process"])
def test_viewer_pages_decode_the_same_events_once(tmp_path, monkeypatch, mode):
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv(verified_heads.FLAG, mode)
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    decoded = _decodes(monkeypatch)
    root = tmp_path / "owned"
    with serve_app_inprocess(root) as (_, client, __):
        parent = create(client, "Veřejná", "synthetic-w52-entry-portfolio-v1", "create-viewer")
        url = route(parent, "calendar-tour")
        opening = call(client, "GET", url, 200).json()["saved_head_revision_id"]
        invoke(str(client.base_url).rstrip("/"), parent, opening, budget=1, target=9, flags=("--execute-reviewed",))
        view = _advance(client, url, "parent-w2")
        child = _fork(client, url, view)
    pages = [f"/viewer/gen2/runs/{parent['run_id']}/{kind}" for kind in ("players", "ranking")]
    with serve_app_inprocess(root) as (app, client, __):
        strict_events.forget()
        shown = _views(client, pages[:1])
        assert decoded
        decoded.clear()
        shown += _views(client, pages[1:])
        assert bool(decoded) is (mode == "off")
        assert (strict_events._kept is not None) is (mode == "process")
        revision = shown[1]["revision_id"]
        older = f"{pages[1]}?revision_id={opening}"
        decoded.clear()
        before = _views(client, [older])
        assert before[0]["revision_id"] == opening != revision and bool(decoded) is (mode == "off")
        assert _views(client, [*pages, older]) == [*shown, *before]
        call(client, "POST", BASE + "/runs/preview", 422, data={})
        assert strict_events._kept is None  # a command has its memory
        _views(client, pages[:1])
        with monkeypatch.context() as patch:
            patch.setattr(gen2_managed_viewer, "load_shown", _refuses)
            call(client, "GET", pages[0], 409)
        assert strict_events._kept is None  # nor does a failed load leave them to the next page
        _views(client, pages[:1])
        # The Admin takes them over, then lends them to the Viewer for another Branch.
        decoded.clear()
        opened = _views(client, [url])
        assert bool(decoded) is (mode == "off") and strict_events._kept is None
        _views(client, [route(child, "calendar-tour")])
        decoded.clear()
        assert _views(client, pages) == shown
        assert bool(decoded) is (mode == "off") and strict_events._kept is None
        assert app.state.active[0][1] == child["branch_id"]
        assert _views(client, [url]) == opened


def test_viewer_releases_events_on_historical_failure_and_shutdown(tmp_path, monkeypatch):
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv(verified_heads.FLAG, "process")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    root = tmp_path / "owned"
    with serve_app_inprocess(root) as (_, client, __):
        parent = create(client, "Historie", "synthetic-w52-entry-portfolio-v1", "create-history")
        url = route(parent, "calendar-tour")
        opening = call(client, "GET", url, 200).json()["saved_head_revision_id"]
        invoke(client.base_url, parent, opening, budget=1, target=9, flags=("--execute-reviewed",))
        _advance(client, url, "parent-w2")

    page = f"/viewer/gen2/runs/{parent['run_id']}/ranking"
    older = f"{page}?revision_id={opening}"
    load = gen2_managed_viewer.load_shown
    attempts = []

    def fail_ancestor(runtime, saved, *, ancestor=False):
        attempts.append(ancestor)
        if ancestor:
            raise OSError("historical read failed")
        return load(runtime, saved)

    with serve_app_inprocess(root) as (app, client, _):
        assert app.state.active is None
        shown = _views(client, [page, older])
        assert shown[1]["revision_id"] == opening != shown[0]["revision_id"]
        assert strict_events._kept is not None
        with monkeypatch.context() as patch:
            patch.setattr(gen2_managed_viewer, "load_shown", fail_ancestor)
            call(client, "GET", older, 409)
        assert attempts == [False, True]
        released = strict_events._kept is None
        assert _views(client, [page, older]) == shown
        assert app.state.active is None and strict_events._kept is not None
    assert (released, strict_events._kept is None) == (True, True)


def test_a_load_releases_the_events_outside_its_window_before_it_ends(tmp_path, monkeypatch):
    """The Branch that is left has played on. Its own weeks must not stay beside the window of the other one."""
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv(verified_heads.FLAG, "process")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    with serve_app_inprocess(tmp_path / "owned") as (app, client, _):
        parent = create(client, "Dvě různá okna", "synthetic-w52-w4-v1", "create-two-windows")
        url = route(parent, "calendar-tour")
        child = route(_fork(client, url, _advance(client, url, "parent-w2")), "calendar-tour")
        _advance(client, url, "parent-on")
        _views(client, [child, url])  # the parent is now read from the file, so it can lend
        window = app.state.active[1].state.gen2.windows["cp.events"]
        left = {digest: weakref.ref(event) for digest, event in zip(window.digests, window.objs, strict=True)}
        del window
        seen, recover = [], L5Runtime._recover_draft

        def loaded(self):
            foreign = left.keys() - self.windows["cp.events"].digests
            seen.append((len(foreign), sum(left[digest]() is not None for digest in foreign)))
            return recover(self)

        monkeypatch.setattr(L5Runtime, "_recover_draft", loaded)
        _views(client, [child])
        assert seen == [(1, 0)]


def test_a_kept_loan_stays_complete_when_a_load_empties_its_own(monkeypatch):
    loan = {"a": object(), "b": object()}, None
    monkeypatch.setattr(strict_events, "_kept", ("career", loan))
    strict_events.kept("career")[0].clear()
    assert len(strict_events.kept("career")[0]) == 2
