"""Fresh Python process for the other branch. Use a disposable measure.py FIFA seed."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import tempfile
from contextlib import closing, contextmanager
from itertools import count
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import measure
import pytest
from measure import FIFA, elapsed, evidence

from scripts.profile_native_week_ab import (
    copy_fixture,
    digest,
    file_sha,
    git,
    measurement_server,
    require,
    write,
)
from tools.check_fast_ci_python_lock import main as verify_lock


@contextmanager
def stage(report, name):
    row = report["stages"][name] = {}
    print(name, flush=True)
    with elapsed(row):
        yield row


def branch(path, run, key):
    return evidence(path, (run, key))


def inspect_fork(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        source, target = db.execute(
            "SELECT run_id,branch_id,forked_from_branch_id,forked_from_saved_revision_id,"
            "saved_head_revision_id FROM run_branches ORDER BY forked_from_branch_id IS NOT NULL"
        )
        run, key, parent, forked, head = source
        require(
            parent is None
            and forked is None
            and target[0] == run
            and target[2:4] == (key, head),
            "Expected one W2 source and one W3 target",
        )
        prior = db.execute(
            "SELECT parent_revision_id FROM branch_saved_revisions WHERE revision_id=?",
            (head,),
        ).fetchone()[0]
        require(
            prior and prior != head and head != target[-1], "Unexpected source lineage"
        )
        return run, key, head, prior, target[1], target[-1]


def revision_bytes(path, run, key):
    """Include clock fields when checking a prefix in the same private database."""
    with closing(
        sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.text_factory = measure.text_digest
        rows = db.execute(
            "SELECT * FROM branch_saved_revisions WHERE run_id=? AND branch_id=? ORDER BY sequence",
            (run, key),
        )
        return tuple(digest(row) for row in rows)


def player_records(state):
    return digest(
        sorted(
            (player.player_id, player.model_dump(mode="json"))
            for player in state.players
        )
    )


class ForkAudit:
    """Compare exact branch snapshots across continuation, Restore and stale commands."""

    def __init__(self, path, report, server):
        from tests.api.test_saved_revision_history_api import _request

        self.path, self.report, self.server = path, report, server
        self.request = _request
        (
            self.run,
            self.source,
            self.original,
            self.prior,
            self.target,
            self.target_head,
        ) = inspect_fork(self.path)
        self.history_bytes = revision_bytes(self.path, self.run, self.source)
        self.initial = branch(self.path, self.run, self.source)
        self.untouched_db = evidence(self.path)
        self.frozen = branch(self.path, self.run, self.target)
        self.report["target_at_start"] = self.frozen
        self.report["source_at_start"] = self.initial
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            self.initial_draft = db.execute(
                "SELECT draft_version FROM branch_working_drafts WHERE run_id=? AND branch_id=?",
                (self.run, self.source),
            ).fetchone()[0]

    def sim(self, key):
        return f"{self.server.base_url}/admin/runs/{self.run}/branches/{key}/authoritative-simulation"

    def history(self, key):
        return f"{self.server.base_url}/run-containers/{self.run}/branches/{key}/saved-revisions"

    def lineage(self, key, head):
        status, state = self.request("GET", self.history(key) + "?limit=100")
        require(
            status == 200
            and state["saved_head_revision_id"] == head
            and (not state["has_more_older"]),
            "Incomplete Saved history",
        )
        ids = [r["revision_id"] for r in state["saved_revisions"]]
        require(
            ids[-1] == head and len(ids) == len(set(ids)), "Unexpected revision lineage"
        )
        return ids

    def position(self, key, week):
        status, state = self.request("GET", self.sim(key) + "/position")
        require(
            status == 200
            and state["current_week"] == {"season_index": 0, "week": week},
            f"Expected live week {week}, status {status}",
        )
        return state

    def sporting(self, key, week):
        from beta_engine.domain.rankings.official import RankingWeek
        from beta_engine.infrastructure.db.player_sporting_state import get_sporting

        with self.server.app.state.runtime.repository._session_factory() as session:
            state = get_sporting(
                session,
                run_id=self.run,
                branch_id=key,
                week=RankingWeek(season_index=0, week=week),
            )
            return None if state is None else digest(state.model_dump(mode="json"))

    def check_stale(self, expected, label):
        require(
            branch(self.path, self.run, self.source) == expected,
            f"{label} wrote source",
        )
        require(
            branch(self.path, self.run, self.target) == self.frozen,
            f"{label} wrote target",
        )

        require(
            evidence(self.path) == self.untouched_db, f"{label} changed another table"
        )

    def verify_appended(self, count, row):
        observed = revision_bytes(self.path, self.run, self.source)
        require(
            len(observed) == len(self.history_bytes) + count
            and observed[:-count] == self.history_bytes,
            "A prior Saved revision changed",
        )
        row.update(
            unchanged_saved_prefix=len(self.history_bytes), appended_saved_rows=count
        )
        self.history_bytes = observed

    def advance_source(self):
        from test_earth_world_package_run_integration import _advance_empty_week

        with stage(self.report, "read_reopened_positions") as row:
            before = self.position(self.source, 2)
            self.untouched = self.position(self.target, 3)
            self.source_w2 = self.sporting(self.source, 2)
            require(
                self.source_w2 and self.sporting(self.source, 3) is None,
                "Bad source sporting history",
            )
            row["source_w2_sporting_sha256"] = self.source_w2
            self.source_ids = self.lineage(self.source, self.original)
            self.target_ids = self.lineage(self.target, self.target_head)
            row.update(
                source=digest(before),
                target=digest(self.untouched),
                source_history=digest(self.source_ids),
                target_history=digest(self.target_ids),
            )
        with stage(self.report, "stale_revision") as row:
            status, result = self.request(
                "POST",
                self.sim(self.source) + "/empty-week/complete",
                {
                    "command_id": "suite22-stale-week",
                    "expected_week": before["current_week"],
                    "expected_position_fingerprint": before["position_fingerprint"],
                    "expected_revision_id": self.prior,
                    "operator_label": "Earth integration acceptance",
                    "audit_reason": "Reject a valid earlier revision at the current position",
                },
            )
            row["status"] = status
            require(
                status == 409
                and result["detail"]["message"] == "expected Branch head is stale",
                "Stale revision accepted or wrong rejection",
            )
            self.check_stale(self.initial, "Stale command")
        with stage(self.report, "advance_source_with_fork_command_ids") as row:
            self.head = _advance_empty_week(
                self.server,
                run_id=self.run,
                branch_id=self.source,
                revision=self.original,
                week=2,
            )
            require(
                self.head not in (self.original, self.target_head),
                "Expected distinct new source HEAD",
            )
            row["head"] = self.head

    def check_continuation(self):
        from beta_engine.domain.rankings.official import RankingWeek
        from beta_engine.infrastructure.db.player_sporting_state import get_sporting

        with stage(self.report, "both_week_3") as row:
            row["source"] = digest(self.position(self.source, 3))
            require(
                self.position(self.target, 3) == self.untouched
                and branch(self.path, self.run, self.target) == self.frozen,
                "Fork changed with source",
            )
            self.continued_ids = self.lineage(self.source, self.head)
            require(
                self.continued_ids[:-3] == self.source_ids
                and self.lineage(self.target, self.target_head) == self.target_ids,
                "Unexpected history after continuation",
            )
            row["source_history"] = digest(self.continued_ids)
            with self.server.app.state.runtime.repository._session_factory() as session:
                states = [
                    get_sporting(
                        session,
                        run_id=self.run,
                        branch_id=key,
                        week=RankingWeek(season_index=0, week=3),
                    )
                    for key in (self.source, self.target)
                ]
                require(
                    all(
                        (
                            s is not None
                            and len(s.players) == 8
                            and (s.branch_id == key)
                            for key, s in zip(
                                (self.source, self.target), states, strict=True
                            )
                        )
                    ),
                    "Missing Week 3 sporting state",
                )
                source_players, target_players = [
                    sorted(p.player_id for p in s.players) for s in states
                ]
                require(
                    source_players == target_players
                    and len(set(source_players)) == 8
                    and (states[0].fingerprint != states[1].fingerprint),
                    "Shared owner or changed cohort",
                )
                row["players_sha256"] = [player_records(s) for s in states]
                row["distinct_players_per_branch"] = len(source_players)
                row["player_ids_sha256"] = digest(source_players)
                row["branch_sporting_hashes"] = [
                    digest(s.model_dump(mode="json")) for s in states
                ]
            self.verify_appended(3, row)
            self.untouched_db = evidence(self.path)
            self.current = branch(self.path, self.run, self.source)
            self.report["source_after_week_3"] = self.current
            for table, count in (
                ("authoritative_simulation_commands", 2),
                ("authoritative_world_events", 2),
                ("completed_week_sporting_contexts", 2),
                ("official_ranking_candidates", 3),
                ("published_official_rankings", 3),
                ("player_health_week_states", 3),
                ("player_lifecycle_week_states", 3),
                ("ranking_transition_authorities", 2),
                ("authoritative_week_transition_receipts", 2),
                ("player_sporting_week_states", 3),
            ):
                require(
                    self.current[table]["count"]
                    == self.frozen[table]["count"]
                    == count,
                    f"Unexpected {table}",
                )
            require(
                self.current["branch_saved_revisions"]["count"]
                == self.initial["branch_saved_revisions"]["count"] + 3,
                "Expected three independent source Saves",
            )

    def restore_source(self):
        restore = self.history(self.source) + f"/{self.original}/restore"
        with stage(self.report, "restore_preflight") as row:
            status, pre = self.request("GET", restore + "-preflight")
            row.update(
                status=status,
                can_restore=pre.get("can_restore"),
                blockers=pre.get("blockers"),
            )
            require(
                status == 200
                and pre["can_restore"]
                and (pre["saved_head_revision_id"] == self.head),
                "Source restore blocked",
            )
            command = {
                "expected_head_saved_revision_id": self.head,
                "expected_draft_version": pre["draft_version"],
                "expected_current_viewer_branch_id": pre["current_viewer_branch_id"],
                "explicit_confirmation": True,
            }
        with stage(self.report, "reject_stale_save") as row:
            require(
                self.initial_draft < pre["draft_version"],
                "Source draft did not advance",
            )
            status, result = self.request(
                "POST",
                f"{self.server.base_url}/run-containers/{self.run}/branches/{self.source}/working-draft/save",
                {"expected_draft_version": self.initial_draft},
            )
            row.update(
                status=status,
                expected_draft_version=self.initial_draft,
                actual_draft_version=pre["draft_version"],
            )
            require(
                status == 409
                and result["detail"]["code"] == "working_draft_version_conflict",
                "Stale Save accepted or wrong rejection",
            )
            self.check_stale(self.current, "Stale Save")
        with stage(self.report, "reject_stale_restore") as row:
            status, result = self.request(
                "POST",
                restore,
                {**command, "expected_head_saved_revision_id": self.original},
            )
            row["status"] = status
            require(
                status == 409
                and result["detail"]["code"]
                == "saved_revision_restore_version_conflict",
                "Stale Restore accepted or wrong rejection",
            )
            self.check_stale(self.current, "Stale Restore")
        with stage(self.report, "restore_source") as row:
            status, result = self.request("POST", restore, command)
            row["status"] = status
            require(status == 201, "Restore failed")
            saved = result["saved_revision"]
            safety = result["safety_checkpoint"]
            require(
                saved["kind"] == "branch_restore"
                and saved["parent_revision_id"] == self.head
                and (result["target_saved_revision_id"] == self.original)
                and (safety["saved_revision_id"] == self.head)
                and (safety["restore_saved_revision_id"] == saved["revision_id"])
                and (result["working_draft"]["status"] == "clean"),
                "Invalid safety checkpoint",
            )
            self.restored_head = row["restored_head"] = saved["revision_id"]
            del result, saved

    def check_restore(self):
        with stage(self.report, "restored_source_only") as row:
            row["source"] = digest(self.position(self.source, 2))
            require(
                self.position(self.target, 3) == self.untouched
                and branch(self.path, self.run, self.target) == self.frozen,
                "Restore wrote target",
            )
            row["source_w2_sporting_sha256"] = self.sporting(self.source, 2)
            require(
                row["source_w2_sporting_sha256"] == self.source_w2
                and self.sporting(self.source, 3) is None,
                "Restore did not restore the original Week 2 sporting state",
            )
            restored_ids = self.lineage(self.source, self.restored_head)
            require(
                restored_ids == self.continued_ids + [self.restored_head]
                and self.lineage(self.target, self.target_head) == self.target_ids,
                "Unexpected history after Restore",
            )
            row.update(
                target=digest(self.untouched),
                source_history=digest(restored_ids),
                target_history=digest(self.target_ids),
            )
            self.verify_appended(1, row)
            self.verify_checkpoint(row)
            self.report["source_restored"] = branch(self.path, self.run, self.source)
            self.report["tables_after_restore"] = evidence(self.path)

    def verify_checkpoint(self, row):
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            (checkpoint,) = db.execute(
                "SELECT saved_revision_id,target_saved_revision_id,restore_saved_revision_id "
                "FROM branch_saved_revision_checkpoints WHERE run_id=? AND branch_id=?",
                (self.run, self.source),
            )
        require(
            checkpoint == (self.head, self.original, self.restored_head),
            "Wrong safety checkpoint",
        )
        row["checkpoint_link_sha256"] = digest(checkpoint)

    def reject_corrupt_history(self):
        with stage(self.report, "corrupt_ancestor_in_private_copy") as row:
            with closing(sqlite3.connect(self.path)) as db, db:
                changed = db.execute(
                    "UPDATE branch_saved_revisions SET change_summary_json=? WHERE revision_id=? AND branch_id=?",
                    ('{"tampered":true}', self.prior, self.source),
                )
                require(changed.rowcount == 1, "Expected a single damaged ancestor")
            corrupted = evidence(self.path)
            prior = self.report["tables_after_restore"]
            changed_tables = {k for k in prior if prior[k] != corrupted[k]}
            require(
                set(prior) == set(corrupted)
                and changed_tables == {"branch_saved_revisions"},
                "Damage escaped the private Saved table",
            )
            status, result = self.request("GET", self.history(self.source))
            row["status"] = status
            require(
                status == 409
                and result["detail"]["code"] == "saved_revision_history_conflict",
                "Corrupt history accepted or wrong rejection",
            )
            require(
                evidence(self.path) == corrupted
                and branch(self.path, self.run, self.target) == self.frozen,
                "Rejected history request changed the database",
            )


def exercise(path, report):
    sys.path.insert(0, str(Path.cwd() / "tests/application"))
    from test_earth_world_package_run_integration import _measure_requests

    from tests.api.test_saved_revision_history_api import ApiServer
    from tests.support.world_packages import copy_builtin_world_packages

    api = ApiServer(database_url=f"sqlite:///{path}")
    _measure_requests(api)
    api.app.state.world_packages_root = copy_builtin_world_packages(
        path.parent / "no-fifa"
    )
    require(
        not (api.app.state.world_packages_root / "fifa_earth").exists(),
        "Unexpected source package",
    )
    audit = ForkAudit(path, report, api)
    with measurement_server(api):
        audit.advance_source()
        audit.check_continuation()
        audit.restore_source()
        audit.check_restore()
        audit.reject_corrupt_history()


def run(origin, output):
    import beta_engine

    require(
        Path(beta_engine.__file__).resolve().is_relative_to(Path.cwd() / "src"),
        "Unexpected engine checkout",
    )
    verify_lock()
    meta = json.loads((origin / "report.json").read_text(encoding="utf-8"))
    require(
        meta["passed"]
        and meta["pytest_exit"] == 0
        and not meta["sampling"]
        and meta["metadata"]["source_tree"] == git("rev-parse", "HEAD:src")
        and meta["metadata"]["config_tree"] == git("rev-parse", "HEAD:config")
        and meta["node"] == FIFA
        and meta["metadata"]["commit"] == git("rev-parse", "HEAD")
        and meta["metadata"]["driver_sha256"] == file_sha(Path(measure.__file__))
        and meta["metadata"]["lock_sha256"]
        == file_sha(Path(".github/requirements/fast-ci-linux.lock.txt"))
        and not git("status", "--porcelain")
        and not sys.flags.optimize,
        "Expected an exact clean checkout and its completed seed report",
    )
    seed = origin / "seed.sqlite"
    expected = meta["seed_sha256"]
    report = {
        "passed": False,
        "commit": meta["metadata"]["commit"],
        "driver_sha256": file_sha(Path(__file__)),
        "seed_sha256": expected,
        "fixed_ids": meta["fixed_ids"],
        "stages": {},
    }
    output.mkdir()
    try:
        with tempfile.TemporaryDirectory() as temp, elapsed(report):
            private = Path(temp).resolve() / "run.db"
            copy_fixture(seed, private, expected)
            require(evidence(private) == meta["tables"], "Unexpected input")
            with pytest.MonkeyPatch.context() as patch:
                if meta["fixed_ids"]:
                    from beta_engine.api import deps

                    # A separate namespace avoids colliding with the seed's technical IDs.
                    ids = count()
                    patch.setattr(
                        deps,
                        "uuid4",
                        lambda: uuid5(NAMESPACE_URL, f"suite22:cold:{next(ids)}"),
                    )
                exercise(private, report)
        require(
            not git("status", "--porcelain")
            and report["commit"] == git("rev-parse", "HEAD"),
            "Checkout changed",
        )
        report["passed"] = True
    finally:
        report["seed_unchanged"] = seed.is_file() and file_sha(seed) == expected
        report["passed"] = report["passed"] and report["seed_unchanged"]
        write(output / "cold.json", report)
        require(report["seed_unchanged"], "Input changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.origin, args.output)
