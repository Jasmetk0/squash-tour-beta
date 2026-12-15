"""The optional source proof checks real file identities and physical lines."""

from hashlib import sha256
from types import SimpleNamespace

import pytest

from tools.suite_inventory import anchors

pytestmark = pytest.mark.pr_critical
OID = "1" * 40
NAME = "a file.py"
TREE = f"100644 blob {OID}\t{NAME}\0".encode()
TEXT = 'note = "a\u2028b"\r\ndef test_node(): pass\r\n'.encode()
BATCH = f"{OID} blob {len(TEXT)}\n".encode() + TEXT + b"\n"
SITE = {"path": NAME, "blob": OID, "line": 2, "line_sha256": sha256(b"def test_node(): pass").hexdigest()}


def _review(site):
    row = {"evidence": SITE, "component": site}
    return {"revision": {"sha": anchors.SOURCE}, "records": {"test": row}, "nodes": {NAME + "::test_node[param]": row}}


def test_frozen_git_tree_ignores_links_and_reads_each_blob_once(monkeypatch, tmp_path):
    calls = []

    def git(args, **options):
        calls.append(args)
        assert options["cwd"] == tmp_path
        assert options["env"]["GIT_NO_LAZY_FETCH"] == "1"
        assert args[:2] == ["git", "--no-replace-objects"]
        if args[2] == "ls-tree":
            assert args[-1] == anchors.SOURCE
            return SimpleNamespace(returncode=0, stdout=TREE + TREE.replace(b"100644", b"120000"))
        assert args[2:] == ["cat-file", "--batch"]
        assert options["input"] == (OID + "\n").encode()
        return SimpleNamespace(returncode=0, stdout=BATCH)

    monkeypatch.setattr(anchors.subprocess, "run", git)
    checked = anchors.verify_sources(tmp_path, _review(SITE))
    assert checked == {"citations": 4, "files": 1, "blobs": 1}
    assert len(calls) == 2


def test_missing_commit_is_an_error_not_an_empty_proof(monkeypatch, tmp_path):
    monkeypatch.setattr(anchors.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=128))
    with pytest.raises(ValueError, match="Local Git source"):
        anchors.verify_sources(tmp_path, _review(SITE))
    with pytest.raises(ValueError, match="different revision"):
        anchors.verify_sources(tmp_path, _review(SITE) | {"revision": {"sha": "b" * 40}})


def test_malformed_or_ambiguous_tree_does_not_certify_an_entry(monkeypatch, tmp_path):
    for raw in (TREE[:-1], TREE + TREE, TREE.replace(b"blob", b"tree"), TREE.replace(b"1111", b"zzzz")):
        monkeypatch.setattr(anchors, "_git", lambda *a, output=raw: output)
        with pytest.raises(ValueError):
            anchors._index(tmp_path)
    with pytest.raises(ValueError, match="Duplicate Git object"):
        list(anchors._batch(tmp_path, [OID, OID]))


def test_batch_must_be_complete_ordered_and_exact(monkeypatch, tmp_path):
    corrupt = [
        BATCH + BATCH, b"", BATCH[:-1], BATCH[:-8], BATCH.replace(b"blob", b"tree"),
        b"2" + BATCH[1:], (OID + " blob -1\n\n").encode(), (OID + " blob 1000\n\n").encode(),
    ]
    for raw in corrupt:
        monkeypatch.setattr(anchors, "_git", lambda *a, output=raw, **k: output)
        with pytest.raises(ValueError):
            list(anchors._batch(tmp_path, [OID]))


def test_wrong_lines_and_foreign_components_are_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(anchors, "_index", lambda root: {NAME: OID})
    monkeypatch.setattr(anchors, "_batch", lambda *a: [(OID, TEXT)])
    changes = [
        {"path": "missing"}, {"blob": "2" * 40}, {"line_sha256": "a" * 64},
        *({"line": number} for number in (0, -1, 1, 2.0, True, 3, 4)),
    ]
    for change in changes:
        with pytest.raises(ValueError):
            anchors.verify_sources(tmp_path, _review(SITE | change))


def test_correct_lines_from_a_different_test_in_the_same_module_are_insufficient():
    first = b"def test_first(): pass"
    second = b"def test_second(): pass"
    text = first + b"\n" + second + b"\n"
    owned = SITE | {"owner": "test_second", "line_sha256": sha256(second).hexdigest()}
    anchors._check_lines(text, [owned])
    with pytest.raises(ValueError, match="outside test_first"):
        anchors._check_lines(text, [owned | {"owner": "test_first"}])
    with pytest.raises(ValueError, match="ambiguous"):
        anchors._check_lines(text + second + b"\n", [owned])
