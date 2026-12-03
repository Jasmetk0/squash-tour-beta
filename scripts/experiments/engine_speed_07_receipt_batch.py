"""Experiment 07: private append-only receipt batches, NOT production code.

Uses the two exact baseline function bodies extracted with AST when a checkout
is available. --standalone uses the verbatim copies for an offline component run.
No sporting engine, API, or native Save is executed by this benchmark.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import random
import resource
import sqlite3
import time
from types import SimpleNamespace


def fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def authenticate_children(payload, ctx):
    receipts = {r.command_id: r for r in ctx["state"].receipts}
    for child in payload["children"]:
        receipt = receipts.get(child["request"]["command"]["command_id"])
        if receipt is None or receipt.request != child["request"] or fingerprint(receipt.result) != child["result_fingerprint"]:
            raise ValueError("Native task child differs from actual sporting receipts")


def exact_source(root):
    for path, name in (("src/beta_engine/domain/simulation_slots.py", "fingerprint"),
                       ("src/beta_engine/application/native_full_simulation.py", "authenticate_children")):
        tree = ast.parse((root / path).read_text(encoding="utf-8"))
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), globals())


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def authenticate(rows):
    authenticate_children({"children": [r["child"] for r in rows]},
                          {"state": SimpleNamespace(receipts=[SimpleNamespace(**r["receipt"]) for r in rows])})


def verify_new(row, seen):
    receipt, child = row["receipt"], row["child"]
    key = receipt["command_id"]
    if key in seen or key != child["request"]["command"]["command_id"] or receipt["request"] != child["request"] or fingerprint(receipt["result"]) != child["result_fingerprint"]:
        raise ValueError("Invalid appended receipt")
    return key


class PrivateBatch:
    """Only owns immutable encoded rows. Never accepts external prefix replacement.

    Callers must discard this object at every Save, pause, review, lease/source
    change or restart. This is not a cache across independently loaded snapshots.
    """
    def __init__(self, rows):
        self._rows = [encode(row) for row in rows]
        owned = [json.loads(row) for row in self._rows]
        authenticate(owned)
        self._seen = {row["receipt"]["command_id"] for row in owned}
        if len(self._seen) != len(owned):
            raise ValueError("Duplicate receipt")

    def append(self, row):
        raw = encode(row)
        key = verify_new(json.loads(raw), self._seen)
        self._rows.append(raw)
        self._seen.add(key)

    def finish(self):
        return [json.loads(row) for row in self._rows]


def fixture(count):
    rng = random.Random(1987)
    rows = []
    for i in range(count):
        key = f"child-{i}"
        action = "transition" if i % 8 == 7 else "next-slot"
        request = {"command": {"command_id": key, "seed": rng.randrange(2**32), "action": action}}
        result = {"week": {"season_index": 0, "week": i // 8 + 1},
                  "match_ids": [f"m-{i}-{j}" for j in range(8)] if action == "next-slot" else [],
                  "evidence": [rng.randrange(100) for _ in range(32)]}
        rows.append({"receipt": {"command_id": key, "request": request, "result": result},
                     "child": {"request": request, "result_fingerprint": fingerprint(result)}})
    return rows


def negative_tests():
    rows = fixture(3)
    batch = PrivateBatch(rows[:1])
    rows[0]["receipt"]["result"]["evidence"][0] = -1
    assert batch.finish() == fixture(1)  # external mutation cannot change owned prefix
    for bad in (rows[0], rows[1]):
        bad["receipt"]["result"]["evidence"][0] = -2
        try:
            batch.append(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("corrupt/duplicate child accepted")
    assert batch.finish() == fixture(1)
    good = fixture(3)[1]
    batch.append(good)
    assert batch.finish() == fixture(2)
    try:
        batch.append(good)
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate accepted")
    try:
        PrivateBatch(rows[:1])
    except ValueError:
        pass
    else:
        raise AssertionError("corrupt restart accepted")


def run(mode, size, db, initial=384, steps=64):
    rows = fixture(initial + steps)
    current, incoming = rows[:initial], rows[initial:]
    start, cpu = time.perf_counter(), time.process_time()
    for offset in range(0, steps, size):
        chunk = incoming[offset:offset+size]
        if mode == "A":
            authenticate(current)
            for row in chunk:
                current.append(row)
                authenticate(current)
        else:
            batch = PrivateBatch(current)
            for row in chunk:
                batch.append(row)
            current = batch.finish()
            del batch
        # Same explicit COMPONENT checkpoint and reopen in both variants.
        with sqlite3.connect(db) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS checkpoint (id INTEGER PRIMARY KEY, payload BLOB)")
            connection.execute("INSERT OR REPLACE INTO checkpoint VALUES (1, ?)", (encode(current),))
        connection.close()
        with sqlite3.connect(db) as connection:
            current = json.loads(connection.execute("SELECT payload FROM checkpoint WHERE id=1").fetchone()[0])
        connection.close()
        authenticate(current)
    wall, cpu = time.perf_counter()-start, time.process_time()-cpu
    assert current == fixture(initial + steps)
    return {"mode": mode, "batch": size, "initial": initial, "new": steps,
            "checkpoints": (steps+size-1)//size, "wall_s": wall, "cpu_s": cpu,
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "sha256": hashlib.sha256(encode(current)).hexdigest()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--standalone", action="store_true")
    p.add_argument("--repo", type=Path, default=Path.cwd())
    p.add_argument("--mode", choices=("A", "B"), required=True)
    p.add_argument("--batch", type=int, choices=(1, 16, 64), required=True)
    p.add_argument("--db", type=Path, required=True)
    args = p.parse_args()
    if not args.standalone:
        exact_source(args.repo)
    if args.db.exists():
        p.error("Use a fresh database")
    negative_tests()
    print(json.dumps(run(args.mode, args.batch, args.db)))
