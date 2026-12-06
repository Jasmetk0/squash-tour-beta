#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Gen II-L tamper / recovery matrix.

  experiment_gen2_tamper.py SRC ROOT

SRC is a production fixture (read-only); ROOT holds the slice's reference.json
(the real engine's step-1 request and Save receipt on the same SRC). Every case
works on its OWN copy of a freshly imported Gen II-L store; crashes are real
process deaths (os._exit inside a child process at a named point).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from beta_engine.experiment_gen2.ledger import (  # noqa: E402
    TOUR_KEY,
    G2Store,
    link_of,
    sha,
    u_text,
)
from beta_engine.experiment_gen2.runtime import G2Runtime  # noqa: E402


def _open(path, **kw):
    store = G2Store(path)
    return store, G2Runtime.open(store, "run", "branch", **kw)


def _outcome(fn):
    try:
        value = fn()
        return {"result": "accepted", **({"value": value} if value is not None else {})}
    except Exception as exc:  # noqa: BLE001 - the matrix records every rejection
        return {"result": "rejected", "error": f"{type(exc).__name__}: {str(exc)[:160]}"}


def _head(store):
    return store.db.execute("SELECT head_revision_id, head_root FROM g2_branches WHERE branch_id='branch'").fetchone()


def _rewrite_head(store, mutate):
    """Re-sign the HEAD header after ``mutate(header)`` (a consistent forger)."""
    rid, _ = _head(store)
    header = json.loads(store.db.execute("SELECT header FROM g2_revisions WHERE revision_id=?", (rid,)).fetchone()[0])
    mutate(header)
    raw = u_text(header).encode()
    store.db.execute("UPDATE g2_revisions SET header=?, root=? WHERE revision_id=?", (raw, sha(raw), rid))
    store.db.execute("UPDATE g2_branches SET head_root=? WHERE branch_id='branch'", (sha(raw),))
    return header


def _forge_last_event(store):
    """Change one derived match value and re-sign EVERYTHING consistently."""
    lineage = store.verify_lineage("run", "branch")
    header = lineage.headers[0][2]
    events = list(lineage.head_events)
    old = events[-1]
    marker = next(m for m in ('"total_elapsed_seconds":', '"rally_elapsed_seconds":', '"estimated_shot_count":',
                              '"current_form":', '"seed":') if m in old)
    at = old.index(marker) + len(marker)
    end = at
    while old[end] not in ",}":
        end += 1
    value = old[at:end]
    forged = repr(float(value) + 0.001) if "." in value else str(int(value) + 1)
    events[-1] = old[:at] + forged + old[end:]
    n = len(events)
    parent = store.db.execute("SELECT parent_link FROM g2_entries WHERE link=?",
                              (header["checkpoint"]["ledger"]["link"],)).fetchone()[0]
    body = events[-1].encode()
    link = link_of("run", parent, n, sha(body))
    store.db.execute("INSERT INTO g2_entries VALUES (?,?,?,?,?,?)", ("run", link, parent, n, sha(body), body))
    frame = lineage.blobs[header["checkpoint"]["frame"]]
    from beta_engine.experiment_gen2.ledger import checkpoint_state_text

    new_fp = sha(checkpoint_state_text(frame, events))
    old_fp = header["checkpoint"]["fingerprint"]
    tour = json.loads(lineage.blobs[header["components"]["content"][TOUR_KEY]].replace(old_fp, new_fp))
    tour["fingerprint"] = sha(u_text(tour["state"]))
    tour_text = u_text(tour)
    store.db.execute("INSERT OR IGNORE INTO g2_blobs VALUES ('run',?,?)", (sha(tour_text), tour_text.encode()))

    def mutate(h):
        h["checkpoint"]["fingerprint"] = new_fp
        h["checkpoint"]["ledger"]["link"] = link
        h["components"]["content"][TOUR_KEY] = sha(tour_text)
        h["change_summary"]["tour_fingerprint"] = tour["fingerprint"]
    _rewrite_head(store, mutate)


# ------------------------------------------------------------------ child process operations

def child(op, path, root):
    ref = json.loads(Path(root, "reference.json").read_text())
    step = next(o for o in ref["ops"] if o["op"] == "step")
    store, rt = _open(path, semantic=False)
    if op == "crash-in-draft-write":
        os.environ["G2_CRASH"] = "draft_before_commit"
        rt.execute(step["request"])
    elif op == "execute-only":
        rt.execute(step["request"])
    elif op == "crash-before-save-commit":
        rt.execute(step["request"])
        os.environ["G2_CRASH"] = "save_before_commit"
        rt.save(step["receipt"]["revision_id"])
    elif op == "crash-after-entries":
        rt.execute(step["request"])
        os.environ["G2_CRASH"] = "save_after_entries"
        rt.save(step["receipt"]["revision_id"])
    print("child completed without crash")


def _run_child(op, path, root):
    proc = subprocess.run([sys.executable, __file__, "_child", op, str(path), str(root)],
                          capture_output=True, text=True)
    return proc.returncode


# ------------------------------------------------------------------ matrix

def matrix(src, root):
    root = Path(root)
    ref = json.loads((root / "reference.json").read_text())
    step = next(o for o in ref["ops"] if o["op"] == "step")
    work = root / "tamper"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    base = work / "base.g2"
    from beta_engine.experiment_gen2.migrate import import_run

    store = G2Store(base, create=True)
    import_run(src, store, check_production_hash=False)
    store.close()
    rows = []

    def case(name, expected, fn):
        path = work / f"{len(rows):02d}-{name}.g2"
        shutil.copy(base, path)
        try:
            outcome = fn(path)
        except Exception:  # noqa: BLE001
            outcome = {"result": "harness-error", "error": traceback.format_exc()[-400:]}
        ok = outcome.get("result") == expected or outcome.get("verdict") == expected
        rows.append({"case": name, "expected": expected, **outcome, "pass": bool(ok)})
        print(json.dumps(rows[-1])[:400], flush=True)

    def tampered_open(sql, *, semantic=True, args=()):
        def fn(path):
            s = G2Store(path)
            s.db.execute(sql, args)
            s.close()
            return _outcome(lambda: _open(path, semantic=semantic) and None)
        return fn

    # 1 historical node changed (an OLD ledger entry no current step needs)
    case("historical_node_changed", "rejected", tampered_open(
        "UPDATE g2_entries SET body = CAST(replace(CAST(body AS TEXT), '\"week\":', '\"week\" :') AS BLOB) WHERE seq = 1"))

    # 2 missing node: a component referenced only by an OLD revision
    def missing_old_component(path):
        s = G2Store(path)
        lineage = s.verify_lineage("run", "branch")
        from beta_engine.experiment_gen2.ledger import _component_digests

        head = set(_component_digests(lineage.headers[0][2]))
        old_only = sorted({d for _, _, h in lineage.headers[1:] for d in _component_digests(h)} - head)
        s.db.execute("DELETE FROM g2_blobs WHERE digest=?", (old_only[0],))
        s.close()
        return _outcome(lambda: _open(path) and None)
    case("missing_old_node", "rejected", missing_old_component)

    # 3 forged delta, every hash/link/root re-signed consistently
    def forged(semantic):
        def fn(path):
            s = G2Store(path)
            _forge_last_event(s)
            s.close()
            return _outcome(lambda: _open(path, semantic=semantic) and None)
        return fn
    case("forged_delta_resigned+integrity_only", "accepted", forged(False))
    case("forged_delta_resigned+sporting_fold", "rejected", forged(True))

    # 4 invalid hash column (bytes unchanged, declared digest/root wrong)
    case("invalid_entry_digest", "rejected", tampered_open(
        "UPDATE g2_entries SET entry_digest = '" + "1" * 64 + "' WHERE seq = 2"))
    case("invalid_revision_root", "rejected", tampered_open(
        "UPDATE g2_revisions SET root = '" + "2" * 64 + "' WHERE sequence = 3"))

    # 5 forged parent (HEAD re-signed to bind its grandparent's root)
    def forged_parent(path):
        s = G2Store(path)
        lineage = s.verify_lineage("run", "branch")
        grand_root = lineage.headers[2][1]
        _rewrite_head(s, lambda h: h.__setitem__("parent_root", grand_root))
        s.close()
        return _outcome(lambda: _open(path) and None)
    case("forged_parent", "rejected", forged_parent)

    # 6 foreign Run / Branch
    def foreign_run(path):
        s = G2Store(path)
        rid, root_ = _head(s)
        for table in ("g2_entries", "g2_blobs", "g2_revisions"):
            s.db.execute(f"UPDATE {table} SET run_id='foreign'")  # noqa: S608 - fixed table names
        s.close()
        return _outcome(lambda: _open(path) and None)
    case("foreign_run_rows", "rejected", foreign_run)

    def foreign_branch(path):
        s = G2Store(path)
        rid, root_ = _head(s)
        s.db.execute("INSERT INTO g2_branches VALUES ('run','branch-2',?,?)", (rid, root_))
        s.close()
        return _outcome(lambda: G2Runtime.open(G2Store(path), "run", "branch-2") and None)
    case("foreign_branch_pointer", "rejected", foreign_branch)

    # 7 corrupted runtime-adjacent state: checkpoint frame and draft journal
    case("corrupted_checkpoint_frame", "rejected", tampered_open(
        "UPDATE g2_blobs SET body = CAST(replace(CAST(body AS TEXT), '\"schema_version\":', '\"schema_version\" :') AS BLOB) "
        "WHERE instr(CAST(body AS TEXT), ?) > 0", args=('"\\u0000g2:events"',)))

    def corrupted_draft(path):
        assert _run_child("execute-only", path, root) == 0
        s = G2Store(path)
        s.db.execute("UPDATE g2_drafts SET body = CAST(replace(CAST(body AS TEXT), 'g2-step-1', 'g2-step-X') AS BLOB)")
        s.close()
        store, rt = _open(path, semantic=False)
        return {"result": "rejected" if (rt.recovery or {}).get("status") == "rejected" else "accepted",
                "recovery": rt.recovery, "head_intact": rt.head_id == _head(store)[0]}
    case("corrupted_draft_journal", "rejected", corrupted_draft)

    # 8 runtime vs history mismatch
    def fingerprint_mismatch(path):
        s = G2Store(path)
        _rewrite_head(s, lambda h: h["checkpoint"].__setitem__("fingerprint", "3" * 64))
        s.close()
        return _outcome(lambda: _open(path) and None)
    case("checkpoint_fingerprint_vs_events", "rejected", fingerprint_mismatch)

    def tour_binding_mismatch(path):
        s = G2Store(path)
        lineage = s.verify_lineage("run", "branch")
        header = lineage.headers[0][2]
        tour = json.loads(lineage.blobs[header["components"]["content"][TOUR_KEY]])
        tour["state"]["checkpoint_fingerprint"] = "4" * 64
        tour["fingerprint"] = sha(u_text(tour["state"]))
        text = u_text(tour)
        s.db.execute("INSERT INTO g2_blobs VALUES ('run',?,?)", (sha(text), text.encode()))
        _rewrite_head(s, lambda h: h["components"]["content"].__setitem__(TOUR_KEY, sha(text)))
        s.close()
        return _outcome(lambda: _open(path) and None)
    case("tour_vs_checkpoint_binding", "rejected", tour_binding_mismatch)

    def draft_result_mismatch(path):
        assert _run_child("execute-only", path, root) == 0
        s = G2Store(path)
        seq, base_root, parent, link, body = s.db.execute(
            "SELECT seq, base_root, parent_link, link, body FROM g2_drafts").fetchone()
        item = json.loads(body)
        item["events"] = ["5" * 64]  # journal claims a different result, re-linked
        body = u_text(item)
        from beta_engine.experiment_gen2.ledger import draft_link_of

        s.db.execute("UPDATE g2_drafts SET body=?, link=?", (body.encode(),
                     draft_link_of("run", "branch", base_root, parent, seq, sha(body))))
        s.close()
        store, rt = _open(path, semantic=False)
        return {"result": "rejected" if (rt.recovery or {}).get("status") == "rejected" else "accepted",
                "recovery": rt.recovery}
    case("draft_vs_replayed_result", "rejected", draft_result_mismatch)

    # 9 interrupted Save (real process death before COMMIT), then recovery + Save
    def interrupted(op):
        def fn(path):
            head_before = _head(G2Store(path))
            code = _run_child(op, path, root)
            store, rt = _open(path, semantic=False)
            head_after = _head(store)
            recovered = rt.recovery
            saved = rt.save(step["receipt"]["revision_id"])
            compat = rt.compat_content_hash()
            ok = (code == 91 and head_after == head_before and (recovered or {}).get("status") == "recovered"
                  and compat == step["receipt"]["content_hash"])
            return {"result": "recovered" if ok else "failed", "exit_code": code,
                    "head_unchanged": head_after == head_before, "recovery": recovered,
                    "content_hash_equal": compat == step["receipt"]["content_hash"], "saved_seq": saved["sequence"]}
        return fn
    case("interrupted_save_before_commit", "recovered", interrupted("crash-before-save-commit"))
    case("interrupted_save_mid_write", "recovered", interrupted("crash-after-entries"))

    # 10 repeated Save / stale concurrent writer / exact retry
    def repeated(path):
        store, rt = _open(path, semantic=False)
        other_store, other = _open(path, semantic=False)
        first = rt.execute(step["request"])
        rt.save(step["receipt"]["revision_id"])
        again = _outcome(lambda: rt.save("saved-revision-duplicate"))
        retry = rt.execute(step["request"])  # exact retry returns the receipt
        stale = _outcome(lambda: other.execute(step["request"]))  # foreign commit detected
        stale_save = _outcome(lambda: other.save("saved-revision-stale"))
        ok = (again["result"] == "rejected" and retry == first and stale_save["result"] == "rejected"
              and _head(store)[0] == step["receipt"]["revision_id"])
        return {"result": "rejected" if ok else "accepted", "second_save": again, "retry_equal": retry == first,
                "stale_writer_execute": stale, "stale_writer_save": stale_save,
                "full_reverifications_other": other_store.counters.full_reverifications}
    case("repeated_and_stale_save", "rejected", repeated)

    # 11 rollback (failure after the revision row, before COMMIT; same process)
    def rollback(path):
        store, rt = _open(path, semantic=False)
        before = _head(store), store.db.execute("SELECT count(*) FROM g2_revisions").fetchone()[0]
        rt.execute(step["request"])
        os.environ["G2_FAULT"] = "save_after_revision"
        failed = _outcome(lambda: rt.save(step["receipt"]["revision_id"]))
        del os.environ["G2_FAULT"]
        after = _head(store), store.db.execute("SELECT count(*) FROM g2_revisions").fetchone()[0]
        rt.save(step["receipt"]["revision_id"])
        compat = rt.compat_content_hash()
        ok = failed["result"] == "rejected" and before == after and compat == step["receipt"]["content_hash"]
        return {"result": "rolled-back" if ok else "failed", "fault": failed, "unchanged_after_fault": before == after,
                "content_hash_after_retry_equal": compat == step["receipt"]["content_hash"]}
    case("rollback_then_save", "rolled-back", rollback)

    # 12 restart mid-operation: death inside the draft write, then death after it
    def restart_mid(path):
        code = _run_child("crash-in-draft-write", path, root)
        store, rt = _open(path, semantic=False)
        no_draft = rt.recovery is None and store.db.execute("SELECT count(*) FROM g2_drafts").fetchone()[0] == 0
        result = rt.execute(step["request"])
        rt.close()
        store.close()
        ok = code == 91 and no_draft and json.loads(json.dumps(result)) == step["result"]
        return {"result": "recovered" if ok else "failed", "exit_code": code, "draft_absent_after_crash": no_draft,
                "re_execute_equal": json.loads(json.dumps(result)) == step["result"]}
    case("restart_mid_draft_write", "recovered", restart_mid)

    def restart_after_draft(path):
        assert _run_child("execute-only", path, root) == 0  # the process ends with an unsaved draft
        store, rt = _open(path, semantic=False)
        rt.save(step["receipt"]["revision_id"])
        compat = rt.compat_content_hash()
        ok = (rt.recovery or {}).get("status") == "recovered" and compat == step["receipt"]["content_hash"]
        return {"result": "recovered" if ok else "failed", "recovery": rt.recovery,
                "content_hash_equal": compat == step["receipt"]["content_hash"]}
    case("restart_with_unsaved_draft", "recovered", restart_after_draft)

    summary = {"cases": len(rows), "passed": sum(r["pass"] for r in rows), "rows": rows}
    (root / "tamper.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({"cases": summary["cases"], "passed": summary["passed"]}))
    if summary["passed"] != summary["cases"]:
        raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1] == "_child":
        child(*sys.argv[2:5])
    else:
        matrix(*sys.argv[1:3])
