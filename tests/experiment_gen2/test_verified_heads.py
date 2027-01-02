"""A head that passed its complete verification is not verified again, but still read again."""

import json
import lzma
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from beta_engine.experiment_gen2 import verified_heads

FLAG = verified_heads.FLAG


def _header(kind="calendar_tour_authority", *, parent=None, steps=(), target=None, content="a"):
    return {"kind": kind, "parent_revision_id": parent, "steps": list(steps),
            "change_summary": {"target_saved_revision_id": target},
            "top": {}, "components": {"tour": content}, "summary": content, "tour_fingerprint": content,
            "checkpoint_fingerprint": content, "payload_schema_version": "v"}


def test_only_exact_copies_of_an_ancestor_share_its_proof():
    base = ("r1", "root1", _header())
    later = ("r2", "root2", _header(parent="r1", steps=["s"], content="b"))

    def roots(header):
        return list(verified_heads._equal_heads([("r3", "root3", header), later, base]))

    restore = verified_heads.RESTORE
    assert roots(_header(restore, parent="r2", target="r1")) == ["root3", "root1"]
    assert roots(_header(verified_heads.FORK, parent="r2", content="b")) == ["root3", "root2"]
    # Not a copy: other content, own steps, an unknown source, or an ordinary Save.
    assert roots(_header(restore, parent="r2", target="r1", content="b")) == ["root3"]
    assert roots(_header(restore, parent="r2", target="r1", steps=["s"])) == ["root3"]
    assert roots(_header(restore, parent="r2", target="gone")) == ["root3"]
    assert roots(_header(parent="r2", content="b")) == ["root3"]
    # A header naming itself ends the search.
    assert roots(_header(restore, parent="r2", target="r3")) == ["root3", "root3"]


def test_unknown_values_leave_the_switch_off():
    for value in ("", "0", "on", "disk"):
        with patch.dict(os.environ, {FLAG: value}):
            assert verified_heads.mode() is None
    runtime = SimpleNamespace(_replay=False)
    seen = []
    runtime.closed = {"tour.editions": SimpleNamespace(base=3)}
    with patch.dict(os.environ, {FLAG: "0"}):
        verified_heads.check(runtime, ["whole chain"], seen.append)
    assert seen == [["whole chain"]] and not runtime._head_proven


def exercise_saves(source, work, opened, restart, verified, original, run, branch):
    """Play from the first Finals to the end on a proven head, then compare with a real verification."""
    from beta_engine.experiment_gen2.l2 import TOUR_KEY
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    path = work / "played.sqlite"
    shutil.copyfile(source, path)
    with closing(L5Store(path, run_id=run)) as store:
        chain = store.authenticated_lineage(run, branch)[::-1]
        start = next(i for i, (_, _, header) in enumerate(chain)
                     if store.get_json(header["components"][TOUR_KEY])["frame"]["week"]["season_index"] >= 1)
        assert 0 < start < len(chain) - 20
        store.db.execute("UPDATE l5_branches SET head_revision_id=?, head_root=? WHERE branch_id=?",
                         (*chain[start][:2], branch))
        store.db.executemany("DELETE FROM l5_revisions WHERE revision_id=?", [(rid,) for rid, _, _ in chain[start + 1:]])
    proofs = Path(str(path) + ".verified")
    proofs.unlink(missing_ok=True)

    def play(path, rows, *, on_first=lambda: None):
        with opened(path) as rt:
            for index, (rid, root, header) in enumerate(rows):
                for digest in header["steps"]:
                    rt.execute(rt.store.get_json(digest))
                rt.save(rid)
                assert rt.head_root == root and rt._head_proven
                if not index:
                    on_first()

    restart()
    with patch.object(verified_heads, "_DEPTH", 7):
        play(path, chain[start + 1:], on_first=proofs.unlink)  # deleted while the career is open
    restart()
    assert verified(path) == 0
    # Everything a complete verification of this head reads is proven by the short load.
    with opened(path) as rt:
        full, lineage = {}, rt.store.authenticated_lineage(run, branch)
        rt.store.read_trace = full
        original(rt, rt.native_qmain, lineage)
        rt.store.read_trace = None
        [extra] = [value for (_, root), value in verified_heads._PROCESS.items() if root == rt.head_root]
        closed = verified_heads._closed_history(rt)
        assert full.keys() <= closed.keys() | extra
        outside = sorted(full.keys() - closed.keys())
        kinds = [outside[0], outside[-1]]
        kinds += [rt.closed[name].element_digests(rt.sink)[-1]
                  for name in ("tour.receipts", "tour.rankings", "tour.results", "lifecycle.states", "cp.events")]
    for digest in kinds:
        damaged = work / "saved-damage.sqlite"
        shutil.copyfile(path, damaged)
        shutil.copyfile(proofs, str(damaged) + ".verified")
        with closing(sqlite3.connect(damaged)) as conn, conn:
            conn.execute("UPDATE l5_blobs SET body=zeroblob(9) WHERE digest=?", (digest,))
        restart()
        if digest in full:
            with pytest.raises(G2IntegrityError):
                verified(damaged)
        else:
            assert verified(damaged) == 1  # not accepted by its proof

    # An older copy of the career next to newer proofs is verified once, then it is proven.
    shutil.copyfile(source, path)
    restart()
    assert verified(path) == 0  # the same head as the one just played


