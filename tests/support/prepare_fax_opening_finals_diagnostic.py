"""Join the two test branches in a disposable checkout, with a single field insertion conflict."""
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
    if merged.returncode:
        # Keep both independent optional fields. Do not mask any other overlap.
        mode = '    opening_mode: Literal["native_v87.v1"] | None = Field(\n        default=None, exclude_if=lambda value: value is None\n    )\n'
        finals = '    finals_plan: FaxReferenceFinalsPlan | None = None\n'
        hunk = '<<<<<<< opening\n' + mode + '=======\n' + finals + '>>>>>>> finals\n'
        assert merged.returncode == 1 and text.count(hunk) == 1, (merged.stderr, text[:4700])
        text = text.replace(hunk, mode + finals)
    assert '<<<<<<<' not in text and 'opening_mode: Literal' in text and 'finals_plan: FaxReferenceFinalsPlan' in text
    path.write_text(text, encoding="utf-8")

    original = Path("tests/api/test_fax_opening_competition.py").read_text(encoding="utf-8")
    source = original
    for anchor, extra in (
        ("    fax_opening_plan,\n", "    fax_finals_plan,\n"),
        ('            "opening_plan": fax_opening_plan(),\n', '            "finals_plan": fax_finals_plan(),\n'),
        ('        _verify_points(saved, tables, matches)\n',
         '        from tests.support.check_fax_opening_finals_race import check_opening_race\n'
         '        check_opening_race(repo.get_branch_saved_revision(revision_id=final), scope, saved)\n'),
    ):
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, anchor + extra)
    assert source.count('assert ') >= original.count('assert ')
    Path("tests/api/check_opening_and_finals.py").write_text(source, encoding="utf-8")


if __name__ == "__main__":
    prepare()
