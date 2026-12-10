"""Native Tour Execute decodes its unchanged Saved HEAD once per transaction.

Real HTTP/SQLite/MatchEngine on a genuinely produced 8-player Run (no mocked
API). Each case works on an isolated SQLite copy of the same prepared state and
compares the default path with the forced original path, in which the
post-write context decodes the Saved HEAD again. Observers only count calls;
an injected fault or row change runs inside the real Execute transaction.
"""

import sqlite3

import pytest
from sqlalchemy import text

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

EDITION = "reuse-cup"


@pytest.fixture(scope="module", params=["saved_v1", "saved_v2"])
def prepared(request, tmp_path_factory):
    """Saved state at the Edition's week, just before its first-ever submit."""
    from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE

    path = tmp_path_factory.mktemp(f"execute-reuse-{request.param}") / "prepared.db"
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
                "simulation_seed": 517,
                "edition_id": EDITION,
                "name": "Reuse Cup",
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
    yield request.param, path


@pytest.fixture(autouse=True)
def deterministic_ids(monkeypatch):
    """New Saved/audit identities from a fixed sequence, restarted per arm.

    Later fingerprints and seeds bind the actual Saved HEAD ids, so two arms
    can only be compared byte for byte when both mint the same ids.
    """
    import hashlib

    import beta_engine.api.deps as deps

    counters = {}

    def factory(kind):
        counters[kind] = counters.get(kind, 0) + 1
        return f"{kind}-{hashlib.sha256(f'reuse:{kind}:{counters[kind]}'.encode()).hexdigest()[:32]}"

    monkeypatch.setattr(deps, "_new_product_entity_id", factory)
    return counters


def copy_case(tmp_path, prepared, name, ids=None):
    if ids is not None:
        ids.clear()
    _, source = prepared
    target = tmp_path / f"{name}.db"
    with sqlite3.connect(source) as source_db, sqlite3.connect(target) as target_db:
        source_db.backup(target_db)
    return target


@pytest.fixture
def observed(monkeypatch):
    """Count Saved HEAD decodes and accepted reuses; delegate unchanged."""
    from beta_engine.application import calendar_tour_saved_source_reuse as reuse
    from beta_engine.infrastructure.db import native_fork_source_projection as projection

    calls = {"decodes": 0, "reuses": 0, "offered": [], "force_original": False}
    decode = projection.decoded_global_tour_source
    reusable = reuse.reusable_saved_sources

    def counted_decode(*args, **kwargs):
        calls["decodes"] += 1
        return decode(*args, **kwargs)

    def counted_reusable(carrier, session, revision):
        calls["offered"].append((revision.run_id, revision.branch_id))
        if calls["force_original"]:
            return None
        value = reusable(carrier, session, revision)
        calls["reuses"] += value is not None
        return value

    monkeypatch.setattr(projection, "decoded_global_tour_source", counted_decode)
    monkeypatch.setattr(reuse, "reusable_saved_sources", counted_reusable)
    return calls


def live_rows(path):
    """Every coupled live row and the Saved history, byte for byte."""
    with sqlite3.connect(path) as db:
        rows = {}
        for table, order in (
            ("calendar_player_sporting_checkpoints", "run_id, branch_id"),
            ("calendar_tour_authorities", "run_id, branch_id"),
            ("player_lifecycle_week_states", "1"),
            ("player_tour_entry_triggers", "1"),
        ):
            try:
                rows[table] = db.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
            except sqlite3.OperationalError:
                rows[table] = None
        rows["saved"] = db.execute(
            "SELECT revision_id, sequence, content_hash FROM branch_saved_revisions ORDER BY sequence, revision_id"
        ).fetchall()
        rows["head"] = db.execute(
            "SELECT branch_id, saved_head_revision_id FROM run_branches ORDER BY branch_id").fetchall()
        rows["drafts"] = db.execute(
            "SELECT draft_id, draft_version, status, base_revision_id FROM branch_working_drafts ORDER BY draft_id"
        ).fetchall()
    return rows


def comparable(rows):
    """Live rows without wall-clock columns and the random Saved identities."""
    out = {}
    for key in ("calendar_player_sporting_checkpoints", "calendar_tour_authorities"):
        out[key] = [row[:4] for row in rows[key]] if rows[key] is not None else None
    return out


def players(server):
    return [p["player_id"] for p in inspect(server)["players"]][:4]


