"""Real workers and Admin handlers, deterministic interleaving, isolated SQLite; no published DBs."""
import asyncio
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import sys
import time
from unittest.mock import patch
from uuid import UUID

from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.api import gen2_admin
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import inspection_workers as workers
from beta_engine.experiment_gen2.l5audit import lineage
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from fastapi import HTTPException, Request
from tests.api.test_calendar_tour_flow import command
from experiment_gen2_season import choose_entrants


def stamp():
    child=resource.getrusage(resource.RUSAGE_CHILDREN)
    io=dict(x.split(":") for x in Path("/proc/self/io").read_text().splitlines())
    return [time.monotonic(), time.process_time(), child.ru_utime+child.ru_stime,
            *[int(io[k]) for k in ("read_bytes","write_bytes","rchar","wchar","syscr","syscw")]]


def diff(start):
    return [round(y-x,6) for x,y in zip(start,stamp())]


def request(view):
    return Request({"type":"http","method":"POST","headers":[(b"x-gen2-snapshot",view["snapshot"].encode())]})


def proposal(rt):
    week=rt.cp.week.model_dump(mode="json")
    editions=[a for a in rt.state.editions if a.edition.week==rt.cp.week]
    assert editions and not editions[0].draw
    life=rt.lifecycle[rt.cp.week.ordinal]
    players=[{"player_id": p.player_id, "age": p.age, "status": p.status} for p in life.players]
    groups=choose_entrants(players,week,len(editions),size=8)
    eid=editions[0].edition.edition_id
    raw=command(rt.tour_view(), "submit", name=eid+":submit", edition_id=eid, data={"player_ids": groups[0]})
    return gen2_admin.CalendarTourCommand.model_validate(raw)


async def exercise(tag):
    root=Path(os.environ["RUNNER_TEMP"])
    path=root/(tag+".sqlite")
    shutil.copyfile(root/"control.sqlite",path)
    with path.open("rb") as stream:
        source=hashlib.file_digest(stream,"sha256").hexdigest()
    stats={"label":tag,"source":source,"bytes":path.stat().st_size,"head":os.environ["GITHUB_SHA"]}
    app=gen2_admin.create_gen2_admin_app(path,"run","branch")
    routes={r.name:r.endpoint for r in app.routes if hasattr(r,"endpoint")}
    async with app.router.lifespan_context(app):
        rt=app.state.gen2
        initial=json.loads((await routes["active"]()).body)
        stats["events"]=rt.closed["cp.events"].base
        stats["editions"]=rt.closed["tour.editions"].base
        print("P8_STARTED",tag,rt.state.week.ordinal,stats["events"],stats["editions"],initial["data"]["history_mode"],flush=True)
        assert initial["data"]["history_mode"]=="parallel" and initial["data"]["saved"]
        cmd=proposal(rt)
        review=await routes["preview"](request(initial),cmd)
        commit=gen2_admin.CalendarTourCommit(command=cmd,expected_preview_fingerprint=review["preview_fingerprint"],explicit_confirmation=True)
        stats["review"]=canonical_hash(review)
        started=asyncio.Event()
        dispatch=[]
        loop=asyncio.get_running_loop()
        original=workers.run_segments

        def observe(src,parts,count):
            dispatch.append((len(parts),count))
            loop.call_soon_threadsafe(started.set)
            return original(src,parts,count)

        begin=stamp()
        with patch.object(workers,"run_segments",observe):
            first=asyncio.create_task(routes["verified"](initial["snapshot"]))
            await asyncio.wait_for(started.wait(),timeout=15)
            result=await routes["execute"](request(initial),commit,False)
            assert result==review["impact"]
            draft=json.loads((await routes["active"]()).body)
            assert not draft["data"]["saved"]
            req=gen2_admin.TourSaveRequest(expected_draft_version=rt.draft_version,
                                        expected_calendar_tour_fingerprint=rt.tour_fingerprint)
            with patch.object(gen2_admin,"uuid4",return_value=UUID("848006d8-38eb-4466-9508-289fc0dc4001")):
                await routes["save"](request(draft),req)
            stats["to_save"]=diff(begin)
            try:
                await first
            except HTTPException as error:
                assert error.status_code==409 and "Stale Admin snapshot" in str(error.detail)
            else:
                raise AssertionError("Previous position escaped")
            assert app.state.edition_history.source is None
            stats["old_rejected"]=True
            stats["transferred"]=getattr(app.state.active_read,"saved_rows",None) is not None
            stats["through_drain"]=diff(begin)
            current=json.loads((await routes["active"]()).body)
            assert current["data"]["saved"] and current["snapshot"]!=initial["snapshot"]
            assert current["saved_head_revision_id"]==rt.head_id
            begin_verify=stamp()
            before=rt.store.counters.as_dict()
            verified=json.loads((await routes["verified"](current["snapshot"])).body)
            stats["verify"]=diff(begin_verify)
            stats["through_verify"]=diff(begin)
            stats["counters"]={k:v-before[k] for k,v in rt.store.counters.as_dict().items() if v!=before[k]}
            assert verified["snapshot"]==current["snapshot"] and verified["complete_edition_history"]
            assert getattr(app.state.active_read,"saved_rows",None) is None
            stats["response"]=canonical_hash(verified)
            stats["lineage"]=canonical_hash(lineage(rt.store,rt.run_id,rt.branch_id))
            stats["root"]=rt.head_root
            stats["dispatch"]=dispatch
            stats["rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            stats["child_max_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            stats["mode"]=os.environ.get("SQUASH_GEN2_CPP_CANONICAL","off")
            assert len(dispatch)==(1 if tag[0]=="B" else 2)
            assert stats["transferred"]==(tag[0]=="B")
    with closing(L5Store(path)) as store, closing(L5Runtime.open(store,"run","branch",semantic=True)) as reopened:
        assert not reopened.pending and reopened.head_root==stats["root"]
        assert canonical_hash(lineage(store,reopened.run_id,reopened.branch_id))==stats["lineage"]
        assert store.db.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
    # A new runtime must perform its own cold verification, even after a transfer.
    begin=stamp()
    app=gen2_admin.create_gen2_admin_app(path,"run","branch")
    routes={r.name:r.endpoint for r in app.routes if hasattr(r,"endpoint")}
    async with app.router.lifespan_context(app):
        current=json.loads((await routes["active"]()).body)
        assert current["saved_head_revision_id"]==verified["saved_head_revision_id"]
        with patch.object(workers,"run_segments",observe):
            fresh=json.loads((await routes["verified"](current["snapshot"])).body)
        assert fresh["complete_edition_history"] and fresh["data"]["saved"]
        for key in ["edition_evidence","contributions","players","state","checkpoint_fingerprint","tour_fingerprint"]:
            assert fresh["data"][key]==verified["data"][key],key
        assert len(dispatch)==(2 if tag[0]=="B" else 3)
        stats["restart_full"]=diff(begin)
        stats["restart_proof"]=canonical_hash(fresh)
    print("P8_READER",json.dumps(stats),flush=True)
    print("P8_REOPENED",tag,stats["root"])


if __name__=="__main__":
    assert __debug__
    asyncio.run(exercise(sys.argv[1]))
