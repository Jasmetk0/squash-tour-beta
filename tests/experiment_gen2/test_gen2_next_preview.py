"""The Preview prepared while the user reads: the same answers and Saves, never in the way of a click."""

import asyncio
import gc
import json
import os
import subprocess
import sys
import time
import weakref
from contextlib import closing, contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.experiment_gen2 import next_preview

RUN, BRANCH = "run", "branch"
WEEKS = 6  # a season of the small career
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


@pytest.mark.parametrize("changes, action", (
    ({"saved": True, "transition_blockers": []}, "transition"),
    ({"saved": True, "transition_blockers": ["season"], "season_transition_blockers": []}, "season-transition"),
    ({"saved": True, "transition_blockers": ["open"], "season_transition_blockers": ["open"]}, None),
    ({"saved": False, "transition_blockers": []}, None), ({"saved": True}, None)))
def test_a_transition_is_expected_only_after_a_save_and_without_a_blocker(changes, action):
    assert (next_preview.expected(_view(**changes)) or {}).get("action") == action


class Store:
    def __init__(self):
        self.counters = SimpleNamespace(blobs_read=0)

    def _inflate_bytes(self, digest, body):
        raise AssertionError("nothing is stored")


class Transitions:
    """A runtime and its service with nothing but the calculation of a transition."""

    def __init__(self, native=True):
        self._prepared_transition, self.head, self.native = None, "head1", native
        self._public_preview, self.unknown_read, self.weeks = True, False, "events"
        self.store = Store()
        self.state, self.ctx, self.calculated = object(), (0, 0, 0, 0, object()), []

    def _preview_cache_key(self, command):
        return self.head, command.model_dump_json()

    def _transition_candidate(self, session, ctx, state, command):
        self.calculated.append(command.command_id)
        self.store.counters.blobs_read += self.unknown_read
        events = (SimpleNamespace(model_dump_json=lambda: "week"),)
        week = SimpleNamespace(**{self.weeks: events})
        return {"native_transition": self.native, "number": len(self.calculated), "ages": [20]}, week

    def ask(self, *, state=None, ctx=None, **changes):
        command = _command(action="transition", **changes)
        service = next_preview.share_transition(self, self, command)
        return service._transition_candidate(None, ctx or self.ctx, state or self.state, command)


@pytest.fixture
def transitions(monkeypatch):
    monkeypatch.setenv(next_preview.FLAG, "1")
    return Transitions()


def test_only_the_command_id_may_differ_from_the_prepared_transition(transitions):
    first = transitions.ask(command_id=next_preview.COMMAND_ID)
    assert transitions.ask(command_id="click") is first and transitions.ask(command_id="again") is first
    for number, changes in enumerate((
            {"seed": 232}, {"operator_label": "Other"}, {"audit_reason": "Other"}, {"data": {"x": 1}},
            {"expected_saved_head": "head9"}, {"state": object()}, {"ctx": (0, 0, 0, 0, object())}), start=2):
        assert transitions.ask(**changes)[0]["number"] == number
    transitions.head = "head2"
    assert transitions.ask()[0]["number"] == 9


def test_a_changed_or_failed_transition_is_never_used(transitions):
    transitions.ask()[0]["ages"].append(21)
    with pytest.raises(ValueError, match="changed before"):
        transitions.ask()
    assert transitions._prepared_transition is None and transitions.ask()[0]["number"] == 2


@pytest.mark.parametrize("case", ("older kind", "older weeks", "unknown read", "private Preview"))
def test_some_transitions_are_calculated_for_each_command(transitions, case):
    transitions.native = case != "older kind"
    transitions.unknown_read = case == "unknown read"
    transitions.weeks = "native_weeks" if case == "older weeks" else "events"
    transitions._public_preview = case != "private Preview"
    assert [transitions.ask()[0]["number"] for _ in range(2)] == [1, 2] and transitions._prepared_transition is None


@pytest.mark.parametrize("case", ("off", "replay", "round"))
def test_the_service_stays_as_it_is(transitions, monkeypatch, case):
    if case == "off":
        monkeypatch.delenv(next_preview.FLAG)
    transitions._replay = case == "replay"
    command = _command(action="next-slot" if case == "round" else "transition")
    assert next_preview.share_transition(transitions, transitions, command) is transitions


def test_the_prepared_transition_keeps_no_career(monkeypatch):
    monkeypatch.setenv(next_preview.FLAG, "1")
    gc.disable()  # the frozen heap of a career finds no cycle either
    try:
        left = Transitions()
        left.ask()
        gone = weakref.ref(left)
        del left
        assert gone() is None
    finally:
        gc.enable()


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


