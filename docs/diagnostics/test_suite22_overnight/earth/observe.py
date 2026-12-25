"""Opt-in observations inside the diagnostic process only. No replacement responses."""

from __future__ import annotations

import hashlib
import time
from collections import Counter
from contextlib import contextmanager
from functools import wraps
from threading import Lock


def large_payload(args, kwargs):
    # Read only attributes already present on a loaded row. Never issue lazy SQL.
    model = args[0] if args else kwargs.get("model")
    raw = getattr(model, "__dict__", {}).get("payload_json")
    if not isinstance(raw, str) or len(raw) < 1_000_000:
        return None
    h = hashlib.sha256()
    for offset in range(0, len(raw), 1_000_000):
        h.update(raw[offset : offset + 1_000_000].encode("utf-8"))
    return h.digest(), len(raw)


class Observations:
    def __init__(self):
        self.lock = Lock()
        self.active = None
        self.payload_counts = Counter()

    @contextmanager
    def request(self, row):
        checks = {}
        sql = Counter()
        payloads = Counter()
        self.active = checks, sql, payloads
        try:
            yield
        finally:
            self.active = None
            row.update(
                checks=checks,
                sql=sql,
                distinct_large_payloads=len(payloads),
                large_payload_occurrences=sorted(payloads.values(), reverse=True),
            )
            self.payload_counts.update(payloads)

    def before_cursor_execute(
        self, conn, cursor, statement, parameters, context, executemany
    ):
        active = self.active
        if active:
            _, sql, _ = active
            tokens = statement.split(maxsplit=1)
            command = tokens[0].upper() if tokens else ""
            with self.lock:
                sql["cursor_executions"] += 1
                if (
                    command == "SELECT"
                    and "branch_saved_revisions" in statement.lower()
                ):
                    sql["saved_selects"] += 1

    def trace(self, name, original):
        @wraps(original)
        def timed(*args, **kwargs):
            active = self.active
            if not active:
                return original(*args, **kwargs)
            checks, _, payloads = active
            start = time.thread_time_ns()
            try:
                return original(*args, **kwargs)
            finally:
                end = time.thread_time_ns()
                key = (
                    large_payload(args, kwargs)
                    if name == "_to_branch_saved_revision"
                    else None
                )
                with self.lock:
                    row = checks.setdefault(name, Counter())
                    row["calls"] += 1
                    row["inclusive_cpu_ns"] += end - start
                    if name == "_from_json":
                        raw = args[0] if args else kwargs.get("payload")
                        if isinstance(raw, str) and len(raw) >= 1_000_000:
                            row["large_calls"] += 1
                            row["large_characters"] += len(raw)
                            row["large_inclusive_cpu_ns"] += end - start
                    if name in (
                        "_validated_saved_revision_core_in_session",
                        "_validate_saved_revision_once",
                    ):
                        row["materialize_requested"] += int(
                            kwargs.get("materialize_payload", True)
                        )
                    if key is not None:
                        payloads[key] += 1
                        row["large_inclusive_cpu_ns"] += end - start
                        row["component_checks_requested"] += int(
                            kwargs.get("validate_components", True)
                        )
                        row["decoded_payload_supplied"] += int(
                            kwargs.get("_decoded_payload") is not None
                        )
                        row["large_calls"] += 1
                        row["large_characters"] += key[1]
                        row["digest_cpu_ns"] += time.thread_time_ns() - end

        return timed

    @contextmanager
    def install(self, patch):
        from sqlalchemy import event
        from sqlalchemy.engine import Engine

        from beta_engine.application.authoritative_run_simulation_driver import (
            AuthoritativeRunSimulationDriver as Driver,
        )
        from beta_engine.infrastructure.db import repositories
        from beta_engine.infrastructure.db.repositories import (
            SimulationPersistenceRepository as Repo,
        )

        for owner, names in (
            (
                Repo,
                (
                    "_validated_branch_revision_lineage_core_in_session",
                    "_validated_saved_revision_core_in_session",
                    "_validate_saved_revision_once",
                    "_to_branch_saved_revision",
                ),
            ),
            (
                repositories,
                (
                    "_from_json",
                    "load_saved_run_package_state",
                    "load_saved_calendar_match",
                ),
            ),
            (Driver, ("_position", "_packages")),
        ):
            for name in names:
                descriptor = vars(owner)[name]
                if isinstance(descriptor, staticmethod):
                    wrapper = staticmethod(self.trace(name, descriptor.__func__))
                else:
                    if not callable(descriptor):
                        raise TypeError(f"Unexpected descriptor for {name}")
                    wrapper = self.trace(name, descriptor)
                patch.setattr(owner, name, wrapper)
        listener = self.before_cursor_execute
        event.listen(Engine, "before_cursor_execute", listener)
        try:
            yield
        finally:
            event.remove(Engine, "before_cursor_execute", listener)
