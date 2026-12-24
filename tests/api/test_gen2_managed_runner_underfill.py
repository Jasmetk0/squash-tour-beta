"""One real underfilled Draw must stay a visible, immutable runner stop."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from beta_engine.experiment_gen2.native_pre_draw_withdrawal import STAGE
from tests.api.test_gen2_managed_auto_runner import SCRIPT, invoke
from tests.api.test_gen2_managed_profiles import _operate, _save
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_auto_saved_receipt import read_receipt


@pytest.mark.smoke
def test_managed_runner_saves_underfill_and_restarts_without_advancing_or_retrying(tmp_path):
    root, receipts = tmp_path / "owned", tmp_path / "receipts"
    receipts.mkdir(mode=0o700)
    edition = "synthetic-automatic-entry"
    with serve_managed(root) as (client, origin, _):
        career = create(client, "Underfilled signed Draw", "synthetic-w52-auto-entry-v1", "runner-underfilled")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        reached = invoke(origin, career, birth["saved_head_revision_id"], budget=20, target=5,
                         flags=("--execute-reviewed",))
        assert reached["reason"] == "target_reached"
        saved = call(client, "GET", url, 200).json()
        assert saved["saved"] and saved["state"]["week"]["week"] == 6
        options = saved["pre_draw_withdrawal_options"]
        assert options["edition_id"] == edition
        assert len(options["candidates"]) >= 7
        withdrawals = [{"player_id": row["player_id"], "reason_category": "personal"}
                       for row in options["candidates"]]
        _operate(client, url, options["command_id"], "resolve-live-entry", data={
            "schema_version": "native_qmain_auto_entry.v1", "stage": STAGE,
            "edition_id": edition, "withdrawals": withdrawals,
        })
        withdrawn = _save(client, url)
        blocked = invoke(origin, career, withdrawn["saved_head_revision_id"], budget=4, target=7,
                         flags=("--execute-reviewed", "--checkpoint-dir", str(receipts)), expected=2)
        assert blocked["reason"] == "entry_underfilled"
        assert blocked["edition_ids"] == [edition] and blocked["ordinal"] == 5
        assert [row["action"] for row in blocked["steps"]] == ["resolve-live-entry"]
        checkpoint = receipts / f"saved-{blocked['saved_position']}.json"
        assert read_receipt(checkpoint)["saved_head"] == blocked["saved_head"]
        final = call(client, "GET", url, 200).json()
        assert final["saved"] and final["state"]["week"] == saved["state"]["week"]
        assert final["auto_entry_result"]["outcome"] == "insufficient_applications"
        assert not final["next_slot"] and edition not in final["edition_evidence"]

    with serve_managed(root) as (client, origin, _):
        output = subprocess.run(
            [sys.executable, str(SCRIPT), origin, career["run_id"], career["branch_id"],
             "--target-ordinal", "7", "--max-steps", "4", "--seed", "231", "--execute-reviewed",
             "--resume-persisted", "--checkpoint-dir", str(receipts)],
            check=False, capture_output=True, text=True, timeout=120,
        )
        assert output.returncode == 2, output.stderr
        resumed = json.loads(output.stdout)
        assert resumed["reason"] == "entry_underfilled" and resumed["steps"] == []
        assert resumed["saved_position"] == blocked["saved_position"]
        cold = call(client, "GET", url, 200).json()
        token_transient = {"draft_version"}
        assert {k: v for k, v in cold.items() if k not in token_transient} == {
            k: v for k, v in final.items() if k not in token_transient
        }

    database, = root.rglob("career.sqlite")
    immutable = hashlib.sha256(Path(database).read_bytes()).digest()
    audit = run_cli("audit", database, "--run", career["run_id"], "--branch", career["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == blocked["saved_head"]
    assert audit["steps"] == len(reached["steps"]) + 2
    assert hashlib.sha256(Path(database).read_bytes()).digest() == immutable
