"""Gen II Admin history with genuine SQLite closure, cold reopen and a corrupt private copy."""

from contextlib import closing
import hashlib
import subprocess

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_gen2_internal import TOUR, call, gen2_save, invoke, serve
from tests.support.gen2_http import full_view
from tests.api.test_saved_revision_history_api import ApiServer


def _step(url, view, action, name):
    return _commit(url, command(view, action, name=name))


def _commit(url, payload):
    preview = call("POST", url + "/preview", 200, payload)
    result = call("POST", url + "/execute?include_inspection=true", 201, {
        "command": payload,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    draft = result["inspection"]
    assert not draft["saved"] and call("GET", url, 200) == draft
    head = gen2_save(url, draft)
    saved = call("GET", url, 200)
    assert saved["saved"] and saved["saved_head_revision_id"] == head
    for key in ("checkpoint_fingerprint", "edition_evidence", "contributions"):
        assert draft[key] == saved[key]
    return saved


def _publish(database):
    with serve(database, "--run", "run", "--branch", "branch") as (base, _):
        url = base + TOUR
        view = call("GET", url, 200)
        for index in range(2):
            view = _step(url, view, "next-slot", f"closed-slot-{index}")
        assert view["next_slot"] is None
        for eid in ("parallel-a", "parallel-b"):
            payload = command(view, "confirm-result", name=f"confirm-{eid}", edition_id=eid)
            view = _commit(url, payload)
        evidence = view["edition_evidence"]
        assert {k: len(v["matches"]) for k, v in evidence.items()} == {"parallel-a": 3, "parallel-b": 3}
        assert len(view["contributions"]) == 8
        assert {r["status"] for rows in view["contributions"].values() for r in rows} == {"awaiting_activation"}
        _step(url, view, "transition", "close-week")
        published = full_view(url)
        assert published["state"]["editions"] == []
        assert published["edition_evidence"] == evidence
        assert len(published["contributions"]) == 8
        assert {r["status"] for rows in published["contributions"].values() for r in rows} == {"counted"}
        return published


def _corrupt_closed_edition(database):
    from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store

    with closing(L5Store(database, run_id="run")) as store:
        revision, root = store.branch_head("run", "branch")
        header = store.read_header("run", revision, root)
        part = store.get_json(header["summary"])["closed"]["tour.editions"]
        closed = ClosedSeq("tour.editions", part["base"], part["pages"], part["tail"])
        first, _ = closed.element_digests(store)
        with store.db:
            assert store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", first)).rowcount == 1
        assert store.branch_head("run", "branch") == (revision, root)


def test_closed_editions_survive_publication_save_and_restart(prepared_slots, tmp_path):
    source, target = tmp_path / "source.sqlite", tmp_path / "internal.sqlite"
    copy_database(prepared_slots, source)
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        head = inspect(admin)["saved_head_revision_id"]
    original = hashlib.sha256(source.read_bytes()).digest()
    subprocess.run(invoke("migrate", source, target, "--run", "run", "--branch", "branch",
                          "--saved-head", head), check=True, timeout=120)
    saved = _publish(target)
    with serve(target, "--run", "run", "--branch", "branch") as (base, _):
        url = base + TOUR
        reopened = full_view(url)
        assert reopened["saved_head_revision_id"] == saved["saved_head_revision_id"]
        for key in ("edition_evidence", "contributions", "checkpoint_fingerprint"):
            assert reopened[key] == saved[key]
        _step(url, reopened, "transition", "next-week")
        later = full_view(url)
        assert later["edition_evidence"] == saved["edition_evidence"]
        assert later["contributions"] == saved["contributions"]
        _corrupt_closed_edition(target)
        assert "does not inflate" in str(call("GET", url, 409))
    assert hashlib.sha256(source.read_bytes()).digest() == original


@pytest.mark.pr_critical
def test_closed_prefix_checks_order_and_skips_payloads_on_a_warm_hit(monkeypatch):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2 import edition_inspection as history
    from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError

    def sequence(digests):
        return SimpleNamespace(base=len(digests), element_digests=lambda _: list(digests))

    def window(digests):
        return SimpleNamespace(base=len(digests), acc=history.acc_fold(GENESIS, digests))

    editions, events = ["a"], ["s"]
    runtime = SimpleNamespace(
        closed={"tour.editions": sequence(editions), "cp.events": sequence(events)},
        windows={"tour.editions": window(editions), "cp.events": window(events)},
        sink=object(),
    )
    calls = []

    def tail(_rt, authorities, matches):
        calls.append((authorities, matches))
        return {key: ("{}", ()) for key in authorities}

    monkeypatch.setattr(history, "_project_tail", tail)
    reader = history.EditionInspection()
    reader._refresh(runtime, 7)
    reader._refresh(runtime, 7)
    assert calls == [(("a",), ("s",))]
    runtime.closed.update({"tour.editions": sequence(["a", "b"]), "cp.events": sequence(["s", "t"])})
    runtime.windows.update({"tour.editions": window(["a", "b"]), "cp.events": window(["s", "t"])})
    reader._refresh(runtime, 7)
    assert calls[-1] == (("b",), ("t",))
    runtime.closed["cp.events"] = sequence(["t", "s"])
    with pytest.raises(G2IntegrityError, match="active history"):
        reader._refresh(runtime, 8)
    assert len(calls) == 2
