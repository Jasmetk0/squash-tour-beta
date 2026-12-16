"""Only public generated ZIP bytes; no Actions artifacts or sporting data."""
from hashlib import sha256 as hash_bytes
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
import warnings
from zipfile import ZipFile, ZipInfo

from tools.phase9_stage1_archive import extract_verified, sha256


DB = b"synthetic database placeholder for envelope validation"
POINTS = b'{"test": "generated point table placeholder"}'
PAIR = "test_native_seven_generated0/pair.db"
CONFIG = "test_native_seven_generated0/fax-test-points-v1.json"
DB_DIGEST = hash_bytes(DB).hexdigest()


class ArtifactEnvelopeTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / "source.zip"
        self.output = self.root / "probe"

    def write(self, entries):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # deliberate duplicate member
            with ZipFile(self.archive, "w") as archive:
                for name, body in entries:
                    archive.writestr(name, body)
        return "sha256:" + sha256(self.archive)

    def verify(self, digest, *, db=DB_DIGEST):
        return extract_verified(
            self.archive, self.output,
            artifact_digest=digest, database_digest=db,
        )

    def test_exact_hashes_and_only_two_fixed_files(self):
        digest = self.write([
            (PAIR, DB), (CONFIG, POINTS), ("unrelated/log.txt", b"ignore"),
            ("../unrelated.txt", b"ignore"),
        ])
        result = self.verify(digest)
        self.assertEqual(result.read_bytes(), DB)
        self.assertEqual(result.with_name("fax-test-points-v1.json").read_bytes(), POINTS)
        self.assertEqual({p.relative_to(self.output).as_posix()
                          for p in self.output.rglob("*") if p.is_file()}, {PAIR, CONFIG})
        self.assertEqual("sha256:" + sha256(self.archive), digest)
        self.assertFalse((self.root / "unrelated.txt").exists())

    def test_wrong_archive_digest_fails_before_parse_or_publish(self):
        self.archive.write_bytes(b"not even a zip")
        with self.assertRaisesRegex(ValueError, "archive digest mismatch"):
            self.verify("sha256:" + "0" * 64)
        self.assertFalse(self.output.exists())

    def test_wrong_database_digest_fails_before_publish(self):
        digest = self.write([(PAIR, DB), (CONFIG, POINTS)])
        with self.assertRaisesRegex(ValueError, "database digest mismatch"):
            self.verify(digest, db="0" * 64)
        self.assertFalse(self.output.exists())

    def test_missing_table_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "one regular point table"):
            self.verify(self.write([(PAIR, DB)]))
        self.assertFalse(self.output.exists())

    def test_ambiguous_pairs_and_duplicate_member_fail_closed(self):
        for entries in (
            [(PAIR, DB), (CONFIG, POINTS), (PAIR, DB)],
            [(PAIR, DB), (CONFIG, POINTS), (CONFIG, POINTS)],
            [(PAIR, DB), (CONFIG, POINTS), ("test_native_other0/pair.db", DB)],
        ):
            with self.subTest(entries=len(entries)):
                with self.assertRaises(ValueError):
                    self.verify(self.write(entries))
                self.assertFalse(self.output.exists())

    def test_symbolic_link_member_fails_closed(self):
        info = ZipInfo(PAIR)
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaisesRegex(ValueError, "one regular native pair.db"):
            self.verify(self.write([(info, DB), (CONFIG, POINTS)]))
        self.assertFalse(self.output.exists())

    def test_existing_destination_not_overwritten(self):
        digest = self.write([(PAIR, DB), (CONFIG, POINTS)])
        self.output.mkdir()
        sentinel = self.output / "existing"
        sentinel.write_bytes(b"unchanged")
        with self.assertRaises(FileExistsError):
            self.verify(digest)
        self.assertEqual(sentinel.read_bytes(), b"unchanged")

    def test_invalid_expected_digest_rejected(self):
        digest = self.write([(PAIR, DB), (CONFIG, POINTS)])
        with self.assertRaisesRegex(ValueError, "artifact digest"):
            self.verify("sha256:not-a-hash")
        with self.assertRaisesRegex(ValueError, "database digest"):
            self.verify(digest, db="not-a-hash")
        self.assertFalse(self.output.exists())
