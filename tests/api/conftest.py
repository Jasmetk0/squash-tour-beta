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
    """Build the identical W2 input once per Run clock, never share a writable copy."""
    from contextlib import closing
    import sqlite3
    from time import perf_counter

    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from tests.api.test_calendar_continuation_flow import root, save_continuation
    from tests.api.test_calendar_population_sporting_checkpoint import play, prepare, save
    from tests.api.test_calendar_sporting_week_flow import advance, weekly_command
    from tests.api.test_saved_revision_history_api import ApiServer, _request

    directory = tmp_path_factory.mktemp("followup-w2")
    saved = {}

    def backup(source, target):
        assert not target.exists()
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(target)) as dst:
                src.backup(dst)

    def prepare_week(clock):
        started = perf_counter()
        work = directory / f"{clock.weeks_per_year}.db"
        seed = work.with_suffix(".seed")
        with ApiServer(database_url=f"sqlite:///{work}") as server:
            repo, head = prepare(server, clock)
            match, _ = play(server, head)
            opening = save(server, match)
            code, view = _request("GET", root(server))
            assert code == 200 and view["saved"]
            transition, _ = advance(server, weekly_command(view))
            week = save_continuation(server, transition)
            assert repo.verify_branch_saved_revision_hash(revision_id=week["revision_id"])
        backup(work, seed)
        with seed.open("rb") as stream:
            digest = file_digest(stream, "sha256").digest()
        print("FOLLOWUP_SEED", clock.weeks_per_year, perf_counter() - started, flush=True)
        return seed, digest, opening["revision_id"], week["revision_id"]

    def clone(width, path):
        clock = RunCalendar(width, width, 2030, 3)
        if clock not in saved:
            saved[clock] = prepare_week(clock)
        seed, _, opening_id, week_id = saved[clock]
        backup(seed, path)
        return opening_id, week_id

    yield clone
    for seed, digest, _, _ in saved.values():
        with seed.open("rb") as stream:
            assert file_digest(stream, "sha256").digest() == digest
