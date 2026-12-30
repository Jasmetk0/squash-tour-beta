"""Y2 file checks with inert bytes only. No compiler, loader or engine execution."""

import hashlib
import json
import runpy
import sysconfig
from pathlib import Path

import pytest

from experiments.phase2_y_differential import native
from experiments.phase2_y_differential.build import REPO

PACKAGE = Path("src/beta_engine/experiment_gen2")
TARGET = "_g2_canonical" + sysconfig.get_config_var("EXT_SUFFIX")
RECORD = "_g2_canonical.build.json"
CPP = "canonical_writer.cpp"
HEADER = "canonical_text.hpp"


def _record(folder, binary=TARGET):
    # Use the pinned production builder's file contract with synthetic bytes.
    target = runpy.run_path(str(folder / "native_target.py"))
    record = target["build_record"](folder / binary, target["source_digest"](folder))
    (folder / RECORD).write_text(json.dumps(record), encoding="utf-8")
    return record


@pytest.fixture
def tree(tmp_path):
    folder = tmp_path / PACKAGE
    folder.mkdir(parents=True)
    (folder / "native_target.py").write_bytes(
        (REPO / PACKAGE / "native_target.py").read_bytes()
    )
    (folder / CPP).write_bytes(b"// fixture\n")
    (folder / HEADER).write_bytes(b"// fixture header\n")
    (folder / TARGET).write_bytes(b"inert extension bytes, never loaded")
    _record(folder)
    return tmp_path


def test_binding_survives_repeat_checks_without_installing_anything(tree):
    folder = tree / PACKAGE
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    proof = native.checked_files(tree)
    assert proof["sha256"] == hashlib.sha256(before[TARGET]).hexdigest()
    assert proof["record"]
    assert native.checked_files(tree, proof) == proof
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before


@pytest.mark.parametrize("filename", [TARGET, RECORD, CPP, HEADER, "native_target.py"])
def test_missing_member_rejected(tree, filename):
    (tree / PACKAGE / filename).unlink()
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree)


@pytest.mark.parametrize("filename", [TARGET, CPP, HEADER])
def test_one_changed_byte_is_not_the_recorded_build(tree, filename):
    path = tree / PACKAGE / filename
    path.write_bytes(path.read_bytes()[:-1] + b"!")
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree)


def test_packaged_without_source_is_not_a_pinned_lab_build(tree):
    folder = tree / PACKAGE
    for name in (CPP, HEADER):
        (folder / name).unlink()
    assert _record(folder)["sources"] is None
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree)


@pytest.mark.parametrize(
    "filename", ["_g2_canonical.other.pyd", "_g2_canonical.other.so"]
)
def test_second_suffix_cannot_compete_with_selected_file(tree, filename):
    folder = tree / PACKAGE
    (folder / filename).write_bytes((folder / TARGET).read_bytes())
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree)


def test_foreign_suffix_rejected_even_with_its_own_valid_record(tree):
    folder = tree / PACKAGE
    foreign = "_g2_canonical.cp999-win_amd64.pyd"
    (folder / TARGET).rename(folder / foreign)
    _record(folder, foreign)
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree)


@pytest.mark.parametrize("raw", [b"", b"\xff", b"[]", b"null", b"{"])
def test_bad_record_is_an_explicit_unavailable_result(tree, raw):
    (tree / PACKAGE / RECORD).write_bytes(raw)
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree)


@pytest.mark.parametrize("field", ["module", "sha256", "sources"])
def test_duplicate_identity_is_ambiguous_even_if_last_value_agrees(tree, field):
    path = tree / PACKAGE / RECORD
    original = path.read_text(encoding="utf-8")
    path.write_text('{"' + field + '":"other",' + original[1:], encoding="utf-8")
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree)


@pytest.mark.parametrize("filename", [TARGET, HEADER])
def test_resealed_replacement_cannot_reuse_proof(tree, filename):
    folder = tree / PACKAGE
    prior = native.checked_files(tree)
    (folder / filename).write_bytes(b"replacement")
    _record(folder)
    assert native.checked_files(tree) != prior
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree, prior)


def test_empty_proof_is_not_initial_discovery(tree):
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree, {})


@pytest.mark.parametrize("filename", [TARGET, RECORD, HEADER, "native_target.py"])
def test_symlink_with_valid_bytes_is_not_a_build_member(tree, filename):
    original = tree / PACKAGE / filename
    alternative = tree / "same-bytes"
    original.rename(alternative)
    try:
        original.symlink_to(alternative)
    except OSError as error:
        if getattr(error, "winerror", None) == 1314:
            pytest.skip("This Windows account cannot create symbolic links")
        raise
    with pytest.raises(native.NativeUnavailable):
        native.checked_files(tree)
