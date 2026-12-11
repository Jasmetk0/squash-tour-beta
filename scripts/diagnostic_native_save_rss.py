"""Observe Gen I memory retention around a real native Save on Linux."""

from __future__ import annotations

import argparse
import ctypes
import gc
import json
import os
import sqlite3
import time
import tracemalloc
from contextlib import closing
from pathlib import Path

from scripts import repro_w16_draw_save as repro
from tests.api import test_calendar_global_slots as slots
from tests.api import test_calendar_tour_flow as tour


POPULATION = 512


def write_record(path, label, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(label, json.dumps(value, sort_keys=True), flush=True)


def prepare(out):
    out.mkdir()
    work = out / "prepare.sqlite"
    repro.install_request_log(setup_timeout=300)
    repro.deterministic_ids("native-save-rss-512-fixture")
    with repro.start(work) as server:
        slots.ready(server, population=POPULATION)
        opening = tour.inspect(server)
        if len(opening["players"]) != POPULATION or not opening["saved"]:
            raise ValueError("Expected the authentic Saved starting population")
        tour.execute(server, tour.command(opening, "next-slot", name="rss-shared-first-slot"))
        tour.save_tour(server)
        saved = tour.inspect(server)
        tour.execute(server, tour.command(saved, "next-match", name="rss-dirty-following-match"))
        dirty = tour.inspect(server)
    if (dirty["saved"] or dirty["saved_head_revision_id"] != saved["saved_head_revision_id"]
            or dirty["checkpoint_fingerprint"] == saved["checkpoint_fingerprint"]):
        raise ValueError("Expected one unsaved sporting change on a stable Saved HEAD")
    fixture = repro.backup(work, out / "input.sqlite")
    fixture.update(players=POPULATION, checkpoint=dirty["checkpoint_fingerprint"],
                   saved_head=saved["saved_head_revision_id"], before=repro.history(out / "input.sqlite"))
    write_record(out / "fixture.json", "SAVE_RSS_FIXTURE", fixture)
    work.unlink()


def measure(out):
    fixture = json.loads((out / "fixture.json").read_text(encoding="utf-8"))
    work = out / "measure.sqlite"
    repro.copy_input(out / "input.sqlite", fixture["sha256"], work)
    repro.install_request_log(setup_timeout=300)
    repro.deterministic_ids("native-save-rss-512-measure")
    points = []

    def sample(label):
        row = {"phase": label, **repro.status_kib()}
        points.append(row)
        print("SAVE_RSS_POINT", json.dumps(row, sort_keys=True), flush=True)

    with repro.start(work) as server:
        sample("server idle before cold Inspect")
        preview = tour.inspect(server)
        if (preview["saved"] or preview["checkpoint_fingerprint"] != fixture["checkpoint"]
                or preview["saved_head_revision_id"] != fixture["saved_head"]):
            raise ValueError("Reopened Working authority does not match the fixture")
        request = {"expected_draft_version": preview["draft_version"],
                   "expected_calendar_tour_fingerprint": preview["tour_fingerprint"]}
        del preview
        sample("after cold Inspect")
        metrics, response = repro.timed_request("POST", tour.tour_url(server) + "/save", request)
        if metrics["http_status"] != 201:
            raise ValueError(f"Expected successful Save within the normal transport: {metrics}")
        revision = response["saved_revision"]["revision_id"]
        del response
        sample("after Save response")
        time.sleep(2)
        sample("after two seconds idle")
        collected = gc.collect()
        sample("after explicit GC")
        allocator = ctypes.CDLL(None)
        allocator.malloc_trim.argtypes = (ctypes.c_size_t,)
        allocator.malloc_trim.restype = ctypes.c_int
        trimmed = allocator.malloc_trim(0)
        sample("after glibc trim")
        actual = tour.inspect(server)
        if (not actual["saved"] or actual["saved_head_revision_id"] != revision
                or actual["checkpoint_fingerprint"] != fixture["checkpoint"]):
            raise ValueError("The post-Save Inspect did not recover the same sporting state")
    after = repro.history(work)
    with closing(sqlite3.connect(work.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        check = db.execute("PRAGMA quick_check").fetchall()
    if (after["head_sequence"] != fixture["before"]["head_sequence"] + 1
            or after["revision_count"] != fixture["before"]["revision_count"] + 1 or check != [("ok",)]):
        raise ValueError("Save did not publish one intact SQLite revision")
    record = {
        "environment": repro.environment_record(Path.cwd()), "fixture_sha256": fixture["sha256"],
        "players": fixture["players"], "measurements": points, "save": metrics, "gc_collected_objects": collected,
        "glibc_trim_result": trimmed, "after": after, "requests": repro.REQUEST_LOG,
    }
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        summary.write("| Phase | RSS MiB | High-water mark MiB |\n|---|---:|---:|\n")
        for point in points:
            summary.write(f"| {point['phase']} | {point['VmRSS'] / 1024:.1f} | {point['VmHWM'] / 1024:.1f} |\n")
    write_record(out / "result.json", "SAVE_RSS_RESULT", record)
    work.unlink()


def inspect_memory(out, *, with_trace=False):
    fixture = json.loads((out / "fixture.json").read_text(encoding="utf-8"))
    label = "trace" if with_trace else "inspect"
    work = out / f"{label}.sqlite"
    repro.copy_input(out / "input.sqlite", fixture["sha256"], work)
    repro.install_request_log(setup_timeout=600 if with_trace else 300)
    repro.deterministic_ids("native-inspect-rss-512-measure")
    sample = {}
    with repro.start(work) as server:
        if with_trace:
            tracemalloc.start(10)
            gc.collect()
            start = tracemalloc.take_snapshot()
        sample["before"] = repro.status_kib()
        repro.reset_peak_rss()
        view = tour.inspect(server)
        if (view["saved"] or view["checkpoint_fingerprint"] != fixture["checkpoint"]
                or view["saved_head_revision_id"] != fixture["saved_head"]):
            raise ValueError("Reopened Working authority does not match the input")
        del view
        sample["after_response"] = repro.status_kib()
        gc.collect()
        sample["after_gc"] = repro.status_kib()
        allocator = ctypes.CDLL(None)
        allocator.malloc_trim.argtypes = (ctypes.c_size_t,)
        allocator.malloc_trim.restype = ctypes.c_int
        allocator.malloc_trim(0)
        sample["after_trim"] = repro.status_kib()
        if with_trace:
            current, peak = tracemalloc.get_traced_memory()
            end = tracemalloc.take_snapshot()
            groups = end.compare_to(start, "lineno")
            sample["traced_bytes"] = {"retained": current, "peak": peak}
            sample["top_live_python_allocations"] = [
                {"path": item.traceback[0].filename, "line": item.traceback[0].lineno,
                 "bytes_delta": item.size_diff, "count_delta": item.count_diff}
                for item in groups if item.size_diff > 0
            ][:25]
            tracemalloc.stop()
    after = repro.history(work)
    if after != fixture["before"]:
        raise ValueError("Cold Inspect changed persisted Saved authority")
    record = {"environment": repro.environment_record(Path.cwd()), "fixture_sha256": fixture["sha256"],
              "players": fixture["players"], "steps": sample, "requests": repro.REQUEST_LOG}
    write_record(out / f"{label}.json", f"COLD_RSS_{label.upper()}", record)
    work.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "measure", "inspect", "trace"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    commands = {"prepare": prepare, "measure": measure, "inspect": inspect_memory,
                "trace": lambda path: inspect_memory(path, with_trace=True)}
    commands[args.action](args.path)


if __name__ == "__main__":
    main()
