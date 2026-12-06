"""[EXPERIMENT · DO NOT MERGE · PR #1991] Exact A/B parity of two produced SQLite Runs.

Compares EVERY table row by row (rows ordered by all compared columns). The only
normalized values are operational wall-clock columns, listed in the output:
any column named ``created_at``/``updated_at``/``saved_at``/``heartbeat_at`` or
ending in ``_unix``. Everything else (Saved payload envelopes, v2 node bodies and
digests, content hashes, change summaries, audit, lineage, matches, rallies)
must be byte-identical. Reports the first concrete difference per table.
Both inputs are opened read-only.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys

NORMALIZED = {"created_at", "updated_at", "saved_at", "heartbeat_at"}


def _normalized(column):
    return column in NORMALIZED or column.endswith("_unix")


_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _identifier(name):
    # Table/column names come from the compared files' own schema; accept only
    # plain identifiers so no name can change the statement's structure.
    if not isinstance(name, str) or not _IDENTIFIER.fullmatch(name):
        raise ValueError(f"unsupported SQL identifier {name!r}")
    return '"' + name + '"'


def table_rows(connection, table):
    columns = [row[0] for row in connection.execute("SELECT name FROM pragma_table_info(?)", (table,))]
    kept = [c for c in columns if not _normalized(c)]
    statement = "SELECT " + ", ".join(map(_identifier, kept)) + " FROM " + _identifier(table)
    rows = connection.execute(statement).fetchall()
    rows.sort(key=lambda r: json.dumps(r, default=repr))
    return kept, [c for c in columns if _normalized(c)], rows


def compare(left, right):
    a = sqlite3.connect(f"file:{left}?mode=ro", uri=True)
    b = sqlite3.connect(f"file:{right}?mode=ro", uri=True)
    tables_a = [r[0] for r in a.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    tables_b = [r[0] for r in b.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    report = {"left": str(left), "right": str(right), "tables_equal": tables_a == tables_b,
              "normalized_columns": {}, "differences": {}, "table_digests": {}}
    for table in sorted(set(tables_a) & set(tables_b)):
        kept_a, norm_a, rows_a = table_rows(a, table)
        kept_b, norm_b, rows_b = table_rows(b, table)
        if norm_a:
            report["normalized_columns"][table] = norm_a
        digest = hashlib.sha256(json.dumps(rows_a, default=repr).encode()).hexdigest()
        report["table_digests"][table] = [len(rows_a), digest[:16]]
        if kept_a != kept_b:
            report["differences"][table] = {"columns": [kept_a, kept_b]}
            continue
        if rows_a != rows_b:
            first = next((i for i, (x, y) in enumerate(zip(rows_a, rows_b)) if x != y), min(len(rows_a), len(rows_b)))
            detail = {"rows": [len(rows_a), len(rows_b)], "first_index": first}
            if first < min(len(rows_a), len(rows_b)):
                x, y = rows_a[first], rows_b[first]
                column = next(c for c, p, q in zip(kept_a, x, y) if p != q)
                detail["first_column"] = column
                detail["left"] = repr(x[kept_a.index(column)])[:300]
                detail["right"] = repr(y[kept_a.index(column)])[:300]
            report["differences"][table] = detail
    report["identical"] = report["tables_equal"] and not report["differences"]
    return report


if __name__ == "__main__":
    result = compare(sys.argv[1], sys.argv[2])
    print(json.dumps(result, indent=1))
    raise SystemExit(0 if result["identical"] else 1)
