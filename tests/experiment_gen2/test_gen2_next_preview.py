"""The Preview prepared while the user reads: the same answers and Saves, never in the way of a click."""

import asyncio
import json
import os
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.experiment_gen2 import next_preview

RUN, BRANCH = "run", "branch"
ENTRY = {"command_id": "entry:1", "stage": "decide", "data": {"stage": "decide", "ordinal": 7}}


def _view(position="1", **changes):
    return {"saved_head_revision_id": "head" + position, "checkpoint_fingerprint": "a" * 64,
            "tour_fingerprint": "b" * 64, "next_slot": None, **changes}


def _command(position="1", **changes):
    return CalendarTourCommand(**{
        "action": "next-slot", "command_id": "click", "expected_saved_head": "head" + position,
        "expected_checkpoint_fingerprint": "a" * 64, "expected_tour_fingerprint": "b" * 64, "seed": 231,
        "operator_label": "Admin", "audit_reason": "Reviewed", **changes})


class Runtime:
    def __init__(self, failure=None):
        self.asked, self.failure = [], failure

    def preview_payload(self, command):
        self.asked.append(command)
        if self.failure:
            raise self.failure


def _guesses(monkeypatch, play, *, current=True, failure=None):
    """The Previews asked for by ``play(ahead, runtime)`` and the time after it."""
    monkeypatch.setattr(next_preview, "DELAY", 0)
    runtime = Runtime(failure)

    async def main():
        ahead = next_preview.NextPreview(lambda: runtime if current else None)
        play(ahead, runtime)
        await asyncio.sleep(0.02)

    asyncio.run(main())
    return runtime.asked


def test_the_guess_is_exactly_the_request_of_the_client(monkeypatch):
    def play(ahead, runtime):
        ahead.heard(_command("0"))
        ahead.after(runtime, _view(pending_auto_entry=ENTRY))

    assert _guesses(monkeypatch, play) == [
        _command(action="resolve-live-entry", command_id="entry:1", data=ENTRY["data"])]


@pytest.mark.parametrize("matches, action", (
    ([{"completed": True}, {"completed": False}], "next-slot"), ([{"completed": True}], None), ([], None)))
def test_only_a_round_with_open_matches_is_expected(matches, action):
    assert (next_preview.expected(_view(next_slot={"matches": matches})) or {}).get("action") == action


def test_an_entry_of_the_older_kind_is_left_to_the_click():
    assert next_preview.expected(_view(pending_auto_entry={"edition_id": "E", "stage": "draw", "command_id": "x"})) is None


def _first_page(ahead, runtime):
    ahead.after(runtime, _view(pending_auto_entry=ENTRY))


def _page_during_a_review(ahead, runtime):
    ahead.heard(_command("1"))
    ahead.after(runtime, _view("1", pending_auto_entry=ENTRY))


def _click_comes_first(ahead, runtime):
    ahead.heard(_command("0"))
    ahead.after(runtime, _view("1", pending_auto_entry=ENTRY))
    ahead.heard(_command("1"))


def _page_without_an_action(ahead, runtime):
    ahead.heard(_command("0"))
    ahead.after(runtime, _view("1", pending_auto_entry=ENTRY))
    ahead.after(runtime, _view("2"))


@pytest.mark.parametrize("play", (_first_page, _page_during_a_review, _click_comes_first, _page_without_an_action))
def test_nothing_is_prepared_in_the_way_of_the_user(monkeypatch, play):
    assert _guesses(monkeypatch, play) == []


def _ordinary(ahead, runtime):
    ahead.heard(_command("0"))
    ahead.after(runtime, _view(pending_auto_entry=ENTRY))


def test_a_career_that_was_left_is_not_touched(monkeypatch):
    assert _guesses(monkeypatch, _ordinary, current=False) == []


@pytest.mark.parametrize("busy", ("reader", "step"))
def test_no_guess_beside_other_heavy_work(monkeypatch, busy):
    from beta_engine.experiment_gen2 import runtime_l5

    def play(ahead, runtime):
        if busy == "reader":
            runtime.kept_reader = object()
        else:
            monkeypatch.setattr(runtime_l5, "_idle_step", lambda: nullcontext(False))
        _ordinary(ahead, runtime)

    assert _guesses(monkeypatch, play) == []


