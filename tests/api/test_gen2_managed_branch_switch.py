"""Another Branch of the open career takes over the events that both share."""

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
