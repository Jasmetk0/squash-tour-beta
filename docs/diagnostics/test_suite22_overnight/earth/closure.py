"""Compare the untouched closure module with one fresh pytest process per width."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from collections import Counter
from contextlib import closing
from itertools import count
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import growth
import match_links
import measure
import process_window
import pytest
from measure import CLOSURE, elapsed, evidence, saved_kinds

from scripts.profile_native_week_ab import (
    digest,
    file_sha,
    git,
    metadata,
    require,
    sql_stats,
    write,
)
from tools.check_fast_ci_python_lock import main as verify_lock
from tools.pytest_telemetry import PytestTelemetry

MODULE = CLOSURE.split("::")[0]
NODES = {str(width): f"{CLOSURE}[{width}]" for width in (52, 80)}


class Capture:
    def __init__(self, fixed):
        self.fixed = fixed
        self.collected = []
        self.locations = {}
        self.generated = {}

    def pytest_collection_finish(self, session):
        for item in session.items:
            require(item.get_closest_marker("pr_critical"), "Critical marker lost")
            self.collected.append(item.nodeid)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_call(self, item):
        width = str(item.callspec.params["width"])
        require(NODES[width] == item.nodeid, "Width and node ID disagree")
        self.locations[item.nodeid] = item.funcargs["tmp_path"] / "result-close.db"
        if not self.fixed:
            # Stock measurement. No replacement of any test or application function.
            return (yield)

        from beta_engine.api import deps

        # Technical identifiers only. Reset for each width to match both layouts.
        indexes = count()

        def next_id():
            return uuid5(NAMESPACE_URL, f"suite22:closure:{width}:{next(indexes)}")

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(deps, "uuid4", next_id)
            result = yield
        self.generated[item.nodeid] = next(indexes)
        return result


def protected_fields(row):
    from beta_engine.domain.run_revisions import CONTENT_HASH_ALGORITHM

    values = dict(row)
    algorithm = values.pop("content_hash_algorithm")
    require(algorithm == CONTENT_HASH_ALGORITHM, "Unexpected hash algorithm")
    expected = values.pop("content_hash")
    return values, expected


def saved_entry(row):
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.run_revisions import saved_revision_content_hash
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import COMPONENT_KEY

    fields, expected = protected_fields(row)
    fields["payload"] = json.loads(fields.pop("payload_json"))
    fields["change_summary"] = json.loads(fields.pop("change_summary_json"))
    require(saved_revision_content_hash(**fields) == expected, "Invalid Saved hash")
    entry = {
        "sequence": row["sequence"],
        "kind": row["kind"],
        "id": row["revision_id"],
        "parent": row["parent_revision_id"],
        "hash": expected,
    }
    component = fields["payload"]["content"].get(COMPONENT_KEY)
    if component is not None:
        state = component["state"]
        require(
            component["fingerprint"] == canonical_hash(state),
            "Saved checkpoint digest changed",
        )
        entry.update(
            checkpoint=component["fingerprint"],
            schema=state["schema_version"],
            week=state["week"]["week"],
            closure_count=len(state.get("closures", [])),
        )
    return entry


def read_history(db):
    result = []
    previous = None
    for row in db.execute(
        "SELECT run_id,branch_id,sequence,revision_id,parent_revision_id,kind,content_hash,"
        "content_hash_algorithm,payload_schema_version,payload_json,change_summary_json "
        "FROM branch_saved_revisions WHERE run_id='run' AND branch_id='branch' ORDER BY sequence"
    ):
        require(row["parent_revision_id"] == previous, "Broken Saved parent")
        require(row["sequence"] == len(result) + 1, "Missing Saved sequence")
        previous = row["revision_id"]
        result.append(saved_entry(row))
    require(
        sum(row["kind"] == "branch_restore" for row in result) == 4,
        "Expected all four Restores",
    )
    return result


def verified_bookmarks(db):
    from beta_engine.domain.run_revisions import saved_revision_checkpoint_content_hash

    bookmarks = {}
    for row in db.execute(
        "SELECT run_id,branch_id,checkpoint_id,saved_revision_id,target_saved_revision_id,"
        "restore_saved_revision_id,kind,draft_id,draft_version,viewer_branch_id,"
        "content_hash_algorithm,content_hash FROM branch_saved_revision_checkpoints "
        "WHERE run_id='run' AND branch_id='branch'"
    ):
        fields, expected = protected_fields(row)
        require(
            saved_revision_checkpoint_content_hash(**fields) == expected,
            "Invalid bookmark",
        )
        bookmarks[row["restore_saved_revision_id"]] = row
    require(len(bookmarks) == 4, "Expected four safety checkpoints")
    return bookmarks


def restored_sources(db, history):
    bookmarks = verified_bookmarks(db)
    proof = []
    for target, restored in zip(history[-8:-4], history[-4:], strict=True):
        bookmark = bookmarks[restored["id"]]
        require(restored["kind"] == "branch_restore", "Expected a Restore")
        require(
            bookmark["saved_revision_id"] == restored["parent"],
            "Changed pre-Restore HEAD",
        )
        require(
            target["id"] == bookmark["target_saved_revision_id"], "Wrong Restore target"
        )
        require(
            target["checkpoint"] == restored["checkpoint"], "Wrong restored checkpoint"
        )
        proof.append(
            {
                "safety_checkpoint": bookmark["checkpoint_id"],
                "bookmark_hash": bookmark["content_hash"],
                "pre_restore_head": bookmark["saved_revision_id"],
                "selected_sequence": target["sequence"],
                "restored_sequence": restored["sequence"],
            }
        )
    return proof


def linked_rows(rows, field, expected):
    require(
        rows and all(row[field] == expected for row in rows),
        "Broken sporting provenance",
    )
    return digest(
        [{key: value for key, value in row.items() if key != field} for row in rows]
    )


def match_outcome(match):
    from beta_engine.domain.run_packages import canonical_hash

    projections = match["canonical_projections"]
    require(len(projections) == 2, "Missing projection")
    require(len(match["effects"]) == 2, "Missing effect")
    return {
        "match": match["match_id"],
        "command": match["command_id"],
        "seed": match["seed"],
        "input_sha256": digest(match["input_context"]),
        "projections_sha256": linked_rows(
            projections,
            "source_sporting_fingerprint",
            match["source_checkpoint_fingerprint"],
        ),
        "effects_sha256": linked_rows(
            match["effects"], "result_fingerprint", canonical_hash(match["result"])
        ),
        **match_links.linked_result(match),
    }


def award_facts(tournament, width):
    from beta_engine.domain.run_packages import canonical_hash

    source = dict(tournament)
    awards = source.pop("prepared_awards")
    policy = tournament["prepared_policy"]
    require(len(awards) == 8 and policy["validity_weeks"] == width, "Wrong policy")
    expected = canonical_hash(policy)
    require(
        all(row["source_policy_fingerprint"] == expected for row in awards),
        "Wrong awards",
    )
    return linked_rows(awards, "source_tournament_fingerprint", canonical_hash(source))


def verified_closure(closure, tournament):
    from beta_engine.domain.run_packages import canonical_hash

    require(closure["command_id"] == "close-eight-native:sf1", "Unexpected command")
    require(closure["source_week_event_count"] == 2, "Unexpected closure boundary")
    require(len(tournament["matches"]) == 7, "Wrong tournament length")
    require(len(closure["players"]) == 8, "Unexpected field")
    points = sorted(p["prepared_points"] for p in closure["players"])
    require(points == [15] * 4 + [30, 30, 60, 100], "Changed points")
    require(
        closure["source_tournament_fingerprint"] == canonical_hash(tournament),
        "Closure references another tournament",
    )
    require(
        closure["source_prepared_awards_fingerprint"]
        == canonical_hash(tournament["prepared_awards"]),
        "Closure references other awards",
    )
    return points


def sports(state, tournament, exhibition):
    (closure,) = state["closures"]
    points = verified_closure(closure, tournament)
    return {
        "schema": state["schema_version"],
        "week": state["week"],
        "population_sha256": digest(state["players"]),
        "closure_players_sha256": digest(closure["players"]),
        "champion_sha256": digest(closure["champion_player_id"]),
        "finalist_sha256": digest(closure["finalist_player_id"]),
        "points": points,
        "award_sha256": award_facts(
            tournament, state["week"]["calendar"]["weeks_per_year"]
        ),
        "policy_sha256": digest(tournament["prepared_policy"]),
        "played_counts_sha256": digest(state["week_events"][-1]["played_counts"]),
        "elimination_matches": [match_outcome(m) for m in tournament["matches"]],
        "exhibition": match_outcome(exhibition),
    }


def identities(state, history):
    week_two, tournament, exhibition, week_three = state["week_events"]
    (closure,) = state["closures"]
    require(tournament["tournament_id"] == "eight-scored", "Unexpected tournament")
    require(exhibition["match_id"] == "after-closure", "Unexpected exhibition")
    events = (week_two, tournament, closure, exhibition, week_three)
    rows = []
    for event, source in zip(events, history[-10:-5], strict=True):
        require(source["id"] == event["source_saved_head"], "Wrong source HEAD")
        require(
            source["checkpoint"] == event["source_checkpoint_fingerprint"],
            "Wrong source checkpoint",
        )
        rows.append(
            {
                "command": event["command_id"],
                "request": event["request_fingerprint"],
                "source_saved_head": event["source_saved_head"],
                "source_checkpoint": event["source_checkpoint_fingerprint"],
                "sha256": digest(event),
            }
        )
    return {
        "receipts": rows,
        "matches": [
            match_links.raw_result(m) for m in (*tournament["matches"], exhibition)
        ],
        "sports": sports(state, tournament, exhibition),
        "rejected_exhibition_link_faults": match_links.invalid_matches(exhibition),
    }


def inspect_run(path, width):
    from beta_engine.domain.run_packages import canonical_hash

    with closing(
        sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        history = read_history(db)
        restores = restored_sources(db, history)
        growth_evidence = [
            growth.proof(db, history[i], history[i + 1]) for i in (-10, -6)
        ]
        ((fingerprint, raw),) = db.execute(
            "SELECT fingerprint,payload_json FROM calendar_player_sporting_checkpoints "
            "WHERE run_id='run' AND branch_id='branch'"
        )
        state = json.loads(raw)
        require(
            fingerprint == canonical_hash(state) == history[-1]["checkpoint"]
            and state["week"]["week"] == 3
            and state["week"]["calendar"]["weeks_per_year"] == int(width),
            "Wrong live state after Restore",
        )
    tables = evidence(path)
    require(
        tables["branch_saved_revision_checkpoints"]["count"] == 4,
        "Lost Restore checkpoint",
    )
    return {
        "sqlite": sql_stats(path),
        "tables": tables,
        "saved_kinds": saved_kinds(path),
        "history": history,
        "restores": restores,
        "development": growth_evidence,
        **identities(state, history),
    }


def environment():
    import beta_engine

    require(
        Path(beta_engine.__file__).resolve().is_relative_to(Path.cwd() / "src"),
        "Unexpected engine checkout",
    )
    require(
        not sys.flags.optimize and not git("status", "--porcelain"),
        "Require a clean checkout",
    )
    verify_lock()
    meta = metadata()
    meta.update(
        affinity=sorted(os.sched_getaffinity(0)),
        sqlite=sqlite3.sqlite_version,
        lock_sha256=file_sha(Path(".github/requirements/fast-ci-linux.lock.txt")),
        driver_sha256=file_sha(Path(__file__)),
        measure_sha256=file_sha(Path(measure.__file__)),
        growth_sha256=file_sha(Path(growth.__file__)),
        links_sha256=file_sha(Path(match_links.__file__)),
        process_clock_sha256=file_sha(Path(process_window.__file__)),
        test_sha256=file_sha(Path(MODULE)),
        tests_tree=git("rev-parse", "HEAD:tests"),
        config_tree=git("rev-parse", "HEAD:config"),
    )
    return meta


def validate_telemetry(t, capture, expected):
    require(
        t.selected == len(expected)
        and t.torn_down == set(expected)
        and capture.collected == list(capture.locations) == expected
        and len(set(capture.locations.values())) == len(expected)
        and t.outcomes
        == Counter(
            {
                f"{phase}:passed": len(expected)
                for phase in ("setup", "call", "teardown")
            }
        ),
        "Incomplete closure coverage",
    )


def snapshots(paths, out):
    """Keep local evidence if postprocessing fails after a long, successful test."""
    selected = {w: paths[node] for w, node in NODES.items() if node in paths}
    try:
        return {NODES[w]: inspect_run(path, w) for w, path in selected.items()}
    except Exception:
        for width, path in selected.items():
            dest = out / f"private-{width}.sqlite"
            dest.touch(exist_ok=False)
            with (
                closing(
                    sqlite3.connect(
                        path.resolve(strict=True).as_uri() + "?mode=ro", uri=True
                    )
                ) as src,
                closing(sqlite3.connect(dest)) as target,
            ):
                src.backup(target)
        raise


def measure_layout(layout, fixed, out):
    meta = environment()
    expected = list(NODES.values()) if layout == "pair" else [NODES[layout]]
    out.mkdir()
    t = PytestTelemetry(out, partition=0, partitions=1, audit=False)
    capture = Capture(fixed)
    report = {"metadata": meta, "fixed_ids": fixed, "layout": layout, "passed": False}
    try:
        with tempfile.TemporaryDirectory() as temp:
            target = MODULE if layout == "pair" else expected[0]
            args = [
                target,
                "-vv",
                "--durations=0",
                "--basetemp",
                str(Path(temp) / "pytest"),
            ]
            with elapsed(report):
                status = t.run(args, plugins=[capture])
            report["process_through_pytest"] = process_window.through_pytest()
            report.update(
                pytest_exit=int(status),
                nodes=capture.collected,
                generated_ids=capture.generated,
                node_seconds=t.node_seconds,
                phases=t.phase_seconds,
                outcomes=t.outcomes,
            )
            require(status == 0, "Closure failure")
            validate_telemetry(t, capture, expected)
            report["states"] = snapshots(capture.locations, out)
        require(environment() == meta, "Checkout or environment changed")
        report["passed"] = True
    finally:
        write(out / "result.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", choices=("pair", *NODES))
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--fixed-ids", action="store_true", help="Separate identity control"
    )
    args = parser.parse_args()
    measure_layout(args.layout, args.fixed_ids, args.output.resolve())
