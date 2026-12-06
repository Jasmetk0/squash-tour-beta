"""[EXPERIMENT · DO NOT MERGE · PR #1991] Fail-closed matrix on disposable copies.

For each tamper case a fresh backup of the read-only input is modified directly
in SQLite (after dropping the insert-only triggers, as a tamperer would), then a
NEW process of ``experiment_incremental_history.py inspect`` performs the cold
Tour read with the current environment (A or an opt-in arm). The expected
verdict is a non-200 response for every case; ``control`` must stay 200.
"""

from __future__ import annotations

import json
import re
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _ancestor(connection, offset=8):
    rows = connection.execute(
        "SELECT revision_id, payload_json FROM branch_saved_revisions ORDER BY sequence").fetchall()
    return rows[len(rows) - offset]


def _nodes_of(connection, envelope):
    root = json.loads(envelope)["saved_v2"]["root"]
    body = connection.execute("SELECT body FROM saved_revision_nodes WHERE digest=?", (root,)).fetchone()[0]
    children = json.loads(body.partition("\n")[0])["c"]
    return root, children


def case_control(connection):
    pass


def case_changed_node_bytes(connection):
    _rid, envelope = _ancestor(connection)
    root, children = _nodes_of(connection, envelope)
    target = children[-1] if children else root
    body = connection.execute("SELECT body FROM saved_revision_nodes WHERE digest=?", (target,)).fetchone()[0]
    header, _, data = body.partition("\n")
    index = next(i for i, ch in enumerate(data) if ch.isdigit())
    changed = data[:index] + ("1" if data[index] != "1" else "2") + data[index + 1:]  # same length
    connection.execute("UPDATE saved_revision_nodes SET body=? WHERE digest=?", (header + "\n" + changed, target))


def case_missing_node(connection):
    _rid, envelope = _ancestor(connection)
    root, children = _nodes_of(connection, envelope)
    target = children[0] if children else root
    connection.execute("DELETE FROM saved_revision_nodes WHERE digest=?", (target,))


def case_truncated_node_body(connection):
    """Interrupted physical write: the tail of a reachable node body is lost."""
    _rid, envelope = _ancestor(connection)
    root, children = _nodes_of(connection, envelope)
    target = children[-1] if children else root
    body = connection.execute("SELECT body FROM saved_revision_nodes WHERE digest=?", (target,)).fetchone()[0]
    connection.execute("UPDATE saved_revision_nodes SET body=? WHERE digest=?", (body[: len(body) // 2], target))


def case_orphan_uncommitted_node(connection):
    """Interrupted Save before its revision row: an unreferenced node must not change authority (expect 200)."""
    run_id = connection.execute("SELECT run_id FROM saved_revision_nodes LIMIT 1").fetchone()[0]
    connection.execute("INSERT INTO saved_revision_nodes (run_id, digest, body) VALUES (?, ?, ?)",
                       (run_id, "f" * 64, '{"c":[]}\nuncommitted'))


def case_invalid_content_hash(connection):
    rid, _ = _ancestor(connection)
    connection.execute("UPDATE branch_saved_revisions SET content_hash=? WHERE revision_id=?", ("0" * 64, rid))


def case_foreign_run_envelope(connection):
    rid, envelope = _ancestor(connection)
    value = json.loads(envelope)
    value["saved_v2"]["run_id"] = "foreign-run"
    connection.execute("UPDATE branch_saved_revisions SET payload_json=? WHERE revision_id=?",
                       (json.dumps(value, sort_keys=True, separators=(",", ":")), rid))


def case_foreign_branch_owner(connection):
    rid, _ = _ancestor(connection)
    connection.execute("UPDATE branch_saved_revisions SET branch_id='foreign-branch' WHERE revision_id=?", (rid,))


def case_downgraded_inline_payload(connection):
    rid, _ = _ancestor(connection)
    connection.execute("UPDATE branch_saved_revisions SET payload_json='{}' WHERE revision_id=?", (rid,))


CASES = {name[5:]: fn for name, fn in sorted(globals().items()) if name.startswith("case_")}
ACCEPTED = {"control", "orphan_uncommitted_node"}  # expected 200; every other case must fail closed


def main(argv=None):
    source, root = map(Path, (argv or sys.argv[1:])[:2])
    root.mkdir(parents=True, exist_ok=False)
    results = {}
    for name, mutate in CASES.items():
        copy = root / f"{name}.sqlite"
        with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as src, sqlite3.connect(copy) as dst:
            src.backup(dst)
        with sqlite3.connect(copy) as connection:
            for (trigger,) in connection.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall():
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", trigger):
                    raise ValueError(f"unsupported trigger name {trigger!r}")
                connection.execute("DROP TRIGGER " + '"' + trigger + '"')
            mutate(connection)
        out = subprocess.run([sys.executable, str(HERE / "experiment_incremental_history.py"), "inspect",
                              "--input", str(copy), "--root", str(root / f"{name}-run"), "--keep-responses"],
                             capture_output=True, text=True, env=os.environ)
        report = json.loads((root / f"{name}-run" / "report.json").read_text())
        cold = report["phases"][0]
        detail = (root / f"{name}-run" / "calendar-tour-cold.json").read_text()[:240]
        results[name] = {"status": cold["status"], "detail": detail, "exit": out.returncode,
                         "fail_closed": cold["status"] == 200 if name in ACCEPTED else cold["status"] != 200}
    summary = {"flags": {k: v for k, v in os.environ.items() if k.startswith("BETA_ENGINE_")},
               "all_expected": all(r["fail_closed"] for r in results.values()), "cases": results}
    (root / "tamper.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
