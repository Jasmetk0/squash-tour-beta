"""Another Branch of the open career takes over the events that both share."""

import asyncio
import gc
import weakref

import pytest

from beta_engine.experiment_gen2 import history_lookup, verified_heads
from tests.api.test_gen2_managed_fork import SNAPSHOT, _advance
from tests.support.gen2_managed import call, create, route
from tests.support.gen2_portable_support import serve_app_inprocess


def _views(client, urls):
    return [call(client, "GET", url, 200).json() for url in urls]


@pytest.mark.parametrize("mode", ["off", "process"])
def test_a_switch_between_branches_decodes_no_shared_event_again(tmp_path, monkeypatch, mode):
    monkeypatch.setenv(verified_heads.FLAG, mode)
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")
    decoded, original = [], history_lookup.decode_checkpoint_event

    def decode(text, model):
        decoded.append(bytes(text))
        return original(text, model)

    monkeypatch.setattr(history_lookup, "decode_checkpoint_event", decode)
    root = tmp_path / "owned"
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    with serve_app_inprocess(root) as (app, client, __):
        parent = create(client, "Dvě větve", "synthetic-w52-w4-v1", "create-switch")
        url = route(parent, "calendar-tour")
        _advance(client, url, "parent-w2")
        view = _advance(client, url, "parent-w3")
        command = {"command_id": "fork", "display_name": "Druhá",
                   "target_revision_id": view.json()["saved_head_revision_id"]}
        proof = call(client, "POST", url + "/fork/preview", 200, data=command, snapshot=view.headers[SNAPSHOT]).json()
        child = call(client, "POST", url + "/fork/execute", 201, snapshot=view.headers[SNAPSHOT], data={
            "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
            "explicit_confirmation": True}).json()
        urls = [url, route(child, "calendar-tour")]
        _views(client, urls)  # the events of the commands above are decoded once
        decoded.clear()
        warm = _views(client, urls)
        assert bool(decoded) is (mode == "off")
        _advance(client, urls[1], "child-w4")
        _advance(client, urls[1], "child-w5", save=False)  # a Working Draft waits in the journal
        left = weakref.ref(app.state.active[1].state.gen2)
        moved = _views(client, urls)
        if mode == "off":
            gc.collect()
        assert left() is None  # the career that was left is not kept
        assert moved[0] == warm[0] and moved[1]["state"]["week"]["week"] == 5 and moved[1]["draft_version"] == 1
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
