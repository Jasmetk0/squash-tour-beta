"""The managed app releases a career when it opens another Branch, and when it stops."""

import gc
import weakref

from tests.api.test_gen2_managed_fork import SNAPSHOT, _advance
from tests.support.gen2_managed import call, create, route
from tests.support.gen2_portable_support import serve_app_inprocess


def _fork(client, url, view):
    command = {"command_id": "fork", "display_name": "Druhá",
               "target_revision_id": view.json()["saved_head_revision_id"]}
    proof = call(client, "POST", url + "/fork/preview", 200, data=command, snapshot=view.headers[SNAPSHOT]).json()
    return call(client, "POST", url + "/fork/execute", 201, snapshot=view.headers[SNAPSHOT], data={
        "command": proof["command"], "expected_preview_fingerprint": proof["preview_fingerprint"],
        "explicit_confirmation": True}).json()


def test_a_career_that_was_left_is_not_kept(tmp_path):
    with serve_app_inprocess(tmp_path / "owned") as (app, client, _):
        parent = create(client, "Dvě větve", "synthetic-w52-w4-v1", "create-switch")
        url = route(parent, "calendar-tour")
        view = _advance(client, url, "parent-w2")
        urls = [url, route(_fork(client, url, view), "calendar-tour")]
        first, left = [], []
        for address in [*urls, *urls]:
            first.append(call(client, "GET", address, 200).json())
            left.append(weakref.ref(app.state.active[1].state.gen2))
            gc.collect()
            assert [ref() is None for ref in left] == [True] * (len(left) - 1) + [False]
        for before, after in zip(first[:2], first[2:], strict=True):
            assert {k for k in before if before[k] != after.get(k)} <= {"draft_version"}  # counts within one opening
    gc.collect()
    assert left[-1]() is None
