"""One-off exact reconstruction test for the migration source tree."""

import unittest

from research import Research


class MigrationTests(unittest.TestCase):
    def test_baseline_round_trip(self):
        self.assertTrue(Research().check_baseline()["exact"])
