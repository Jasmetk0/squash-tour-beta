"""Acceptance for the normal server entrypoint with and without the Gen II opt-in."""

import argparse
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from experiment_gen2_fax_saved_draw_probe import request, require
from experiment_gen2_fax_w4_slot import BRANCH, HEAD, RUN, expected_values, read_source
from tests.api.test_saved_revision_history_api import ApiServer, _free_port


@contextmanager
def serve_migrated_store(database, *, run_id=RUN, branch_id=BRANCH):
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = {
        **os.environ,
        "SQUASH_GEN2_ADMIN_SQLITE": str(database),
        "SQUASH_GEN2_ADMIN_RUN_ID": run_id,
        "SQUASH_GEN2_ADMIN_BRANCH_ID": branch_id,
    }
    child = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "beta_engine.main:app", "--host", "127.0.0.1",
         "--port", str(port), "--log-level", "error"],
        env=env,
    )
    try:
        until = time.monotonic() + 30
        while time.monotonic() < until and child.poll() is None:
            try:
                with urlopen(base_url + "/health", timeout=1) as response:
                    require(json.load(response)["engine"] == "gen2", "Wrong configured engine")
                break
            except URLError:
                time.sleep(0.1)
        else:
            raise RuntimeError(f"Gen II Admin didn't start, process status {child.poll()}")
        yield base_url, child.pid
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def migrate(database, output):
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l5 import migrate_from_l2

    l2, l5 = output / "admin-l2.db", output / "admin-l5.db"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        imported = import_run_l2(database, store, run_id=RUN, check_production_hash=True)
    require(imported["heads"][BRANCH] == HEAD, "Wrong Saved input")
    migrate_from_l2(l2, l5, run_id=RUN, branch_id=BRANCH, semantic=True)
    return l5


def stock_defaults(output, report):
    from beta_engine.main import create_app

    try:
        create_app(gen2_admin_store=str(output / "unconfigured.db"))
    except ValueError:
        pass
    else:
        raise ValueError("Partial Gen II configuration was accepted")
    with ApiServer(database_url=f"sqlite:///{output / 'stock.db'}") as stock:
        created = request(report, "stock_create_run", stock.base_url + "/run-containers", 201,
                          {"display_name": "Ordinary stock Run"})
        report["stock_run"] = created["run_id"]


def verify(database, output, report):
    stock_defaults(output, report)
    saved, _, event, archived = read_source(database)
    expected = expected_values(event, archived)
    report["matches"] = expected["matches"]
    report["stage"] = "migrate"
    l5 = migrate(database, output)
    route = f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour"
    with serve_migrated_store(l5) as (base_url, pid):
        report["first_pid"] = pid
        url = base_url + route
        request(report, "foreign_branch", base_url + route.replace(BRANCH, "foreign"), 404)
        request(report, "stock_mutation_excluded", base_url + "/run-containers", 404,
                {"display_name": "Wrong store"})
        view = request(report, "inspect", url, 200)
        require(view["saved"] and view["saved_head_revision_id"] == HEAD
                and view["checkpoint_fingerprint"] == saved["calendar_player_sporting_checkpoint"]["fingerprint"],
                "Wrong inspected source")
        require(len(view["players"]) == 1000 and view["next_slot"]["number"] == 1,
                "The full Admin projection lost its players or next slot")
        cmd = dict(archived["request"]["command"], expected_tour_fingerprint=view["tour_fingerprint"])
        preview = request(report, "preview", url + "/preview", 200, cmd)
        require(preview["impact"]["snapshot_fingerprint"] == expected["snapshot"], "Wrong frozen slot")
        confirmed = {
            "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        }
        request(report, "stale_confirmation", url + "/execute", 409,
                {**confirmed, "expected_preview_fingerprint": "0" * 64})
        result = request(report, "execute_with_inspection", url + "/execute?include_inspection=true", 201,
                         confirmed)
        view = result["inspection"]
        require(result["result"]["match_ids"] == expected["ids"], "Wrong matches")
        require(not view["saved"] and view["saved_head_revision_id"] == HEAD
                and view["checkpoint_fingerprint"] == expected["checkpoint"],
                "Execute published without Save or changed the slot result")
        retry = request(report, "execute_retry", url + "/execute", 201, confirmed)
        require(retry == result["result"], "The exact retry produced a different result")
        save = {
            "expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
        }
        request(report, "stale_save", url + "/save", 409,
                {**save, "expected_draft_version": view["draft_version"] + 1})
        accepted = request(report, "save", url + "/save", 201, save)["saved_revision"]
        require(accepted["parent_revision_id"] == HEAD and accepted["revision_id"] != HEAD,
                "Invalid Gen II Saved lineage")
    with serve_migrated_store(l5) as (base_url, pid):
        report["restart_pid"] = pid
        require(pid != report["first_pid"], "The Gen II server was not restarted")
        after = request(report, "reopen", base_url + route, 200)
        require(after["saved"] and after["saved_head_revision_id"] == accepted["revision_id"]
                and after["checkpoint_fingerprint"] == expected["checkpoint"]
                and after["players"] == view["players"]
                and after["state"]["rankings"][-1] == view["state"]["rankings"][-1],
                "The restarted Admin did not recover the same sporting state")
    report.update(saved_revision=accepted["revision_id"], checkpoint=after["checkpoint_fingerprint"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"passed": False}
    try:
        verify(args.database, args.output, report)
        report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        body = json.dumps(report, indent=2, sort_keys=True)
        (args.output / "admin-opt-in.json").write_text(body + "\n", encoding="utf-8")
        print(body, flush=True)


if __name__ == "__main__":
    main()
