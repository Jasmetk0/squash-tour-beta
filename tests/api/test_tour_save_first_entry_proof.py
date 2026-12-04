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


def test_first_entry_save_reuses_the_inspected_proof_of_the_identical_payload(
    tmp_path, before_first_entry, replays,
):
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
            status, receipt = post_save(server, save_request(view))
            assert status == 201, receipt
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


@pytest.fixture
def derivations(monkeypatch):
    """Observe every Save-boundary value derived once; delegate unchanged.

    Each observer recomputes the original full derivation and asserts that the
    reused value is exactly equal. It never changes a value or a decision.
    """
    import json

    from beta_engine.application import calendar_native_tour_context as context
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalCompetitionCheckpoint
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as sporting
    from beta_engine.infrastructure.db import repositories

    seen = {"capture": [], "context": [], "texts": []}
    capture, body_fingerprint, payload_text = (
        sporting.capture_checkpoint, context._checkpoint_body_fingerprint, context.working_payload_text)

    def observed_capture(session, payload, evidence, **kwargs):
        state = capture(session, payload, evidence, **kwargs)
        component = payload["content"].get(sporting.COMPONENT_KEY)
        previous = kwargs.get("_previous_read")
        if component is not None:
            assert component["fingerprint"] == canonical_hash(component["state"])
            parent = kwargs.get("_signed_parent_component")
            seen["capture"].append(previous is not None and state is previous.state
                                   and type(state) is GlobalCompetitionCheckpoint
                                   and (parent is None or parent["fingerprint"] != component["fingerprint"]))
        return state

    def observed_body_fingerprint(checkpoint, body):
        value = body_fingerprint(checkpoint, body)
        assert value == canonical_hash(body)
        seen["context"].append(type(checkpoint) is GlobalCompetitionCheckpoint)
        return value

    def observed_text(payload):
        text = payload_text(payload)
        assert text == repositories._to_json(payload)
        assert json.loads(text) == payload
        seen["texts"].append(text)
        return text

    monkeypatch.setattr(sporting, "capture_checkpoint", observed_capture)
    monkeypatch.setattr(context, "_checkpoint_body_fingerprint", observed_body_fingerprint)
    monkeypatch.setattr(context, "working_payload_text", observed_text)
    return seen


def test_save_boundary_derives_each_exact_value_once_with_identical_results(
    tmp_path, before_first_entry, replays, derivations, monkeypatch,
):
    """The reused fingerprint, proof key and row text equal the full derivations.

    The global v13 checkpoint fingerprint is taken from this Save's own strict
    read of the unchanged frozen model, and the written row text is the very
    text whose digest keyed the completed Working proof. The committed payload
    equals that of the original complete path (proofs cleared)."""
    from beta_engine.infrastructure.db import repositories

    import hashlib

    import beta_engine.api.deps as deps

    results = {}
    for arm in ("reuse", "forced"):
        # The same id sequence in both arms, so both write comparable bytes.
        counters = {}

        def ids(kind, counters=counters):
            counters[kind] = counters.get(kind, 0) + 1
            return f"{kind}-{hashlib.sha256(f'derived:{kind}:{counters[kind]}'.encode()).hexdigest()[:32]}"

        monkeypatch.setattr(deps, "_new_product_entity_id", ids)
        path = drawn_case(tmp_path, before_first_entry, f"derived-{arm}")
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            enter_approve_draw(server)
            save_tour(server)  # a due draw is saved before any match
            # A played match changes the live global checkpoint itself.
            execute(server, command(inspect(server), "next-match", name="derived-match"))
            view = inspect(server)
            if arm == "forced":
                clear_proofs(server)
            derivations["capture"].clear()
            derivations["texts"].clear()
            status, receipt = post_save(server, save_request(view))
            assert status == 201, receipt
            payload = head_payload(server, receipt["saved_revision"]["revision_id"])
            results[arm] = payload
            # A changed live checkpoint really was captured, through the reuse.
            assert any(derivations["capture"]), derivations["capture"]
            # Exactly one row text was derived for the proof key; on the
            # replayed path it is the text written, byte for byte.
            assert len(derivations["texts"]) == 1
            assert (derivations["texts"][0] == repositories._to_json(payload)) is True
            after = inspect(server)
            assert after["saved"] and after["save_projection_fingerprint"] == view["save_projection_fingerprint"]
    # The dirty Inspect/post-command context derived the v13 fingerprint too.
    assert any(derivations["context"])
    assert results["reuse"] == results["forced"]


