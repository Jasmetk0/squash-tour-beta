"""Ongoing regressions for a growing historical research register."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from research import DONE, INVENTORY, OPEN, PREFIX, REGISTER, ROOT, TODO, Research, inventory_title, read, slug


class ResearchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / ROOT.name
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns("__pycache__"))
        for name in (REGISTER, INVENTORY):
            shutil.copyfile(ROOT.parent / name, self.root.parent / name)

    def edition_without_profile(self, year):
        source = Research(self.root)
        baseline = set(source.layout["coverage"])
        key, row = next((key, row) for key, row in source.rows.items()
                        if key.startswith(f"{year}/") and key not in baseline
                        and row["status"] in (DONE, OPEN, TODO))
        profile = self.root / "seasons" / year / "profiles" / (key.split("/")[1] + ".md")
        profile.unlink(missing_ok=True)
        (profile.parent.parent / "open" / profile.with_suffix(".json").name).unlink(missing_ok=True)
        label = row["label"]
        if row["anchor"]:
            label = label.removeprefix("[").removesuffix(f"]({REGISTER}#{row['anchor']})")
            inventory = profile.parent.parent / "inventory.md"
            old_start = f"| `{profile.stem}` | {row['label']} |"
            new_start = f"| `{profile.stem}` | {label} |"
            inventory.write_text(read(inventory).replace(old_start, new_start, 1), encoding="utf-8")
        return profile, inventory_title(label, year)

    def write_profile(self, path, title, *, status=DONE, body_status=None):
        year = path.parent.parent.name
        anchor = slug(f"{title} {year}")
        gates = ["✓"] * 9 if status == DONE else ["?"] * 9
        final = "HOTOVO (nominální rozsah)" if status == DONE else OPEN
        coverage = f"| {year} | [{title}](#{anchor}) | " + " | ".join(gates) + f" | {final} |"
        meta = {"anchor": anchor, "coverage": coverage, "summary": None}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(PREFIX + json.dumps(meta, ensure_ascii=False) + " -->\n"
                        f"## {title} {year}\n\n**Stav: {body_status or status}**\n\nSynthetic fixture.\n\n",
                        encoding="utf-8")
        open_items = path.parent.parent / "open" / path.with_suffix(".json").name
        open_items.parent.mkdir(parents=True, exist_ok=True)
        open_items.write_text(json.dumps([] if status == DONE else ["Synthetic blocker."]) + "\n", encoding="utf-8")
        return anchor

    def test_parallel_additions_update_counts_and_render_the_same_views(self):
        path_a, title_a = self.edition_without_profile("1991")
        path_b, title_b = self.edition_without_profile("2022")
        before = Research(self.root).state()
        anchor_a = self.write_profile(path_a, title_a)
        anchor_b = self.write_profile(path_b, title_b, status=OPEN)
        added = Research(self.root)
        register, inventory = added.validate()
        after = added.state()
        for field, delta in {"profiles": 2, "done": 1, "open": 1, "unstarted": -2}.items():
            self.assertEqual(after[field], before[field] + delta)
        for anchor in (anchor_a, anchor_b):
            self.assertIn(f"{REGISTER}#{anchor}", inventory)
        self.assertIn(f"## {title_b} 2022", register)
        self.assertEqual((register, inventory), Research(self.root).validate())
        self.assertEqual(after, Research(self.root).state())
        path_a.write_text(read(path_a).replace("✓", "?", 1), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "gate/status mismatch"):
            Research(self.root)

    def test_rejects_profile_with_wrong_title_for_a_valid_id(self):
        path, _ = self.edition_without_profile("2022")
        self.write_profile(path, "Wrong Edition")
        with self.assertRaisesRegex(ValueError, "profile title differs from inventory identity"):
            Research(self.root)

    def test_inventory_link_can_bind_a_reviewed_historical_title(self):
        path, _ = self.edition_without_profile("2022")
        before = Research(self.root)
        key = f"2022/{path.stem}"
        label = before.rows[key]["label"]
        title = "Historical Name Fixture"
        anchor = self.write_profile(path, title)
        inventory = path.parent.parent / "inventory.md"
        inventory.write_text(read(inventory).replace(
            f"| `{path.stem}` | {label} |", f"| `{path.stem}` | [{label}]({REGISTER}#{anchor}) |", 1),
            encoding="utf-8")
        Research(self.root).validate()
        self.write_profile(path, "Different Historical Name")
        with self.assertRaisesRegex(ValueError, "broken inventory profile link"):
            Research(self.root)

    def test_rejects_body_status_that_conflicts_with_metadata(self):
        path, title = self.edition_without_profile("2022")
        self.write_profile(path, title, body_status=OPEN)
        with self.assertRaisesRegex(ValueError, "body/metadata status mismatch"):
            Research(self.root)

    def test_duplicate_future_edition(self):
        path = self.root / "seasons/2027/inventory.md"
        source = read(path)
        row = next(line for line in source.splitlines() if line.endswith("| BUDOUCÍ |"))
        path.write_text(source + "\n" + row + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate future inventory ID"):
            Research(self.root)

    def test_snapshot_protection_still_works_after_a_new_profile(self):
        path, title = self.edition_without_profile("2022")
        self.write_profile(path, title)
        Research(self.root).validate()
        for snapshot in (self.root.parent / REGISTER, self.root.parent / INVENTORY, self.root / "baseline/state.json"):
            with self.subTest(snapshot=snapshot.name):
                original = snapshot.read_bytes()
                snapshot.write_bytes(original + b"\n")
                with self.assertRaisesRegex(ValueError, "archival snapshot changed"):
                    Research(self.root).validate()
                snapshot.write_bytes(original)
        (self.root / "state.json").write_text("{}\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "tracked state belongs in baseline"):
            Research(self.root).validate()

    def test_render_records_exact_source_and_guards_archival_path(self):
        command = [sys.executable, str(ROOT / "research.py"), "--root", str(self.root), "render"]
        commit = "1" * 40
        output = self.root.parent / "views"
        subprocess.run([*command, "--output-dir", str(output), "--source-commit", commit], check=True,
                       capture_output=True, text=True)
        state = json.loads(read(output / "state.json"))
        self.assertEqual(state.pop("source_commit"), commit)
        self.assertEqual(state, Research(self.root).state())
        result = subprocess.run([*command, "--output-dir", str(self.root.parent)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("render output must be outside", result.stderr)
        Research(self.root).check_snapshots()
