"""Small independent negative controls. End-to-end Replay uses the generated X databases."""

import hashlib
import shutil
import sqlite3
import tempfile
import unittest
import zlib
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from beta_engine.experiment_gen2.l5store import FORMAT_L5, SCHEMA_L5, G2IntegrityError

import oracle


class OracleTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "stock.sqlite"
        self.copy = self.source.with_name("rebuilt.sqlite")
        self.raw = b'{"events":[null,1,1.0,-0.0,{}],"key":"\\u010d"}'
        self.digest = hashlib.sha256(self.raw).hexdigest()
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript(SCHEMA_L5)
            db.execute("INSERT INTO l5_meta VALUES ('format',?)", (FORMAT_L5,))
            db.execute("INSERT INTO l5_meta VALUES ('run_id','fixture')")
            db.execute(
                "INSERT INTO l5_blobs VALUES (?,?)",
                (self.digest, zlib.compress(self.raw)),
            )
            db.execute("INSERT INTO l5_index VALUES ('a','b','c',1)")
            db.execute("INSERT INTO l5_branches VALUES ('s','r','root')")
            db.execute("INSERT INTO l5_revisions VALUES ('r','s',1,'root',?)", (b"{}",))
            db.commit()
        self.baseline = self.source.read_bytes()
        shutil.copyfile(self.source, self.copy)

    def tearDown(self):
        self.assertEqual(self.baseline, self.source.read_bytes())

    def change(self, sql, *params):
        with closing(sqlite3.connect(self.copy)) as db:
            db.execute(sql, params)
            db.commit()

    def test_equal_with_different_envelope(self):
        self.change("UPDATE l5_blobs SET body=?", zlib.compress(self.raw, 1))
        report = oracle.compare(self.source, self.copy)
        self.assertEqual(report["repacked"], 1)
        self.assertEqual(report["canonical_bytes"], len(self.raw))

    def test_row_contract(self):
        for sql in (
            "DELETE FROM l5_blobs",
            "UPDATE l5_branches SET head_root='other'",
            "UPDATE l5_revisions SET header='{}'",
            "UPDATE l5_meta SET value='unknown' WHERE key='format'",
            "INSERT INTO l5_index VALUES ('x','y','z',1)",
            "UPDATE l5_index SET position=2",
            "DROP TABLE l5_drafts",
        ):
            with self.subTest(sql=sql):
                shutil.copyfile(self.source, self.copy)
                self.change(sql)
                with self.assertRaises(ValueError):
                    oracle.verify(self.source, self.copy)

    def test_content_and_limits(self):
        packed = zlib.compress(self.raw)
        for body in (
            zlib.compress(self.raw.replace(b"1.0", b"1")),
            packed[:-1],
            packed * 2,
        ):
            self.change("UPDATE l5_blobs SET body=?", body)
            with self.assertRaises((ValueError, G2IntegrityError)):
                oracle.compare(self.source, self.copy)
        with (
            patch.object(oracle, "_MAX", len(self.raw) - 1),
            self.assertRaisesRegex(ValueError, "frame"),
        ):
            oracle._raw((self.digest, packed))

    def test_trace_order_type_and_length(self):
        first = self.source.with_suffix(".trace")
        second = self.copy.with_suffix(".trace")
        first.write_bytes(b'["a","b",1]\n')
        for other in (
            b'["b","a",1]\n',
            b'["a","b",1.0]\n',
            first.read_bytes() + b"{}\n",
            b"",
        ):
            second.write_bytes(other)
            with self.assertRaisesRegex(ValueError, "trace"):
                oracle._same_trace(first, second)

    def test_closed_independent_sources(self):
        with self.assertRaisesRegex(ValueError, "independent"):
            oracle.verify(self.source, self.source)
        with self.assertRaisesRegex(ValueError, "independent"):
            oracle.verify_many(self.source, self.copy, self.copy)
        Path(str(self.copy) + "-wal").touch()
        with self.assertRaisesRegex(ValueError, "sidecar"):
            oracle.verify(self.source, self.copy)

    def test_child_failure_isolated(self):
        def interrupt(path, trace):
            path.write_bytes(b"partial")
            raise RuntimeError("interrupted")

        with (
            patch.object(oracle, "_leg", interrupt),
            self.assertRaisesRegex(RuntimeError, "interrupted"),
        ):
            oracle.verify(self.source, self.copy)
        self.assertEqual(self.copy.read_bytes(), self.baseline)
