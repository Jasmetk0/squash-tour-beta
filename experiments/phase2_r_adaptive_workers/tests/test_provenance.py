"""Negative controls use an in-memory Git inventory and explicit private directories."""

from hashlib import sha1, sha256
import json
import subprocess
import pytest
from experiments.phase2_r_adaptive_workers import prepare
from experiments.phase2_r_adaptive_workers.__main__ import verify_engine


@pytest.mark.parametrize("kind", ["extra", "source", "pin", "wrong", "missing"])
def test_verify_rejects_modified_archives(tmp_path, monkeypatch, kind):
    rel = "src/app.py"
    path = tmp_path / rel
    path.parent.mkdir()
    original = b"known\n"
    blob = sha1(b"blob 6\x00" + original, usedforsecurity=False).hexdigest()
    tree = f"100644 blob {blob}\t{rel}\x00".encode()
    path.write_bytes(original)
    monkeypatch.setattr(prepare, "PARTS", ("src",))
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: tree)
    pin = dict(
        base=prepare.BASE, backend="python", files={rel: sha256(original).hexdigest()}
    )
    file = tmp_path / "pin.json"
    file.write_text(json.dumps(pin))
    assert verify_engine(tmp_path)["base"] == prepare.BASE
    if kind == "extra":
        (path.parent / "app.pyc").write_bytes(b"extra")
    if kind == "source":
        path.write_bytes(b"changed")
        pin["files"][rel] = sha256(path.read_bytes()).hexdigest()
    if kind == "pin":
        pin["files"].clear()
    if kind == "wrong":
        pin["base"] = "0" * 40
    if kind == "missing":
        path.unlink()
    file.write_text(json.dumps(pin))
    with pytest.raises(ValueError):
        verify_engine(tmp_path)


@pytest.mark.parametrize(
    "objection", ["foreign base", "foreign overlay", "dirty checkout"]
)
def test_checkout_requires_clean_lab(monkeypatch, objection):
    def git(*args):
        return {
            "rev-parse": "head",
            "merge-base": "other" if objection == "foreign base" else prepare.BASE,
            "diff": "src/file.py" if objection == "foreign overlay" else "",
            "status": "?? unexpected" if objection == "dirty checkout" else "",
        }[args[0]]

    monkeypatch.setattr(prepare, "git", git)
    with pytest.raises(ValueError, match=objection):
        prepare.checkout()
