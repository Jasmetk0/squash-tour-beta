"""Structural fixtures only. No user DB, no game-state claims."""

import hashlib
import json
import lzma
import random
import sqlite3
import tempfile
import unittest
import zlib
from contextlib import closing
from pathlib import Path

import account
from account import stock


def synthetic(path, page_size=4096):
    """Populate real L5 tables with miniature graph envelopes, no sports."""
    from beta_engine.experiment_gen2 import runtime_l5 as rt

    with closing(sqlite3.connect(path)) as db:
        db.execute(f"PRAGMA page_size={page_size}")
        db.execute("VACUUM")
    with closing(stock.L5Store(path, create=True)) as store:

        def put(value):
            return store.put_blob(stock.u_text(value))

        components = {}
        closed = {name: stock.ClosedSeq(name) for name in rt.SEQ_NAMES + rt.CLOSED_ONLY}
        cold = put({"example": "test-submission"})
        seq = closed["tour.submissions"]
        seq.append(store, [cold], (), start=0)
        seq._freeze(store)
        summary = put(
            {
                "kind": "g2.l5.summary.v1",
                "closing_policy": rt.CLOSING_POLICY,
                "closed": {name: seq.to_json() for name, seq in closed.items()},
            }
        )
        for key, kind, names, root in (
            (account.TOUR_KEY, rt.FP_DOMAIN["tour"], ["tour." + t for t in rt.TOUR_SEQS], "root_tour"),
            (account.CP_KEY, rt.FP_DOMAIN["cp"], ["cp.events"], "root_cp"),
            (account.LIFECYCLE_KEY, "g2.l5.list.lifecycle.states.v1", ["lifecycle.states"], None),
            (account.HEALTH_KEY, "g2.l5.list.health.states.v1", ["health.states"], None),
        ):
            parts = {
                k: {
                    "count": 0,
                    "base": 0,
                    "window": [],
                    "closed_root": closed[k].root,
                    "closed_acc": "0",
                    "acc": "0",
                }
                for k in names
            }
            manifest = {"kind": kind, "seqs": parts}
            if root:
                manifest[root] = put({"root": root})
            components[key] = put(manifest)
        head = None
        for seq in (1, 2):
            rid = f"synthetic-{seq}"
            root = store.put_revision(
                {
                    "format": stock.HEADER_L5,
                    "run_id": "run",
                    "branch_id": "branch",
                    "revision_id": rid,
                    "sequence": seq,
                    "components": components,
                    "steps": [],
                    "summary": summary,
                    "top": {"private": None},
                    "parent_revision_id": head[0] if head else None,
                    "parent_root": head[1] if head else None,
                }
            )
            store.move_branch("run", "branch", rid, root, expected=head)
            head = (rid, root)
    return cold


