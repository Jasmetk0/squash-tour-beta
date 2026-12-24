"""Publication boundaries for the nine calibration files."""
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import export_fifa_calibration_review as export
from scripts import fifa_review_evidence as evidence
from scripts import fifa_review_inputs as inputs
from scripts import fifa_review_publication as publication


pytestmark = pytest.mark.pr_critical
NAMES = frozenset((*export._NAMES.values(), "summary.json"))


def _bundle(version):
    return {name: b'{"revision":' + version + b'}\n' for name in sorted(NAMES)}


def _publish(target, version):
    with publication.publish_bundle(target, NAMES) as stage:
        stage(_bundle(version))


def _read(directory):
    return {item.name: item.read_bytes() for item in directory.iterdir()}


def test_only_one_exporter_owns_a_destination_across_processes(tmp_path):
    target = tmp_path / "report"
    _publish(target, b"1")
    probe = """
from pathlib import Path
import sys
from scripts.export_fifa_calibration_review import export_review
try:
    export_review(Path(sys.argv[1]))
except FileExistsError as error:
    assert str(error.filename).endswith(".report.fifa-export")
else:
    raise AssertionError("A competing process published into a reserved directory")
"""
    with publication.publish_bundle(target, NAMES) as stage:
        stage(_bundle(b"2"))
        subprocess.run([sys.executable, "-c", probe, str(target)], check=True, timeout=30)
        _publish(tmp_path / "other", b"3")
        assert _read(target) == _bundle(b"1")
    assert _read(target) == _bundle(b"2")
    assert _read(tmp_path / "other") == _bundle(b"3")


def test_partial_or_mutated_staging_cannot_replace_the_previous_report(tmp_path, monkeypatch):
    target = tmp_path / "report"
    _publish(target, b"1")
    original = publication._write

    def stop_after_four(directory, documents):
        original(directory, dict(list(documents.items())[:4]))
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(publication, "_write", stop_after_four)
        with pytest.raises(OSError, match="disk full"):
            _publish(target, b"2")
    with pytest.raises(ValueError, match="damaged"):
        with publication.publish_bundle(target, NAMES) as stage:
            stage(_bundle(b"3"))
            (tmp_path / ".report.fifa-export/next/summary.json").write_bytes(b"partial")
    with pytest.raises(ValueError, match="complete"):
        with publication.publish_bundle(target, NAMES) as stage:
            stage({"summary.json": b"{}"})
    assert _read(target) == _bundle(b"1")
    assert list(tmp_path.iterdir()) == [target]


def test_destination_edit_and_unrelated_files_survive(tmp_path):
    target = tmp_path / "report"
    _publish(target, b"1")
    with pytest.raises(ValueError, match="destination changed"):
        with publication.publish_bundle(target, NAMES) as stage:
            stage(_bundle(b"2"))
            (target / "summary.json").write_bytes(b"operator edit")
    (target / "notes.txt").write_bytes(b"keep")
    with pytest.raises(ValueError, match="Unexpected file"):
        _publish(target, b"3")
    assert _read(target) == {**_bundle(b"1"), "summary.json": b"operator edit", "notes.txt": b"keep"}


@pytest.mark.parametrize("restore_failed", [False, True])
def test_failure_between_renames_restores_or_preserves_backup(tmp_path, monkeypatch, restore_failed):
    target = tmp_path / "report"
    _publish(target, b"1")
    work = tmp_path / ".report.fifa-export"
    rename = Path.rename

    def fail_install(self, destination):
        if self == work / "next" or (restore_failed and self == work / "previous"):
            raise OSError("interrupted rename")
        return rename(self, destination)

    monkeypatch.setattr(Path, "rename", fail_install)
    with pytest.raises(OSError, match="interrupted rename"):
        _publish(target, b"2")
    if restore_failed:
        assert not target.exists()
        assert _read(work / "previous") == _bundle(b"1")
        with pytest.raises(FileExistsError):
            _publish(target, b"3")
    else:
        assert _read(target) == _bundle(b"1")
        assert not work.exists()


def test_payload_change_is_detected_even_if_source_bytes_are_restored(tmp_path, monkeypatch):
    target = tmp_path / "review"
    source = tmp_path / "policy.json"
    source.write_bytes(b"1")
    monkeypatch.setattr(inputs, "_paths", lambda: [source])
    monkeypatch.setattr(evidence, "build_index", lambda: {"checked": True})
    calls = []

    def reports():
        calls.append(True)
        if len(calls) == 1:
            source.write_bytes(b"2")
        snapshot = source.read_bytes().decode()
        source.write_bytes(b"1")
        return {key: {"policy": snapshot} for key in export._NAMES}

    monkeypatch.setattr(export, "_reports", reports)
    with pytest.raises(ValueError, match="reports changed"):
        export.export_review(target)
    assert not target.exists() and len(calls) == 2


def test_source_edit_during_staging_is_rejected_and_retry_reads_new_value(tmp_path, monkeypatch):
    target = tmp_path / "review"
    source = tmp_path / "policy.json"
    source.write_text("before")
    monkeypatch.setattr(inputs, "_paths", lambda: [source])
    monkeypatch.setattr(evidence, "build_index", lambda: {"checked": True})
    monkeypatch.setattr(export, "_reports", lambda: {key: source.read_text() for key in export._NAMES})
    monkeypatch.setattr(export, "_summary", lambda reports: {"policy": reports["signal_audit"]})
    original = publication._write

    def change(directory, documents):
        original(directory, documents)
        source.write_text("after")

    with monkeypatch.context() as patch:
        patch.setattr(publication, "_write", change)
        with pytest.raises(ValueError, match="inputs changed"):
            export.export_review(target)
    assert not target.exists()
    assert export.export_review(target) == {"policy": "after"}
    assert _read(target).keys() == NAMES


def test_reader_during_rename_gap_cannot_observe_a_missing_or_mixed_set(tmp_path, monkeypatch):
    target = tmp_path / "report"
    _publish(target, b"1")
    before = export.read_review(target)
    rename = Path.rename
    observed = []

    def competing_reader(path, destination):
        if path.name == "next":
            assert not target.exists()
            with pytest.raises(FileExistsError):
                export.read_review(target)
            observed.append(True)
        return rename(path, destination)

    monkeypatch.setattr(Path, "rename", competing_reader)
    _publish(target, b"2")
    assert observed == [True] and before == _bundle(b"1")
    assert export.read_review(target) == _bundle(b"2")
    (target / "summary.json").unlink()
    with pytest.raises(ValueError, match="Incomplete"):
        export.read_review(target)
    assert list(tmp_path.iterdir()) == [target]


def test_writer_must_retry_until_reader_releases_all_nine_files(tmp_path, monkeypatch):
    target = tmp_path / "report"
    _publish(target, b"1")
    read = publication._contents

    def guarded(directory, expected):
        with pytest.raises(FileExistsError):
            _publish(directory, b"2")
        return read(directory, expected)

    with monkeypatch.context() as patch:
        patch.setattr(publication, "_contents", guarded)
        assert export.read_review(target) == _bundle(b"1")
    _publish(target, b"2")
    assert export.read_review(target) == _bundle(b"2")