def cycle(server):
    """submit, approve, draw, every slot, confirm, transition; Save after each step."""
    results = []
    entrants = players(server)
    for action in ("submit", "approve", "draw"):
        result, _ = execute(server, command(
            inspect(server), action, name=EDITION + ":" + action, edition_id=EDITION,
            data={"player_ids": entrants} if action == "submit" else None))
        results.append(result)
        save_tour(server)
    slot = 0
    while (view := inspect(server))["next_slot"] is not None:
        slot += 1
        result, _ = execute(server, command(view, "next-slot", name=f"{EDITION}:slot-{slot}"))
        results.append(result)
        save_tour(server)
    result, _ = execute(server, command(inspect(server), "confirm-result", name=EDITION + ":confirm",
                                        edition_id=EDITION))
    results.append(result)
    save_tour(server)
    result, _ = execute(server, command(inspect(server), "transition", name="after-" + EDITION))
    results.append(result)
    final = save_tour(server)
    return results, final


def head_payload(server):
    repository = server.app.state.runtime.repository
    head = inspect(server)["saved_head_revision_id"]
    return repository.get_branch_saved_revision(revision_id=head).payload


def run_arm(tmp_path, prepared, observed, ids, name, *, original):
    path = copy_case(tmp_path, prepared, name, ids)
    observed.update(decodes=0, reuses=0, offered=[], force_original=original)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        results, _ = cycle(server)
        view = inspect(server)
        payload = head_payload(server)
    counts = dict(decodes=observed["decodes"], reuses=observed["reuses"])
    return path, results, view, payload, counts


def test_execute_reuses_its_pre_write_saved_decode_with_identical_results(
        tmp_path, prepared, observed, deterministic_ids):
    path_a, results_a, view_a, payload_a, counts_a = run_arm(
        tmp_path, prepared, observed, deterministic_ids, "original", original=True)
    path_b, results_b, view_b, payload_b, counts_b = run_arm(
        tmp_path, prepared, observed, deterministic_ids, "reuse", original=False)

    assert counts_a["reuses"] == 0
    # submit, approve, draw, confirm and transition each reuse exactly once;
    # a proven next-slot increment never runs the full post-write context.
    assert counts_b["reuses"] >= 5
    assert counts_a["decodes"] - counts_b["decodes"] == counts_b["reuses"]

    assert results_b == results_a
    assert payload_b == payload_a
    for key in ("state", "checkpoint_fingerprint", "tour_fingerprint", "players", "draft_version"):
        assert view_b[key] == view_a[key]
    assert comparable(live_rows(path_b)) == comparable(live_rows(path_a))
    # Identical Saved history: ids, sequence and content hash of every revision.
    assert live_rows(path_b)["saved"] == live_rows(path_a)["saved"]


def _inject_after_write(monkeypatch, statement):
    """Run ``statement`` in the real Execute transaction right after its write."""
    from beta_engine.application.calendar_tour_service import CalendarTourService

    original = CalendarTourService._install_prepared

    def install(self, session, request, prepared_command):
        out = original(self, session, request, prepared_command)
        statement(session)
        return out

    monkeypatch.setattr(CalendarTourService, "_install_prepared", install)


def _submit_request(server):
    view = inspect(server)
    cmd = command(view, "submit", name=EDITION + ":submit", edition_id=EDITION,
                  data={"player_ids": players(server)})
    code, preview = _request("POST", tour_url(server) + "/preview", cmd)
    assert code == 200, preview
    return {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True}


