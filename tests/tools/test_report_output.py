"""A report may replace another report, but must preserve its own inputs."""

from pathlib import Path

import pytest

from tools.audit_fax_native_playability import main as audit_fax
from tools.preview_fax_reference_brackets import main as preview_fax
from tools.report_output import write_report

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("command", [audit_fax, preview_fax])
def test_real_fax_report_cannot_replace_template_or_create_absent_registry(tmp_path, command):
    template = tmp_path / "source.json"
    original = Path("config/tournament_templates/mvp_templates.json").read_bytes()
    template.write_bytes(original)
    registry = tmp_path / "absent.json"
    options = ["--templates", str(template), "--category-points", str(registry)]
    for output in (template, registry):
        with pytest.raises(ValueError, match="differ"):
            command([*options, "--output", str(output)])
        assert template.read_bytes() == original
        assert not registry.exists()


def test_existing_report_can_be_replaced_from_relative_or_absolute_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = Path("report name.json")
    source = tmp_path / "inputs.json"
    source.write_text("unchanged", encoding="utf-8")
    write_report(output, "previous report", source)
    write_report(output.absolute(), "číslo", None, source)
    assert output.read_text(encoding="utf-8") == "číslo"
    assert source.read_text(encoding="utf-8") == "unchanged"


def test_existing_input_is_not_truncated_via_hard_link(tmp_path):
    source = tmp_path / "source.json"
    source.write_bytes(b"unchanged")
    output = tmp_path / "alias.json"
    output.hardlink_to(source)
    with pytest.raises(ValueError, match="differ"):
        write_report(output, "new", source)
    assert source.read_bytes() == output.read_bytes() == b"unchanged"


def test_resolved_relative_alias_of_missing_input_is_not_created(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "nested").mkdir()
    missing = tmp_path / "missing.json"
    with pytest.raises(ValueError, match="differ"):
        write_report(Path("nested") / ".." / missing.name, "new", missing)
    assert not missing.exists()


def test_output_alias_changed_at_open_cannot_truncate_input(tmp_path, monkeypatch):
    source = tmp_path / "source.json"
    source.write_bytes(b"unchanged")
    output = tmp_path / "report.json"
    original_open = Path.open

    def change_destination(path, *args, **kwargs):
        if path == output:
            output.hardlink_to(source)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", change_destination)
    with pytest.raises(ValueError, match="differ"):
        write_report(output, "new", source)
    assert source.read_bytes() == b"unchanged"
