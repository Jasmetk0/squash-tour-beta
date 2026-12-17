"""Diagnostic snapshots are never acceptance receipts."""
import json
import sys

import pytest

from tools.probe_fast_ci_host import FIXED, HASHES, compare, main

OLD = "20261129.15.1"
NEW = "20261214.36.1"


def sample():
    return {
        **FIXED, **dict.fromkeys(HASHES, "b" * 64), "image": OLD,
        "checkout": "a" * 40, "libc": "glibc 2.43", "soabi": "cpython-311-x86_64-linux-gnu",
        "python": "3.11.18", "pytest": "9.2.0", "sqlite": "3.46.1",
    }


def test_cli_keeps_rotation_visible_and_nonzero(tmp_path, monkeypatch, capsys):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_text(json.dumps(sample()))
    b.write_text(json.dumps(sample()))
    monkeypatch.setattr(sys, "argv", ["probe", "--compare", str(a), str(b)])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["changed_fields"] == []
    b.write_text(json.dumps({**sample(), "image": NEW}))
    assert main() == 1
    assert json.loads(capsys.readouterr().out) == {
        "diagnostic_only": True, "changed_fields": ["image"], "images": [OLD, NEW],
    }
    b.write_text('{"image": "20261129.15.1", "image": "20261214.36.1"}')
    assert main() == 2
    assert json.loads(capsys.readouterr().out) == {"diagnostic_only": True, "not_comparable": True}


def test_capture_rejects_invalid_image_without_reporting_values(monkeypatch, capsys):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sys, "argv", ["probe"])
    monkeypatch.setattr("tools.probe_fast_ci_host.capture", lambda: {**sample(), "image": "private"})
    assert main() == 2
    assert capsys.readouterr().out == '{"diagnostic_only": true, "not_comparable": true}\n'
    monkeypatch.setattr("tools.probe_fast_ci_host.capture", sample)
    assert main() == 0
    assert json.loads(capsys.readouterr().out) == sample()


@pytest.mark.parametrize("key", list(sample()))
def test_missing_even_from_both_is_not_equivalent(key):
    missing = sample()
    del missing[key]
    with pytest.raises(ValueError):
        compare(missing, missing)


@pytest.mark.parametrize(("key", "invalid"), [
    ("diagnostic_only", 1), ("image", None), ("image", "20261131.15.1"), ("distro", "debian"),
    ("release", "24.04"), ("arch", "aarch64"), ("optimization", False),
    ("python", "3.12.16"), ("libc", "unknown"), ("soabi", ""),
    ("checkout", "stale"), ("settings", "Z" * 64),
])
def test_unqualified_evidence_fails_closed(key, invalid):
    row = {**sample(), key: invalid}
    with pytest.raises(ValueError):
        compare(row, row)


@pytest.mark.parametrize(("key", "other"), [
    *((key, "c" * 64) for key in HASHES), ("checkout", "d" * 40),
    ("libc", "glibc 2.42"), ("sqlite", "3.55.0"), ("python", "3.11.17"),
    ("pytest", "9.2.1"),
])
def test_substantive_drift_is_not_lost_in_image_rotation(key, other):
    assert compare(sample(), {**sample(), "image": NEW, key: other})["changed_fields"] == sorted(["image", key])


def test_extra_information_cannot_be_forwarded(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["probe"])
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr("tools.probe_fast_ci_host.capture", lambda: {**sample(), "extra": "private"})
    assert main() == 2
    assert json.loads(capsys.readouterr().out) == {"diagnostic_only": True, "not_comparable": True}