def exercise(source, work):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2 import (
        l5audit,
        native_entry_portfolio,
        native_qmain,
    )
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(sqlite3.connect(source)) as conn:
        run = conn.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        [(branch,)] = conn.execute("SELECT branch_id FROM l5_branches")
    calls, original = [], native_qmain.verify_live_sources

    def counted(rt, pilot, chain):
        calls.append(rt.head_id)
        return original(rt, pilot, chain)

    def restart():
        verified_heads._PROCESS.clear()
        verified_heads._PACKED.clear()

    @contextmanager
    def opened(path, pointer=None):
        with closing(L5Store(path, run_id=run)) as store, \
                closing(L5Runtime.open(store, run, branch, pointer=pointer)) as rt:
            yield rt

    def verified(path, pointer=None):
        """How many complete verifications this open needed."""
        calls.clear()
        with opened(path, pointer) as rt:
            assert not rt.pending
        return len(calls)

    def fresh(name):
        path = work / name
        shutil.copyfile(source, path)
        restart()
        return path

    def heads(path):
        with closing(sqlite3.connect(str(path) + ".verified")) as conn:
            return dict(conn.execute("SELECT root, source FROM heads"))

    def advance(rt, save_id):
        due = native_entry_portfolio.pending(rt)
        bench._exec_and_save(rt, "resolve-live-entry", due["command_id"], data=due["data"], save_id=save_id, timers={})

    with patch.object(native_qmain, "verify_live_sources", counted):
        for mode in ("off", "process", "stored", "verify"):
            with patch.dict(os.environ, {FLAG: mode}):
                reuse, stored = mode in ("process", "stored"), mode in ("stored", "verify")
                path = fresh(f"{mode}.sqlite")
                proofs = Path(str(path) + ".verified")
                assert verified(path) == 1
                assert verified(path) == (0 if reuse else 1)
                restart()
                assert verified(path) == (0 if mode == "stored" else 1)
                assert proofs.exists() == stored

                with opened(path) as rt:
                    specs = rt.native_qmain.all_finals
                    done = [row for row in (bench._saved_finals_summary(rt, spec=s) for s in specs) if row["confirmed"]]
                    target = done[-1]["source_saved_head"]
                    calls.clear()
                    rt.restore(target, "restored")
                    # The ancestor itself is new to this process, its copy is not.
                    assert calls == ([target] if reuse else [target, "restored"])
                    assert rt.head_id == "restored"
                    advance(rt, "after")
                    head = (rt.head_id, rt.head_root)
                    calls.clear()
                    rt.fork("sibling", "fork-head")
                    # The current source must be checked before the sibling is published.
                    # Only stored mode already holds proof of the preceding Save.
                    assert calls == ([] if mode == "stored" else ["after"])
                assert verified(path, "sibling") == (0 if reuse else 1)
                restart()  # A process proof of the source must not survive restart.
                assert verified(path, "sibling") == (0 if mode == "stored" else 1)
                restart()
                assert verified(path) == (0 if mode == "stored" else 1)
                if stored:
                    assert heads(path)[head[1]] == ("save" if mode == "stored" else "load")
                # The result of the career never depends on the switch.
                with opened(path) as rt:
                    assert l5audit.audit_checkpoint(rt.store, run, *head)["revision_id"] == "after"
                    position = [rt.head_root, rt.tour_fingerprint, rt.cp_fp]
                if mode == "off":
                    expected = position
                assert position == expected

        with patch.dict(os.environ, {FLAG: "stored"}):
            # A Replay neither uses nor records anything.
            path = work / "stored.sqlite"
            before = heads(path)
            restart()
            calls.clear()
            with closing(L5Store(path, run_id=run)) as store:
                l5audit.replay_audit(store, run, branch)
            assert calls and heads(path) == before and not verified_heads._PROCESS

            path = fresh("damage.sqlite")
            assert verified(path) == 1
            with opened(path) as rt:
                receipts = rt.closed["tour.receipts"].element_digests(rt.sink)
            # Another encoding of the same text is accepted, as everywhere else.
            with closing(L5Store(path, run_id=run)) as store:
                text = store.get_utf8_bytes(receipts[0])
            with closing(sqlite3.connect(path)) as conn, conn:
                packed = lzma.compress(text, format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE)
                conn.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (packed, receipts[0]))
            restart()
            assert verified(path) == 0
            for change in ("UPDATE l5_blobs SET body=zeroblob(9) WHERE digest=?", "DELETE FROM l5_blobs WHERE digest=?"):
                damaged = work / "damaged.sqlite"
                shutil.copyfile(path, damaged)
                shutil.copyfile(str(path) + ".verified", str(damaged) + ".verified")
                with closing(sqlite3.connect(damaged)) as conn, conn:
                    conn.execute(change, (receipts[-1],))
                restart()
                with pytest.raises(G2IntegrityError):
                    verified(damaged)
                assert calls and not verified_heads._PROCESS  # the ordinary verification reported it

            # An archived slot which the verification itself never reads is proven too.
            with opened(path) as rt:
                reads = {}
                rt.store.read_trace = reads
                original(rt, rt.native_qmain, rt.store.authenticated_lineage(run, branch))
                rt.store.read_trace = None
                bodies = {d: rt.store._read_blob_body(d) for d in rt.closed["cp.events"].element_digests(rt.sink)
                          if d not in reads}
                unread = max(bodies, key=lambda digest: len(bodies[digest]))
            damaged = work / "slot.sqlite"
            shutil.copyfile(path, damaged)
            shutil.copyfile(str(path) + ".verified", str(damaged) + ".verified")
            with closing(sqlite3.connect(damaged)) as conn, conn:
                conn.execute("UPDATE l5_blobs SET body=zeroblob(9) WHERE digest=?", (unread,))
            restart()
            assert verified(damaged) == 1

            # So is a page which SQLite itself cannot read, with a proof and without one.
            damaged = work / "page.sqlite"
            shutil.copyfile(path, damaged)
            shutil.copyfile(str(path) + ".verified", str(damaged) + ".verified")
            content = damaged.read_bytes()
            page = content.index(bodies[unread][len(bodies[unread]) // 2:][:64]) // 4096 * 4096
            damaged.write_bytes(content[:page] + bytes(4096) + content[page + 4096:])
            with closing(sqlite3.connect(damaged)) as conn, pytest.raises(sqlite3.DatabaseError):
                conn.execute("SELECT body FROM l5_blobs WHERE digest=?", (unread,)).fetchone()
            for _ in range(2):
                restart()
                assert verified(damaged) == 1

            # Other code, a damaged proof file and a foreign signature prove nothing.
            restart()
            with patch.object(verified_heads, "_MANIFEST", ["other code"]):
                assert verified(path) == 1
                restart()
                assert verified(path) == 0
            restart()
            assert verified(path) == 1
            key = work / "key"
            key.write_bytes(os.urandom(32))
            with patch.dict(os.environ, **{verified_heads.KEY_FLAG: str(key)}):
                restart()
                assert verified(path) == 1  # recorded without the key
                restart()
                assert verified(path) == 0
                key.write_bytes(os.urandom(32))
                restart()
                assert verified(path) == 1
                key.write_bytes(b"short")
                restart()
                assert verified(path) == 1  # an unusable key only costs the proof
            for change in ("UPDATE heads SET mac=NULL", "UPDATE heads SET mac='\u00e1'", "UPDATE heads SET extra=5",
                           "DELETE FROM extra", "UPDATE meta SET format='g2.verified_heads.v9'", "DROP TABLE heads",
                           "UPDATE packed SET digest=CAST(x'ff' || CAST(digest AS BLOB) AS TEXT)"):
                restart()
                assert verified(path) in (0, 1)
                with closing(sqlite3.connect(str(path) + ".verified")) as conn, conn:
                    conn.execute(change)
                restart()
                assert verified(path) == 1, change
                restart()
                assert verified(path) == 0, change  # and damage is not kept
            restart()
            verified(path)
            Path(str(path) + ".verified").write_bytes(b"not a database, but long enough to be read as one" * 40)
            restart()
            assert verified(path) == 1
            restart()
            assert verified(path) == 0  # a new file took the place of the damaged one
            Path(str(path) + ".verified").unlink()

            # A failed verification is never recorded.
            restart()
            with patch.object(native_qmain, "verify_live_sources", side_effect=G2IntegrityError("wrong")), \
                    pytest.raises(G2IntegrityError, match="wrong"):
                verified(path)
            assert not verified_heads._PROCESS and not Path(str(path) + ".verified").exists()

            # A read-only inspection can use proofs, but leaves no file behind.
            stat = path.stat()
            with closing(L5Store.inspection_reader(path, run, (stat.st_dev, stat.st_ino))) as store, \
                    closing(L5Runtime(store, run, branch)) as rt:
                rt._load_head(semantic=True)
                assert rt._head_proven
            assert not Path(str(path) + ".verified").exists()
            assert verified(path) == 0 and Path(str(path) + ".verified").exists()

            exercise_saves(source, work, opened, restart, verified, original, run, branch)

        with patch.dict(os.environ, {FLAG: "verify"}), \
                patch.object(native_qmain, "verify_live_sources", side_effect=G2IntegrityError("wrong")), \
                pytest.raises(G2IntegrityError, match="recorded as verified"):
            verified(path)
    return expected


@pytest.mark.smoke
def test_verified_heads_of_a_real_career():
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_verified_heads"], check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if sys.argv[1:]:
            source = Path(sys.argv[1])
        else:
            from tools.make_gen2_recovery_depth import generate

            generate(work / "career", last=62)
            source = work / "career/62.sqlite"
        print(json.dumps(exercise(source, work)))