def test_a_retained_preview_never_hides_a_failed_check_of_the_past():
    from beta_engine.experiment_gen2.runtime_l2 import L2Runtime

    def failed():
        raise ValueError("A past season did not pass")

    runtime = SimpleNamespace(_preview_cache=("key", ({"impact": {}},)), _preview_cache_key=lambda command: "key")
    assert L2Runtime.retained_preview(runtime, _command()) == {"impact": {}}
    runtime.settle_head_check = failed
    with pytest.raises(ValueError, match="past season"):
        L2Runtime.retained_preview(runtime, _command())


def test_a_failed_guess_is_silent(monkeypatch):
    assert len(_guesses(monkeypatch, _ordinary, failure=ValueError("stale"))) == 1


@pytest.fixture(scope="module")
def career(tmp_path_factory):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _migrate

    return _migrate(tmp_path_factory.mktemp("ahead"))


def _child(database, ahead):
    env = {name: value for name, value in os.environ.items() if not name.startswith(("SQUASH_GEN2_", "G2_"))}
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), str(database)], capture_output=True, text=True, timeout=180,
        env=env | {next_preview.FLAG: ahead, "SQUASH_GEN2_MATCH_WORKERS": "1", "SQUASH_GEN2_MAX_READERS": "4"})
    assert result.returncode == 0, (result.stderr, result.stdout)
    return json.loads(result.stdout.splitlines()[-1])


def test_the_admin_answers_and_saves_the_same(career, tmp_path):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy

    proofs = {}
    for ahead in ("0", "1"):
        _copy(career, target := tmp_path / f"{ahead}.sqlite")
        proofs[ahead] = _child(target, ahead)
    counted = {ahead: proof.pop("calculated") for ahead, proof in proofs.items()}
    assert proofs["0"] == proofs["1"] and proofs["0"]["steps"] == 2
    # Each step asks twice for its Preview. With the switch the second gets the retained one,
    # and the pages before the second step have let its round be prepared.
    assert counted["0"] == ["r0", "r0", "r1", "r1"]
    first, *guesses, last = counted["1"]
    assert (first, last) == ("r0", "r1") and set(guesses) == {next_preview.COMMAND_ID}


def main(database):
    import itertools
    import time

    from fastapi.testclient import TestClient

    from beta_engine.api import gen2_admin
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    configure_internal_runtime()
    names, calculated = itertools.count(1), []
    gen2_admin.uuid4 = lambda: SimpleNamespace(hex=f"{next(names):032x}")
    original = L5Runtime.preview_payload

    def counted(self, command):
        calculated.append((command.command_id, command.expected_saved_head))
        return original(self, command)

    L5Runtime.preview_payload = counted
    app = gen2_admin.create_gen2_admin_app(database, RUN, BRANCH)
    path, answers, steps = f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour", [], 0
    with TestClient(app) as client:
        def call(tail="", body=None):
            answer = client.post(path + tail, json=body) if body else client.get(path)
            assert answer.status_code < 300, answer.text
            answers.append(answer.text)
            return answer.json()

        view = call()
        while steps < 2 and (next_preview.expected(view) or {}).get("action") == "next-slot":
            command = _command(command_id=f"r{steps}").model_dump(mode="json") | {
                "expected_saved_head": view["saved_head_revision_id"],
                "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
                "expected_tour_fingerprint": view["tour_fingerprint"]}
            review = call("/preview", command)
            assert call("/preview", command) == review
            call("/execute", {"command": command, "explicit_confirmation": True,
                              "expected_preview_fingerprint": review["preview_fingerprint"]})
            call("/save", {"expected_draft_version": view["draft_version"] + 1,
                           "expected_calendar_tour_fingerprint": call()["tour_fingerprint"]})
            view, steps = call(), steps + 1
            if next_preview.enabled() and steps < 2:
                deadline = time.monotonic() + 60
                while calculated[-1] != (next_preview.COMMAND_ID, view["saved_head_revision_id"]):
                    assert time.monotonic() < deadline
                    time.sleep(0.01)
        runtime = app.state.gen2
        assert not next_preview.enabled() or runtime._preview_cache is None or runtime._preview_cache[0][1] == runtime.head_id
        print(json.dumps({"steps": steps, "answers": answers, "calculated": [name for name, _ in calculated],
                          "root": [runtime.head_root, runtime.cp_fp, runtime.tour_fingerprint]}))
    assert runtime._preview_cache is None  # a closed career keeps no Preview


if __name__ == "__main__":
    main(sys.argv[1])
