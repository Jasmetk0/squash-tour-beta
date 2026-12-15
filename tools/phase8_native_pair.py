"""Compare two locally generated, unmodified FAX prestart archives. Aggregate output only."""
from collections import Counter
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect(tag):
    root = Path(os.environ["RUNNER_TEMP"])/tag/"fax-phase5"
    db = root/"archive-prestart"/"career.sqlite"
    receipt = json.loads((root/"receipt-prestart.json").read_bytes())
    proof = db.parent/"manifest.json"
    assert digest(proof) == receipt["manifest_sha256"]
    manifest = json.loads(proof.read_bytes())
    assert manifest["engine"]["commit"] == "60c378bf209b559c3809a7a6c0225aba5ee52089"
    assert digest(db) == manifest["database"]["sha256"] == digest(root/"restored-prestart.db")
    assert not Path(str(db)+"-wal").exists()
    data = json.loads((Path(tag)/"fax-proof/check.json").read_bytes())["revisions"]
    ref = json.loads((Path(tag)/"docs/diagnostics/gen2_phase6/reference.json").read_bytes())
    assert len(data) == 5
    assert [[r["id"],r["payload_sha256"]] for r in data] == ref["native_revisions"][:5]
    assert receipt["saved_head"] == data[-1]["id"] and receipt["root"] == data[-1]["payload_sha256"]
    return db, data, manifest


def structure(conn):
    assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    return dict(schema=conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall(),
                pages=conn.execute("PRAGMA page_count").fetchone()[0],
                free=conn.execute("PRAGMA freelist_count").fetchone()[0],
                size=conn.execute("PRAGMA page_size").fetchone()[0])


def isdate(value):
    if not isinstance(value, str) or not re.match(r"^\d{4}-\d\d-\d\d[ T]", value):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def differences(a,b,table):
    assert re.fullmatch(r"[a-zA-Z0-9_]+",table)
    cols = list(a.execute("SELECT name,pk FROM pragma_table_info(?) ORDER BY cid",(table,)))
    assert cols and all(re.fullmatch(r"[a-zA-Z0-9_]+",name) for name,_ in cols)
    keys = [str(i+1) for i in sorted(range(len(cols)),key=lambda i:cols[i][1]) if cols[i][1]]
    # Explicit table quoted from the trusted, fixed synthetic schema, no user input.
    query = 'SELECT * FROM "' + table + '" ORDER BY ' + (",".join(keys) or "rowid")
    diff, other = Counter(), Counter()
    count = 0
    for ra,rb in zip(a.execute(query), b.execute(query), strict=True):
        count += 1
        for (name,_),x,y in zip(cols,ra,rb,strict=True):
            if type(x) is type(y) and x == y:
                continue
            diff[name] += 1
            if not (isdate(x) and isdate(y)):
                other[name] += 1
    return dict(rows=count, differing_values=diff, not_two_timestamps=other)


def main():
    first, a, ma = inspect("A")
    second, b, mb = inspect("B")
    assert a == b and ma["scope"] == mb["scope"]
    assert ma["engine"] == mb["engine"] and ma["verification"] == mb["verification"]
    with closing(sqlite3.connect(first.as_uri()+"?mode=ro&immutable=1",uri=True)) as left, closing(
             sqlite3.connect(second.as_uri()+"?mode=ro&immutable=1",uri=True)) as right:
        u,v = structure(left),structure(right)
        assert u["schema"] == v["schema"] and u["size"] == v["size"]
        tables = [name for kind,name,_,_ in u["schema"] if kind == "table"]
        changes = {name:differences(left,right,name) for name in tables}
    with first.open("rb") as astream, second.open("rb") as bstream:
        pages = sum(astream.read(u["size"]) != bstream.read(u["size"]) for _ in range(max(u["pages"],v["pages"])))
    assert digest(first)==ma["database"]["sha256"] and digest(second)==mb["database"]["sha256"]
    print("P8_NATIVE_PAIR",json.dumps(dict(
        equal_revisions=len(a),scope_equal=True,verification_equal=True,schema_equal=True,
        sqlite=sqlite3.sqlite_version,source_files=[x["database"] for x in (ma,mb)],
        page_size=u["size"],pages=[u["pages"],v["pages"]],different_pages=pages,
        free_pages=[u["free"],v["free"]],tables=len(tables),rows=sum(x["rows"] for x in changes.values()),
        changed={name:r for name,r in changes.items() if r["differing_values"]},
        non_datetime_differences=sum(sum(r["not_two_timestamps"].values()) for r in changes.values()),
        retained=False),sort_keys=True))


if __name__=="__main__":
    assert __debug__
    main()