def _rejected_arm(tmp_path, prepared, observed, monkeypatch, name, statement, *, original):
    path = copy_case(tmp_path, prepared, name)
    before = live_rows(path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        request = _submit_request(server)
        observed.update(decodes=0, reuses=0, offered=[], force_original=original)
        with monkeypatch.context() as patch:
            _inject_after_write(patch, statement)
            code, body = _request("POST", tour_url(server) + "/execute", request)
        reuses = observed["reuses"]
        after_view = inspect(server)
    return code, body, reuses, before, live_rows(path), after_view


@pytest.mark.parametrize("change", ["moved_head", "corrupt_head_row"])
def test_changed_or_corrupt_saved_head_between_contexts_decodes_and_rejects_as_before(
        tmp_path, prepared, observed, monkeypatch, change):
    def moved_head(session):
        parent = session.execute(text(
            "SELECT r.parent_revision_id FROM run_branches b JOIN branch_saved_revisions r "
            "ON r.revision_id = b.saved_head_revision_id WHERE b.branch_id = 'branch'")).scalar_one()
        session.execute(text("UPDATE run_branches SET saved_head_revision_id = :p WHERE branch_id = 'branch'"),
                        {"p": parent})
        session.expire_all()

    def corrupt_head_row(session):
        session.execute(text(
            "UPDATE branch_saved_revisions SET change_summary_json = :tampered "
            "WHERE revision_id = (SELECT saved_head_revision_id FROM run_branches WHERE branch_id = 'branch')"),
            {"tampered": '{"tampered":true}'})
        session.expire_all()

    statement = {"moved_head": moved_head, "corrupt_head_row": corrupt_head_row}[change]
    original = _rejected_arm(tmp_path, prepared, observed, monkeypatch, change + "-a", statement, original=True)
    reuse = _rejected_arm(tmp_path, prepared, observed, monkeypatch, change + "-b", statement, original=False)

    for code, body, reuses, before, after, view in (original, reuse):
        assert code == 409, body
        assert reuses == 0
        # The whole Execute rolled back, including the injected statement.
        assert after == before
        assert view["saved"]
    assert reuse[1] == original[1]


def test_rollback_retry_after_lost_response_and_restart(tmp_path, prepared, observed, monkeypatch,
                                                       deterministic_ids):
    from beta_engine.application import calendar_tour_service

    outcomes = {}
    for name, original in (("original", True), ("reuse", False)):
        path = copy_case(tmp_path, prepared, "retry-" + name, deterministic_ids)
        before = live_rows(path)
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            request = _submit_request(server)
            observed.update(decodes=0, reuses=0, offered=[], force_original=original)

            def late_failure(point):
                if point == "after_native_replay":
                    raise ValueError("Injected failure after the post-write verification")

            with monkeypatch.context() as patch:
                patch.setattr(calendar_tour_service, "_fault_injection_point", late_failure)
                code, body = _request("POST", tour_url(server) + "/execute", request)
            assert code == 409, body
            assert live_rows(path) == before
            assert observed["reuses"] == (0 if original else 1)

            # The same request again, then once more as if its response were lost.
            first = _request("POST", tour_url(server) + "/execute", request)
            assert first[0] == 201, first
            assert _request("POST", tour_url(server) + "/execute", request) == first
            view = inspect(server)
            body = {"expected_draft_version": view["draft_version"],
                    "expected_calendar_tour_fingerprint": view["tour_fingerprint"]}
            assert _request("POST", tour_url(server) + "/save", body)[0] == 201
            # A retried Save after a lost response cannot create a second revision.
            assert _request("POST", tour_url(server) + "/save", body)[0] == 409
            reuses_before_restart = observed["reuses"]
        # A fresh process continues from the committed state.
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            observed.update(reuses=0)
            restarted = inspect(server)
            assert restarted["saved"]
            result, _ = execute(server, command(restarted, "approve", name=EDITION + ":approve",
                                                edition_id=EDITION))
            save_tour(server)
            outcomes[name] = (first[1], result, head_payload(server),
                              comparable(live_rows(path)), live_rows(path)["saved"], observed["reuses"])
        if not original:
            assert reuses_before_restart == 2
            assert outcomes[name][5] == 1
    a, b = outcomes["original"], outcomes["reuse"]
    assert b[:5] == a[:5]


def test_native_fork_keeps_its_own_path_and_independence(tmp_path, prepared, observed):
    from tests.api.test_native_fork_public_continuation import fork

    path = copy_case(tmp_path, prepared, "fork")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        source = inspect(server)["saved_head_revision_id"]
        created = fork(server, source)
        target = created["branch_id"]
        observed.update(decodes=0, reuses=0, offered=[], force_original=False)
        fork_url = server.base_url + f"/admin/runs/run/branches/{target}/calendar-tour"
        code, fork_view = _request("GET", fork_url)
        assert code == 200, fork_view
        fork_before = fork_view["state"]
        # The original Branch still reuses its own pre-write decode ...
        result, _ = execute(server, command(inspect(server), "submit", name=EDITION + ":submit",
                                            edition_id=EDITION, data={"player_ids": players(server)}))
        assert observed["reuses"] == 1
        # ... which is never offered for, or applied to, the fork.
        assert all(branch == "branch" for _, branch in observed["offered"])
        code, fork_after = _request("GET", fork_url)
        assert code == 200 and fork_after["state"] == fork_before
        save_tour(server)
        assert inspect(server)["saved"]
