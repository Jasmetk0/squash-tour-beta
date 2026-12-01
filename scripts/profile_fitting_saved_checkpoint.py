"""Focused fitting-cache HTTP benchmark; same fixture, fresh processes, no engine patch.

Build a genuine Saved v2 fixture once with baseline; measure repeated unchanged
Saved GETs on independent copies. The diagnostic extra admission observation
runs AFTER the timing sample. No artificial cache limit or checkpoint data.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time
from functools import wraps

from beta_engine.infrastructure.db import native_fork_source_projection as projection
from beta_engine.domain.run_revisions import canonical_json
from tests.api.test_calendar_global_slots import ready, copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request
from diagnose_tour_inspect_origin_ab import exact_saved_tables, digest
from profile_native_tour_inspection import verify_copy, sha256_file
from process_measurement import memory_kib

def physical(path):
    result = exact_saved_tables(path)
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        for table in ("branch_working_drafts", "calendar_player_sporting_checkpoints", "calendar_tour_authorities"):
            h = hashlib.sha256()
            count = 0
            for row in db.execute(f"SELECT * FROM {table} ORDER BY 1, 2"):
                h.update(bytes.fromhex(digest(row)))
                count += 1
            result[table] = {"count": count, "sha256": h.hexdigest()}
    return result

def build(path, population):
    assert not path.exists()
    assert os.environ.get("BETA_ENGINE_NEW_RUN_SAVED_STORAGE") == "saved_v2"
    source = path.with_suffix(".build.sqlite")
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        ready(server, 52, population=population)
        for number in range(1, 17):
            view = inspect(server)
            if view["next_slot"] is None:
                break
            execute(server, command(view, "next-slot", name=f"fit-slot-{number}"))
            save_tour(server)
        else:
            assert inspect(server)["next_slot"] is None
        for edition_id in ("parallel-a", "parallel-b"):
            execute(server, command(inspect(server), "confirm-result",
                                    name=f"{edition_id}:confirm", edition_id=edition_id))
            save_tour(server)
        for target in (5, 6):
            execute(server, command(inspect(server), "transition", name=f"fit-week-{target}"))
            save_tour(server)
        view = inspect(server)
        assert view["saved"]
        repo = server.app.state.runtime.repository
        rev = repo.get_branch_saved_revision(revision_id=view["saved_head_revision_id"])
        cp = rev.payload["content"]["calendar_player_sporting_checkpoint"]
        size = len(canonical_json({"calendar_player_sporting_checkpoint": cp}).encode("utf-8"))
        assert size <= projection.MAX_GLOBAL_TOUR_BYTES, (size, projection.MAX_GLOBAL_TOUR_BYTES)
        print("FITTING_FIXTURE", json.dumps({"population_requested":population,
              "component_bytes":size,"limit":projection.MAX_GLOBAL_TOUR_BYTES,
              "view_sha256":digest(view)}),flush=True)
    copy_database(source,path)
    meta = verify_copy(path,sha256_file(path),"run","branch")
    print("FITTING_INPUT",json.dumps(meta),flush=True)

def read_trial(path, sha, root, output, repeats):
    root.mkdir(parents=True,exist_ok=False)
    copy = root / "trial.sqlite"
    shutil.copyfile(path,copy)
    snapshot = verify_copy(copy,sha,"run","branch")
    before = physical(copy)
    records = []
    observed = collections.Counter()
    with ApiServer(database_url=f"sqlite:///{copy}") as server:
        # Production timeout of the normal test HTTP client; no extended transport.
        expected = None
        for i in range(repeats+1):
            start = time.perf_counter()
            cpu = time.process_time()
            status, view = _request("GET", tour_url(server))
            seconds = time.perf_counter()-start
            cpu_seconds = time.process_time()-cpu
            assert status == 200 and view["saved"], (status,view.get("detail"))
            actual = digest(view)
            if expected is None: expected = actual
            assert actual == expected
            record = {"label":"cold" if i==0 else f"warm-{i}", "wall":seconds,
                      "cpu":cpu_seconds, "response_sha256":actual, "memory":memory_kib()}
            records.append(record)
            print("FITTING_REQUEST",json.dumps(record),flush=True)
        repo = server.app.state.runtime.repository
        with repo._revision_validation_lock:
            entries = getattr(repo,"_global_tour_projection_cache",{})
            cache_sizes = [v[0] for v in entries.values()]
        # Separate observation, after all timed GETs. No extra serialization.
        original = projection.decoded_global_checkpoint_component
        bound = getattr(projection,"_decoded_checkpoint_exceeds_budget",None)
        original_json = projection.canonical_json
        @wraps(original)
        def observe_admission(repository,component,**kwargs):
            observed["admission_calls"] += 1
            observed["known_span_calls"] += int(type(kwargs.get("_component_text")) is str)
            return original(repository,component,**kwargs)
        @wraps(original_json)
        def observe_json(payload):
            result = original_json(payload)
            if type(payload) is dict and tuple(payload)==("calendar_player_sporting_checkpoint",):
                observed["envelope_encodes"] += 1
                observed["envelope_chars"] += len(result)
            return result
        projection.decoded_global_checkpoint_component = observe_admission
        projection.canonical_json = observe_json
        if bound is not None:
            @wraps(bound)
            def observe_bound(component,limit):
                start = time.thread_time_ns()
                result = bound(component,limit)
                observed["bound_calls"] += 1
                observed["bound_successes"] += int(result)
                observed["bound_cpu_ns"] += time.thread_time_ns()-start
                return result
            projection._decoded_checkpoint_exceeds_budget = observe_bound
        try:
            assert digest(inspect(server))==expected
        finally:
            projection.decoded_global_checkpoint_component=original
            projection.canonical_json=original_json
            if bound is not None:
                projection._decoded_checkpoint_exceeds_budget=bound
        assert observed["bound_successes"]==0
        rev = repo.get_branch_saved_revision(revision_id=view["saved_head_revision_id"])
        cp = rev.payload["content"]["calendar_player_sporting_checkpoint"]
        size = len(canonical_json({"calendar_player_sporting_checkpoint":cp}).encode("utf-8"))
        assert size <= projection.MAX_GLOBAL_TOUR_BYTES
    after = physical(copy)
    assert before==after, "GET sequence changed persisted rows"
    result = {"snapshot":snapshot,"physical":after,"requests":records,
              "component_bytes":size,"cache_limit":projection.MAX_GLOBAL_TOUR_BYTES,
              "cache_entry_sizes":cache_sizes,"admission_observation":dict(observed),
              "memory":memory_kib()}
    output.write_text(json.dumps(result,indent=2))
    print("FITTING_RESULT",json.dumps({k:v for k,v in result.items() if k not in ("physical","requests")}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--build",type=Path)
    p.add_argument("--population",type=int)
    p.add_argument("--input",type=Path)
    p.add_argument("--sha256")
    p.add_argument("--root",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--repeats",type=int,default=10)
    a=p.parse_args()
    if a.build:
        build(a.build,a.population)
    else:
        read_trial(a.input,a.sha256,a.root,a.out,a.repeats)
