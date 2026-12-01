"""Migration regression and isolated future-agent workflow tests."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from research import ROOT, Research, REGISTER, INVENTORY, dump, read

class MigrationTests(unittest.TestCase):
    def test_baseline(self):
        self.assertTrue(Research().check_baseline()["exact"])

    def test_determinism(self):
        a = Research()
        self.assertEqual(a.validate(), Research().validate())
        self.assertEqual(a.state(), Research().state())

    def test_duplicate_future_edition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "research"
            shutil.copytree(ROOT, root)
            path = root / "seasons/2027/inventory.md"
            source = read(path)
            row = next(line for line in source.splitlines() if line.endswith("| BUDOUCÍ |"))
            path.write_text(source + "\n" + row + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate future inventory ID"):
                Research(root)

    def test_parallel_new_profiles_and_invalid_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "research"
            shutil.copytree(ROOT, root)
            for year, ident, title in (("2022","brussels","Synthetic Test A"),("1991","brisbane","Synthetic Test B")):
                anchor = title.lower().replace(" ","-") + "-" + year
                row = f"| {year} | [{title}](#{anchor}) | " + " | ".join(["✓"]*9) + " | HOTOVO (nominální rozsah) |"
                meta = {"anchor":anchor,"coverage":row,"summary":None}
                profile = root / "seasons" / year / "profiles" / (ident+".md")
                profile.parent.mkdir(parents=True, exist_ok=True)
                profile.write_text("<!-- tennis-profile "+json.dumps(meta,ensure_ascii=False)+" -->\n## "+title+" "+year+"\n\nSynthetic test only.\n\n",encoding="utf-8")
                op = root / "seasons" / year / "open" / (ident+".json")
                op.parent.mkdir(parents=True, exist_ok=True)
                op.write_text("[]\n",encoding="utf-8")
            r = Research(root)
            reg, inv = r.validate()
            self.assertEqual(r.state()["profiles"],315)
            self.assertEqual(r.state()["done"],295)
            self.assertEqual(r.state()["unstarted"],2238)
            self.assertIn("synthetic-test-a-2022", inv)
            self.assertIn("synthetic-test-b-1991", inv)
            self.assertIn("Synthetic Test A 2022",reg)
            self.assertEqual((reg,inv), Research(root).validate())
            profile.write_text(read(profile).replace("✓","?",1),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"gate/status mismatch"):
                Research(root)

if __name__ == "__main__":
    unittest.main()
