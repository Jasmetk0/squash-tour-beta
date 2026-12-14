"""Synthetic fault injection matching _reject_changed_slot_before_journal."""
from contextlib import closing
from pathlib import Path
import subprocess
import pytest
from tests.api.test_gen2_internal import invoke
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command

def request_for(rt,action,label):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    cmd = CalendarTourCommand.model_validate(command(rt.tour_view(), action, name=label))
    preview = rt.preview(cmd)[0]
    return {"command":cmd.model_dump(mode="json"),"expected_preview_fingerprint":preview["preview_fingerprint"],
            "explicit_confirmation":True}

def test_rejected_transition(tmp_path,prepared_slots_w52,monkeypatch):
    from beta_engine.experiment_gen2 import runtime_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime,L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    source, before = prepared_slots_w52
    path = tmp_path / "source.sqlite"
    subprocess.run(invoke("migrate",source,path,"--run","run","--branch","branch",
                          "--saved-head",before["saved_head_revision_id"]),check=True,timeout=120)
    for name in ("G2_L5","G2_K27","G2_SHARE","G2_INCR"):
        monkeypatch.setenv(name,"1")
    monkeypatch.setattr(runtime_l2,"INCR",True)
    monkeypatch.setattr(runtime_l2,"SHARE",True)
    for action,enable,partial in [
        ("next-slot",True,False),("next-slot",False,False),
        ("next-match",True,False),("next-match",False,False),
        ("next-slot",True,True),("next-match",True,True),
    ]:
        db = tmp_path / f"{action}-{enable}-{partial}.sqlite"
        copy_database(path,db)
        with closing(L5Store(db)) as store,closing(L5Runtime.open(store,"run","branch")) as rt:
            rt.reuse_result_bytes=enable
            if partial:
                rt.execute(request_for(rt,"next-match","first"))
                rt.save("partial")
            request = request_for(rt,action,"check")
            apply = rt._apply_slot
            def inject(*args,**kwargs):
                planned,result,successor=apply(*args,**kwargs)
                selected=result["impact"]["selected_match_ids"]
                match=next(m for m in successor.events[-1].accepted if m.match_id in selected)
                match.result.sets[0].winner_games += 1
                return planned,result,successor
            monkeypatch.setattr(rt,"_apply_slot",inject)
            old_head=rt.head_id
            try:
                rt.execute(request)
                status="accepted"
            except G2IntegrityError as exc:
                status=str(exc)
            print("PROBE",action,enable,partial,status,"pending",len(rt.pending),"drafts",
                  store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0],"head_stable",old_head==rt.head_id)
