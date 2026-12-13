"""HTTP acceptance for Gen II FAX, with a matched reference slot and archived W4–W6."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys

from experiment_gen2_fax_saved_draw_probe import connect_read, request, require
import experiment_gen2_fax_w4_slot as slot
import experiment_gen2_fax_w4_w6 as span


def inputs(database, output, run, branch, expected_head, max_sequence=None):
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l5 import migrate_from_l2

    l2, l5 = output / "http-l2.db", output / "http-l5.db"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        imported = import_run_l2(database, store, run_id=run, max_sequence=max_sequence)
    require(imported["heads"][branch] == expected_head, "The HTTP test imported a different Saved revision")
    migrate_from_l2(l2, l5, run_id=run, branch_id=branch, semantic=True)
    return l5


def server_url(server, run, branch):
    return f"{server.base_url}/admin/runs/{run}/branches/{branch}/calendar-tour"


def execute(url, command, report, view, expected, label):
    require(view["saved_head_revision_id"] == command["expected_saved_head"]
            and view["checkpoint_fingerprint"] == command["expected_checkpoint_fingerprint"],
            "HTTP inspection differs from the original authenticated input")
    cmd = dict(command, expected_tour_fingerprint=view["tour_fingerprint"])
    preview = request(report, label + "preview", url + "/preview", 200, cmd)
    result = request(report, label + "execute", url + "/execute", 201, {
        "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    for name in ("match_ids", "snapshot_fingerprint", "results", "checkpoint_fingerprint"):
        if name in expected:
            require(result.get(name) == expected[name], f"HTTP result differs for {name}")
    view = request(report, label + "working", url, 200)
    require(not view["saved"] and view["saved_head_revision_id"] == cmd["expected_saved_head"],
            "Execute crossed the explicit Save boundary")
    return view


def save(url, view, report, revision, label):
    body = {
        "expected_draft_version": view["draft_version"],
        "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
    }
    receipt = request(report, label + "save", url + "/save", 201, body)
    require(receipt["saved_revision"]["revision_id"] == revision, "Saved HTTP revision differs")
    view = request(report, label + "saved_inspect", url, 200)
    require(view["saved"] and view["saved_head_revision_id"] == revision, "Saved HTTP view is not clean")
    return view


def matched_slot(database, output, report):
    from experiment_gen2_fax_http_server import Gen2ApiServer

    report["stage"] = "source"
    saved, _, _, archived = slot.read_source(database)
    reference = json.loads((output / "http-reference.json").read_text(encoding="utf-8"))
    revision = reference.get("saved_head", "gen2-http-w4-first-slot")
    report["reference_saved"] = reference.get("passed", False)
    report["stage"] = "migrate"
    l5 = inputs(database, output, slot.RUN, slot.BRANCH, slot.HEAD)
    with Gen2ApiServer(l5, run_id=slot.RUN, branch_id=slot.BRANCH, saves=[revision]) as server:
        report["startup_open_seconds"] = round(server.open_seconds, 3)
        url = server_url(server, slot.RUN, slot.BRANCH)
        view = request(report, "warmup_inspect", url, 200)
        require(view["saved"] and view["saved_head_revision_id"] == slot.HEAD
                and view["checkpoint_fingerprint"] == saved[slot.CP]["fingerprint"],
                "Wrong initial HTTP authority")
        view = execute(url, archived["request"]["command"], report, view, archived["result"], "")
        view = save(url, view, report, revision, "")
        require(view["checkpoint_fingerprint"] == archived["result"]["checkpoint_fingerprint"],
                "HTTP Save differs from the archived playing checkpoint")
    run_restart(database, output, report, slot.RUN, slot.BRANCH, view)


def whole_span(database, output, report):
    from experiment_gen2_fax_http_server import Gen2ApiServer

    report["stage"] = "source"
    anchor, sequence, revisions = span.source_range(database)
    report["stage"] = "migrate"
    l5 = inputs(database, output, span.RUN, span.BRANCH, anchor, sequence)
    with closing(connect_read(database)) as conn:
        prior = span.signed_revision(conn, anchor)[span.TOUR]["state"]["receipts"]
        completed = []
        with Gen2ApiServer(l5, run_id=span.RUN, branch_id=span.BRANCH, saves=revisions) as server:
            report["startup_open_seconds"] = round(server.open_seconds, 3)
            url = server_url(server, span.RUN, span.BRANCH)
            view = request(report, "initial_inspect", url, 200)
            for index, revision in enumerate(revisions, 1):
                content = span.signed_revision(conn, revision)
                state = content[span.TOUR]["state"]
                receipts = state["receipts"]
                require(receipts[:len(prior)] == prior and len(receipts) > len(prior),
                        "Wrong archived receipt lineage")
                for rec in receipts[len(prior):]:
                    label = rec["command_id"] + ":"
                    view = execute(url, rec["request"]["command"], report, view, rec["result"], label)
                    completed.append(rec["command_id"])
                view = save(url, view, report, revision, f"revision-{index}:")
                require(view["checkpoint_fingerprint"] == content[span.CP]["fingerprint"]
                        and view["state"]["rankings"][-1] == state["rankings"][-1],
                        "Saved checkpoint or ranking differs from archived Admin output")
                prior = receipts
        require(view["state"]["week"]["week"] == 6 and view["saved_head_revision_id"] == span.TARGET,
                "The HTTP replay did not reach W6")
    report.update(commands=completed, saved_revisions=len(revisions))
    run_restart(database, output, report, span.RUN, span.BRANCH, view)


def run_restart(database, output, report, run, branch, view):
    proof = {
        "run_id": run, "branch_id": branch, "revision": view["saved_head_revision_id"],
        "checkpoint": view["checkpoint_fingerprint"], "ranking": view["state"]["rankings"][-1],
    }
    (output / "http-expected.json").write_text(json.dumps(proof), encoding="utf-8")
    report.update(saved_revision=proof["revision"], checkpoint=proof["checkpoint"])
    report["stage"] = "restart"
    subprocess.run([sys.executable, __file__, "restart", str(database), str(output)], check=True)


def restart(output, report):
    from experiment_gen2_fax_http_server import Gen2ApiServer

    proof = json.loads((output / "http-expected.json").read_text(encoding="utf-8"))
    run, branch = proof["run_id"], proof["branch_id"]
    with Gen2ApiServer(output / "http-l5.db", run_id=run, branch_id=branch, saves=[]) as server:
        report["startup_open_seconds"] = round(server.open_seconds, 3)
        view = request(report, "restart_inspect", server_url(server, run, branch), 200)
        require(view["saved"] and view["saved_head_revision_id"] == proof["revision"]
                and view["checkpoint_fingerprint"] == proof["checkpoint"]
                and view["state"]["rankings"][-1] == proof["ranking"],
                "The new HTTP process did not recover the expected Saved authority")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("reference", "matched", "span", "restart"))
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"phase": args.phase, "passed": False}
    try:
        if args.phase == "restart":
            restart(args.output, report)
        else:
            actions = {"reference": slot.production, "matched": matched_slot, "span": whole_span}
            actions[args.phase](args.database, args.output, report)
        report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        body = json.dumps(report, indent=2, sort_keys=True)
        (args.output / f"http-{args.phase}.json").write_text(body + "\n", encoding="utf-8")
        print(body, flush=True)


if __name__ == "__main__":
    main()