class Accounting(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "copy #?.sqlite"

    def checked(self, complete=False, **kwargs):
        before = account._inventory(self.path)
        result = account.report(self.path, **kwargs)
        self.assertEqual(before, account._inventory(self.path))
        self.assertEqual(result["complete"], complete, result["errors"])
        self.assertEqual(bool(result["errors"]), not complete)
        if "physical" in result:
            physical = result["physical"]
            self.assertEqual(
                physical["main_bytes"],
                sum(t["bytes"] for t in physical["tables"])
                + physical["freelist_bytes"]
                + physical["remainder_bytes"],
            )
        return result

    def change(self, sql, *args):
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute(sql, args)

    def test_absent_and_empty(self):
        self.checked()
        self.assertFalse(self.path.exists())
        self.path.touch()
        self.assertEqual(self.checked()["physical"]["main_bytes"], 0)
        with closing(stock.L5Store(self.path, create=True)):
            pass
        self.assertEqual(self.checked()["errors"], ["no_saved_history"])

    def test_unknown_schema_has_physical_accounting_but_redacts_names(self):
        self.change("CREATE TABLE private_identifier(value TEXT)")
        self.change("CREATE INDEX private_index ON private_identifier(value)")
        result = self.checked()
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual({t["kind"] for t in result["physical"]["tables"]}, {"table", "index"})

    def test_revision_sharing(self):
        synthetic(self.path)
        result = self.checked(True, weeks=4)
        logical = result["logical"]
        self.assertEqual(logical["revisions"], 2)
        self.assertEqual(logical["stored_bytes"] * 2, logical["reference_bytes"])
        self.assertEqual(sum(r["shared_count"] for r in logical["classes"]), logical["blobs"])
        self.assertEqual(result["bytes_per"]["weeks"], self.path.stat().st_size / 4)

    def test_nonpositive_denominator(self):
        synthetic(self.path)
        self.assertEqual(self.checked(weeks=0)["errors"], ["invalid_normalizer"])

    def test_freelist_overflow_and_page_sizes(self):
        for size in (512, 4096, 65536):
            with self.subTest(page_size=size):
                self.path = self.path.with_name(f"lab{size}")
                synthetic(self.path, size)
                with closing(stock.L5Store(self.path)) as store:
                    store.put_blob(random.Random(11).randbytes(180_000).hex())
                    digest = store.put_blob(random.Random(17).randbytes(160_000).hex())
                    store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,))
                result = self.checked(True)
                physical = result["physical"]
                self.assertEqual(size, physical["page_size"])
                self.assertGreater(physical["freelist_bytes"], 0)
                table = next(t for t in physical["tables"] if t["name"] == "l5_blobs")
                self.assertGreater(table["overflow_bytes"], 0)
                self.assertEqual(
                    table["overflow_bytes"], sum(r["overflow_bytes"] for r in result["logical"]["classes"])
                )

    def test_wal_accounted_once_and_used_for_reads(self):
        synthetic(self.path)
        before = self.checked(True)
        with closing(stock.L5Store(self.path)) as store:
            store.put_blob("wal-only")
            after = self.checked(True)
            self.assertEqual(after["logical"]["blobs"], before["logical"]["blobs"] + 1)
            physical = after["physical"]
            self.assertGreater(physical["wal_bytes"], 0)
            self.assertEqual(
                physical["total_bytes"], sum(n for n, _ in account._inventory(self.path).values())
            )

    def test_corrupt_wal_body(self):
        synthetic(self.path)
        clone = self.path.with_name("staged.sqlite")
        with closing(stock.L5Store(self.path)) as store:
            store.put_blob("uncheckpointed")
            clone.write_bytes(self.path.read_bytes())
            wal = bytearray(Path(str(self.path) + "-wal").read_bytes())
            wal[-1] ^= 1
            Path(str(clone) + "-wal").write_bytes(wal)
        self.path = clone
        self.assertEqual(self.checked()["errors"], ["wal_frame_checksum"])

    def test_unknown_column(self):
        synthetic(self.path)
        self.change("ALTER TABLE l5_meta ADD COLUMN extra TEXT")
        self.assertEqual(self.checked()["errors"], ["unsupported_layout"])

    def test_partial_wal(self):
        synthetic(self.path)
        Path(str(self.path) + "-wal").write_bytes(b"partial")
        self.assertEqual(self.checked()["errors"], ["partial_wal"])

    def test_wrong_version(self):
        synthetic(self.path)
        self.change("UPDATE l5_meta SET value='v1000' WHERE key='format'")
        self.assertEqual(self.checked()["errors"], ["unsupported_version"])

    def test_missing_indirect_child(self):
        cold = synthetic(self.path)
        self.change("DELETE FROM l5_blobs WHERE digest=?", cold)
        self.assertEqual(self.checked()["errors"], ["missing_blob"])

    def test_corrupt_blob(self):
        cold = synthetic(self.path)
        self.change("UPDATE l5_blobs SET body=? WHERE digest=?", zlib.compress(b"altered"), cold)
        self.checked()

    def test_broken_header(self):
        synthetic(self.path)
        self.change("UPDATE l5_revisions SET header=x'00' WHERE sequence=1")
        self.checked()

    def test_decoding_bounds_and_one_member(self):
        raw = b"abc" * 100_000
        digest = hashlib.sha256(raw).hexdigest()
        for pack in (zlib.compress, lzma.compress):
            with self.subTest(codec=pack.__module__):
                body = pack(raw)
                self.assertEqual(account.decode(digest, body, len(raw)), raw)
                for data, limit in (
                    (body, len(raw) - 1),
                    (body, 0),
                    (body + body, len(raw)),
                    (body[:-1], len(raw)),
                    (body + b"x", len(raw)),
                ):
                    with self.assertRaises((ValueError, zlib.error, lzma.LZMAError)):
                        account.decode(digest, data, limit)
