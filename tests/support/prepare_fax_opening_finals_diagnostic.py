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
    pair.write_text(source, encoding="utf-8")

    native = Path("tests/api/test_fax_native_opening.py")
    source = native.read_text(encoding="utf-8")
    for anchor, extra in (
        ('        request = _review(url, view, "transition", "transition-1")\n',
         '        from tests.support.check_native_w2_race import before_publication\n'
         '        before_publication(tmp_path, view, url, _http, _digest)\n'),
        ('        assert not view["saved"] and view["state"]["week"]["week"] == 2\n',
         '        from tests.support.check_native_w2_race import during_working_transition\n'
         '        during_working_transition(tmp_path, view, url, _http, _digest)\n'),
        ('        _verify_native(server, scope, view, tables)\n',
         '        from tests.support.check_native_w2_race import after_publication\n'
         '        after_publication(tmp_path, view, url, _http, _digest)\n'),
    ):
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, anchor + extra)
    native.write_text(source, encoding="utf-8")


if __name__ == "__main__":
    prepare()
