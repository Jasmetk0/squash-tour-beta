"""Synthetic, disposable parentless L5 careers for engine tests and measurements.

This does not create a stock store, choose a real FAX/ATP checkpoint, or
implement new package rules. Production still reviews/validates every input.
"""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from http.client import RemoteDisconnected
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from urllib.parse import quote

from tests.support.gen2_http import call, full_view, run_cli, save_request, serve_process


@dataclass(frozen=True, slots=True)
class RankedMain:
    """One supported test edition; add a separate Q/Main spec when natively bound."""

    edition_id: str = "native-cup"
    name: str = "Native Cup"
    announcement_week: int = 2
    week: int = 3
    season: int = 0
    size: int = 4
    start_slot: int = 1
    seed: int = 891

    def document(self, calendar):
        if self.size not in (4, 8):
            raise ValueError("Current parentless Gen II supports ranked Main sizes 4 or 8")
        points = {"champion": 100, "finalist": 60, "semifinal": 30}
        if self.size == 8:
            points["quarterfinal"] = 15
        return {
            "package_type": "Category",
            "package_id": f"{self.edition_id}-profile",
            "source_version": 1,
            "provenance": {"description": "Original fictional tournament for internal testing"},
            "explicit_scope": ["native_tour_edition"],
            "entities": [{
                "source_entity_id": self.edition_id,
                "entity_kind": "calendar_tournament_edition.v2",
                "entity_schema_version": 2,
                "scope": "native_tour_edition",
                "payload": {
                    "schema_version": "calendar_tournament_edition.v2",
                    "simulation_seed": self.seed,
                    "edition_id": self.edition_id,
                    "name": self.name,
                    "week": {"calendar": calendar, "season_index": self.season, "week": self.week},
                    "announcement_week": {
                        "calendar": calendar, "season_index": self.season, "week": self.announcement_week,
                    },
                    "start_slot": self.start_slot,
                    "main_entrant_count": self.size,
                    "ranked": True,
                    "validity_weeks": calendar["weeks_per_year"],
                    "point_table": points,
                },
            }],
        }


@dataclass(frozen=True, slots=True)
class NativeScenario:
    name: str = "Generated Gen II career"
    population: int = 8
    seed: int = 802
    year: int = 2030
    width: int = 52
    offset: int = 1
    seasons: int = 2
    main: RankedMain | None = None

    @property
    def calendar(self):
        return {
            "schema_version": "run_calendar.v1",
            "weeks_per_year": self.width,
            "season_start_year_week": self.offset,
            "start_year": self.year,
            "season_count": self.seasons,
        }

    def create(self, database, *, source=None):
        database = Path(database).absolute()
        _require_new_database(database)
        args = (
            "create", database, "--name", self.name, "--world", "official_fax_world",
            "--players", self.population, "--seed", self.seed, "--year", self.year,
            "--weeks", self.width, "--offset", self.offset, "--seasons", self.seasons,
        )
        if self.main is not None:
            if source is None:
                source = database.with_name(f"{database.name}.package.json")
            source = Path(source).absolute()
            if source.resolve() in {entry.resolve() for entry in _database_paths(database)}:
                raise ValueError("A generated Package source must not alias the database or its sidecars")
            document = self.main.document(self.calendar)
            with source.open("x", encoding="utf-8") as output:
                json.dump(document, output, sort_keys=True)
            args += ("--edition-package", source)
        elif source is not None:
            raise ValueError("A generated Package source needs an explicit Main spec")
        preview = run_cli(*args)
        assert preview["preview_only"] and preview["calendar"] == self.calendar
        assert preview["command"]["generation"]["target_pool_size"] == self.population
        if self.main is not None:
            assert preview["edition_package"]["edition_id"] == self.main.edition_id
        _require_new_database(database)
        opening = run_cli(*args, "--confirm", preview["preview_fingerprint"])
        assert opening == {**preview, "preview_only": False, "root": opening["root"]}
        return NativeCareer(database, opening)


def _database_paths(database):
    return tuple(database.with_name(database.name + suffix) for suffix in ("", "-journal", "-wal", "-shm"))


def _require_new_database(database):
    for entry in _database_paths(database):
        if entry.exists() or entry.is_symlink():
            raise FileExistsError(entry)