def test_a_draft_is_prepared_only_for_a_user_who_goes_on_without_a_save(monkeypatch):
    slot = {"matches": [{"completed": False}]}

    def saves_each_step(ahead, runtime):
        ahead.heard(_command("0"))
        ahead.after(runtime, _view(saved=False, next_slot=slot))

    def goes_on(ahead, runtime):
        saves_each_step(ahead, runtime)
        ahead.heard(_command("1"))
        ahead.after(runtime, _view("2", saved=False, next_slot=slot))

    def goes_on_and_saves(ahead, runtime):
        goes_on(ahead, runtime)
        ahead.saving()

    def saves_again(ahead, runtime):
        goes_on_and_saves(ahead, runtime)
        ahead.after(runtime, _view("3", saved=False, next_slot=slot))

    assert not _guesses(monkeypatch, saves_each_step)
    assert [row.expected_saved_head for row in _guesses(monkeypatch, goes_on)] == ["head2"]
    assert not _guesses(monkeypatch, goes_on_and_saves)
    assert not _guesses(monkeypatch, saves_again)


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


def _small_career(folder):
    from beta_engine.application.run_calendar_initial_pool_preview_service import RunCalendarInitialPoolPreviewRequest
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from beta_engine.experiment_gen2.native_creation import create
    from tests.support.gen2_native import NativeScenario, RankedMain

    scenario = NativeScenario(name="Legacy Native Cup", width=WEEKS, seed=803, population=24)
    package = CanonicalPackageDocument.model_validate_json(json.dumps(RankedMain().document(scenario.calendar)))
    inputs = dict(
        name=scenario.name, clock=RunCalendar(WEEKS, 1, 2030, 2), edition_package=package, weekly_rng=None,
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", seed=scenario.seed, target_pool_size=scenario.population))
    preview = create(path := folder / "small.sqlite", **inputs)
    created = create(path, **inputs, confirmation=preview["preview_fingerprint"])
    return path, created["run_id"], created["branch_id"]


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    return _small_career(tmp_path_factory.mktemp("small"))


@contextmanager
def _opened(small, folder, name="copy"):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    path, run, branch = small
    (copied := folder / f"{name}.sqlite").write_bytes(path.read_bytes())
    with closing(L5Store(copied, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        yield rt


def _ask(rt, name=next_preview.COMMAND_ID, **changes):
    from tests.support.gen2_legacy_rng import command

    action = "season-transition" if rt.cp.week.week == WEEKS else "transition"
    asked = command(rt, action, name).model_copy(update=changes)
    return asked, rt.preview_payload(asked)


def _confirm(rt, asked, review):
    rt.execute({"command": asked.model_dump(mode="json"), "explicit_confirmation": True,
                "expected_preview_fingerprint": review["preview_fingerprint"]})


@pytest.fixture
def calculated(monkeypatch):
    from beta_engine.application.calendar_tour_service import CalendarTourService

    names, original = [], CalendarTourService._transition_candidate

    def counted(self, session, ctx, state, cmd):
        names.append(cmd.command_id)
        return original(self, session, ctx, state, cmd)

    monkeypatch.setattr(CalendarTourService, "_transition_candidate", counted)
    return names


def test_a_small_career_saves_the_same_weeks_from_prepared_transitions(small, tmp_path, monkeypatch, calculated):
    ends = []
    for ahead in ("0", "1"):
        monkeypatch.setenv(next_preview.FLAG, ahead)
        with _opened(small, tmp_path, ahead) as rt:
            answers = []
            for number in range(WEEKS + 1):  # also into the second season
                calculated.clear()
                _ask(rt)
                try:  # an ID that is taken, at the same position
                    number and _ask(rt, "open-0")
                except ValueError as refused:
                    answers.append(("refused", str(refused)))
                asked, review = _ask(rt, f"open-{number}")
                _confirm(rt, asked, review)
                assert calculated.count(asked.command_id) == (ahead == "0")
                assert rt._prepared_transition is None
                rt.save(f"week-{number}")
                answers.append((asked.action, review))
            assert {action for action, _ in answers} == {"transition", "season-transition", "refused"}
            ends.append((answers, rt.head_root, rt.cp_fp, rt.tour_fingerprint))
    assert ends[0] == ends[1]


def test_a_changed_week_is_refused_before_it_is_reviewed(small, tmp_path, monkeypatch):
    monkeypatch.setenv(next_preview.FLAG, "1")
    with _opened(small, tmp_path) as rt:
        _ask(rt)
        player = rt._prepared_transition[3][1].events[-1].advance.recovered_players[0]
        object.__setattr__(player, "current_form", player.current_form - 7)
        with pytest.raises(ValueError, match="changed before"):
            _ask(rt, "click")
        assert rt._prepared_transition is None


def test_what_the_transition_has_read_is_authenticated_again(small, tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    monkeypatch.setenv(next_preview.FLAG, "1")
    with _opened(small, tmp_path) as rt:
        for number in range(2):
            _confirm(rt, *_ask(rt, f"open-{number}"))
            rt.save(f"week-{number}")
        _ask(rt)
        reads, original = rt._prepared_transition[4], rt.store._read_blob_body
        assert reads
        for damaged in reads:  # on the disk, which no counter of SQLite tells
            kept = rt._prepared_transition
            with monkeypatch.context() as disk:
                disk.setattr(rt.store, "_read_blob_body",
                             lambda digest: original(digest)[::-1] if digest == damaged else original(digest))
                with pytest.raises(G2IntegrityError):
                    _ask(rt, "click")
            assert rt._prepared_transition is None
            rt._prepared_transition = kept
        _ask(rt, "click")


def test_a_private_preview_and_a_closed_career_keep_no_transition(small, tmp_path, monkeypatch):
    monkeypatch.setenv(next_preview.FLAG, "1")
    with _opened(small, tmp_path) as rt:
        asked, _ = _ask(rt)
        assert rt._prepared_transition is not None
        rt.preview(asked)
        assert rt._prepared_transition is None
        _ask(rt)
        assert rt._prepared_transition is not None
    assert rt._prepared_transition is None


def _child(database, ahead, **more):
    env = {name: value for name, value in os.environ.items() if not name.startswith(("SQUASH_GEN2_", "G2_"))}
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), str(database)], capture_output=True, text=True, timeout=180,
        env=env | {next_preview.FLAG: ahead, "SQUASH_GEN2_MATCH_WORKERS": "1", "SQUASH_GEN2_MAX_READERS": "4", **more})
    assert result.returncode == 0, (result.stderr, result.stdout)
    return json.loads(result.stdout.splitlines()[-1])


def test_the_admin_answers_and_saves_the_same(career, tmp_path):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy

    proofs = {}
    for profile in ("off", "fast"):
        for ahead in ("0", "1"):
            _copy(career, target := tmp_path / f"{profile}{ahead}.sqlite")
            proofs[profile, ahead] = _child(target, ahead, SQUASH_GEN2_PROFILE=profile)
    counted = {key: proof.pop("calculated") for key, proof in proofs.items()}
    for (_, ahead), proof in proofs.items():  # the Admin shows a finished Edition from one projection
        ends = proof.pop("projected")
        assert ends == [[edition, ahead == "1"] for edition in ("parallel-a", "parallel-b")]
    for profile in ("off", "fast"):  # a page may say more with the profile
        assert proofs[profile, "0"] == proofs[profile, "1"] and proofs[profile, "0"]["steps"] == 2
    assert proofs["off", "0"]["root"] == proofs["fast", "1"]["root"]
    # Each step asks twice for its Preview. With the switch the second gets the retained one,
    # and the pages before the second step have let its round be prepared.
    for profile in ("off", "fast"):
        assert counted[profile, "0"] == ["r0", "r0", "r1", "r1"]
        first, *guesses, last = counted[profile, "1"]
        assert (first, last) == ("r0", "r1") and set(guesses) == {next_preview.COMMAND_ID}


def _until(reached):
    deadline = time.monotonic() + 60
    while not reached():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def main(database):
    import itertools

    from fastapi.testclient import TestClient

    from beta_engine.api import gen2_admin
    from beta_engine.experiment_gen2 import match_workers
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
    match_workers._count = lambda: 2  # also on a machine with little free memory
    applied, apply_slot = [], L5Runtime._apply_slot

    def noted(self, command, preview, slot):
        applied.append((command.command_id, self._applied is None))
        return apply_slot(self, command, preview, slot)

    L5Runtime._apply_slot = noted
    from beta_engine.application import calendar_tour_evidence

    project, projected = calendar_tour_evidence.project_edition, []  # (Edition, before its Execute)

    def project_noted(authority, *values):
        projected.append((authority.edition.edition_id, app.state.gen2._applied is not None))
        return project(authority, *values)

    calendar_tour_evidence.project_edition = project_noted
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
            if next_preview.enabled():  # the helpers play and the slot is calculated while the review is read
                _until(lambda: app.state.gen2._applied is not None)
                ends = [edition for edition in app.state.gen2._applied.values[0].editions
                        if edition.tournament_fingerprint]
                _until(lambda: len(projected) == len(ends))
            call("/execute", {"command": command, "explicit_confirmation": True,
                              "expected_preview_fingerprint": review["preview_fingerprint"]})
            draft, known = call(), len(calculated)
            time.sleep(4 * next_preview.DELAY)
            assert len(calculated) == known  # nothing is prepared in the way of the Save
            call("/save", {"expected_draft_version": view["draft_version"] + 1,
                           "expected_calendar_tour_fingerprint": draft["tour_fingerprint"]})
            view, steps = call(), steps + 1
            if next_preview.enabled() and steps < 2:
                _until(lambda: calculated[-1] == (next_preview.COMMAND_ID, view["saved_head_revision_id"]))
        runtime = app.state.gen2
        assert not next_preview.enabled() or runtime._preview_cache is None or runtime._preview_cache[0][1] == runtime.head_id
        assert applied == [(f"r{step}", True) for step in range(steps)]  # once for each, never for a guess
        print(json.dumps({"projected": projected, "steps": steps, "answers": answers, "calculated": [name for name, _ in calculated],
                          "root": [runtime.head_root, runtime.cp_fp, runtime.tour_fingerprint]}))
    assert runtime._preview_cache is None  # a closed career keeps no Preview


if __name__ == "__main__":
    main(sys.argv[1])
