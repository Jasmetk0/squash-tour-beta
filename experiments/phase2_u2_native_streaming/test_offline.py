"""Run in the unmodified I1 worktree. Only mutations of private temporary copies."""
import lzma
import os
import shutil
import sqlite3
import tempfile
import unittest
import zlib
from contextlib import closing
from pathlib import Path

import storage as s
import transcode as t
from codec import Codec
from pin import check_engine


class Bounds(unittest.TestCase):
    def test_limit(self):
        for meter, n in [(s.Budget(1), s.ITEM + 1), (s.Budget(1, raw_limit=4), 5),
                         (s.Budget(1, work_limit=2), 1)]:
            with self.assertRaises(ValueError):
                meter.charge(n)
        meter = s.Budget(1)
        meter.items = s.BLOBS
        with self.assertRaises(ValueError):
            meter.charge(0)

    def test_envelopes(self):
        raw = b'{"value":10001,"f_hash":"abc"}' * 200
        c = Codec()
        for original in (zlib.compress(raw, 1), lzma.compress(raw)):
            self.assertEqual(s.select(c, raw, original, "wide"), (original, "envelope"))
            self.assertEqual(s.unpack_body(c, s.digest(raw), original, "wide"), (raw, original))
        small = b"a"
        self.assertEqual(s.select(c, small, zlib.compress(small), "adaptive")[1], "small")
        with self.assertRaises(ValueError):
            s.unpack_body(c, s.digest(raw), b"UUC4"+(s.ITEM+1).to_bytes(4, "big"), "wide")
        for bad in (b"UUA9"+len(raw).to_bytes(4, "big"), b"U", b"", b"x"*(s.FRAME+1)):
            with self.assertRaises(ValueError):
                s.unpack_body(c, s.digest(raw), bad, "adaptive")

    def test_link_race(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, tmpfile, out = (Path(tmp)/name for name in ("source", "ready", "out"))
            src.write_bytes(b"untouched")
            tmpfile.write_bytes(b"candidate")
            out.write_bytes(b"concurrent")
            with self.assertRaises(ValueError):
                t.publish(tmpfile, out, src, s.checksum(src))
            self.assertEqual(out.read_bytes(), b"concurrent")
            self.assertEqual(src.read_bytes(), b"untouched")


class Generated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        check_engine()
        cls.src = Path(os.environ["U2_FIXTURE"])
        cls.receipt = os.environ["U2_RECEIPT"]
        s.identity(cls.src, cls.receipt)
        cls.codec = Codec(os.getenv("U2_LIBRARY"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.dest = self.work / "test.u2"
        self.out = self.work / "recovered.sqlite"

    def tearDown(self):
        s.identity(self.src, self.receipt)

    def pack(self, mode="wide", **kwargs):
        return t.convert(self.src, self.dest, self.receipt, self.codec, mode=mode, **kwargs)

    def test_candidate_matches_full_selection(self):
        # Compare both decisions and exact stored bytes with the pre-budget rule.
        for mode in ("wide", "adaptive"):
            for raw in (b"x"*1024, b'{"value":10001,"f_hash":"abc"}'*200,
                        b"".join(b'{"seq":%d,"time":%d,"score":%d}' %
                                 (i, i*19, i % 11) for i in range(1200))):
                original = zlib.compress(raw, 6)
                full = b"U" + self.codec.encode(raw, mode)
                expected = ((full, "transformed") if len(full) < len(original)
                            else (original, "size"))
                self.assertEqual(s.select(self.codec, raw, original, mode), expected)
                value, _ = expected
                self.assertEqual(s.unpack_body(Codec(), s.digest(raw), value, mode),
                                 (raw, original))
                for other in (lzma.compress(raw), zlib.compress(raw, 1)):
                    if other != original:
                        self.assertEqual(s.select(self.codec, raw, other, mode),
                                         (other, "envelope"))

    def test_resume_and_strict_proof(self):
        with self.assertRaises(InterruptedError):
            self.pack(stop_after=t.BATCH+1)
        self.assertFalse(self.dest.exists())
        with self.assertRaises(ValueError):
            self.pack("adaptive", resume=True)
        result = self.pack(resume=True)
        self.assertEqual(result["changes"]["resumed"], t.BATCH)
        self.assertGreater(result["changes"]["transformed"], 0)
        receipt = result["sha256"]
        with self.assertRaises(ValueError):
            self.pack()
        with self.assertRaises(InterruptedError):
            t.convert(self.dest, self.out, receipt, self.codec, stop_after=t.BATCH+1)
        self.assertFalse(self.out.exists())
        rebuilt = t.convert(self.dest, self.out, receipt, self.codec, resume=True)
        self.assertEqual(result["inventory"], rebuilt["inventory"])
        self.assertEqual(result["audit"], rebuilt["audit"])
        s.identity(self.dest, receipt)
        import oracle
        self.assertEqual(oracle.compare(self.src, self.out)["repacked"], 0)

    def test_bad_checkpoint(self):
        with self.assertRaises(InterruptedError):
            self.pack(stop_after=t.BATCH)
        path = self.work / ".test.u2.stage" / "copy.u2"
        with closing(sqlite3.connect(path)) as db:
            db.execute("UPDATE u2_bodies SET body=x'55'")
            db.commit()
        with self.assertRaises(ValueError):
            self.pack(resume=True)
        self.assertFalse(self.dest.exists())

    def test_indexed_point(self):
        result = self.pack("adaptive")
        idx = self.work / "objects.idx"
        report = t.manifest(self.dest, result["sha256"], idx, self.codec, t.RESERVE)
        s.identity(idx, report["manifest_sha256"])
        with closing(sqlite3.connect(idx.resolve().as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
            key, frame, envelope = db.execute(
                "SELECT digest,frame_sha,envelope_sha FROM objects WHERE transformed=1 LIMIT 1"
            ).fetchone()
        one = t.inspect(self.dest, key, frame, envelope, self.codec)
        self.assertTrue(one["transformed"])
        self.assertEqual(one["envelope_sha"], envelope)
        with self.assertRaises(ValueError):
            t.inspect(self.dest, key, "0"*64, envelope, self.codec)
        with self.assertRaises(ValueError):
            t.inspect(self.dest, key, frame, "0"*64, self.codec)
        with self.assertRaises(ValueError):
            t.inspect(self.dest, "0"*64, frame, envelope, self.codec)

    def test_fail_closed(self):
        self.pack()
        for i, sql in enumerate((
            "UPDATE l5_meta SET value='u2.i1.v99/wide' WHERE key='u2.profile'",
            "UPDATE l5_meta SET value=lower(hex(zeroblob(32))) WHERE key='u2.inventory'",
            "UPDATE u2_bodies SET body=x'55554337' WHERE rowid=1",
            "UPDATE u2_bodies SET body=substr(body,1,length(body)-1) WHERE rowid=1",
            "UPDATE l5_revisions SET sequence=sequence+5000 WHERE rowid=1",
            "UPDATE l5_branches SET head_root='different'",
            "DELETE FROM u2_bodies WHERE rowid=1",
            "CREATE TABLE foreign_table(k)",
            "INSERT INTO l5_meta VALUES (NULL,'hidden')",
        )):
            with self.subTest(case=i):
                bad = self.work / f"bad{i}.u2"
                shutil.copyfile(self.dest, bad)
                with closing(sqlite3.connect(bad)) as db:
                    db.execute(sql)
                    db.commit()
                pin = s.checksum(bad)
                with self.assertRaises((ValueError, sqlite3.Error)):
                    t.convert(bad, self.out, pin, self.codec)
                self.assertFalse(self.out.exists())
                s.identity(bad, pin)
        cut = self.work / "truncated.u2"
        shutil.copyfile(self.dest, cut)
        with cut.open("r+b") as f:
            f.truncate(128)
        with self.assertRaises((ValueError, sqlite3.Error)):
            t.convert(cut, self.out, s.checksum(cut), self.codec)
        self.assertFalse(self.out.exists())

    def test_original_orphan(self):
        source = self.work / "extra.sqlite"
        shutil.copyfile(self.src, source)
        raw = b'{"orphan_field":12}' * 1000
        key, body = s.digest(raw), zlib.compress(raw)
        with closing(sqlite3.connect(source)) as db:
            db.execute("INSERT INTO l5_blobs VALUES (?,?)", (key, body))
            db.commit()
        t.convert(source, self.dest, s.checksum(source), self.codec, mode="adaptive")
        with s.reader(self.dest, True) as db:
            self.assertEqual(db.execute("SELECT body FROM u2_bodies WHERE digest=?",
                                        (key,)).fetchone(), (body,))

    def test_refusals(self):
        with self.assertRaises(ValueError):
            self.pack(disk=t.RESERVE-1)
        with self.assertRaises(ValueError):
            t.convert(self.src, self.dest, "0"*64, self.codec, mode="stock")
        old = self.work / "legacy.ulab"
        shutil.copyfile(self.src, old)
        with self.assertRaises(ValueError):
            t.convert(old, self.out, self.receipt, self.codec)
        s.identity(old, self.receipt)
        sidecar = Path(str(self.dest)+"-wal")
        sidecar.touch()
        with self.assertRaises(ValueError):
            self.pack()
        self.assertFalse(self.dest.exists())
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    t.limits(900)
    unittest.main()