@dataclass(frozen=True, slots=True)
class NativeCareer:
    database: Path
    opening: dict

    @property
    def root(self):
        return self.opening["revision_id"]

    @property
    def source(self):
        return self.opening["branch_id"]

    @property
    def run(self):
        return self.opening["run_id"]

    def owner(self, branch=None):
        return ("--run", self.run, "--branch", branch or self.source)

    def route(self, branch=None):
        run = quote(self.run, safe="")
        pointer = quote(branch or self.source, safe="")
        return f"/admin/runs/{run}/branches/{pointer}/calendar-tour"

    @contextmanager
    def serve(self, *, branch=None, crash_at=None, startup_timeout=40):
        # Strip inherited fault flags so normal benchmark samples are uncontaminated.
        env = os.environ.copy()
        for key in ("G2_FAULT", "G2_CRASH", "G2_CRASH_SKIP"):
            env.pop(key, None)
        with serve_process(
            self.database, *self.owner(branch), env=env, crash_at=crash_at,
            startup_timeout=startup_timeout,
        ) as (base, health, child):
            assert health["engine"] == "gen2"
            yield NativeTour(base + self.route(branch), child)

    def audit(self, *, branch=None):
        """Anchor-free replay in a separate process, not the live server's cache."""
        report = run_cli("audit", self.database, *self.owner(branch))
        assert report["started_at"] == self.root and report["anchor"] == "not-used"
        return report

    def fork(self, *, branch, revision):
        # Fork from the generated source pointer only. A nested fork needs
        # independent verification of its pointer and inherited sporting owner.
        proc = subprocess.run(
            [sys.executable, "-m", __name__, str(self.database), self.run, self.source, branch, revision],
            check=True, capture_output=True, text=True, timeout=120,
        )
        receipt = json.loads(proc.stdout)
        assert (receipt["pointer"], receipt["revision_id"]) == (branch, revision)
        return receipt

    def sqlite(self):
        """Open an independent read-only connection; caller closes it."""
        return sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True)


@dataclass(frozen=True, slots=True)
class NativeTour:
    url: str
    process: subprocess.Popen

    def view(self):
        return call("GET", self.url, 200)

    def full_view(self):
        """The overview with every finished tournament, also where the server only lists them."""
        return full_view(self.url)

    def lineage(self):
        """Read the normal newest page; scenario-specific tests may paginate."""
        return call("GET", self.url + "/saved-revisions", 200)

    def review(self, action, name, *, seed=231, edition_id=None, data=None, expected=200):
        view = self.view()
        cmd = {
            "action": action,
            "command_id": name,
            "edition_id": edition_id,
            "expected_saved_head": view["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
            "expected_tour_fingerprint": view["tour_fingerprint"],
            "seed": seed,
            "operator_label": "Admin",
            "audit_reason": "Reviewed actual configured native Tour operation",
            "data": data or {},
        }
        preview = call("POST", self.url + "/preview", expected, cmd)
        assert self.view() == view
        if expected != 200:
            return preview
        return {
            "command": cmd,
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        }

    def execute(self, reviewed, *, expected=201):
        return call("POST", self.url + "/execute", expected, reviewed)

    def step(self, action, name, *, seed=231, edition_id=None, data=None):
        return self.execute(self.review(action, name, seed=seed, edition_id=edition_id, data=data))

    def save(self, *, view=None):
        before = self.view() if view is None else view
        receipt = call("POST", self.url + "/save", 201, save_request(before))
        after = self.view()
        assert receipt["saved_revision"]["content_hash_algorithm"] == "g2.l5"
        assert receipt["saved_revision"]["parent_revision_id"] == before["saved_head_revision_id"]
        assert after["saved"] and after["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
        return after

    def crash_during_save(self, view):
        """Verify intentional process death rather than a timeout or HTTP 500."""
        try:
            call("POST", self.url + "/save", 201, save_request(view))
        except (RemoteDisconnected, ConnectionResetError):
            assert self.process.wait(timeout=10) == 91
        else:
            raise AssertionError("Native Save did not reach the configured crash failpoint")

    def revision(self, revision, *, expected=200):
        return call("GET", self._revision_path(revision), expected)

    def restore_review(self, revision, *, expected=200):
        return call("GET", self._revision_path(revision) + "/restore-preflight", expected)

    def restore(self, revision, *, review=None, expected=201):
        if review is None:
            review = self.restore_review(revision)
        expected_review = review["review"]
        receipt = call("POST", self._revision_path(revision) + "/restore", expected,
                       {**expected_review, "explicit_confirmation": True})
        if expected == 201:
            assert receipt["schema_version"] == "gen2_saved_restore_receipt.v1"
            assert receipt["target_saved_revision"] == review["target_saved_revision"]
            assert receipt["saved_revision"]["parent_revision_id"] == expected_review["expected_head_revision_id"]
            assert receipt["saved_revision"]["parent_root"] == expected_review["expected_head_root"]
            assert receipt["working_draft"]["status"] == "clean"
        return receipt

    def _revision_path(self, revision):
        return self.url + "/saved-revisions/" + quote(revision, safe="")


def _fork(path, run, source, pointer, revision):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, source)) as runtime,
    ):
        before = runtime.head_id, runtime.head_root
        result = runtime.fork(pointer, revision)
        assert tuple(store.branch_head(run, source)) == before
    print(json.dumps(result))


if __name__ == "__main__":
    _fork(*sys.argv[1:])
