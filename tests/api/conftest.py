"""Reusable, genuinely produced SQLite input for global-slot acceptance."""

from hashlib import file_digest
import os
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def prepared_slots_w52(tmp_path_factory):
    """One real W52 input and its live view. Migration always requires this setup."""
    from tests.api.test_calendar_global_slots import copy_database, ready
    from tests.api.test_calendar_tour_flow import inspect
    from tests.api.test_saved_revision_history_api import ApiServer

    root = tmp_path_factory.mktemp("global-slot-w52")
    live, seed = root / "live.db", root / "seed.db"
    with ApiServer(database_url=f"sqlite:///{live}") as server:
        ready(server, 52)
        before = inspect(server)
    # Back up after the HTTP flow so the seed includes any committed WAL pages.
    copy_database(live, seed)
    with seed.open("rb") as stream:
        fingerprint = file_digest(stream, "sha256").digest()
    yield seed, before
    with seed.open("rb") as stream:
        assert file_digest(stream, "sha256").digest() == fingerprint, (
            "A consumer modified the W52 global-slot seed"
        )


@pytest.fixture(scope="session")
def prepared_slots(tmp_path_factory, request):
    from tests.api.test_calendar_global_slots import ready
    from tests.api.test_saved_revision_history_api import ApiServer

    supplied = os.environ.get("GLOBAL_SLOT_PREPARED_DATABASE")
    if supplied:
        path = Path(supplied)
        assert path.is_file()
        return path
    width = int(os.environ.get("GLOBAL_SLOT_CALENDAR", "52"))
    if width == 52:
        # Keep custom sources and calendars independent of migration's W52 seed.
        return request.getfixturevalue("prepared_slots_w52")[0]
    path = tmp_path_factory.mktemp("real-global-slot-source") / "prepared.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        ready(server, width)
    return path


@pytest.fixture(scope="session")
def prepared_slots_v2(tmp_path_factory):
    """The same genuinely produced global-slot Run, explicitly stored as Saved v2.

    ``ready``, then every global slot of week 4 (real MatchEngine matches),
    both result confirmations and two Week Transitions, each followed by its
    explicit Tour Save, so the cold lineage has many growing native revisions.
    Only the opt-in storage variable differs.
    """
    from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
    from tests.api.test_calendar_global_slots import ready
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
    from tests.api.test_saved_revision_history_api import ApiServer

    supplied = os.environ.get("GLOBAL_SLOT_PREPARED_V2_DATABASE")
    if supplied:
        path = Path(supplied)
        assert path.is_file()
        return path
    path = tmp_path_factory.mktemp("real-global-slot-source-v2") / "prepared-v2.db"
    previous = os.environ.get(ENVIRONMENT_VARIABLE)
    os.environ[ENVIRONMENT_VARIABLE] = "saved_v2"
    try:
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            ready(server, 52)
            for number in range(1, 17):
                view = inspect(server)
                if view["next_slot"] is None:
                    break
                execute(server, command(view, "next-slot", name=f"v2-slot-{number}"))
                save_tour(server)
            for edition_id in ("parallel-a", "parallel-b"):
                execute(server, command(inspect(server), "confirm-result",
                                        name=f"{edition_id}:confirm", edition_id=edition_id))
                save_tour(server)
            for target in (5, 6):
                execute(server, command(inspect(server), "transition", name=f"v2-week-{target}"))
                save_tour(server)
    finally:
        if previous is None:
            os.environ.pop(ENVIRONMENT_VARIABLE, None)
        else:
            os.environ[ENVIRONMENT_VARIABLE] = previous
    return path


@pytest.fixture(scope="session")
def storage_fault_seed(tmp_path_factory):
    """Build the real native source once; fault tests write to private copies."""
    from tests.api.test_storage_fault_resilience_http import build_storage_fault_seed

    seed = build_storage_fault_seed(tmp_path_factory.mktemp("storage-faults"))
    with seed.open("rb") as source:
        fingerprint = file_digest(source, "sha256").digest()
    yield seed
    with seed.open("rb") as source:
        assert file_digest(source, "sha256").digest() == fingerprint, (
            "A storage-fault test changed the shared SQLite seed"
        )


@pytest.fixture(scope="session")
def saved_followup_week_two(tmp_path_factory):
    """Prepare a real W2 per calendar and storage format. Only return private copies."""
    import json
    from tempfile import TemporaryDirectory
    from threading import Lock
    from time import perf_counter

    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.infrastructure.db.models import RunSavedStorageFormatModel
    from beta_engine.infrastructure.db.saved_v2_hooks import resolve_new_run_storage
    from tests.api.test_calendar_continuation_flow import root, save_continuation
    from tests.api.test_calendar_population_sporting_checkpoint import play, prepare, save
    from tests.api.test_calendar_sporting_week_flow import advance, weekly_command
    from tests.api.test_saved_revision_history_api import ApiServer, _request
    from tests.support.followup_week_two import WeekTwoReceipt, WeekTwoSeed

    directory = tmp_path_factory.mktemp("followup-w2")
    saved = {}
    lock = Lock()

    def prepare_week(clock, storage):
        started = perf_counter()
        # A failed HTTP request or interrupted backup must never poison a retry.
        with TemporaryDirectory(dir=directory) as attempt:
            work = Path(attempt) / "live.db"
            server = ApiServer(database_url=f"sqlite:///{work}")
            try:
                with server:
                    repo, head = prepare(server, clock)
                    match, _ = play(server, head)
                    opening = save(server, match)
                    code, view = _request("GET", root(server))
                    assert code == 200 and view["saved"]
                    assert view["saved_head_revision_id"] == opening["revision_id"]
                    transition, _ = advance(server, weekly_command(view))
                    week = save_continuation(server, transition)
                    code, warm = _request("GET", root(server))
                    assert code == 200 and warm["saved"] and warm["sporting_week"]["week"] == 2
                    assert warm["saved_head_revision_id"] == week["revision_id"]
                    assert warm["run_calendar"] == clock.to_metadata()
                    assert repo.verify_branch_saved_revision_hash(revision_id=week["revision_id"])
                    opening_match = opening["payload"]["content"]["calendar_standalone_match"]
                    persisted = repo.get_branch_saved_revision(revision_id=opening["revision_id"])
                    assert opening_match == persisted.payload["content"]["calendar_standalone_match"]
                    with repo._session_factory() as session:
                        marker = session.get(RunSavedStorageFormatModel, "run")
                        assert (marker.storage_format if marker else None) == storage
                    receipt = WeekTwoReceipt(
                        opening["revision_id"], week["revision_id"],
                        json.dumps(opening_match), json.dumps(warm),
                    )
            finally:
                # __exit__ is skipped if startup itself was interrupted.
                if server.thread.is_alive():
                    server.server.should_exit = True
                    server.thread.join(timeout=10)
                runtime = getattr(server.app.state, "runtime", None)
                if runtime is not None:
                    runtime.repository._engine.dispose()
            assert not server.thread.is_alive()
            seed = WeekTwoSeed.capture(work, receipt)
        print("FOLLOWUP_SEED", clock.weeks_per_year, perf_counter() - started, flush=True)
        return seed

    def clone(width, path):
        with lock:
            key = (RunCalendar(width, width, 2030, 3), resolve_new_run_storage(None))
            if key not in saved:
                saved[key] = prepare_week(*key)
            seed = saved[key]
        return seed.clone(path)

    try:
        yield clone
    finally:
        for seed in saved.values():
            seed.verify()
