"""Small negative controls for resume.py. Run from the isolated probe checkout."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from resume import compare, digest, source_evidence


class PairChecks(unittest.TestCase):
    def test_equal_counts_are_insufficient(self):
        result = {"rally_log": {"events": [{"player": "a"}, {"player": "b"}]}}
        baseline = {"matches": {"m1": digest(result)}, "results": digest([1]), "ranking": digest(["a", "b"])}
        compare(baseline, deepcopy(baseline))
        result["rally_log"]["events"].reverse()
        for change in (
            {"matches": {"m1": digest(result)}},
            {"matches": {"m2": baseline["matches"]["m1"]}},
            {"results": digest([2])},
            {"ranking": digest(["b", "a"])},
        ):
            with self.subTest(field=next(iter(change))), self.assertRaises(AssertionError):
                compare(baseline, {**baseline, **change})

    def test_sqlite_content_includes_nonempty_journals(self):
        with tempfile.TemporaryDirectory() as directory:
            main = Path(directory) / "control.sqlite"
            main.write_bytes(b"database")
            baseline = source_evidence(main)
            self.assertEqual(set(baseline), {""})
            Path(str(main) + "-shm").write_bytes(b"lock")
            self.assertEqual(source_evidence(main), baseline)
            for suffix in ("-wal", "-journal"):
                sidecar = Path(str(main) + suffix)
                sidecar.write_bytes(b"")
                self.assertEqual(source_evidence(main), baseline)
                sidecar.write_bytes(b"page")
                self.assertNotEqual(source_evidence(main), baseline)
                sidecar.write_bytes(b"")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    unittest.main()
