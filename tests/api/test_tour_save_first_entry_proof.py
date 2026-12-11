"""Manual Tour Save after a first Tour entry reuses only the exact proven payload.

A valid submit appends first Tour-entry trigger rows. The post-command native
Working context replays the complete live owner and remembers a proof keyed by
the Saved HEAD and the canonical hash of its complete candidate payload. A
manual Tour Save reuses that proof only for an identical captured payload.

Real HTTP/SQLite/MatchEngine (no mocked API): the Run is genuinely produced,
then each case works on an isolated SQLite copy. The only observer is a spy on
the Save's complete successor replay; it never changes a value or a decision.
"""

import sqlite3

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_tour_flow import (
    command,
    execute,
    inspect,
    save_tour,
    setup,
    tour_url,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke

EDITION = "first-entry"
TRIGGERS = "player_tour_entry_triggers"


@pytest.fixture(scope="module", params=["saved_v1", "saved_v2"])
def before_first_entry(request, tmp_path_factory):
    """Saved state just before the first-ever valid submit of an Edition."""
    from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE

    path = tmp_path_factory.mktemp(f"first-entry-{request.param}") / "before.db"
    monkeypatch = pytest.MonkeyPatch()
    if request.param == "saved_v2":
        monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    else:
        monkeypatch.delenv(ENVIRONMENT_VARIABLE, raising=False)
    try:
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            setup(server, RunCalendar(52, 1, 2030, 2), 8)
            view = inspect(server)
            week = view["state"]["week"]
            execute(server, command(view, "create-edition", name=EDITION + ":create", data={
                "schema_version": "calendar_tournament_edition.v2",
                "simulation_seed": 891,
                "edition_id": EDITION,
                "name": "First entry",
                "week": {**week, "week": 4},
                "announcement_week": {**week, "week": 3},
                "start_slot": 1,
                "main_entrant_count": 4,
                "ranked": True,
                "validity_weeks": 52,
                "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
            }))
            save_tour(server)
            for target in (3, 4):
                execute(server, command(inspect(server), "transition", name=f"week-{target}"))
                save_tour(server)
    finally:
        monkeypatch.undo()
    return path


def copy_database(source, target):
    with sqlite3.connect(source) as source_db, sqlite3.connect(target) as target_db:
        source_db.backup(target_db)


@pytest.fixture
def replays(monkeypatch):
    """Count the Save's complete successor replay; delegate unchanged."""
    from beta_engine.infrastructure.db import repositories

    original = repositories.load_saved_calendar_sources
    calls = []

    def counted(payload, **kwargs):
        calls.append(payload["content"].get(TRIGGERS))
        return original(payload, **kwargs)

    monkeypatch.setattr(repositories, "load_saved_calendar_sources", counted)
    return calls


def enter_approve_draw(server, *, actions=("approve", "draw")):
    players = [p["player_id"] for p in inspect(server)["players"]][:4]
    execute(server, command(inspect(server), "submit", name=EDITION + ":submit",
                            edition_id=EDITION, data={"player_ids": players}))
    for action in actions:
        execute(server, command(inspect(server), action, name=EDITION + ":" + action, edition_id=EDITION))


def save_request(view):
    return {"expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"]}


def post_save(server, body):
    return _request("POST", tour_url(server) + "/save", body)


def clear_proofs(server):
    repository = server.app.state.runtime.repository
    with repository._revision_validation_lock:
        repository._global_working_proofs.clear()


def live_triggers(server):
    from beta_engine.infrastructure.db.player_tour_entry_triggers import PlayerTourEntryTriggerStore

    with server.app.state.runtime.repository._session_factory() as session:
        return [t.model_dump(mode="json") for t in PlayerTourEntryTriggerStore(session).list(
            run_id="run", branch_id="branch")]


def head_payload(server, revision_id):
    """The complete Saved payload (its content hash also binds the random revision id)."""
    return server.app.state.runtime.repository.get_branch_saved_revision(revision_id=revision_id).payload


