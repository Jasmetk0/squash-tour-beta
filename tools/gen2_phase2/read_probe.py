"""Time the first page of a career and the opening of finished tournaments, in a fresh process.

    PYTHONPATH=src:. SQUASH_GEN2_PROFILE=fast python tools/gen2_phase2/read_probe.py CAREER.sqlite [LIMIT_GIB]

It only reads, but use a copy. Prints one JSON row per page with a digest of the complete answer.
LIMIT_GIB tells the engine that it has only that much memory for all its processes.
"""
import hashlib, json, resource, sqlite3, sys, time
from contextlib import closing


def main(database, limit=0.0):
    from fastapi.testclient import TestClient
    from beta_engine.api.gen2_admin import create_gen2_admin_app
    from beta_engine.experiment_gen2 import inspection_budget as budget
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    if limit:
        free, most = budget._available, int(limit * 2**30)
        def available():
            used = ((budget.resident_mib() or 0) + budget.held_mib()) * 2**20
            known = free()
            return max(0, most - used if known is None else min(known, most - used))
        budget._available = available
    with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as db:
        branch, header = db.execute("SELECT branch_id, header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()
    run = json.loads(header)["run_id"]
    def put(label, started, body):
        print(json.dumps({"page": label, "s": round(time.perf_counter() - started, 3), "kb": len(body) // 1024,
                          "digest": hashlib.sha256(body).hexdigest()[:16]}), flush=True)
    base = f"/admin/runs/{run}/branches/{branch}/calendar-tour"
    started = time.perf_counter()
    with TestClient(create_gen2_admin_app(database, run, branch)) as client:
        def get(label, path="", started=None):
            started = started or time.perf_counter()
            answer = client.get(base + path)
            if answer.status_code != 200:
                raise SystemExit(f"{path}: {answer.status_code} {answer.text[:500]}")
            put(label, started, answer.content)
            return answer.json()
        view = get("first page", started=started)
        get("page again")
        found = []
        def walk(value):
            if isinstance(value, dict):
                if isinstance(value.get("editions"), list) and "season_index" in value:
                    found.append([row.get("edition_id") for row in value["editions"] if isinstance(row, dict)])
                for item in value.values(): walk(item)
            elif isinstance(value, list):
                for item in value: walk(item)
        walk(view.get("deferred_history") or {})
        for season in found:
            ids = [i for i in season if i]
            for edition in dict.fromkeys(ids[:3] + ids[-6:]):
                get(edition[-28:], f"/closed-history?edition_id={edition}")
    print(json.dumps({"self_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
                      "largest_child_mib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024}))


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.0)