def test_failed_save_after_the_proof_key_rolls_back_and_retries_exactly(
    tmp_path, before_first_entry, replays, monkeypatch,
):
    """A failure after the row text was prepared leaves no revision and no
    stale text; the retry commits exactly the payload of an untouched Save."""
    from beta_engine.infrastructure.db import repositories

    original = repositories._saved_revision_content_hash_from_new_canonical_parts
    failures = []

    def fail_once(**kwargs):
        if not failures:
            failures.append(kwargs["payload_json"])
            raise ValueError("injected failure after the prepared row text")
        return original(**kwargs)

    path = drawn_case(tmp_path, before_first_entry, "rollback")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        enter_approve_draw(server)
        view = inspect(server)
        count = revision_count(path)
        monkeypatch.setattr(repositories, "_saved_revision_content_hash_from_new_canonical_parts", fail_once)
        status, detail = post_save(server, save_request(view))
        assert status == 409 and "injected failure" in str(detail), detail
        assert revision_count(path) == count
        assert not inspect(server)["saved"]
        before = len(replays)
        status, receipt = post_save(server, save_request(inspect(server)))
        assert status == 201, receipt
        assert len(replays) - before == 0  # the exact proof is still valid
        retried = head_payload(server, receipt["saved_revision"]["revision_id"])
        assert failures == [repositories._to_json(retried)]
    monkeypatch.setattr(repositories, "_saved_revision_content_hash_from_new_canonical_parts", original)

    path = drawn_case(tmp_path, before_first_entry, "rollback-control")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        enter_approve_draw(server)
        status, receipt = post_save(server, save_request(inspect(server)))
        assert status == 201, receipt
        assert head_payload(server, receipt["saved_revision"]["revision_id"]) == retried


def test_first_saved_inspect_rebinds_an_oversize_live_checkpoint_by_its_exact_bytes(
    tmp_path, before_first_entry, monkeypatch,
):
    """With the value caches bypassed (as for the W16 checkpoint), the Save's
    strict read records the canonical hash of exactly the live bytes; the first
    Saved Inspect then rebinds the unchanged row without hashing it again and
    answers exactly as with no record. Changed bytes are decoded again."""
    import json as json_module

    from beta_engine.infrastructure.db import native_fork_source_projection as projection

    monkeypatch.setattr(projection, "MAX_LIVE_COMPONENT_BYTES", 1)
    known = []
    lookup = projection.known_live_value_fingerprint

    def observed_lookup(repository, **kwargs):
        value = lookup(repository, **kwargs)
        known.append(value is not None)
        return value

    monkeypatch.setattr(projection, "known_live_value_fingerprint", observed_lookup)
    views = {}
    for arm in ("rebind", "forgotten"):
        path = drawn_case(tmp_path, before_first_entry, f"oversize-{arm}")
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            enter_approve_draw(server)
            status, receipt = post_save(server, save_request(inspect(server)))
            assert status == 201, receipt
            repository = server.app.state.runtime.repository
            if arm == "forgotten":
                with repository._revision_validation_lock:
                    repository._live_value_fingerprints.clear()
            known.clear()
            view = inspect(server)
            assert view["saved"]
            head = receipt["saved_revision"]["revision_id"]
            views[arm] = json_module.dumps(view, sort_keys=True).replace(head, "HEAD")
            assert known and known[0] is (arm == "rebind")
            # A real later change of the live row is decoded again, not rebound.
            with repository._session_factory() as session:
                from beta_engine.infrastructure.db.models import CalendarPlayerSportingCheckpointModel
                row = session.get(CalendarPlayerSportingCheckpointModel, ("run", "branch"))
                raw = row.payload_json
            changed = json_module.dumps(json_module.loads(raw), sort_keys=True, indent=1)
            assert changed != raw
            assert projection.known_live_value_fingerprint(
                repository, run_id="run", branch_id="branch", kind="calendar_player_sporting_checkpoint",
                raw=changed) is None
    assert views["rebind"] == views["forgotten"]