def revision_count(path):
    with sqlite3.connect(path) as db:
        return db.execute("SELECT COUNT(*) FROM branch_saved_revisions").fetchone()[0]


def drawn_case(tmp_path, before_first_entry, name):
    path = tmp_path / f"{name}.db"
    copy_database(before_first_entry, path)
    return path


@pytest.mark.pr_critical
@pytest.mark.parametrize(
    "value, reusable",
    [("plain", True), ("\\u00e9", True), ("\x00\n", True), ("\x7f", False), ("Česko", False), ("🏆", False)],
)
def test_working_proof_only_reuses_exact_saved_json(value, reusable):
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.infrastructure.db.repositories import _to_json, _working_proof_and_saved_json

    payload = {value: {"actual": value, "tuple": (1, 2), "float": -0.0}}
    proof, candidate = _working_proof_and_saved_json("saved-head", payload)
    assert proof == ("saved-head", canonical_hash(payload))
    assert candidate == (_to_json(payload) if reusable else None)


@pytest.mark.pr_critical
def test_first_entry_save_reuses_the_inspected_proof_of_the_identical_payload(
    tmp_path, before_first_entry, replays, monkeypatch,
):
    from beta_engine.infrastructure.db import repositories

    saved_json = repositories._to_json
    proof_input = repositories._working_proof_and_saved_json
    outcomes = {}
    for arm in ("reuse", "forced"):
        path = drawn_case(tmp_path, before_first_entry, arm)
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            enter_approve_draw(server)
            view = inspect(server)
            old_head = view["saved_head_revision_id"]
            saved_triggers = head_payload(server, old_head)["content"][TRIGGERS]["triggers"]
            # The scenario genuinely appended first-entry authority after HEAD.
            assert len(live_triggers(server)) == len(saved_triggers) + 4
            if arm == "forced":
                clear_proofs(server)  # the original complete path
            before = len(replays)
            observed = {}

            def record_proof(head, payload):
                key, candidate = proof_input(head, payload)
                observed.update(payload=payload, candidate=candidate, writer_calls=0)
                return key, candidate

            def record_encoding(payload):
                if "payload" in observed and payload is observed["payload"]:
                    observed["writer_calls"] += 1
                return saved_json(payload)

            with monkeypatch.context() as patch:
                patch.setattr(repositories, "_working_proof_and_saved_json", record_proof)
                patch.setattr(repositories, "_to_json", record_encoding)
                status, receipt = post_save(server, save_request(view))
            assert status == 201, receipt
            assert observed["candidate"] == saved_json(observed["payload"])
            assert observed["writer_calls"] == (0 if arm == "reuse" else 1)
            outcomes[arm] = {
                "replays": len(replays) - before,
                "payload": head_payload(server, receipt["saved_revision"]["revision_id"]),
                "binding": receipt["saved_projection"],
                "inspected": view["save_projection_fingerprint"],
            }
            # Exact retry after an uncertain answer: rejected, no second revision.
            count = revision_count(path)
            status, detail = post_save(server, save_request(view))
            assert status == 409, detail
            assert revision_count(path) == count
            after = inspect(server)
            assert after["saved"] and after["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
        if arm == "reuse":
            # Fresh process on the committed copy: continue and Save again.
            with ApiServer(database_url=f"sqlite:///{path}") as server:
                view = inspect(server)
                assert view["saved"]
                assert view["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
                execute(server, command(view, "next-match", name="after-restart"))
                assert save_tour(server)["parent_revision_id"] == receipt["saved_revision"]["revision_id"]

    reuse, forced = outcomes["reuse"], outcomes["forced"]
    # The inspected complete candidate is exactly the captured Save payload,
    # so its completed replay is reused; the forced original path replays.
    assert reuse["replays"] == 0
    assert forced["replays"] == 1
    assert reuse["payload"] == forced["payload"]
    assert reuse["binding"]["payload_fingerprint"] == reuse["inspected"]
    assert forced["binding"]["payload_fingerprint"] == forced["inspected"]


def test_changed_first_entry_rows_after_inspection_take_the_full_path(
    tmp_path, before_first_entry, replays,
):
    """A different (but well-formed) trigger set misses the proof and gets the
    complete original path; its outcome equals that path with no proof at all.
    A corrupt trigger row is rejected without a new revision in both arms."""

    def tamper_delete(path):
        with sqlite3.connect(path) as db:
            row = db.execute(
                "SELECT player_id FROM player_tour_entry_triggers ORDER BY trigger_week_ordinal DESC, "
                "decision_slot_ordinal DESC, player_id DESC LIMIT 1").fetchone()
            db.execute("DELETE FROM player_tour_entry_triggers WHERE player_id = ?", row)

    def tamper_corrupt(path):
        with sqlite3.connect(path) as db:
            db.execute(
                "UPDATE player_tour_entry_triggers SET fingerprint = ? WHERE player_id = "
                "(SELECT MAX(player_id) FROM player_tour_entry_triggers)", ("0" * 64,))

    for label, tamper in (("changed", tamper_delete), ("corrupt", tamper_corrupt)):
        results = {}
        for arm in ("reuse", "forced"):
            path = drawn_case(tmp_path, before_first_entry, f"{label}-{arm}")
            with ApiServer(database_url=f"sqlite:///{path}") as server:
                enter_approve_draw(server)
                view = inspect(server)  # remembers the proof of the untampered rows
                tamper(path)
                if arm == "forced":
                    clear_proofs(server)
                count = revision_count(path)
                before = len(replays)
                status, body = post_save(server, save_request(view))
                results[arm] = {
                    "status": status,
                    "replays": len(replays) - before,
                    "payload": head_payload(server, body["saved_revision"]["revision_id"]) if status == 201 else body,
                    "new_revisions": revision_count(path) - count,
                }
        if label == "changed":
            assert results["reuse"]["replays"] == 1  # never the stale proof
        else:
            assert results["reuse"]["status"] == 409
            assert results["reuse"]["new_revisions"] == 0
        assert results["reuse"] == results["forced"]


def test_proof_is_bound_to_the_saved_head_and_the_working_draft(
    tmp_path, before_first_entry, replays,
):
    # Changed HEAD: the identical payload proven against another Saved HEAD
    # is not evidence for this Save, which therefore replays completely.
    path = drawn_case(tmp_path, before_first_entry, "head")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        enter_approve_draw(server)
        view = inspect(server)
        repository = server.app.state.runtime.repository
        with repository._revision_validation_lock:
            proofs = repository._global_working_proofs
            moved = {("saved-revision-elsewhere", digest): True for _, digest in proofs}
            proofs.clear()
            proofs.update(moved)
        before = len(replays)
        status, receipt = post_save(server, save_request(view))
        assert status == 201, receipt
        assert len(replays) - before == 1
        head = head_payload(server, receipt["saved_revision"]["revision_id"])

    # Changed Working Draft: a later command (the draw) makes the inspected
    # request stale; it is rejected without a revision. The new exact payload
    # then saves.
    path = drawn_case(tmp_path, before_first_entry, "draft")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        enter_approve_draw(server, actions=("approve",))
        stale = inspect(server)
        execute(server, command(stale, "draw", name=EDITION + ":draw", edition_id=EDITION))
        count = revision_count(path)
        status, detail = post_save(server, save_request(stale))
        assert status == 409, detail
        assert revision_count(path) == count
        current = inspect(server)
        # Tour commands keep the clean Draft version; the stale binding is
        # the reviewed Tour fingerprint of the changed live Working state.
        assert current["tour_fingerprint"] != stale["tour_fingerprint"]
        before = len(replays)
        status, receipt = post_save(server, save_request(current))
        assert status == 201, receipt
        reused = head_payload(server, receipt["saved_revision"]["revision_id"])
        # The draw's own post-command proof is of exactly this payload.
        assert len(replays) - before == 0
        assert receipt["saved_projection"]["payload_fingerprint"] == current["save_projection_fingerprint"]
    # Both cases reach the same drawn state: the complete replay (foreign HEAD
    # proof) and the reused exact proof commit the identical Saved payload.
    assert reused == head
