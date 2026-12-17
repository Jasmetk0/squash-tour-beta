"""Verifies the real runner's durable local receipt without writing career state from it."""

import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_auto_saved_receipt import publish_receipt, read_receipt
from tools.gen2_managed_auto_runner import ManagedTour, Policy, Stop, run

SCRIPT = Path(__file__).resolve().parents[2] / "tools/gen2_managed_auto_runner.py"


def position(**fields):
    return {"run_id": "run", "branch_id": "branch", "saved_head": "head", "saved_position": "a" * 64,
            "ordinal": 0, "seed": 231, **fields}


def test_receipt_is_private_append_only_and_rejects_bad_target(tmp_path):
    tmp_path.chmod(0o700)
    publish_receipt(tmp_path, position())
    path, = tmp_path.glob("saved-*.json")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    original = path.read_bytes()
    publish_receipt(tmp_path, position())
    assert path.read_bytes() == original
    with pytest.raises(ValueError, match="does not match"):
        publish_receipt(tmp_path, position(ordinal=1))
    assert path.read_bytes() == original
    path.write_text('{"run_id":"owned","run_id":"other"}')
    with pytest.raises(ValueError, match="Duplicate"):
        read_receipt(path)
    path.unlink()
    outside = tmp_path / "outside"
    outside.write_bytes(original)
    path.symlink_to(outside)
    with pytest.raises(OSError):
        publish_receipt(tmp_path, position())
    assert outside.read_bytes() == original
    assert path.is_symlink()
    tmp_path.chmod(0o755)
    with pytest.raises(ValueError, match="private receipt directory"):
        publish_receipt(tmp_path, position())


def test_real_cli_reopens_from_saved_receipt_without_granting_write_authority(tmp_path):
    receipts = tmp_path / "checkpoints"
    receipts.mkdir(mode=0o700)
    root = tmp_path / "owned"
    with serve_managed(root) as (client, base, _):
        career = create(client, "Verified receipt restart", "synthetic-w52-auto-entry-v1", "night-receipt")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        blocked = run(ManagedTour(base, career["run_id"], career["branch_id"]),
                      Policy(birth["saved_head_revision_id"], 3, 1, 231, True),
                      checkpoint=lambda view: publish_receipt(tmp_path / "missing", view))
        assert blocked["reason"] == "clean_receipt_not_persisted" and blocked["steps"] == []
        assert call(client, "GET", url, 200).json() == birth
        first = run(ManagedTour(base, career["run_id"], career["branch_id"]),
                    Policy(birth["saved_head_revision_id"], 3, 1, 231, True),
                    checkpoint=lambda view: publish_receipt(receipts, view))
        assert first["reason"] == "step_budget" and len(first["steps"]) == 1
        initial, signed = sorted(receipts.glob("saved-*.json"),
                                 key=lambda f: read_receipt(f)["saved_head"] != birth["saved_head_revision_id"])
        assert read_receipt(signed)["saved_head"] == first["saved_head"]
        assert read_receipt(signed)["saved_position"] == first["saved_position"]

    with serve_managed(root) as (client, base, _):
        args = [sys.executable, str(SCRIPT), base, career["run_id"], career["branch_id"],
                "--target-ordinal", "3", "--max-steps", "1", "--seed", "231",
                "--checkpoint-dir", str(receipts)]
        behind = subprocess.run([*args, "--resume-checkpoint", str(initial), "--execute-reviewed"],
                                capture_output=True, text=True, timeout=30, check=False)
        assert behind.returncode == 2 and json.loads(behind.stdout)["reason"] == "saved_head_changed"
        verified = subprocess.run([*args, "--resume-persisted"],
                                  capture_output=True, text=True, timeout=30, check=False)
        assert verified.returncode == 2 and json.loads(verified.stdout)["reason"] == "execution_authorization_required"
        assert call(client, "GET", url, 200).json()["saved_head_revision_id"] == first["saved_head"]
        continued = subprocess.run([*args, "--resume-persisted", "--execute-reviewed"],
                                   capture_output=True, text=True, timeout=30, check=True)
        result = json.loads(continued.stdout)
        assert result["reason"] == "step_budget" and result["steps"][0]["action"] == "transition"
        assert result["saved_head"] == call(client, "GET", url, 200).json()["saved_head_revision_id"]
        assert len(list(receipts.glob("saved-*.json"))) == 3


def test_lost_save_does_not_publish_unverified_successor(tmp_path):
    receipts = tmp_path / "checkpoints"
    receipts.mkdir(mode=0o700)
    with serve_managed(tmp_path / "owned") as (client, base, _):
        career = create(client, "Uncertain receipt", "synthetic-w52-auto-entry-v1", "night-uncertain-receipt")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()

        class LostSave(ManagedTour):
            def request(self, operation="", payload=None, *, snapshot=None):
                out = super().request(operation, payload, snapshot=snapshot)
                if operation == "/save":
                    raise Stop("response_uncertain", operation=operation)
                return out

        result = run(LostSave(base, career["run_id"], career["branch_id"]),
                     Policy(birth["saved_head_revision_id"], 3, 1, 231, True),
                     checkpoint=lambda view: publish_receipt(receipts, view))
        assert result["reason"] == "response_uncertain" and result["requires_inspection"]
        assert result["saved_position"] is None
        only, = receipts.glob("saved-*.json")
        assert read_receipt(only)["saved_head"] == birth["saved_head_revision_id"]
        observed = call(client, "GET", url, 200).json()
        assert observed["saved_head_revision_id"] != birth["saved_head_revision_id"]
        args = [sys.executable, str(SCRIPT), base, career["run_id"], career["branch_id"],
                "--target-ordinal", "3", "--max-steps", "1", "--seed", "231",
                "--checkpoint-dir", str(receipts), "--resume-persisted", "--execute-reviewed"]
        stopped = subprocess.run(args, capture_output=True, text=True, timeout=30, check=False)
        assert stopped.returncode == 2
        assert json.loads(stopped.stdout) == {"reason": "live_saved_receipt_unavailable", "steps": [], "saved_position": None}
        assert call(client, "GET", url, 200).json() == observed
