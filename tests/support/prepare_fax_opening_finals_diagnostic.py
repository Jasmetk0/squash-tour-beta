"""Join the two test branches in a disposable checkout, requiring a clean three-way merge."""
from pathlib import Path
import subprocess


def prepare():
    path = Path("src/beta_engine/application/pre_alpha_fax_reference_materialization.py")
    merged = subprocess.run(
        ["git", "merge-file", "-p", "-L", "opening", "-L", "base", "-L", "finals",
         str(path), str("_base" / path), str("_finals" / path)],
        capture_output=True, text=True,
    )
    text = merged.stdout
    assert merged.returncode == 0, (merged.stderr, text[:4700])
    print("CLEAN_REQUEST_MERGE", path, flush=True)
    assert '<<<<<<<' not in text and 'opening_mode: Literal' in text and 'finals_plan: FaxReferenceFinalsPlan' in text
    path.write_text(text, encoding="utf-8")

    pair = Path("tests/api/test_fax_opening_competition.py")
    source = pair.read_text(encoding="utf-8")
    for anchor, extra in (
        ("    fax_opening_plan,\n", "    fax_finals_plan,\n"),
        ('            "opening_plan": fax_opening_plan(),\n', '            "finals_plan": fax_finals_plan(),\n'),
    ):
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, anchor + extra)
    source = source.replace("def _prepared_pair(tmp_path):", "def _prepared_pair(tmp_path, best_n=15):")
    source = source.replace('"finals_plan": fax_finals_plan(),', '"finals_plan": dict(fax_finals_plan(), race_best_n=best_n),')
    pair.write_text(source, encoding="utf-8")


if __name__ == "__main__":
    prepare()
